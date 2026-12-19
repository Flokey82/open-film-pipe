# Videogen Cross-Project Production Playbook & Learnings

Distilled, empirically verified lessons from local AI filmmaking on this machine (**Windows, AMD Ryzen AI 9 HX 370 / Radeon 890M `gfx1150`, 48 GB VGM, ROCm**). Applies across all projects under `projects/<name>/`.

*(See also: [minimax_h3_advanced_playbook.md](minimax_h3_advanced_playbook.md) for distilled community prompting, acting, QC, `Pika-H3-Flex`/`pi-H3`/`Sol-H3 VAE`, and `b25-49` hybrid specs; [comfyui_rocm_playbooks.md](comfyui_rocm_playbooks.md) for ROCm/VRAM stability; [roycho87_minimax_h3_guide.md](roycho87_minimax_h3_guide.md) for long-video internals; and [character_study_recipe.md](character_study_recipe.md) for 4-view turnarounds.)*

---

## 1. Measured Local Timings & Speed Benchmarks (Radeon 890M, ROCm)

| Pipeline | Resolution / Settings | Measured Time | Notes |
| :--- | :--- | :---: | :--- |
| **MiniMax H3 Image** (T2I) | `1344×1024`, 6 steps (`euler/simple`) | **~65 s** | Shares `qwen3vl_32b_minimax_h3-Q4_K_M.gguf` with H3 Video (zero 32B reload penalty). |
| **MiniMax H3 Image** (1-ref Edit) | `1344×1024`, 6 steps | **~6.2 min** | Sweet spot on 890M (respects the 1-Reference Rule). |
| **MiniMax H3 Image** (2-ref Edit) | `1344×1024`, 6 steps | **~14.8 min** | Use sparingly; prefer 1-ref chaining when possible. |
| **MiniMax H3 FL2VA** (8-step Turbo `v1.0`) | `768×576` (4:3), `res_multistep/simple` | `39f`: **~13–15 min**<br>`90f`: **~41 min**<br>`141f`: **~81–88 min** | `minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors` |
| **MiniMax H3 Ref2VA** (8-step Turbo `v1.1`, `Q4_K.gguf`, dense) | `768×576` (4:3), `ref_image_size="match"`, 1i + 1a | `39f`: **~14.5–16.8 min**<br>`90f`: **~42–46 min**<br>`141f`: **~85 min** | Legacy `Q4_K.gguf` + `lightx2v` 8-step + `fp16` VAE |
| **MiniMax H3 Ref2VA (NEW VERIFIED DEFAULT)** (`b25-49-int8` + 6-step `Pika-H3-Flex` + `Sol-H3 VAE`, **DENSE**) | `768×576` (4:3), `lcm` + `ManualSigmas`, shifts `12/3`, 1i + 1a | `39f`: **8.53 min** (`511.7 s`, cold DiT)<br>`90f`: **24.08 min** (`1444.6 s`, warm) | **Nearly 2× faster** than legacy `Q4_K.gguf` (`42–46 min` → `24.08 min` on `90f`!), **~13.5 GiB less VRAM**, vastly better acting, smoke exhales, eyes & hand/prop physics. **Keep attention DENSE at `768×576`!** |
| **MiniMax H3 FL2VA (NEW VERIFIED DEFAULT)** (`b25-49-int8` + 6-step `Pika-H3-Flex fl2va` + `Sol-H3 VAE`, **DENSE**) | `768×576` (4:3), `lcm` + `ManualSigmas`, shifts `12/3`, `--auto-header` | `90f`: **28.84 min** (`1730.6 s`, warm) | **~30% faster** than legacy `Q4_K.gguf` (`~41 min` → `28.84 min`); 100% Frame-0 pixel lock, natural `--idle-life seated_listening` blinks/glances, pure silence (`-72.1 dB`). |
| **MiniMax H3 Ref2VA** (`Sol-Attn tau=1.3, start=0.0` at `768×576`) | `768×576` (4:3), `min_tokens=4096` | `39f`: **6.19 min** (`b25-49-int8`) / **8.86 min** (`Q4_K`) | **DO NOT USE for production at `768×576`:** empirically confirmed `kijai`'s low-res sparse-attention warning — degraded eyes + smeared/floating small props (cigarette/Zippo) on both `1C` and `2B`! Reserve `Sol-Attn` for higher-res (`1024×768`/`1344×768`) or test `start_percent=0.2, end_percent=0.9` / `spark-attn` only for rough drafts. |

**Golden Testing Rule:** Always validate any new prompt pattern, atmospheric effect, or workflow change on **1 single `39f` (~14 min) or `90f` (~42 min) clip** (or 1 single 6-min still) before launching a multi-hour batch!

---

## 2. ComfyUI API & Pipeline Gotchas

1. **`LoadAudio` only scans the root of `ComfyUI/ComfyUI/input/`:**
   - ComfyUI's `LoadAudio` uses non-recursive `os.listdir(input_dir)`. Passing a subfolder path like `fresh_eggs/voice_dad.wav` fails validation.
   - **Fix:** Always stage reference audio WAVs at the top level of `ComfyUI/ComfyUI/input/` using a project prefix (e.g., `<project>_voice_<char>.wav`).
