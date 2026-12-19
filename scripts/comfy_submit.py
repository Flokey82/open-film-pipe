"""Minimal stdlib client for submitting ComfyUI API workflow JSONs and waiting for outputs."""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def request_json(url: str, data: dict | None = None) -> dict:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Submit a ComfyUI API workflow JSON.")
    parser.add_argument("workflow", type=Path, help="Path to ComfyUI API-format workflow JSON")
    parser.add_argument("--server", default="http://127.0.0.1:8188", help="ComfyUI server URL")
    parser.add_argument("--poll", type=float, default=3.0, help="Polling interval in seconds")
    parser.add_argument("--no-wait", action="store_true", help="Queue prompt and exit immediately")
    args = parser.parse_args()

    workflow = json.loads(args.workflow.read_text(encoding="utf-8"))
    payload = {"prompt": workflow}

    try:
        res = request_json(f"{args.server}/prompt", payload)
    except urllib.error.URLError as exc:
        print(f"ERROR: Could not reach ComfyUI at {args.server}: {exc}", file=sys.stderr)
        return 1

    prompt_id = res.get("prompt_id")
    if not prompt_id:
        print(f"ERROR: Unexpected response: {res}", file=sys.stderr)
        return 1

    print(f"Queued prompt_id: {prompt_id}")
    if args.no_wait:
        return 0

    start = time.time()
    while True:
        time.sleep(args.poll)
        history = request_json(f"{args.server}/history/{prompt_id}")
        if prompt_id in history:
            entry = history[prompt_id]
            status = entry.get("status", {})
            elapsed = time.time() - start
            print(f"Completed in {elapsed:.1f}s (status={status.get('status_str')})")
            for node_id, node_out in entry.get("outputs", {}).items():
                for kind in ("images", "videos", "gifs", "audio"):
                    for item in node_out.get(kind, []):
                        sub = item.get("subfolder", "")
                        fname = item.get("filename", "")
                        rel = f"{sub}/{fname}" if sub else fname
                        print(f"  [{node_id}] {kind}: {rel}")
            return 0 if status.get("status_str") == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
