# 01 — World, Visual Grammar & Continuity Bible

> **Dummy Example:** *The Spare Key* (4-shot late-night diner micro-scene). Replace bracketed/example details when starting a new project.

---

## 1. Project Identity & Technical Spec

| Field | Locked Setting | Notes |
| :--- | :--- | :--- |
| **Title** | *The Spare Key* (Template Example) | Working title |
| **Genre & Tone** | Grounded contemporary noir / quiet psychological tension | Restrained naturalistic acting — zero melodrama |
| **Target Runtime** | ~16 seconds (4 shots) | Proof-of-concept dialogue + reaction beat |
| **Aspect Ratio & Res** | `4:3` (`768×576` video / `1344×1024` stills) | Swap to `16:9` (`960×544` / `1280×720`) if desired |
| **Frame Rate & Grid** | `24 fps` — AV-aligned grid: `39f` (`1.625s`), `90f` (`3.75s`), `141f` (`5.875s`) | Required for MiniMax H3 AV sync; safe for any model |
| **Primary Engine** | Local MiniMax H3 (`b25-49-int8` + 6-step `Pika-H3-Flex`, DENSE attn) | Fallback: 8-step `res_multistep` for hero hand props |
| **Film Stock / Texture** | Kodak Vision3 500T tungsten 35mm, natural fine grain, soft halation | Avoid "sharp/crisp/hyper-detailed" keywords in H3 video |

---

## 2. Lighting, Palette & Lens Grammar

- **Lighting Lock:** Practical warm amber booth table lamp (`~2900K`) as key from table-center/side + cool rain-streaked blue-teal streetlamp spill (`~5600K`) from the diner window behind the booth. **No overhead hanging lamps directly behind actor heads.**
- **Color Palette:** Warm tungsten ochre skin tones, muted olive/charcoal outerwear, faded burgundy vinyl booth, slate-blue wet window reflections.
- **Camera Grammar:**
  - **Dialogue shots:** Static locked tripod medium close-up (MCU, chest-up so head is `>= 1/3` frame height for full facial expression fidelity).
  - **Hero emotional beats:** Static locked tripod close-up (CU), `85mm` shallow depth of field.
  - **Insert / Prop beats:** High-angle static insert on tabletop (`50mm`), zero camera drift.
  - **Global Camera Rule:** Never mix a camera move and a hard cut inside the same clip. Write **one** positive camera sentence per prompt (no negative ban lists).

---

## 3. Soundscape & Dialogue Rules

- **Continuous Room Tone Bed:** Low steady 1950s-diner refrigerator hum + distant faint rain on glass (`audio/room_tone_diner_10s.wav`, pinned at `-55 dBFS` on silent cutaways via `--lock-audio-wav`).
- **Diegetic Foley Only:** Ceramic mug contact, brass key sliding on laminate, subtle jacket nylon rustle, quiet breath before lines.
- **Non-Diegetic Music:** `N/A` (explicitly state `non_diegetic_music: N/A` in every H3 prompt to prevent hallucinated score).
- **Editing Buffer:** Leave `~0.5s` breathing lead-in and `>= 1.3s` tail margin on dialogue clips for clean J-cuts / L-cuts and to stay clear of tail collapse.

---

## 4. Set Plates & Prop Continuity Registry

Always generate **two empty room plates** (Side A + Reverse Side B) before compositing actors so background architecture stays locked across cuts.

| Asset ID | File Path | Locked Visual Description & Continuity Constraints |
| :--- | :--- | :--- |
| **SET_A (Booth North)** | `references/set_diner_sideA_empty.png` | Empty burgundy vinyl booth facing diner interior: wood-grain laminate table edge, small brass shaded table lamp on screen-left, chrome napkin dispenser, softly blurred distant counter stools in background. |
| **SET_B (Booth South)** | `references/set_diner_sideB_empty.png` | Reverse empty booth facing rain-streaked night window: same laminate table edge, brass lamp on screen-right (mirrored accurately), wet streetlights outside in cool teal bokeh. |
| **PROP_KEY** | `references/prop_brass_key.png` | Single tarnished antique brass skeleton key (`~7 cm` long, oval bow) resting flat on the scuffed beige laminate table between both characters. **Never changes size or duplicates.** |
| **PROP_MUG** | `references/prop_diner_mug.png` | Thick off-white porcelain diner coffee mug (half-full black coffee, zero rising steam clutter). Stays planted on Arthur's screen-right side unless explicitly picked up. |

---

## 5. Running Continuity Matrix (Props & Environment Across Shots)

Track anything that changes state across the scene so Frame-0 stills and prompts never contradict each other:

| Continuity Element | Shot 01 | Shot 02 | Shot 03 | Shot 04 |
| :--- | :--- | :--- | :--- | :--- |
| **Brass Key Position** | Hidden inside Arthur's left coat pocket | Still off-table | Placed flat center-table by Arthur's right hand | Stays untouched center-table; Mara's fingers stop 3 cm short |
| **Coffee Mug** | Resting untouched at Arthur's right hand | Off-screen (Mara's side) | Same exact spot beside Arthur's elbow | Off-screen |
| **Rain on Window** | Visible faintly in background mirror | Steady streaks behind Mara | Steady (off-screen) | Steady streaks behind Mara |
| **Lighting Exposure** | Identical tungsten key + teal spill | Identical (match skin luminance) | Identical | Identical |
