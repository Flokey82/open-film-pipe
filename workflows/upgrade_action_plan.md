# Videogen Upgrade & Production Action Plan (Radeon 890M / ROCm / MiniMax H3)

Concrete, prioritized roadmap to upgrade our local speed, visual realism, character liveliness, audio reliability, and QC automation — built around our **AMD Ryzen AI 9 HX 370 / Radeon 890M (`gfx1150`) / 48 GB VGM / ComfyUI `v0.49.1`** setup.

---

## Phase 0 — Zero-GPU Upgrades (Can Do Anytime, Even While GPU Is Busy)

### 0.1 Upgrade Our H3 Prompting & Runner Scripts for Living Characters + Zero Unforced Errors
Update [minimax_h3_ref2va_audio.py](minimax_h3_ref2va_audio.py) and [minimax_h3_video.py](minimax_h3_video.py) and add a lightweight pre-flight linter `scripts/h3_prompt_lint.py`:
- **Living-Character Baseline ("Idle-Life Noise Floor"):** Build a standard reusable prompt block for every human/character shot so actors never look like stiff "talking photos":
  - Gentle visible chest breathing and subtle shoulder rise/fall
  - Tiny involuntary weight shifts, posture settling, and occasional natural blinks
  - Subtle micro-fidgets / living hand tasks (fingers shifting on a cup/table/fabric, adjusting posture, resting eyes attentively on the speaker — **never** `"completely still"` or `"nothing changes"`)
  - **CU/MCU emotional beats:** choreograph **`eyes first → head/lips`** (1–2 micro-cues + `one quiet breath` in `overall_soundscape`) + a short **internal-state phrase** between `says` and `<d>` while keeping `clearly and audibly`
  - **Additive smile guard:** 1 active cue + explicit frozen-anatomy list + `"smooth flat skin at the outer corners of the eyes"` to avoid goofy grins/crow's feet
  - **2–3 s beat density rule:** Max 1–2 facial expression beats per shot (never pack 6+ beats into one long close-up; split shots or move post-speech reactions into the next shot)
  - **Camera stillness rule:** ONE single tripod sentence ONLY (never defensive `"no push in, no zoom, no dissolve"` ban lists)
- **Automated Pre-Flight Prompt Linter (`scripts/h3_prompt_lint.py`):** Run automatically before every ComfyUI submit to catch:
  1. Non-AV-aligned frame counts (enforce `17n + 5` & multiple of 3: `39, 90, 141, 192, 243`)
  2. Missing Line-1 alignment header in `FL2VA`/`I2VA` mode
  3. Missing `non_diegetic_music: N/A` (prevents hallucinated score)
  4. Missing 4-section `<Audio 1>` voice binding or mood words inside acoustic voice descriptions
  5. Meta-speech leaks (`say / sentence / word / line` outside `(S1) says: <d>...</d>`, or `"lips parted as if about to speak"` on silent beats)
  6. Pink-elephant negative phrasing (`no / zero / never / without`, whitelisting empirically safe `"No one speaks."` / `"no camera movement whatsoever"`)
  7. Word-count vs. clip-duration budget (`start + words × 0.28 + 1.2 × speaker_changes + 1.0 + 1.3s tail margin`)
  8. Unattached `<Picture>` / `<Audio>` / `<Video>` tags or standalone `<Picture N>` identity duplication
- **Support `UNETLoader` (safetensors `int8_convrot`/`w6a8`) + `Model Sparse Attention` + `Pika-H3-Flex` sigmas + `Solid Mask = 0` room-tone lock** directly as CLI flags in `minimax_h3_ref2va_audio.py` and `minimax_h3_video.py`.

### 0.2 Add Lightweight CPU QC Scripts (`scripts/qc_clip.py`)
Zero GPU load, using our already-installed `ffmpeg` + locally cached `whisper.cpp`:
1. **Eyeline Contact Sheet:** Auto-extract 6 timestamps per clip pairing **full frame + enlarged face crop side-by-side** (jumps bad-eyeline catch rate from 1/4 → 3/4 with 0 false alarms).
2. **PSNR Beat-Motion Probe:** Compute 0.2 s-step inter-frame PSNR (`>45 dB` = frozen, `30–40 dB` = breathing-only / failed acting beat, `18–28 dB` = real acting, `<15 dB` = unwanted mid-shot cut).
3. **Whisper Word & Pause Audit (`≥ 2.0 s`):** Flag botched/repeated/leaked words and dead-air pauses at hard cuts before assembly; verify lip motion vs. audio bleed.