2. **`Autogrow` API JSON key format:**
   - `MiniMaxH3ImageConditioning` expects `"images.image_1"`, `"images.image_2"`, etc.
   - `MiniMaxH3ReferenceToVideo` expects `"ref_images.ref_image_1"` and `"ref_audios.ref_audio_1"`.
   - Always set `"ref_image_size": "match"` on 890M so reference images downscale to the generation pixel area instead of bloating attention tokens at `2048px`.
3. **Portrait reference padding before ImageEdit:**
   - `ImageScale(crop="disabled")` stretches mismatched aspect ratios. Before feeding a portrait/cropped reference into a landscape (`4:3` / `16:9`) edit, pad/letterbox it onto a neutral canvas matching the target aspect ratio.
4. **Live LoRA discovery:**
   - Downloading a new `.safetensors` LoRA into `Amuse/Models/loras/` is immediately picked up by ComfyUI's `/object_info` without restarting ComfyUI.
5. **Safe backups & resumable batches:**
   - Always copy untouched stills into `stills/backup_<stage>/` before running a global style/atmosphere edit pass.
   - Archive v1 clips into `clips/v1_archive/` before running a `--skip-existing` re-render pass so old takes aren't accidentally skipped.

---

## 3. Set, Spatial & Prop Continuity

1. **2-Step Set Architecture ("Cutaway Master"):**
   - Generate **one** open-top isometric cutaway master of the room first (`set_cutaway_master.png`) to lock furniture count, architecture, and spatial layout (e.g., zero doors, exact wall decor).
   - Derive every individual camera wall plate from that cutaway master.
2. **Camera Distance & Foreground Parity Across Walls:**
   - Verify table/foreground width matches across opposing seats *before* placing actors. If one wall renders further away, precision-crop or reframe the wall plate to match pixel dimensions first.
3. **Independent Branching from Clean Base Stills (Prevent Drift & Repeated Artifacts):**
   - Never derive Shot B (50% smoke/fog/rain) from Shot A (45% smoke/fog/rain) — ImageEdit will clone the exact same static wisps/artifacts across cuts!
   - Always branch every atmospheric state **independently from the clean 0%-effect character base still** using distinct seeds. This also locks studio brightness, cabinets, counters, lamps, and prop labels identically across every cut.
4. **Dedicated Prop Reference Sheets & POV Mirroring:**
   - Generate clean reference sheets for recurring tableware, glassware, bottles, or hero props.
   - **Mirror check:** On frontal actor shots, the actor's *right* hand is on the **viewer's left**; when cutting to the actor's overhead POV, their right hand moves to the **viewer's right**. Always double-check cutlery, glass placement, and spoon orientation across frontal ↔ POV cuts!

---

## 4. Prompting Rules (Image & Video — Learned the Hard Way)

### A. The Pink-Elephant Rule (CRITICAL)
Both `MiniMax H3 Image` and `MiniMax H3 Video` latch onto forbidden nouns in negative instructions and *generate* them:
- ❌ `"ZERO smoke near mouth"` / `"well away from his closed mouth"` → creates a smoke puff right on the mouth!
- ❌ `"zero smoke rising from wineglass"` → makes the wineglass smoke!
- ❌ `"zero wind or hiss"` → generates breathy wind/hiss audio!
- ✅ **Always frame positively:** `"smoke strictly across the rear wall, clean foreground air"`, `"quiet still indoor kitchen room tone only"`.

### B. Clocks, Text & Numerals
- Never rely on raw digital time strings (`"2:15"`, `"11:55"`) alone in image prompts — models hallucinate garbled digits.
- **Fix:** Specify `"minimalist white clock face with ONLY tiny black tick-marks, ZERO numbers or digits"` AND describe explicit geometric hand angles (`"short hour hand pointing lower-right to 4 o'clock, long minute hand pointing lower-left to 7 o'clock"`).

### C. Pure Black-and-White Monochrome
- Lighting cues like `"brass"`, `"warm glow"`, or `"candlelight"` leak subtle sepia/yellow tint into B&W stills.
- **Fix:** Always include `"Strictly pure black-and-white monochrome photography with zero color tint anywhere"` in image/video prompts AND normalize with `hue=s=0` in final `ffmpeg` assembly.

### D. Smoke & Atmospheric Physics (Image vs. Video)
- **Do NOT paint thick graphic smoke curls OR localized shoulder-height puffs onto non-smoking characters in ImageEdit:**
  - Graphic curls clinging to shoulders, hair, or hands cause the video model to animate smoke **wallowing outward from the actor's body** like dry-ice steam and bleach skin/hands.
  - Even a compact, lumpy cloud bank behind a seated character (with clear air above, e.g., behind a credenza) causes single-frame `FL2VA` (`last_frame=None`) to inflate the puff outward like a hidden fog machine!
  - Paint foreground curling wisps *only* on characters physically holding a lit cigarette/source. On non-smokers, real stale indoor cigarette smoke ("cigar-lounge physics") settles in **flat, elongated horizontal stratified sheets in the upper room air above head height** plus a soft low-contrast overall room haze — zero localized lumps.
