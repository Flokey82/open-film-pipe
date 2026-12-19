"""Reusable ComfyUI API runner for MiniMax H3 Image (Text-to-Image & Multi-Reference ImageEdit).

Saves the exact submitted API JSON alongside outputs and copies the final PNG into --out.
"""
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
COMFY_OUTPUT_DIR = Path(os.environ.get("COMFY_OUTPUT_DIR", ROOT_DIR / "ComfyUI" / "ComfyUI" / "output"))


def request_json(url: str, data: dict | None = None) -> dict:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_workflow(
    prompt: str,
    images: list[str],
    width: int = 2368,
    height: int = 1792,
    steps: int = 6,
    seed: int | None = None,
    prefix: str = "minimax_h3_edit",
) -> dict:
    if seed is None:
        seed = random.randint(1, 2**31 - 1)

    wf: dict[str, dict] = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "minimax_h3_image_pruned_int8_convrot.safetensors",
                "weight_dtype": "default",
            },
        },
        "2": {
            "class_type": "CLIPLoaderGGUF",
            "inputs": {
                "clip_name": "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
                "type": "minimax",
            },
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {
                "vae_name": "minimax_h3_image_vae_fp16.safetensors",
            },
        },
    }

    cond_inputs: dict = {
        "clip": ["2", 0],
        "vae": ["3", 0],
        "prompt": prompt,
        "width": width,
        "height": height,
    }

    for idx, img_rel in enumerate(images, start=1):
        load_id = str(10 + idx * 2 - 1)
        scale_id = str(10 + idx * 2)
        wf[load_id] = {
            "class_type": "LoadImage",
            "inputs": {"image": img_rel},
        }
        wf[scale_id] = {
            "class_type": "ImageScale",
            "inputs": {
                "image": [load_id, 0],
                "upscale_method": "lanczos",
                "width": width,
                "height": height,
                "crop": "disabled",
            },
        }
        cond_inputs[f"images.image_{idx}"] = [scale_id, 0]

    wf["4"] = {
        "class_type": "MiniMaxH3ImageConditioning",
        "inputs": cond_inputs,
    }
    wf["5"] = {
        "class_type": "ConditioningZeroOut",
        "inputs": {"conditioning": ["4", 0]},
    }
    wf["6"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["1", 0],
            "positive": ["4", 0],
            "negative": ["5", 0],
            "latent_image": ["4", 1],
            "seed": seed,
            "steps": steps,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
    }
    wf["7"] = {
        "class_type": "VAEDecode",
        "inputs": {
            "samples": ["6", 0],
            "vae": ["3", 0],
        },
    }
    wf["8"] = {
        "class_type": "SaveImage",
        "inputs": {
            "images": ["7", 0],
            "filename_prefix": prefix,
        },
    }
    return wf


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--image", action="append", default=[], help="Relative path inside ComfyUI/input (repeatable for <Picture 1>, <Picture 2>, ...)")
    parser.add_argument("--width", type=int, default=2368)
    parser.add_argument("--height", type=int, default=1792)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--prefix", default="glumlot_keyframe")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--save-json", type=Path, default=None)
    parser.add_argument("--server", default="http://127.0.0.1:8188")
    args = parser.parse_args()

    wf = build_workflow(
        prompt=args.prompt,
        images=args.image,
        width=args.width,
        height=args.height,
        steps=args.steps,
        seed=args.seed,
        prefix=args.prefix,
    )

    if args.save_json:
        args.save_json.parent.mkdir(parents=True, exist_ok=True)
        args.save_json.write_text(json.dumps(wf, indent=2), encoding="utf-8")

    try:
        res = request_json(f"{args.server}/prompt", {"prompt": wf})
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code}: {body}", file=sys.stderr)
        return 1

    prompt_id = res["prompt_id"]
    print(f"Queued prompt_id={prompt_id} (seed={wf['6']['inputs']['seed']})", flush=True)

    t0 = time.time()
    while True:
        time.sleep(3)
        hist = request_json(f"{args.server}/history/{prompt_id}")
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            elapsed = time.time() - t0
            print(f"Finished in {elapsed:.1f}s (status={status.get('status_str')})", flush=True)
            if status.get("status_str") != "success":
                print(json.dumps(status, indent=2), file=sys.stderr)
                return 1
            imgs = entry.get("outputs", {}).get("8", {}).get("images", [])
            if not imgs:
                print("ERROR: No output images found.", file=sys.stderr)
                return 1
            item = imgs[0]
            sub = item.get("subfolder", "")
            src = COMFY_OUTPUT_DIR / sub / item["filename"] if sub else COMFY_OUTPUT_DIR / item["filename"]
            args.out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, args.out)
            print(f"Saved -> {args.out}", flush=True)
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
