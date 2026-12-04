# Three.js, Blender and RTX 4050 render workflow

Use this reference for any 3D asset, animated 3D graphic, GPU render or final video export.

## Renderer choice

- **Three.js is the preferred code-first 3D route.** Build scene assets and motion graphics with Three.js and
  `WebGLRenderer` (WebGL2). Use real materials, lights, shadows, cameras, instancing and timeline-driven motion.
  Render each frame at its requested timestamp from one deterministic timeline. Use a GPU-backed browser/WebGL
  context and verify that the renderer is not using a software adapter.
- **Blender is the preferred modeling and compositing route.** Use Blender Python to assemble camera, geometry,
  image planes, alpha layers, typography, animation and compositing. Use Eevee for fast real-time GPU rendering;
  use Cycles with CUDA or OptiX on the RTX 4050 for scenes that benefit from path tracing. Select and confirm the
  NVIDIA device rather than accepting CPU-only Cycles.
- Use Three.js for code-generated assets even when realistic raster props are also present. Use Blender when
  geometry, lighting, simulation, depth or layered compositing makes the result better. Both can be combined;
  keep a shared 1080×1920 design space, frame rate and timebase.

## GPU verification gate

1. Check `nvidia-smi` and confirm the active device name contains the expected RTX 4050. If unavailable, do not
   claim GPU rendering based on the card model alone.
2. For Three.js, create a WebGL2 context and record `WEBGL_debug_renderer_info` where available. Confirm an
   NVIDIA hardware renderer; reject SwiftShader, llvmpipe or another software renderer for a final export.
3. For Blender, inspect the render device and backend. For Cycles, enable CUDA or OptiX and ensure the RTX 4050
   is selected. For Eevee, confirm the device/context is hardware accelerated.
4. For video encoding, check that FFmpeg exposes `h264_nvenc`, then run a short encoder smoke render before the
   long export. Encoder availability alone does not prove that the GPU render pipeline is active.
5. Log the chosen renderer, device and output settings in the reel's `PROGRESS.md`. If GPU rendering fails, stop
   before the final export and explain the issue. Ask before switching to a CPU-rendered final.

## Render and composite

- Render the full-resolution final image sequence on the GPU: 1080×1920, 30 fps, exact project duration and
  frame timestamps. Render a short test segment first and inspect caption legibility, alpha edges, shadows,
  clipping, transitions and color matching.
- Composite background plates, transparent PNG props, depth planes, captions and motion graphics in the GPU
  renderer where practical. Keep alpha in the intermediate image sequence where another pass needs transparency.
- Use FFmpeg NVENC (`h264_nvenc`) for final H.264 encoding when the smoke render succeeds. Preserve audio sync,
  use AAC audio and fast-start metadata. If the renderer is GPU accelerated but a specific stage must use CPU,
  state which stage and why; never describe a CPU stage as GPU rendered.
- Do not assume the existing Pillow-based `scripts/mm_engine.py` renders on the GPU. It is CPU based and may be
  used for layout checks or a quick draft, but it cannot satisfy the GPU final-render gate by itself. Route the
  approved preview and final frames through Three.js/WebGL2 or Blender GPU rendering.

## Dependencies and saved project

- Prefer installed Three.js, Node.js, Blender and FFmpeg. Keep the Three.js scene source and project-local
  dependencies with the reel so it can be reopened and rendered again.
- The user has requested Three.js and has Blender installed. If Three.js is missing, add it as a project-local
  dependency for the reel; never install it globally. Request network access only if the package must be fetched.
  Do not download browser runtimes, unrelated packages or large models without authorization.
- Save Three.js source, scene data and any project-local configuration under the reel folder (for example
  `<project>/web/`); save Blender `.blend` and render scripts under `<project>/blender/`; save frames/intermediates
  under `<project>/out/frames/`; final video goes in `<project>/out/`.
