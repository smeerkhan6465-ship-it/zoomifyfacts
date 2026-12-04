#!/usr/bin/env python3
"""Motion QC gate for the Meanwhile Mayank style.

Measures how much the PICTURE moves (top 31% = title zone is ignored) in every 2-second window.
A slideshow (one still image per scene with a slow zoom) fails.

Calibrated on the original project files:
  slideshow version (chai V2) : median 1.75, still windows 37%  -> FAIL
  reference reels             : median 9.4-12.9, still windows 0-3% -> PASS
  approved chai V4 (HyperFrames): median 7.72, still 0%           -> PASS

Usage:  python3 qc_motion.py VIDEO.mp4 [VIDEO2.mp4 ...]
Reads the video with ffmpeg (PATH or imageio-ffmpeg), else PyAV, else OpenCV, else (for the engine's
Motion-JPEG .avi fallback) plain Python + Pillow. Needs numpy.
"""
import io
import json
import os
import struct
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_env  # noqa: E402

W, H, FPS = 90, 160, 5          # tiny grey frames, 5 per second
MEDIAN_MIN = 6.0                # median motion per 2 s window must be at least this
STILL_LEVEL = 1.0               # a 2 s window below this counts as "still"
STILL_MAX = 0.05                # at most 5% of windows may be still


def _small(img_rgb):
    from PIL import Image
    im = img_rgb if isinstance(img_rgb, Image.Image) else Image.fromarray(img_rgb)
    return np.asarray(im.convert("L").resize((W, H), Image.BICUBIC), np.float32)


