# User guide

This skill creates original vertical science and myth-buster reels with realistic cut-out assets, lively motion
graphics, bold cream captions and notebook-paper details where the scene calls for them.

## What to provide

- A topic, script or recorded voice-over.
- Any must-use facts and their sources.
- Optional channel name, music and visual references.
- For generated images, use the filenames and detailed prompts the skill provides. Save every generated asset in
  the exact project folder it gives you, usually `<project>/assets/images_in/`.

## How the reel is built

The skill aligns narration, plans short visual beats, lists assets and presents image prompts together in one
code block. After the assets are in the project folder, it checks them, builds the scenes, shares a preview and
finishes the export after you approve the preview.

Three.js/WebGL2 is used for code-created 3D objects and animations. Blender is available for modeling, lighting,
compositing and GPU rendering. The RTX 4050 is the preferred GPU for final graphics and frames; the skill verifies
the active renderer and uses NVENC for video encoding when available. If GPU rendering cannot be confirmed, it
will explain the blocker before switching to a CPU-rendered final.

The reference creator's actual footage, art and voice are not reused. The reference guides only the requested
caption treatment, motion-graphics feel and notebook styling.
