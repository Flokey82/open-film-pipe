"""MiniMax H3 Pre-Flight Prompt Linter & Living-Character Prompt Helpers.

Implements empirically verified MiniMax H3 rules from:
- workflows/production_learnings.md
- workflows/roycho87_minimax_h3_guide.md
- workflows/minimax_h3_advanced_playbook.md

Usable both as an imported library (from minimax_h3_ref2va_audio.py / minimax_h3_video.py)
and as a standalone CLI:
    python scripts/h3_prompt_lint.py --mode ref2va --length 90 --ref-images 1 --ref-audios 1 --prompt "..."
    python scripts/h3_prompt_lint.py --print-preset seated_dialogue
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# AV-aligned frame counts: both (n - 5) % 17 == 0 (17k+5 video blocks) and n % 3 == 0 (40Hz audio grid)
AV_ALIGNED_LENGTHS = [39, 90, 141, 192, 243, 294, 345]

IDLE_LIFE_PRESETS: dict[str, str] = {
    "seated_dialogue": (
        "Throughout the shot, the character has subtle, continuous living motion: gentle chest breathing "
        "with a slight natural rise and fall of the shoulders, occasional unhurried blinks, tiny involuntary "
        "eye micro-shifts, minor posture weight adjustments, and light organic finger shifts while resting "
        "or holding props, so not a single frame looks frozen. While speaking, the entire face engages "
        "together naturally — eyebrows lifting lightly, head tilting or nodding subtly in rhythm with the "
        "words, and cheeks and jaw moving organically together."
    ),
    "seated_listening": (
        "Throughout the shot, the listener maintains a calm, living presence with lips gently closed and "
        "silent: steady quiet chest breathing with slight shoulder rise and fall, natural unhurried blinks, "
        "attentive gaze tracking the speaker horizontally at seated eye height, subtle weight settling, "
        "and relaxed hands making a tiny natural finger adjustment on the table or prop."
    ),
    "standing_natural": (
        "Throughout the shot, the character exhibits subtle living motion: steady chest breathing with gentle "
        "shoulder movement, a slight natural weight shift between feet, occasional unhurried blinks, tiny "
        "gaze micro-adjustments, and relaxed fingers shifting slightly so the posture never looks frozen."
    ),
    "emotional_cu": (
        "In this close-up, emotion registers in the eyes first before any small shift of the head or lips; "
        "keep micro-motion quiet and restrained with steady shallow chest breathing, one natural blink, and "
        "smooth natural facial skin without exaggerated grimacing."
    ),
}

# Empirically safe negative phrases that should NOT trigger pink-elephant warnings
SAFE_NEGATIVE_PHRASES = (
    "no one speaks",
    "no camera movement whatsoever",
    "no camera movement",
    "no writing anywhere",
    "without copying",
    "zero color tint",
    "no color tint",
    "no borders",
    "no vertical dividing lines",
    "no dividing lines",
    "no panels",
    "no extra",
    "not a single frame",
    "never looks into the lens",
    "never bends backwards",
    "never goes past",
    "without exaggerated",
    "no teeth",
    "no part of the eye",
)

# Mood words that should NOT appear inside acoustic voice timbre descriptions
VOICE_MOOD_WORDS = (
    "calm", "angry", "frightened", "scared", "sad", "happy", "excited",
    "nervous", "anxious", "furious", "cheerful", "terrified", "annoyed",
)

# Camera defensive ban lists that empirically cause drift & delayed cuts
CAMERA_BAN_TRIGGERS = (
    "no push in", "no push-in", "no zoom", "no dissolve", "no blur",
    "no intermediate framing", "no pan", "no tilt", "no tracking",
)

CONTRAST_CREEP_WORDS = ("sharp", "crisp", "saturated", "bright highlights")


@dataclass
class LintResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def nearest_av_aligned(length: int) -> int:
    return min(AV_ALIGNED_LENGTHS, key=lambda v: abs(v - length))


def build_fl2va_header(length: int, has_last_frame: bool = False, last_shot: int = 1) -> str:
    """Return the exact Line-1 alignment header expected by MiniMax H3 FL2VA/I2VA."""
    duration = length / 24.0
    if has_last_frame:
        return (
            f"How the reference pictures align with the target video — "
            f"Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
            f"Picture 2 (from Shot {last_shot}) aligns with the {duration:.2f}-second mark of the target video."
        )
    return (
        "For the target video, at 0.00 seconds into the target video, "
        "<Picture 1> (from [Shot 1]) is fully referenced."
    )


def inject_idle_life(prompt: str, preset: str) -> str:
    """Insert an idle-life noise-floor paragraph into detailed_description (or start of prompt)."""
    block = IDLE_LIFE_PRESETS.get(preset)
    if not block:
        raise ValueError(f"Unknown idle-life preset '{preset}'. Choices: {sorted(IDLE_LIFE_PRESETS)}")
    if block[:40].lower() in prompt.lower():
        return prompt
    marker = re.search(r"(?im)^(\[Shot 1\]\s*)", prompt)
    if marker:
        idx = marker.end()
        return prompt[:idx] + block + " " + prompt[idx:]
    return block + "\n\n" + prompt


def extract_dialogue_spans(prompt: str) -> list[tuple[str, str]]:
    """Return list of (language, text) tuples from <d>[Lang] ...</d> tags."""
    matches = re.findall(r"<d>\s*(?:\[([^\]]+)\])?\s*(.*?)</d>", prompt, flags=re.DOTALL | re.IGNORECASE)
    return [(lang.strip(), txt.strip()) for lang, txt in matches]


def strip_dialogue_tags(prompt: str) -> str:
    """Remove '(Sx) ... says...: <d>...</d>' spans so we can inspect non-dialogue prose for meta-speech leaks."""
    # Remove <d>...</d> and immediately preceding standard attribution verbs
    cleaned = re.sub(r"<d>.*?</d>", " ", prompt, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(
        r"(?:\(S\d+(?:,S\d+)*\))[^.\n]{0,80}?\b(?:says|asks|replies|answers|whispers|shouts|mutters|speaks)\b[^.\n]{0,40}?:?",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned


def lint_prompt(
    prompt: str,
    mode: str = "ref2va",
    length: int = 90,
    ref_images: int = 0,
    ref_audios: int = 0,
    ref_videos: int = 0,
    has_last_frame: bool = False,
    is_continuation: bool = False,
    check_contrast_creep: bool = False,
) -> LintResult:
    """Validate a MiniMax H3 prompt + generation parameters against empirical production rules."""
    res = LintResult()
    lower = prompt.lower()
    duration_s = length / 24.0

    # 1. AV-aligned frame grid check
    if (length - 5) % 17 != 0:
        res.errors.append(
            f"Frame length {length} violates H3's 17k+5 video block grid. "
            f"Use an AV-aligned length (nearest: {nearest_av_aligned(length)}; valid: {AV_ALIGNED_LENGTHS})."
        )
    elif length % 3 != 0:
        res.warnings.append(
            f"Frame length {length} is on the 17k+5 video grid but NOT a multiple of 3 "
            f"(40Hz audio grid drift risk). Prefer {nearest_av_aligned(length)} ({AV_ALIGNED_LENGTHS})."
        )
    else:
        res.info.append(f"Frame grid OK: {length}f = {duration_s:.3f}s @ 24 fps (AV-aligned).")

    # 2. Mode-specific structural checks
    if mode in ("fl2va", "i2va"):
        first_line = prompt.strip().splitlines()[0] if prompt.strip() else ""
        if "aligns with" not in first_line and "0.00 seconds into the target video" not in first_line:
            res.warnings.append(
                "FL2VA/I2VA prompt is missing the official Line-1 alignment header "
                "(ComfyUI does not auto-emit it). Suggested Line 1:\n  "
                + build_fl2va_header(length, has_last_frame=has_last_frame)
            )
    elif mode == "ref2va":
        if re.search(r"(?im)^retention\s*:", prompt) and not re.search(r"(?im)^retention_analysis\s*:", prompt):
            res.errors.append("Found 'retention:' instead of required section name 'retention_analysis:'.")
        required_sections = [
            "subject_definitions:",
            "summary:",
            "retention_analysis:",
            "detailed_description:",
            "overall_soundscape:",
            "non_diegetic_music:",
        ]
        missing = [sec for sec in required_sections if sec not in lower]
        if missing:
            res.warnings.append(
                f"Ref2VA prompt missing standard section(s): {', '.join(missing)}. "
                "Note: omitting 'non_diegetic_music: N/A' causes H3 to hallucinate background score."
            )

        # Check standalone <Picture N> in retention_analysis (identity duplication pitfall)
        ret_match = re.search(
            r"(?is)retention_analysis:\s*(.*?)(?:\n\s*(?:detailed_description|overall_soundscape|non_diegetic_music):|\Z)",
            prompt,
        )
        if ret_match:
            ret_body = ret_match.group(1)
            pic_lines = re.findall(r"(?im)^.*<Picture\s+(\d+)>.*$", ret_body)
            for line_match in re.finditer(r"(?im)^(.*<Picture\s+\d+>.*)$", ret_body):
                ln = line_match.group(1).strip()
                if not any(k in ln.lower() for k in ("frame", "anchor", "composition", "keyframe", "first", "last", "start", "end")):
                    res.warnings.append(
                        f"Standalone <Picture> line in retention_analysis without frame-anchor role: '{ln}'. "
                        "Keep character/costume/scene identity inside <Subject N> only."
                    )

    # 3. Always ensure non_diegetic_music is explicit (both modes)
    if "non_diegetic_music:" not in lower:
        res.warnings.append(
            "No 'non_diegetic_music:' field found — H3 often hallucinates background score unless "
            "'non_diegetic_music: N/A' is stated explicitly."
        )

    # 4. Reference tag vs wired slot count checks
    pic_nums = sorted({int(n) for n in re.findall(r"<Picture\s+(\d+)>", prompt)})
    aud_nums = sorted({int(n) for n in re.findall(r"<Audio\s+(\d+)>", prompt)})
    vid_nums = sorted({int(n) for n in re.findall(r"<Video\s+(\d+)>", prompt)})
    if mode == "ref2va":
        if pic_nums and max(pic_nums) > ref_images:
            res.errors.append(f"Prompt cites <Picture {max(pic_nums)}> but only {ref_images} ref_image(s) wired.")
        if ref_images > 0 and not pic_nums:
            res.warnings.append(f"{ref_images} ref_image(s) wired but prompt never cites <Picture 1>.")
        if aud_nums and max(aud_nums) > ref_audios:
            res.errors.append(f"Prompt cites <Audio {max(aud_nums)}> but only {ref_audios} ref_audio(s) wired.")
        if vid_nums and max(vid_nums) > ref_videos:
            res.errors.append(f"Prompt cites <Video {max(vid_nums)}> but only {ref_videos} ref_video(s) wired.")

    # 5. 4-Section <Audio N> voice binding check
    if ref_audios > 0:
        missing_audio_places = []
        sec_patterns = {
            "subject_definitions": r"(?is)subject_definitions:(.*?)(?:\n\s*summary:|\Z)",
            "summary": r"(?is)summary:(.*?)(?:\n\s*retention_analysis:|\Z)",
            "retention_analysis": r"(?is)retention_analysis:(.*?)(?:\n\s*detailed_description:|\Z)",
            "detailed_description": r"(?is)detailed_description:(.*?)(?:\n\s*overall_soundscape:|\Z)",
        }
        for sec_name, pat in sec_patterns.items():
            m = re.search(pat, prompt)
            if m:
                body = m.group(1)
                if sec_name == "summary":
                    if "audio reference" not in body.lower() and "audio reuse" not in body.lower():
                        missing_audio_places.append("summary ('audio reference')")
                elif "<audio" not in body.lower():
                    missing_audio_places.append(sec_name)
        if missing_audio_places:
            res.warnings.append(
                "4-section <Audio 1> voice binding incomplete — missing in: "
                + ", ".join(missing_audio_places)
                + " (Filmworkbench blind tests: 3/3 wins when bound in all 4 sections)."
            )
        # Check for mood words inside acoustic voice timbre descriptions
        for m in re.finditer(r"voice[^.\n]{0,60}", lower):
            chunk = m.group(0)
            bad_moods = [w for w in VOICE_MOOD_WORDS if re.search(rf"\b{w}\b", chunk)]
            if bad_moods:
                res.warnings.append(
                    f"Voice description contains mood word(s) {bad_moods} in '{chunk.strip()}' — "
                    "keep fixed voice descriptions acoustic-only (e.g. 'low, warm, slightly raspy') so they don't fight scene emotion."
                )

    # 6. Dialogue timing budget, continuation traps & meta-speech leaks
    dialogues = extract_dialogue_spans(prompt)
    if dialogues:
        total_words = sum(len(re.findall(r"\b[\w']+\b", txt)) for _, txt in dialogues)
        speakers = re.findall(r"\(S\d+(?:,S\d+)*\)", prompt)
        speaker_changes = max(0, len(speakers) - 1)
        start_s = 5.0 if is_continuation else 0.5
        est_s = start_s + (total_words * 0.28) + (1.2 * speaker_changes) + 1.0
        safe_usable_s = max(0.0, duration_s - 1.3)  # 1.3s tail-collapse margin
        res.info.append(
            f"Dialogue budget: {total_words} words, {len(dialogues)} line(s) → "
            f"est. {est_s:.1f}s needed vs {safe_usable_s:.1f}s usable ({duration_s:.2f}s total - 1.3s tail)."
        )
        if est_s > duration_s:
            res.warnings.append(
                f"Dialogue likely overcrowded: {total_words} words (~{est_s:.1f}s) exceeds {duration_s:.2f}s clip. "
                "Trim words or bump length to the next AV-aligned grid step."
            )
        elif duration_s - est_s > 2.8 and len(dialogues) == 1:
            res.warnings.append(
                f"Short dialogue (~{est_s:.1f}s) inside {duration_s:.2f}s clip leaves >2.8s slack — "
                "H3 may loop/repeat the line unless post-speech time is filled with an explicit quiet physical activity (or shorten the clip)."
            )

        for lang, txt in dialogues:
            if not lang:
                res.warnings.append(f"Dialogue tag missing [Language] prefix inside <d>: '{txt[:40]}'")
            if re.match(r"^(?:and|but|so)\b", txt.strip(), flags=re.IGNORECASE):
                res.warnings.append(
                    f"Dialogue starts with continuation word ('{txt[:25]}...') — "
                    "H3 may invent garbled false-start speech before it."
                )

        # Check meta-speech leaks outside <d>
        non_dlg = strip_dialogue_tags(prompt)
        meta_hits = re.findall(
            r"[^.\n]{0,35}\b(?:sentence|one sentence|this line|a word|not say|doesn't say|does not say)\b[^.\n]{0,35}",
            non_dlg,
            flags=re.IGNORECASE,
        )
        for mh in meta_hits:
            res.warnings.append(
                f"Meta-speech leak risk outside <d>: '{mh.strip()}' — "
                "in shots with <d>, non-dialogue words about 'saying/sentence/word/line' can be spoken aloud."
            )
    else:
        # Silent shot checks
        if re.search(r"lips\s+parted\s+as\s+if\s+about\s+to\s+speak", lower):
            res.warnings.append(
                "'lips parted as if about to speak' triggers ~2s of hallucinated speech — "
                "use 'lips remain gently closed and silent' on silent shots."
            )

    if re.search(r"\b(?:continuing|says the rest of it)\b", lower):
        res.warnings.append("Continuation wording ('continuing' / 'says the rest of it') triggers spoken false starts.")

    # 7. Living-character / anti-freeze & camera-stillness checks
    freeze_hits = re.findall(r"\b(?:completely still|totally still|nothing changes|nothing about (?:him|her|them) changes|frozen still)\b", lower)
    if freeze_hits:
        res.warnings.append(
            f"Anti-life freeze phrase(s) {freeze_hits} found — H3 freezes the whole shot. "
            "Replace with subtle living micro-motion (chest breathing, slight shoulder rise/fall, blinks, gentle weight/finger shift)."
        )

    cam_bans = [b for b in CAMERA_BAN_TRIGGERS if b in lower]
    if len(cam_bans) >= 2:
        res.warnings.append(
            f"Defensive camera ban list {cam_bans} detected — empirically causes camera drift & delayed cuts. "
            "Use ONE single sentence instead: 'Static shot on a tripod, with no camera movement whatsoever.'"
        )

    # 8. Contrast-creep words (optional / chaining)
    if check_contrast_creep:
        creep = [w for w in CONTRAST_CREEP_WORDS if re.search(rf"\b{re.escape(w)}\b", lower)]
        if creep:
            res.warnings.append(
                f"Contrast-creep word(s) {creep} found — drop on multi-clip chains to prevent baking."
            )

    # 9. Pink-elephant negative prompt scan (with empirical whitelist)
    for m in re.finditer(r"\b(?:zero|no|never|without)\s+[a-z][a-z\-]{1,20}(?:\s+[a-z][a-z\-]{1,20}){0,2}", lower):
        phrase = m.group(0).strip()
        if any(safe in phrase for safe in SAFE_NEGATIVE_PHRASES):
            continue
        # Only flag concrete visual/audio nouns that commonly pink-elephant
        if re.search(r"\b(?:smoke|ash|ember|fog|cloud|puff|wind|hiss|voice|voices|speech|chatter|laughter|hand|hands|shoulder|arm|phone|camera|music|stain|coffee|water)\b", phrase):
            res.warnings.append(
                f"Pink-elephant risk: '{phrase}' — frame positively instead (H3 latches onto forbidden nouns)."
            )

    # 10. Multiple [Shot N] check inside a single continuous clip if combined with camera movement
    shot_tags = re.findall(r"\[Shot\s+\d+\]", prompt)
    if len(shot_tags) > 1 and re.search(r"\b(?:push in|pull out|arc shot|tracking shot|dolly|pan left|pan right)\b", lower):
        res.warnings.append(
            f"Found {len(shot_tags)} [Shot N] tags alongside camera movement — H3 camera motion is global "
            "and blurs/delays hard cuts. Keep cut clips static, and moving-camera clips single-shot."
        )

    return res


def format_report(res: LintResult) -> str:
    lines: list[str] = []
    for item in res.errors:
        lines.append(f"[ERROR] {item}")
    for item in res.warnings:
        lines.append(f"[WARN]  {item}")
    for item in res.info:
        lines.append(f"[INFO]  {item}")
    if not res.errors and not res.warnings:
        lines.append("[OK]    All MiniMax H3 pre-flight checks passed!")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="MiniMax H3 pre-flight prompt linter & living-character helpers")
    parser.add_argument("--prompt", default=None, help="Inline prompt string to lint")
    parser.add_argument("--prompt-file", type=Path, default=None, help="Path to text file containing prompt")
    parser.add_argument("--mode", choices=["ref2va", "fl2va", "i2va"], default="ref2va")
    parser.add_argument("--length", type=int, default=90)
    parser.add_argument("--ref-images", type=int, default=0)
    parser.add_argument("--ref-audios", type=int, default=0)
    parser.add_argument("--ref-videos", type=int, default=0)
    parser.add_argument("--has-last-frame", action="store_true")
    parser.add_argument("--continuation", action="store_true")
    parser.add_argument("--check-contrast-creep", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors")
    parser.add_argument("--print-preset", choices=sorted(IDLE_LIFE_PRESETS), default=None,
                        help="Print a reusable living-character idle-life block and exit")
    args = parser.parse_args()

    if args.print_preset:
        print(IDLE_LIFE_PRESETS[args.print_preset])
        return 0

    if args.prompt_file:
        prompt = args.prompt_file.read_text(encoding="utf-8")
    elif args.prompt is not None:
        prompt = args.prompt
    else:
        parser.error("Provide --prompt, --prompt-file, or --print-preset")

    res = lint_prompt(
        prompt=prompt,
        mode=args.mode,
        length=args.length,
        ref_images=args.ref_images,
        ref_audios=args.ref_audios,
        ref_videos=args.ref_videos,
        has_last_frame=args.has_last_frame,
        is_continuation=args.continuation,
        check_contrast_creep=args.check_contrast_creep,
    )
    print(format_report(res))
    if res.errors or (args.strict and res.warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
