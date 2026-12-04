# Detailed image-prompt specification

Use this when writing `IMAGES_NEEDED.md` or handing prompts to the user. The goal is to make the generated image
match the planned video beat as closely as the image model allows, with as little guesswork as possible.

## Build every prompt from the beat sheet

For each asset, first identify the exact beat and answer: what must the viewer recognize immediately, what is the
subject doing, what should the composition leave room for, and how will this image layer into the scene? Translate
those decisions into the prompt. A filename such as `P4_phone.png` is not an adequate visual description by itself.

Every prompt must be self-contained. Do not rely on the image model seeing another paragraph, beat sheet, template,
or previous image. Do not use vague references such as “same as above,” “make it cinematic,” or “make it realistic”
without explaining the subject, materials, framing, light and visual qualities that produce the intended result.

## Detail checklist

Specify the applicable details below; omit only details that truly do not apply:

- **Asset identity and use:** exact filename, hero/supporting/hand/background role, and what the viewer should read
  from it in the named beat.
- **Subject:** exact object/person/anatomy, count, pose or action, state, orientation, proportions, material, surface
  texture, color, distinctive features, and relevant cultural/contextual details. Describe the actual visual evidence
  required by narration; do not let the model substitute an icon or metaphor.
- **Camera:** top-down, front, eye-level, three-quarter, side or macro; lens/perspective feel; distance; angle; and
  whether the entire subject must fit or a deliberate close crop is intended.
- **Composition:** subject scale and screen position, direction it faces/moves, negative space, foreground/background
  relationship, number and placement of supporting elements, and how the crop supports the 9:16 edit.
- **Lighting and color:** source direction and softness, highlights, shadow behavior, color temperature, palette and
  contrast. Keep the project-wide tactile/cinematic treatment coherent while making each scene topic-specific.
- **Output and background:** exact aspect ratio/resolution and format; explicitly state either real transparent RGBA
  alpha or a full-background scene. Never leave the background type implied by the `.png` extension.
- **Exclusions:** list likely errors for this particular asset, such as extra objects, duplicate fingers, cropped
  edges, incorrect state, stray labels, lettering, logos, watermark, borders, fake checkerboard or background color.

Usually aim for roughly 80–150 useful words per prompt, longer for complex scenes or anatomically detailed assets.
Prefer specific visual instructions over decorative adjectives. Do not shorten prompts just to fit a particular
word count; if many assets are needed, keep each prompt complete and split delivery only if the message limit requires it.

## Transparent physical props

For every cut-out prop, state all of the following explicitly:

- “Transparent-background PNG with a real RGBA alpha channel.”
- “Only the described subject is visible; every pixel outside its silhouette is fully transparent.”
- “Do not draw, imitate or include a checkerboard, grid, white/gray/colored studio backdrop, floor, frame, or
  background plane.” A checkerboard shown as pixels is a failed transparency instruction.
- Entire object visible and uncropped unless the beat sheet deliberately calls for a macro crop; exact view angle,
  size, orientation, pose/state, surface detail and lighting.
- Clean silhouette and edges, with no detached fragments. Include a cast/contact shadow only when it belongs in
  the planned asset; otherwise leave the surrounding alpha clear.

Avoid conflicting language like “isolated on white,” “studio background,” or “on a transparent checkerboard.” If
the selected image service cannot emit true alpha, say that the result must be cut out to transparent RGBA before
use; never present an opaque PNG as transparent.

## Background plates

Describe the scene as a complete environment, not as a cut-out. State the portrait ratio and minimum resolution,
location, time of day, visible surfaces, camera viewpoint, focal depth, light direction, palette and negative space.
Leave clean space where the beat sheet places upper-left captions; keep important story elements out of that zone.
Avoid baked-in text, signs, charts or captions because those are rendered as editable video graphics. Plates should
match the prop's perspective and light direction so the composite feels like one scene.

## Matched states and variations

For before/after, active/inactive, open/closed or internal cutaway states, write a separate full prompt for each
filename. Repeat the shared object's identifying geometry, camera, crop, scale, orientation, lighting, palette and
position verbatim, then state exactly the one intended change. Explicitly forbid other changes. Use a reference
image for the prior state when the image tool supports it, but keep the prompt complete even with a reference.

When an object returns in another scene, deliberately vary one or more planned visual properties (macro crop,
angle, cutaway, hand interaction, state or contextual pairing) and describe them. Never use a different view just
for variety if the narration requires a specific view.

## Delivery format

Keep the asset inventory in `IMAGES_NEEDED.md`. Then put all generated-image prompts in one fenced code block,
one paragraph per asset, separated by a blank line. Every paragraph starts with:

`FILE: <exact name> | ROLE: <use in beat> | OUTPUT: <transparent RGBA PNG OR full-background JPG/WebP> | SIZE: <ratio and pixels> | PROMPT: <complete standalone visual prompt>`

Use exact filenames and formats from the inventory. No placeholders, ellipses, omitted prompt text, or prose between
prompt paragraphs. Tell the user to place generated assets at `<project>/assets/images_in/`.
