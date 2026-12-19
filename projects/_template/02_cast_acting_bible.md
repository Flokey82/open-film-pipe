# 02 — Cast Acting, Psychology & Body Language Bible

> **Rule #1 of AI Acting:** Never prompt a video model with an abstract emotion or repression label (*"nervous," "stoic," "hiding his anger"*). Abstract labels either produce melodramatic stock-footage mugs or freeze the upper face into a detached-mouth robot.
>
> Instead, define **who the character is psychologically** in the top half of each dossier, then translate every trait into **camera-readable physical mechanics** (respiration, posture, gaze order, hand habits, speech coupling) in the bottom half. Copy those physical cues verbatim into `03_storyboard.md` prompts.

---

## Translation Cheat Sheet: Psychology -> Playable Physicality

| Don't Prompt (Abstract / Fails) | Do Prompt (Observable Mechanics / Lands) |
| :--- | :--- |
| *"He is secretly nervous"* | *"Chest rises on a short breath; right thumb rubs the rim of the coffee mug in slow small circles; eyes flick down to the table before returning."* |
| *"Hiding how pleased he is"* *(freezes upper face!)* | *"Corners of mouth stay level with teeth hidden, lower eyelids tighten subtly with a quiet glint, chin dips slightly as he exhales."* |
| *"She is older and tired"* | *"Shoulders rounded slightly forward; turns her whole upper torso slowly rather than snapping her neck; blinks slowly and deliberately."* |
| *"He holds completely still"* *(freezes video!)* | *"Sits composed with steady chest breathing, one natural blink mid-beat, and fingers resting lightly on the table shifting a millimeter."* |

---

## Actor 1: ARTHUR VANCE (`CHAR_ARTHUR`)

### A. Identity, Age & Visual Lock
- **Age & Build:** **58 years old**, lean-wiry frame (`178 cm`), weathered hands with prominent knuckles, slightly rounded upper shoulders from decades hunched over a locksmith's bench.
- **Age-Driven Movement Mechanics:** Moves with **economy and low acceleration**. Turns head and shoulders together as one calm unit; never darts his eyes rapidly; gestures stay compact inside shoulder width (wrists and fingers move more than forearms).
- **Locked Visual Anchor (copy verbatim into prompts):**
  > `58-year-old man with short salt-and-pepper hair combed neatly back, deep nasolabial lines, trimmed gray-streaked stubble, tired steady hazel eyes, wearing a charcoal wool overcoat over a muted olive knit sweater with collar visible.`
- **Asset Registry:**
  - 4-View Turnaround *(ImageEdit ONLY)*: `references/arthur_turnaround_4view.png`
  - Single-Angle Hero Ref *(Ref2VA)*: `references/arthur_mcu_ref.png`
  - Voice Reference WAV *(staged at ComfyUI input root)*: `audio/arthur_voice_ref.wav`

### B. Psychological Architecture (Director's Subtext)
- **Social Mask:** Unhurried, old-school craftsman who has seen everything and refuses to be rushed.
- **Undercurrent / Core Wound:** Quiet guilt over a job he took twenty years ago; expects betrayal and tests people by letting silence hang one beat longer than comfortable.
- **Dynamic with Mara:** Protective on the surface, suspicious underneath — watches her hands more than her words.
- **Default Tempo:** **Unrushed / Measured** *(never mix "brisk" or "frantic" into his shot prompts)*.

### C. Playable Physical Vocabulary (Prompt-Ready Cues)
- **Idle-Life Baseline (`--idle-life seated_dialogue` / `seated_listening`):**
  - Steady, unhurried chest breathing; minimal torso sway; slow blinks (roughly once every 2.5–3 seconds); left forearm resting heavily along the table edge with fingers relaxed.
- **Signature Physical Tells (Max 1 Active Per Shot):**
  - *Evaluating / Skeptical:* Chin drops 1–2 cm while gaze holds level under slightly lowered brows; one slow nasal exhale before speaking.
  - *Decision / Commitment:* Right hand sets palm flat on the laminate table for half a beat before sliding an object forward with two fingertips.
  - *Guarded Amusement:* Tiny single-sided soften at the left corner of his mouth while eyes stay steady — zero broad grin, zero teeth.
- **Gaze & Eyeline Grammar:**
  - Holds steady eye contact through pauses; when breaking gaze, **eyes drop down to the object first**, then head follows half a beat later.
- **Whole-Face Speech Coupling:**
  - Starts lines promptly after one quiet nasal breath; speaks with minimal jaw exaggeration, subtle cheek and brow tension riding stressed words, and a slight deliberate chin nod on the final clause.
- **Voice Timbre *(Acoustic-Only — Zero Mood Words)*:**
  - `Low gravelly baritone, dry close-mic chest resonance, crisp unhurried consonants, flat steady phrasing.`

### D. Positive-Override Guardrails
- **Avoid broad grins:** Describe `"lips staying mostly level with teeth unseen and smooth relaxed cheeks"` whenever he shows dry warmth.
- **Avoid robotic stiffness on pauses:** Always pair his stillness with `"steady slow chest breathing, one natural blink, and subtle fingertip settling on the mug handle"`.

---

## Actor 2: MARA CHEN (`CHAR_MARA`)

