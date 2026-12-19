"""Reusable ComfyUI API runner for MiniMax H3 FL2VA (Image-to-Video & First-Last-Frame-to-Video + Audio).

Supports both GGUF (UnetLoaderGGUF / CLIPLoaderGGUF) and native safetensors
(UNETLoader / CLIPLoader — e.g. minimax_h3_fl2va_pruned_int8_convrot.safetensors,
minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors, or pruned_w6a8.safetensors).

Includes Phase 0 production upgrades:
- Pre-flight prompt linter, auto Line-1 FL2VA/I2VA alignment header & living-character presets
- --pika-flex 6-step LCM preset with exact ManualSigmas + shifts 12/3
- --sparse-attn (sol-attn / spark-attn) via core BlockSparseAttention
- --lock-audio-wav (pins quiet room-tone WAV at noise_mask=0.0 for 100% speech-free silent cutaways)
- --dry-run (lint + export JSON without touching ComfyUI/GPU)

Use AV-aligned frame lengths (39, 90, 141, 192, 243) per workflows/roycho87_minimax_h3_guide.md.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "scripts"))

import h3_prompt_lint as h3lint

COMFY_OUTPUT_DIR = Path(os.environ.get("COMFY_OUTPUT_DIR", ROOT_DIR / "ComfyUI" / "ComfyUI" / "output"))
PIKA_FLEX_SIGMAS = "1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0"


def request_json(url: str, data: dict | None = None) -> dict:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_live_vram(server: str) -> None:
    try:
        stats = request_json(f"{server}/system_stats")
        for dev in stats.get("devices", []):
            free_gb = (dev.get("vram_free") or 0) / (1024**3)
            tot_gb = (dev.get("vram_total") or 0) / (1024**3)
            print(f"[GPU] {dev.get('name', 'device')}: {free_gb:.1f} / {tot_gb:.1f} GiB VRAM free", flush=True)
    except Exception:
        pass


def build_workflow(
    prompt: str,
    first_frame: str,
    last_frame: str | None = None,
    lock_audio_wav: str | None = None,
    width: int = 864,
    height: int = 480,
    length: int = 90,
    steps: int = 6,
    sampler: str = "lcm",
    scheduler: str = "simple",
    manual_sigmas: str | None = PIKA_FLEX_SIGMAS,
    seed: int | None = None,
    unet: str = "minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors",
    clip: str = "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
    video_vae: str = "minimax_h3_sol_vae_int8_convrot.safetensors",
    audio_vae: str = "minimax_h3_audio_vae_fp32.safetensors",
    lora: str | None = "pika_h3_flex_fl2va_v1_bf16.safetensors",
    lora_strength: float = 1.0,
    shift_video: float | None = 12.0,
    shift_audio: float | None = 3.0,
    sparse_attn: str = "off",
    sparse_tau: float = 1.3,
    sparse_keep: float = 20.0,
    sparse_start: float = 0.0,
    sparse_end: float = 1.0,
    sparse_min_tokens: int = 4096,
    preview_tae: bool = False,
    preview_tae_name: str = "taeh3.safetensors",
    preview_frames: int = 8,
    prefix: str = "video/glumlot",
) -> dict:
    if seed is None:
        seed = random.randint(1, 2**31 - 1)

    unet_node = (
        {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": unet}}
        if unet.lower().endswith(".gguf")
        else {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}}
    )
    clip_node = (
        {"class_type": "CLIPLoaderGGUF", "inputs": {"clip_name": clip, "type": "minimax"}}
        if clip.lower().endswith(".gguf")
        else {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "minimax", "device": "default"}}
    )

    wf: dict[str, dict] = {
        "1": unet_node,
        "2": clip_node,
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": video_vae}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
        "5": {"class_type": "LoadImage", "inputs": {"image": first_frame}},
    }

    model_ref = ["1", 0]
    if lora:
        wf["18"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {
                "model": model_ref,
                "lora_name": lora,
                "strength_model": lora_strength,
            },
        }
        model_ref = ["18", 0]

    if shift_video is not None or shift_audio is not None:
        wf["19"] = {
            "class_type": "MiniMaxH3SigmaShift",
            "inputs": {
                "model": model_ref,
                "shift_video": 12.0 if shift_video is None else shift_video,
                "shift_audio": 3.0 if shift_audio is None else shift_audio,
            },
        }
        model_ref = ["19", 0]

    if sparse_attn != "off":
        sp_inputs: dict = {
            "model": model_ref,
            "selection": sparse_attn,
            "start_percent": sparse_start,
            "end_percent": sparse_end,
            "dense_blocks": "",
            "min_tokens": sparse_min_tokens,
            "extra_tokens": 256 if sparse_attn == "sol-attn" else 0,
            "sink_conditioning": "exact_kv_and_rows",
            "verbose": True,
        }
        if sparse_attn == "sol-attn":
            sp_inputs["selection.tau"] = sparse_tau
        else:
            sp_inputs["selection.keep_percent"] = sparse_keep
        wf["20"] = {"class_type": "BlockSparseAttention", "inputs": sp_inputs}
        model_ref = ["20", 0]

    if preview_tae:
        wf["80"] = {
            "class_type": "ModelPreviewOverrideKJ",
            "inputs": {
                "model": model_ref,
                "max_resolution": 512,
                "jpeg_quality": 80,
                "suppress_default_preview": True,
                "preview_frames": preview_frames,
                "preview_fps": 8,
                "tiny_vae": preview_tae_name,
            },
        }
        model_ref = ["80", 0]

    i2v_inputs: dict = {
        "clip": ["2", 0],
        "vae": ["3", 0],
        "prompt": prompt,
        "width": width,
        "height": height,
        "length": length,
        "first_frame": ["5", 0],
    }

    if last_frame:
        wf["6"] = {"class_type": "LoadImage", "inputs": {"image": last_frame}}
        i2v_inputs["last_frame"] = ["6", 0]

    wf["7"] = {"class_type": "MiniMaxH3ImageToVideo", "inputs": i2v_inputs}

    latent_ref = ["7", 1]
    if lock_audio_wav:
        # Hard-lock quiet room-tone or pre-recorded WAV at noise_mask=0.0 (100% speech-free cutaways)
        wf["70"] = {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": latent_ref}}
        wf["71"] = {"class_type": "LoadAudio", "inputs": {"audio": lock_audio_wav}}
        wf["72"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["71", 0], "vae": ["4", 0]}}
        wf["73"] = {"class_type": "SolidMask", "inputs": {"value": 0.0, "width": 64, "height": 64}}
        wf["74"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["72", 0], "mask": ["73", 0]}}
        wf["75"] = {
            "class_type": "LTXVConcatAVLatent",
            "inputs": {"video_latent": ["70", 0], "audio_latent": ["74", 0]},
        }
        latent_ref = ["75", 0]

    wf["8"] = {"class_type": "BasicGuider", "inputs": {"model": model_ref, "conditioning": ["7", 0]}}
    wf["9"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": sampler}}

    if manual_sigmas:
        wf["10"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": manual_sigmas}}
    else:
        wf["10"] = {
            "class_type": "BasicScheduler",
            "inputs": {"model": model_ref, "scheduler": scheduler, "steps": steps, "denoise": 1.0},
        }

    wf["11"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
    wf["12"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["11", 0],
            "guider": ["8", 0],
            "sampler": ["9", 0],
            "sigmas": ["10", 0],
            "latent_image": latent_ref,
        },
    }
    wf["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}}
    wf["14"] = {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}}
    wf["15"] = {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "audio": ["14", 0], "fps": 24.0}}
    wf["16"] = {
        "class_type": "SaveVideo",
        "inputs": {"video": ["15", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"},
    }
    return wf


def main() -> int:
    parser = argparse.ArgumentParser(description="ComfyUI API runner for MiniMax H3 FL2VA/I2VA")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--first-frame", required=True, help="Relative path inside ComfyUI/input")
    parser.add_argument("--last-frame", default=None, help="Optional relative path inside ComfyUI/input for FL2VA")
    parser.add_argument("--lock-audio-wav", default=None, help="Audio filename at root of ComfyUI/input to hard-lock at noise_mask=0")
    parser.add_argument("--width", type=int, default=864)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--length", type=int, default=90, help="AV-aligned frame count: 39, 90, 141, 192, 243")
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--sampler", default="lcm")
    parser.add_argument("--scheduler", default="simple")
    parser.add_argument("--manual-sigmas", default=None, help="Optional comma-separated ManualSigmas string (default: Pika-H3-Flex 6-step sigmas)")
    parser.add_argument("--pika-flex", action="store_true", default=True, help="Default ON: 6-step Pika-H3-Flex (lcm + exact sigmas + shifts 12/3)")
    parser.add_argument("--no-pika-flex", dest="pika_flex", action="store_false", help="Disable Pika-H3-Flex preset")
    parser.add_argument("--base-20step", action="store_true", help="Hero non-turbo preset: 20 steps, res_multistep/simple, no LoRA, dense")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--unet", default="minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors", help="GGUF or safetensors DiT (default: b25-49-int8)")
    parser.add_argument("--clip", default="qwen3vl_32b_minimax_h3-Q4_K_M.gguf", help="GGUF or safetensors Qwen3-VL encoder")
    parser.add_argument("--video-vae", default="minimax_h3_sol_vae_int8_convrot.safetensors", help="Video VAE (default: Sol-H3 INT8 Fast VAE)")
    parser.add_argument("--lora", default=None, help="LoRA filename (default: pika_h3_flex_fl2va_v1_bf16.safetensors; pass '' for none)")
    parser.add_argument("--lora-strength", type=float, default=1.0)
    parser.add_argument("--shift-video", type=float, default=None)
    parser.add_argument("--shift-audio", type=float, default=None)
    parser.add_argument("--sparse-attn", choices=["off", "sol-attn", "spark-attn"], default="off", help="Default OFF (keep DENSE at 768x576)")
    parser.add_argument("--sparse-tau", type=float, default=1.3)
    parser.add_argument("--sparse-keep", type=float, default=20.0)
    parser.add_argument("--sparse-start", type=float, default=0.0)
    parser.add_argument("--sparse-end", type=float, default=1.0)
    parser.add_argument("--sparse-min-tokens", type=int, default=4096)
    parser.add_argument("--preview-tae", action="store_true", help="Attach KJNodes ModelPreviewOverrideKJ with taeh3.safetensors for live step previews")
    parser.add_argument("--preview-tae-name", default="taeh3.safetensors", help="Tiny VAE filename in ComfyUI/models/vae_approx (default: taeh3.safetensors)")
    parser.add_argument("--preview-frames", type=int, default=8, help="Animated preview frames per step when --preview-tae is enabled (default: 8)")
    parser.add_argument("--auto-header", action="store_true", help="Auto-prepend official Line-1 FL2VA/I2VA alignment header if missing")
    parser.add_argument("--idle-life", choices=sorted(h3lint.IDLE_LIFE_PRESETS), default=None, help="Auto-inject living-character idle-life block")
    parser.add_argument("--no-lint", action="store_true", help="Skip pre-flight prompt linter")
    parser.add_argument("--strict-lint", action="store_true", help="Abort if linter reports any warning")
    parser.add_argument("--dry-run", action="store_true", help="Lint and save JSON only; do not submit to ComfyUI")
    parser.add_argument("--prefix", default="video/glumlot")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--save-json", type=Path, default=None)
    parser.add_argument("--server", default="http://127.0.0.1:8188")
    args = parser.parse_args()

    prompt = args.prompt
    if args.idle_life:
        prompt = h3lint.inject_idle_life(prompt, args.idle_life)
    if args.auto_header:
        first_line = prompt.strip().splitlines()[0] if prompt.strip() else ""
        if "aligns with" not in first_line and "0.00 seconds into the target video" not in first_line:
            hdr = h3lint.build_fl2va_header(args.length, has_last_frame=bool(args.last_frame))
            prompt = hdr + "\n\n" + prompt

    lora = args.lora
    sampler = args.sampler
    manual_sigmas = args.manual_sigmas
    steps = args.steps
    shift_video = args.shift_video
    shift_audio = args.shift_audio

    if args.base_20step:
        sampler = "res_multistep"
        steps = 20
        manual_sigmas = None
        lora = "" if lora is None else lora
    elif args.pika_flex:
        sampler = "lcm"
        steps = 6
        manual_sigmas = manual_sigmas or PIKA_FLEX_SIGMAS
        shift_video = 12.0 if shift_video is None else shift_video
        shift_audio = 3.0 if shift_audio is None else shift_audio
        if lora is None:
            lora = "pika_h3_flex_fl2va_v1_bf16.safetensors"
    elif lora is None:
        lora = ""

    if not args.no_lint:
        lres = h3lint.lint_prompt(
            prompt=prompt,
            mode="fl2va" if args.last_frame else "i2va",
            length=args.length,
            has_last_frame=bool(args.last_frame),
        )
        print(h3lint.format_report(lres), flush=True)
        if lres.errors or (args.strict_lint and lres.warnings):
            print("Aborting due to pre-flight lint failure (pass --no-lint to override).", file=sys.stderr)
            return 1

    wf = build_workflow(
        prompt=prompt,
        first_frame=args.first_frame,
        last_frame=args.last_frame,
        lock_audio_wav=args.lock_audio_wav,
        width=args.width,
        height=args.height,
        length=args.length,
        steps=steps,
        sampler=sampler,
        scheduler=args.scheduler,
        manual_sigmas=manual_sigmas,
        seed=args.seed,
        unet=args.unet,
        clip=args.clip,
        video_vae=args.video_vae,
        lora=lora if lora else None,
        lora_strength=args.lora_strength,
        shift_video=shift_video,
        shift_audio=shift_audio,
        sparse_attn=args.sparse_attn,
        sparse_tau=args.sparse_tau,
        sparse_keep=args.sparse_keep,
        sparse_start=args.sparse_start,
        sparse_end=args.sparse_end,
        sparse_min_tokens=args.sparse_min_tokens,
        preview_tae=args.preview_tae,
        preview_tae_name=args.preview_tae_name,
        preview_frames=args.preview_frames,
        prefix=args.prefix,
    )

    if args.save_json:
        args.save_json.parent.mkdir(parents=True, exist_ok=True)
        args.save_json.write_text(json.dumps(wf, indent=2), encoding="utf-8")
        print(f"Wrote workflow JSON -> {args.save_json}", flush=True)

    if args.dry_run:
        return 0

    check_live_vram(args.server)

    try:
        res = request_json(f"{args.server}/prompt", {"prompt": wf})
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code}: {body}", file=sys.stderr)
        return 1

    prompt_id = res["prompt_id"]
    print(
        f"Queued prompt_id={prompt_id} (seed={wf['11']['inputs']['noise_seed']}, "
        f"{args.width}x{args.height}, {args.length}f, {steps} steps [{sampler}], "
        f"unet={args.unet}, sparse={args.sparse_attn})",
        flush=True,
    )

    t0 = time.time()
    while True:
        time.sleep(5)
        hist = request_json(f"{args.server}/history/{prompt_id}")
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            elapsed = time.time() - t0
            print(f"Finished in {elapsed:.1f}s (status={status.get('status_str')})", flush=True)
            if status.get("status_str") != "success":
                print(json.dumps(status, indent=2), file=sys.stderr)
                return 1
            out_node = entry.get("outputs", {}).get("16", {})
            items = out_node.get("images") or out_node.get("videos") or out_node.get("gifs") or []
            if not items:
                print(f"ERROR: No video output found in node 16: {out_node}", file=sys.stderr)
                return 1
            item = items[0]
            sub = item.get("subfolder", "")
            src = COMFY_OUTPUT_DIR / sub / item["filename"] if sub else COMFY_OUTPUT_DIR / item["filename"]
            args.out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, args.out)
            print(f"Saved -> {args.out}", flush=True)
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
