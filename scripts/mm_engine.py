"""mm_engine: a zero-install, offline Python engine for Meanwhile-Mayank-style 9:16 reels.

Replaces HyperFrames + GSAP + Node. Needs Pillow + NumPy;
uses ffmpeg (PATH or the imageio-ffmpeg binary), PyAV or OpenCV for the MP4 when they exist, and falls back
to a pure-Python Motion-JPEG AVI when none do.

A reel is a Python file (reel.py) that builds scenes of layers and puts tweens on a timeline, exactly like
the old GSAP timeline:

    import sys, os; sys.path.insert(0, "<skill>/scripts"); from mm_engine import *
    R = Reel(10)                                    # seconds
    A = R.scene(plate="mustard_paper.jpg", ruled=True)
    coin = A.prop("steel_coin_disc.png", 360, 1400, 360)
    show(A, 0, 3.3); drop(coin, 0.1, -12)
    title("LINE ONE SETUP", "PUNCH WORD?", "gold", 0.15, 0.95, 3.0)
    R.sfx("click", 0.55, 0.35)
    R.run()                                         # CLI: --preview --snap --check --budget 25 ...

Coordinates are always the 1080 x 1920 design space (also in --preview, which renders at 540 x 960).
Time is in seconds. Tweens follow GSAP rules: fromTo/from show their start value before they start,
a `to` starts from whatever value the earlier tweens left, and the tween that started last wins.
"""
import argparse
import glob
import io
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_env  # noqa: E402

W0, H0 = 1080, 1920
BG = (0x12, 0x0b, 0x06)
SKILL = mm_env.SKILL
ASSETS = mm_env.ASSETS
FONT_TITLE = mm_env.font("Anton-Regular.ttf")
FONT_SERIF = mm_env.font("NotoSerif-Regular.ttf")
FONT_SERIF_BOLD = mm_env.font("NotoSerif-Bold.ttf")
FONT_BODY = FONT_SERIF

_R = None            # the current Reel (helpers use it)


# ============================================================================ paths
_REEL_DIRS = []


def _reel_dir():
    if _REEL_DIRS:
        return _REEL_DIRS[-1]
    m = sys.modules.get("__main__")
    f = getattr(m, "__file__", None)
    return os.path.dirname(os.path.abspath(f)) if f else os.getcwd()


def asset(p):
    """Find an asset: absolute path, next to reel.py, or in the skill's assets / library folders."""
    if os.path.isabs(p) and os.path.exists(p):
        return p
    rd = _reel_dir()
    roots = [rd, os.path.join(rd, "assets", "img"), os.path.join(rd, "assets", "audio"), os.getcwd(), ASSETS,
             os.path.join(ASSETS, "library", "props"), os.path.join(ASSETS, "library", "plates"),
             os.path.join(ASSETS, "sfx"), os.path.join(ASSETS, "textures")]
    for r in roots:
        q = os.path.join(r, p)
        if os.path.exists(q):
            return q
    b = os.path.basename(p)
    for r in roots[1:]:
        q = os.path.join(r, b)
        if os.path.exists(q):
            return q
    raise FileNotFoundError(f"asset not found: {p} (looked next to reel.py and in {ASSETS})")


# ============================================================================ easing
def _pw(n):
    return (lambda t: t ** n, lambda t: 1 - (1 - t) ** n,
            lambda t: (2 * t) ** n / 2 if t < .5 else 1 - (2 * (1 - t)) ** n / 2)


def _bounce_out(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d; return n * t * t + .75
    if t < 2.5 / d:
        t -= 2.25 / d; return n * t * t + .9375
    t -= 2.625 / d
    return n * t * t + .984375


def _expo_in(t):
    return 0.0 if t <= 0 else 2 ** (10 * (t - 1))


def _expo_out(t):
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def _elastic_out(a=1.0, p=0.3):
    a = max(a, 1.0)
    s = p / (2 * math.pi) * math.asin(1 / a)
    return lambda t: 1.0 if t >= 1 else (0.0 if t <= 0 else a * 2 ** (-10 * t) * math.sin((t - s) * 2 * math.pi / p) + 1)


def _in_out(fin):
    return lambda t: fin(2 * t) / 2 if t < .5 else 1 - fin(2 * (1 - t)) / 2


def _out_from_in(fin):
    return lambda t: 1 - fin(1 - t)


def ease_fn(name):
    """GSAP ease names: none, power1-4, quad/cubic/quart/quint, sine, expo, circ, back(s), elastic(a,p), bounce."""
    if callable(name):
        return name
    name = (name or "power1.out").strip()
    arg = None
    if "(" in name:
        name, a = name.split("(", 1)
        arg = [float(x) for x in a.rstrip(")").split(",") if x.strip()]
    if name in ("none", "linear"):
        return lambda t: t
    base, _, kind = name.partition(".")
    kind = kind or "out"
    pw = {"power0": 1, "power1": 2, "quad": 2, "power2": 3, "cubic": 3, "power3": 4, "quart": 4, "power4": 5,
          "quint": 5, "strong": 5}
    if base in pw:
        i, o, io_ = _pw(pw[base])
        return {"in": i, "out": o, "inOut": io_}[kind]
    if base == "sine":
        return {"in": lambda t: 1 - math.cos(t * math.pi / 2), "out": lambda t: math.sin(t * math.pi / 2),
                "inOut": lambda t: -(math.cos(math.pi * t) - 1) / 2}[kind]
    if base == "expo":
        return {"in": _expo_in, "out": _expo_out, "inOut": _in_out(_expo_in)}[kind]
    if base == "circ":
        ci = lambda t: 1 - math.sqrt(max(0.0, 1 - t * t))
        return {"in": ci, "out": _out_from_in(ci), "inOut": _in_out(ci)}[kind]
    if base == "back":
        s = arg[0] if arg else 1.70158
        bi = lambda t: (s + 1) * t ** 3 - s * t * t
        return {"in": bi, "out": _out_from_in(bi), "inOut": _in_out(bi)}[kind]
    if base == "elastic":
        eo = _elastic_out(*(arg or []))
        return {"out": eo, "in": _out_from_in(eo), "inOut": _in_out(_out_from_in(eo))}[kind]
    if base == "bounce":
        return {"out": _bounce_out, "in": _out_from_in(_bounce_out), "inOut": _in_out(_out_from_in(_bounce_out))}[kind]
    raise ValueError(f"unknown ease {name!r}")


# ============================================================================ seeded randomness
class RNG:
    """Deterministic Park-Miller generator (same sequence as the old GSAP starter's rnd())."""

    def __init__(self, seed=7):
        self.s = seed

    def __call__(self):
        self.s = (self.s * 16807) % 2147483647
        return self.s / 2147483647

    def uniform(self, a, b):
        return a + (b - a) * self()


rnd = RNG(7)


# ============================================================================ timeline
class Tween:
    __slots__ = ("t0", "dur", "frm", "to", "ease", "order", "immediate", "repeat", "yoyo", "_start")

    def __init__(self, t0, dur, frm, to, ease, order, immediate, repeat=0, yoyo=False):
        self.t0, self.dur, self.frm, self.to = t0, dur, frm, to
        self.ease, self.order, self.immediate = ease, order, immediate
        self.repeat, self.yoyo, self._start = repeat, yoyo, None

    def progress(self, t):
        if self.dur <= 0:
            return 1.0
        total = self.dur * (self.repeat + 1)
        lt = t - self.t0
        if lt >= total:
            cyc, p = self.repeat, 1.0
        else:
            cyc = int(lt // self.dur)
            p = (lt - cyc * self.dur) / self.dur
        if self.yoyo and cyc % 2 == 1:
            p = 1 - p
        return self.ease(min(max(p, 0.0), 1.0))


class Animatable:
    """Anything with animated numeric props. `base` holds the values before any tween."""
    BASE = {}

    def __init__(self, **base):
        self.base = dict(self.BASE)
        self.base.update(base)
        self.tweens = {}

    def _list(self, prop):
        return self.tweens.setdefault(prop, [])

    def val(self, prop, t):
        tws = self.tweens.get(prop)
        if not tws:
            return self.base.get(prop, 0.0)
        return self._eval(prop, tws, len(tws), t)

    def _eval(self, prop, tws, n, t):
        last = None
        for i in range(n):
            if tws[i].t0 <= t + 1e-7:
                last = i
            else:
                break
        if last is None:
            first = tws[0]
            if first.frm is not None and first.immediate:
                return first.frm
            return self.base.get(prop, 0.0)
        tw = tws[last]
        a = tw.frm
        if a is None:
            if tw._start is None:
                tw._start = self._eval(prop, tws, last, tw.t0) if last > 0 else self._before(prop, tws)
            a = tw._start
        b = tw.to
        if isinstance(b, str):
            b = a + float(b[2:]) * (1 if b[0] == "+" else -1)
        return a + (b - a) * tw.progress(t)

    def _before(self, prop, tws):
        return self.base.get(prop, 0.0)

    def add_tween(self, prop, tw):
        lst = self._list(prop)
        lst.append(tw)
        lst.sort(key=lambda w: (w.t0, w.order))
        for w in lst:
            w._start = None


def _targets(x):
    if isinstance(x, (list, tuple)):
        out = []
        for y in x:
            out.extend(_targets(y))
        return out
    return [x]


ALIASES = {"rotation": "rot", "scaleX": "sx", "scaleY": "sy", "xPercent": "xp", "yPercent": "yp", "alpha": "opacity"}


class Timeline:
    """GSAP-like timeline. Every method takes the start time `t` second (after the targets)."""

    def __init__(self):
        self.n = 0

    def _add(self, targets, t, dur, frm, to, ease, immediate, repeat=0, yoyo=False):
        e = ease_fn(ease)
        for tg in _targets(targets):
            tg = getattr(tg, "_anim_target", tg)
            for k, v in to.items():
                k = ALIASES.get(k, k)
                f = None if frm is None else frm.get(k, frm.get(_rev_alias(k)))
                if frm is not None and f is None:
                    f = None
                self.n += 1
                tg.add_tween(k, Tween(t, dur, f, v, e, self.n, immediate, repeat, yoyo))
        return self

    def to(self, targets, t, dur=0.5, ease="power1.out", repeat=0, yoyo=False, **props):
        return self._add(targets, t, dur, None, props, ease, False, repeat, yoyo)

    def fromTo(self, targets, t, frm, dur=0.5, ease="power1.out", immediate=True, repeat=0, yoyo=False, **props):
        frm = {ALIASES.get(k, k): v for k, v in frm.items()}
        return self._add(targets, t, dur, frm, props, ease, immediate, repeat, yoyo)

    def from_(self, targets, t, dur=0.5, ease="power1.out", **props):
        """GSAP from(): animate from these values to the target's current (base) values."""
        for tg in _targets(targets):
            tg = getattr(tg, "_anim_target", tg)
            frm = {ALIASES.get(k, k): v for k, v in props.items()}
            to = {k: tg.base.get(k, 0.0) for k in frm}
            self._add(tg, t, dur, frm, to, ease, True)
        return self

    def set(self, targets, t, **props):
        return self._add(targets, t, 0, None, props, "none", False)

    def keyframes(self, target, t, frames):
        """frames: list of dicts with optional 'dur' (0.5) and 'ease' plus prop values, played one after another."""
        for fr in frames:
            fr = dict(fr)
            d = fr.pop("dur", fr.pop("duration", 0.5))
            e = fr.pop("ease", "power1.out")
            self.to(target, t, d, e, **fr)
            t += d
        return t


def _rev_alias(k):
    for a, b in ALIASES.items():
        if b == k:
            return a
    return k


# ============================================================================ raster helpers
def gblur(im, std):
    """Gaussian blur with std (px). Big blurs are done on a downscaled copy (fast, same look)."""
    if std <= 0.15:
        return im
    if std <= 6:
        return im.filter(ImageFilter.GaussianBlur(std))
    f = max(2, int(std / 3))
    w, h = im.size
    sw, sh = max(1, w // f), max(1, h // f)
    small = im.resize((sw, sh), Image.BOX).filter(ImageFilter.GaussianBlur(std / f))
    return small.resize((w, h), Image.BILINEAR)


def dir_blur(im, length, axis="x"):
    """Directional (motion) blur of about `length` px along x or y."""
    if length < 1.5:
        return im
    w, h = im.size
    k = max(1.0, length / 2.0)
    if axis == "x":
        sw = max(1, int(w / k))
        return im.resize((sw, h), Image.BOX).resize((w, h), Image.BILINEAR)
    sh = max(1, int(h / k))
    return im.resize((w, sh), Image.BOX).resize((w, h), Image.BILINEAR)


def mul_alpha(im, a):
    if a >= 0.999:
        return im
    r, g, b, al = im.split()
    al = al.point(lambda v: int(v * a + 0.5))
    return Image.merge("RGBA", (r, g, b, al))


def color_filter(im, gray=0.0, bright=1.0):
    """CSS grayscale(g) brightness(b) on an RGBA image."""
    if gray < 0.002 and abs(bright - 1) < 0.002:
        return im
    a = np.asarray(im).astype(np.float32)
    rgb = a[..., :3]
    if gray > 0.002:
        l = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        rgb = rgb * (1 - gray) + l[..., None] * gray
    if abs(bright - 1) > 0.002:
        rgb = rgb * bright
    a[..., :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def parse_color(c):
    """'#rrggbb', '#rgb', (r,g,b[,a]) or 'rgba(r,g,b,a)' -> (r,g,b,a 0..1)."""
    if isinstance(c, (tuple, list)):
        return (c[0], c[1], c[2], c[3] if len(c) > 3 else 1.0)
    c = c.strip()
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    if c.startswith("rgb"):
        v = [float(x) for x in c[c.index("(") + 1:c.index(")")].split(",")]
        return (int(v[0]), int(v[1]), int(v[2]), v[3] if len(v) > 3 else 1.0)
    raise ValueError(c)


def shadow_layers(im, specs, S):
    """Bake drop shadows under an RGBA sprite. specs: [(dx, dy, std, color, alpha)] in design px.
    Returns (new_image, pad_px) where the original sits at (pad, pad)."""
    if not specs:
        return im, 0
    pad = int(math.ceil(max(abs(dx) + abs(dy) + 3 * std for dx, dy, std, c, a in specs) * S)) + 2
    w, h = im.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    alpha = im.getchannel("A")
    for dx, dy, std, col, al in specs:          # first spec ends up on top, like CSS
        pass
    for dx, dy, std, col, al in reversed(specs):
        r, g, b, a0 = parse_color(col)
        m = Image.new("L", out.size, 0)
        m.paste(alpha, (pad + int(round(dx * S)), pad + int(round(dy * S))))
        m = gblur(m, std * S)
        m = m.point(lambda v, k=al * a0: int(v * k + 0.5))
        layer = Image.new("RGBA", out.size, (r, g, b, 0))
        layer.putalpha(m)
        out = Image.alpha_composite(out, layer)
    top = Image.new("RGBA", out.size, (0, 0, 0, 0))
    top.paste(im, (pad, pad))
    return Image.alpha_composite(out, top), pad


def glow_under(im, std, S, color=None, alpha=1.0):
    """SVG feGaussianBlur + feMerge(blur, source): a soft copy under the source (or a coloured glow)."""
    pad = int(math.ceil(3 * std * S)) + 2
    w, h = im.size
    big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    big.paste(im, (pad, pad))
    if color is None:
        g = gblur(big, std * S)
    else:
        r, gg, b, a0 = parse_color(color)
        m = gblur(big.getchannel("A"), std * S).point(lambda v, k=alpha * a0: int(v * k + 0.5))
        g = Image.new("RGBA", big.size, (r, gg, b, 0)); g.putalpha(m)
    return Image.alpha_composite(g, big), pad


def paste_rgba(dst, src, x, y):
    """Composite RGBA src onto dst (RGB or RGBA) at integer (x, y), clipping at the edges."""
    if dst.mode == "RGB":
        dst.paste(src, (x, y), src)
        return
    w, h = src.size
    sx0, sy0 = max(0, -x), max(0, -y)
    dx0, dy0 = max(0, x), max(0, y)
    cw, ch = min(w - sx0, dst.width - dx0), min(h - sy0, dst.height - dy0)
    if cw <= 0 or ch <= 0:
        return
    if (sx0, sy0, cw, ch) != (0, 0, w, h):
        src = src.crop((sx0, sy0, sx0 + cw, sy0 + ch))
    dst.alpha_composite(src, (dx0, dy0))


def lin_gradient(size, stops, angle_deg=180):
    """CSS linear-gradient. stops: [(pos 0..1, color)] ; 180deg = top -> bottom, 90deg = left -> right."""
    w, h = size
    pos = np.array([p for p, c in stops], np.float32)
    cols = np.array([parse_color(c) for p, c in stops], np.float32)
    cols[:, :3] *= cols[:, 3:4]                                  # premultiplied interpolation, like CSS
    if angle_deg % 360 == 180:
        u = (np.arange(h, dtype=np.float32) + .5) / h
        g = np.stack([np.interp(u, pos, cols[:, i]) for i in range(4)], -1)[:, None, :].repeat(w, 1)
    elif angle_deg % 360 == 90:
        u = (np.arange(w, dtype=np.float32) + .5) / w
        g = np.stack([np.interp(u, pos, cols[:, i]) for i in range(4)], -1)[None, :, :].repeat(h, 0)
    else:
        a = math.radians(angle_deg)
        dx, dy = math.sin(a), -math.cos(a)
        L = abs(w * dx) + abs(h * dy)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u = ((xx + .5 - w / 2) * dx + (yy + .5 - h / 2) * dy) / L + .5
        g = np.stack([np.interp(u, pos, cols[:, i]) for i in range(4)], -1)
    a = g[..., 3:4]
    rgb = np.where(a > 1e-6, g[..., :3] / np.maximum(a, 1e-6), 0)
    out = np.concatenate([rgb, a * 255], -1)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def radial_img(size, stops, center=(.5, .5), radius=None):
    """CSS radial-gradient(closest-side) as RGBA. stops: [(pos, color)]; radius in px (default closest side)."""
    w, h = size
    cx, cy = center[0] * w, center[1] * h
    if radius is None:
        rx, ry = min(cx, w - cx), min(cy, h - cy)
    else:
        rx = ry = radius
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx + .5 - cx) / max(rx, 1e-3)) ** 2 + ((yy + .5 - cy) / max(ry, 1e-3)) ** 2)
    pos = np.array([p for p, c in stops], np.float32)
    cols = np.array([parse_color(c) for p, c in stops], np.float32)
    cols[:, :3] *= cols[:, 3:4]
    g = np.stack([np.interp(d, pos, cols[:, i]) for i in range(4)], -1)
    a = g[..., 3:4]
    rgb = np.where(a > 1e-6, g[..., :3] / np.maximum(a, 1e-6), 0)
    return Image.fromarray(np.clip(np.concatenate([rgb, a * 255], -1), 0, 255).astype(np.uint8), "RGBA")


def rounded_mask(size, r, ss=3):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=r * ss, fill=255)
    return m.reduce(ss)


