---
name: minimax-h3-filmmaking
description: Plans, prompts, renders, QCs, and assembles MiniMax H3 audio+video shots locally on the AMD Radeon 890M (ROCm / ComfyUI) using empirically verified defaults, living-character prompting, and CPU QC tooling. Use whenever creating, revising, benchmarking, or assembling MiniMax H3 video clips, storyboards, dialogue scenes, or cutaways in this workspace.
---

# MiniMax H3 Filmmaking Runbook (Radeon 890M ROCm)

End-to-end procedural workflow for producing coherent, natural, audio-synced MiniMax H3 shots locally on **AMD Ryzen AI 9 HX 370 / Radeon 890M (`gfx1150`)** with ComfyUI `v0.49.1+`.

For deep reference details, consult:
- [workflows/production_learnings.md](../../../workflows/production_learnings.md) — empirically measured timings, gotchas, continuity, and Section 9 render checklist.
- [workflows/minimax_h3_advanced_playbook.md](../../../workflows/minimax_h3_advanced_playbook.md) — token-stream rules, acting choreography, dialogue pacing, and community findings.
- [workflows/comfyui_rocm_playbooks.md](../../../workflows/comfyui_rocm_playbooks.md) — ROCm stability & 48 GB VGM rules.
- [workflows/roycho87_minimax_h3_guide.md](../../../workflows/roycho87_minimax_h3_guide.md) — AV frame grid & sigma-shift theory.
- [examples/prompt_templates.md](examples/prompt_templates.md) — copy-ready prompt templates.

---

## 1. Pre-Flight Checks (Before Touching the GPU)

1. **Project Setup (`projects/_template/`):** For any new film, copy `projects/_template/` (`01_world_and_style.md`, `02_cast_acting_bible.md`, `03_storyboard.md`, `04_production_log.md`) and translate each actor's age, psychology, and mannerisms into playable physical cues before prompting shots.
2. **GPU Contention Check:** Verify no other renderer, Amuse job, or local LLM inference is actively using the Radeon 890M before submitting a ComfyUI job.
3. **Pass Criteria & Hardest Shot First:** Write 2–3 concrete visual/audio pass criteria for the shot in `03_storyboard.md`, test the hardest dialogue or prop interaction first at `39f` or `90f`, and check free disk space before any batch.
4. **Strict AV-Aligned Frame Grid:** Always use lengths on H3's `17k + 5` (and divisible by 3) grid:
   - **`39f`** (`1.625s`) — rapid tests / reactions
   - **`90f`** (`3.75s`) — standard dialogue / reaction beat
   - **`141f`** (`5.875s`) — full 2-clause dialogue or beat sequence
   - **`192f`** (`8.0s`) / **`243f`** (`10.125s`) — long continuous takes (mind beat density)
