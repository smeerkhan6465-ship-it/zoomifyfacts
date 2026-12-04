#!/usr/bin/env python3
"""Contact sheet of a rendered reel: 1 frame per second, 10 x 4 tiles per sheet (40 s each). Compare it with the
rules: titles big and top-left, crease at ~62% and 7 holes on every frame, no cut-out halos, no plate edges.
Usage:  python3 contact_sheet.py VIDEO.mp4 [OUT_PREFIX]     (reads with ffmpeg, PyAV, OpenCV or the engine's AVI)
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qc_motion  # noqa: E402


def main(a):
    if not a:
        print(__doc__)
        return 2
    qc_motion.W, qc_motion.H, qc_motion.FPS = 216, 384, 1
    q = qc_motion
    orig = q._small

    def rgb_small(im):
        im = im if isinstance(im, Image.Image) else Image.fromarray(im)
        return im.convert("RGB").resize((216, 384), Image.BILINEAR)
    q._small = rgb_small
    frames = []
    path = a[0]
    if path.lower().endswith(".avi") and not q.mm_env.find_ffmpeg():
        frames = list(q._frames_avi(path, every=1))
    elif q.mm_env.find_ffmpeg():
        import subprocess
        import numpy as np
        raw = subprocess.run([q.mm_env.find_ffmpeg(), "-v", "error", "-i", path, "-vf", "fps=1,scale=216:384",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
        arr = np.frombuffer(raw, np.uint8).reshape(-1, 384, 216, 3)
        frames = [Image.fromarray(f) for f in arr]
    elif q.mm_env.has_module("av"):
        frames = list(q._frames_pyav(path))
    else:
        frames = list(q._frames_cv2(path))
    q._small = orig
    prefix = a[1] if len(a) > 1 else os.path.splitext(path)[0] + "_sheet"
    for n in range(0, len(frames), 40):
        sh = Image.new("RGB", (2160, 1536), (20, 20, 20))
        for i, f in enumerate(frames[n:n + 40]):
            f = f if isinstance(f, Image.Image) else Image.fromarray(f)
            sh.paste(f, ((i % 10) * 216, (i // 10) * 384))
        p = f"{prefix}_{n // 40 + 1}.jpg"
        sh.save(p, quality=85)
        print(f"{p}  ({n}-{n + 40} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