def cover(im, W, H):
    s = max(W / im.width, H / im.height)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((l, t, l + W, t + H))


_FONTS = {}


def get_font(path, size):
    k = (path, int(round(size)))
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(path, max(1, int(round(size))))
    return _FONTS[k]


def text_width(text, path, size, ls_em=0.0):
    f = get_font(path, size)
    return f.getlength(text) + ls_em * size * max(len(text) - 1, 0)


def draw_text_ls(draw, xy, text, font, fill, ls_px=0.0):
    """Draw text with CSS letter-spacing (kerning kept: each glyph is placed at the advance of its prefix)."""
    x0, y0 = xy
    if abs(ls_px) < 0.01:
        draw.text((x0, y0), text, font=font, fill=fill)
        return
    for i, ch in enumerate(text):
        x = x0 + font.getlength(text[:i]) + ls_px * i
        draw.text((x, y0), ch, font=font, fill=fill)


# ============================================================================ SVG-ish paths
def parse_path(d):
    """SVG path data (M L H V C S Q T Z, absolute and relative) -> list of polylines [(x, y), ...]."""
    import re
    toks = re.findall(r"[MmLlHhVvCcSsQqTtZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i, cmd = 0, None
    x = y = sx = sy = 0.0
    px = py = None            # last control point (for S/T)
    polys, cur = [], []

    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v

    def bez(p0, p1, p2, p3):
        L = math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)
        n = max(8, int(L / 3))
        for k in range(1, n + 1):
            u = k / n; v = 1 - u
            cur.append((v ** 3 * p0[0] + 3 * v * v * u * p1[0] + 3 * v * u * u * p2[0] + u ** 3 * p3[0],
                        v ** 3 * p0[1] + 3 * v * v * u * p1[1] + 3 * v * u * u * p2[1] + u ** 3 * p3[1]))

    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]; i += 1
            if cmd in "Zz":
                if cur:
                    cur.append(cur[0]); polys.append(cur); cur = []
                x, y = sx, sy
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if c == "M":
            if cur:
                polys.append(cur)
            x, y = num() + ox, num() + oy
            sx, sy = x, y
            cur = [(x, y)]
            cmd = "l" if rel else "L"
            px = py = None
        elif c == "L":
            x, y = num() + ox, num() + oy; cur.append((x, y)); px = py = None
        elif c == "H":
            x = num() + (x if rel else 0); cur.append((x, y)); px = py = None
        elif c == "V":
            y = num() + (y if rel else 0); cur.append((x, y)); px = py = None
        elif c == "C":
            p1 = (num() + ox, num() + oy); p2 = (num() + ox, num() + oy); p3 = (num() + ox, num() + oy)
            bez((x, y), p1, p2, p3); px, py = p2; x, y = p3
        elif c == "S":
            p1 = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            p2 = (num() + ox, num() + oy); p3 = (num() + ox, num() + oy)
            bez((x, y), p1, p2, p3); px, py = p2; x, y = p3
        elif c == "Q":
            q = (num() + ox, num() + oy); p3 = (num() + ox, num() + oy)
            bez((x, y), (x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y)),
                (p3[0] + 2 / 3 * (q[0] - p3[0]), p3[1] + 2 / 3 * (q[1] - p3[1])), p3)
            px, py = q; x, y = p3
        elif c == "T":
            q = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            p3 = (num() + ox, num() + oy)
            bez((x, y), (x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y)),
                (p3[0] + 2 / 3 * (q[0] - p3[0]), p3[1] + 2 / 3 * (q[1] - p3[1])), p3)
            px, py = q; x, y = p3
        else:
            raise ValueError(f"path command {cmd} not supported")
    if cur:
        polys.append(cur)
    return polys


def circle_points(cx, cy, r, start_deg=-90, n=None):
    """Circle as a polyline starting at start_deg (-90 = top), clockwise on screen (like an SVG circle
    with rotate(-90))."""
    n = n or max(48, int(2 * math.pi * r / 3))
    return [(cx + r * math.cos(math.radians(start_deg) + 2 * math.pi * k / n),
             cy + r * math.sin(math.radians(start_deg) + 2 * math.pi * k / n)) for k in range(n + 1)]


def cut_polyline(pts, frac):
    if frac >= 0.9999:
        return pts
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    L = sum(seg) * frac
    out = [pts[0]]
    for i, s in enumerate(seg):
        if L <= s:
            u = L / s if s else 0
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u))
            return out
        L -= s
        out.append(pts[i + 1])
    return out


def svg_map(box, viewbox):
    """preserveAspectRatio xMidYMid meet: returns (scale, dx, dy) mapping viewBox units to design px."""
    l, t, w, h = box
    vx, vy, vw, vh = viewbox
    s = min(w / vw, h / vh)
    return s, l + (w - vw * s) / 2 - vx * s, t + (h - vh * s) / 2 - vy * s


# ============================================================================ nodes
SHADOWS = {
    "pw": [(0, 22, 13, "#000", .45), (0, 4, 3, "#000", .35)],       # .pw drop-shadow(0 22 26) + (0 4 6)
    "soft": [(0, 0, 15, "#000", .35)],                               # .soft drop-shadow(0 0 30)
    None: [],
}
TRANSFORM_KEYS = ("x", "y", "xp", "yp", "rot", "scale", "sx", "sy", "opacity", "ox", "oy")


class Node(Animatable):
    """A layer with a box (left, top, w, h in design px), CSS-like transforms and a cached sprite."""
    BASE = dict(x=0.0, y=0.0, xp=0.0, yp=0.0, rot=0.0, scale=1.0, sx=1.0, sy=1.0, opacity=1.0,
                blur=0.0, gray=0.0, bright=1.0)
    CONTENT = ("blur", "gray", "bright")
    content_rot = False

    def __init__(self, left=0.0, top=0.0, w=0.0, h=0.0, shadow=None, filters=None, origin=None, **base):
        super().__init__(**base)
        self.left, self.top, self.w, self.h = float(left), float(top), float(w), float(h)
        self.shadow = SHADOWS[shadow] if isinstance(shadow, (str, type(None))) else shadow
        self.filters = filters or []            # extra SVG-style filters: ('shadow',dx,dy,std,col,a) ('glow',std) ('blur',std)
        if origin is not None:
            self.base["ox"], self.base["oy"] = origin
        self._cache = {}
        self._xcache = {}
        self.parent = None
        self.link = None                         # optional fn(node, t) -> dict of overrides

    # ---- values
    def origin(self, v):
        return (v.get("ox", self.w / 2) if "ox" in v else self.base.get("ox", self.w / 2),
                v.get("oy", self.h / 2) if "oy" in v else self.base.get("oy", self.h / 2))

    def values(self, t):
        v = {k: self.val(k, t) for k in set(self.base) | set(self.tweens)}
        if self.link:
            v.update(self.link(self, t))
        return v

    def content_key(self, v, t):
        return tuple(round(v.get(k, self.base.get(k, 0.0)), 3) for k in self.CONTENT)

    def state_key(self, t):
        v = self.values(t)
        return (id(self),) + tuple(round(v.get(k, 0.0), 2) for k in TRANSFORM_KEYS) + self.content_key(v, t)

    # ---- content (override in subclasses): RGBA image of the element box at scale S, anchor = box top-left
    def render(self, v, t, S):
        raise NotImplementedError

    def sprite(self, v, t, S):
        key = (S, self.content_key(v, t))
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        img, (ax, ay) = self.render(v, t, S)
        if img is None:
            self._cache[key] = (None, (0, 0))
            return self._cache[key]
        g, b, bl = v.get("gray", 0.0), v.get("bright", 1.0), v.get("blur", 0.0)
        img = color_filter(img, g, b)
        if bl > 0.15:
            p = int(3 * bl * S) + 2
            big = Image.new("RGBA", (img.width + 2 * p, img.height + 2 * p), (0, 0, 0, 0))
            big.paste(img, (p, p)); img = gblur(big, bl * S); ax += p; ay += p
        for f in self.filters:
            if f[0] == "shadow":
                img, p = shadow_layers(img, [f[1:]], S); ax += p; ay += p
            elif f[0] == "glow":
                img, p = glow_under(img, f[1], S, *(f[2:] if len(f) > 2 else ())); ax += p; ay += p
            elif f[0] == "blur":
                p = int(3 * f[1] * S) + 2
                big = Image.new("RGBA", (img.width + 2 * p, img.height + 2 * p), (0, 0, 0, 0))
                big.paste(img, (p, p)); img = gblur(big, f[1] * S); ax += p; ay += p
        if self.shadow:
            img, p = shadow_layers(img, self.shadow, S); ax += p; ay += p
        if len(self._cache) > 48:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = (img, (ax, ay))
        return self._cache[key]

    def draw_on(self, canvas, t, S, off=(0.0, 0.0)):
        v = self.values(t)
        op = v.get("opacity", 1.0)
        if op <= 0.002:
            return
        img, (ax, ay) = self.sprite(v, t, S)
        if img is None:
            return
        sc = v.get("scale", 1.0)
        sx, sy = sc * v.get("sx", 1.0), sc * v.get("sy", 1.0)
        rot = 0.0 if self.content_rot else v.get("rot", 0.0)
        if abs(sx) < 1e-3 or abs(sy) < 1e-3:
            return
        ox, oy = self.origin(v)
        po = (ax + ox * S, ay + oy * S)                      # origin inside the sprite (px)
        key = (id(img), round(sx, 3), round(sy, 3), round(rot, 2))
        tr = self._xcache.get(key)
        if tr is None:
            im = img
            if abs(sx - 1) > 1e-3 or abs(sy - 1) > 1e-3:
                nw, nh = max(1, int(round(img.width * abs(sx)))), max(1, int(round(img.height * abs(sy))))
                im = img.resize((nw, nh), Image.BILINEAR if (nw > img.width) else Image.BOX)
            fx, fy = im.width / img.width, im.height / img.height
            c1 = (im.width / 2, im.height / 2)
            if abs(rot) > 0.01:
                im = im.rotate(-rot, Image.BICUBIC, expand=True)
            tr = (im, fx, fy, c1)
            if len(self._xcache) > 12:
                self._xcache.pop(next(iter(self._xcache)))
            self._xcache[key] = tr
        im, fx, fy, c1 = tr
        p1 = (po[0] * fx - c1[0], po[1] * fy - c1[1])
        if abs(rot) > 0.01:
            a = math.radians(rot)
            ca, sa = math.cos(a), math.sin(a)
            p1 = (ca * p1[0] - sa * p1[1], sa * p1[0] + ca * p1[1])
        p2 = (im.width / 2 + p1[0], im.height / 2 + p1[1])
        X = (self.left + ox + v.get("x", 0.0) + v.get("xp", 0.0) * self.w / 100 - off[0]) * S
        Y = (self.top + oy + v.get("y", 0.0) + v.get("yp", 0.0) * self.h / 100 - off[1]) * S
        if op < 0.998:
            im = mul_alpha(im, op)
        paste_rgba(canvas, im, int(round(X - p2[0])), int(round(Y - p2[1])))