def _frames_ffmpeg(path, ff):
    raw = subprocess.run([ff, "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def _sample(seq, fps_in):
    """Pick frames at FPS from a sequence of (index, image) at fps_in."""
    out, nxt = [], 0.0
    for i, im in seq:
        t = i / fps_in
        if t + 1e-6 >= nxt:
            out.append(_small(im))
            nxt += 1.0 / FPS
    return np.stack(out)


def _frames_pyav(path):
    import av
    c = av.open(path)
    s = c.streams.video[0]
    fps = float(s.average_rate or 30)
    seq = ((i, f.to_ndarray(format="rgb24")) for i, f in enumerate(c.decode(video=0)))
    a = _sample(seq, fps)
    c.close()
    return a


def _frames_cv2(path):
    import cv2
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30

    def gen():
        i = 0
        while True:
            ok, f = cap.read()
            if not ok:
                return
            yield i, f[..., ::-1]
            i += 1
    a = _sample(gen(), fps)
    cap.release()
    return a


def _frames_avi(path, every=None):
    """Motion-JPEG AVI written by mm_engine's fallback writer: walk the chunks on disk and decode only the
    frames that are sampled (memory stays small)."""
    from PIL import Image
    with open(path, "rb") as f:
        head = f.read(4096)
        k = head.index(b"avih")
        fps = 1e6 / struct.unpack("<I", head[k + 8:k + 12])[0]
        f.seek(0, 2)
        size = f.tell()
        f.seek(0)
        data = f.read(min(size, 1 << 16))
        pos = data.index(b"movi") + 4
        out, i, nxt = [], 0, 0.0
        step = 1.0 / (every or FPS)
        while pos < size - 8:
            f.seek(pos)
            h = f.read(8)
            if len(h) < 8:
                break
            tag, n = h[:4], struct.unpack("<I", h[4:])[0]
            if tag == b"idx1":
                break
            if tag == b"00dc":
                if i / fps + 1e-6 >= nxt:
                    out.append(_small(Image.open(io.BytesIO(f.read(n))).convert("RGB")))
                    nxt += step
                i += 1
            pos += 8 + n + (n % 2)
    return np.stack(out)


def read_small(path):
    if path.lower().endswith(".avi") and not mm_env.find_ffmpeg():
        return _frames_avi(path)
    ff = mm_env.find_ffmpeg()
    if ff:
        return _frames_ffmpeg(path, ff)
    if mm_env.has_module("av"):
        return _frames_pyav(path)
    if mm_env.has_module("cv2"):
        return _frames_cv2(path)
    raise RuntimeError("no way to read this video here (no ffmpeg, PyAV or OpenCV)")


def motion(path):
    a = read_small(path)
    a = a[:, int(H * 0.31):, :]                       # skip the title zone
    d = np.abs(np.diff(a, axis=0)).mean((1, 2))      # per-frame change
    n = len(d) // (FPS * 2) * (FPS * 2)
    return d[:n].reshape(-1, FPS * 2).mean(1)         # per 2 s window


def _intersects(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def check_layout(path, step=0.25):
    """Check time-bounded layout boxes from the beat-sheet manifest.

    JSON is a list of {name, kind, start, end, bbox:[x,y,w,h]} records. Kinds used here:
    text, hero, lower_third. The whole canvas is sampled at 0.25 s intervals.
    """
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    if not isinstance(rows, list):
        raise ValueError("layout JSON must be a list of timed element records")
    for i, r in enumerate(rows):
        if not all(k in r for k in ("name", "kind", "start", "end", "bbox")) or len(r["bbox"]) != 4:
            raise ValueError(f"layout record {i} needs name, kind, start, end, bbox [x,y,w,h]")
        if r["end"] < r["start"] or any(v < 0 for v in r["bbox"]) or r["bbox"][0] + r["bbox"][2] > 1080 or r["bbox"][1] + r["bbox"][3] > 1920:
            raise ValueError(f"invalid duration or out-of-frame bounds in layout record {r['name']}")
    end = max((float(r["end"]) for r in rows), default=0.0)
    failures = set()
    t = 0.0
    while t <= end + 1e-6:
        active = [r for r in rows if float(r["start"]) <= t < float(r["end"])]
        texts = [r for r in active if r["kind"] == "text"]
        heroes = [r for r in active if r["kind"] == "hero"]
        lowers = [r for r in active if r["kind"] == "lower_third"]
        for i, a in enumerate(texts):
            for b in texts[i + 1:]:
                if _intersects(a["bbox"], b["bbox"]):
                    failures.add((round(t, 2), a["name"], b["name"], "text overlap"))
        for a in lowers:
            for b in heroes:
                if _intersects(a["bbox"], b["bbox"]):
                    failures.add((round(t, 2), a["name"], b["name"], "lower-third covers hero"))
        t += step
    if failures:
        print(f"FAIL  layout {path}: {len(failures)} collision(s) at 0.25 s samples")
        for t, a, b, why in sorted(failures):
            print(f"      {t:.2f}s  {why}: {a} / {b}")
        return False
    print(f"PASS  layout {path}: no text overlaps or lower-third/hero collisions at 0.25 s samples")
    return True


def main(paths, exit_=True, layout_path=None):
    ok_all = True
    if layout_path:
        ok_all &= check_layout(layout_path)
    for p in paths:
        w = motion(p)
        med, still = float(np.median(w)), float((w < STILL_LEVEL).mean())
        ok = med >= MEDIAN_MIN and still <= STILL_MAX
        ok_all &= ok
        print(f"{'PASS' if ok else 'FAIL'}  {p}\n      median/2s={med:.2f} (need >= {MEDIAN_MIN})"
              f"  still windows={still*100:.0f}% (need <= {STILL_MAX*100:.0f}%)")
        print("      per 2 s: " + " ".join(f"{v:.1f}" for v in w))
        if not ok:
            bad = [f"{i*2}-{i*2+2}s" for i, v in enumerate(w) if v < STILL_LEVEL]
            if bad:
                print("      still at:", ", ".join(bad))
    if exit_:
        sys.exit(0 if ok_all else 1)
    return ok_all


if __name__ == "__main__":
    argv = sys.argv[1:]
    layout = None
    if "--layout" in argv:
        i = argv.index("--layout")
        if i + 1 >= len(argv):
            sys.exit("--layout requires a JSON manifest path")
        layout = argv[i + 1]
        del argv[i:i + 2]
    if not argv and not layout:
        sys.exit(__doc__)
    main(argv, layout_path=layout)
