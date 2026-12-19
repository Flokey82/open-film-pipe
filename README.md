# Local AI Filmmaking Production Kit

A **local-first, acting-driven AI filmmaking workspace, template system, and ComfyUI / ROCm production toolchain** — built around empirically verified **MiniMax H3** (audio+video), **FLUX.2**, **LTX-2.3**, and **Wan 2.2** workflows, while keeping pre-production and character acting bibles completely model-agnostic.

---

## What's Included

```text
.
├── projects/_template/             # Copy-ready 4-doc film template (with worked dummy scene)
│   ├── 01_world_and_style.md       # Look bible, lens grammar, room plates & prop continuity
│   ├── 02_cast_acting_bible.md     # Age, visuals & psychology -> playable body language & voice
│   ├── 03_storyboard.md            # Blocking map, shot beat arcs, pass criteria & linted prompts
│   └── 04_production_log.md        # Take log, QC metrics, acting calibration & locked cut list
├── scripts/                        # Pure-CPU pre-flight linting, QC, dailies & film assembly
│   ├── h3_prompt_lint.py           # Pre-flight MiniMax H3 prompt & dialogue-budget linter
│   ├── qc_clip.py                  # Automated freeze/PSNR, audio onset & eyeline contact-sheet QC
│   ├── make_dailies.py             # Slated review reel + Markdown triage notes builder
│   ├── assemble_film.py            # Smart dialogue LUFS leveling, -2 dBFS limiter & room-tone bed
│   ├── comfy_submit.py             # ComfyUI API submitter & output waiter
│   ├── extract_last_frame.ps1      # Lossless final-frame PNG extractor for shot chaining
│   └── stitch_clips.ps1            # FFmpeg normalization & concatenation helper
├── workflows/                      # ComfyUI API runners & empirically tested production playbooks
│   ├── minimax_h3_ref2va_audio.py  # Ref2VA dialogue/voice-lock + Frame-0 guide runner
│   ├── minimax_h3_video.py         # FL2VA / I2VA runner with locked room-tone cutaway support
│   ├── minimax_h3_image_edit.py    # MiniMax H3 Image T2I / multi-ref ImageEdit runner
│   ├── flux2_klein_9b_edit.py      # FLUX.2 Klein 9B T2I / ImageEdit runner
│   ├── character_study_recipe.md   # 4-view turnaround reference sheet recipe
│   ├── production_learnings.md     # Cross-project empirical H3 production learnings & checklist
│   ├── minimax_h3_advanced_playbook.md # Token rules, acting choreography, dialogue pacing & QC
│   ├── comfyui_rocm_playbooks.md   # AMD ROCm (Radeon 890M / gfx1150) ComfyUI stability guide
│   └── roycho87_minimax_h3_guide.md # AV-aligned frame grid & sigma-shift reference
├── .agents/skills/minimax-h3-filmmaking/  # Coding-agent skill + copy-ready prompt skeletons
├── AGENTS.md                       # Workspace agent rules & render checklist
└── extra_model_paths.example.yaml  # Shared zero-duplication ComfyUI model-store template
```

---

## Quick Start

### 1. Start a New Film Project
Duplicate the template folder (it includes a worked 4-shot noir example showing how to translate psychology into playable physical cues):
```powershell
Copy-Item -Recurse projects/_template projects/my_short_film
```
Fill in `01_world_and_style.md` → `02_cast_acting_bible.md` → `03_storyboard.md` before rendering.

### 2. Configure Shared Models (Optional Local ComfyUI Setup)
Copy `extra_model_paths.example.yaml` into `ComfyUI/ComfyUI/extra_model_paths.yaml` and point `base_path` to your shared model store.

Supported environment variable overrides (optional — all scripts auto-resolve relative to repo root by default):
- `COMFY_OUTPUT_DIR` — Path to ComfyUI's output directory (defaults to `<repo>/ComfyUI/ComfyUI/output`)
- `FFMPEG_BIN` — Path to `ffmpeg` executable (defaults to `<repo>/Amuse/ffmpeg.exe` if present, else `ffmpeg` on `PATH`)
- `SD_CLI_BIN` & `VIDEOGEN_MODELS_DIR` — Overrides for `workflows/sd_minimax_image_edit.ps1`

### 3. Lint, Render, QC & Assemble
```powershell
# 1. Pre-flight lint a shot prompt (zero GPU)
python scripts/h3_prompt_lint.py --prompt-file projects/my_short_film/clips/shot01_prompt.txt --mode ref2va --length 141 --strict

# 2. Render via ComfyUI API (pass --dry-run to verify JSON without touching GPU)
python workflows/minimax_h3_ref2va_audio.py `
  --prompt-file projects/my_short_film/clips/shot01_prompt.txt `
  --ref-image "my_short_film/char_ref.png" `
  --ref-audio "char_voice_ref.wav" `
  --guide-frame "my_short_film/shot01_frame0.png" `
  --width 768 --height 576 --length 141 `
  --idle-life seated_dialogue --preview-tae `
  --out projects/my_short_film/clips/shot01_t01.mp4

# 3. Automated CPU quality control (PSNR acting check + audio audit + eyeline sheet)
python scripts/qc_clip.py projects/my_short_film/clips/shot01_t01.mp4

# 4. Build slated dailies reel & final loudness-leveled cut (pure CPU)
python scripts/make_dailies.py projects/my_short_film/clips/*.mp4 --out projects/my_short_film/exports/dailies.mp4
python scripts/assemble_film.py clip01.mp4 clip02.mp4 --out projects/my_short_film/exports/final_cut.mp4 --target-lufs -14
```

---

## Model Licence Notice

The production scripts, templates, and documentation in this repository are model-agnostic. If you use **MiniMax H3** weights locally, review the [MiniMax H3 Licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) before publishing or delivering outputs — it excludes the **EU, UK, US, and South Korea** and requires a clear **"machine-generated"** disclosure on public releases.
