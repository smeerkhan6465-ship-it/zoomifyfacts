# <Topic> — image assets and generation prompts

Project folder: `<project>`

After creating the reel project, tell the user to save/copy every generated asset into this exact folder:
`<project>/assets/images_in/`. Processed runtime images go to `<project>/assets/img/` after verification.

For a 60–75 second reel, target 14–20 unique, topic-specific transparent PNG props and 3–4 distinct topic-matched
background plates. Scale sensibly for other durations and explain any adjustment. Use the bundled asset library
only when its item genuinely matches this topic. Never use the legacy chai demo props as generic filler.

## Asset inventory

| ID | Exact file name | Role / scene | Format and background | Dimensions / crop | Used in beat(s) | Source or generation |
|---|---|---|---|---|---|---|
| B1 | `B1_<scene>.jpg` | <topic-matched background plate> | JPEG, full background | 9:16, 1080×1920 minimum | <beats> | <generate / library> |
| P1 | `P1_<object>.png` | <hero physical object, isolated> | PNG with transparent background | square, 1024×1024 minimum | <beats> | <generate / library> |

## Prompt handoff

Read `references/image_prompting.md` and write full, standalone prompts from the planned beat sheet. The goal is to
match the intended video visual as closely as possible; do not make the user or image model guess missing details.
Every prompt should describe the exact subject and action, distinctive features/material, state, viewpoint, framing,
screen placement, lighting, palette, scene context and what must be excluded. Name the specific beat and how the
image will be used. Use detailed prompts, typically around 80–150 useful words each and longer for complex assets.
Never replace detail with generic adjectives or ellipses.

Give the user all required prompts in exactly one code block, one complete paragraph per image, with a blank line
between paragraphs. Include exact filenames and transparency/output requirements in every paragraph. Use exact
filenames from the inventory. Example structure:

```text
FILE: B1_<scene>.jpg | ROLE: full-frame background plate for beats <...> | OUTPUT: full-background JPG, portrait 9:16, at least 1080x1920 | PROMPT: Create a complete cinematic scene of <specific place, time and relevant objects> viewed from <exact camera height and angle>. Compose the main visual evidence at <screen position and scale> and leave <named area> open for the planned upper-left captions. Show <surface/materials, depth layers and topic-specific details> in <palette>; light it from <direction and quality> with <color temperature and shadow behavior>. Match the perspective and light direction of <named corresponding props>. Keep the scene coherent with this reel's visual treatment. No text, labels, charts, logos, watermark, border, extra focal objects or clutter in the caption-safe area. Keep the full background; do not make transparent.

FILE: P1_<object>.png | ROLE: isolated hero prop for beat <...> | OUTPUT: transparent-background PNG with a real RGBA alpha channel, square 1:1, at least 1024x1024 | PROMPT: Create one <precise object with shape, color, material, condition and distinctive features> in <exact pose/orientation>, viewed from <camera angle>. It must visibly show <specific evidence/action named by narration>. Frame the entire object at about <proportion> of the canvas, positioned <location>, with <lighting direction, softness and reflections> and realistic fine surface detail. Match the reel's <palette/style cues> while keeping a crisp natural silhouette. Only the object is visible; every pixel outside it is fully transparent. Do not draw or imitate a checkerboard; no studio backdrop, floor, frame, detached parts, extra props, text, logo or watermark. Export as true transparent RGBA PNG.
```

The example placeholders must be replaced with actual descriptions before delivery. Prompts must be self-contained;
never rely on another prompt or say “same as above.” For matched states, repeat camera, crop, scale, orientation,
lighting and palette in each prompt, changing only the intended state. For plates, retain the background. For
physical props, request real RGBA transparency explicitly; if an image model cannot provide it, specify neutral
background cutout as a fallback and require a transparent PNG for the final asset. Do not use contradictory
phrases such as “isolated on white” together with “transparent background.”

## Bundled assets checked and reused

| Role | Library path | Why it fits this subject |
|---|---|---|
| <role> | `<assets/library/...>` | <subject match> |

## Assets to create in code

| Asset / graphic | Method | Reason |
|---|---|---|
| <chart, diagram, transition, 3D object or animation> | <SVG/Pillow/Blender/other installed tool; GPU only if available> | <why code is the best fit> |

Use code-made vectors and motion graphics for charts, arrows, labels, indicators, transitions and abstract
diagrams. For realistic physical objects, anatomy, devices or UI cards, use detailed raster assets instead of
primitive geometry.
