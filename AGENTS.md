# Videogen Workspace Agent Rules

## Hardware & Performance Profile
- **Machine:** Windows, AMD Ryzen AI 9 HX 370 with integrated **Radeon 890M (`gfx1150`)**
- **Memory:** ~**75.6 GiB** unified VRAM available to ROCm/GPU
- **GPU Contention Rule:** Never launch a GPU-heavy inference job (ComfyUI, `sd-cli.exe`, etc.) without checking whether Amuse or another renderer is currently using the GPU, unless the user explicitly asks to run it now.
- **Backend Rule:** Always prefer **ROCm** over **Vulkan** on the Radeon 890M (ROCm with HIP MMA Flash Attention is >2× faster than Vulkan). Do not enable aggressive CPU offloading unless a model genuinely exceeds unified memory. Follow `workflows/comfyui_rocm_playbooks.md` for ComfyUI ROCm stability (48 GB dedicated VGM, standard `run_amd_gpu.bat` without `aimdo` or experimental AOTriton, `MiniMax H3` GGUF rules, and the 1-reference rule).

## Shared Model Storage (Zero Duplication)
- **Canonical model store:** `Amuse\Models\` (ComfyUI-compatible layout: `diffusion_models/`, `text_encoders/`, `vae/`, `loras/`, `upscale_models/`, `controlnet/`, `components/`, `llm/`).
- **ComfyUI** shares this exact directory via `ComfyUI\ComfyUI\extra_model_paths.yaml`. Never download duplicate copies into `ComfyUI\ComfyUI\models\`.
- **Hugging Face / Lemonade cache:** `%USERPROFILE%\.cache\huggingface\hub\`. Before downloading any model, check if it already exists there and **NTFS hard-link** it (`New-Item -ItemType HardLink`) into `Amuse\Models\...` (0 bytes extra disk space).

## Available Local Models (in `Amuse\Models\`)
### Video Generation
- **Fast iteration (I2V, no audio):**
  - `Wan2_2-TI2V-5B-Turbo-Q4_0.gguf` (4 steps, fastest on 890M)
  - `wan2.2_i2v_A14b_high_noise_lightx2v_4step-Q4_K_M.gguf` + `low_noise` (4-step distilled 14B, high quality)
- **Audio + Video:**
  - `ltx-2.3-22b-distilled-Q4_0.gguf` (8 steps, with `gemma-3-12b-it-Q8_0.gguf`, audio/video VAEs, and 2× spatial upscaler)
  - **MiniMax H3 (default fast stack):** `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors` + 6-step `pika_h3_flex_{fl2va,ref2va}_v1_bf16.safetensors` (`lcm` + fixed `ManualSigmas`, shifts `12/3`) + `minimax_h3_sol_vae_int8_convrot.safetensors` + **DENSE attention** (measured ~2× faster & 13.5 GiB less VRAM than `Q4_K.gguf` on 890M; keep attention DENSE at `768×576`). Legacy/fallback: `minimax_h3_{fl2va,ref2va}_pruned-Q4_K.gguf` and 8-step `minimax_h3_{fl2v,ref2v}_turbo_8step_*_bf16.safetensors` (`res_multistep` for delicate hand/prop hero shots) or `--base-20step`. Use aligned AV grid lengths `39`, `90`, `141`, `192`, `243` per `workflows/roycho87_minimax_h3_guide.md` and follow the `.agents/skills/minimax-h3-filmmaking/SKILL.md` runbook.
### Image Generation / Editing
- `flux-2-klein-9b-Q8_0.gguf` (4 steps, supports TextToImage & ImageEdit, uses `Qwen3-8B-Q8_0.gguf` + `flux2-vae.safetensors`)
- `flux-2-klein-4b.safetensors` (4 steps, uses `qwen_3_4b.safetensors`)
- `minimax_h3_image_pruned_int8_convrot.safetensors` (6 steps, strong ImageEdit consistency)
- `z_image_turbo_bf16.safetensors`, `qwen-image-2512-Q5_0.gguf`, `sd_xl_turbo_1.0_fp16.safetensors`
### Audio / Music
- `MiniMax-Music3-GGUF/`

### MiniMax H3 Licence
- The [H3 licence](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) excludes the **EU, UK, US, and South Korea**, for both running the model and using its outputs, and requires a clear "machine-generated" disclosure on anything posted publicly. Remind the user of this before H3 output is published or delivered. Whether it applies is their decision.

## Workspace Layout & Tools
- `Amuse/` — Portable Amuse v4.1.0 (`Amuse.exe`, `ffmpeg.exe`, `ffprobe.exe`, `Models/`, `History/`, `Logs/`).
- `ComfyUI/` — Portable ComfyUI (AMD ROCm). Launch manually with `run_amd_gpu.bat` when GPU is free; HTTP API at `http://127.0.0.1:8188`.
- `projects/_template/` — Canonical 4-doc project template (`01_world_and_style.md`, `02_cast_acting_bible.md`, `03_storyboard.md`, `04_production_log.md`). Copy this folder when starting any new film so visuals, age/psychology/body language, blocking, pass criteria, and takes are locked up front.
- `projects/<name>/` — Per-project production docs, references, stills, clips, audio, and final exports.
- `workflows/` — Version-controlled ComfyUI API-format `.json` workflows.
- `scripts/`:
  - `scripts/comfy_submit.py <workflow.json>` — Submit API workflow to ComfyUI and wait for outputs.
  - `scripts/extract_last_frame.ps1 -InputVideo <clip.mp4>` — Extract lossless final frame PNG for shot extension.
  - `scripts/stitch_clips.ps1 -InputVideos <c1.mp4>,<c2.mp4> -OutputVideo <out.mp4>` — Normalize & concatenate clips with `ffmpeg`. Defaults to `864×480`; pass `-Width 768 -Height 576` for 4:3. Every clip needs an audio track.
  - `scripts/h3_prompt_lint.py --prompt-file <prompt.txt> --mode <ref2va|fl2va|i2va> --length <frames>` — Check an H3 prompt before rendering. `workflows/minimax_h3_video.py` and `workflows/minimax_h3_ref2va_audio.py` run it automatically; don't pass `--no-lint`.
  - `scripts/qc_clip.py <clip.mp4>` — CPU-only check for frozen acting, late speech onset, pauses, and eyelines. Not automatic: run it on every finished clip.
  - `scripts/make_dailies.py <clips...> --out <dailies.mp4>` — Pure-CPU review reel with per-take metadata slates, burn-in bar, and Markdown triage table.
  - `scripts/assemble_film.py <clips...> --out <final.mp4>` — Pure-CPU Stage-4 assembly with smart dialogue LUFS leveling (keeps silent cutaways quiet), `-2 dBFS` soft limiter, micro-fades, optional `--bw`, and `--room-tone` bed.

