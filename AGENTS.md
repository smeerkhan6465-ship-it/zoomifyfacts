# Agent instructions

This repository is the `zoomifyfacts` skill. When the user asks for a reel in this style, read
`SKILL.md` and follow it. Paths in the skill are relative to this folder.

Use the user's supplied project and assets. Prefer Three.js/WebGL2 or Blender GPU rendering on the RTX 4050 for
3D, graphics and final frames; verify the active backend. Use FFmpeg NVENC when available. Never silently switch
the final export to CPU rendering. Keep local project dependencies with the reel and do not install unrelated
software or download large models without authorization.
