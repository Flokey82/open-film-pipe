"""CPU-Only Automated Clip QC Tool for MiniMax H3 / Videogen Productions.

Implements empirically proven QC checks (zero GPU load):
1. Stream/metadata check via ffprobe (fps, resolution, frame count, AV alignment)
2. 0.2s-step PSNR beat-motion & unwanted-cutaway probe (phileiny scale):
   - >=45 dB: Static / frozen
   - 30-45 dB: Breathing / micro-motion only
   - 15-30 dB: Clear acting / motion
   - <15 dB: Hard cut / scene jump
3. Enlarged face-crop eyeline contact sheet (Filmworkbench: full frame + 2.4x face zoom
   jumps bad-eyeline detection from 1/4 to 3/4 with 0 false alarms)
4. Audio RMS loudness, >=2.0s pause audit, AND speech-onset / tail-crowding detection
   (catches late lead-in speech like 0.00->2.15s gaps that cause detached mouth motion)
5. Optional local Whisper transcript check (auto-detects whisper-cli + cached ggml model)

Usage:
    python scripts/qc_clip.py projects/fresh_eggs/clips/clip00a_mom_sit.mp4
    python scripts/qc_clip.py clip.mp4 --sheet out_eyelines.png --crop 0.25,0.05,0.5,0.5
    python scripts/qc_clip.py clip.mp4 --whisper --json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_FFMPEG = ROOT_DIR / "Amuse" / "ffmpeg.exe"
DEFAULT_FFPROBE = ROOT_DIR / "Amuse" / "ffprobe.exe"
HF_WHISPER_DIR = Path.home() / ".cache" / "huggingface" / "hub" / "models--ggerganov--whisper.cpp" / "snapshots"


def find_bin(preferred: Path, fallback_name: str) -> str:
    if preferred.exists():
        return str(preferred)
    found = shutil.which(fallback_name)
    if found:
        return found
    raise FileNotFoundError(f"Could not find {fallback_name} at {preferred} or on PATH")


def find_whisper_bin(explicit: str | None = None) -> str | None:
    if explicit:
        return explicit if Path(explicit).exists() or shutil.which(explicit) else None
    for name in ("whisper-cli", "whisper-cli.exe", "whisper", "whisper.exe", "main.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def find_whisper_model(explicit: Path | None = None) -> Path | None:
    if explicit and explicit.exists():
        return explicit
    if HF_WHISPER_DIR.exists():
        for cand in sorted(HF_WHISPER_DIR.glob("*/ggml-*.bin"), reverse=True):
            if cand.is_file():
                return cand
    return None


def probe_clip(ffprobe: str, video: Path) -> dict:
    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video),
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def extract_frames_rgb(ffmpeg: str, video: Path, sample_fps: float, width: int, height: int) -> np.ndarray:
    cmd = [
        ffmpeg, "-v", "error", "-i", str(video),
        "-vf", f"fps={sample_fps},scale={width}:{height}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    frame_bytes = width * height * 3
    n_frames = len(raw) // frame_bytes
    if n_frames == 0:
        return np.zeros((0, height, width, 3), dtype=np.uint8)
    return np.frombuffer(raw[: n_frames * frame_bytes], dtype=np.uint8).reshape((n_frames, height, width, 3))


def compute_psnr(a: np.ndarray, b: np.ndarray) -> float:
    diff = a.astype(np.float32) - b.astype(np.float32)
    mse = float(np.mean(diff * diff))
    if mse <= 1e-10:
        return 99.0
    return 10.0 * math.log10((255.0 * 255.0) / mse)


def classify_psnr(val: float) -> str:
    if val >= 45.0:
        return "FROZEN"
    if val >= 30.0:
        return "BREATH/MICRO"
    if val >= 15.0:
        return "ACTING/MOTION"
    return "HARD CUT!"


def analyze_audio(
    ffmpeg: str,
    video: Path,
    duration: float,
    silence_db: float = -38.0,
    min_pause_s: float = 2.0,
) -> dict:
    # Run fine-grained silencedetect (0.20s) so we can compute both >=min_pause_s pauses
    # AND exact first/last active audio onset timing in a single CPU ffmpeg pass.
    cmd = [
        ffmpeg, "-i", str(video),
        "-af", f"volumedetect,silencedetect=noise={silence_db}dB:d=0.20",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    log = proc.stderr or ""
    mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", log)
    max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", log)
    mean_db = float(mean_m.group(1)) if mean_m else None
    max_db = float(max_m.group(1)) if max_m else None

    all_silences: list[tuple[float, float, float]] = []
    cur_start: float | None = None
    for line in log.splitlines():
        sm = re.search(r"silence_start:\s*([-\d.]+)", line)
        if sm:
            cur_start = max(0.0, float(sm.group(1)))
        em = re.search(r"silence_end:\s*([-\d.]+)\s*\|\s*silence_duration:\s*([-\d.]+)", line)
        if em:
            end = float(em.group(1))
            dur = float(em.group(2))
            start = cur_start if cur_start is not None else max(0.0, end - dur)
            all_silences.append((start, end, dur))
            cur_start = None
    if cur_start is not None and duration > cur_start:
        all_silences.append((cur_start, duration, duration - cur_start))

    pauses = [(s, e, d) for (s, e, d) in all_silences if d >= min_pause_s]

    # Compute active (non-silent) spans if audio rises meaningfully above silence_db
    active_spans: list[tuple[float, float]] = []
    has_signal = max_db is not None and max_db > (silence_db + 3.0)
    if has_signal and duration > 0.0:
        cursor = 0.0
        for s, e, _ in sorted(all_silences):
            if s > cursor + 0.05:
                active_spans.append((cursor, min(s, duration)))
            cursor = max(cursor, e)
        if duration > cursor + 0.05:
            active_spans.append((cursor, duration))

    first_active_s = active_spans[0][0] if active_spans else None
    last_active_s = active_spans[-1][1] if active_spans else None

    return {
        "mean_db": mean_db,
        "max_db": max_db,
        "pauses": pauses,
        "active_spans": active_spans,
        "first_active_s": first_active_s,
        "last_active_s": last_active_s,
    }


def run_whisper_check(
    ffmpeg: str,
    video: Path,
    whisper_cmd: str | None = None,
    whisper_model: Path | None = None,
) -> dict:
    wbin = find_whisper_bin(whisper_cmd)
    wmod = find_whisper_model(whisper_model)
    if not wbin:
        hint = f"Cached model ready at {wmod}" if wmod else "No cached ggml Whisper model found"
        return {
            "status": "unavailable",
            "transcript": None,
            "note": f"whisper-cli not found on PATH ({hint}). Install whisper.cpp CLI to enable automatic ASR.",
        }
    if not wmod:
        return {
            "status": "unavailable",
            "transcript": None,
            "note": "No ggml Whisper model found; pass --whisper-model <path-to-ggml.bin>.",
        }
    with tempfile.TemporaryDirectory(prefix="qc_whisper_") as td:
        wav = Path(td) / "audio16k.wav"
        subprocess.check_call(
            [ffmpeg, "-y", "-v", "error", "-i", str(video), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
        )
        proc = subprocess.run(
            [wbin, "-m", str(wmod), "-f", str(wav), "--no-timestamps", "-nt"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        text = " ".join(line.strip() for line in (proc.stdout or "").splitlines() if line.strip())
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "transcript": text,
            "note": "" if proc.returncode == 0 else (proc.stderr or "").strip()[:300],
        }


def make_eyeline_sheet(
    frames: np.ndarray,
    psnrs: list[float],
    sample_fps: float,
    out_path: Path,
    crop_box: tuple[float, float, float, float],
    n_samples: int = 6,
) -> None:
    """Create a contact sheet pairing full frame + enlarged face crop side-by-side."""
    total = len(frames)
    if total == 0:
        return
    if total <= n_samples:
        idxs = list(range(total))
    else:
        idxs = [int(round(i * (total - 1) / (n_samples - 1))) for i in range(n_samples)]

    h, w = frames.shape[1], frames.shape[2]
    tile_w = 384
    tile_h = int(round(tile_w * h / w))
    crop_w = tile_h
    pad = 8
    header_h = 22
    cols = 2
    rows = math.ceil(len(idxs) / cols)
    pair_w = tile_w + pad + crop_w
    sheet_w = cols * pair_w + (cols + 1) * pad
    sheet_h = rows * (tile_h + header_h + pad) + pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)

    cx0, cy0, cw, ch = crop_box
    px0 = max(0, min(w - 1, int(round(cx0 * w))))
    py0 = max(0, min(h - 1, int(round(cy0 * h))))
    px1 = max(px0 + 1, min(w, int(round((cx0 + cw) * w))))
    py1 = max(py0 + 1, min(h, int(round((cy0 + ch) * h))))

    for slot, idx in enumerate(idxs):
        r = slot // cols
        c = slot % cols
        x = pad + c * (pair_w + pad)
        y = pad + r * (tile_h + header_h + pad)

        img = Image.fromarray(frames[idx])
        full_resized = img.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        cropped = img.crop((px0, py0, px1, py1)).resize((crop_w, tile_h), Image.Resampling.LANCZOS)

        t_sec = idx / sample_fps
        local_psnr = psnrs[idx - 1] if idx > 0 and idx - 1 < len(psnrs) else None
        psnr_str = f" | PSNR {local_psnr:.1f} dB ({classify_psnr(local_psnr)})" if local_psnr is not None else " | START"
        tail_tag = " [TAIL]" if slot == len(idxs) - 1 and total > 1 else ""
        label = f"t={t_sec:.2f}s{psnr_str}{tail_tag}"

        draw.text((x + 2, y + 3), label, fill=(235, 235, 240))
        sheet.paste(full_resized, (x, y + header_h))
        sheet.paste(cropped, (x + tile_w + pad, y + header_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def parse_crop(text: str) -> tuple[float, float, float, float]:
    parts = [float(p.strip()) for p in text.split(",")]
    if len(parts) != 4:
        raise ValueError("--crop must be 4 comma-separated floats: x,y,w,h in [0..1]")
    return parts[0], parts[1], parts[2], parts[3]


def inspect_clip(
    video: Path,
    sample_fps: float = 5.0,
    make_sheet: bool = False,
    sheet_path: Path | None = None,
    crop_box: tuple[float, float, float, float] = (0.22, 0.04, 0.56, 0.56),
    silence_db: float = -38.0,
    min_pause_s: float = 2.0,
    run_whisper: bool = False,
    whisper_cmd: str | None = None,
    whisper_model: Path | None = None,
) -> dict:
    """Run all CPU-only QC checks and return a structured report dict."""
    ffmpeg = find_bin(DEFAULT_FFMPEG, "ffmpeg")
    ffprobe = find_bin(DEFAULT_FFPROBE, "ffprobe")

    meta = probe_clip(ffprobe, video)
    vstream = next((s for s in meta.get("streams", []) if s.get("codec_type") == "video"), None)
    astream = next((s for s in meta.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not vstream:
        raise RuntimeError(f"No video stream found in {video}")

    w = int(vstream["width"])
    h = int(vstream["height"])
    nb_frames = int(vstream.get("nb_frames") or 0)
    dur = float(meta.get("format", {}).get("duration") or vstream.get("duration") or 0.0)
    r_fps_parts = str(vstream.get("r_frame_rate", "24/1")).split("/")
    fps = float(r_fps_parts[0]) / float(r_fps_parts[1]) if len(r_fps_parts) == 2 and float(r_fps_parts[1]) else 24.0

    warnings: list[str] = []
    infos: list[str] = []

    if nb_frames and (nb_frames - 5) % 17 != 0:
        warnings.append(f"Frame count {nb_frames} is not on H3's 17k+5 grid.")
    if abs(fps - 24.0) > 0.05:
        warnings.append(f"Frame rate {fps:.3f} != native 24.0 fps.")

    proc_w = min(w, 768)
    proc_h = int(round(proc_w * h / w))
    proc_h += proc_h % 2
    frames = extract_frames_rgb(ffmpeg, video, sample_fps, proc_w, proc_h)
    psnrs = [compute_psnr(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]

    motion: dict = {
        "n_steps": len(psnrs),
        "min_db": None,
        "median_db": None,
        "max_db": None,
        "acting_steps": 0,
        "frozen_steps": 0,
        "cut_times": [],
    }
    if psnrs:
        min_p = min(psnrs)
        med_p = float(np.median(psnrs))
        max_p = max(psnrs)
        frozen_steps = [i for i, p in enumerate(psnrs) if p >= 45.0]
        cut_steps = [(i + 1) / sample_fps for i, p in enumerate(psnrs) if p < 15.0]
        acting_steps = [i for i, p in enumerate(psnrs) if 15.0 <= p < 30.0]
        motion.update(
            {
                "min_db": round(min_p, 2),
                "median_db": round(med_p, 2),
                "max_db": round(max_p, 2),
                "acting_steps": len(acting_steps),
                "frozen_steps": len(frozen_steps),
                "cut_times": [round(t, 2) for t in cut_steps],
            }
        )
        if cut_steps:
            warnings.append(f"Hard cut / scene jump detected at: {', '.join(f'{t:.2f}s' for t in cut_steps)}")
        if len(frozen_steps) > len(psnrs) * 0.4:
            warnings.append(">40% of clip is frozen (>=45 dB) — check idle-life / beat density!")
        elif not acting_steps and med_p >= 30.0:
            warnings.append(
                "Median PSNR >= 30 dB (breathing-only micro-motion) — if an emotional/action beat was expected, it likely flattened."
            )
        tail_n = max(1, int(round(1.4 * sample_fps)))
        tail_psnrs = psnrs[-tail_n:]
        if min(tail_psnrs) < 16.0 and not cut_steps:
            warnings.append(
                f"Tail drop detected in final 1.4s (min PSNR {min(tail_psnrs):.1f} dB) — inspect tail frames for collapse."
            )

    audio_info: dict | None = None
    if astream:
        aud = analyze_audio(ffmpeg, video, duration=dur, silence_db=silence_db, min_pause_s=min_pause_s)
        audio_info = aud
        mean_db = aud["mean_db"]
        first_act = aud["first_active_s"]
        last_act = aud["last_active_s"]
        if mean_db is not None and mean_db < -34.0:
            infos.append(f"Quiet audio ({mean_db:.1f} dB mean) — normal for silent cutaways; level up if child voice/dialogue.")
        if first_act is not None and dur >= 2.5 and first_act >= max(1.5, 0.45 * dur):
            warnings.append(
                f"Late audio/speech onset ({first_act:.2f}s quiet lead-in out of {dur:.2f}s) — high risk of detached mouth / tail crowding!"
            )
        if first_act is not None and last_act is not None and dur >= 3.0:
            if (dur - last_act) < 0.35 and first_act >= 1.2:
                warnings.append(
                    f"Speech/audio extends to {last_act:.2f}s/{dur:.2f}s after late start — crowded into final tail-collapse zone."
                )

    whisper_res = None
    if run_whisper and astream:
        whisper_res = run_whisper_check(ffmpeg, video, whisper_cmd=whisper_cmd, whisper_model=whisper_model)

    out_sheet_str = None
    if make_sheet and len(frames) > 0:
        sp = sheet_path or video.with_name(video.stem + "_eyelines.png")
        make_eyeline_sheet(frames, psnrs, sample_fps, sp, crop_box)
        out_sheet_str = str(sp)

    return {
        "file": str(video),
        "name": video.name,
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "nb_frames": nb_frames,
        "duration": round(dur, 3),
        "has_audio": bool(astream),
        "motion": motion,
        "audio": audio_info,
        "whisper": whisper_res,
        "eyeline_sheet": out_sheet_str,
        "warnings": warnings,
        "infos": infos,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CPU-only MiniMax H3 clip QC (PSNR, cutaways, eyelines, speech timing, audio pauses)")
    parser.add_argument("video", type=Path, help="Path to MP4/MOV clip")
    parser.add_argument("--sample-fps", type=float, default=5.0, help="Frame sampling rate for PSNR (default 5.0 = 0.2s steps)")
    parser.add_argument("--sheet", type=Path, default=None, help="Output path for eyeline contact sheet PNG (default: <clip>_eyelines.png)")
    parser.add_argument("--no-sheet", action="store_true", help="Skip generating eyeline contact sheet PNG")
    parser.add_argument("--crop", default="0.22,0.04,0.56,0.56", help="Normalized face-zoom crop box x,y,w,h (default upper-center)")
    parser.add_argument("--silence-db", type=float, default=-38.0, help="Silence threshold in dBFS (default -38.0)")
    parser.add_argument("--min-pause", type=float, default=2.0, help="Flag pauses >= seconds (default 2.0)")
    parser.add_argument("--whisper", action="store_true", help="Run optional local Whisper ASR check if whisper-cli is available")
    parser.add_argument("--whisper-cmd", default=None, help="Explicit path to whisper-cli executable")
    parser.add_argument("--whisper-model", type=Path, default=None, help="Explicit path to ggml Whisper .bin model")
    parser.add_argument("--json", action="store_true", help="Output structured JSON report instead of human text")
    args = parser.parse_args()

    if not args.video.exists():
        print(f"ERROR: File not found: {args.video}", file=sys.stderr)
        return 1

    rep = inspect_clip(
        video=args.video,
        sample_fps=args.sample_fps,
        make_sheet=not args.no_sheet,
        sheet_path=args.sheet,
        crop_box=parse_crop(args.crop),
        silence_db=args.silence_db,
        min_pause_s=args.min_pause,
        run_whisper=args.whisper,
        whisper_cmd=args.whisper_cmd,
        whisper_model=args.whisper_model,
    )

    if args.json:
        print(json.dumps(rep, indent=2))
        return 0

    print(f"=== QC REPORT: {rep['name']} ===")
    print(
        f"Video: {rep['width']}x{rep['height']} @ {rep['fps']:.3f} fps | "
        f"{rep['nb_frames']} frames | {rep['duration']:.3f}s | audio={'yes' if rep['has_audio'] else 'NO'}"
    )
    m = rep["motion"]
    if m["n_steps"]:
        print(
            f"Motion PSNR (0.2s steps, n={m['n_steps']}): min={m['min_db']:.1f} dB | "
            f"median={m['median_db']:.1f} dB | max={m['max_db']:.1f} dB"
        )
        print(
            f"  Acting steps (15-30 dB): {m['acting_steps']}/{m['n_steps']} | "
            f"Frozen steps (>=45 dB): {m['frozen_steps']}/{m['n_steps']} | "
            f"Hard cuts (<15 dB): {len(m['cut_times'])}"
        )

    aud = rep["audio"]
    if aud:
        onset = f"{aud['first_active_s']:.2f}s->{aud['last_active_s']:.2f}s" if aud["first_active_s"] is not None else "silent"
        print(
            f"Audio: mean={aud['mean_db']} dB | peak={aud['max_db']} dB | "
            f"active={onset} | pauses>={args.min_pause:.1f}s: {len(aud['pauses'])}"
        )
        for s, e, d in aud["pauses"]:
            print(f"  [PAUSE] {s:.2f}s -> {e:.2f}s ({d:.2f}s)")

    for inf in rep["infos"]:
        print(f"  [INFO] {inf}")
    for w in rep["warnings"]:
        print(f"  [WARN] {w}")

    if rep["whisper"]:
        wres = rep["whisper"]
        if wres["status"] == "ok":
            print(f"Whisper: \"{wres['transcript']}\"")
        else:
            print(f"Whisper [{wres['status']}]: {wres['note']}")

    if rep["eyeline_sheet"]:
        print(f"Eyeline contact sheet -> {rep['eyeline_sheet']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
