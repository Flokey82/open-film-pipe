# ComfyUI & ROCm Playbook (Radeon 890M / gfx1150)

Empirical findings, stability fixes, and workflow rules proven on this Windows Ryzen AI 9 HX 370 (96 GB RAM / Radeon 890M) machine.

---

## 1. Hardware & Stability Rules (Preventing AMD TDR Driver Timeouts)
- **Dedicated / Variable Graphics Memory (VGM):** Keep set to **48 GB** (on 96 GB total RAM, leaving ~48 GB for Windows/CPU). At the default 2 GB dedicated VRAM, PyTorch ROCm dumps 20–45 GB into pageable WDDM shared memory, causing paging stalls that trip Windows' 2-second TDR limit (`AMD detected a driver timeout`). At 48 GB dedicated, 45 GB active PyTorch allocations stay pinned and rock-solid with zero timeouts.
- **Launch script:** Always use standard `ComfyUI/run_amd_gpu.bat` (without `--enable-dynamic-vram`). The `--enable-dynamic-vram` flag activates ComfyUI's `comfy-aimdo` allocator—not AMD VGM—and is intentionally off by default on AMD for ROCm stability.
- **Do NOT set `TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL=1`:** Triggers `gfx1150` kernel hangs / TDR resets and produces corrupted horizontal noise-stripe images.
- **Harmless startup warning:** `Fatal error in launcher ... offload-arch.exe` on ComfyUI Portable is a benign packaging artifact from the upstream GitHub Actions build; PyTorch ROCm still detects `gfx1150` natively.
- **ComfyUI version & safe ROCm updates (Updated Dec 15, 2026 → `v0.49.1`):**
  - Backup branch `backup_v0.48.0` kept before checking out `v0.49.1` (`comfy-kitchen==0.2.44`, `comfyui-frontend-package==1.61.21`, `comfyui-workflow-templates==0.11.136`, `comfyui-embedded-docs==0.5.20`).
  - Always verify `torch` remains `+rocm` (e.g. `2.9.1+rocm7.2.1`) and install only changed pinned dependencies when updating ComfyUI Portable.
  - Relevant `v0.49.x` upgrades for us: earlier sampler step tensor freeing (PR `#18354`), skipping redundant weight dequantization (PR `#18415`), Seamless Tiling / Tiling VAE nodes for MiniMax H3 Image & Flux (PR `#18431`), SAM3/SAM3.1 fixes (PR `#18394`, `#18453`), and ACE Music V1 Flash (PR `#18379`).
