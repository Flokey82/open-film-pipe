# MiniMax H3 Copy-Ready Prompt Templates

Use these skeletons with `workflows/minimax_h3_ref2va_audio.py` and `workflows/minimax_h3_video.py`. All three templates pass `scripts/h3_prompt_lint.py --strict-lint` with zero warnings.

---

## 1. `Ref2VA` Dialogue Shot (Living Character + Coupled Whole-Face Speech)

*Recommended flags:* `--length 141 --width 768 --height 576 --idle-life seated_dialogue --preview-tae` (use `--length 90` for crisp 3–5 word lines)

```text
subject_definitions:
<Subject 1> (S1): the seated protagonist shown in <Picture 1> at a wooden kitchen table; <Audio 1> defines S1's exact acoustic voice timbre, pitch, warmth, and dry measured cadence.

summary:
In a 1950s black-and-white domestic kitchen, S1 speaks warmly across the table matching the vocal timbre of the audio reference, with natural whole-face expression and subtle living posture shifts.

retention_analysis:
Use <Picture 1> as the character reference for S1's face, hair, and wardrobe, and retain S1's exact vocal timbre and cadence from <Audio 1>. Static locked tripod medium close-up at eye level with crisp 35mm Tri-X grain and soft window key light from frame left.

detailed_description:
S1 sits comfortably at the wooden table, eyes warmly engaged slightly off-camera right toward their listener. Starting right away around 0.5 seconds, S1 speaks with the warm measured voice of <Audio 1> and natural conversational energy—eyebrows lifting slightly, cheeks creasing gently, and head tilting naturally in rhythm with the phrasing while one hand rests near the ceramic mug and shifts its fingers subtly on the rim. Between phrases S1 takes an easy breath with soft chest rise, blinks naturally, and settles back slightly with an attentive expression as the line finishes cleanly.
(S1) says with quiet, amused sincerity, clearly and audibly: <d>[English] That might be the best idea you've had all week.</d>

overall_soundscape:
Quiet indoor kitchen room tone, one soft inhale before speaking, faint ceramic tap as fingers settle on the mug, crisp close-mic voice acoustics.

non_diegetic_music: N/A
```

---

## 2. `FL2VA` / `I2VA` Silent Listening Cutaway (100% Speech-Free)

*Recommended flags:* `--length 90 --width 768 --height 576 --auto-header --idle-life seated_listening --lock-audio-wav shared_room_tone_10s.wav --preview-tae`

```text
Static locked tripod medium close-up at eye level matching the exact monochrome 35mm film grain and soft side lighting of the opening frame.

The seated woman listens attentively to someone just off-camera left, her lips resting gently closed throughout. Over the first second her eyes blink once and focus thoughtfully, her shoulders rising and falling with a quiet breath. Mid-shot she tilts her head slightly in quiet realization, the corners of her mouth softening barely while the outer corners of her eyes stay smooth and flat, her fingers adjusting lightly on the tablecloth as she shifts her weight subtly in the chair.

Dialogue:
No one speaks.

overall_soundscape:
Subtle quiet indoor room tone, soft fabric rustle of a seated shift, one gentle nose exhale.

non_diegetic_music: N/A
```

---

## 3. Hero Emotional Close-Up Beat (`eyes first -> head/lips`)

*Recommended flags:* `--length 141 --width 768 --height 576 --idle-life emotional_cu --preview-tae` (consider `--base-20step` for pivotal hero close-ups)

```text
subject_definitions:
<Subject 1> (S1): the protagonist shown in <Picture 1> in close-up; <Audio 1> defines S1's exact acoustic vocal texture, mid-low register, and crisp articulation.

summary:
A quiet emotional beat plays across S1's eyes first, followed by a steady breath and a resolved spoken line matching the vocal timbre of the audio reference.

retention_analysis:
Use <Picture 1> as the anchor frame reference for S1's likeness and wardrobe, and retain S1's exact acoustic vocal texture from <Audio 1>. Static locked tripod close-up at eye level with shallow depth of field and soft natural window illumination.

detailed_description:
At the start, S1 gazes thoughtfully off-camera right, breathing steadily with slight chest and collar movement. Around 0.9 seconds, the reaction begins in the eyes first—a quick double blink and a subtle tightening around the lower eyelids—before the chin dips slightly and the lips part for one quiet, steady breath. S1 glances back up with clear resolve and speaks immediately in the crisp mid-low voice of <Audio 1> with full-face involvement, brows knitting gently on the key word.
(S1) says with quiet resolve, clearly and audibly: <d>[English] Then we leave before sunrise.</d>

overall_soundscape:
Quiet interior room tone, one soft audible breath before speaking, crisp intimate voice presence.

non_diegetic_music: N/A
```
