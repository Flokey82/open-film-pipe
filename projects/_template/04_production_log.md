# 04 — Production Log & Empirical Acting Calibration

> **Purpose:** Append-only empirical record of every take rendered (what actually happened, not what was planned). Always run `python scripts/qc_clip.py <clip.mp4>` on every finished render, watch real-time playback, and keep raw MP4s intact (their container metadata preserves exact seeds and ComfyUI graphs).

---

## 1. Pre-Flight Environment Snapshot

| Check | Value / Status |
| :--- | :--- |
| **Target Resolution / FPS** | `768×576` @ `24 fps` (4:3) |
| **Primary Video Stack** | `minimax_h3_hybrid_fl2va_ref2va_b25-49-int8` + 6-step `Pika-H3-Flex` (`lcm`) + `Sol-H3 VAE` + **DENSE** attention |
| **Hero Prop Fallback Stack** | Same base + 8-step `minimax_h3_ref2v_turbo_8step_v1.1` (`res_multistep`, DENSE) |
| **Free Disk Space Before Batch** | `[e.g., 142 GB free on C:]` |
| **GPU Contention Check** | Verified free (Amuse & local LLMs closed) |

---

## 2. Take-by-Take Production Log *(Example Entries — Replace With Your Takes)*

| Shot | Take | File (`clips/`) | Stack / Mode | Seed | Length | QC PSNR (Acting Band) | Audio Onset / Mean dBFS | Face Drift? | Acting, Body Language & Visual Verdict | Status |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| **S03** | T01 | `s03_arthur_key_t01.mp4` | `Ref2VA` 6-step `Pika-Flex` | `4819201` | `141f` | `24.8 dB` (`16/24` active) | `0.85s` / `-24.1 dB` | None | Great facial acting, **but** key smeared slightly during slide on 6-step `lcm`. Test 8-step `res_multistep`. | **REJECT** |
| **S03** | T02 | `s03_arthur_key_t02.mp4` | `Ref2VA` 8-step `res_multistep` | `4819209` | `141f` | `23.4 dB` (`18/24` active) | `0.72s` / `-22.8 dB` | None | Crisp solid brass key slide, zero palm gap, grounded chin nod on final clause, clean tail. | **LOCKED** |
| **S01** | T01 | `s01_arthur_q_t01.mp4` | `Ref2VA` 6-step `Pika-Flex` | `9012334` | `141f` | `36.1 dB` *(too static!)* | `2.20s` / `-26.4 dB` | None | Upper face looked stiff — delayed speech onset pushed line into tail. Change seed & start speech at `0.6s`. | **REJECT** |
| **S01** | T02 | `s01_arthur_q_t02.mp4` | `Ref2VA` 6-step `Pika-Flex` | `9012411` | `141f` | `24.1 dB` (`19/24` active) | `0.64s` / `-21.9 dB` | Minor *(OK)* | Natural brow/cheek speech coupling, steady Arthur poise, zero grin creep, clean mug lock. | **LOCKED** |
| **S02** | T01 | `s02_mara_listen_t01.mp4` | `FL2VA` 6-step + locked room tone | `772104` | `90f` | `22.9 dB` (`14/18` active) | Silent (`-55 dBFS`) | None | Clean eyes-first flick to window then snap back to Arthur; lips stayed gently closed throughout. | **LOCKED** |
| **S04** | T01 | `s04_mara_cu_t01.mp4` | `Ref2VA` 6-step `Pika-Flex` | `618205` | `141f` | `21.7 dB` (`20/24` active) | `0.92s` / `-20.5 dB` | None | Double blink + lower-eyelid tighten landed before chin lift; crisp alto lock; eyeline verified on zoomed face crop. | **LOCKED** |

---

## 3. Learned Acting Calibration (Feed Back Into Remaining Shots!)

Record which physical cues from `02_cast_acting_bible.md` read clearly on camera vs. which got ignored or over-amplified by the model:

| Character | Cue That Landed Cleanly | Cue That Under-Read or Over-Cooked | Calibration Rule Applied |
| :--- | :--- | :--- | :--- |
| **Arthur** | `"chin dips slightly under steady brows"` + `"small deliberate chin nod on final clause"` | `"subtle jaw tension"` (too subtle to read at MCU framing) | Use brow/chin/posture shifts at MCU; save eyelid/jaw micro-cues for CU only. |
| **Mara** | `"quick double blink"` + `"eyes flick toward window before chin follows"` | Finger tapping sleeve cuff was barely visible near bottom frame edge | Raise resting hands slightly into lower third of frame when a hand tell matters. |

---

## 4. Final Locked Cut & Assembly Manifest

- **Dailies Review Reel:** `exports/dailies_review.mp4` *(generated via `scripts/make_dailies.py`)*
- **Final Master Export:** `exports/the_spare_key_final.mp4` *(generated via `scripts/assemble_film.py --target-lufs -14`)*
- **Edit Order & Trim Notes:**
  1. `clips/s01_arthur_q_t02.mp4` *(trim tail at `4.95s`)*
  2. `clips/s02_mara_listen_t01.mp4` *(full `3.75s`, clean room tone)*
  3. `clips/s03_arthur_key_t02.mp4` *(trim lead-in at `0.25s`, tail at `5.10s`)*
  4. `clips/s04_mara_cu_t01.mp4` *(hold `0.8s` post-line stare, hard cut to black)*
- **Pre-Publish Checklist:**
  - [ ] Watched full real-time playback (not only contact sheets) for prop smearing & lip sync.
  - [ ] Verified dialogue LUFS leveling & silent cutaway quietness.
  - [ ] Checked model licence / machine-generated disclosure requirements before any external sharing.
