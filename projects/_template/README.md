# Film Project Template (`projects/_template/`)

A **model-agnostic, acting-first pre-production and production log system** for AI narrative filmmaking.

Designed to work cleanly with local **MiniMax H3** (ComfyUI / ROCm), **LTX-2.3**, **Wan 2.2**, or cloud models like **Seedance** — keeping your character psychology, body language, spatial continuity, and take lineage version-controlled in plain Markdown.

> **Worked Dummy Example Included:** This template ships with a compact 4-shot, 2-character noir micro-scene (*"The Spare Key"*) so you can see exactly how abstract character psychology gets translated into **observable, model-playable physical cues**. Duplicate this folder to `projects/<your_film>/` and replace the example entries.

---

## Folder Layout

```text
projects/<your_film>/
├── README.md                  # Quick project overview & run commands
├── 01_world_and_style.md      # Look bible, camera grammar, lighting, soundscape, set/prop continuity
├── 02_cast_acting_bible.md    # Age, visuals, psychology -> playable body language, tells & voice timbre
├── 03_storyboard.md           # Spatial blocking map, shot beat arcs, pass criteria & compiled prompts
├── 04_production_log.md       # Append-only takes log, QC metrics, acting calibration & locked cut list
├── references/                # Turnaround sheets (ImageEdit only), single-angle stills, room plates, voice refs
├── stills/                    # Locked Frame-0 / end-frame keyframes
├── audio/                     # Voice reference WAVs, room tone bed, foley stems
├── clips/                     # Raw rendered MP4s (keep metadata!) + saved ComfyUI workflow JSONs
└── exports/                   # Dailies review reels & final assembled masters
```

---

## Core Philosophy: Playable Behavior Over Adjectives

Most AI video failures happen because prompts describe **internal labels** (*"nervous," "angry," "hiding resentment"*) instead of **camera-readable physical mechanics**.

1. **Define psychology once in `02_cast_acting_bible.md`** (Social Mask vs. Undercurrent, age-driven movement mechanics, energy tempo).
2. **Translate every trait into observable tells** (breathing rhythm, gaze order, hand resting habits, upper-face speech coupling, positive-override guardrails).
3. **Budget 1–2 acting beats per shot in `03_storyboard.md`** (`Start State -> Trigger/Beat -> End State`), citing the character's active tell and writing 2–3 pass criteria *before* burning GPU time or API credits.
4. **Record empirical reality in `04_production_log.md`** — log seeds, automated QC stats, face drift flags, and which physical cues actually read on camera so later shots calibrate faster.

---

## Quick Start (Local MiniMax H3 Pipeline)

1. **Duplicate this template:**
   ```powershell
   Copy-Item -Recurse projects/_template projects/my_short_film
   ```
2. **Lock pre-production docs** (`01` → `02` → `03`) before generating video.
3. **Generate & lock stills first** (`references/` → `stills/`). Never feed a multi-panel turnaround sheet into I2V/Ref2VA; derive a full-res single-angle still first.
4. **Lint every prompt before rendering:**
   ```powershell
   python scripts/h3_prompt_lint.py --prompt-file projects/my_short_film/clips/shot01_prompt.txt --mode ref2va --length 141
   ```
5. **QC every finished clip (CPU-only) and log in `04_production_log.md`:**
   ```powershell
   python scripts/qc_clip.py projects/my_short_film/clips/shot01_t01.mp4
   ```
6. **Build dailies & final loudness-leveled cut (CPU-only):**
   ```powershell
   python scripts/make_dailies.py projects/my_short_film/clips/*.mp4 --out projects/my_short_film/exports/dailies.mp4
   python scripts/assemble_film.py <locked_clips...> --out projects/my_short_film/exports/final_cut.mp4 --target-lufs -14
   ```

> **Publication Notice (MiniMax H3):** If you render with MiniMax H3 weights, check the [MiniMax H3 Licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) before publishing or delivering outputs externally (it includes geographic restrictions for the EU, UK, US, and South Korea, and requires a clear "machine-generated" disclosure).