class ImageNode(Node):
    """A cut-out prop or a full-frame background image. Height follows the image ratio unless given."""
    BASE = dict(Node.BASE, clip=-1.0)
    CONTENT = ("blur", "gray", "bright", "clip")

    def __init__(self, path, left=0, top=0, width=None, height=None, shadow="pw", fit=None, clip_at=(.5, .5), **kw):
        self.path = asset(path)
        self.src = Image.open(self.path).convert("RGBA")
        if width is None and height is None:
            width, height = self.src.width, self.src.height
        if height is None:
            height = width * self.src.height / self.src.width
        if width is None:
            width = height * self.src.width / self.src.height
        super().__init__(left, top, width, height, shadow=shadow, **kw)
        self.fit = fit
        self.clip_at = clip_at
        self._base_img = {}

    def base_img(self, S):
        if S not in self._base_img:
            W, H = max(1, int(round(self.w * S))), max(1, int(round(self.h * S)))
            self._base_img[S] = cover(self.src, W, H) if self.fit == "cover" else self.src.resize((W, H), Image.LANCZOS)
        return self._base_img[S]

    def render(self, v, t, S):
        im = self.base_img(S)
        c = v.get("clip", -1.0)
        if c >= 0:                                     # CSS clip-path: circle(c% at clip_at)
            w, h = im.size
            r = c / 100 * math.sqrt(w * w + h * h) / math.sqrt(2)
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            d = np.sqrt((xx + .5 - self.clip_at[0] * w) ** 2 + (yy + .5 - self.clip_at[1] * h) ** 2)
            m = np.clip(r - d + .5, 0, 1)
            a = np.asarray(im).copy()
            a[..., 3] = (a[..., 3] * m).astype(np.uint8)
            im = Image.fromarray(a, "RGBA")
        return im, (0, 0)


class Container:
    """Factory methods shared by Scene, Group and Layer."""

    def add(self, node):
        node.parent = self
        self.nodes.append(node)
        return node

    def prop(self, path, left, top, width=None, height=None, shadow="pw", contact=False, **kw):
        """A cut-out prop (.pw): drop shadow baked in. contact=True adds a grounded contact shadow under it."""
        n = ImageNode(path, left, top, width, height, shadow=shadow, **kw)
        if contact:
            self.add(ContactShadow(n))
        return self.add(n)

    def image(self, path, left=0, top=0, width=None, height=None, shadow=None, **kw):
        return self.add(ImageNode(path, left, top, width, height, shadow=shadow, **kw))

    def bg(self, path, **kw):
        """Full-frame background image (object-fit: cover), e.g. a background that swaps."""
        return self.add(ImageNode(path, 0, 0, getattr(self, "W", W0), getattr(self, "H", H0), shadow=None, fit="cover", **kw))

    def group(self, left=0, top=0, w=W0, h=H0, shadow=None, **kw):
        return self.add(Group(left, top, w, h, shadow=shadow, **kw))

    def stroke(self, d=None, points=None, width=10, color="#E3243B", svg=None, draw=1.0, cap="round", **kw):
        return self.add(Stroke(d, points, width, color, svg, draw, cap, **kw))

    def shape(self, kind, geom, fill, svg=None, **kw):
        return self.add(Shape(kind, geom, fill, svg, **kw))

    def blob(self, left, top, w, h, stops, **kw):
        return self.add(Blob(left, top, w, h, stops, **kw))

    def ruled(self):
        return self.add(Ruled(getattr(self, "W", W0), getattr(self, "H", H0)))

    def bubble(self, left, top, size, **kw):
        return self.add(Bubble(left, top, size, **kw))

    def pill(self, text, left, top, width=230, **kw):
        return self.add(Pill(text, left, top, width, **kw))

    def dashed(self, left, top, height, width=6, color="rgba(60,35,5,.55)", **kw):
        return self.add(Dashed(left, top, height, width, color, **kw))

    def label(self, text, left, top, size=60, color="#FCEEDA", font=None, ls=0.0, **kw):
        return self.add(Label(text, left, top, size, color, font, ls, **kw))

    def counter(self, left, top, tiles="##", unit="%", **kw):
        return self.add(Counter(left, top, tiles, unit, **kw))

    def card(self, left, top, src, headline, by, width=620, **kw):
        return self.add(Card(left, top, src, headline, by, width, **kw))

    def pie(self, cx, cy, r, color="rgba(252,190,81,.62)", start_deg=-90, svg=None, **kw):
        return self.add(Pie(cx, cy, r, color, start_deg, svg, **kw))

    def line(self, x1, y1, x2, y2, width, color, pivot=None, svg=None, **kw):
        return self.add(Line(x1, y1, x2, y2, width, color, pivot, svg, **kw))


class Group(Node, Container):
    """Children drawn into the group's own box, then filtered (shadow, grayscale...) and transformed as one."""

    def __init__(self, left, top, w, h, shadow=None, bleed=0, **kw):
        Node.__init__(self, left, top, w, h, shadow=shadow, **kw)
        self.nodes = []
        self.bleed = bleed

    def content_key(self, v, t):
        return Node.content_key(self, v, t) + tuple(n.state_key(t) for n in self.nodes)

    def render(self, v, t, S):
        b = self.bleed
        W, H = int(math.ceil((self.w + 2 * b) * S)), int(math.ceil((self.h + 2 * b) * S))
        can = Image.new("RGBA", (max(1, W), max(1, H)), (0, 0, 0, 0))
        for n in self.nodes:
            n.draw_on(can, t, S, off=(-b, -b))
        return can, (b * S, b * S)


class ContactShadow(Node):
    """Soft oval under a prop's rest box; it fades in as the prop comes down to rest (grounding)."""

    def __init__(self, prop, alpha=0.38, spread=0.82, squash=0.16, lift=0.9):
        w = prop.w * spread
        h = max(8.0, prop.w * squash)
        super().__init__(prop.left + (prop.w - w) / 2, prop.top + prop.h * lift - h / 2, w, h, shadow=None)
        self.prop, self.alpha = prop, alpha
        self.link = self._follow

    def _follow(self, node, t):
        pv = self.prop.values(t)
        dy = abs(pv.get("y", 0.0)) + abs(pv.get("x", 0.0)) * 0.3
        k = max(0.0, 1 - dy / 420.0)
        return dict(opacity=self.alpha * k * pv.get("opacity", 1.0), x=pv.get("x", 0.0) * (1 if dy < 420 else 0),
                    scale=0.75 + 0.25 * k * pv.get("scale", 1.0))

    def render(self, v, t, S):
        w, h = max(2, int(self.w * S)), max(2, int(self.h * S))
        return radial_img((w, h), [(0, "rgba(0,0,0,1)"), (0.55, "rgba(0,0,0,.6)"), (1, "rgba(0,0,0,0)")]), (0, 0)


class Stroke(Node):
    """SVG stroke (path or polyline) with draw-on progress `draw` 0..1 (stroke-dashoffset), anti-aliased."""
    BASE = dict(Node.BASE, draw=1.0, dash=0.0)
    CONTENT = ("blur", "gray", "bright", "draw")
    SS = 3

    def __init__(self, d=None, points=None, width=10, color="#E3243B", svg=None, draw=1.0, cap="round",
                 filters=None, grad=None, join="round", **kw):
        polys = parse_path(d) if d else [list(points)]
        s, dx, dy = svg_map(svg[:4], svg[4:]) if svg else (1.0, 0.0, 0.0)
        self.polys = [[(x * s + dx, y * s + dy) for x, y in p] for p in polys]
        self.sw = width * s
        flt = [(f[0],) + tuple(x * s if isinstance(x, (int, float)) and i < 3 else x for i, x in enumerate(f[1:]))
               for f in (filters or [])]
        xs = [p[0] for pl in self.polys for p in pl]
        ys = [p[1] for pl in self.polys for p in pl]
        self.bb = (min(xs), min(ys), max(xs), max(ys))
        super().__init__(self.bb[0], self.bb[1], self.bb[2] - self.bb[0], self.bb[3] - self.bb[1],
                         shadow=None, filters=flt, **kw)
        self.base["draw"] = draw
        self.color, self.cap, self.grad, self.join = color, cap, grad, join
        self.lengths = [sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)) for p in self.polys]

    def render(self, v, t, S):
        dr = v.get("draw", 1.0)
        if dr <= 0.0005:
            return None, (0, 0)
        k = self.SS
        pad = self.sw / 2 + 2
        x0, y0 = self.bb[0] - pad, self.bb[1] - pad
        W = int(math.ceil((self.bb[2] - self.bb[0] + 2 * pad) * S)) + 1
        H = int(math.ceil((self.bb[3] - self.bb[1] + 2 * pad) * S)) + 1
        m = Image.new("L", (W * k, H * k), 0)
        dd = ImageDraw.Draw(m)
        total = sum(self.lengths)
        left = total * dr
        lw = max(1, int(round(self.sw * S * k)))
        for pl, L in zip(self.polys, self.lengths):
            if left <= 0:
                break
            frac = min(1.0, left / L) if L else 1.0
            left -= L
            pts = [((x - x0) * S * k, (y - y0) * S * k) for x, y in cut_polyline(pl, frac)]
            if len(pts) >= 2:
                r = lw / 2
                dd.line(pts, fill=255, width=lw)
                # round joins (and caps) as discs: clean edges even on very thick curved strokes
                ends = pts if self.join == "round" else []
                if self.cap == "round":
                    ends = list(ends) + [pts[0], pts[-1]]
                elif self.join == "round":
                    ends = pts[1:-1]
                for (px, py) in ends:
                    dd.ellipse((px - r, py - r, px + r, py + r), fill=255)
        m = m.reduce(k)
        if self.grad:                                  # ('lin', angle_deg, stops) over the full path's bbox
            fill = lin_gradient((W, H), self.grad[2], self.grad[1])
        else:
            r, g, b, a = parse_color(self.color)
            fill = Image.new("RGBA", (W, H), (r, g, b, 255))
            if a < 1:
                m = m.point(lambda q, a=a: int(q * a + .5))
        fill.putalpha(Image.fromarray((np.asarray(m, np.float32) * np.asarray(fill.getchannel("A"), np.float32) / 255).astype(np.uint8)))
        return fill, ((self.bb[0] - x0) * S, (self.bb[1] - y0) * S)


