---
name: zoomifyfacts
description: >-
  Plan and build original, high-retention 9:16 Hindi or Hinglish science and myth-buster explainer videos with
  tactile motion graphics, layered realistic assets, bold cream captions, and notebook-inspired styling. Use
  when the user asks to create or continue a short-form explainer video in this visual style.
metadata:
  short-description: Create high-retention explainer reels
---

# ZoomifyFacts

Create an original, tightly paced vertical explainer whose narration, visual proof, captions, sound and motion
stay synchronized. Keep the user's preferred visual language from the supplied reference: cinematic textured
plates, realistic layered props, lively code-made motion graphics, bold condensed uppercase cream captions near
the upper part of frame, and notebook binder holes only when the visible surface is paper or a notebook.

## Start with the project environment

1. Find this skill folder and read relevant templates and references before building. Keep each reel in its own
   project folder. Do not overwrite a prior reel.
2. Inspect the supplied voice-over, script, assets and project files before asking for anything already provided.
   If a detail is missing, use reasonable defaults and keep moving; ask only for information that blocks the reel.
   For remaining setup questions, use `references/start_questions.md`.
3. Run `python scripts/check_local_env.py` and check local tools, the RTX 4050, Blender, Node.js/Three.js, GPU
   rendering and NVENC. The user has an RTX 4050 and Blender installed. Prefer Three.js/WebGL2 for code-generated
   3D objects, motion graphics and GPU scene rendering; use Blender Eevee or Cycles with the RTX 4050 for scenes
   where its 3D and compositing tools fit better. GPU-render the final frames and use NVENC for video encoding.
   Verify the active GPU backend before each final render. Do not silently render the final video with the CPU.
   If GPU rendering cannot be enabled, explain the blocker and ask before using a CPU-rendered final. Do not
   install packages or download large models without the user's request.
4. Work in the reel's project folder. Place generated image inputs at `<project>/assets/images_in/` and tell the
   user this exact location before asking them to generate or copy assets. Use `<project>/assets/img/` for
   processed runtime assets, `<project>/assets/audio/` for audio and `<project>/out/` for previews and exports.

## Retention and script-to-picture rules

- Build the beat sheet from the voice recording. Use `scripts/align_voice.py` for speech spans and pauses, then
  listen to refine phrase and emphasized-word timestamps. Each beat should usually run 1.5–2.5 seconds, with a
  deliberate visual change on the exact spoken word or phrase. Never leave a long narration over a frozen layout.
  Camera drift by itself does not count as a beat.
- Match every concrete noun, action, number and cause/effect claim to literal on-screen evidence at the spoken
  moment. Do not substitute a vague icon or metaphor where a real object, action, chart or diagram is needed.
- The first six seconds cannot be a single static shot. Plan at least three distinct visual beats or camera/scene
  transitions by 6.0 seconds, each proving part of the hook. Prefer a clear, surprising visual question or
  contradiction, then keep introducing evidence, movement, reveals and payoff throughout the video.
- Retention comes from clear information and progression, not random motion. Vary framing, scale, visual state,
  prop, camera move, graphic and sound. Give each section a question or unresolved point that the next section
  answers. Remove repetitive beats and avoid visual changes that do not clarify the narration.
- Use one caption/title phrase per spoken phrase. Follow the reference look: bold condensed uppercase lettering,
  warm cream for the main line, a restrained accent color for emphasis, strong contrast and the same upper-frame
  placement seen in `charger_vampire.mp4`. Keep captions in safe zones and clear of hero props. These are readable
  captions, not decorative labels; preserve the user's preferred style, Anton font, size, colors and placement
  exactly. Do not change the upper-left two-line caption treatment. Maintain at least 65%
  opacity for any inactive caption line and add a restrained dark shadow or backdrop pill when the plate needs it.
- All other text (callout labels, chart annotations, cards, UI, lower-thirds and small supporting copy) must use
  a readable regular or medium-weight font, at a size that fits without collisions. Reserve Anton/heavy condensed
  weight for the approved upper-left captions and intentional counter numerals only. Shorten secondary wording or
  resize its layout before allowing text to touch or overlap another element.
- Keep sound effects at 75% of the previous mix level (a 25% reduction). The audio mixer applies this once to
  SFX only; do not reduce voice or music or stack another 25% reduction in individual cues.
- Use an evidence card for factual numbers only when a reliable source is available. Never invent a citation.

## Required production gates

Do these in order. Do not start the final reel implementation or full export until the prior planning and asset
checks are complete.

1. Parse the narration, use `scripts/align_voice.py` to identify speech spans and pauses, then listen through the
   recording and refine each spoken phrase and emphasized word to its exact timestamp. Do not treat silence-only
   segmentation as word recognition.
2. Draft `BEAT_SHEET.md` using the template. Include a three-beat minimum hook in the first 6 seconds, exact
   narration phrase and timing, literal visual match, camera/motion cue, caption, SFX, and bounding boxes.
   Review the beat sheet for full narration coverage and clear visual proof.
3. Draft `IMAGES_NEEDED.md`. Check the bundled library first, then list only topic-matched missing assets.
   Target 14–20 unique subject-specific transparent props and 3–4 topic-matched plates for a 60–75 second reel;
   if a shorter/longer reel materially changes the need, explain the adjusted count. Do not reuse one exact hero
   prop image in more than two scenes. Use distinct crops, angles, states or cutaways when an object recurs.
