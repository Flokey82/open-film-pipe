# MiniMax H3 Advanced Prompting, Filmmaking & Acceleration Playbook

Empirically verified techniques distilled from open-source MiniMax H3 agent skills and production studies (Dec 15, 2026), filtered to complement [production_learnings.md](production_learnings.md), [roycho87_minimax_h3_guide.md](roycho87_minimax_h3_guide.md), and [comfyui_rocm_playbooks.md](comfyui_rocm_playbooks.md).

> **Sources:** [`teskor-hub/minimax-h3-skill`](https://github.com/teskor-hub/minimax-h3-skill), [`phileiny/h3-storyboard-skill`](https://github.com/phileiny/h3-storyboard-skill), [`Mithoslol/Filmworkbench`](https://github.com/Mithoslol/Filmworkbench), [`zxcHolmes/minimax-h3-studio`](https://github.com/zxcHolmes/minimax-h3-studio), and [`Blakeem/ComfyUI-ContextAnchoredTileRefine`](https://github.com/Blakeem/ComfyUI-ContextAnchoredTileRefine) (`docs/h3-video-chunking-findings.md`).

---

## 1. ComfyUI Token-Stream & Tagging Rules (What Stock Nodes Actually Do)

1. **Zero prompt rewriting & raw tokenization:** ComfyUI feeds your prompt verbatim into Qwen3-VL (no MiniMax hosted prompt rewriter, no chat template). Official structure only exists if you write it yourself.
2. **Manual Line-1 alignment headers for `FL2VA` / `I2VA` / `L2VA`:** ComfyUI only prepends `"<Picture 1>: "` (and `"<Picture 2>: "`). Put the exact alignment header on Line 1 + **one blank line** before `integrated_multimodal_description:`:
   - **I2VA:** `For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.`
   - **FL2VA:** `How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.` *(S.SS = exact `frames / 24` to 2 decimals.)*
   - **Style opening placement:** In `fl2va` (`integrated_multimodal_description:`), put style **after** `[Shot 1]`. In `ref2va` (`detailed_description:`), put 1–2 style sentences **before** `[Shot 1]`.
3. **Fixed category injection order & silent renumbering trap (`Ref2VA`):**
   - ComfyUI always prepends slots in fixed order: (1) all `ref_images` → `<Picture i>:`, (2) all `ref_videos` with each video's `ref_video_audio_k` injected **immediately before** its `<Video k>:`, (3) all standalone `ref_audios` → `<Audio j>:`.
   - **Trap 1:** Wiring a video soundtrack silently claims `<Audio 1>` and shifts standalone audio to `<Audio 2>`.
   - **Trap 2 (silent failure):** Standalone voice audio **must** wire to the `ref_audios` group, **never** `ref_video_audios` (fails silently with zero ComfyUI error). In API JSON our working key is `ref_audios.ref_audio_1`.
   - **Trap 3:** Reference audio **never enters Qwen3-VL** (only the bare `<Audio j>:` text label does; the waveform goes via Audio VAE straight to the DiT). Describing the audio file's tone in text does nothing—put delivery/emotion outside `<d>`.
   - **Trap 4:** Reference videos longer than target `length` are **silently head-truncated** and trimmed down to `17k + 5` (e.g., 20 frames silently becomes 5!). Always trim `<Video k>` per segment before wiring.
4. **Strict `<Subject N>` vs. `<Picture N>` vs. `<Video N>` semantics:**
   - **Identity belongs ONLY in `<Subject N>`**—never give a character/costume/prop reference image a standalone `<Picture N>` line in `retention_analysis` (creates a competing identity carrier).
   - **Standalone `<Picture N>`** is strictly for concrete frame/composition anchors (first frame, keyframe, last frame, composition anchor).
   - **Multi-asset merge pattern:** `<Subject 1> is the woman whose appearance comes from <Picture 1> and whose walking motion comes from <Video 1>.`
   - **Separate full-res photos beat 3×3 turnaround grids in `Ref2VA`:** Even at `ref_image_size="max"` (2048 px), a 3×3 grid gives only ~680 px/panel and gutters compete with the scene. Feed 2–4 separate full-res angle photos merged into ONE `<Subject N>` (and declare `<Picture 1> and <Picture 2> are TWO ANGLES OF ONE PERSON` + `people_count` so H3 doesn't clone the actor).
   - **Invisible mannequin for costume refs:** Any face inside a wardrobe ref counts as a candidate extra person; render costumes on an invisible mannequin (empty collar/cuffs).
   - **Always write `non_diegetic_music: N/A`** when you want no score—omitting the field causes H3 to hallucinate background music. Keep `non_diegetic_music` strictly to instrumentation/tempo/dynamics (no abstract mood essays).

---

## 2. Dialogue, Voice Cloning, Acting & Beat Density

### A. Beat Density & The `<d>` Tag Finding (Controlled 3-Arm PSNR Proof)
- **Beat density freezes faces:** Packing many facial beats into one long close-up causes H3 to average them to near-static (`37–42 dB` PSNR). Splitting into **2–3 s shots with 1 primary expression beat (max 2–3)** restores full expressiveness (`22–23 dB`) **even with zero dialogue**.
  - *Exception:* Full-body locomotion/action handles 8–9 sequential beats in 3 s reliably across seeds—split action shots for angle changes, not beat count.
- **`<d>` steals screen time from neighboring shots:** Adding a `<d>` tag (including off-screen VO) boosts the speaking shot's duration and motion range (`+29f`, `19 dB`), **but squeezes adjacent shots** and can erase background continuity established in Shot 1. Keep background-continuity beats in separate clips from `<d>` shots when possible.
- **Expression requires head ≥ 1/3 frame height:** In controlled A/B tests, knee-up (`head = 1/7 height`) flattened expressions and physique while chest-up (`head = 1/3 height`) executed the exact same beats cleanly. Distant identity blur is a system-level H3 limit—use wide shots for space and big body actions only.

### B. Dialogue Pacing, Syntax & Seed Discipline
- **Exact clip-length formula (`Filmworkbench`):**
  `seconds = start + (words × 0.28) + (1.2 × speaker_changes) + 1.0 (end tail)`
  *(Use `start = 0.5 s` for opening clips, `5.0 s` for continuations; English speech averages `~2.7 words/s`.)* Also budget **`1.3–1.5 s` tail-collapse margin** because H3 degrades in the final `1.2–1.7 s`.
- **Mouth motion spans the entire speaking shot:** Never place post-speech reactions (swallowing, blinks, settling) inside the same speaking shot—move them to the next shot.
- **5 Causes of Dialogue Repetition / False Starts / Leaked Speech:**
  1. **Meta-speech words outside `<d>` get spoken aloud:** Never write `say / sentence / word / line` outside `(S1) says: <d>...</d>` (even `"he says this one sentence once"` leaked into spoken audio!). Never write `"lips parted as if about to speak"` on silent beats—specify closed lips.
  2. **Continuation words trigger garbled false starts:** Drop `continuing`, `says the rest of it`, and leading `And...`.
  3. **Short dialogue in a long clip loops the line:** Fill post-speech time with an explicit quiet physical activity (turning pages, tidying, waiting) or shorten the clip.
  4. **Speech rhythm is bound to the SEED, not the prompt:** Changing prompt text on the same seed reproduces identical Whisper word timestamps to `0.01 s`. **When speech stumbles/mumbles/repeats, change seed first (2–3 seeds per dialogue shot).**
  5. **Conflicting global vs. shot pace words:** Grep shared prompts so `brisk` and `unhurried` never coexist.
- **4-Section `<Audio 1>` Voice Binding (3/3 blind wins, `Filmworkbench`):**
  1. `subject_definitions`: `<Audio 1> is the voice-timbre reference for <Subject 1>.`
  2. `summary`: `[reference generation + audio reference]`
  3. `retention_analysis`: `<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 1> without copying the original signal or its words.`
  4. Inline at dialogue: `<Subject 1> (S1), in the same voice referenced from <Audio 1>, with her low, warm voice, says ...`
  - **Acoustic-only fixed voice trait:** Lock timbre (`low, warm`), **never mood** (`calm` fights against a frightened line).
- **Special dialogue tags:**
  - **Voiceover:** `The man (S1) says in an off-screen voiceover: <d>[English] ...</d> while his lips remain completely closed.`
  - **Cross-cut speech:** Place `<scenetrans>` at both sides of a line spanning a cut + `"continues seamlessly across the cut"`. Use `<cutoff>` for lines cut off by clip end.
  - **Timed internal cuts (opening clips):** Up to 3–4 shots per clip; place cut at `line_end + 0.3 s` to a close-up and write `Right after the cut, <Subject 2> answers at once` (omit `answers at once` and add `+2 s` on emotional beats).

### C. Acting, Micro-Performance & Transitions
- **Emotional Moments Choreography (4/4 blind wins, CU/MCU only):** Choreograph **`eyes first → head/lips`** (1–2 tiny cues max; avoid gesture lists and intense emotion adjectives) + add `one quiet breath from <Subject 1> after the line` to `overall_soundscape`.
- **Internal-state phrasing > delivery adverbs:** Put one short phrase of inner state between `says` and `<d>` (e.g., `says tenderly to <Subject 1>, almost in passing, hiding how moved he is:`) while retaining `clearly and audibly` (drops volume 0.3–2.3 dB otherwise).
  - **Local A/B Caveat (Dec 15, 2026 — `bench_3a` vs `bench_4a`/`4b` on `90f` `b25-49-int8`):** Combining a long pre-speech action (`0.0–2.15 s` drag/exhale) with a repression cue (`"hiding how pleased he is"`) locked the upper face (`33.4 dB` PSNR) so only the mouth moved ("detached mouth"), on **both** 6-step `Pika-H3-Flex` and 8-step `lightx2v`. Prompting **whole-face speech coupling** right from speech onset (`eyebrows lifting gently, head tilting/nodding lightly in rhythm with his words, cheeks and jaw moving together organically`) fixed it immediately on 6-step `Pika-H3-Flex` (`17/18` acting steps, median `25.2 dB`, `27.24 min` vs `36.64 min` on `lightx2v`) — just keep smile cues restrained (`1` cue max) so deadpan lines don't turn into broad grins! On playback, `4B` (`lightx2v` 8-step `res_multistep` + explicit `lowers hand away from lips` narration) had the cleanest small-prop/cigarette physics while `4A` (`Pika-Flex` 6-step `lcm` + coupled face motion) had the most natural facial acting (faster whole-face movement also masks minor lip micro-smearing). Combine both prompt patterns, and keep `--no-pika-flex --lora minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors --steps 8 --sampler res_multistep` handy for tricky hero prop shots!
- **Additive smile control:** H3 auto-completes smile cues into goofy grins. Use 1 active cue + explicit frozen-anatomy list (cheeks/brows/eyes unmoved, no teeth, `"smooth flat skin at the outer corners of the eyes"` to avoid crow's feet).
- **Hide state/design transitions behind occlusion:** Close eyes / dip head / cut → change underneath → reveal (avoids rubbery morphing). If a ref has half-closed eyes, describe closed eyes as `"each eye narrows evenly into a single smooth curved line with no part of the eye showing behind it"`.
- **Expression retraction:** Requires a motivated action + `≥ 1.5 s` tail + verbatim check (`"Compare the final frame to the first frame after the cut: the face in both frames must look identical"`).
- **Three Opposite Rules for "Don't Move":**
  - **Objects:** Detailed positive state (`pen stays in contact with desk, same distance from folder from frame 1 to last frame`).
  - **Humans:** Never write `completely still` / `nothing changes` (freezes the shot). Add an **idle-life noise floor** (chest breathing, involuntary eye micro-shifts, weight settling, blinks) and fill holds `> 2 s` with countable micro-events in order (`first… then…`) so H3 doesn't compress them. Timestamp them only on a locked-off static hold where ordering alone failed.
  - **Camera:** Write **ONE sentence only** (`Static shot on a tripod, with no camera movement whatsoever.`). Defensive ban lists (`no push in, no zoom, no dissolve`) *caused* drift and delayed cuts!

---

## 3. Spatial Continuity, Camera Blocking & Physics

1. **Two Empty Views per Room (`A` main + `B` reverse):** Wire **both** empty room views into `refs` on every clip in that room (and describe ONLY the visible side per shot). **Avoid hanging center lamps** (H3 drops them right behind heads in CUs; stick to wall/table lamps).
2. **Camera Move Reliability & Global-Motion Rule:**
   - **Reliable:** Static, OTS, low/high angle, insert, wide, push-in, pull-out. **Small-test OK:** Zoom-in, arc shot, roll. **Unreliable:** Truck, pan, pedestal, tilt-then-cut, rack focus. **Avoid:** First-person POV.
   - **Camera motion is global per clip:** Cut clips = 100% static; moving-camera clips = zero cuts (mixing static + push-in interpolates away the hard cut).
   - **Arc Shot anti-spin:** Lock body (`feet, hips and shoulders stay facing the same direction`) + describe **background parallax** (`the lamp slides from the right edge to the left and out of view`).
   - **Prevent body-horror neck twists:** Cap camera at 3/4 behind and add `chin never goes past shoulder; head and chest face the same general direction`.
   - **Lead-in (`引子`) for unseen reverse angles:** Prepend a `1.5 s` `[Shot 1]` matching the scene plate's native angle, then cut in `[Shot 2]` describing **observable visual consequences** (frontal vs 3/4 profile, swapped rear wall) + a background falsifier, and trim `[Shot 1]` in post. Once one good shot lands, extract a clean neutral settled frame as a master `<Picture N>` composition anchor (never chain `A→B→C`).
3. **Scale & Distance — Edge Crops & In-Frame Rulers:** Never use fractions (`two thirds tall`) or metric units (`5 cm`). Specify exact frame-edge crops (ear tips vs top edge, base cropped off bottom) and in-frame object rulers (`a band of bare dry wood as wide as the mug is tall`).
4. **Preventing Physical Glitches:**
   - **One-time events (gunshot, door slam):** Name the event **once** (zero prohibitions), put it early, and block repetition by filling the rest of the clip with aftermath state.
   - **Body-part-as-subject for prop manipulation:** Declare `the moving thing is the hand; the [prop] is only carried`, trace joint path, state zero palm-to-prop gap, start hand touching prop on Frame 0.
   - **Never shoot collisions, object-splitting, or unbounded liquid pours on camera:** Shoot the arm sweep / anticipation → cut → aftermath already on the table + foley SFX. Cap liquid explicitly (`as far as X and no further`; ban `widening`/`spreading`).
   - **Never write `camera` as a held object** (spawns a physical camera/phone prop!).

---

## 4. Automated QC & Post-Production Discipline

1. **Enlarged Face Crop for Eyelines (`Filmworkbench`):** Always inspect an **enlarged face crop side-by-side with the full frame**—jumped bad-eyeline detection from 1/4 → **3/4 with 0 false alarms**.
2. **Blind-First Whole-Film Review:** Review frames + Whisper transcript **before** reading the script/plan (caught **16/28** real faults vs 0 full / 6 partial when starting with the plan).
3. **PSNR Beat-Check Scale (`phileiny`, 0.2 s step):** `> 45 dB` = static/frozen; `30–40 dB` = breathing only (**failed expression beat**); `18–28 dB` = clear acting/motion; `< 15 dB` = scene cut.
4. **Pause Audit (`≥ 2.0 s`):** Only trim dead air **at existing hard cuts** (zero jump cuts, never after adding score music), then re-run Whisper to confirm zero clipped words.
5. **Same-Seed Segment Splicing:** Changing prompt text inside one segment while keeping seed + segment layout keeps the cut on the exact same frame—splice Segment 1 from Take A + Segment 2 from Take B cleanly in `ffmpeg`.
6. **Whisper QC Traps:** Whisper hallucinates `"Thank you."` in quiet tails; always check lips frame-by-frame—if audio leaked while lips stayed closed, keep the visual take and replace audio with room tone.

---

## 5. High-ROI Acceleration, Hybrid Models & Upscaling Specs (For Next 890M Benchmarks)

| Component | Exact Model / Setting | Measured Advantage & Caveats |
| :--- | :--- | :--- |
| **Hybrid Production Base (`FL2VA` + `Ref2VA`)** | `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors` (`smhfacct`) or on-the-fly [`scottmudge/ComfyUI_MinimaxH3HybridLoader`](https://github.com/scottmudge/ComfyUI_MinimaxH3HybridLoader) | Proven production base in `Filmworkbench`: combines `FL2VA` realism & Frame-0 adherence with `Ref2VA` `<Picture>` + `<Audio>` conditioning (~20.97 GB, fits our 48 GB VGM, native `gfx1150` HIP WMMA `int8_linear` vs GGUF's ~⅓ speed penalty!). |
| **`Pika-H3-Flex` (6-Step LoRA — BOTH `fl2va` & `ref2va`)** | `Pika-Labs/Pika-H3-Flex` (BF16, 2 GB each); **6 steps**, **`lcm`**, sigmas `1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0`, shifts `12 / 3` | **Major upgrade over `lightx2v`:** `zxcHolmes` dropped `lightx2v ref2v` because it smeared fast motion into streaks; `Pika-H3-Flex` stayed streak-free at 25% fewer steps (6 vs 8). |
| **`pi-H3 1.5` (2-step / 4-step DWD — `fl2va` only)** | `Lakonik/pi-H3` (`int8_convrot`, 2.19 GB) via `ComfyUI-piFlow` | Skips video VAE decode completely (~3–4× faster than 8-step on `fl2va` T2V/I2V/FL2V; no `Ref2VA`). Ideal for rapid silent cutaways / blocking. |
| **`FastH3 OmniRef` (8-step Ref2VA base)** | `fasth3_omniref_8step_pruned_int8_convrot` (22 GB), `euler`, shifts `12 / 3`, VSA keep 10% | Standalone Ref2VA base replacing smeared `lightx2v`. |
| **Built-in `Model Sparse Attention` (`Sol-Attn`)** | Core `comfy_extras/nodes_sparse_attention.py`: `sol-attn`, **`tau = 1.3`** (`tau = 1.0` + first 2 blocks dense for `pi-H3`) | Already compiled for `gfx1150` HIP WMMA in `comfy_kitchen`! Keeps text/ref/audio rows exact; ~2× faster at 768p (**caveat:** watch for warping at lower res like `768×576`). |
| **Sol-H3 Fast Video VAE** | `minimax_h3_sol_vae_int8_convrot.safetensors` (1.99 GB, `Comfy-Org/MiniMax-H3`) | 24-layer non-causal ViT3D decoder → **~2.5× faster VAE decode**, zero OOM. |
| **Video Upscaling (Stage 2)** | **Option A:** `Comfy-Org/RelayVSR` (4.8 GB INT8 + 0.12 GB Flash VAE — 7× faster than SeedVR2). **Option B:** `LBH-123-AI` 3D conv latent upscaler + 2-step S2 refine + verbatim S1 audio. | Never use untrained latent upscalers (`kijai`); never spatially tile moving-camera H3 video (`Blakeem` — fixed seam line cuts across moving pans; use `22f` frozen-head temporal chunking instead, and note ComfyUI's H3 lacks `scale_latent_inpaint` override). |
| **Ref-Video Speedup (`Ref2VA`)** | Downscale `<Video k>` inputs to `544p` (`960×544`) or `384p` (`672×384`) while generating at `768p` | Cuts Ref2VA render time up to **2.9×**. |
| **Sampler Tuning** | `MiniMaxH3SigmaShift` (`shift_video = 12.0`, `shift_audio = 3.0`); A/B `res_multistep` + `beta`/`normal` vs `simple` on Ref2VA | Worth testing at fixed seed when motion feels over/under-cooked; never stack EasyCache/Spectrum with audio (corrupts voices). |

---

## 6. Deep-Sweep Additions & Corrections (ROCm, Hugging Face, Retakes & Ecosystem)

1. **Exact `fl2va` vs. `ref2va` Tensor-Diff Correction (`scottmudge/ComfyUI_MinimaxH3HybridLoader/minimax_h3_analysis.md`):**
   - Diffing all 932 tensors proved **~97% of weights are identical (`cos ≥ 0.9997`)** — including attention, MLPs, `token_refiner`, and `condition_proj`. Divergence is **uniform across all 50 blocks (`relMean 0.73–0.77`)**, not an early-vs-late gradient.
   - Only **3 tensor groups diverge:** `blocks.{0..49}.adaln_proj.linear.*` (43.5M params, routes ref/text/audio/video), **`final_layer.adaln_proj.linear.*`** (86K params, `relMean 1.610`, `minCos -0.830` — likely root cause of `ref2va`'s quality drop), and `final_layer.{audio_out,video_out}`.
   - **Best hybrid hypothesis:** `fl2va` base + overlay **only `blocks.{0..49}.adaln_proj.linear.*`** from `ref2va` (excluding `ref2va`'s degraded `final_layer.adaln_proj` & heads). For single-file convenience (19.53 GB instead of two), `smhfacct/Minimax-H3-fl2va-ref2va-hybrid-models` ships `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8.safetensors`.
2. **`comfy-kitchen` `gfx11` ROCm Watch-Item (`Comfy-Org/comfy-kitchen#418`):**
   - Open issue `#418` reports `Sol-Attn` on `gfx1100` is currently **77% dominated by the producer pass** (and `0.2.43` regressed 43% vs `0.2.42`). Measure carefully on our `gfx1150` (`0.2.44`) before enabling globally, and track `#418` for the upstream fix.
   - `city96/ComfyUI-GGUF` has not merged MiniMax H3 support (last commit Jan 2026) — keep our local `loader.py` patch for GGUF checkpoints.
3. **Exact `Comfy-Org/MiniMax-H3` Official File Sizes (Hugging Face):**
   - `minimax_h3_{fl2va,ref2va}_pruned_int8_convrot.safetensors` (**19.53 GB**) | `_pruned_w6a8.safetensors` (**14.89 GB**) | `_pruned_fp8_scaled.safetensors` (**19.52 GB**) | `_pruned_bf16.safetensors` (**37.46 GB**)
   - `loras/pika_h3_flex_{fl2va,ref2va}_v1_bf16.safetensors` (**1.82 GB** each) | `minimax_h3_{fl2v,ref2v}_turbo_4step_*_bf16.safetensors` (**1.82 GB**)
   - `model_patches/minimax_h3_fun_controlnet_union_2.0_pruned_int8_convrot.safetensors` (**4.22 GB**)
   - `text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors` (**25.28 GB**)
   - `vae/minimax_h3_sol_vae_int8_convrot.safetensors` (**1.85 GB**) | `minimax_h3_video_vae_int8_convrot.safetensors` (**2.62 GB**)
   - Top community LoRAs on HF: `fal/MiniMax-H3-Realism-People-LoRA`, `akatz-ai/MiniMax-H3-Character-Swap-LoRA`, `WarmBloodAban/Minimax-h3_Singularity`.
4. **Surgical Retakes, Distant Faces, Live Previews & Edit Traps (`Nebuluss`, `iv-studio`, `ComfyUI-Agent-Kit`):**
   - **`minimax_h3_image` INT8 edit over-sharpening (`iv-studio`):** `minimax_h3_image_pruned_int8_convrot` is clean for T2I but tends to over-sharpen ImageEdits (explains our chained-edit haloing!). Consider **`Qwen-Image-2.1-Turbo`** (8-step multi-ref edit) and **`Ming-Image-0.2-Design`** (native 4-channel RGBA transparent sprites) as companion image tools.
   - **Live step previews (`madebyollin/taehv`):** Drop `taeh3.safetensors` (9.8 MB) in `ComfyUI/models/vae_approx/` + `ModelPreviewOverrideKJ` (`ComfyUI-KJNodes`) to abort broken takes in ~20 s.
   - **Distant face rescue (`Carasibana/ComfyUI-H3-FaceRefine`):** Tracks, crops (`auto_capped_768`, `crop_factor=2.5`, `size_smooth_window=51`), re-renders through H3, and stitches (`face_only`, `undetected_frames=fade_out`) to overcome H3's `<1/3 head height` face mush limit.
   - **Zero-training `RefMod` characters (`ComfyUI-MiniMaxH3Mod`):** Reusable character embeddings from up to 6 photos + 1 voice clip without CUDA LoRA training.
   - **Retake binary-mask & complement-stem rules (`Nebuluss`):** Fractional video noise masks print a latent grid on H3 unless patched (`H3PerFrameDenoise`) — always use binary masks (`0`/`1`). For SFX retakes, split `Sound = source - Voices` (via Mel-Band RoFormer) and feed only `Sound` with `video mask = 0` to cut voice bleed to `-85 to -94 dB` while keeping video MD5-identical.
   - **GPU orchestration (`iv-studio`, `comfy-skills`):** Query `system_stats` live `vram_free` before launches, call `POST /free` **only when switching model families** (keep weights warm across same-family batches), and run non-blocking async submission with up to 3600 s polling.
   - **Audio-first & Multi-engine expansion:** Local TTS-first dialogue (**Qwen3-TTS**, **FishAudio Drama 3** 35B MoE, **VoxCPM2**, or our already-cached **MOSS-TTS / VibeVoice / Kokoro** + **Whisper**) locked via `Set Latent Noise Mask (0)` eliminates speech retries; **`LTX-2.5`** (multishot + 50 fps + audio; we already have `gemma-4-12b-it-GGUF` cached!) and **`ACE Music V1 Flash`** (native in ComfyUI `v0.49.1`) round out the broader stack.
   - **Daily H3 index:** [`wildminder/awesome-minimax-H3`](https://github.com/wildminder/awesome-minimax-H3).