- **Two-Keyframe `FL2VA` Trajectory Lock for Directional Smoke Drift (Empirically Proven Breakthrough!):**
  - Instead of asking single-frame `FL2VA` to invent sideways smoke motion, add soft flat stratified upper-room haze programmatically to the clean 0% start frame, and shift that **exact same haze `+120–220 px` in the drift direction and `-20–30 px` upward** on the end frame (`last_frame`).
  - Prompt `FL2VA` to describe the **continuous trajectory between the first and last frames** anchored on a stationary background landmark (e.g., *"its delicate horizontal sheets slide lazily past the framed landscape painting, maintaining their thinness and translucency throughout"*).
  - **Ban cloud/puff trigger words on non-smoker atmospheric shots:** Replace `"clouds"`, `"plumes"`, `"puffs"`, `"billowing"`, and smoke-percentage numbers in motion descriptions with `"flat stratified layers of aged cigarette haze hanging in still air, drifting lazily and staying thin and translucent"`.
- **Physical-Source 3D Airflow vs. Jet-Stream Wording in Video:**
  - ❌ `"streams of smoke blow steadily in one unidirectional flow"` → causes a pressurized aerosol/fire-extinguisher jet + loud *PSSSSSH* hiss!
  - ✅ `"wispy gray haze drifts lazily in quiet still indoor air"` (or true 2-keyframe `FL2VA` trajectory / subtle Stage 4 optical `screen`-blend directional wisps on CPU) → silent, organic, directional 3D drift.
- **Optional Stage 4 Optical Foreground Haze (CPU-only, Zero Re-Render Cost):**
  - Because `Ref2VA` strongly resists occluding an identity-locked non-smoker's face with moving foreground smoke, keep Stage 3B clips clean and optionally composite whisper-subtle (`4%–12%` opacity), domain-warped, shallow-DOF blurred monochrome wisps with matched 35mm grain in Stage 4 (`screen` blend, masked slightly softer over dead-center eyes) and A/B compare side-by-side.

### E. Physical Contact, Eye-Lines, Prop Handoffs & Autonomous Props in Video
- **Prevent floating props:** Explicitly narrate continuous contact (`"fingers firmly gripping the glass stem ALL THE WAY down until the base clicks solidly onto the tabletop before releasing"`).
- **Prevent teleporting small props ("Skip the Lighter" & "Single-Hand Continuity" rules):**
  - The fewer prop state transitions you ask a video model to perform in one clip (e.g., lighting with a Zippo → snapping lid → setting lighter down → switching hands), the fewer glitches happen. Starting an actor with a lit cigarette **already held continuously in the same fingers** (smoothly raising that same hand to lips for a drag and lowering it back down) eliminated 100% of lighting/handoff/teleport glitches across `02_alt`, `07_alt`, and `12_alt`.
  - **Cigarette Orientation Rule on Keyframes:** When a character holds a lit cigarette in their hand on `<Picture 1>`, ALWAYS orient the **clean white mouth-end pointing INWARD toward their lips** and the **glowing dark ash tip (with curling smoke) pointing OUTWARD away from their face** — if the burning tip points inward toward their mouth, `Ref2VA` will frequently lift the burning ash end straight into their lips!
  - **Post-Drag Exhale / Talking-Through-Smoke Rule:** After any drag in a dialogue clip, explicitly prompt that **visible gray smoke exhales smoothly from their mouth and trails softly out of their lips as they begin speaking** so drags always pay off visually.
  - If a mouth→hand transfer *is* required, explicitly narrate the hand traveling up to the lips to pluck it (`"smoothly raises his left hand up to his lips to pluck the lit cigarette out of his mouth between his left fingers, keeping it continuously visible"`).
