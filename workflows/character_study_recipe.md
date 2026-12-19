# Character Study (4-View Turnaround) Recipe

Proven recipe for generating clean, consistent 4-view film-costume character reference sheets from existing stills.

## 1. Input Preparation
1. Crop **Front**, **Side Profile**, and **Back** views of the single character from existing stills.
2. Composite them side-by-side and pad/letterbox to **`2368×1792`** on a dark neutral (`#181a1c`) canvas so `ImageEdit` does not crop the outer edges.

## 2. Model & Generation Settings (Amuse / ROCm)
- **Mode:** `ImageEdit`
- **Model:** `MiniMax H3 Image` (`minimax_h3_image_pruned_int8_convrot.safetensors`)
- **Resolution:** `2368×1776` (outputs `2368×1792`)
- **Steps:** `6`
- **GuidanceScale:** `1`
- **Strength:** `1`
- **Sampler / Scheduler:** `Euler` / `Discrete`

## 3. Prompt Template
Fill in the `[BRACKETED]` fields. Keep the slot order, explicit handedness ("empty hand"), spacing clause, and anti-panel guardrails intact:

> A clean 4-view film costume character turnaround reference sheet of the exact same [CHARACTER DESCRIPTION] from the reference image, standing upright full-body in four evenly spaced poses arranged in a single horizontal row on one continuous, seamless studio backdrop with generous spacing between each figure so tails and props never touch or get cropped. First on the far left: full front view facing directly toward the camera, showing [FRONT DETAILS], [PROP_R] held in its right [HAND/PAW] while its left [HAND/PAW] [HOLDS PROP_L / rests empty at its side]. Second from the left: side profile facing toward the right edge of the frame, showing the character's right side in the foreground with [RIGHT-SIDE DETAILS & PROP_R HELD CLEAR OF FACE] and its [BACK/TAIL DETAILS] visible behind it. Third from the left: side profile facing toward the left edge of the frame, showing the character's left side in the foreground with [LEFT-SIDE DETAILS & EMPTY LEFT HAND OR PROP_L HELD CLEAR OF FACE] and its [BACK/TAIL DETAILS] visible behind it. Fourth on the far right: full back view facing completely away from the camera, showing the back of [HEAD/HOOD/COSTUME/BACKPACK/TAIL], and [PROP POSITION FROM BEHIND]. Keep the exact same proportions, consistent head-to-paw scale across all four figures, and realistic handmade 1970s puppet/costume textures. Remove all mist, moss, [STRAY PROPS FROM COLLAGE], and other characters. One unbroken, plain dark slate-gray studio backdrop with even, soft 1970s practical studio lighting [optional: plus a subtle warm glow from light-emitting props], subtle 35mm Panavision film grain, and a muted earthy Technicolor palette. No text, no labels, no borders, no vertical dividing lines or panels.

## 4. Quality Checklist
- **Handedness matches across all 4 slots** (no duplicated props in both hands).
- **Zero overlap** between adjacent figures, tails, or weapons/staves.
- **Profile face unobstructed** (tall props held slightly forward/clear of snout or face).
- **Continuous backdrop** with no dividing lines, panel borders, or text labels.
- **Usage rule:** Use turnaround sheets as reference inputs for `ImageEdit` only. For `Ref2VA`, first use `ImageEdit` to derive a full-resolution single-angle still that matches the shot, and feed that instead (panels in a sheet are too small and their gutters compete with the scene). Start with one still per the 1-Reference Rule; add a second angle only if identity fails, merged into one `<Subject N>`. Never use a sheet as the first frame of Image-to-Video.