- **Native `comfy_kitchen` HIP WMMA Kernels on `gfx1150` (Major Optimization Lead):**
  - Verified directly in `comfy_kitchen/backends/hip/architectures.json`: **`gfx1150` is a first-class `wmma_gfx11` target** with compiled native HIP WMMA kernels for:
    - **`sol_attn` / `spark-attn`** (`Model Sparse Attention` core node, with MiniMax H3 chunked QKV + exact text/audio sink conditioning).
    - **`int8_linear`, `w4a8_int8_linear`, `convrot_w4a4_linear`** (why `minimax_h3_image_pruned_int8_convrot.safetensors` is fast at ~65 s T2I).
  - **Measured `39f` (`768×576`, Ref2VA 1i+1a, seed `424242`) Benchmark Results on `gfx1150` (Dec 15, 2026, ComfyUI `v0.49.1` + `comfy-kitchen 0.2.44`):**
    1. `Q4_K.gguf` + 8-step `lightx2v` + `fp16` VAE (dense, cold): **16.81 min** (`1008.4 s`, ~14.5 min warm) — stiff acting
    2. `Q4_K.gguf` + 8-step `lightx2v` + `fp16` VAE + `Sol-Attn (tau=1.3, start=0.0)`: **10.11 min** (`606.6 s`)
    3. `Q4_K.gguf` + 6-step `Pika-H3-Flex` + `Sol-H3 INT8 VAE` + `Sol-Attn (tau=1.3, start=0.0)`: **8.86 min** (`531.6 s`) — **REJECTED on playback:** heavy motion smearing + floating cigarette/Zippo
    4. **`b25-49-int8` + 6-step `Pika-H3-Flex` + `Sol-H3 INT8 VAE` (DENSE, cold DiT) — VERIFIED WINNER:** **8.53 min** (`511.7 s`, ~7.5 min warm) — **user-verified "Perfect!"** (~2× faster than old GGUF baseline, natural drag & acting, crisp eyes & hand/prop physics, **13.5 GiB less VRAM** with `51.5 / 71.7 GiB` free!)
    5. `b25-49-int8` + 6-step `Pika-H3-Flex` + `Sol-H3 INT8 VAE` + `Sol-Attn (tau=1.3, start=0.0)`: **6.19 min** (`371.3 s`) — **REJECTED on playback at `768×576`:** bad eyes + floating cigarette/Zippo!
  - **Empirical Attention Rule on `gfx1150`:** Keep attention **DENSE** at `768×576` (`Sol-Attn` at `start_percent=0.0` confirmed `kijai`'s low-res degradation warning). Only test sparse attention (`start_percent=0.2, end_percent=0.9` or `spark-attn`) at higher resolutions (`1024×768` / `1344×768`) or for throwaway blocking drafts.
  - **Measured `90f` (`3.75 s`, `768×576`, seed `424242`) Warm Production Defaults (`b25-49-int8` + 6-step `Pika-H3-Flex` + `Sol-H3 INT8 VAE` + DENSE):**
    - **`Ref2VA` (`1i + 1a`, Dad dialogue):** **24.08 min** (`1444.6 s`) vs old `42–46 min` (**~1.8×–1.9× faster**, saving ~20 min/clip!) — crisp drag, volumetric smoke exhale, natural hand drop, locked identity.
    - **`FL2VA` (Sally silent listening cutaway + `--auto-header --idle-life seated_listening`):** **28.84 min** (`1730.6 s`) vs old `~41 min` (**~1.4× faster**) — 100% Frame-0 lock, natural blinks/glances, `-72.1 dB` pure silence.
  - **Remaining Optional Benchmarks:**
    1. Test **`pi-H3 1.5`** (2/4-step DWD for ultra-fast silent `FL2VA` cutaways), **`pruned_w6a8`** (14.89 GB), and **`scottmudge`'s `fl2va + blocks.adaln` overlay** vs `b25-49-int8`.
    2. Test `Sol-Attn (start_percent=0.2, end_percent=0.9)` or `spark-attn` only at higher resolution (`1024×768` / `1344×768`).

---

## 2. Running MiniMax H3 Natively in ComfyUI (`ComfyUI-GGUF` Patch)
Amuse's `qwen3vl_32b_minimax_h3-Q4_K_M.gguf` is an `sd.cpp`-exported GGUF (`metadata_kv_count=0`, raw HuggingFace tensor names, flattened 4D Conv3D vision patch weight, uncompressed `BF16` norm/pos_embed tensors).

We patched `ComfyUI\ComfyUI\custom_nodes\ComfyUI-GGUF\loader.py` (`arch_str = "hf_native"` for text encoder, `arch_str = "minimax_h3"` for video DiT) to:
1. Allow `model.layers.*` text-encoder GGUFs and `video_patch_proj.weight` + `condition_proj.weight` DiT GGUFs with `general.architecture == None`.
2. Convert uncompressed `BF16` tensors (`visual.pos_embed.weight`, `adaln_t_table`, norms, etc.) into real `torch.bfloat16`/`float32` (preventing `uint8` overflow).
3. Dequantize `model.embed_tokens.weight` (`151936 × 5120`) to `float16`.
4. Reshape `visual.patch_embed.proj.weight` from `(3456, 2, 16, 16)` → `(1152, 3, 2, 16, 16)`.

*(If `ComfyUI-GGUF` is ever updated via git pull, re-verify this small patch in `loader.py`.)*

---

## 3. MiniMax H3 Image Edit Best Practices (ComfyUI)
- **Canvas & Reference Size Matching:** `MiniMaxH3ImageConditioning` expects reference image dimensions to match target `width × height`, with short edge `>= 1024` and both sides divisible by `32`.
  - **Sweet spot on 890M:** **`1344×1024`**, `6 steps`, `cfg: 1.0`, `euler`, `simple` scheduler → **~6 min** with 1 reference image (plenty sharp for 480p/720p video I2V).
  - Always auto-scale reference inputs to `--width × --height` (handled automatically by [minimax_h3_image_edit.py](minimax_h3_image_edit.py)).
- **The 1-Reference Rule (Speed & Background Control):**
  - **1 reference image** (`~2688` tokens at `1344×1024`): ~6 minutes, clean background control.
  - **2 reference images** (`~4032` tokens): ~13 minutes **and** risks leaking unwanted landmarks from Reference 2 into the background (e.g., pasting a castle on the wrong side of the frame).
  - **Rule:** Prefer **1 reference image** (a clean cast lineup plate or the direct parent shot) and describe the environment/lighting in text. Use 2+ references only when you explicitly want exact pixels from both.
- **Explicit Costume Locking During Surgical Edits:** When editing a single prop (e.g., sheathing a sword), explicitly state *"keep [character's tunic/cloak/costume] completely intact"*—otherwise the model may strip or redesign clothing around the edited prop.
- **Preventing Panel Leakage:** When feeding a multi-strip studio cast plate into `ImageEdit`, always end the prompt with *"Single seamless cinema frame, no borders, no vertical dividing lines or panels."*

---

## 4. Character Turnaround & Prop Consistency Rules
- **Verify prop-to-holder proportions on the turnaround sheet FIRST:** If a sword blade is longer than its hip scabbard on the turnaround sheet, every sheathed scene will poke the blade out the bottom of the sheath. Fix proportions on the turnaround before generating scene keyframes.
- **Keep profile faces unobstructed:** For tall props (staves, spears, swords), explicitly prompt *"held slightly forward and clear of the face"* so side-profile eyes/muzzles stay visible for animation beats (glances, nods, dialogue).
- **Inspect every keyframe before chaining:** Always visually verify a keyframe before using it as the reference for a follow-up beat (like `02A → 02B` or `05A → 05B`) or feeding it into video I2V.