- **Proper vertical stub-outs without vanishing props:** When extinguishing a cigarette (or setting down a small prop), explicitly narrate the exact geometry AND persistence (`"holding the stub strictly vertically pointing straight down, pressing and grinding it vertically twice against the glass ashtray, and opening his fingers to LEAVE the crushed white stub visibly resting inside the ashtray as his empty hand lifts away"`).
- **Hybrid CPU VFX for stubborn autonomous micro-prop motion (Zero GPU Cost, Zero Lip-Sync Drift):** When `Ref2VA` nails acting and voice cloning (`<Audio 1>`) on a locked-off shot but keeps a small foreground prop (e.g., a sliding spoon handle) mostly static, cleanly erase the static prop using a pixel-aligned prop-free reference still (`shot11b`), match local luminance + 35mm grain, and animate the isolated prop sprite along its exact geometric axis clipped behind a natural foreground occluder (e.g., the curved inner lip of a bowl).
- **Fast 0.5-second CPU dial/patch transplant for pixel-aligned ImageEdits:** Because sibling stills branched from the same base plate share exact pixel coordinates, localized ImageEdit glitches (like a clock face printing literal `"11:00"` text instead of hands) can be fixed instantly via a feathered elliptical composite from the clean parent still without re-running GPU ImageEdit.
- **Match Frame-0 pose in `Ref2VA` & avoid negative prop nouns:** Start action narration from the exact prop position in `<Picture 1>` (e.g., if a character already holds an unlit cigarette at their lips or an open Zippo flame to a cigarette, start from that state). Never write `"zero ash, zero ember, zero smoke"` next to `"cigarette"` in a 0% shot — describe it positively (`"clean flat-cut white paper tip fresh from the pack"`).
- **Avoid stray speech cues on silent `FL2VA` cutaways:** Words like `"family chatter"` or `"zero voices"` can trigger hallucinated muffled gibberish speech; use `"with calm unhurried composure"`, `"lips stay completely closed and silent"`, and `"quiet steady indoor room tone only"`.
- **Lock horizontal eye-lines:** For seated dialogue across a table (especially kids looking at adults), explicitly specify `"strictly horizontally at level seated eye height (never tilting eyes upward toward the ceiling)"`.
- **Animate subtle prop movement & surreal background motion explicitly:** If a prop must move on its own (e.g., a spoon being tugged or a wall clock spinning backwards), state the motion boldly (`"MUST NOT sit static — visibly wiggles and slides slowly downward"` / `"black hands VISIBLY SPIN RAPIDLY COUNTER-CLOCKWISE multiple full rotations throughout the shot"`) and ensure that landmark is named in `subject_definitions`.
- **Video drift prevention (per `roycho87_minimax_h3_guide.md`):** Put camera lock FIRST; use exactly one `[Shot 1]` tag per continuous clip; follow the timestamp rule below; drop contrast-creep triggers (`"sharp"`, `"crisp"`, `"saturated"`, `"bright highlights"`); repeat hair & wardrobe in every clip; wrap dialogue in `<d>[English]...</d>`.
- **Timestamp rule:** No timestamps inside a continuous shot; put beats in order (`first… then…`). `[Shot 1]` never gets one. In a clip with deliberate cuts, each later shot starts with its cut time (`[Shot 2] At 00:03.500, the camera cuts to...`), per the official MiniMax guide. Only exception: timed micro-events on a locked-off static hold `> 2 s` where ordering alone failed.

