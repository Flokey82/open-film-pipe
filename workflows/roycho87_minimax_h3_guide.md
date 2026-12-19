# Distilled Guide: `roycho87` (`u/roychodraws`) MiniMax H3 Workflows & Research

> **Sources & Attribution (CC BY-SA 4.0):** Distilled from [roycho87/NerdNotes](https://github.com/roycho87/NerdNotes), [roycho87/geiru_context_suite](https://github.com/roycho87/geiru_context_suite), [roycho87/workflows](https://github.com/roycho87/workflows) (including `v7.5`), [roycho87/Geiru_Motion_Jump_Mask_Experimental](https://github.com/roycho87/Geiru_Motion_Jump_Mask_Experimental), [roycho87/Geiru-Prophecy-Experimental-](https://github.com/roycho87/Geiru-Prophecy-Experimental-), and Reddit releases by `u/roychodraws`. Incorporates attributed community findings documented in `NerdNotes` from **NikoDemon80**, **seitanism**, **ethanfel (Lumifel)**, **drozbay**, **kijai**, **TrentHunter82 (Flipping Sigmas)**, **JalenBrunson**, **ckinpdx**, **Imagineer13**, and **fblissjr**.

---

## 1. Big Picture: What `roycho87` Built & Solved

`roycho87` (`u/roychodraws`) has done some of the most thorough empirical engineering on **MiniMax H3** in ComfyUI. His work splits into three main pillars:

| Pillar | Primary Repo / Asset | Problem Solved |
|---|---|---|
| **Long-Form Continuation & Anti-Degradation** | [`geiru_context_suite`](https://github.com/roycho87/geiru_context_suite) + [`NerdNotes`](https://github.com/roycho87/NerdNotes) | Prevents long chained H3 clips (1–5+ min) from darkening, over-sharpening ("baking"), turning waxy, or drifting in colour/texture. |
| **Single-Pass Seamless Motion & Window Directing** | `Geiru Hybrid Windows` + `Geiru Window Director` (inside `geiru_context_suite`) | Renders 1–2+ min continuous high-motion shots in overlapping windows with ~1-window VRAM, plus interactive per-window approve/re-roll/replace. |
| **All-in-One V2V, Masking & Character Replacement** | [`workflows`](https://github.com/roycho87/workflows) (`foxydits_..._v7.5.json`) + [`Geiru_Motion_Jump_Mask_Experimental`](https://github.com/roycho87/Geiru_Motion_Jump_Mask_Experimental) | Targeted video editing (SAM 3.1 / manual / animated masks + MVEx latent crop-sampling), character swap/insertion, and automatic stutter/judder frame repair. |

*(Older/abandoned experiments like **Geiru Prophecy**, **Geiru Protection LoRA**, and **PullForward** were moved to separate experimental repos after Keystone + Keystone Attention + Context Noise proved far cleaner and more reliable.)*

---

## 2. How MiniMax H3 Internals Work (The Rules You Cannot Violate)

Understanding H3's VAE and sampling layout explains almost every quirk in chaining, masking, and audio sync.

### 2.1 Video Latent Grid (`17n + 5` Rule)
- **Frame rate:** Native **24 fps**. Feeding a 30 fps reference video makes H3 read it as 25% too long.
- **Spatial compression:** `16 × 16` pixels → 1 latent pixel (24 channels). Target widths/heights divisible by **32**, ideally **≤ 1.0 MP** (`768 px` short side; H3 degrades above ~1 MP).
- **Temporal compression (crucial):** H3 encodes independent **17-frame blocks** into **5 latents** shaped **`1 + 4 + 4 + 4 + 4`**:
  ```text
  frames:   0 | 1 2 3 4 | 5 6 7 8 | 9 10 11 12 | 13 14 15 16 | 17 | 18 19 20 21 | ...
  latents:  0 |    1    |    2    |     3      |      4      |  5 |      6      | ...
            └─────────────── block 0 (17 frames) ──────────────┘ └── block 1 ...
  ```
- **Single-frame latents** sit at **latents 0, 5, 10, 15…** (frames **0, 17, 34, 51…**). They act like sharp still images. You *cannot* cleanly mask or swap a single frame inside a 4-frame latent.
- **Valid video lengths:** Always use **`17n + 5`** frames (gives `5n + 2` latents). Cutting or overlapping mid-block misaligns single-frame latents with 4-frame slots.

### 2.2 Audio Latent Grid (`Multiple-of-3` Rule)
- Stereo audio runs at **40 latent steps/sec** vs **24 video fps** → **1 video frame = `5/3` audio steps**.
- Only frame counts that are **both `17n + 5` AND a multiple of 3** land cleanly on *both* the video block boundary and the audio step grid.
- **Why it matters:** In `NerdNotes` Test 18, off-grid lengths (e.g. `175` frames = `226⅔` audio steps) caused **+17 dB audio loudness runaway/droning** over 10 clips. Switching to multiples of 3 immediately prevented the build-up.

| Frames (`17n + 5` & `÷ 3`) | Duration @ 24 fps | Video Latents | Audio Steps | Best Use |
|---|---|---|---|---|
| **39** | 1.625 s | 12 | 65 | Standard overlap / context length (`head_frames`) |
| **90** | 3.750 s | 27 | 150 | Fast iteration / short beats on Radeon 890M |
| **141** | 5.875 s | 42 | 235 | Medium clips / TrentHunter82's Pass 2 window |
| **192** | 8.000 s | 57 | 320 | `roycho87` standard production chain clip length |
| **243** | 10.125 s | 72 | 405 | Long dialogue / action beats |
| **294 / 345** | 12.25 / 14.38 s | 87 / 102 | 490 / 575 | Extended single takes |

### 2.3 Sampling Schedule & Why Drift Happens
- H3 uses flow matching with a steep shift (**video shift `12.0`**, **audio shift `3.0`**; LightX2V Turbo recommends `euler/beta` with `6.0/3.0`, whereas the Ref2V 8-step turbo and standard chains use **`er_sde` + `beta`** with `12.0/3.0`).
- On an 8-step schedule (`1.00 → 0.99 → 0.98 → 0.96 → 0.92 → 0.86 → 0.72 → 0.42 → 0`), visible pixels only resolve in the final 2 steps—**but NikoDemon80 proved that contrast, brightness, and colour are already decided at Step 0–1**, while fine detail forms in Steps 2–4.
- **Root cause of long-video degradation ("exposure bias" / "photocopy effect"):**
  - It is **not** primarily the VAE or MP4 compression (pure latent-to-latent chains still degrade, though passing latents or lossless `ffv1` avoids extra generation loss).
  - Masked/held context frames are injected as **99.9% clean (`VISUAL_COND_TIMESTEP = 0.999`) at every step**, even when new frames are pure noise. H3 treats them as ground truth and copies every tiny error forward—about **1.027× hotter** at the handover, compounding noticeably by clips 3–6 (~30–45 s).
  - **Frame 0 is an attention sink:** H3 relies disproportionately on latent 0. In a plain chain, clip N's frame 0 is copied from partway through clip N−1 (already drifted). A degraded frame 0 makes downstream surfaces bake **~2× harder**.
  - **Shot type matters:** On moving shots, 85–95% of drift accumulates *inside* each clip; on locked-off shots, drift enters as a sharp step at each join (~1% brightness / ~1.5% colour per join). **Hard camera cuts naturally reset drift.**

---

## 3. The Proven Anti-Degradation Stack (`Geiru Context Suite`)

After 27+ controlled multi-clip benchmarks (up to 50 clips / 5m 20s continuous), `roycho87`'s **current recommended default** (`Geiru Toneido Default` / `default_geiru_context_degradation_protection_workflow.json`) dropped the earlier Capstone + Late Lock + Anti-Burn LoRA complexity in favour of a leaner 3-part stack:

### Recommended Wiring
```text
model & latent
  → Geiru Context (head_frames=39, drop_last=17, degradation_protection=ON)
  → Geiru Context Noise (strength=0.8, fade=linear)
  → Geiru Keystone (placement=keystone front, source_clip=1)
  → [model] Geiru Keystone Attention (balance=10, take_from=context slice, lighting blocks)
  → Guider / Sampler (er_sde / beta)
  → Geiru Save Latent / Geiru Context Trim
```

### How Each Piece Works & Optimal Settings

1. **Geiru Context (Block-Aligned Masked Carry)**
   - Copies the tail of the previous clip's real latents onto the start of the next clip on a block boundary.
   - **Recommended:** `head_frames = 39`, `drop_last = 17` (locks 22 frames, frees the trailing 17 so motion doesn't freeze).
   - **Trimming/Joining:** `Geiru Context Trim` cuts the first 22 frames off clips 2..N and the last 17 frames off clips 1..(N−1), matching audio cleanly.
   - **Scene cuts:** Toggle `degradation_protection` **OFF** around hard cuts, and update Keystone's `source_clip` to the first clip that fully establishes the new scene.

2. **Geiru Keystone (Clean Frame 0 Anchor)**
   - Locks **Clip 1's pristine Frame 0** (the only frame generated before drift) into latent 0 during sampling, then restores the real overlap frame 0 after sampling so the join stays invisible.
   - **Recommended:** `placement = keystone front` (default). Only add `capstone` + `Geiru Late Lock` (`swap_step = 4–6`) if you specifically need an extra back-end anchor on static/locked shots.
   - **Travel / Moving Camera Caveat (Tests 25–26):** Keystone does *not* drag a travelling character back to the opening location when prompts move them forward, **but** it does increase accidental mid-clip cuts during location changes (3–4 cuts vs 1 without keystone). Removing timestamps from prompts halves those cuts.

3. **Geiru Keystone Attention (Block-Targeted Brightness Hold)**
   - Re-splits attention *only* between the **keystone** and the **carried context frames** on H3's **13 lighting transformer blocks (`31–33, 36–44, 47`)** without stealing attention from the prompt, references, or audio.
   - **Why it replaced Capstone:** Over 30 clips, brightness loss dropped from **−28%** (plain chain) and **−22%** (keystone only) and **−17%** (keystone + capstone) down to **−8% to −9%** flat.
   - **Optimal settings (updated Dec 4, 2026 via Tests 24 & 27):**
     - `balance = 10` *(lowered from 20; matches 20's brightness hold within 0.2 points across 10 scenes while staying above the ~3–5 slip threshold)*.
     - `take_from = context slice` *(5–10% slower than `whole pie`, holds much better)*.
     - `block_mode = lighting blocks` (`31-33, 36-44, 47`).
   - **Motion cost:** Slight (~10% less secondary hair motion on intense movement), usually imperceptible by eye.
   - **Engine compatibility:** Works with **any attention backend** (PyTorch SDPA, Comfy Kitchen, SageAttention). *(Warning: Avoid arbitrary custom block subsets—certain combinations trigger an `ffmpeg` NaN audio bug; stick to tested sets.)*

4. **Geiru Context Noise (Anti-Copy Seam Smoothing)**
   - Injects a fraction of the sampler's current noise into the held overlap frames—strongest at the front, fading linearly to `0` at the join—so H3 *reads* the held context instead of photocopying it verbatim.
   - **Recommended:** `strength = 0.8` (or `1.0`), `fade = linear`.

5. **Already using `NikoDemon80`'s `H3 Motion Context`?**
   - Drop **`Geiru Motion Context Adapter`** (1 node) between `H3 Motion Context` (v0.9+, `masked` hold mode) and your sampler/guider. It injects Keystone + Keystone Attention + Context Noise cleanly—and also supports `Chain Upscale` (`MC and Upscale`).

---

## 4. Transformer Block Map (MiniMax H3 Internals, Test 21)

One of `NerdNotes`'s biggest breakthroughs is mapping **which of MiniMax H3's 50 DiT blocks control which visual properties**:

| Block Range | Role Discovered |
|---|---|
| **Blocks `0–29`** | **Structure, motion, & audio alignment.** Do almost nothing for brightness/colour/sharpness transfer. *(fblissjr also confirmed audio attention must stay inside `0–29`; touching `30–49` collapses video.)* |
| **Blocks `30–39`** | **Primary carrier** of brightness (71%), saturation (91%), warmth (84%), contrast (85%), and sharpness (54%). |
| **Blocks `40–49`** | **Secondary / synergistic carrier** (especially warmth at 63% and contrast at 52%). Blocks **37 & 44** appear in every single property set; **36** appears in four of five. |
| **Blocks `45–49` (esp. `48, 49, 38, 31`)** | **Anti-sharpening / softening blocks.** Excluding `48, 49, 38, 31` from `30–49` yields **139%** sharpening transfer. |

**Minimal 90%-effect sets (for advanced `custom blocks` tuning):**
- **Brightness (10 blocks):** `31-33, 36-38, 40-41, 44, 47` *(suite default uses 13: `31-33, 36-44, 47`)*
- **Saturation (10 blocks):** `30-32, 34-37, 39, 42, 44`
- **Warmth (8 blocks):** `30, 34, 36-37, 39-40, 44, 47`
- **Contrast (9 blocks):** `34-37, 39-40, 42, 44, 47`
- **Sharpness (9 blocks):** `32-35, 37, 39-40, 42, 44`

---

## 5. Choosing the Right Long-Video Architecture

| Need | Best Workflow | Key Settings & Why |
|---|---|---|
| **Multi-clip story / dialogue / general chains** | **Geiru Toneido Default** (`Geiru Context` + `Keystone` + `Keystone Attention` + `Context Noise`) | Best anti-degradation over 10–50 clips. Render 1 clip at a time via **Geiru Chain** (`Approve` / `Run/Re-roll`). |
| **Fast continuous motion (1–2 min, zero cuts)** | **Geiru Hybrid Windows** + **Geiru Window Director** (`Clown Biker Babe`) | `context_length = 226`, `overlap = 39`, `switch_step = 6` (of 8) + `finished_handoff = ON` + `crash_protection = ON` + `keystone_attention = ON`. Keeps full-length latents in **system RAM** so GPU VRAM stays ~1 window! Window Director lets you approve, rewind, or **Replace selected** middle windows without redoing the whole video. |
| **Ultra-clean 1080p upscale & invisible joins** | **TrentHunter82's Two-Pass Strategy** | **Pass 1:** Fast 0.5 MP (`960×544`) clip chain. **Pass 2:** Join the whole Pass 1 video, latent-upscale to `1920×1088`, and run **1 single long pass** in kijai's H3 Context Windows (`141` frames, `39` overlap, `pyramid`, **2 steps**, `er_sde`, sigmas `0.75, 0.52, 0`) with Pass 1 audio **pinned at noise mask `0`** (preserves lip sync at zero token cost!). Reduced visible join jumps from 23/29 to **0/29**. |
| **Bridging two existing clips** | **Geiru Context** (front) + **Geiru Anchoring** (back) | H3 drifts toward whichever side has **more held frames**—give the cleaner/target clip more anchor frames than context frames, and **never let Context and Anchoring hold the same frame**. |
| **Fixing stutters / judder / skipped frames** | **Motion Jump Mask** + **MVEx Mask To Latent Space** | Automatically detects abnormal motion-vector spikes (~4 s on CPU), converts pixel mask cleanly onto H3's `1,4,4,4,4` latent grid via `MVEx Mask To Latent Space` (`temporal_method=max`), locks audio (`Solid Mask 0`), and resamples *only* the stutter frames in a 2nd pass. |

---

## 6. Audio Continuity: What Works & What Doesn't

Audio is still the hardest part of chaining H3:
- **Rule 1:** Always use **multiple-of-3 clip lengths** (`90, 141, 192, 243, 294, 345`). Non-multiples cause cumulative +15–17 dB build-up.
- **Rule 2:** Feather the audio overlap (`audio_feather_ticks = 8`) to hide subtle crackles where H3's audio VAE mangles clip tails.
- **Rule 3 (Best quality for dialogue/music/vlogs):** **Don't carry generated audio down a long chain if you can avoid it.** Pre-record or generate a master audio track, slice per clip, and lock it into the latent with **`VAE Encode Audio` → `Set Latent Noise Mask (Solid Mask 0)` → `Concat AV Latent`**. *(For loose lip-sync guidance, `roycho87` also used `noise mask = 0.5` in Test 15.)*
- **Rule 4 (Pass 2 Upscale):** Always pin Pass 1 audio at `mask = 0` during any 2nd-pass upscale/refine—otherwise Pass 2 refines mouths against an empty audio latent and destroys lip sync.
- **Audio reference timbre in prompts:** Reference `<Audio 1>` in `retention_analysis` as `reference - its vocal timbre guides the vocal delivery of <Subject 1> without copying the original signal`, and wrap spoken lines in `<d>[English]Hello?.. Is anyone there?</d>`.

---

## 7. Prompting & V2V Editing Rules (Learned the Hard Way)

### 7.1 Structured MiniMax H3 Ref2VA Prompt Format
Use **ComfyUI-H3-Prompt-IDE** (`ethanfel`) or follow the exact section schema:
```text
subject_definitions:
<Subject 1> is the [character] in <Picture 1>.

summary:
[reference generation] One-sentence summary of the clip.

retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved.

detailed_description:
Camera line FIRST + constant lighting/style rules.
[Shot 1]
Action description...

overall_soundscape:
Ambient sound.

non_diegetic_music:
N/A
```

### 7.2 Anti-Drift & Anti-Cut Prompt Levers (Free Wins!)
- **One `[Shot 1]` tag per continuous scene:** Re-using `[Shot 2]`, `[Shot 3]` inside the same continuous shot makes H3 hallucinate a camera cut and rebuild lighting/geometry.
- **Drop timestamps during continuous travel:** Timed beats (`At 00:02.000...`) doubled unintentional hard cuts in location-change chains (Test 25 vs Test 26). *(Our full timestamp rule: [production_learnings.md](production_learnings.md) Section 4E.)*
- **Explicitly lock the camera FIRST:** Put the camera line at the top of `detailed_description` and keep room descriptions short (long room descriptions make H3 open on a wide establishing shot). On locked-off shots, avoid any implied framing change (it triggers a cut). **Our rule:** write ONE sentence only, `Static shot on a tripod, with no camera movement whatsoever.` roycho87 also spells out that the camera never zooms/pushes in, but stacked ban lists caused drift in the tests cited in [minimax_h3_advanced_playbook.md](minimax_h3_advanced_playbook.md) Section 2C, and `h3_prompt_lint.py` flags them.
- **State look & detail as *constant* — ban "sharp" and "crisp":** Dropping words like `"sharp"`, `"crisp"`, `"saturated"`, and `"bright highlights"` cut contrast/texture build-up by **~1/3** (moving chains dropped from `1.12–1.21×` contrast creep to `0.94–0.97×`).
- **Repeat hair colour and wardrobe in every clip** (and optionally use hex codes for backgrounds/major colours, *not* hair or near-blacks).
- **Prompt the overlap in Hybrid Windows:** Word the first `1.6 s` of Window N+1 to match the exact end of Window N, describe *only* Window N's events (never summarize the whole video in every prompt), and counter the keystone's opening pose explicitly if the character changes pose (e.g., if Window 1 is seated and Window 7 is standing, explicitly write *"she stands in front of the empty armchair and never sits down"*).
- **Watch eye-line conflicts during camera arcs:** Stating where the character's eyes look during a 180°/360° camera arc causes the shot to snap back to frontal—H3 prioritizes the face over the camera move.

### 7.3 Targeted V2V Editing & Character Swap (`v7.5` Workflow)
From `workflows/minimax_wf/foxydits_sucks_slightly_less_at_making_workflows_v7.5.json`:
- **Single-pass beats two-pass for V2V character swaps.**
- **Binary latent masks only:** Partial masks (`0 < m < 1`) on video latents cause double exposures (two faces, four hands). Always convert pixel masks (from **SAM 3.1**, manual After Effects/mask video upload, or **Animated Mask Drawer**) using **`MVEx Mask To Latent Space`** (`drozbay/MaskVidExperiments`).
- **Crop Sampling to Mask:** Enable `Crop Sampling to Mask` in MVEx for surgical small-area edits or inserting a character into empty space, adjusting the prompt for the cropped region.
- **V2V Retention Pattern:** Mark `<Subject 1>` as `partially_preserved` (appearance from `<Picture 1>`, motion/timing from `<Video 1>`) and `<Video 1>` as `fully_preserved` (whole-video temporal structure, choreography, camera movement, background, lighting).
- **360° / Room consistency:** If a camera sweeps a room, anything outside the context window gets reinvented—feed a 90-frame (`3.75 s`) turnaround clip as `<Video 1>` or context reference.

---

## 8. What Failed or Wasn't Worth It (Save Yourself Time)

- **Anti-Burn LoRA on top of Keystone:** Positive on its own, but added **zero visible improvement** on top of `Keystone + Keystone Attention` over 30-clip still and 50-clip moving tests.
- **Geiru Prophecy (pre-rendering clean endings via Ollama):** Too inconsistent and compute-heavy compared to Keystone + Keystone Attention.
- **0.5-denoise per-clip refine on static/talking shots:** Aged faces 5–10 years by clip 5 and drifted backgrounds (NikoDemon80). Prefer **1-step refine** or **TrentHunter82's 2-step full-length Pass 2 context-window refine** instead.
- **Upscale prep pass (`0.1` denoise) before chaining:** Actually made continuation degrade *faster*.
- **Speed/Turbo LoRA caveat:** Different turbos handle held noisy frames *very* differently (`minimax_h3_ref2v_turbo_8step_v1.0_768p` worked cleanly; `silver_dareties` still degraded). Turn Turbo LoRAs **off** on hero passes when maximum motion & audio quality matter.
- **Single-clip tests & single-seed luck:** Drift is invisible on 1 clip (always test ≥ 5–10 clips), and seed-to-seed contrast variance (`0.98×` to `1.13×`) is larger than minor setting tweaks.

---

## 9. Action Plan for Our Local Setup (Radeon 890M / 48 GB VGM / ROCm)

Cross-referenced against [comfyui_rocm_playbooks.md](comfyui_rocm_playbooks.md) and our existing `Amuse\Models\` inventory:

### What We Already Have Ready
- `minimax_h3_ref2va_pruned-Q4_K.gguf` & `minimax_h3_fl2va_pruned-Q4_K.gguf`
- `qwen3vl_32b_minimax_h3-Q4_K_M.gguf` *(already patched in `ComfyUI-GGUF/loader.py`)*
- `minimax_h3_video_vae_fp16.safetensors` & `minimax_h3_audio_vae_fp32.safetensors`
- 48 GB pinned VGM + ~48 GB system RAM (plenty of RAM for `Geiru Hybrid Windows` RAM-offloaded full-length latents!)

### Highest-ROI Additions to Install
1. **Must-have custom nodes** (into `ComfyUI\ComfyUI\custom_nodes\`):
   - `https://github.com/roycho87/geiru_context_suite` *(v1.1.43+ — now includes `Geiru Clip Combiner`; no extra Python deps; works with PyTorch SDPA on ROCm—do **not** install CUDA-only SageAttention or enable experimental AOTriton!)*
   - `https://github.com/roycho87/geiru_audio_splitter` *(new Dec 15, 2026: all-in-one master audio recorder/editor/splitter snapped to H3's `17n + 5` grid, emitting ready-to-wire masked audio latents; zero extra Python deps)*
   - `https://github.com/Nebuluss/H3-AudioRetake-studio` *(starred by `roycho87`: browser-based local Whisper word-level audio & lip-sync retake studio inside ComfyUI `/audio-retake/`)*
   - `https://github.com/ethanfel/ComfyUI-H3-Prompt-IDE` *(clean structured Ref2VA prompting)*
   - `https://github.com/drozbay/MaskVidExperiments` *(required for H3 `1,4,4,4,4` binary latent masking & crop-sampling)*
   - `https://github.com/roycho87/Geiru_Motion_Jump_Mask_Experimental` *(optional: pure PyTorch CPU stutter/judder detector)*
   - Supporting packs used by roycho's JSON templates: `ComfyUI-KJNodes`, `ComfyUI-VideoHelperSuite`, `rgthree-comfy`, `ComfyMath`, `TrentHunter82/TrentNodes` *(optional transcription + video utilities)*.
   - Also see [production_learnings.md](production_learnings.md) Section 8 for additional Dec 15 ecosystem leads (`scottmudge/ComfyUI_MinimaxH3HybridLoader`, `alisson-anjos/TARA-H3`, `ethanfel/ComfyUI-SAM-Audio`, `Jalen-Brunson/ComfyUI-MiniMax-H3-PDD-Acc`, `NikoDemon80/ComfyUI-FastH3-Lora-Converter`, and GitHub `AGENTS.md`/`SKILL.md` references).
2. **Optional speed/quality models** (store in `Amuse\Models\` so ComfyUI shares them via `extra_model_paths.yaml`):
   - **8-step Ref2V Turbo LoRA** (`minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_resized_avg_rank_64_bf16`): cuts 890M render times from 20 steps (~13–22 min) down to 8 steps (~2.5× faster) and is the exact LoRA validated across `NerdNotes`.
   - **3D Latent Upscaler** (`minimax_h3_latent_upscaler_3d_bf16.safetensors` + `LBH-123-AI/Comfyui_Minimax_h3_latent_Upscaler`): enables fast `0.4–0.5 MP` (`864×480` or `960×544`) Pass 1 renders + 2-step Pass 2 latent upscale & join smoothing.
   - **Kijai's `minimax_h3_video_vae_int8_convrot.safetensors`** & **TaeH3 (`taeh3.safetensors`)**: faster VAE decode (identical to fp16 to 3 decimals) and fast live previews—test on ROCm `gfx1150` first before replacing fp16 VAE.
   - **SAM 3.1 (`sam3.1_multiplex_fp16.safetensors`)**: if you want `v7.5` text-prompted V2V character swap / insertion.

### Radeon 890M Practical Sweet Spots
- **Fast aligned clip length:** **`90` frames (3.75 s)** or **`141` frames (5.88 s)** at **`0.4–0.5 MP`** (`864×480` or `960×544`, multiple of 32) for Pass 1—both land cleanly on H3's 17-frame video blocks *and* 40-step/s audio grid.
- **Reference budget:** Remember our [1-Reference Rule](comfyui_rocm_playbooks.md) on 890M—extra reference images/videos add heavy token compute; keep `<Video>` references capped around `768×768` max and use clean single-angle character stills on solid studio backdrops (NikoDemon80 also confirmed clean studio references beat raw scene frames for avoiding background leakage). For `Ref2VA`, do not feed the multi-panel sheet itself; see [character_study_recipe.md](character_study_recipe.md).
- **Attention backend:** Keep stock PyTorch ROCm Flash Attention (`Geiru Keystone Attention` is backend-agnostic). Leave `TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL` **unset** and launch via standard `ComfyUI/run_amd_gpu.bat`.