class Shape(Node):
    """Filled polygon or ellipse (SVG polygon / circle). geom: list of points, or (cx, cy, rx, ry).
    fill: colour or ('lin', angle_deg, stops) / ('rad', stops)."""
    SS = 3

    def __init__(self, kind, geom, fill, svg=None, transform=None, filters=None, **kw):
        s, dx, dy = svg_map(svg[:4], svg[4:]) if svg else (1.0, 0.0, 0.0)
        if kind == "poly":
            pts = list(geom)
            if transform:                               # (tx, ty, rot_deg) like translate(...) rotate(...)
                tx, ty, rd = transform
                a = math.radians(rd)
                pts = [(tx + x * math.cos(a) - y * math.sin(a), ty + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
            pts = [(x * s + dx, y * s + dy) for x, y in pts]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            bb = (min(xs), min(ys), max(xs), max(ys))
            self.pts = pts
        else:
            cx, cy, rx, ry = geom
            cx, cy, rx, ry = cx * s + dx, cy * s + dy, rx * s, ry * s
            bb = (cx - rx, cy - ry, cx + rx, cy + ry)
        flt = [(f[0],) + tuple(x * s if isinstance(x, (int, float)) and i < 3 else x for i, x in enumerate(f[1:]))
               for f in (filters or [])]
        super().__init__(bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1], shadow=None, filters=flt, **kw)
        self.kind, self.fill = kind, fill

    def render(self, v, t, S):
        k = self.SS
        W, H = max(1, int(math.ceil(self.w * S)) + 2), max(1, int(math.ceil(self.h * S)) + 2)
        m = Image.new("L", (W * k, H * k), 0)
        d = ImageDraw.Draw(m)
        if self.kind == "poly":
            d.polygon([((x - self.left) * S * k + k, (y - self.top) * S * k + k) for x, y in self.pts], fill=255)
        else:
            d.ellipse((k, k, (self.w * S + 1) * k, (self.h * S + 1) * k), fill=255)
        m = m.reduce(k)
        if isinstance(self.fill, tuple) and self.fill and self.fill[0] == "lin":
            img = lin_gradient((W, H), self.fill[2], self.fill[1])
        elif isinstance(self.fill, tuple) and self.fill and self.fill[0] == "rad":
            img = radial_img((W, H), self.fill[1], self.fill[2] if len(self.fill) > 2 else (.5, .5),
                             radius=math.hypot(W, H) / 2 if len(self.fill) > 3 else None)
        else:
            r, g, b, a = parse_color(self.fill)
            img = Image.new("RGBA", (W, H), (r, g, b, int(255 * a)))
        a = np.asarray(img.getchannel("A"), np.float32) * np.asarray(m, np.float32) / 255
        img.putalpha(Image.fromarray(a.astype(np.uint8)))
        return img, (1, 1)


class Blob(Node):
    """div with radial-gradient(closest-side, ...): glows, spotlights, dust puffs."""

    def __init__(self, left, top, w, h, stops, **kw):
        kw.setdefault("shadow", None)
        super().__init__(left, top, w, h, **kw)
        self.stops = stops

    def render(self, v, t, S):
        return radial_img((max(1, int(self.w * S)), max(1, int(self.h * S))), self.stops), (0, 0)


class Bubble(Node):
    """.bub: a round bubble with a pale rim and a highlight."""

    def __init__(self, left, top, size, **kw):
        kw.setdefault("shadow", None)
        super().__init__(left, top, size, size, **kw)

    def render(self, v, t, S):
        n = max(2, int(self.w * S))
        img = radial_img((n, n), [(0, "rgba(255,255,255,.5)"), (0.6, "rgba(255,255,255,0)")], (.35, .30),
                         radius=n * 0.95)
        k = 4
        m = Image.new("L", (n * k, n * k), 0)
        ImageDraw.Draw(m).ellipse((0, 0, n * k - 1, n * k - 1), fill=255)
        m = m.reduce(k)
        rim = Image.new("L", (n * k, n * k), 0)
        bw = max(1, int(3 * S * k))
        ImageDraw.Draw(rim).ellipse((0, 0, n * k - 1, n * k - 1), outline=255, width=bw)
        rim = rim.reduce(k)
        a = np.asarray(img.getchannel("A"), np.float32) * np.asarray(m, np.float32) / 255
        img.putalpha(Image.fromarray(a.astype(np.uint8)))
        ring = Image.new("RGBA", (n, n), (255, 236, 200, 0))
        ring.putalpha(rim.point(lambda q: int(q * .55)))
        return Image.alpha_composite(img, ring), (0, 0)


class Ruled(Node):
    """.ruled: faint notebook lines every 41 px (40 px gap + 1 px line)."""

    def __init__(self, w=W0, h=H0):
        super().__init__(0, 0, w, h, shadow=None)

    def render(self, v, t, S):
        W, H = int(self.w * S), int(self.h * S)
        a = np.zeros((H, W, 4), np.uint8)
        a[..., 0], a[..., 1], a[..., 2] = 70, 45, 0
        ys = (np.arange(H) / S) % 41
        a[(ys >= 40), :, 3] = int(.07 * 255)
        return Image.fromarray(a, "RGBA"), (0, 0)


class Dashed(Node):
    """border-left dashed divider; animate sy with origin top (origin=(w/2, 0))."""

    def __init__(self, left, top, height, width=6, color="rgba(60,35,5,.55)", **kw):
        kw.setdefault("shadow", None)
        kw.setdefault("origin", (width / 2, 0))
        super().__init__(left, top, width, height, **kw)
        self.color = color

    def render(self, v, t, S):
        W, H = max(1, int(round(self.w * S))), max(1, int(round(self.h * S)))
        r, g, b, a = parse_color(self.color)
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        dash = self.w * 2 * S
        y = 0.0
        while y < H:
            d.rectangle((0, int(y), W - 1, int(min(H, y + dash)) - 1), fill=(r, g, b, int(255 * a)))
            y += dash * 2
        return im, (0, 0)


class Label(Node):
    """Secondary readable text in the regular body font; title() retains its exact Anton styling."""

    def __init__(self, text, left, top, size=60, color="#FCEEDA", font=None, ls=0.0, shadow=None, **kw):
        self.text, self.size, self.color, self.font, self.ls = text, size, color, font or FONT_BODY, ls
        w = text_width(text, self.font, size, ls)
        super().__init__(left, top, w, size * 1.2, shadow=shadow, **kw)

    def render(self, v, t, S):
        f = get_font(self.font, self.size * S)
        im = Image.new("RGBA", (int(self.w * S) + 4, int(self.h * S) + 4), (0, 0, 0, 0))
        r, g, b, a = parse_color(self.color)
        draw_text_ls(ImageDraw.Draw(im), (0, 0), self.text, f, (r, g, b, int(255 * a)), self.ls * self.size * S)
        return im, (0, 0)


class Pill(Node):
    """#pillN: rounded lime callout with readable regular-weight body text and a soft shadow."""

    def __init__(self, text, left, top, width=230, size=46, stops=None, color="#1d2a05", **kw):
        kw.setdefault("shadow", [(0, 12, 12, "#000", .35)])
        h = size * 1.2 + 28
        super().__init__(left, top, width, h, **kw)
        self.text, self.size, self.color = text, size, color
        self.stops = stops or [(0, "#E6FF9E"), (1, "#9BE830")]

    def render(self, v, t, S):
        W, H = int(round(self.w * S)), int(round(self.h * S))
        im = lin_gradient((W, H), self.stops, 180)
        im.putalpha(rounded_mask((W, H), int(40 * S)))
        f = get_font(FONT_BODY, self.size * S)
        ls = .01 * self.size * S
        tw = f.getlength(self.text) + ls * (len(self.text) - 1)
        asc, desc = f.getmetrics()
        r, g, b, a = parse_color(self.color)
        draw_text_ls(ImageDraw.Draw(im), ((W - tw) / 2, (H - (asc + desc)) / 2), self.text, f, (r, g, b, 255), ls)
        return im, (0, 0)


class Pie(Node):
    """Time wedge (SVG circle with a 2r stroke and a dash offset): a pie from start_deg, clockwise.
    Props: sweep 0..1, alpha (colour alpha)."""
    BASE = dict(Node.BASE, sweep=0.0, alpha=-1.0)
    CONTENT = ("sweep", "alpha")

    def __init__(self, cx, cy, r, color, start_deg=-90, svg=None, **kw):
        s, dx, dy = svg_map(svg[:4], svg[4:]) if svg else (1.0, 0.0, 0.0)
        cx, cy, r = cx * s + dx, cy * s + dy, r * s
        super().__init__(cx - r, cy - r, 2 * r, 2 * r, shadow=None, **kw)
        self.color, self.start = color, start_deg
        self.base["alpha"] = parse_color(color)[3]

    def render(self, v, t, S):
        sw = v.get("sweep", 0.0)
        if sw <= 0.0005:
            return None, (0, 0)
        k = 3
        n = max(2, int(self.w * S))
        m = Image.new("L", (n * k, n * k), 0)
        ImageDraw.Draw(m).pieslice((0, 0, n * k - 1, n * k - 1), self.start, self.start + 360 * min(sw, 1.0), fill=255)
        m = m.reduce(k)
        r, g, b, a = parse_color(self.color)
        if v.get("alpha", -1) >= 0:
            a = v["alpha"]
        im = Image.new("RGBA", (n, n), (r, g, b, 0))
        im.putalpha(m.point(lambda q: int(q * a + .5)))
        return im, (0, 0)


class Line(Node):
    """A straight stroke (clock hand). `rot` rotates it around `pivot` (SVG svgOrigin)."""
    content_rot = True
    CONTENT = ("rot",)

    def __init__(self, x1, y1, x2, y2, width, color, pivot=None, svg=None, **kw):
        s, dx, dy = svg_map(svg[:4], svg[4:]) if svg else (1.0, 0.0, 0.0)
        self.p1 = (x1 * s + dx, y1 * s + dy)
        self.p2 = (x2 * s + dx, y2 * s + dy)
        self.piv = (pivot[0] * s + dx, pivot[1] * s + dy) if pivot else self.p1
        self.lw, self.color = width * s, color
        R = max(math.dist(self.piv, self.p1), math.dist(self.piv, self.p2)) + self.lw
        super().__init__(self.piv[0] - R, self.piv[1] - R, 2 * R, 2 * R, shadow=None, **kw)

    def render(self, v, t, S):
        a = math.radians(v.get("rot", 0.0))
        ca, sa = math.cos(a), math.sin(a)
        k = 3

        def rp(p):
            x, y = p[0] - self.piv[0], p[1] - self.piv[1]
            return ((self.piv[0] + ca * x - sa * y - self.left) * S * k, (self.piv[1] + sa * x + ca * y - self.top) * S * k)
        n = max(2, int(math.ceil(self.w * S)))
        m = Image.new("L", (n * k, n * k), 0)
        d = ImageDraw.Draw(m)
        q1, q2 = rp(self.p1), rp(self.p2)
        lw = max(1, int(round(self.lw * S * k)))
        d.line([q1, q2], fill=255, width=lw)
        for q in (q1, q2):
            d.ellipse((q[0] - lw / 2, q[1] - lw / 2, q[0] + lw / 2, q[1] + lw / 2), fill=255)
        m = m.reduce(k)
        r, g, b, al = parse_color(self.color)
        im = Image.new("RGBA", (n, n), (r, g, b, 0))
        im.putalpha(m)
        return im, (0, 0)


class Counter(Node):
    """Cream split-flap plate with a red double border, dark digit tiles that roll, and a red unit.
    tiles: '#' = rolling digit, any other character = a fixed tile (e.g. 'âˆ’##' for âˆ’60%).
    Each rolling tile i has props d<i> (strip position, digit = value % 10) and b<i> (roll blur)."""
    ROW = 120

    def __init__(self, left, top, tiles="##", unit="%", **kw):
        self.tiles, self.unit = tiles, unit
        self.nroll = tiles.count("#")
        uw = text_width(unit, FONT_TITLE, 100) + 6 if unit else 0
        w = 3 + 22 + len(tiles) * 86 + (len(tiles) - 1) * 10 + (10 + uw if unit else 0) + 22 + 3
        h = 3 + 16 + 120 + 16 + 3
        kw.setdefault("shadow", [(0, 18, 15, "#000", .45)])
        super().__init__(left, top, w, h, **kw)
        for i in range(self.nroll):
            self.base[f"d{i}"] = 0.0
            self.base[f"b{i}"] = 0.0
        self.CONTENT = ("blur", "gray", "bright") + tuple(f"d{i}" for i in range(self.nroll)) + tuple(f"b{i}" for i in range(self.nroll))
        self._plate = {}
        self._strip = {}

    def _plate_img(self, S):
        if S in self._plate:
            return self._plate[S]
        W, H = int(round(self.w * S)), int(round(self.h * S))
        k = 3
        im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        R = int(10 * S * k)
        d.rounded_rectangle((0, 0, W * k - 1, H * k - 1), R, fill=(0xF3, 0xE6, 0xCC, 255), outline=(0xC8, 0x20, 0x2F, 255),
                            width=max(1, int(3 * S * k)))
        o = int(9 * S * k)
        d.rounded_rectangle((o, o, W * k - 1 - o, H * k - 1 - o), max(1, R - o), outline=(0xC8, 0x20, 0x2F, 255),
                            width=max(1, int(2 * S * k)))
        d.line((int(4 * S * k), int(4 * S * k), W * k - int(4 * S * k), int(4 * S * k)), fill=(255, 255, 255, 150),
               width=max(1, int(2 * S * k)))
        im = im.reduce(k)
        if self.unit:
            f = get_font(FONT_TITLE, 100 * S)
            x = (3 + 22 + len(self.tiles) * 96 + 6) * S
            asc, desc = f.getmetrics()
            ImageDraw.Draw(im).text((x, (self.h * S - (asc + desc)) / 2 + 2 * S), self.unit, font=f, fill=(0xC8, 0x20, 0x2F, 255))
        self._plate[S] = im
        return im

    def _tile_bg(self, S):
        tw, th = int(round(86 * S)), int(round(120 * S))
        bg = lin_gradient((tw, th), [(0, "#3a2c20"), (1, "#211810")], 180)
        bg.putalpha(rounded_mask((tw, th), int(6 * S)))
        return bg

    def _strip_img(self, S, text=None):
        k = (S, text)
        if k in self._strip:
            return self._strip[k]
        tw, row = int(round(86 * S)), 120 * S
        f = get_font(FONT_TITLE, 96 * S)
        asc, desc = f.getmetrics()
        chars = [str(i % 10) for i in range(20)] if text is None else [text]
        im = Image.new("RGBA", (tw, int(round(row * len(chars)))), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, c in enumerate(chars):
            cw = f.getlength(c)
            d.text(((tw - cw) / 2, i * row + (row - (asc + desc)) / 2), c, font=f, fill=(0xF3, 0xE6, 0xCC, 255))
        self._strip[k] = im
        return im

    def render(self, v, t, S):
        im = self._plate_img(S).copy()
        tw, th = int(round(86 * S)), int(round(120 * S))
        bgt = self._tile_bg(S)
        ri = 0
        for i, ch in enumerate(self.tiles):
            x = int(round((3 + 22 + i * 96) * S))
            y = int(round(19 * S))
            tile = bgt.copy()
            if ch == "#":
                strip = self._strip_img(S)
                pos = v.get(f"d{ri}", 0.0) * 120 * S
                win = strip.transform((tw, th), Image.AFFINE, (1, 0, 0, 0, 1, pos), Image.BILINEAR)
                bl = v.get(f"b{ri}", 0.0)
                if bl > 0.2:
                    win = dir_blur(win, bl * 4 * S, "y")
                ri += 1
            else:
                win = self._strip_img(S, ch)
            tile.alpha_composite(win)
            ImageDraw.Draw(tile).rectangle((0, int(59 * S), tw, int(61 * S) - 1), fill=(0, 0, 0, 150))
            mask = rounded_mask((tw, th), int(6 * S))
            t2 = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); t2.paste(tile, (0, 0), mask)
            im.alpha_composite(t2, (x, y))
        return im, (0, 0)


def _wrap(text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if font.getlength(nxt) <= maxw or not cur:
            cur = nxt
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


class Card(Node):
    """Pinned cream evidence card: serif source line (red caps), bold headline, publisher line, red pin.
    Props pin_s (pin scale) and pin_o (pin opacity) animate the pin."""
    BASE = dict(Node.BASE, pin_s=1.0, pin_o=1.0)
    CONTENT = ("pin_s", "pin_o")

    def __init__(self, left, top, src, headline, by, width=620, pin_x=290, **kw):
        self.src_t, self.hl, self.by, self.pin_x = src.upper(), headline, by, pin_x
        fs = get_font(FONT_SERIF, 34)
        fb = get_font(FONT_SERIF, 28)
        self.hl_lines = _wrap(headline, fs, width - 68)
        self.by_lines = _wrap(by, fb, width - 68)
        h = 30 + 25 * 1.25 + 10 + len(self.hl_lines) * 34 * 1.2 + 12 + len(self.by_lines) * 28 * 1.25 + 28
        kw.setdefault("shadow", [(0, 24, 20, "#000", .5)])
        super().__init__(left, top, width, h, **kw)
        self._body = {}

    def _body_img(self, S):
        if S in self._body:
            return self._body[S]
        W, H = int(round(self.w * S)), int(round(self.h * S))
        im = Image.new("RGBA", (W, H), (0xF6, 0xEE, 0xDC, 255))
        im.putalpha(rounded_mask((W, H), max(1, int(4 * S))))
        d = ImageDraw.Draw(im)
        x = 34 * S
        y = 30 * S
        f1 = get_font(FONT_SERIF, 25 * S)
        draw_text_ls(d, (x, y), self.src_t, f1, (0x8a, 0x2b, 0x1e, 255), .03 * 25 * S)
        y += 25 * 1.25 * S + 10 * S
        f2 = get_font(FONT_SERIF, 34 * S)
        for ln in self.hl_lines:
            d.text((x, y), ln, font=f2, fill=(0x2a, 0x1d, 0x12, 255)); y += 34 * 1.2 * S
        y += 12 * S
        f3 = get_font(FONT_SERIF, 28 * S)
        for ln in self.by_lines:
            d.text((x, y), ln, font=f3, fill=(0x6b, 0x5a, 0x48, 255)); y += 28 * 1.25 * S
        self._body[S] = im
        return im

    def render(self, v, t, S):
        body = self._body_img(S)
        pad = int(40 * S)
        im = Image.new("RGBA", (body.width, body.height + pad), (0, 0, 0, 0))
        im.paste(body, (0, pad))
        po, ps = v.get("pin_o", 1.0), v.get("pin_s", 1.0)
        if po > 0.01 and ps > 0.01:
            n = max(2, int(44 * S * ps))
            pin = radial_img((n, n), [(0, "#ff8a8a"), (0.55, "#d0182b"), (1, "#7a0613")], (.35, .35), radius=n * 0.75)
            m = Image.new("L", (n * 3, n * 3), 0); ImageDraw.Draw(m).ellipse((0, 0, n * 3 - 1, n * 3 - 1), fill=255)
            pin.putalpha(m.reduce(3))
            pin, p = shadow_layers(pin, [(0, 8, 5, "#000", .45)], S)
            pin = mul_alpha(pin, po)
            cx, cy = (self.pin_x + 22) * S, pad + 0 * S
            paste_rgba(im, pin, int(cx - pin.width / 2), int(cy - pin.height / 2))
        return im, (0, pad)


# ============================================================================ scenes
class Cam(Animatable):
    BASE = dict(scale=1.0, x=0.0, y=0.0)


class Scene(Animatable, Container):
    """One set: a plate (background) + layers, inside a camera. Hidden until show()."""
    BASE = dict(opacity=0.0, x=0.0, y=0.0, blur=0.0, mblur=0.0, vblur=0.0)

    def __init__(self, reel, plate=None, size=None, ruled=False, name=None, notebook=False):
        super().__init__()
        self.reel, self.name = reel, name
        self.nodes = []
        self.plate_path = asset(plate) if plate else None
        plate_name = os.path.basename(self.plate_path or "").lower()
        # Binder details belong to a visible notebook or paper surface only.
        self.notebook = bool(notebook or ruled or any(k in plate_name for k in ("paper", "notebook", "journal")))
        if size is None and self.plate_path:
            with Image.open(self.plate_path) as im:
                ratio = (im.width / im.height) / (W0 / H0)
                # a bigger plate that is NOT 9:16 is an overscan plate for camera travel (its own size);
                # a 9:16 plate of any size is simply cover-resized to the frame
                over = im.width >= W0 and im.height >= H0 and abs(ratio - 1) > 0.02
                size = (round(im.width * H0 / im.height), H0) if over and im.height < H0 else (im.size if over else (W0, H0))
        self.W, self.H = size or (W0, H0)
        self.cam = Cam(ox=self.W / 2 if self.W != W0 else 540.0, oy=self.H / 2 if self.H != H0 else 960.0)
        self.shk = Cam()
        self._plate = {}
        if ruled:
            self.ruled()

    def plate_img(self, S):
        if S not in self._plate:
            W, H = int(round(self.W * S)), int(round(self.H * S))
            if self.plate_path:
                self._plate[S] = cover(Image.open(self.plate_path).convert("RGB"), W, H)
            else:
                self._plate[S] = Image.new("RGB", (W, H), BG)
        return self._plate[S]

    def render_into(self, frame, t, S):
        op = self.val("opacity", t)
        if op <= 0.002:
            return
        canvas = self.plate_img(S).copy()
        for n in self.nodes:
            n.draw_on(canvas, t, S)
        c = self.cam
        s = c.val("scale", t)
        ox, oy = c.val("ox", t), c.val("oy", t)
        bx = s * self.shk.val("x", t) + ox * (1 - s) + c.val("x", t) + self.val("x", t)
        by = s * self.shk.val("y", t) + oy * (1 - s) + c.val("y", t) + self.val("y", t)
        FW, FH = frame.size
        bxp, byp = bx * S, by * S
        if abs(s - 1) < 1e-5:
            out, off = canvas, (int(round(bxp)), int(round(byp)))
            rect = (off[0], off[1], off[0] + canvas.width, off[1] + canvas.height)
            if (bxp - off[0]) ** 2 + (byp - off[1]) ** 2 > 0.01:     # keep sub-pixel camera motion smooth
                out = canvas.transform((FW, FH), Image.AFFINE, (1, 0, -bxp, 0, 1, -byp), self.reel.resample)
                off, rect = (0, 0), (bxp, byp, bxp + canvas.width, byp + canvas.height)
        else:
            out = canvas.transform((FW, FH), Image.AFFINE, (1 / s, 0, -bxp / s, 0, 1 / s, -byp / s), self.reel.resample)
            off, rect = (0, 0), (bxp, byp, bxp + s * canvas.width, byp + s * canvas.height)
        if off != (0, 0) or out.size != (FW, FH):
            full = Image.new("RGB", (FW, FH), BG)
            full.paste(out, off)
            out = full
        bl, mb, vb = self.val("blur", t), self.val("mblur", t), self.val("vblur", t)
        if bl > 0.2:
            out = gblur(out, bl * S)
        if mb > 0.5:
            out = dir_blur(out, mb * 2.5 * S, "x")
        if vb > 0.5:
            out = dir_blur(out, vb * 2.5 * S, "y")
        x0, y0 = max(0, int(math.floor(rect[0] + .5))), max(0, int(math.floor(rect[1] + .5)))
        x1, y1 = min(FW, int(math.floor(rect[2] + .5))), min(FH, int(math.floor(rect[3] + .5)))
        if x1 <= x0 or y1 <= y0:
            return
        if op >= 0.998 and (x0, y0, x1, y1) == (0, 0, FW, FH):
            frame.paste(out)
            return
        mask = Image.new("L", (FW, FH), 0)
        ImageDraw.Draw(mask).rectangle((x0, y0, x1 - 1, y1 - 1), fill=int(255 * min(op, 1.0) + .5))
        frame.paste(out, (0, 0), mask)


class Layer(Animatable, Container):
    """A camera-less layer above all scenes (the traveller layer: objects that carry across cuts)."""
    BASE = dict(opacity=1.0)

    def __init__(self, reel):
        super().__init__()
        self.reel, self.nodes, self.W, self.H = reel, [], W0, H0

    def render_into(self, frame, t, S):
        for n in self.nodes:
            n.draw_on(frame, t, S)


# ============================================================================ titles
TITLE_COLORS = {   # Line 2 gradient (top, bottom) and its glow (rgb, alpha)
    "pink": ("#FE949F", "#FD6272", (253, 98, 114), .55),
    "peach": ("#FEAC70", "#FD7B2F", (253, 123, 47), .5),
    "gold": ("#FDDE99", "#FCBE51", (252, 190, 81), .5),
    "cyan": ("#D4F9F9", "#71FAFD", (113, 250, 253), .45),
    "violet": ("#D9C8FF", "#8E6BFF", (142, 107, 255), .5),
    "lime": ("#E6FF9E", "#9BE830", (155, 232, 48), .45),
}
TITLE_X, TITLE_TOP = 97, 272
L1_SIZE, L1_LS = 92, 0.015
L2_SIZE, L2_LS, L2_MIN = 140, 0.03, 110
TITLE_MAX_W = 862            # about 80% of the frame (calibrated on the approved V4 titles)


def fit_title(l1, l2, size2=None):
    """-> (l2_size, ok1, ok2, w1, w2). Line 2 shrinks in 2 px steps down to 110 px; Line 1 never shrinks."""
    w1 = text_width(l1, FONT_TITLE, L1_SIZE, L1_LS)
    s = size2 or L2_SIZE
    while size2 is None and s > L2_MIN and text_width(l2, FONT_TITLE, s, L2_LS) > TITLE_MAX_W:
        s -= 2
    w2 = text_width(l2, FONT_TITLE, s, L2_LS)
    return s, w1 <= TITLE_MAX_W, w2 <= TITLE_MAX_W, w1, w2


def _css_baseline(top, size, lh, path=FONT_TITLE):
    f = get_font(path, 100)
    asc, desc = f.getmetrics()
    asc, desc = asc / 100, desc / 100
    return top + ((lh - (asc + desc)) / 2 + asc) * size


class Title(Animatable):
    """Two-line title, top-left: Line 1 92 px warm cream, Line 2 140 px gradient + same-hue glow, rising
    out of a mask (blurred -> sharp) on the stressed word."""
    BASE = dict(opacity=0.0, l1o=1.0, l1y=0.0, l2yp=0.0, l2o=1.0, l2b=0.0)

    def __init__(self, l1, l2, color="gold", size2=None):
        super().__init__()
        if color not in TITLE_COLORS:
            raise ValueError(f"title colour must be one of {list(TITLE_COLORS)}")
        self.l1, self.l2, self.color = l1, l2, color
        self.size2, ok1, ok2, w1, w2 = fit_title(l1, l2, size2)
        self.fit_ok = ok1 and ok2
        if not ok1:
            print(f"  ! TITLE LINE 1 TOO LONG ({w1:.0f}px > {TITLE_MAX_W}px): {l1!r}  -> reword it (2-4 words)")
        if not ok2:
            print(f"  ! TITLE LINE 2 TOO LONG even at {self.size2}px ({w2:.0f}px): {l2!r}  -> reword it")
        self._c = {}

    def _parts(self, S):
        if S in self._c:
            return self._c[S]
        Y0 = 150                                  # local strip covers y 150 .. 680 (design)
        Wd, Hd = W0, 530
        Wp, Hp = int(Wd * S), int(Hd * S)
        # ---- Line 1 with its text-shadows (glow + dark), drawn bottom-up like CSS
        f1 = get_font(FONT_TITLE, L1_SIZE * S)
        asc1 = f1.getmetrics()[0]
        base1 = _css_baseline(TITLE_TOP, L1_SIZE, .95)
        m1 = Image.new("L", (Wp, Hp), 0)
        draw_text_ls(ImageDraw.Draw(m1), (TITLE_X * S, (base1 - Y0) * S - asc1), self.l1, f1, 255, L1_LS * L1_SIZE * S)
        l1 = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
        for dx, dy, std, col, a in [(0, 2, 3, (0, 0, 0), .45), (0, 0, 9, (255, 214, 160), .55)]:
            sh = Image.new("L", (Wp, Hp), 0); sh.paste(m1, (int(dx * S), int(dy * S)))
            sh = gblur(sh, std * S).point(lambda v, a=a: int(v * a + .5))
            lay = Image.new("RGBA", (Wp, Hp), col + (0,)); lay.putalpha(sh)
            l1 = Image.alpha_composite(l1, lay)
        txt = Image.new("RGBA", (Wp, Hp), (0xFC, 0xEE, 0xDA, 0)); txt.putalpha(m1)
        l1 = Image.alpha_composite(l1, txt)
        # ---- Line 2 glyphs filled with the vertical gradient (over the .l2 line box)
        s2 = self.size2
        mask_top = TITLE_TOP + .95 * L1_SIZE
        l2_top = mask_top + 4
        lh2 = .98 * s2
        mask_bot = l2_top + lh2 + 10
        f2 = get_font(FONT_TITLE, s2 * S)
        asc2 = f2.getmetrics()[0]
        base2 = _css_baseline(l2_top, s2, .98)
        m2 = Image.new("L", (Wp, Hp), 0)
        draw_text_ls(ImageDraw.Draw(m2), (TITLE_X * S, (base2 - Y0) * S - asc2), self.l2, f2, 255, L2_LS * s2 * S)
        c_top, c_bot, glow, ga = TITLE_COLORS[self.color]
        gh = int(round(lh2 * S))
        grad = lin_gradient((Wp, gh), [(0, c_top), (.12, c_top), (.88, c_bot), (1, c_bot)], 180)
        g2 = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0)); g2.paste(grad, (0, int(round((l2_top - Y0) * S))))
        g2.putalpha(m2)
        bb = m2.getbbox() or (0, 0, 1, 1)
        res = dict(Y0=Y0, l1=l1, g2=g2, bb=bb, mask=(int((mask_top - Y0) * S), int((mask_bot - Y0) * S)),
                   lh2=lh2, glow=glow, ga=ga, rest=None)
        self._c[S] = res
        return res

    def _l2_layer(self, P, S, yp, o, b):
        Wp, Hp = P["g2"].size
        im = P["g2"]
        dy = yp / 100 * P["lh2"] * S
        if abs(dy) > 0.05 or b > 0.1 or o < 0.999:
            x0, y0, x1, y1 = P["bb"]
            pad = int(3 * b * S) + 2
            crop = im.crop((max(0, x0 - pad), max(0, y0 - pad), min(Wp, x1 + pad), min(Hp, y1 + pad)))
            if b > 0.1:
                crop = gblur(crop, b * S)
            if o < 0.999:
                crop = mul_alpha(crop, o)
            im = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
            paste_rgba(im, crop, max(0, x0 - pad), int(round(max(0, y0 - pad) + dy)))
        mt, mb = P["mask"]                         # overflow: hidden on the mask box
        clip = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
        clip.paste(im.crop((0, mt, Wp, mb)), (0, mt))
        # filter on the glow wrapper: drop-shadow(0 3 5 .55 black) then drop-shadow(0 0 18 hue)
        a = clip.getchannel("A")
        sh = Image.new("L", (Wp, Hp), 0); sh.paste(a, (0, int(3 * S)))
        sh = gblur(sh, 2.5 * S).point(lambda v: int(v * .55 + .5))
        dark = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0)); dark.putalpha(sh)
        stage = Image.alpha_composite(dark, clip)
        gl = gblur(stage.getchannel("A"), 9 * S).point(lambda v, k=P["ga"]: int(min(255, v * k * 1.15) + .5))
        glow = Image.new("RGBA", (Wp, Hp), P["glow"] + (0,)); glow.putalpha(gl)
        return Image.alpha_composite(glow, stage)

    def draw_on(self, frame, t, S):
        op = self.val("opacity", t)
        if op <= 0.002:
            return
        P = self._parts(S)
        l1o, l1y = self.val("l1o", t), self.val("l1y", t)
        yp, o2, b2 = self.val("l2yp", t), self.val("l2o", t), self.val("l2b", t)
        at_rest = abs(l1o - 1) < 1e-3 and abs(l1y) < 0.05 and abs(yp) < 0.05 and abs(o2 - 1) < 1e-3 and b2 < 0.05
        if at_rest and P["rest"] is not None:
            img = P["rest"]
        else:
            img = self._l2_layer(P, S, yp, o2, b2) if o2 > 0.002 else Image.new("RGBA", P["g2"].size, (0, 0, 0, 0))
            if l1o > 0.002:
                l1 = P["l1"] if l1o >= 0.999 else mul_alpha(P["l1"], l1o)
                if abs(l1y) > 0.05:
                    tmp = Image.new("RGBA", img.size, (0, 0, 0, 0)); paste_rgba(tmp, l1, 0, int(round(l1y * S))); l1 = tmp
                img = Image.alpha_composite(l1, img)
            if at_rest:
                P["rest"] = img
        if op < 0.998:
            img = mul_alpha(img, op)
        frame.paste(img, (0, int(P["Y0"] * S)), img)


