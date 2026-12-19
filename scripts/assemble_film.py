"""Pure-CPU Stage-4 Film Assembly & Loudness Leveling Tool (MiniMax H3 / Videogen).

Solves H3's recurring multi-clip assembly issues on pure CPU (zero GPU load):
1. Per-clip loudness leveling: automatically brings quiet dialogue/child voices up to target
   LUFS (default -14.0 LUFS online / -23.0 broadcast) with a -2.0 dBFS soft limiter, while
   intelligently keeping silent listening cutaways (below --speech-threshold-db) quiet instead
   of boosting room-tone hiss!
2. Micro-fades (--edge-fade-ms, default 15 ms) at every cut boundary to prevent audio clicks.
3. Optional continuous room-tone bed (--room-tone shared_room_tone_10s.wav) mixed gently
   underneath the full timeline so hard cuts never drop into sterile digital silence.
4. Optional per-clip trimming (`clip.mp4@0.2:3.4`), optional pure monochrome (`--bw` via
   `hue=s=0`), clean H.264 (`libopenh264`, `-b:v 8M`, `yuv420p`) + 48 kHz stereo AAC export,
   and stripped ComfyUI metadata (`-map_metadata -1`).

Usage:
    python scripts/assemble_film.py clip1.mp4 clip2.mp4 --out final_cut.mp4
    python scripts/assemble_film.py clip1.mp4@0.0:3.5 clip2.mp4 --bw --target-lufs -14 --room-tone ComfyUI/ComfyUI/input/shared_room_tone_10s.wav --out final_bw.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import qc_clip  # noqa: E402


def parse_clip_spec(spec: str) -> tuple[Path, float | None, float | None]:
    """Parse 'path/to/clip.mp4' or 'path/to/clip.mp4@start:end'."""
    if "@" in spec:
        path_part, trim_part = spec.rsplit("@", 1)
        if ":" in trim_part:
            s_str, e_str = trim_part.split(":", 1)
            start = float(s_str) if s_str.strip() else None
            end = float(e_str) if e_str.strip() else None
            return Path(path_part), start, end
    return Path(spec), None, None


def measure_audio_stats(ffmpeg: str, video: Path, start: float | None, end: float | None) -> dict:
    cmd = [ffmpeg, "-v", "info"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    if end is not None:
        cmd += ["-to", f"{end:.3f}"]
    cmd += ["-i", str(video), "-af", "volumedetect,loudnorm=I=-14:TP=-2:LRA=11:print_format=json", "-f", "null", "-"]
    proc = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    log = proc.stderr or ""
    mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", log)
    max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", log)
    ln_json: dict = {}
    jm = re.search(r"\{\s*\"input_i\".*?\}", log, re.S)
    if jm:
        try:
            ln_json = json.loads(jm.group(0))
        except Exception:
            ln_json = {}
    return {
        "mean_db": float(mean_m.group(1)) if mean_m else None,
        "max_db": float(max_m.group(1)) if max_m else None,
        "loudnorm": ln_json,
    }


def db_to_linear(db: float) -> float:
    return 10.0 ** (db / 20.0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Pure-CPU Stage-4 film assembler with smart loudness leveling & room-tone bed")
    parser.add_argument("clips", nargs="+", help="Ordered clips (optional trim syntax: clip.mp4@start:end)")
    parser.add_argument("--out", type=Path, required=True, help="Final output MP4 path")
    parser.add_argument("--width", type=int, default=0, help="Output width (default: match first clip)")
    parser.add_argument("--height", type=int, default=0, help="Output height (default: match first clip)")
    parser.add_argument("--fps", type=int, default=24, help="Output frame rate (default: 24)")
    parser.add_argument("--bw", action="store_true", help="Apply pure monochrome (hue=s=0) pass")
    parser.add_argument("--target-lufs", type=float, default=-14.0, help="Target integrated LUFS for dialogue clips (default: -14.0)")
    parser.add_argument("--limiter-db", type=float, default=-2.0, help="True-peak soft-limiter ceiling in dBFS (default: -2.0)")
    parser.add_argument("--speech-threshold-db", type=float, default=-42.0, help="Clips below this mean dB are treated as silent cutaways (not boosted)")
    parser.add_argument("--silent-target-db", type=float, default=-54.0, help="Target mean dB for silent cutaway clips (default: -54.0)")
    parser.add_argument("--max-gain-db", type=float, default=16.0, help="Safety cap on per-clip upward gain (default: +16 dB)")
    parser.add_argument("--edge-fade-ms", type=float, default=15.0, help="Audio micro-fade at each cut boundary in ms (default: 15)")
    parser.add_argument("--room-tone", type=Path, default=None, help="Optional continuous quiet room-tone WAV mixed under full edit")
    parser.add_argument("--room-tone-db", type=float, default=-54.0, help="Target mean dB for continuous room-tone bed (default: -54.0)")
    parser.add_argument("--bitrate", default="8M", help="Video bitrate for libopenh264 (default: 8M)")
    args = parser.parse_args()

    ffmpeg = qc_clip.find_bin(qc_clip.DEFAULT_FFMPEG, "ffmpeg")
    ffprobe = qc_clip.find_bin(qc_clip.DEFAULT_FFPROBE, "ffprobe")

    parsed = [parse_clip_spec(c) for c in args.clips]
    for p, _, _ in parsed:
        if not p.exists():
            print(f"ERROR: Clip not found: {p}", file=sys.stderr)
            return 1
    if args.room_tone and not args.room_tone.exists():
        print(f"ERROR: Room-tone WAV not found: {args.room_tone}", file=sys.stderr)
        return 1

    first_meta = qc_clip.probe_clip(ffprobe, parsed[0][0])
    v0 = next(s for s in first_meta["streams"] if s.get("codec_type") == "video")
    width = args.width or int(v0["width"])
    height = args.height or int(v0["height"])
    width += width % 2
    height += height % 2

    limiter_lin = min(1.0, max(0.0625, db_to_linear(args.limiter_db)))
    fade_s = max(0.0, args.edge_fade_ms / 1000.0)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    seg_files: list[Path] = []
    total_dur = 0.0

    with tempfile.TemporaryDirectory(prefix="assemble_film_") as td:
        td_path = Path(td)
        for idx, (clip, t_start, t_end) in enumerate(parsed, start=1):
            meta = qc_clip.probe_clip(ffprobe, clip)
            astream = next((s for s in meta["streams"] if s.get("codec_type") == "audio"), None)
            raw_dur = float(meta.get("format", {}).get("duration") or 0.0)
            eff_start = t_start or 0.0
            eff_end = min(t_end, raw_dur) if t_end is not None else raw_dur
            eff_dur = max(0.1, eff_end - eff_start)
            total_dur += eff_dur

            v_filters = [
                f"scale={width}:{height}:force_original_aspect_ratio=decrease",
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
                f"fps={args.fps}",
                "setsar=1",
            ]
            if args.bw:
                v_filters.append("hue=s=0")

            a_filters = ["aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"]
            mode_tag = "no-audio"
            if astream:
                stats = measure_audio_stats(ffmpeg, clip, t_start, t_end)
                mean_db = stats["mean_db"]
                ln = stats["loudnorm"]
                if mean_db is None or mean_db < args.speech_threshold_db:
                    # Silent cutaway: keep gently attenuated instead of boosting hiss!
                    mode_tag = f"silent-cutaway (mean {mean_db} dB -> keep quiet)"
                    if mean_db is not None and mean_db > args.silent_target_db:
                        adj = args.silent_target_db - mean_db
                        a_filters.append(f"volume={adj:.2f}dB")
                else:
                    # Dialogue / active clip: level toward target LUFS with soft limiter
                    in_i_str = str(ln.get("input_i", ""))
                    in_i = float(in_i_str) if in_i_str and in_i_str != "-inf" else None
                    if in_i is not None and math.isfinite(in_i):
                        gain = max(-18.0, min(args.max_gain_db, args.target_lufs - in_i))
                        mode_tag = f"dialogue (in {in_i:.1f} LUFS -> {gain:+.1f} dB, lim {args.limiter_db:.1f} dBFS)"
                        a_filters.append(f"volume={gain:.2f}dB")
                    else:
                        gain = max(-18.0, min(args.max_gain_db, args.target_lufs - mean_db))
                        mode_tag = f"dialogue-rms (mean {mean_db:.1f} dB -> {gain:+.1f} dB)"
                        a_filters.append(f"volume={gain:.2f}dB")
                    a_filters.append(f"alimiter=limit={limiter_lin:.4f}:attack=5:release=50:level=disabled")

                if fade_s > 0 and eff_dur > fade_s * 3:
                    a_filters.append(f"afade=t=in:st=0:d={fade_s:.4f}")
                    a_filters.append(f"afade=t=out:st={max(0.0, eff_dur - fade_s):.4f}:d={fade_s:.4f}")

            print(f"[{idx:02d}/{len(parsed):02d}] {clip.name} ({eff_dur:.2f}s) | {mode_tag}")

            seg_out = td_path / f"seg_{idx:03d}.mp4"
            cmd = [ffmpeg, "-y", "-v", "error"]
            if t_start is not None:
                cmd += ["-ss", f"{t_start:.3f}"]
            if t_end is not None:
                cmd += ["-to", f"{t_end:.3f}"]
            cmd += ["-i", str(clip)]

            if astream:
                cmd += ["-vf", ",".join(v_filters), "-af", ",".join(a_filters)]
            else:
                cmd += [
                    "-f", "lavfi", "-t", f"{eff_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-vf", ",".join(v_filters),
                    "-map", "0:v", "-map", "1:a", "-shortest",
                ]

            cmd += [
                "-map_metadata", "-1",
                "-c:v", "libopenh264", "-b:v", args.bitrate, "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                str(seg_out),
            ]
            subprocess.check_call(cmd)
            seg_files.append(seg_out)

        concat_list = td_path / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{str(p).replace(chr(39), chr(39)*2)}'" for p in seg_files) + "\n",
            encoding="utf-8",
        )

        if args.room_tone:
            # Concatenate video+audio to intermediate, then mix looped room-tone bed cleanly under the full timeline
            raw_concat = td_path / "raw_concat.mp4"
            subprocess.check_call(
                [ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(raw_concat)]
            )
            rt_stats = measure_audio_stats(ffmpeg, args.room_tone, None, None)
            rt_mean = rt_stats["mean_db"] if rt_stats["mean_db"] is not None else -55.0
            rt_gain = args.room_tone_db - rt_mean
            subprocess.check_call(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-i", str(raw_concat),
                    "-stream_loop", "-1", "-i", str(args.room_tone),
                    "-filter_complex",
                    (
                        f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                        f"volume={rt_gain:.2f}dB[bed];"
                        f"[0:a][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                        f"alimiter=limit={limiter_lin:.4f}:attack=5:release=50:level=disabled[aout]"
                    ),
                    "-map", "0:v", "-map", "[aout]",
                    "-map_metadata", "-1",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart",
                    str(args.out),
                ]
            )
        else:
            subprocess.check_call(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-f", "concat", "-safe", "0", "-i", str(concat_list),
                    "-c", "copy", "-movflags", "+faststart",
                    str(args.out),
                ]
            )

    final_stats = measure_audio_stats(ffmpeg, args.out, None, None)
    print(
        f"Assembled {len(parsed)} clips ({total_dur:.2f}s, {width}x{height} @ {args.fps}fps) -> {args.out}\n"
        f"Final audio: mean={final_stats['mean_db']} dB | peak={final_stats['max_db']} dB | "
        f"integrated={final_stats['loudnorm'].get('input_i', '?')} LUFS"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
