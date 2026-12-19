# 03 — Storyboard, Blocking & Shot Execution Plan

> **Dummy Example:** *The Spare Key* (4-shot micro-scene). Every shot cites **one active tell** from [02_cast_acting_bible.md](02_cast_acting_bible.md), stays within **1–2 acting beats**, and defines **pass criteria** before touching the GPU.

---

## 1. Spatial Blocking & Eyeline Map

Keep camera placement and screen directions locked before generating a single Frame-0 still:

```text
                [ DINER INTERIOR — SET_A ]
             Distant counter stools (soft bokeh)
                         ARTHUR (58)
             Coffee mug (screen-R) │ Lamp (screen-L)
                                   │
                    Camera B ◄─────┼─────► Camera A
                   (shoots Arthur) │ (shoots Mara)
                                   │
             Lamp (screen-R)       │ Rain window behind
                          MARA (26)
              [ RAIN-STREAKED WINDOW — SET_B ]
```

- **Arthur (`SET_A`):** Looks slightly **screen-left** (toward Mara across the booth) or **down** at the brass key/table.
- **Mara (`SET_B`):** Looks slightly **screen-right** (matching eyeline back to Arthur), **down** at the brass key, or brief flick **over her left shoulder** toward the wet window.

---

## 2. Master Shot List & Pre-Flight Pass Criteria

| Shot | Subject & Framing | Engine / Mode | Length | Active Acting Tell & 1–2 Beat Arc | Dialogue / Audio Cue | Pre-Flight Pass Criteria (Must Hit Before Locking) |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **S01** | **Arthur** — Static MCU (`SET_A`, chest-up) | H3 `Ref2VA` (`b25-49-int8` + 6-step `Pika-Flex`) | `141f` (`5.875s`) | **Evaluating Tell:** Starts composed with slow chest breath & fingers resting on mug handle → chin drops slightly under steady brows → speaks with coupled whole-face phrasing. | **ARTHUR:** *"You know who owned this key before?"* | 1. Voice matches `arthur_voice_ref.wav` with zero repetition.<br>2. Speech begins `<= 1.0s` and ends with `>= 1.3s` clean tail.<br>3. Upper face (brows/cheeks/chin) moves organically with speech; mug stays stationary. |
| **S02** | **Mara** — Static MCU (`SET_B`, chest-up) | H3 `FL2VA` (`--lock-audio-wav room_tone_diner_10s.wav`) | `90f` (`3.75s`) | **Impatience / Tension Tell (Silent Listening):** Lips gently closed throughout → quick double blink & eye-flick toward rain window → eyes snap back to Arthur as fingers stop tapping sleeve cuff. | *Silent cutaway* (`-55 dBFS` diner room tone + faint rain; zero speech) | 1. Zero leaked speech or parted-mouth lip flaps.<br>2. Clear acting PSNR band (`18–28 dB`, not frozen `> 35 dB`).<br>3. Eyes move noticeably before head micro-turn; lighting matches S01. |
| **S03** | **Arthur + Key** — Static MCU (`SET_A`, tabletop visible) | H3 `Ref2VA` (8-step `res_multistep` for crisp hand/key physics) | `141f` (`5.875s`) | **Decision Tell:** Right hand starts touching brass key on Frame 0 → two fingertips slide key smoothly 8 cm forward across laminate → settles hand flat & delivers clipped warning. | **ARTHUR:** *"Once it leaves my hand, it's yours to carry."* | 1. Hand stays in continuous contact with key (zero floating/morphing key).<br>2. Key remains single intact antique brass skeleton key.<br>3. Unhurried deliberate pacing with clean audio onset. |
| **S04** | **Mara** — Hero Static CU (`SET_B`, 85mm) | H3 `Ref2VA` (`--idle-life emotional_cu` or `--base-20step`) | `141f` (`5.875s`) | **Caught Off Guard (`eyes first -> head/lips`):** Looks down toward key → quick double blink & subtle lower-eyelid tighten → steady breath → glances back up screen-right and delivers clipped answer. | **MARA:** *"Then let me carry it."* | 1. Reaction clearly starts in eyes before chin lifts.<br>2. Clean voice timbre lock from `mara_voice_ref.wav`.<br>3. Eyeline stays locked screen-right toward Arthur (verified on zoomed face crop). |

> **Hardest Shot First Rule:** Test **S03** (hand + small brass key physics) at `90f` or `141f` before batching the rest of the scene.

---

## 3. Compiled Prompt Drafts (Linter-Verified Examples)

Copy these into `clips/<shot>_prompt.txt` and lint with `scripts/h3_prompt_lint.py` before rendering.

### Shot S01 — Arthur Dialogue (`Ref2VA`, `141f`)