# ============================================================================ notebook overlay
class Overlay:
    """Pre-rendered once: top vignette (#vig), fold crease at x = 62.5 %, 7 punched holes at x = 4 %, 7 % grain."""

    def __init__(self, S, grain=True):
        W, H = int(round(W0 * S)), int(round(H0 * S))
        # #vig: linear top darkening over a radial edge vignette
        y = (np.arange(H, dtype=np.float32) + .5) / H
        la = np.interp(y, [0, .18, .34, 1], [.78, .55, 0, 0])
        lin = np.zeros((H, W, 4), np.float32)
        lin[..., 0], lin[..., 1], lin[..., 2] = 20, 10, 0
        lin[..., 3] = la[:, None]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        rx, ry = 540 * math.sqrt(2) * S, 1056 * math.sqrt(2) * S
        d = np.sqrt(((xx + .5 - 540 * S) / rx) ** 2 + ((yy + .5 - .55 * H0 * S) / ry) ** 2)
        ra = np.interp(d, [0, .58, 1, 10], [0, 0, .42, .42])
        a = lin[..., 3] + ra * (1 - lin[..., 3])
        rgb = (lin[..., :3] * lin[..., 3:4] + 0 * ra[..., None] * (1 - lin[..., 3:4])) / np.maximum(a[..., None], 1e-6)
        self.vig = Image.fromarray(np.concatenate([rgb, a[..., None] * 255], -1).clip(0, 255).astype(np.uint8), "RGBA")
        # crease + holes
        ov = np.zeros((H, W, 4), np.float32)
        xs = (np.arange(W, dtype=np.float32) + .5) / S - 660
        pos = [0, 4, 11, 15, 17, 20, 25, 28]
        cr = np.interp(xs, pos, [0, 0, 0, 0, 255, 255, 255, 255])
        ca = np.interp(xs, pos, [0, .16, .16, 0, 0, .14, .14, 0])
        ca[(xs < 0) | (xs > 28)] = 0
        ov[..., 0] = cr[None, :]; ov[..., 1] = cr[None, :]; ov[..., 2] = cr[None, :]
        ov[..., 3] = (ca * 255)[None, :]
        over = Image.fromarray(ov.astype(np.uint8), "RGBA")
        k = 4
        for top in (288, 508, 728, 948, 1168, 1388, 1608):
            n = int(round(24 * S))
            pad = int(6 * S) + 2
            hole = Image.new("RGBA", (n + 2 * pad, n + 2 * pad), (0, 0, 0, 0))
            m = Image.new("L", (n * k, n * k), 0); ImageDraw.Draw(m).ellipse((0, 0, n * k - 1, n * k - 1), fill=255)
            m = m.reduce(k)
            hl = Image.new("RGBA", hole.size, (255, 255, 255, 0))           # 0 1 0 rgba(255,255,255,.2)
            hm = Image.new("L", hole.size, 0); hm.paste(m, (pad, pad + max(1, int(S))))
            hl.putalpha(hm.point(lambda v: int(v * .2)))
            hole = Image.alpha_composite(hole, hl)
            body = Image.new("RGBA", (n, n), (20, 12, 6, 0)); body.putalpha(m.point(lambda v: int(v * .78)))
            inner = Image.new("L", (n, n), 0)                                # inset 0 3 4 rgba(0,0,0,.7)
            ring = Image.new("L", (n + 8, n + 8), 255)
            ring.paste(Image.new("L", (n, n), 0), (4, 4), m)
            ring = gblur(ring, 2 * S).crop((4, 4 - int(3 * S), 4 + n, 4 - int(3 * S) + n))
            inner = Image.fromarray((np.asarray(ring, np.float32) * np.asarray(m, np.float32) / 255 * .7).astype(np.uint8))
            shade = Image.new("RGBA", (n, n), (0, 0, 0, 0)); shade.putalpha(inner)
            body = Image.alpha_composite(body, shade)
            hole.alpha_composite(body, (pad, pad))
            over.alpha_composite(hole, (int(31 * S) - pad, int(top * S) - pad))
        self.over = over
        self.grain = None
        if grain:
            g = Image.open(asset(os.path.join(ASSETS, "textures", "grain.png"))).convert("L")
            if g.size != (W, H):
                g = g.resize((W, H), Image.BILINEAR)
            ga = np.asarray(g, np.float32) / 255
            self.grain = np.round(0.07 * (2 * ga - 1) * 256).astype(np.int16)[..., None]   # overlay blend at 7 %

    def apply_vig(self, frame):
        frame.paste(self.vig, (0, 0), self.vig)

    def apply_top(self, frame, notebook=False):
        if notebook:
            frame.paste(self.over, (0, 0), self.over)
        if self.grain is None:
            return frame
        a = np.asarray(frame)
        m = np.minimum(a, 255 - a).astype(np.int16)
        out = a.astype(np.int16) + ((m * self.grain) >> 8)
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


