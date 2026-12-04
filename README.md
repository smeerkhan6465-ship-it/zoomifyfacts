# ZoomifyFacts

An installable Codex skill for original, high-retention Hindi and Hinglish explainer reels.

- `SKILL.md` — primary instructions.
- `GUIDE.md` — user-facing workflow.
- `scripts/` — timing, cutout, GPU environment detection, rendering and QC helpers.
- `templates/` — beat sheet, asset prompt, progress and starter project templates.
- `references/` — motion, style, audio and RTX 4050 GPU pipeline guidance.
- `assets/` — fonts, sound effects, texture and reusable image library.
- `examples/chai_v4/` — reference implementation example; its assets are not generic defaults.

Start with `SKILL.md`. Before a GPU render, run `python scripts/check_local_env.py` from the reel project and
follow `references/gpu_3d_pipeline.md`. Keep project source, local dependencies and generated assets with the reel.