5. **Input Staging Rules:**
   - Stage `LoadAudio` files at the **root** of `ComfyUI\ComfyUI\input\` (nested subfolders fail `LoadAudio` validation).
   - Never pass a multi-panel turnaround sheet to `Ref2VA` or `FL2VA`; pass full-resolution single-angle stills.
   - For multi-angle room continuity, generate **two empty room plates** (main `A` + reverse `B`) and avoid hanging center lamps.

---

## 2. Selecting the Model & Stack

Always use our wrapper scripts (`workflows/minimax_h3_ref2va_audio.py` for dialogue/voice-cloned/multi-ref shots; `workflows/minimax_h3_video.py` for `FL2VA`/`I2VA` cutaways and keyframe transitions). Both default to the verified fastest clean stack on Radeon 890M:

| Mode | Stack | Measured Speed (`768×576`) | When to Use |
| :--- | :--- | :---: | :--- |
| **Default (Fast & Natural)** | `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors` + 6-step `Pika-H3-Flex` (`lcm`, fixed `ManualSigmas`, shifts `12/3`) + `minimax_h3_sol_vae_int8_convrot.safetensors` + **DENSE attention** | `39f`: ~8.5 min · `90f`: ~24–29 min | 90% of production shots — best facial liveliness and ~13.5 GiB lower peak VRAM than Q4_K GGUF. |
| **Delicate Prop / Finger Hero** | Same `b25-49-int8` + `Sol-H3 VAE` + `--no-pika-flex --lora minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors --steps 8 --sampler res_multistep` (DENSE) | `90f`: ~36.6 min | Small hand props (cigarettes, lighters, utensils, pouring) where 6-step `lcm` shows subtle motion smearing. |
| **Hero Close-Up (Max Realism)** | `--base-20step` (`res_multistep/simple`, no LoRA, DENSE) | Longer (~2.5×) | Pivotal close-ups where texture & eye fidelity outweigh speed. |

**Hard Guardrails:**
- **NEVER enable `--sparse-attn sol-attn` (`start=0.0`) at `768×576`:** Measured playback tests (`1C`, `2B`) showed eye degradation and smeared/floating small props. Keep attention **DENSE** at `768×576`.
- **Live Step Preview:** Pass `--preview-tae` to attach `ModelPreviewOverrideKJ` with `taeh3.safetensors` so bad seeds can be spotted and cancelled early in the ComfyUI UI.

---

## 3. Prompting Rules (Anti-Robot & Anti-Hallucination)

See [examples/prompt_templates.md](examples/prompt_templates.md) for full copy-ready skeletons.

1. **Living-Character Baseline (`--idle-life`):** Never write `"holds completely still"` or `"nothing changes"`. Pass `--idle-life seated_dialogue` (or `seated_listening`, `standing_natural`, `emotional_cu`) or explicitly specify gentle chest breathing, subtle shoulder/weight shifts, natural blinks, and a quiet hand task.
2. **Whole-Face Speech Coupling (Anti-Detached-Mouth Rule):**
   - Start dialogue promptly (within `0.4–1.0 s`) — avoid long `>2 s` silent pre-speech actions that crowd speech into the final `1.2 s` tail-collapse zone.
   - Never combine `"hiding how pleased..."` / emotional-repression cues with a talking line — repression locks the upper face while only the jaw flaps.
   - Explicitly couple speech to the upper face: subtle eyebrow lifts, cheek creases, gentle head tilts/nods on key words, and natural eye engagement.
3. **Word Budget & Beat Density:**
   - Budget: `start_sec + words × 0.28 + 1.2 × speaker_changes + 1.0 + 1.3s tail margin <= clip_duration`.
   - Maximum **1–2** emotional/expression beats per `3.75–5.875 s` clip. For CU/MCU emotional transitions, choreograph **eyes first → head/lips**.
4. **4-Section `<Audio 1>` Binding (`Ref2VA`):** Always structure `Ref2VA` prompts with the official sections:
   - `subject_definitions:` bind `<Picture N>` and `<Audio 1>` using acoustic timbre only (pitch, warmth, texture, cadence — never emotional mood words)
   - `summary:` 1–2 sentence visual + dramatic overview
   - `retention_analysis:` identity/voice lock + single static camera sentence
   - `detailed_description:` beat choreography + `(S1) says <brief internal-state phrase>, clearly and audibly: <d>[English] ...</d>`
   - `overall_soundscape:` diegetic room tone, foley, and quiet breath
   - `non_diegetic_music: N/A` (explicitly prevents hallucinated score)
5. **Silent Cutaways (`FL2VA` / `I2VA`):**
   - Pass `--auto-header` to prepend the official Line-1 alignment header (`The image provided aligns with...`).
   - Pass `--lock-audio-wav shared_room_tone_10s.wav` to hard-pin `-55 dBFS` room tone at `noise_mask = 0.0` for **100% speech-free** listening/reaction shots.
6. **Camera & Positive Framing:**
   - Exactly **one** positive tripod/camera sentence (`"Static locked tripod medium close-up at eye level."`). Never write negative ban lists (`"no push in, no zoom, no dissolve"`).
   - Obey the **Pink-Elephant Rule**: describe what *is* present, not what is absent.
7. **Always Run the Linter:** Both runners execute `scripts/h3_prompt_lint.py` automatically — fix warnings instead of passing `--no-lint`.

---

## 4. Rendering Commands

**Standard `Ref2VA` dialogue shot (with Frame-0 guide + `<Audio 1>` voice lock):**
```powershell
python workflows/minimax_h3_ref2va_audio.py `
  --prompt "<PROMPT>" `
  --ref-image "proj/char_angle.png" `
  --ref-audio "proj_voice_ref.wav" `
  --guide-frame "proj/shot01_frame0.png" `
  --width 768 --height 576 --length 90 `
  --idle-life seated_dialogue --preview-tae `
  --save-json "projects/<proj>/clips/shot01.json" `
  --out "projects/<proj>/clips/shot01.mp4"
```

**Speech-free `FL2VA` silent listening cutaway:**
```powershell
python workflows/minimax_h3_video.py `
  --prompt "<PROMPT>" `
  --first-frame "proj/shot02_frame0.png" `
  --lock-audio-wav "shared_room_tone_10s.wav" `
  --width 768 --height 576 --length 90 `
  --auto-header --idle-life seated_listening --preview-tae `
  --save-json "projects/<proj>/clips/shot02.json" `
  --out "projects/<proj>/clips/shot02.mp4"
```

*(Pass `--dry-run` whenever preparing/verifying workflow JSONs while the GPU is busy.)*

---

## 5. Post-Render QC, Dailies & Assembly (Pure CPU)

1. **Automated Clip QC (Every Finished Clip):**
   ```powershell
   python scripts/qc_clip.py projects/<proj>/clips/shot01.mp4
   ```
   Checks AV alignment, 0.2 s PSNR acting vs. frozen steps, unwanted mid-shot hard cuts (`<15 dB`), tail-collapse, audio mean/peak levels, late speech onset / tail crowding, optional Whisper transcript audit, and generates a side-by-side full-frame + face-zoom eyeline contact sheet.
2. **Mandatory Playback Review:** Static 0.2 s contact sheets **miss** inter-frame prop smearing and detached lip motion. Always watch (or have the user watch) real-time playback before locking a take.
3. **Side-by-Side / Sequential Dailies Reel:**
   ```powershell
   python scripts/make_dailies.py projects/<proj>/clips/*.mp4 --out projects/<proj>/dailies_review.mp4
   ```
   Generates a single review MP4 with per-take slates (filename, seed, stack, PSNR, audio stats) + a `dailies_notes.md` triage sheet.
4. **Final Loudness-Leveled Assembly:**
   ```powershell
   python scripts/assemble_film.py clip01.mp4 clip02.mp4 --out projects/<proj>/final_cut.mp4 --target-lufs -14 --room-tone ComfyUI/ComfyUI/input/shared_room_tone_10s.wav
   ```
   Applies per-clip loudness normalization + `-2 dBFS` soft limiter (fixing H3's 6–10 dB quiet-voice drops), optional monochrome (`--bw`), and clean H.264 (`libopenh264`) export.
5. **Log & Archive:** Record every take (seed, PSNR, audio stats, pass/fail, and acting calibration notes) in `projects/<proj>/04_production_log.md` (or `takes.md` on legacy projects), and keep raw ComfyUI MP4s (metadata preserves exact seed & workflow).
6. **Licence Reminder Before Publishing:** Before any H3 output is published or delivered externally, remind the user that the [MiniMax H3 licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) excludes the **EU, UK, US, and South Korea** and requires a clear **"machine-generated"** disclosure.
