#!/usr/bin/env python3
"""Cut a prop out of its flat background -> transparent PNG. Pure Pillow + NumPy (no rembg, no model download).

Made for props generated alone on a flat neutral grey (#808080) or any plain / softly lit background:
  1. the background is modelled from the border (a smooth colour surface, so spotlights and vignettes are fine)
  2. flood fill from the border through background-coloured pixels (pale areas INSIDE the object stay)
  3. a soft alpha matte from the colour distance on the edge band, morphological clean-up
  4. halo suppression: edge colours are un-mixed from the background and the edge is choked by ~1 px
  5. optional: --grabcut refines the edge with OpenCV when cv2 happens to be installed

Usage:
  python3 cutout.py IN.png OUT.png [--check]             (--check writes OUT_check.png: on dark + on yellow)
  python3 cutout.py IN.png OUT.png --tol 30 --holes      remove enclosed background holes too (cup handles, rings)
  python3 cutout.py IN.png OUT.png --drop-shadow         also remove the cast shadow (colourful objects only;
                                                         it would eat grey steel, e.g. a thali)
  python3 cutout.py --all IN_DIR OUT_DIR [--check]       every P*.png / P*.jpg
Pale objects on a pale background (paper on light grey): raise contrast by lowering --tol (e.g. 16).
Always LOOK at the _check image for halos and missing parts before using a cut-out.
"""
import argparse
import glob
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def bg_field(a, band):
    """Fit a quadratic colour surface to the border band -> background colour at every pixel."""
    h, w, _ = a.shape
    m = np.zeros((h, w), bool)
    m[:band], m[-band:], m[:, :band], m[:, -band:] = True, True, True, True
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn, yn = xx / w - .5, yy / h - .5
    X = np.stack([np.ones_like(xn), xn, yn, xn * xn, yn * yn, xn * yn], -1)
    Xb = X[m]
    step = max(1, len(Xb) // 20000)
    Xb, Yb = Xb[::step], a[m][::step]
    # robust: drop the 20% border pixels farthest from the median (object touching the edge)
    med = np.median(Yb, 0)
    d = np.sqrt(((Yb - med) ** 2).sum(1))
    keep = d <= np.percentile(d, 80)
    coef, *_ = np.linalg.lstsq(Xb[keep], Yb[keep], rcond=None)
    field = X @ coef
    resid = np.sqrt(((Yb[keep] - Xb[keep] @ coef) ** 2).sum(1))
    return field, float(np.percentile(resid, 95))


def cut(src, dst, tol=None, soft=10.0, holes=False, grabcut=False, check=False, pad=4, keep_shadow=True):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    h, w, _ = a.shape
    band = max(3, min(h, w) // 40)
    field, noise = bg_field(a, band)
    dist = np.sqrt(((a - field) ** 2).sum(-1))
    if tol is None:
        tol = float(np.clip(noise * 2.2 + 8, 14, 60))
    # 2. background = pixels close to the background colour AND connected to the border
    near = dist < tol
    if not keep_shadow:
        # cast shadows on the background: the same colour, only darker (ratio 0.35-0.97), so they go too
        lum_a, lum_f = a.mean(-1), np.maximum(field.mean(-1), 1.0)
        r = np.clip(lum_a / lum_f, 0, 2)
        chroma = np.sqrt(((a - field * r[..., None]) ** 2).sum(-1))
        near |= (r > 0.35) & (r < 0.97) & (chroma < tol * 0.6)
    cand = Image.fromarray(np.where(near, 255, 0).astype(np.uint8))
    cand = cand.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))   # close tiny gaps in the bg
    seed = Image.new("L", (w + 2, h + 2), 255)
    seed.paste(cand, (1, 1))
    ImageDraw.floodfill(seed, (0, 0), 128, thresh=0)
    s = np.asarray(seed)[1:-1, 1:-1]
    bg = s == 128
    if holes:                                        # enclosed background-coloured holes, bigger than 0.05 %
        inner = (np.asarray(cand) == 255) & ~bg
        bg |= inner & (dist < tol * 0.7)
    obj = ~bg
    # 3. clean-up: open (remove specks) + close (fill pinholes)
    m = Image.fromarray((obj * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    hard = np.asarray(m) > 127
    # soft matte on the edge band only
    grow = np.asarray(m.filter(ImageFilter.MaxFilter(5))) > 127
    shrink = np.asarray(m.filter(ImageFilter.MinFilter(5))) > 127
    edge = grow & ~shrink
    soft_a = np.clip((dist - tol * 0.55) / max(soft, 1e-3), 0, 1)
    if not keep_shadow:
        soft_a = np.where(near & edge, np.minimum(soft_a, 0.35), soft_a)
    alpha = np.where(edge, soft_a, hard.astype(np.float32))
    if grabcut:
        try:
            import cv2
            gm = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
            gm[shrink] = cv2.GC_FGD
            gm[hard & ~shrink] = cv2.GC_PR_FGD
            gm[~grow] = cv2.GC_BGD
            bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
            cv2.grabCut(np.ascontiguousarray(a[..., ::-1].astype(np.uint8)), gm, None, bgd, fgd, 3, cv2.GC_INIT_WITH_MASK)
            fg = (gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)
            alpha = np.where(edge, np.minimum(alpha, fg.astype(np.float32)) * 0.5 + soft_a * 0.5 * fg, alpha)
        except ImportError:
            print("  (no OpenCV here: --grabcut skipped)")
    # 4. choke ~1 px + feather, then un-mix the background from edge colours (kills grey halos)
    al = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    alpha = np.asarray(al).astype(np.float32) / 255
    k = np.clip(alpha, 0.05, 1)[..., None]
    rgb = np.clip((a - (1 - k) * field) / k, 0, 255)
    rgb = np.where(alpha[..., None] > 0.98, a, rgb)
    out = Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), "RGBA")
    bbox = Image.fromarray((alpha > 0.02).astype(np.uint8) * 255).getbbox()
    if bbox:
        l, t, r, b = bbox
        out = out.crop((max(0, l - pad), max(0, t - pad), min(w, r + pad), min(h, b + pad)))
    out.save(dst)
    cover = float((alpha > 0.5).mean())
    print(f"{os.path.basename(src)} -> {dst}  {out.width}x{out.height}  tol={tol:.0f}  object={cover * 100:.0f}% of the frame"
          + ("   ! very small: is the background really flat?" if cover < 0.02 else "")
          + ("   ! very large: the background may not be flat; try --tol lower" if cover > 0.85 else ""))
    if check:
        check_sheet(dst)
    return dst


