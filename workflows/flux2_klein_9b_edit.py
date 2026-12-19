"""Reusable ComfyUI API runner for FLUX.2 Klein 9B (Text-to-Image & Multi-Reference ImageEdit).

Uses shared Amuse models:
- flux-2-klein-9b-Q8_0.gguf (UnetLoaderGGUF)
- Qwen3-8B-Q8_0.gguf (CLIPLoaderGGUF, type=flux2)
- flux2-vae.safetensors (VAELoader)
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
    width: int = 1344,
    height: int = 1024,
    steps: int = 4,
    seed: int | None = None,
    prefix: str = "flux2_klein_edit",
    ref_megapixels: float = 1.0,
) -> dict:
    if seed is None:
        seed = random.randint(1, 2**31 - 1)

    wf: dict[str, dict] = {
        "1": {
            "class_type": "UnetLoaderGGUF",
            "inputs": {"unet_name": "flux-2-klein-9b-Q8_0.gguf"},
        },
        "2": {
            "class_type": "CLIPLoaderGGUF",
            "inputs": {
                "clip_name": "Qwen3-8B-Q8_0.gguf",
                "type": "flux2",
            },
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "flux2-vae.safetensors"},
        },
        "4": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "clip": ["2", 0],
                "text": prompt,
            },
        },
        "5": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["4", 0]},
        },
    }

    pos_ref = ["4", 0]
    neg_ref = ["5", 0]

    for idx, img_rel in enumerate(images, start=1):
        base = 20 + idx * 10
        load_id = str(base)
        scale_id = str(base + 1)
        enc_id = str(base + 2)
        pos_id = str(base + 3)
        neg_id = str(base + 4)

        wf[load_id] = {
            "class_type": "LoadImage",
            "inputs": {"image": img_rel},
        }
        wf[scale_id] = {
            "class_type": "ImageScaleToTotalPixels",
            "inputs": {
                "image": [load_id, 0],
                "upscale_method": "lanczos",
                "megapixels": ref_megapixels,
                "resolution_steps": 1,
            },
        }
        wf[enc_id] = {
            "class_type": "VAEEncode",
            "inputs": {
                "pixels": [scale_id, 0],
                "vae": ["3", 0],
            },
        }
        wf[pos_id] = {
            "class_type": "ReferenceLatent",
            "inputs": {
                "conditioning": pos_ref,
                "latent": [enc_id, 0],
            },
        }
        wf[neg_id] = {
            "class_type": "ReferenceLatent",
            "inputs": {
                "conditioning": neg_ref,
                "latent": [enc_id, 0],
            },
        }
        pos_ref = [pos_id, 0]
        neg_ref = [neg_id, 0]

    wf["10"] = {
        "class_type": "EmptyFlux2LatentImage",
        "inputs": {"width": width, "height": height, "batch_size": 1},
    }
    wf["11"] = {
        "class_type": "Flux2Scheduler",
        "inputs": {"steps": steps, "width": width, "height": height},
    }
    wf["12"] = {
        "class_type": "KSamplerSelect",
        "inputs": {"sampler_name": "euler"},
    }
    wf["13"] = {
        "class_type": "RandomNoise",
        "inputs": {"noise_seed": seed},
    }
    wf["14"] = {
        "class_type": "CFGGuider",
        "inputs": {
            "model": ["1", 0],
            "positive": pos_ref,
            "negative": neg_ref,
            "cfg": 1.0,
        },
    }
    wf["15"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["13", 0],
            "guider": ["14", 0],
            "sampler": ["12", 0],
            "sigmas": ["11", 0],
            "latent_image": ["10", 0],
        },
    }
    wf["16"] = {
        "class_type": "VAEDecode",
        "inputs": {
            "samples": ["15", 0],
            "vae": ["3", 0],
        },
    }
    wf["17"] = {
        "class_type": "SaveImage",
        "inputs": {
            "images": ["16", 0],
            "filename_prefix": prefix,
        },
    }
    return wf


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--image", action="append", default=[])
    parser.add_argument("--width", type=int, default=1344)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--ref-mp", type=float, default=1.0)
    parser.add_argument("--prefix", default="glumlot_kf")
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
        ref_megapixels=args.ref_mp,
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
    print(f"Queued prompt_id={prompt_id} (seed={wf['13']['inputs']['noise_seed']})", flush=True)

    t0 = time.time()
    while True:
        time.sleep(2)
        hist = request_json(f"{args.server}/history/{prompt_id}")
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            elapsed = time.time() - t0
            print(f"Finished in {elapsed:.1f}s (status={status.get('status_str')})", flush=True)
            if status.get("status_str") != "success":
                print(json.dumps(status, indent=2), file=sys.stderr)
                return 1
            imgs = entry.get("outputs", {}).get("17", {}).get("images", [])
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