### F. Community Rules to Trial (NOT Yet Verified Here)
Collected Dec 15, 2026 from [`Rimagination/h3lite`](https://github.com/Rimagination/h3lite). Try each on one `39f`/`90f` clip, then move it into the verified sections above or delete it.
- **Finish the action:** End every action on a visible completed state (`"the lid seats flush and stays there"`, `"her hand closes fully around the handle and stays closed"`) and hold it briefly before the cut. If pacing needs an earlier cut, open the next shot with the result already in place.
- **Object manipulation (tear, twist, pour, press):** Describe five steps in order: starting structure → where it is gripped or braced → direction of force → how the material responds → completed state. If the action is only a transition, show before and after and play the sound off-screen.
- **Hand ownership:** Say whose each visible hand is, which hand, and which edge of the frame it enters from. Max two characters using their hands per shot.
- **Cast lock:** Name everyone visible (`"Visible actors in this shot: A, B."`) and keep their established screen sides. Reuse the identity description word-for-word in every clip.
- **Walking:** `"heel lands first, strict left-right alternation, one foot always on the ground"`.
- **Voice references:** One speaker, dry, 5–8 s, no background sound. Ambience in the sample can cause repeated or overlapping lines.

---

## 5. Choosing Between `FL2VA`, `Ref2VA`, and `Ref2VA + AddGuide`

| Engine Mode | Script | Strengths | Caveats | Best For |
| :--- | :--- | :--- | :--- | :--- |
| **`Ref2VA`** (`<Picture 1>` + `<Audio 1>`) | [minimax_h3_ref2va_audio.py](minimax_h3_ref2va_audio.py) | Exact `<Audio 1>` voice timbre cloning + live motion from Frame 0. | **Does NOT pixel-lock Frame 0** (even with `MiniMaxH3AddGuide`, `ref2va` prioritizes `minimax_refs` + text). **CRITICAL:** Never list obscured background objects (blinds, lamps, cabinets) in `subject_definitions` on heavy-fog/whiteout shots — `Ref2VA` will erase the fog to draw whatever you named! | All returning-actor dialogue shots requiring locked voice timbre (`<Audio 1>`). |
| **`FL2VA`** (`first_frame` + optional `last_frame`) | [minimax_h3_video.py](minimax_h3_video.py) | **True Frame-0 (and Frame-N) pixel lock:** preserves 99% whiteout fog, exact clock hands, exact finger/prop placement, and smooth start→end morphs. | No `<Audio 1>` voice cloning; Frame 0 matches the still. | Hero opening voice anchors (Stage 3A), start→end morphs (Shot 11), and all **silent visual beats / cutaways** (`03B`, `05B`, `11B`, `11C`). |

**Voice Cloning Pattern (Option A):**
1. Render 1 clean hero clip per actor first (`FL2VA`), then extract a 32 kHz stereo PCM `.wav` voice reference (`voice_<char>.wav`) and copy to `ComfyUI/ComfyUI/input/<project>_voice_<char>.wav`.
2. In every subsequent clip of that actor, pass `--ref-audio <project>_voice_<char>.wav` and include in `retention_analysis`:
   ```text
   <Audio 1>: reference - its vocal timbre guides the vocal delivery of <Subject 1> without copying the original signal.
   ```

---

## 6. Pacing, Dialogue Budgets & Post-Production Assembly

1. **Use AV-Aligned Multiple-of-3 Frame Counts Only:** `39f` (`1.625s`), `90f` (`3.75s`), `141f` (`5.88s`), `192f` (`8.0s`).
2. **Real Usable Speech Budget (Reserve ~0.5s Lead-In + ~0.5s Tail for J-Cuts/L-Cuts!):**
   - `39f` (`1.625s`): Silent micro-reactions (single blink, tiny prop slide) only.
   - `90f` (`3.75s` → ~2.75s usable): 1–8 spoken words + simple gesture.
   - `141f` (`5.88s` → ~4.9s usable): 12–22 spoken words max — **trim crowded scripts to ≤ 20 words** so actors keep natural comedic timing instead of rushing.
3. **Comedic Audio Discipline:** Repeating an audio gag (like coughing) 4+ times turns it into background noise; reserving it for **1–2 surgical beats** lands 10× harder.
4. **Seamless Continuous Edit Feel (Stage 4 `ffmpeg`):**
   - **`Amuse/ffmpeg.exe` encoder note:** Amuse bundles an LGPL `ffmpeg` build **without `libx264`**; use **`libopenh264` (`-b:v 8M -pix_fmt yuv420p`)** for clean CPU H.264 exports with zero GPU contention while ComfyUI renders!
   - **Per-clip broadcast loudness leveling:** MiniMax H3 frequently generates child voices and subtle foley (`slurps`, `porcelain scrapes`, `wine pours`) **6–10 dB quieter** than adult voices. Measure RMS envelopes per clip before assembly and level gains cleanly with a gentle soft limiter.
   - Always weave **J-cuts & L-cuts** (especially overlapping a punchline right off the previous speaker's tail).
   - Render dedicated **silent reaction cutaways** (listeners, refills, silent beats) to splice over active dialogue so the film never feels like rigid back-and-forth AI clips.
   - Extract clean isolated **off-screen foley WAVs** (e.g., wine pouring) to tuck quietly into stretches where a character is off-camera.
   - Lay a **very quiet** (`~-55 dBFS`, bandpass-rolled off above `2 kHz`) continuous room-tone bed underneath all edits (too loud sounds like tape hiss!) with `15 ms` edge micro-fades on every audio splice, and normalize final monochrome luminance (`luma` / `hue=s=0`) across clips.


---

## 7. Observed MiniMax H3 Failure Modes & Open Community Research Checklist

Concrete micro-glitches observed empirically during *Fresh Eggs* production — tracked here so future agents know what to guard against AND what to research in ComfyUI / Reddit (`r/StableDiffusion`, `r/comfyui`, `roycho87/NerdNotes`) for cleaner native solutions:

| # | Observed Model Mistake | Where Seen | Current Proven Workaround | Open Research Question |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Smokes the burning end of a cigarette** when the dark ash tip points inward toward the mouth on `<Picture 1>` | `clip12_dad_stinger_alt` v1 | Always orient the clean white mouth-end **inward** toward the lips and the glowing ash tip + smoke **outward** on the keyframe still | Does H3 have a reliable prompt cue for wrist-rotation handoffs without fixing keyframe orientation? |
| **2** | **Skips post-drag smoke exhale** during dialogue | `clip02_dad_lit_alt` v1 | Explicitly prompt BOTH an immediate visible exhale plume AND wisps trailing out of the mouth while talking | Does audio cueing (`audible exhale`) consistently boost visual exhale density in joint AV attention? |
| **3** | **Small prop vanishes / teleports** through smoke exhales, coughs, or mouth→hand transfers | `clip07_dad_lights2` v1, `clip12_dad_stinger` v1 | Trim unnecessary prop transitions ("Skip the Lighter" — start already lit in the same hand), or explicitly narrate hand traveling to lips to pluck it | **Researched (Dec 15, 2026):** Community consensus confirms **20-step non-turbo** (`res_multistep/simple` for best motion, `er_sde/beta` for chains/fine texture) noticeably improves object permanence and skin texture over 8-step turbos; also consider testing `FL2VA`+`Ref2VA` `b25-49` hybrid (see Section 8). |
| **4** | **Stubbed-out cigarette disappears** after a single touch instead of staying in the ashtray | `clip04`, `clip09` | Narrate exact vertical geometry (`strictly vertically`), double-grind, AND explicit persistence (`open fingers to LEAVE the crushed butt visibly resting inside the ashtray`) | — |
| **5** | **Floating props on set-down** (glass released mid-air floats down to tabletop) | `clip05b` v1 | Narrate continuous finger-to-stem-to-tabletop contact until solid base click before releasing | — |
| **6** | **Autonomous small-prop motion stalls under `Ref2VA`** (spoon handle only wiggles ~10 px instead of sliding into bowl) | `clip10_billy_spoon_alt` | Hybrid CPU sprite-slide composite using a pixel-aligned prop-free reference still (`shot11b`) + natural foreground bowl-lip occluder | **Researched (Dec 15, 2026):** Two native paths exist: **`MiniMax-H3-Fun-Controlnet-Union`** (Alibaba PAI Depth/Canny/HED/Pose/Inpaint control video) and **`drozbay/MaskVidExperiments`** (jitter-free `Subject Crop` + binary `Mask To Latent Space` inpainting). Keep CPU sprite composite for simple locked-off props; try FunControlNet/MVEx for complex 3D motion. |
| **7** | **Compact shoulder-height clouds inflate like dry ice** on single-frame `FL2VA` (`last_frame=None`) | `clip03b` v1 | Replace lumpy puffs with flat stratified upper-room haze + true **2-keyframe `FL2VA`** (`last_frame` shifted `+120–220 px` sideways, `-20–30 px` up) and ban `"clouds"`/`"puffs"`/`"billowing"` | Does disabling 8-step Turbo (`20 steps`) or adding a mid-frame `MiniMaxH3AddGuide` improve multi-layer smoke drift even further? |
| **8** | **Pressurized aerosol jet + loud *PSSSSSH* hiss** from unidirectional flow wording | `clip11b` test `00002_` | Never write `"streams blow steadily"`; use `"flat stratified haze hanging in still air, drifting barely perceptibly"` | — |
| **9** | **`Ref2VA` ignores `AddGuide` Frame-0 lock & erases heavy fog** when obscured room objects are named | `clip11b` test `00004_` | Use `FL2VA` for pixel-locked silent/morph shots; on heavy-smoke `Ref2VA` shots, omit obscured fixtures (blinds/lamps/cabinets) from `subject_definitions` and `detailed_description` | **Root Cause Verified (Dec 15, 2026):** `MiniMaxH3AddGuide` only appends `minimax_keyframes` conditioning tokens (`FL2VA`-trained, ignored by `Ref2VA`). **Two real fixes to test:** (1) hard latent-0 pinning via `Set Latent Noise Mask (0)` on latent 0 (`Geiru Context`/`Keystone` or `H3 Motion Context`), and/or (2) **`FL2VA` + `Ref2VA` `b25-49` Hybrid** via `scottmudge/ComfyUI_MinimaxH3HybridLoader` (keeps `FL2VA` blocks `0–24`, swaps `Ref2VA` `adaln_proj` on blocks `25–49`). |
| **10** | **Non-smoker foreground smoke avoidance** (resists veiling identity-locked faces with drifting haze) | `clip06`, `clip11b` | Keep Stage 3B clean and optionally composite whisper-subtle (`4.5%–11%`) domain-warped shallow-DOF wisps in Stage 4 (`screen` blend + matched 35mm grain) | Can `MiniMax-H3-Fun-Controlnet-Union` or `FL2VA`+`Ref2VA` `b25-49` hybrid layer subtle foreground haze natively without degrading identity? |
| **11** | **Pink-elephant negative prompts** generate forbidden items (`"zero smoke near mouth"`, `"zero ash, zero ember"`) | `clip05` v1, `clip11b_prev` | Strictly positive framing (`"clear bright indoor air"`, `"clean flat-cut white paper tip fresh from the pack"`) | — |
| **12** | **Hallucinated gibberish speech on silent `FL2VA` cutaways** | `clip03b` v1, `clip05b` v1 | Remove all speech-adjacent words (`"zero voices"`, `"family chatter"`); use `"lips stay completely closed and silent"` + `"quiet indoor room tone only"` | **Researched (Dec 15, 2026):** Yes — confirmed across `roycho87`, `TrentHunter82`, and `geiru_audio_splitter`: encode a clean quiet room-tone WAV with `VAE Encode Audio` → `Set Latent Noise Mask (Solid Mask = 0)` → `Concat AV Latent` to hard-lock silent audio. |
| **13** | **Synthetic/canned laughter** or 1 botched word ruining a long take | `clip05` | Trim or smoothly fade-mute unwanted laugh tails in Stage 4 | **Researched (Dec 15, 2026):** **`Nebuluss/H3-AudioRetake-studio`** provides local Whisper word-level selection + surgical **Voice Only / Off-Screen / Joint Mouth+Voice Retakes** inside ComfyUI without re-rendering full clips. |
| **14** | **Literal printed digital clock numbers (`"11:00"`)** in `ImageEdit` when mentioning a numeric time | `shot02_dad_lit_alt` v1 | Ban numerals explicitly + describe hand angles, or 0.5 s CPU feathered dial transplant from pixel-aligned parent still | — |
| **15** | **Over-exaggerated anatomy on extreme facial cues** ("dentist appointment" jaw gape from `"mouth wide agape"`) | `shot11b` v1 | Use restrained physical measurements (`"lips slightly parted about a quarter-inch in quiet slack-jawed disbelief"`) | Note from `phileiny/h3-storyboard-skill`: investigate whether `<d>` dialogue tags measurably increase facial expressiveness vs. silent shots (reported 42 dB vs 18 dB proxy). |
| **16** | **6–10 dB loudness drop on child voices & subtle foley** vs. adult dialogue | `clip01`, `clip06`, `clip10`, `clip11`, `clip11c` | Measure per-clip RMS envelopes and apply broadcast gain leveling + soft limiter in Stage 4 | — |
| **17** | **Upward gaze drift** on seated children looking at seated adults | `clip03b` v1 | Explicitly lock `"strictly horizontally at level seated eye height"` | — |
| **18** | **Multi-beat action crowding in `90f` (`3.75s`)** (hurried drink + set-down + bottle pick-up + pour) | `clip05b` | Keep `90f` to 1–2 beats; allocate `141f` (`5.88s`) for 3–4 sequential physical comedy beats | — |
| **19** | **Prop-scale inflation during surgical `ImageEdit` flips** (flipping a handheld cigarette stretched it into a giant chalk-stick/breadstick) | `shot02_dad_lit_alt`, `shot12_dad_stinger_alt` | Always anchor exact physical scale relative to fingers (`"short, slim, compact, half-smoked ~2-inch cigarette, shorter than the width of his palm"`) directly in a **single Gen-1 edit** from the pristine source still (verified clean 2/2 on `shot02_dad_lit_alt` & `shot12_dad_stinger_alt`) | — |
| **20** | **Multi-generation chained `ImageEdit` edge haloing & prop-bound locking** (`Gen-1 → Gen-2 → Gen-3` edits accumulate HDR/sketch edge ringing and refuse to shrink oversized props) | `shot12_dad_stinger_alt` (v3), `shot02_dad_lit_alt` (v3) | **Never chain 3+ `ImageEdit` passes on the same image.** Always go straight back to the pristine Gen-1 base still and combine all desired prop/orientation/scale changes into ONE clean single-pass edit | — |

---

## 8. Follow-Up Leads, Community Ecosystem & Benchmark Queue (Dec 15, 2026 Research)

### A. Planned Local Benchmarks (Radeon 890M `gfx1150` — Run When GPU Is Idle)
1. **Zero-download Sparse Attention Benchmark (`39f`):** Test core **`Model Sparse Attention`** (`spark-attn` / `sol-attn`) vs. dense attention on a `39f` MiniMax H3 clip — `comfy_kitchen` already ships native `gfx1150` HIP WMMA `sol_attn` kernels (`architectures.json` → `wmma_gfx11`) with H3 text/audio sink conditioning.
2. **Quantization & Hybrid Model Benchmark (`39f`):** Compare **`Q4_K.gguf`** (`ComfyUI-GGUF` dequant) vs. **`int8_convrot`** (~19–21 GB, native `gfx1150` HIP WMMA `int8_linear`) and test **`FL2VA` + `Ref2VA` `b25-49` Hybrid** (`scottmudge/ComfyUI_MinimaxH3HybridLoader`) for `FL2VA` realism + `Ref2VA` `<Picture 1>`/`<Audio 1>` + potential Frame-0 adherence.
3. **4–6 Step Fast-Iteration Turbo Comparison:** Benchmark **`Lakonik/pi-H3`** (2/4 steps), **`Pika-Labs/Pika-H3-Flex`** (6 steps), **`larryvrh/MiniMax-H3-Turbo-Lora`** (4 steps), **`FastH3`** (`NikoDemon80/ComfyUI-FastH3-Lora-Converter`), or Alibaba PAI **`PDD/PTD`** (`Jalen-Brunson/ComfyUI-MiniMax-H3-PDD-Acc`) against our current 8-step Turbo v1.0/v1.1.
4. **Ref2VA Realism Test (`r/StableDiffusion` `1yl68rh`):** Compare base `Ref2VA` (8-step Turbo vs. 20-step non-turbo) against **`b25-49` Hybrid** and **`OliviaRossi`'s `TriPrism-TurboFusion`** (Sulphur3 + 10ErosMax + SingularityV2 + rank-8 AdaLN curve folding against waxy/oily skin).

### B. High-ROI Custom Nodes & Tools Discovered (via `roycho87` Stars & Followed Authors)
- **Dialogue & Audio Surgery:**
  - [`Nebuluss/H3-AudioRetake-studio`](https://github.com/Nebuluss/H3-AudioRetake-studio) — Local browser UI inside ComfyUI (`/audio-retake/`) with Whisper word timeline + Voice Only / Off-Screen / Joint Mouth+Voice retakes.
  - [`roycho87/geiru_audio_splitter`](https://github.com/roycho87/geiru_audio_splitter) — Master audio recorder/editor/splitter snapped to H3's `17n + 5` grid, emitting ready-to-wire masked audio latents (zero extra Python deps).
  - [`ethanfel/ComfyUI-SAM-Audio`](https://github.com/ethanfel/ComfyUI-SAM-Audio) & [`ethanfel/ComfyUI-MelBandRoFormer`](https://github.com/ethanfel/ComfyUI-MelBandRoFormer) — Clean voice/foley stem isolation inside ComfyUI for `<Audio 1>` voice refs and Stage 4 foley extraction.
- **Hybrid Models, Continuity & Motion Control:**
  - [`scottmudge/ComfyUI_MinimaxH3HybridLoader`](https://github.com/scottmudge/ComfyUI_MinimaxH3HybridLoader) — Memory-friendly `mmap` on-the-fly `FL2VA`+`Ref2VA` (`b25-49`) loader with `.comfy_quant` sibling support.
  - [`alisson-anjos/TARA-H3`](https://github.com/alisson-anjos/TARA-H3) — Temporally Aligned Reference Attention (shared RoPE clock + bounded temporal bias for V2V motion transfer; check ROCm compatibility before installing).
  - [`roycho87/geiru_context_suite`](https://github.com/roycho87/geiru_context_suite) (v1.1.43+ — now includes `Geiru Clip Combiner`), [`NikoDemon80/ComfyUI-H3-Motion-Context`](https://github.com/NikoDemon80/ComfyUI-H3-Motion-Context), [`drozbay/MaskVidExperiments`](https://github.com/drozbay/MaskVidExperiments), [`TrentHunter82/TrentNodes`](https://github.com/TrentHunter82/TrentNodes).
  - [`Jalen-Brunson/ComfyUI-H3-Character-Swap-Prompt`](https://github.com/Jalen-Brunson/ComfyUI-H3-Character-Swap-Prompt) & [`Jalen-Brunson/ComfyUI-HybridWindows`](https://github.com/Jalen-Brunson/ComfyUI-HybridWindows).
  - [`drozbay/LTExperiments`](https://github.com/drozbay/LTExperiments) & [`NikoDemon80/ComfyUI-Image-Oasis`](https://github.com/NikoDemon80/ComfyUI-Image-Oasis) (LTX-2.3/2.5 context windows & Prompt Beats).

### C. External Agent Docs (`AGENTS.md` / `CLAUDE.md` / `SKILL.md`) Worth Mining for Ideas
- [`teskor-hub/minimax-h3-skill`](https://github.com/teskor-hub/minimax-h3-skill) — 31 KB `SKILL.md` + `CLAUDE.md` covering H3 prompting, failure modes, and Ref+ControlNet reel workflows.
- [`phileiny/h3-storyboard-skill`](https://github.com/phileiny/h3-storyboard-skill) — MiniMax H3 shot breakdown & character performance skill (empirical notes on `<d>` dialogue tags & expressiveness).
- [`SlavaSexton/ComfyUI-Agent-Kit`](https://github.com/SlavaSexton/ComfyUI-Agent-Kit) — End-to-end ComfyUI coding-agent skill (75 prompt recipes, standalone MiniMax H3 skill, hardware-aware workflow building).
- [`martinsommer3-oss/Filmworkbench`](https://github.com/martinsommer3-oss/Filmworkbench) / [`Mithoslol/Filmworkbench`](https://github.com/Mithoslol/Filmworkbench) — Multi-scene AI short film director `AGENTS.md`/`CLAUDE.md` for MiniMax H3 + ComfyUI.
- [`hollisorg/iv-studio`](https://github.com/hollisorg/iv-studio) — Open-source AI film studio on ComfyUI with 247 MCP tools.
- [`zxcHolmes/minimax-h3-studio`](https://github.com/zxcHolmes/minimax-h3-studio) — 39 KB `AGENTS.md` documenting headless ComfyUI Python runtime + `pi-H3`/`Pika-H3-Flex`/`larryvrh`/`FastH3` turbo adapters.
- [`Comfy-Org/comfy-skills`](https://github.com/Comfy-Org/comfy-skills) & local `ComfyUI/ComfyUI/AGENTS.md` — Official ComfyUI agent skills & architecture conventions.
- [`Blakeem/ComfyUI-ContextAnchoredTileRefine`](https://github.com/Blakeem/ComfyUI-ContextAnchoredTileRefine) — `CLAUDE.md` + `docs/h3-video-chunking-findings.md` (notes why spatial tiling fails under H3 camera motion).

---

## 9. Render Discipline & Take Log

Process rules adapted Dec 15, 2026 from [`h3lite`](https://github.com/Rimagination/h3lite), [`short-drama-production`](https://github.com/suihe1/short-drama-production), and [`ai-film-pipeline`](https://github.com/Gregory-Esman/ai-film-pipeline).

1. **Pass criteria first:** Before rendering, write 1–3 checkable criteria per shot in the storyboard (e.g., *"stub stays visible in the ashtray at the end"*).
2. **Hardest shot first:** Make the first test clip the one most likely to expose problems (clear face + dialogue + prop contact), not an easy empty shot.
3. **Before a batch:** Check free disk space. Stop at the first failed shot and keep its full error output instead of carrying on.
4. **After every clip:** Run `python scripts/qc_clip.py <clip.mp4>`, then have someone play the clip with sound. Extracted frames miss motion and audio faults.
5. **Identity checks are a screen, not a verdict:** An agent comparing frames catches obvious drift (wrong hair, missing wardrobe) but is unreliable on subtle face changes. Show the user candidate frames beside the reference and let them decide.
6. **Grade faults and fix the earliest cause:**
   - `critical` (wrong character, badly wrong line, unplayable) and `high` (key acting, voice, or continuity failure): must be redone.
   - `medium` (local glitch, pacing, mix): redo, or the user accepts it.
   - `low`: note it and move on.
   - Look for the cause in this order: reference/still → script/blocking → prompt → re-render → post.
7. **Keep the raw MP4s:** ComfyUI embeds the full workflow (prompt, seed, models) in its output, so a take can be reproduced from the file. Don't overwrite raw clips or keep only a re-encoded copy; re-encoding may drop that data.
8. **Log the takes:** Keep `projects/<name>/takes.md`, one row per take:

   | Shot | File | Seed | Changed vs. last take | Verdict & reason |
   | :--- | :--- | :--- | :--- | :--- |