### 0.3 Install High-ROI, Zero-Bloat Custom Nodes (Restart ComfyUI Next Time GPU Is Free)
1. **`ComfyUI-KJNodes`** + **`madebyollin/taeh3.safetensors`** (9.8 MB in `ComfyUI/models/vae_approx/`) → live step previews via `ModelPreviewOverrideKJ` so we can abort dud takes in ~20 s instead of waiting 45 min!
2. **`roycho87/geiru_context_suite`** + **`roycho87/geiru_audio_splitter`** (zero extra Python deps) → Frame-0 hard latent pinning (`Keystone`), long-clip continuation, and H3-grid audio splitting.
3. **`drozbay/MaskVidExperiments`** → jitter-free `Subject Crop/Uncrop` + binary `Mask To Latent Space` (`1+4+4+4+4` grid).
4. *(Optional Stage 2)* **`Nebuluss/H3-AudioRetake-studio`** (word-level mouth/voice/SFX retakes), **`Carasibana/ComfyUI-H3-FaceRefine`** (rescue distant wide-shot faces), **`scottmudge/ComfyUI_MinimaxH3HybridLoader`** (on-the-fly `fl2va` + `blocks.adaln` overlay), **`ComfyUI-MiniMaxH3Mod`** (`RefMod` zero-training characters).

---

## Phase 1 — Immediate GPU Benchmark (Zero Large Downloads!)

Once the GPU is free, run one **quick `39f` (`768×576`) A/B benchmark** on our existing stack:
1. **Baseline (`Q4_K.gguf` + 8-step `lightx2v`, dense attention)** — ~14–15 min reference.
2. **Same clip + built-in `Model Sparse Attention` (`sol-attn`, `tau=1.3`)** — measure wall time + check visual quality at `768×576` (specifically watching for `comfy-kitchen#418` `gfx11` producer-pass overhead and low-res warping).
3. **Same clip + `res_multistep` / `beta`** vs `simple` (fixed seed quality check).

---

## Phase 2 — The Big Speed & Quality Upgrade (Replace `Q4_K.gguf` + `lightx2v`)