# ============================================================================ writers
class FFmpegWriter:
    def __init__(self, path, W, H, fps, crf=18, preset="medium"):
        ff = mm_env.find_ffmpeg()
        enc = "libx264" if mm_env.ffmpeg_has_encoder(ff, "libx264") else (
            "libopenh264" if mm_env.ffmpeg_has_encoder(ff, "libopenh264") else "mpeg4")
        args = [ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                "-i", "-", "-c:v", enc]
        if enc == "libx264":
            args += ["-preset", preset, "-crf", str(crf), "-g", str(fps * 2)]
        elif enc == "mpeg4":
            args += ["-q:v", "3"]
        args += ["-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE)

    def write(self, frame):
        self.p.stdin.write(frame.tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("ffmpeg failed while encoding")


class PyAVWriter:
    def __init__(self, path, W, H, fps, crf=18, preset="medium", audio=None, sr=48000):
        import av
        from fractions import Fraction
        self.av = av
        self.c = av.open(path, "w")
        codec = "libx264"
        try:
            self.vs = self.c.add_stream(codec, rate=fps)
        except Exception:
            codec = "h264"
            self.vs = self.c.add_stream(codec, rate=fps)
        self.vs.width, self.vs.height, self.vs.pix_fmt = W, H, "yuv420p"
        if codec == "libx264":
            self.vs.options = {"crf": str(crf), "preset": preset}
        self.audio, self.sr = audio, sr
        self.as_ = None
        if audio is not None:
            self.as_ = self.c.add_stream("aac", rate=sr)
            try:
                self.as_.layout = "stereo"
            except Exception:
                pass

    def write(self, frame):
        vf = self.av.VideoFrame.from_ndarray(np.asarray(frame), format="rgb24")
        for p in self.vs.encode(vf):
            self.c.mux(p)

    def close(self):
        for p in self.vs.encode():
            self.c.mux(p)
        if self.as_ is not None:
            x = np.ascontiguousarray(self.audio.T.astype(np.float32))
            n = 1024
            for i in range(0, x.shape[1], n):
                af = self.av.AudioFrame.from_ndarray(np.ascontiguousarray(x[:, i:i + n]), format="fltp", layout="stereo")
                af.sample_rate = self.sr
                for p in self.as_.encode(af):
                    self.c.mux(p)
            for p in self.as_.encode():
                self.c.mux(p)
        self.c.close()


class CV2Writer:
    def __init__(self, path, W, H, fps):
        import cv2
        self.cv2 = cv2
        self.w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
        if not self.w.isOpened():
            raise RuntimeError("cv2.VideoWriter could not open " + path)

    def write(self, frame):
        self.w.write(np.asarray(frame)[..., ::-1].copy())

    def close(self):
        self.w.release()


class AVIWriter:
    """Pure-Python Motion-JPEG AVI (+ 16-bit PCM audio). Works with no video library at all."""

    def __init__(self, path, W, H, fps, quality=80, audio=None, sr=48000):
        self.path, self.W, self.H, self.fps, self.q = path, W, H, fps, quality
        self.frames = []
        self.f = open(path + ".movi.tmp", "wb")
        self.audio, self.sr = audio, sr

    def write(self, frame):
        b = io.BytesIO()
        frame.save(b, "JPEG", quality=self.q)
        d = b.getvalue()
        if len(d) % 2:
            d += b"\0"
        self.frames.append(len(d))
        self.f.write(d)

    def close(self):
        """Stream the file to disk: headers with final sizes, then audio/video chunks copied from the temp file
        (memory stays small even for long reels), then the idx1 index."""
        self.f.close()
        W, H, fps, nf = self.W, self.H, self.fps, len(self.frames)
        aud = None
        if self.audio is not None:
            aud = (np.clip(self.audio, -1, 1) * 32767).astype("<i2").tobytes()
        maxf = max(self.frames) if self.frames else 0

        def chunk(tag, data):
            return tag + struct.pack("<I", len(data)) + data + (b"\0" if len(data) % 2 else b"")

        def lst(tag, data):
            return b"LIST" + struct.pack("<I", len(data) + 4) + tag + data
        nstreams = 2 if aud else 1
        avih = struct.pack("<IIIIIIIIIIIIII", int(1e6 / fps), maxf * fps, 0, 0x10 | 0x100, nf, 0, nstreams,
                           maxf, W, H, 0, 0, 0, 0)
        strh_v = b"vids" + b"MJPG" + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, fps, 0, nf, maxf, 0xFFFFFFFF, 0,
                                                 0, 0, W, H)
        strf_v = struct.pack("<IiiHHIIiiII", 40, W, H, 1, 24, struct.unpack("<I", b"MJPG")[0], W * H * 3, 0, 0, 0, 0)
        hdrl = chunk(b"avih", avih) + lst(b"strl", chunk(b"strh", strh_v) + chunk(b"strf", strf_v))
        ba = 4
        if aud:
            strh_a = b"auds" + b"\0\0\0\0" + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, self.sr, 0,
                                                         len(aud) // ba, self.sr * ba, 0xFFFFFFFF, ba, 0, 0, 0, 0)
            strf_a = struct.pack("<HHIIHH", 1, 2, self.sr, self.sr * ba, ba, 16)
            hdrl += lst(b"strl", chunk(b"strh", strh_a) + chunk(b"strf", strf_a))
        hdrl = lst(b"hdrl", hdrl)
        # plan the movi list: one video frame's worth of audio before each frame
        per = (int(self.sr / fps) * ba) if aud else 0
        plan, apos = [], 0
        for n in self.frames:
            if aud and apos < len(aud):
                k = min(per, len(aud) - apos); plan.append((b"01wb", apos, k)); apos += k
            plan.append((b"00dc", None, n))
        if aud and apos < len(aud):
            plan.append((b"01wb", apos, len(aud) - apos))
        movi_size = 4 + sum(8 + k + (k % 2) for _, _, k in plan)
        idx1_size = 16 * len(plan)
        riff_size = 4 + len(hdrl) + 8 + movi_size + 8 + idx1_size
        src = open(self.path + ".movi.tmp", "rb")
        with open(self.path, "wb") as f:
            f.write(b"RIFF" + struct.pack("<I", riff_size) + b"AVI " + hdrl)
            f.write(b"LIST" + struct.pack("<I", movi_size) + b"movi")
            idx, off = [], 4
            for tag, a, k in plan:
                d = aud[a:a + k] if tag == b"01wb" else src.read(k)
                f.write(tag + struct.pack("<I", k) + d + (b"\0" if k % 2 else b""))
                idx.append(tag + struct.pack("<III", 0x10, off, k))
                off += 8 + k + (k % 2)
            f.write(b"idx1" + struct.pack("<I", idx1_size) + b"".join(idx))
        src.close()
        os.remove(self.path + ".movi.tmp")


# ============================================================================ the reel
class Reel:
    """A 1080x1920 reel. Build scenes/titles/sound, then R.run() (parses the command line)."""

    def __init__(self, duration, fps=30, name=None, seed=7):
        global _R
        _R = self
        import inspect
        caller = inspect.stack()[1].filename
        if caller and os.path.exists(caller):
            _REEL_DIRS.append(os.path.dirname(os.path.abspath(caller)))
        self.dur, self.fps = float(duration), int(fps)
        self.name = name or os.path.basename(_reel_dir())
        self.tl = Timeline()
        self.scenes, self.titles = [], []
        self.trav = Layer(self)
        self.voice_path, self.voice_start, self.voice_gain = None, 0.0, 1.0
        self.cues = []
        self.music_cfg = None
        self.resample = Image.BILINEAR
        self.beats = []
        rnd.s = seed

    # ---- building
    def scene(self, plate=None, size=None, ruled=False, name=None, notebook=False):
        sc = Scene(self, plate, size, ruled, name or f"S{len(self.scenes) + 1}", notebook)
        self.scenes.append(sc)
        return sc

    def traveller(self):
        return self.trav

    def title(self, l1, l2, color, t_in, t_l2, t_out=None, instant=False, size2=None):
        T = Title(l1, l2, color, size2)
        self.titles.append(T)
        tl = self.tl
        tl.set(T, t_in, opacity=1)
        if not instant:
            tl.from_(T, t_in, 0.2, "power2.out", l1o=0, l1y=8)
        tl.fromTo(T, t_l2, dict(l2yp=140, l2o=0, l2b=8), 0.16, "power3.out", l2yp=0, l2o=1, l2b=0)
        if t_out:
            tl.to(T, t_out, 0.12, "power1.out", opacity=0)
            self.beats.append(t_out)
        return T

    def voice(self, path, start=0.0, gain=1.0):
        self.voice_path, self.voice_start, self.voice_gain = asset(path), start, gain

    def sfx(self, name, t, vol=0.4, dur=None, media_start=0.0):
        """A sound effect at time t. name: whoosh pop thud click tick paper ding_soft riser (or a file path)."""
        self.cues.append(dict(name=name, t=t, vol=vol, dur=dur, ms=media_start))

    def music(self, dark=None, calm=None, switch=None, calm_start=0.0, dark_vol=0.12, calm_vol=0.10, procedural=False):
        """Music bed: dark track until `switch` (the first fix line), calm track after; ducked under the voice.
        procedural=True makes a quiet code-made bed when the user has no music."""
        self.music_cfg = dict(dark=dark and asset(dark), calm=calm and asset(calm), switch=switch, calm_start=calm_start,
                              dark_vol=dark_vol, calm_vol=calm_vol, procedural=procedural)

    def run(self, argv=None):
        return run(self, argv)

    # ---- rendering
    def frame(self, t, S, ov):
        fr = Image.new("RGB", (int(round(W0 * S)), int(round(H0 * S))), BG)
        for sc in self.scenes:
            sc.render_into(fr, t, S)
        self.trav.render_into(fr, t, S)
        ov.apply_vig(fr)
        for T in self.titles:
            T.draw_on(fr, t, S)
        notebook = any(sc.notebook and sc.val("opacity", t) > 0.01 for sc in self.scenes)
        return ov.apply_top(fr, notebook=notebook)

    def nframes(self):
        return int(round(self.dur * self.fps))

    def beat_ends(self):
        """Times worth a still: end of every title phrase and every scene change, minus a hair."""
        ts = set(round(b - 0.06, 2) for b in self.beats if b and b > 0.1)
        for sc in self.scenes:
            offs = [tw.t0 for tw in sc.tweens.get("opacity", []) if tw.to == 0 and tw.t0 > 0.1]
            for off in offs:
                # the settled picture: just before the exit move (whip / tilt) starts, else just before it hides
                exits = [tw.t0 for k in ("x", "y") for tw in sc.tweens.get(k, [])
                         if tw.frm is None and off - 0.8 <= tw.t0 <= off]
                ts.add(round((min(exits) if exits else off) - 0.06, 2))
        ts.add(round(self.dur - 0.05, 2))
        out = []
        for t in sorted(t for t in ts if 0 < t < self.dur):     # one still per moment (merge times < 0.15 s apart)
            if out and t - out[-1] < 0.15:
                out[-1] = t
            else:
                out.append(t)
        return out

    def check(self):
        ok = True
        print(f"Reel '{self.name}': {self.dur:.2f}s @ {self.fps} fps, {len(self.scenes)} scenes, {len(self.titles)} titles, "
              f"{len(self.cues)} SFX cues")
        for T in self.titles:
            print(f"  title {T.l1!r:28} | {T.l2!r:22} L2 {T.size2}px {'ok' if T.fit_ok else 'TOO LONG'}")
            ok &= T.fit_ok
        # longest stretch with no tween start anywhere (a picture change)
        starts = sorted({tw.t0 for sc in self.scenes for n in [sc, sc.cam] + _all_nodes(sc)
                         for lst in n.tweens.values() for tw in lst})
        starts = [s for s in starts if 0 <= s <= self.dur] + [self.dur]
        gaps = [(b - a, a) for a, b in zip([0.0] + starts, starts)]
        g, at = max(gaps)
        print(f"  longest time with no new move: {g:.2f}s at {at:.2f}s  ({'ok' if g <= 2.0 else 'TOO LONG: add a move (rule: <= 2 s)'})")
        ok &= g <= 2.0
        if self.voice_path:
            print(f"  voice-over: {self.voice_path}")
        return ok


def _all_nodes(c):
    out = []
    for n in getattr(c, "nodes", []):
        out.append(n)
        out.extend(_all_nodes(n))
    return out


# ============================================================================ rendering drivers
_OV = {}


def overlay_for(S):
    if S not in _OV:
        _OV[S] = Overlay(S)
    return _OV[S]


def _render_range(R, S, a, b, sink, ov=None, progress=True):
    ov = ov or overlay_for(S)
    t0 = time.time()
    for i in range(a, b):
        fr = R.frame(i / R.fps, S, ov)
        sink(i, fr)
        if progress and (i - a) % 30 == 29:
            el = time.time() - t0
            print(f"    frame {i + 1}/{R.nframes()}  ({(i - a + 1) / el:.1f} fps)", flush=True)


def _part_worker(args):
    S, a, b, path, mode, crf, preset = args
    R = _R                      # inherited by fork (tweens hold lambdas, so the reel is never pickled)
    tmp = path + ".tmp"
    if mode == "ffmpeg":
        W, H = int(round(W0 * S)), int(round(H0 * S))
        w = FFmpegWriter(tmp + ".mp4", W, H, R.fps, crf, preset)
        _render_range(R, S, a, b, lambda i, fr: w.write(fr), progress=False)
        w.close()
        os.replace(tmp + ".mp4", path)
    else:
        os.makedirs(tmp, exist_ok=True)
        _render_range(R, S, a, b, lambda i, fr: fr.save(os.path.join(tmp, f"{i:06d}.jpg"), quality=94), progress=False)
        os.replace(tmp, path)
    return path


def render(R, out, S=1.0, jobs=1, budget=None, part_len=3.0, crf=18, preset="medium", keep_parts=False):
    """Render to `out` (.mp4). Work is split into parts of `part_len` seconds so a session that gets cut off
    (long renders) can resume: run the same command again and finished parts are skipped."""
    import mm_audio
    global _R
    _R = R
    t_start = time.time()
    enc = mm_env.pick_encoder()
    W, H = int(round(W0 * S)), int(round(H0 * S))
    W -= W % 2; H -= H % 2
    if (W, H) != (int(round(W0 * S)), int(round(H0 * S))):
        raise ValueError("scale must give even width/height")
    N = R.nframes()
    pf = max(1, int(round(part_len * R.fps)))
    ranges = [(a, min(N, a + pf)) for a in range(0, N, pf)]
    pdir = os.path.join(os.path.dirname(os.path.abspath(out)), f".parts_{os.path.splitext(os.path.basename(out))[0]}_{W}x{H}")
    os.makedirs(pdir, exist_ok=True)
    stamp = os.path.join(pdir, "STAMP")
    sig = f"{R.dur}|{R.fps}|{N}|{pf}|{enc}"
    if os.path.exists(stamp) and open(stamp).read() != sig:
        shutil.rmtree(pdir); os.makedirs(pdir)
    open(stamp, "w").write(sig)
    mode = "ffmpeg" if enc == "ffmpeg" else "jpg"
    ext = ".mp4" if mode == "ffmpeg" else ""
    todo = [(i, a, b, os.path.join(pdir, f"part_{i:04d}{ext}")) for i, (a, b) in enumerate(ranges)]
    todo = [x for x in todo if not os.path.exists(x[3])]
    print(f"Render {R.name}: {W}x{H} @ {R.fps} fps, {N} frames, encoder={enc}, {len(ranges)} parts "
          f"({len(ranges) - len(todo)} already done), jobs={jobs}")
    if todo:
        pooled = False
        if jobs > 1 and budget is None and hasattr(os, "fork"):
            try:
                import multiprocessing as mp
                ctx = mp.get_context("fork")
                with ctx.Pool(jobs) as pool:
                    for k, p in enumerate(pool.imap_unordered(_part_worker, [(S, a, b, path, mode, crf, preset)
                                                                             for i, a, b, path in todo])):
                        print(f"    part {k + 1}/{len(todo)} done ({time.time() - t_start:.0f}s)", flush=True)
                pooled = True
            except Exception as e:  # noqa: BLE001  (locked-down sandboxes: no semaphores / no fork)
                print(f"  parallel render not possible here ({type(e).__name__}); rendering parts one by one")
                todo = [x for x in todo if not os.path.exists(x[3])]
        if not pooled:
            for k, (i, a, b, path) in enumerate(todo):
                if budget is not None and k > 0:
                    per = (time.time() - t_start) / k
                    if time.time() - t_start + per > budget:
                        left = len(todo) - k
                        print(f"PARTIAL: {len(ranges) - left}/{len(ranges)} parts done in {time.time() - t_start:.0f}s. "
                              f"Run the SAME command again to continue (finished parts are kept).")
                        return None
                _part_worker((S, a, b, path, mode, crf, preset))
                print(f"    part {i + 1}/{len(ranges)} done ({time.time() - t_start:.0f}s)", flush=True)
    # ---- audio
    print("  mixing audio ...")
    audio = mm_audio.build_mix(R)
    wav = os.path.splitext(out)[0] + "_mix.wav"
    mm_audio.write_wav(wav, audio, mm_audio.SR)
    # ---- assemble
    parts = [os.path.join(pdir, f"part_{i:04d}{ext}") for i in range(len(ranges))]
    if mode == "ffmpeg":
        ff = mm_env.find_ffmpeg()
        lst = os.path.join(pdir, "list.txt")
        with open(lst, "w") as f:
            for p in parts:
                f.write(f"file '{os.path.abspath(p)}'\n")
        subprocess.run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-t", f"{R.dur:.3f}", "-movflags", "+faststart", out], check=True)
        os.remove(wav) if not keep_parts else None
    else:
        frames = sorted(glob.glob(os.path.join(pdir, "part_*", "*.jpg")))
        if enc == "pyav":
            w = PyAVWriter(out, W, H, R.fps, crf, preset, audio=audio, sr=mm_audio.SR)
        elif enc == "cv2":
            w = CV2Writer(out, W, H, R.fps)
            print(f"  NOTE: OpenCV writes video only. The sound is in {wav} (no ffmpeg/PyAV here to join them).")
        else:
            if out.lower().endswith(".mp4"):
                out = out[:-4] + ".avi"
            w = AVIWriter(out, W, H, R.fps, audio=audio, sr=mm_audio.SR)
            print("  NOTE: no ffmpeg / PyAV / OpenCV here: writing a Motion-JPEG AVI with PCM sound instead of MP4.")
        for f in frames:
            if enc == "avi":
                with open(f, "rb") as fh:          # JPEG bytes go straight in
                    d = fh.read()
                if len(d) % 2:
                    d += b"\0"
                w.frames.append(len(d)); w.f.write(d)
            else:
                w.write(Image.open(f).convert("RGB"))
        w.close()
        if enc != "cv2" and not keep_parts:
            os.remove(wav)
    if not keep_parts:
        shutil.rmtree(pdir, ignore_errors=True)
    el = time.time() - t_start
    print(f"DONE {out}  ({el:.0f}s render, {N / max(el, 1e-6):.1f} fps)")
    return out


def snapshots(R, times, outdir, S=1.0, sheet=True):
    os.makedirs(outdir, exist_ok=True)
    ov = overlay_for(S)
    paths = []
    for t in times:
        fr = R.frame(t, S, ov)
        p = os.path.join(outdir, f"snap_{t:06.2f}s.png")
        fr.save(p)
        paths.append(p)
        print("  ", p)
    if sheet and paths:
        tw = 270
        th = int(tw * 16 / 9)
        cols = min(6, len(paths))
        rows = (len(paths) + cols - 1) // cols
        sh = Image.new("RGB", (cols * tw, rows * (th + 30)), (24, 24, 24))
        d = ImageDraw.Draw(sh)
        fnt = get_font(FONT_TITLE, 22)
        for i, p in enumerate(paths):
            im = Image.open(p).convert("RGB").resize((tw, th), Image.BILINEAR)
            x, y = (i % cols) * tw, (i // cols) * (th + 30)
            sh.paste(im, (x, y))
            d.text((x + 6, y + th + 3), f"{times[i]:.2f}s", font=fnt, fill=(240, 240, 240))
        sp = os.path.join(outdir, "_sheet.jpg")
        sh.save(sp, quality=88)
        print("   sheet:", sp)
    return paths


def run(R=None, argv=None):
    """Command line for every reel.py:
      python reel.py                    full 1080x1920 render -> out/<name>.mp4 (+ motion QC)
      python reel.py --preview          540x960 quick render  -> out/<name>_preview.mp4
      python reel.py --snap             a still at the end of every beat + one contact sheet (no video)
      python reel.py --at 1.2 3.4       stills at these times
      python reel.py --check            title fit + pacing checks only
      python reel.py --budget 25        stop before 25 s (render time limit) and resume on the next run
    """
    R = R or _R
    ap = argparse.ArgumentParser(description=run.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--snap", action="store_true")
    ap.add_argument("--at", nargs="*", type=float)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--budget", type=float, default=None, help="seconds available in this run (resumable)")
    ap.add_argument("--part", type=float, default=None, help="seconds per resumable part (3; 1 with --budget)")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default=None)
    ap.add_argument("--hq", action="store_true", help="bicubic camera resampling (slower, a bit sharper)")
    ap.add_argument("--no-qc", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep parts and the mixed WAV")
    a = ap.parse_args(argv)
    if a.hq:
        R.resample = Image.BICUBIC
    here = _reel_dir()
    outdir = os.path.join(here, "out")
    os.makedirs(outdir, exist_ok=True)
    ok = R.check()
    if a.check:
        sys.exit(0 if ok else 1)
    S = 0.5 if a.preview else 1.0
    if a.snap or a.at is not None:
        times = a.at if a.at else R.beat_ends()
        snapshots(R, times, os.path.join(outdir, "snaps" + ("_preview" if a.preview else "")), S)
        return
    out = a.out or os.path.join(outdir, R.name + ("_preview" if a.preview else "") + ".mp4")
    jobs = a.jobs if a.jobs is not None else (1 if a.budget else max(1, min(4, (os.cpu_count() or 1))))
    preset = a.preset or ("veryfast" if a.preview else "medium")
    part = a.part or (1.0 if a.budget else 3.0)
    res = render(R, out, S, jobs, a.budget, part, a.crf, preset, a.keep)
    if res is None:
        sys.exit(3)
    if not a.no_qc and not a.preview:
        import qc_motion
        qc_motion.main([res], exit_=False)


# ============================================================================ helpers (same names as the V4 starter)
def _tl():
    return _R.tl


def _cam(x):
    return x.cam if isinstance(x, Scene) else x


def _scene_of(x):
    while x is not None and not isinstance(x, Scene):
        x = getattr(x, "parent", None)
    return x


def show(scene, t0, t1=None):
    """Scene (or layer) visible from t0 to t1 (a hard on/off; transitions do the rest)."""
    _tl().set(scene, t0, opacity=1)
    if t1 is not None:
        _tl().set(scene, t1, opacity=0)


def whip_in(scene, t, dur=0.28):
    """Horizontal whip pan in from the right, with directional motion blur."""
    _tl().fromTo(scene, t, dict(x=1080, mblur=16), dur, "power3.out", x=0, mblur=0)


def whip_out(scene, t, dur=0.28):
    _tl().to(scene, t, dur, "power3.in", x=-1080, mblur=16)


def tilt_in(scene, t, frm=-1920, dur=0.45):
    """Vertical tilt in (frm = -1920 from above, 1920 from below)."""
    _tl().fromTo(scene, t, dict(y=frm, vblur=10), dur, "power2.inOut", y=0, vblur=0)


def tilt_out(scene, t, to=1920, dur=0.45):
    _tl().to(scene, t, dur, "power2.inOut", y=to)
    _tl().fromTo(scene, t, dict(vblur=0), dur, "power2.in", immediate=False, vblur=10)


def drop(node, t, rot=0.0, dur=0.45, settle=0.16):
    """Drop & settle: from far above (so nothing peeks in), motion-blurred, lands with a squash."""
    tl = _tl()
    tl.fromTo(node, t, dict(y=-2300, rot=rot), dur, "power4.in", y=0, rot=0)
    tl.fromTo(node, t, dict(blur=6), dur, "power4.in", blur=0)
    tl.fromTo(node, t + dur, dict(sy=0.86, sx=1.06), settle, "power2.out", sy=1, sx=1)


def roll_strip(counter, i, idx, t, dur):
    """Low level: roll digit tile i to strip position idx (10-19 = idx-10 after a full turn)."""
    tl = _tl()
    tl.set(counter, t, **{f"b{i}": 4})
    tl.to(counter, t, dur, "power3.out", **{f"d{i}": idx})
    tl.to(counter, t + dur - 0.12, 0.12, "power1.out", **{f"b{i}": 0})


def roll(counter, target, t, dur=0.85, stagger=0.07, spins=1):
    """Roll the counter's digit tiles to `target` (e.g. 57) with a full turn and motion blur."""
    s = str(target).rjust(counter.nroll, "0")[-counter.nroll:]
    for i, ch in enumerate(s):
        roll_strip(counter, i, int(ch) + 10 * spins, t + i * stagger, dur + 0.05 * i)


def draw(node, t, dur=0.5, ease="power2.inOut"):
    """Draw a stroke on (arrow, tick, ring, question mark)."""
    _tl().fromTo(node, t, dict(draw=0), dur, ease, draw=1)


def spring_in(node, t, dur=0.42, scale=1.0):
    """A restrained three-stage damped spring entrance for a prop or callout."""
    tl = _tl()
    tl.set(node, t, scale=scale * 0.84, opacity=0)
    tl.to(node, t, dur * 0.62, "back.out(2.2)", scale=scale * 1.045, opacity=1)
    tl.to(node, t + dur * 0.62, dur * 0.22, "power2.inOut", scale=scale * 0.985)
    tl.to(node, t + dur * 0.84, dur * 0.16, "sine.out", scale=scale)
    return node


def title(l1, l2, color, t_in, t_l2, t_out=None, instant=False, size2=None):
    """Line 1 on the phrase, Line 2 rises on the stressed word, out (0.12 s) before the next shot."""
    return _R.title(l1, l2, color, t_in, t_l2, t_out, instant, size2)


FOCUS = (540, 1240)


def cam_frame(scene, x, y, s):
    """Camera values that put plate point (x, y) at FOCUS (under the titles) at scale s, never showing an edge."""
    Wd, Hd = scene.W, scene.H
    cx = min(0, max(1080 - Wd * s, FOCUS[0] - x * s))
    cy = min(0, max(1920 - Hd * s, FOCUS[1] - y * s))
    return dict(x=cx, y=cy, scale=s)


def _origin0(scene):
    c = scene.cam
    if not any(tw.t0 == 0 and tw.dur == 0 for tw in c.tweens.get("ox", [])):
        _tl().set(c, 0, ox=0, oy=0)


def look(scene, t, x, y, s, dur=0.0, ease="power3.inOut"):
    """Push in / pull back / reframe onto plate point (x, y) at scale s. dur 0 = cut there."""
    _origin0(scene)
    _tl().to(scene.cam, t, dur or 0.001, ease, **cam_frame(scene, x, y, s))


def drift(scene, t0, t1, x, y, s0=1.0, s1=1.05):
    """The always-on slow push (1.00 -> 1.05) at one point."""
    _origin0(scene)
    _tl().fromTo(scene.cam, t0, cam_frame(scene, x, y, s0), t1 - t0, "none", immediate=False, **cam_frame(scene, x, y, s1))


def follow(scene, t, pts, s, dur):
    """Camera travel along points (cause -> effect, process steps), riding with the arrow or prop."""
    step = dur / (len(pts) - 1)
    look(scene, t - 0.001, pts[0][0], pts[0][1], s, 0)
    for i, p in enumerate(pts[1:]):
        look(scene, t + i * step, p[0], p[1], s, step, "power2.out" if i == len(pts) - 2 else "none")


def shake(scene, t, px=9, dur=0.25):
    """Damped impact shake (on its own wrapper, so it never fights look())."""
    n = 6
    d = dur / n
    tl = _tl()
    for i in range(n):
        tl.to(scene.shk, t + i * d, d, "none", x=(rnd() - 0.5) * 2 * px * (1 - i / n), y=(rnd() - 0.5) * 2 * px * (1 - i / n))
    tl.to(scene.shk, t + n * d, d, "power2.out", x=0, y=0)


def rack(target, t, px, dur=0.35):
    """Focus pull: blur a layer (or the whole scene) to px."""
    _tl().to(target, t, dur, "power2.inOut", blur=px)


def depth(scene, t, dx, dy=0.0, dur=0.8):
    """Multi-plane parallax: every node with a .depth (0.6 far ... 1.3 near) moves dx*depth, dy*depth."""
    for n in _all_nodes(scene):
        k = getattr(n, "depth", None)
        if k:
            _tl().to(n, t, dur, "power1.inOut", x=f"+={dx * k}", y=f"+={dy * k}")


def source_card(scene, left, top, src, headline, by, t, rot=-1.5, width=620):
    """Pinned cream evidence card that slides up and settles, then its pin pops."""
    c = scene.card(left, top, src, headline, by, width)
    _tl().fromTo(c, t, dict(y=900, rot=rot - 1.5, opacity=0), 0.5, "expo.out", y=0, rot=rot, opacity=1)
    _tl().fromTo(c, t + 0.45, dict(pin_s=1.4, pin_o=0), 0.2, "back.out(3)", pin_s=1, pin_o=1)
    return c


def counter(scene, left, top, tiles="##", unit="%"):
    return scene.counter(left, top, tiles, unit)


def particles(scene, t0, t1, n=8, box=(60, 1450, 960, 420), rise=760, size=(20, 44), seed=3):
    """Seeded bubbles / dust that rise through a scene (deterministic every render)."""
    r = RNG(seed)
    out = []
    for i in range(n):
        s = r.uniform(*size)
        b = scene.bubble(box[0] + r() * box[2], box[1] + r() * box[3], s, opacity=0)
        _tl().fromTo(b, t0 + (i % 4) * 0.08, dict(y=0, opacity=0), t1 - t0, "none", y=-rise - (i % 3) * 120, opacity=0.85)
        out.append(b)
    return out


__all__ = [k for k in list(globals()) if not k.startswith("_") and k not in ("argparse", "glob", "io", "math", "os",
                                                                              "shutil", "struct", "subprocess", "sys",
                                                                              "tempfile", "time")]