def check_sheet(dst):
    im = Image.open(dst).convert("RGBA")
    w, h = im.size
    sheet = Image.new("RGBA", (w * 2 + 30, h + 20), (255, 255, 255, 255))
    for i, col in enumerate([(25, 18, 12, 255), (228, 190, 66, 255)]):
        tile = Image.new("RGBA", (w, h), col)
        tile.alpha_composite(im)
        sheet.paste(tile, (10 + i * (w + 10), 10))
    p = os.path.splitext(dst)[0] + "_check.png"
    sheet.convert("RGB").save(p)
    print("  check sheet:", p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--all", action="store_true", help="src and dst are folders")
    ap.add_argument("--tol", type=float, default=None, help="background colour tolerance (auto from the border noise)")
    ap.add_argument("--soft", type=float, default=10.0, help="edge softness")
    ap.add_argument("--holes", action="store_true")
    ap.add_argument("--grabcut", action="store_true")
    ap.add_argument("--drop-shadow", action="store_true",
                    help="also remove the soft cast shadow on the background (NOT for grey / steel objects)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--mode", default=None, help="(ignored; kept for old commands: there is one mode now)")
    a = ap.parse_args()
    if a.all:
        os.makedirs(a.dst, exist_ok=True)
        for f in sorted(glob.glob(os.path.join(a.src, "P*.png")) + glob.glob(os.path.join(a.src, "P*.jp*g"))):
            cut(f, os.path.join(a.dst, os.path.splitext(os.path.basename(f))[0] + ".png"), a.tol, a.soft, a.holes,
                a.grabcut, a.check, keep_shadow=not a.drop_shadow)
    else:
        cut(a.src, a.dst, a.tol, a.soft, a.holes, a.grabcut, a.check, keep_shadow=not a.drop_shadow)