4. Read `references/image_prompting.md` and write the generation prompts from the beat sheet, not from asset names
   alone. Make each prompt standalone and specific enough that the image model does not have to invent the subject,
   action, angle, composition, palette, lighting or background. Give the user all prompts together in one fenced
   code block, one detailed paragraph per asset with a blank line between paragraphs. State the exact filename,
   role, transparent PNG vs full-background plate, size/aspect, camera/framing, subject/state, materials, lighting,
   placement, visual style and targeted exclusions. Keep filenames identical to `IMAGES_NEEDED.md`; do not use
   ellipses, generic one-line prompts or “same as above.” Tell the user to save every generated file in
   `<project>/assets/images_in/` and give the resolved full path when the project folder is known.
5. Once assets arrive, confirm every expected file exists and visually inspect them. Run `scripts/cutout.py` on
   isolated props and inspect alpha edges, holes and halos. Background plates keep their full backgrounds and
   should be JPEG unless transparency is specifically required. Never silently substitute a missing image.
6. Implement the reel with Three.js/WebGL2 or Blender as the GPU renderer for the full-resolution final frames.
   Use layered compositing, deliberate spring entrances, varied camera moves, soft continuous motion, beat-reactive
   accents, sound cues, captions and code-native graphics. Use code for charts, labels, arrows, progress indicators,
   diagrams, motion typography and graphic transitions. Use richly detailed
   raster assets for physical objects, anatomy, devices and realistic UI cards; do not draw them as primitive
   rectangles, circles, polygons, crude bolts, heat squiggles or stick arrows.
7. Run title fitting and motion/layout QC before showing a preview. A reduced-resolution preview may use the
   quickest available path, but the full-resolution preview and final export must use the verified GPU renderer.
   Sample layout metadata at 0.25-second intervals; fail on overlapping active text or a lower-third covering the
   main hero prop. Check transitions, missing files, caption contrast, safe margins and asset repetition. Fix
   issues, then render a GPU preview and inspect it. Export the full video only after the user approves the preview.

## Visual assets and code-made graphics

- Use a background plate as a photographed or generated full scene. Plates should match the story, have the
  intended lighting and leave enough negative space for captions. Do not require transparent backgrounds for
  plates; name them with `.jpg` or `.webp` when appropriate.
- Every isolated physical prop should be a detailed high-resolution raster with a clean transparent alpha channel
  (PNG). Generate against a plain neutral background only when the image model cannot produce transparency, then
  process it with `scripts/cutout.py` and verify the cutout. Give hand actions their own realistic cutout asset.
- Write image-generation prompts by following `references/image_prompting.md`; detailed, beat-matched prompts are
  required for the requested asset handoff.
- Charts must show axes, numeric scales, labels, a clear legend and highlighted data points. Keep them factual
  and readable on a phone.
- Use Three.js for procedural 3D objects, scenes and animated motion graphics; use Blender for 3D modeling,
  simulation, lighting and complex compositing when that produces a better match. Use the RTX 4050 for final
  rendering. Check `references/gpu_3d_pipeline.md` for renderer selection, GPU verification and frame export.
  Procedural geometry is suitable for diagrams and designed graphics; it is not a substitute for realistic
  real-world props. A CPU-only final render is not an automatic fallback: stop and ask the user first.
- Prefer bundled assets only when they fit the current subject. Legacy chai demonstration objects
  (`iron_sphere_glow.png`, `brass_clock_no_hands.png`, `padlock_closed.png`, `molecule_amber.png`,
  `steel_coin_disc.png`) are examples, never generic defaults.

## Composition, motion and notebook styling

- Build scenes from background, midground, hero, supporting props, typography and foreground layers. Use the
  engine's two-tier contact/ambient shadows and depth controls so props feel grounded and parallax has separation.
  Match foreground brightness and color temperature to the plate.
- Make surfaces/container appear first; bring in the hero 0.15–0.25 seconds later with a damped spring-like
  overshoot; stagger supporting badges by roughly 0.10 seconds. Give scenes a subtle camera move and props a
  restrained idle motion. Trigger emphatic movement on the word that motivates it. Avoid motion that harms legibility.
- Keep transition layers inside their bounds. An outgoing scene must leave the frame cleanly. Counters must settle
  to exact integer values; changing labels should cross-dissolve or roll cleanly rather than morphing unreadably.
- Keep the notebook crease, paper grain and punched binder holes only over a visible paper/notebook plate.
  Automatically disable these details over rooms, tiles, desks, fabric, photographs and digital interfaces. The
  user's preferred notebook holes are part of this style when the scene supports them.

## Finish and handoff

- Make previews easy to review, then summarize what is ready and where the project, assets and export are located.
- Keep the final reel original. Do not copy another creator's footage, artwork, script or voice. Use the reference
  video only to guide the user's requested caption treatment, motion-graphics feel and notebook details.

## Resources

- `templates/BEAT_SHEET_TEMPLATE.md` — timed literal visual plan and screen-space map.
- `templates/IMAGES_NEEDED_TEMPLATE.md` — asset inventory and prompt handoff format.
- `references/image_prompting.md` — detailed, standalone prompt specification for props, plates and matched states.
- `references/start_questions.md` — short setup questions when the user has not supplied the needed details.
- `references/titles_overlay_worlds.md` — preferred caption, color and notebook treatment.
- `references/motion_vocabulary.md`, `references/camera_to_explain.md` — explainers' camera and motion choices.
- `references/sound_and_music.md` — mix levels and the automatic 25% SFX reduction.
- `references/mistakes_and_layout.md` — known layout and review failures.
- `scripts/align_voice.py`, `scripts/cutout.py`, `scripts/fit_titles.py`, `scripts/qc_motion.py` — timing, alpha,
  title and motion helpers.
- `references/gpu_3d_pipeline.md` — Three.js, Blender and RTX 4050 GPU-first rendering requirements.
- `scripts/check_local_env.py` — reports installed local packages, Node.js, Blender, GPU and NVENC without installing anything.