### A. Identity, Age & Visual Lock
- **Age & Build:** **26 years old**, compact athletic posture (`165 cm`), alert upright spine, quick fine-motor hand coordination.
- **Age-Driven Movement Mechanics:** Higher baseline kinetic energy than Arthur — micro-adjusts posture forward when engaged, eyes lead head turns sharply (`eyes first -> head follows`), quick expressive eyebrow lifts, restless finger taps that stop dead when she realizes she's being watched.
- **Locked Visual Anchor (copy verbatim into prompts):**
  > `26-year-old East Asian woman with shoulder-length dark hair tucked behind her left ear, faint dark circles under alert dark-brown eyes, wearing a damp matte-black hooded rain shell over a heather-gray crewneck sweatshirt, small silver hoop earrings.`
- **Asset Registry:**
  - 4-View Turnaround *(ImageEdit ONLY)*: `references/mara_turnaround_4view.png`
  - Single-Angle Hero Ref *(Ref2VA)*: `references/mara_mcu_ref.png`
  - Voice Reference WAV *(staged at ComfyUI input root)*: `audio/mara_voice_ref.wav`

### B. Psychological Architecture (Director's Subtext)
- **Social Mask:** Street-smart, transactional courier who treats the handoff like routine business.
- **Undercurrent / Core Wound:** Deeply in over her head and trying not to show fear; hates waiting and reads every silence as a trap.
- **Dynamic with Arthur:** Wants the key and out the door fast, but respects his calm enough to freeze when he challenges her.
- **Default Tempo:** **Alert / Controlled-Quick** *(sharp micro-beats, never lethargic)*.

### C. Playable Physical Vocabulary (Prompt-Ready Cues)
- **Idle-Life Baseline (`--idle-life seated_listening` / `emotional_cu`):**
  - Slightly shallower upper-chest breathing; leans subtly forward on forearms; quick natural blinks; right index finger lightly pressing against the cuff of her rain jacket sleeve.
- **Signature Physical Tells (Max 1 Active Per Shot):**
  - *Impatience / Tension:* Quick double blink, eyes flick once toward the rain-streaked window behind her shoulder, then snap back to Arthur.
  - *Caught Off Guard (CU Hero Beat):* Eyes widen a fraction first, lips part slightly on a quiet held breath, shoulders stay poised while her hand pauses mid-reach.
  - *Defensive Deflection:* Brief raised-chin tilt with a quick controlled exhale through the nose before speaking briskly.
- **Gaze & Eyeline Grammar:**
  - **Eyes always move first** — quick flick to prop/window, followed by a crisp micro-turn of the chin.
- **Whole-Face Speech Coupling:**
  - Speaks with clean rhythmic eyebrow lift on key words, slight forward lean of the chin, and natural cheek/mouth articulation synchronized right from word one.
- **Voice Timbre *(Acoustic-Only — Zero Mood Words)*:**
  - `Clear mid-register alto, slight breathy edge, crisp clipped syllables, brisk even cadence.`

### D. Positive-Override Guardrails
- **Avoid frantic head bobbing:** Anchor her torso (`"shoulders stay squared toward the table while her eyes and chin carry the shift"`).
- **Avoid leaking speech on listening shots:** Explicitly state `"her lips remain gently closed throughout"` and lock audio to room tone.

---

## Blank Copy-Ready Actor Dossier Template

```markdown
## Actor N: [FULL NAME] (`CHAR_ID`)

### A. Identity, Age & Visual Lock
- **Age & Build:** [Exact age, stature, posture, distinguishing hands/shoulders]
- **Age-Driven Movement Mechanics:** [Speed of turns, torso vs. neck motion, gesture radius]
- **Locked Visual Anchor:**
  > `[Immutable face, hair, skin texture, age cues, and exact wardrobe string]`
- **Asset Registry:**
  - 4-View Turnaround (ImageEdit ONLY): `references/[id]_turnaround_4view.png`
  - Single-Angle Hero Ref (Ref2VA): `references/[id]_mcu_ref.png`
  - Voice Reference WAV: `audio/[id]_voice_ref.wav`

### B. Psychological Architecture (Director's Subtext)
- **Social Mask:** [How they present themselves]
- **Undercurrent / Core Wound:** [What leaks through under pressure]
- **Dynamic with Scene Partner:** [Power balance / tension]
- **Default Tempo:** [Single consistent pace family — never contradict in shots]

### C. Playable Physical Vocabulary (Prompt-Ready Cues)
- **Idle-Life Baseline:** [Breathing, posture shift, blink cadence, default hand task]
- **Signature Physical Tells (1-3 triggers -> exact observable micro-actions):**
  - *[Trigger 1]:* [Exact eye/face/hand movement]
  - *[Trigger 2]:* [Exact eye/face/hand movement]
- **Gaze & Eyeline Grammar:** [Eyes-first vs. steady hold; where they look when lying/thinking]
- **Whole-Face Speech Coupling:** [How brows, cheeks, chin, and hands move while speaking]
- **Voice Timbre (Acoustic-Only — NO mood adjectives):** `[Pitch, warmth, texture, cadence]`

### D. Positive-Override Guardrails
- [What model failure mode to prevent -> exact positive visual state to write instead]
```