```text
subject_definitions:
<Subject 1> (S1): the 58-year-old man shown in <Picture 1> with short salt-and-pepper hair combed neatly back, deep nasolabial lines, trimmed gray-streaked stubble, tired steady hazel eyes, wearing a charcoal wool overcoat over a muted olive knit sweater seated in a burgundy vinyl diner booth; <Audio 1> defines S1's low gravelly baritone, dry close-mic chest resonance, crisp unhurried consonants, and flat steady phrasing.

summary:
[reference generation + audio reference] In a dimly lit late-night diner booth, S1 evaluates his unseen listener across the table and delivers a measured question in the exact vocal timbre of <Audio 1>, with grounded whole-face involvement and unhurried physical presence.

retention_analysis:
Use <Picture 1> as the character and scene anchor for S1's face, hair, charcoal overcoat, burgundy booth, brass table lamp on screen-left, and porcelain coffee mug on screen-right; retain S1's exact acoustic vocal timbre from <Audio 1> without copying its original signal or text. Static locked tripod medium close-up at eye level with fine 35mm tungsten film grain, warm amber practical key light from screen-left, and subtle cool blue window spill.

detailed_description:
Shot on Kodak Vision3 500T 35mm film with naturalistic muted tones and soft practical lighting. [Shot 1] S1 sits composed in the burgundy booth with steady unhurried chest breathing, his left forearm resting along the table edge and right fingertips settled lightly against the stationary porcelain coffee mug. His hazel eyes hold level slightly off-camera left. Starting cleanly around 0.6 seconds after one quiet nasal exhale, S1's chin dips slightly under steady brows as he speaks in the low gravelly baritone of <Audio 1>—subtle brow tension, gentle cheek movement, and a small deliberate chin nod carrying his phrasing organically while his upper torso stays grounded.
<Subject 1> (S1), in the same voice referenced from <Audio 1>, with his low gravelly baritone, says with quiet, steady scrutiny, clearly and audibly: <d>[English] You know who owned this key before?</d>
After finishing, S1 blinks once slowly and holds his level gaze with calm chest breathing while the coffee mug remains completely stationary in contact with the laminate tabletop.

overall_soundscape:
Low steady diner refrigerator hum, faint distant rain against glass, one quiet nasal exhale before speaking, intimate close-mic voice acoustics.

non_diegetic_music: N/A
```

---

### Shot S02 — Mara Silent Listening Cutaway (`FL2VA`, `90f`, Locked Room Tone)

*Run with:* `--idle-life seated_listening --lock-audio-wav room_tone_diner_10s.wav` *(Line-1 alignment header already included below)*

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description:
[Shot 1] Static locked tripod medium close-up at eye level matching the warm tungsten booth key light, cool rain-streaked window reflections, and fine 35mm film grain of the opening frame.

The 26-year-old East Asian woman in the matte-black hooded rain shell sits leaning subtly forward in the burgundy booth, her lips remaining gently closed throughout. Over the first second her upper chest rises with a shallow quiet breath as her right index finger taps lightly once against her jacket cuff. Mid-shot her eyes perform a quick double blink and flick briefly over her left shoulder toward the rain-streaked night window, her chin turning slightly a fraction of a second later before her gaze snaps cleanly back off-camera right toward her listener as her fingers come to rest softly on the sleeve.

Dialogue:
No one speaks.

overall_soundscape:
Steady low diner room tone, faint rain tapping the glass window, tiny matte nylon rustle as her sleeve shifts.

non_diegetic_music: N/A
```

---

### Shot S04 — Mara Hero Emotional Close-Up (`Ref2VA`, `141f`, `eyes first -> head/lips`)

```text
subject_definitions:
<Subject 1> (S1): the 26-year-old East Asian woman shown in <Picture 1> with shoulder-length dark hair tucked behind her left ear, alert dark-brown eyes, small silver hoop earrings, wearing a damp matte-black hooded rain shell over a heather-gray sweatshirt in a diner booth; <Audio 1> defines S1's clear mid-register alto, slight breathy edge, crisp clipped syllables, and brisk even cadence.

summary:
[reference generation + audio reference] In an intimate close-up, a quiet shift of resolve plays across S1's eyes first before she looks back up and delivers a brief clipped reply matching the exact vocal timbre of <Audio 1>.

retention_analysis:
Use <Picture 1> as the anchor frame for S1's close-up composition and the rain-streaked diner window bokeh behind her; retain S1's exact acoustic vocal timbre from <Audio 1> without copying its original audio signal. Static locked tripod close-up at eye level on an 85mm lens with shallow depth of field, warm tungsten key light from screen-right, and cool blue night reflections behind her.

detailed_description:
Shot on Kodak Vision3 500T 35mm film with shallow depth of field and naturalistic skin texture. [Shot 1] At the opening, S1 gazes downward toward the table with shallow steady breathing, her shoulders squared and calm. Around 0.7 seconds the shift begins in her eyes first—a quick double blink and a faint tightening along her lower eyelids—before her chin lifts smoothly toward off-camera right and her lips part on one quiet steady breath. S1 locks her dark-brown eyes firmly off-camera right and speaks immediately in the clear mid-register alto of <Audio 1> with full-face involvement, her eyebrows lifting lightly on the key beat and jaw articulating cleanly.
<Subject 1> (S1), in the same voice referenced from <Audio 1>, with her clear mid-register alto, says with guarded, crisp resolve, clearly and audibly: <d>[English] Then let me carry it.</d>
As she finishes, her lips close neatly, her gaze holds steady off-camera right, and one quiet breath settles her shoulders.

overall_soundscape:
Low diner room tone, faint rain against glass, one quiet audible breath before speaking, crisp intimate voice presence.

non_diegetic_music: N/A
```
