"""Pure-CPU Dailies Reel & Triage Sheet Generator (MiniMax H3 / Videogen).

Stitches multiple takes or benchmark clips into one easy-to-watch review MP4 with:
- 1.5s dark slate card per take (filename, model stack, seed, PSNR motion stats, audio onset/level, QC warnings + mid-clip thumbnail)
- Subtle semi-transparent top-left burn-in bar during clip playback
- Standardized 24 fps, 48 kHz stereo AAC, H.264 (libopenh264) output
- Companion Markdown triage table (<out_stem>_notes.md) ready for PASS/RETAKE notes

100% pure CPU (uses Amuse/ffmpeg.exe + Pillow; zero GPU usage).

Usage:
    python scripts/make_dailies.py projects/benchmarks/h3_v0491/bench_2a*.mp4 projects/benchmarks/h3_v0491/bench_4*.mp4 --out projects/benchmarks/h3_v0491/dailies_compare.mp4
    python scripts/make_dailies.py projects/fresh_eggs/clips/ --out projects/fresh_eggs/dailies_v1.mp4
"""
from __future__ import annotations

import argparse
import glob
import json
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import qc_clip  # noqa: E402


def load_font(size: int, mono: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\lucon.ttf"]
        if mono
        else [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def read_sibling_workflow_meta(video: Path) -> dict:
    """Inspect sibling <clip>.json (ComfyUI API workflow) for stack/seed metadata."""
    meta = {"seed": "?", "unet": "?", "lora": "none", "steps": "?", "sampler": "?", "sparse": "off", "vae": "?"}
    jpath = video.with_suffix(".json")
    if not jpath.exists():
        return meta
    try:
        wf = json.loads(jpath.read_text(encoding="utf-8"))
    except Exception:
        return meta

    for node in wf.values():
        if not isinstance(node, dict):
            continue
        ct = node.get("class_type", "")
        inp = node.get("inputs", {})
        if ct in ("UNETLoader", "UnetLoaderGGUF") and "unet_name" in inp:
            meta["unet"] = Path(str(inp["unet_name"])).stem
        elif ct == "LoraLoaderModelOnly" and "lora_name" in inp:
            meta["lora"] = Path(str(inp["lora_name"])).stem
        elif ct == "KSamplerSelect" and "sampler_name" in inp:
            meta["sampler"] = str(inp["sampler_name"])
        elif ct == "ManualSigmas" and "sigmas" in inp:
            parts = [p for p in str(inp["sigmas"]).split(",") if p.strip()]
            meta["steps"] = str(max(1, len(parts) - 1))
        elif ct == "BasicScheduler" and "steps" in inp:
            meta["steps"] = str(inp["steps"])
        elif ct == "RandomNoise" and "noise_seed" in inp:
            meta["seed"] = str(inp["noise_seed"])
        elif ct == "BlockSparseAttention":
            sel = inp.get("selection", "on")
            tau = inp.get("selection.tau")
            meta["sparse"] = f"{sel} (tau={tau})" if tau is not None else str(sel)
        elif ct == "VAELoader" and "vae_name" in inp:
            vname = str(inp["vae_name"])
            if "audio" not in vname.lower():
                meta["vae"] = Path(vname).stem
    return meta


def shorten(name: str, max_len: int = 44) -> str:
    return name if len(name) <= max_len else name[: max_len - 3] + "..."


def render_slate_png(
    out_path: Path,
    idx: int,
    total: int,
    rep: dict,
    wf_meta: dict,
    thumb_img: Image.Image | None,
    width: int,
    height: int,
) -> None:
    img = Image.new("RGB", (width, height), (18, 20, 26))
    draw = ImageDraw.Draw(img)

    f_tag = load_font(max(14, height // 30), mono=True)
    f_title = load_font(max(20, height // 20), mono=False)
    f_body = load_font(max(13, height // 34), mono=True)

    pad = max(24, width // 28)
    # Accent bar
    draw.rectangle([0, 0, width, 6], fill=(76, 154, 255))

    y = pad
    draw.text((pad, y), f"TAKE {idx:02d} / {total:02d}   |   {rep['width']}x{rep['height']} @ {rep['fps']:.0f}fps   |   {rep['nb_frames']}f ({rep['duration']:.2f}s)", fill=(130, 185, 255), font=f_tag)
    y += int(height * 0.07)

    draw.text((pad, y), shorten(rep["name"], 46), fill=(245, 247, 250), font=f_title)
    y += int(height * 0.09)

    draw.line([(pad, y), (width - pad, y)], fill=(55, 62, 78), width=1)
    y += 14

    m = rep["motion"]
    aud = rep["audio"] or {}
    onset_str = (
        f"{aud['first_active_s']:.2f}s -> {aud['last_active_s']:.2f}s"
        if aud.get("first_active_s") is not None
        else "silent"
    )
    lines = [
        f"DiT:     {shorten(wf_meta['unet'], 42)}",
        f"LoRA:    {shorten(wf_meta['lora'], 42)}",
        f"Sampler: {wf_meta['steps']} steps ({wf_meta['sampler']}) | Sparse: {wf_meta['sparse']}",
        f"Seed:    {wf_meta['seed']}",
        f"Motion:  PSNR med {m['median_db']} dB | acting {m['acting_steps']}/{m['n_steps']} | cuts {len(m['cut_times'])}",
        f"Audio:   mean {aud.get('mean_db')} dB | peak {aud.get('max_db')} dB | active {onset_str}",
    ]

    text_max_x = width - pad
    if thumb_img is not None:
        tw = int(width * 0.30)
        th = int(round(tw * thumb_img.height / max(1, thumb_img.width)))
        tx = width - pad - tw
        ty = y
        thumb_resized = thumb_img.resize((tw, th), Image.Resampling.LANCZOS)
        draw.rectangle([tx - 2, ty - 2, tx + tw + 2, ty + th + 2], outline=(90, 100, 120), width=2)
        img.paste(thumb_resized, (tx, ty))
        text_max_x = tx - 16

    line_h = max(20, height // 24)
    wrap_chars = max(32, int((text_max_x - pad) / max(7, (height // 34) * 0.6)))
    for line in lines:
        for wrapped in textwrap.wrap(line, width=wrap_chars) or [line]:
            draw.text((pad, y), wrapped, fill=(215, 222, 232), font=f_body)
            y += line_h
        y += 2

    if rep["warnings"]:
        y += 8
        draw.text((pad, y), "QC FLAGS:", fill=(255, 196, 86), font=f_tag)
        y += line_h
        for w in rep["warnings"][:3]:
            for wrapped in textwrap.wrap(f"! {w}", width=max(44, width // 11)):
                draw.text((pad, y), wrapped, fill=(255, 165, 105), font=f_body)
                y += line_h
    else:
        y += 10
        draw.text((pad, y), "QC: PASS (no automatic flags — verify playback for prop/lip motion)", fill=(110, 224, 155), font=f_body)

    img.save(out_path)


def render_burnin_png(out_path: Path, idx: int, rep: dict, wf_meta: dict, width: int, height: int) -> None:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(max(13, height // 36), mono=True)
    m = rep["motion"]
    label = f" #{idx:02d} {shorten(rep['name'], 34)} | seed={wf_meta['seed']} | med {m['median_db']} dB ({m['acting_steps']}/{m['n_steps']} act) "
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x0, y0 = 10, 10
    draw.rectangle([x0, y0, x0 + tw + 12, y0 + th + 10], fill=(12, 14, 18, 175))
    draw.text((x0 + 6, y0 + 4), label, fill=(240, 244, 248, 245), font=font)
    overlay.save(out_path)


def expand_inputs(raw_inputs: list[str]) -> list[Path]:
    clips: list[Path] = []
    for item in raw_inputs:
        p = Path(item)
        if p.is_dir():
            clips.extend(sorted(p.glob("*.mp4")))
        elif any(ch in item for ch in ("*", "?")):
            clips.extend(sorted(Path(m) for m in glob.glob(item) if m.lower().endswith((".mp4", ".mov", ".mkv"))))
        elif p.exists():
            clips.append(p)
        else:
            raise FileNotFoundError(f"Input not found: {item}")
    # Deduplicate preserving order
    seen: set[Path] = set()
    unique: list[Path] = []
    for c in clips:
        rc = c.resolve()
        if rc not in seen:
            seen.add(rc)
            unique.append(c)
    return unique


def extract_mid_thumb(ffmpeg: str, video: Path, dur: float) -> Image.Image | None:
    t = max(0.0, dur * 0.45)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp_png = Path(tf.name)
    try:
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(tmp_png)],
            check=True,
        )
        img = Image.open(tmp_png).convert("RGB")
        img.load()
        return img
    except Exception:
        return None
    finally:
        tmp_png.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Pure-CPU dailies reel & triage notes generator")
    parser.add_argument("inputs", nargs="+", help="MP4 clips, globs, or folder(s)")
    parser.add_argument("--out", type=Path, required=True, help="Output dailies review MP4")
    parser.add_argument("--notes", type=Path, default=None, help="Output markdown triage sheet (default: <out>_notes.md)")
    parser.add_argument("--width", type=int, default=0, help="Target width (default: match first clip)")
    parser.add_argument("--height", type=int, default=0, help="Target height (default: match first clip)")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--slate-sec", type=float, default=1.5, help="Slate card duration in seconds (0 to disable)")
    parser.add_argument("--no-burnin", action="store_true", help="Disable top-left corner burn-in overlay during playback")
    args = parser.parse_args()

    clips = expand_inputs(args.inputs)
    if not clips:
        print("ERROR: No video clips found.", file=sys.stderr)
        return 1

    ffmpeg = qc_clip.find_bin(qc_clip.DEFAULT_FFMPEG, "ffmpeg")
    records: list[tuple[Path, dict, dict]] = []
    for clip in clips:
        rep = qc_clip.inspect_clip(clip, make_sheet=False)
        wf_meta = read_sibling_workflow_meta(clip)
        records.append((clip, rep, wf_meta))

    width = args.width or records[0][1]["width"]
    height = args.height or records[0][1]["height"]
    width += width % 2
    height += height % 2

    args.out.parent.mkdir(parents=True, exist_ok=True)
    seg_files: list[Path] = []

    with tempfile.TemporaryDirectory(prefix="make_dailies_") as td:
        td_path = Path(td)
        for idx, (clip, rep, wf_meta) in enumerate(records, start=1):
            # 1. Slate segment
            if args.slate_sec > 0:
                slate_png = td_path / f"slate_{idx:03d}.png"
                slate_mp4 = td_path / f"seg_{idx:03d}_a_slate.mp4"
                thumb = extract_mid_thumb(ffmpeg, clip, rep["duration"])
                render_slate_png(slate_png, idx, len(records), rep, wf_meta, thumb, width, height)
                subprocess.check_call(
                    [
                        ffmpeg, "-y", "-v", "error",
                        "-loop", "1", "-t", f"{args.slate_sec:.3f}", "-i", str(slate_png),
                        "-f", "lavfi", "-t", f"{args.slate_sec:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                        "-r", str(args.fps), "-pix_fmt", "yuv420p",
                        "-c:v", "libopenh264", "-b:v", "6M",
                        "-c:a", "aac", "-b:a", "192k",
                        "-shortest", str(slate_mp4),
                    ]
                )
                seg_files.append(slate_mp4)

            # 2. Normalized clip segment (with optional burn-in overlay)
            clip_mp4 = td_path / f"seg_{idx:03d}_b_clip.mp4"
            v_scale = (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={args.fps},setsar=1"
            )
            cmd = [ffmpeg, "-y", "-v", "error", "-i", str(clip)]
            if not args.no_burnin:
                burn_png = td_path / f"burn_{idx:03d}.png"
                render_burnin_png(burn_png, idx, rep, wf_meta, width, height)
                cmd += ["-i", str(burn_png)]
                v_filter = f"[0:v]{v_scale}[base];[base][1:v]overlay=0:0[vout]"
                v_map = "[vout]"
            else:
                v_filter = f"[0:v]{v_scale}[vout]"
                v_map = "[vout]"

            if rep["has_audio"]:
                a_filter = ";[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[aout]"
                cmd += ["-filter_complex", v_filter + a_filter, "-map", v_map, "-map", "[aout]"]
            else:
                cmd += [
                    "-f", "lavfi", "-t", f"{rep['duration']:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-filter_complex", v_filter, "-map", v_map, "-map", f"{2 if not args.no_burnin else 1}:a",
                    "-shortest",
                ]

            cmd += [
                "-map_metadata", "-1",
                "-c:v", "libopenh264", "-b:v", "8M", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                str(clip_mp4),
            ]
            subprocess.check_call(cmd)
            seg_files.append(clip_mp4)

        concat_list = td_path / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{str(p).replace(chr(39), chr(39)*2)}'" for p in seg_files) + "\n",
            encoding="utf-8",
        )
        subprocess.check_call(
            [
                ffmpeg, "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_list),
                "-c", "copy", "-movflags", "+faststart",
                str(args.out),
            ]
        )

    notes_path = args.notes or args.out.with_name(args.out.stem + "_notes.md")
    md_lines = [
        f"# Dailies Review Sheet — `{args.out.name}`",
        "",
        f"- **Clips:** {len(records)} | **Format:** `{width}x{height}` @ `{args.fps} fps` | **Slate:** `{args.slate_sec}s`",
        "",
        "| # | Clip | Stack | Seed | PSNR Med / Act | Audio (Mean / Onset) | Auto QC | Playback Verdict |",
        "| :-: | :--- | :--- | :---: | :---: | :---: | :--- | :--- |",
    ]
    for idx, (clip, rep, wf_meta) in enumerate(records, start=1):
        m = rep["motion"]
        aud = rep["audio"] or {}
        onset = f"{aud['first_active_s']:.2f}s" if aud.get("first_active_s") is not None else "silent"
        stack = f"`{shorten(wf_meta['unet'], 22)}` / {wf_meta['steps']}st `{wf_meta['sampler']}`"
        if wf_meta["sparse"] != "off":
            stack += f" / `{wf_meta['sparse']}`"
        qc_str = "; ".join(rep["warnings"]) if rep["warnings"] else "OK"
        md_lines.append(
            f"| {idx:02d} | `{clip.name}` | {stack} | `{wf_meta['seed']}` | "
            f"`{m['median_db']} dB` ({m['acting_steps']}/{m['n_steps']}) | "
            f"`{aud.get('mean_db')} dB` / {onset} | {qc_str} | _(watch & mark)_ |"
        )
    notes_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Created dailies reel ({len(records)} takes) -> {args.out}")
    print(f"Created triage notes -> {notes_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