*All models go into `Amuse\Models\` so ComfyUI shares them with zero duplication.*

### Recommended Starter Download Bundle (~25.1 GB total — fits our 48 GB VGM cleanly!)
| File | Source Repo | Size | Why |
| :--- | :--- | :---: | :--- |
| `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors` | `smhfacct/Minimax-H3-fl2va-ref2va-hybrid-models` | **19.53 GB** | Single checkpoint combining `FL2VA` realism/Frame-0 lock + `Ref2VA` `<Picture>`/`<Audio>` on native `gfx1150` HIP WMMA `int8_linear` (eliminates GGUF's ~⅓ speed penalty!). |
| `pika_h3_flex_fl2va_v1_bf16.safetensors` | `Comfy-Org/MiniMax-H3` | **1.82 GB** | **6-step** (`lcm`, fixed sigmas) — streak-free fast motion, 25% fewer steps than 8-step `lightx2v`. |
| `pika_h3_flex_ref2va_v1_bf16.safetensors` | `Comfy-Org/MiniMax-H3` | **1.82 GB** | **6-step** (`lcm`, fixed sigmas) — replaces smeared `lightx2v ref2v` LoRA. |
| `minimax_h3_sol_vae_int8_convrot.safetensors` | `Comfy-Org/MiniMax-H3` | **1.85 GB** | **~2.5× faster** video VAE decoding. |
| `taeh3.safetensors` | `madebyollin/taehv` | **0.01 GB** | Live step preview (abort bad seeds early). |

### Phase 2 Benchmarks (Same `39f` & `90f` Test Clip)
1. **`Q4_K.gguf` (8-step `lightx2v`)** vs. **`b25-49-int8` (6-step `Pika-H3-Flex` + `Sol-H3 VAE`)** — measure total render time, Frame-0 adherence with `<Audio 1>`, skin/texture realism, and fast-motion sharpness.
2. **Optional Follow-Ups (only if Phase 2 wins big):**
   - Test **`scottmudge`'s exact `fl2va` + `blocks.adaln` overlay** (if we also grab `fl2va` & `ref2va` `pruned_int8_convrot` or `pruned_w6a8` at 14.89 GB each) to see if excluding `ref2va`'s degraded `final_layer.adaln_proj` boosts quality even further.
   - Test **`pi-H3 1.5` 2-step / 4-step DWD** (`Lakonik/pi-H3`, `2.04 GB`) for ultra-fast silent `FL2VA` cutaways & shot blocking.
   - Test **`fal/MiniMax-H3-Realism-People-LoRA`** and **20-step (or 15-step) non-turbo** on hero close-ups.
   - Compare `qwen3vl_32b_minimax_h3-Q4_K_M.gguf` vs `qwen3vl_32b_minimax_h3_int8_convrot.safetensors` (25.28 GB) on prompt encoding speed + Ref2VA likeness.

---

## Phase 3 — Production Pipeline Upgrades (Next Short Film)

1. **Silent Cutaways (`FL2VA`):** Wire a clean quiet room-tone WAV through `VAE Encode Audio` → `Set Latent Noise Mask (Solid Mask = 0)` → `Concat AV Latent` so silent cutaways are **100% immune** to hallucinated speech.
2. **Two Empty Views per Room + No Hanging Center Lamps:** Always generate empty main (`A`) + reverse (`B`) room plates and wire both in `refs`; feed separate full-res angle photos for characters rather than 3×3 turnaround grids in `Ref2VA`.
3. **Audio-First Dialogue Option:** For tricky comedic timing or multi-character rapid dialogue, prototype generating exact spoken lines first with local TTS (**Qwen3-TTS** / **FishAudio Drama 3** / **VoxCPM2** or our cached **MOSS-TTS**), checking timing with Whisper, and locking the audio track into H3 via `geiru_audio_splitter` (`mask = 0`) — zero wasted 45-minute video takes from mispronounced words!
4. **Surgical Fixes Instead of Full Re-Renders:**
   - Single botched word / stray laugh / foley fix → **`Nebuluss/H3-AudioRetake-studio`** (using complement `Sound = source - Voices` stem for SFX retakes).
   - Blurry distant face in a wide shot → **`Carasibana/ComfyUI-H3-FaceRefine`**.
   - Same-seed segment splice → change prompt text inside 1 segment on the same seed, splice cleanly in `ffmpeg`.
5. **Blind-First QC + `POST /free` Discipline:** Run `scripts/qc_clip.py` after every render, review frames + Whisper transcript *before* checking the plan on whole-film edits, and only call ComfyUI `POST /free` when switching model families.

---

## Phase 4 — Stills, Upscaling & Multi-Engine Expansion (Later)

1. **Solve `minimax_h3_image` INT8 Edit Over-Sharpening:** Test **`Qwen-Image-2.1-Turbo`** (8-step multi-ref edit) for cleaner multi-pass keyframe edits and **`Ming-Image-0.2-Design`** for native RGBA transparent-background prop/smoke sprites.
2. **Stage-2 1080p Mastering:** Download **`Comfy-Org/RelayVSR`** (`relayvsr_x2_lightx2v_int8_convrot.safetensors` 4.81 GB + `relayvsr_flash_vae_x2_fp32.safetensors` 0.12 GB) for fast `544p/768p → 1080p` mastering — keeping Stage-1 audio verbatim.
3. **Evaluate `LTX-2.5` & `ACE Music V1 Flash`:** We already have `gemma-4-12b-it-GGUF` cached locally for `LTX-2.5` (multishot, 50 fps, native audio) and `ACE Music V1 Flash` is now built into our ComfyUI `v0.49.1` for fast custom 48 kHz scores.