## Creative & Continuity Guidelines
1. **I2V-first:** Dial in stills first (fast on 890M), then animate 2–4s clips with restrained motion prompts to avoid AI artifacts.
2. **Character consistency:** Use **Image Edit** with existing stills or 4-view turnaround reference sheets to generate new camera angles while locking left-to-right blocking, costumes, and film-stock lighting cues. Follow `workflows/character_study_recipe.md` when creating new character turnaround sheets.
3. **Multi-panel turnaround sheets are for Image Edit only.** Never use one as an I2V first frame. For Reference-to-Video, feed a full-resolution single-angle still derived from the sheet.
4. **Preview before final:** Test prompts at lower resolution/shorter frame counts (`33–49` frames) or distilled models (`Wan 2.2 Turbo / LightX2V`, `LTX-2.3 Distilled`, `MiniMax H3 8-step Turbo`) before committing to full batch renders.
5. **Cross-project production playbook:** Always follow [workflows/production_learnings.md](workflows/production_learnings.md) for empirically verified MiniMax H3 rules (pink-elephant avoidance, `LoadAudio` root-staging, `Ref2VA` + `AddGuide` voice/Frame-0 locking, 2-step cutaway set design, smoke physics, and AV pacing budgets). For acting, dialogue, and camera prompting, also read [workflows/minimax_h3_advanced_playbook.md](workflows/minimax_h3_advanced_playbook.md).

## Render Checklist (details: `production_learnings.md` Section 9)
1. **Before:** write pass criteria for the shot, test the hardest shot first, and check disk space before a batch.
2. **Ask first:** get the user's OK before switching models or moving from a test clip to a batch, unless they already asked for it.
3. **During:** stop a batch at the first failed shot and report the error.
4. **After:** run `qc_clip.py`, log the take & acting calibration in `projects/<name>/04_production_log.md` (or `takes.md` on legacy projects), and keep the raw MP4 (its metadata holds the seed and workflow). Flag possible face drift for the user to judge.
