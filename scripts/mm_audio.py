"""Audio for mm reels in pure NumPy (+ ffmpeg / PyAV only to DECODE mp3 / m4a when they exist).

- read_audio / write_wav       WAV always works (Python's `wave`); mp3, m4a, ogg need ffmpeg or PyAV
- the 8 tactile SFX made in code: whoosh pop thud click tick paper ding_soft riser
- build_mix(reel)              voice + frame-accurate SFX cues + optional dark -> calm music bed,
                               ducked under the voice, -14 LUFS (BS.1770 gated) and a -1 dBFS limiter
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_env  # noqa: E402

SR = 48000
SFX_NAMES = ("whoosh", "pop", "thud", "click", "tick", "paper", "ding_soft", "riser")
SFX_MASTER_GAIN = 0.75  # 25% lower than the previous skill mix; voice and music are unaffected.
# the V4 chai cue names -> (new sound, gain)
ALIASES = {
    "whoosh_soft": ("whoosh", 1.0), "swoosh_light": ("paper", 1.0), "whoosh_riser": ("riser", 0.9),
    "riser_clean": ("riser", 0.8), "boom_low": ("thud", 1.0), "boom_impact": ("thud", 1.35),
    "metal_click": ("click", 1.0), "ding_bell": ("ding_soft", 1.0),
}


# ============================================================================ I/O
def _resample(x, sr_in, sr_out):
    if sr_in == sr_out:
        return x
    n = int(round(len(x) * sr_out / sr_in))
    t_in = np.arange(len(x)) / sr_in
    t_out = np.arange(n) / sr_out
    return np.stack([np.interp(t_out, t_in, x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)


def _stereo(x):
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    return x[:, :2].astype(np.float32)


def read_wav(path):
    with wave.open(path, "rb") as w:
        ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / (1 << 23)
    elif sw == 4:
        x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648
    elif sw == 1:
        x = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    else:
        raise ValueError(f"unsupported WAV sample width {sw}")
    return _resample(_stereo(x.reshape(-1, ch)), sr, SR)


def read_audio(path):
    """Any audio file -> float32 (N, 2) at 48 kHz."""
    if path.lower().endswith(".wav"):
        try:
            return read_wav(path)
        except Exception:
            pass                                   # e.g. float WAV: let ffmpeg try
    ff = mm_env.find_ffmpeg()
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                           capture_output=True)
        if r.returncode == 0:
            return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).copy()
    if mm_env.has_module("av"):
        import av
        c = av.open(path)
        rs = av.AudioResampler(format="fltp", layout="stereo", rate=SR)
        chunks = []
        for fr in c.decode(audio=0):
            for o in rs.resample(fr):
                chunks.append(o.to_ndarray())
        c.close()
        return np.concatenate(chunks, 1).T.astype(np.float32) if chunks else np.zeros((0, 2), np.float32)
    raise RuntimeError(f"cannot decode {os.path.basename(path)}: no ffmpeg or PyAV in this environment. "
                       f"Ask the user for a .wav file (any phone recorder can export WAV), or convert it first.")


def write_wav(path, x, sr=SR):
    x = _stereo(np.asarray(x, np.float32))
    d = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(d.tobytes())


# ============================================================================ filters (zero-phase FFT; no scipy)
def fft_filter(x, sr=SR, lo=None, hi=None, width=0.25):
    """Smooth band-pass: lo = high-pass corner, hi = low-pass corner (Hz). Works on 1-D or (N, C)."""
    one = x.ndim == 1
    X = x[:, None] if one else x
    n = len(X)
    F = np.fft.rfft(X, axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    g = np.ones_like(f)
    if lo:
        g *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        g *= 1 / (1 + (f / hi) ** 4)
    y = np.fft.irfft(F * g[:, None], n, axis=0).astype(np.float32)
    return y[:, 0] if one else y


def _noise(n, seed, color="white"):
    r = np.random.default_rng(seed)
    w = r.standard_normal(n).astype(np.float32)
    if color == "pink":
        F = np.fft.rfft(w)
        f = np.fft.rfftfreq(n, 1 / SR)
        F /= np.sqrt(np.maximum(f, 20))
        w = np.fft.irfft(F, n).astype(np.float32)
        w /= np.abs(w).max() + 1e-9
    return w


def _env(n, attack, decay=None, shape=1.0):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1) ** shape
    if decay is None:
        return a
    return a * np.exp(-np.maximum(t - attack, 0) * decay)


def _norm(x, peak_db=-3.0):
    m = np.abs(x).max()
    return (x / m * 10 ** (peak_db / 20)).astype(np.float32) if m > 0 else x


# ============================================================================ the 8 SFX (made in code: free to share)
def sfx_whoosh(seed=11):
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    no = _noise(n, seed, "pink")
    low, high = fft_filter(no, lo=250, hi=1200), fft_filter(no, lo=900, hi=3200)
    sweep = np.clip(np.sin(np.pi * np.clip(t / 1.2, 0, 1)), 0, 1)
    x = low * (1 - sweep) + high * sweep
    env = np.sin(np.pi * np.clip(t / 1.25, 0, 1)) ** 1.6
    return _norm(x * env)


def sfx_pop(seed=12):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = 300 + 600 * np.exp(-t * 40)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 28) + 0.25 * _noise(n, seed) * np.exp(-t * 400)
    return _norm(fft_filter(x, lo=120))


def sfx_thud(seed=13):
    n = int(1.3 * SR)
    t = np.arange(n) / SR
    f = 42 + 30 * np.exp(-t * 9)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.2)
    x += 0.6 * fft_filter(_noise(n, seed), hi=900) * np.exp(-t * 28)
    return _norm(fft_filter(x * _env(n, 0.003), hi=2200))


def sfx_click(seed=14):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    x = (0.6 * np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 45) + 0.4 * np.sin(2 * np.pi * 5150 * t) * np.exp(-t * 70)
         + 0.08 * np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 6) + 0.3 * _noise(n, seed) * np.exp(-t * 600))
    return _norm(fft_filter(x, lo=900))


def sfx_tick(seed=15):
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    x = 0.7 * np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 90) + 0.5 * fft_filter(_noise(n, seed), lo=2500) * np.exp(-t * 160)
    return _norm(x)


def sfx_paper(seed=16):
    n = int(0.85 * SR)
    t = np.arange(n) / SR
    no = fft_filter(_noise(n, seed), lo=1400, hi=7000)
    r = np.random.default_rng(seed + 1)
    grains = np.repeat(r.uniform(0.25, 1.0, n // 480 + 1), 480)[:n]       # crinkle: 10 ms grains
    env = np.clip(t / 0.08, 0, 1) * np.exp(-np.maximum(t - 0.08, 0) * 5.5)
    return _norm(no * grains * env)


def sfx_ding_soft(seed=17):
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    x = (0.42 * np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 3) + 0.2 * np.sin(2 * np.pi * 2640 * t) * np.exp(-t * 4.5)
         + 0.1 * np.sin(2 * np.pi * 3965 * t) * np.exp(-t * 6) + 0.12 * np.sin(2 * np.pi * 660 * t) * np.exp(-t * 2.5))
    return _norm(x * _env(n, 0.006))


def sfx_riser(seed=18):
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    f = 220 * (4 ** (t / 2.2))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.8 + 0.2 * np.sin(2 * np.pi * 9 * t))
    no = _noise(n, seed)
    hi_part = fft_filter(no, lo=3000) * (t / 2.2)
    lo_part = fft_filter(no, lo=400, hi=2500) * (1 - t / 2.2)
    env = (t / 2.2) ** 2.2
    env *= np.clip((2.2 - t) / 0.06, 0, 1)
    return _norm((0.6 * tone + 0.35 * (hi_part + lo_part)) * env)


SYNTH = {"whoosh": sfx_whoosh, "pop": sfx_pop, "thud": sfx_thud, "click": sfx_click, "tick": sfx_tick,
         "paper": sfx_paper, "ding_soft": sfx_ding_soft, "riser": sfx_riser}


def make_all(outdir):
    os.makedirs(outdir, exist_ok=True)
    for k, f in SYNTH.items():
        write_wav(os.path.join(outdir, k + ".wav"), f())
    return [os.path.join(outdir, k + ".wav") for k in SYNTH]


_SFX = {}


def load_sfx(name):
    """A sound by name (whoosh ...), a V4 alias (metal_click ...) or a file path -> (samples, gain)."""
    gain = 1.0
    if name in ALIASES:
        name, gain = ALIASES[name]
    if name in _SFX:
        return _SFX[name], gain
    if name in SYNTH:
        p = os.path.join(mm_env.ASSETS, "sfx", name + ".wav")
        x = read_wav(p) if os.path.exists(p) else _stereo(SYNTH[name]())
    else:
        import mm_engine
        x = read_audio(mm_engine.asset(name))
    _SFX[name] = x
    return x, gain


# ============================================================================ loudness (EBU R128 / BS.1770-4)
def _kweight_gain(n, sr=SR):
    f = np.fft.rfftfreq(n, 1 / sr)
    z = np.exp(-1j * 2 * np.pi * f / sr)

    def H(b, a):
        return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    # coefficients from ITU-R BS.1770 (48 kHz)
    h1 = H([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
    h2 = H([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])
    return np.abs(h1 * h2)


def lufs(x, sr=SR):
    """Integrated loudness (LUFS) with absolute (-70) and relative (-10) gating. -inf for silence."""
    x = _stereo(x)
    n = len(x)
    if n < int(0.4 * sr):
        return float("-inf")
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * _kweight_gain(n, sr)[:, None], n, axis=0)
    sq = np.concatenate([np.zeros((1, 2)), np.cumsum(y.astype(np.float64) ** 2, 0)])
    blk, hop = int(0.4 * sr), int(0.1 * sr)
    starts = np.arange(0, n - blk + 1, hop)
    z = (sq[starts + blk] - sq[starts]) / blk
    l = -0.691 + 10 * np.log10(np.maximum(z.sum(1), 1e-20))
    keep = l > -70
    if not keep.any():
        return float("-inf")
    rel = -0.691 + 10 * np.log10(z[keep].sum(1).mean()) - 10
    keep &= l > rel
    if not keep.any():
        return float("-inf")
    return float(-0.691 + 10 * np.log10(z[keep].sum(1).mean()))


def limiter(x, ceiling_db=-1.0, release=0.08, sr=SR):
    """Look-ahead peak limiter (sample peak) at ceiling_db."""
    c = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(1)
    if peak.max() <= c:
        return x
    hop = 64
    nb = -(-len(x) // hop)
    pp = np.zeros(nb * hop, np.float32); pp[:len(peak)] = peak
    bp = pp.reshape(nb, hop).max(1)
    need = np.minimum(1.0, c / np.maximum(bp, 1e-9))
    g = need.copy()
    for k in range(1, 5):                               # ~5 ms look-ahead
        g[:-k] = np.minimum(g[:-k], need[k:])
    co = math.exp(-hop / (release * sr))
    out = g.copy()
    for i in range(1, nb):
        out[i] = min(g[i], co * out[i - 1] + (1 - co))
    gs = np.interp(np.arange(len(x)), np.arange(nb) * hop + hop / 2, out).astype(np.float32)
    return np.clip(x * gs[:, None], -c, c)


# ============================================================================ music bed
def duck_gain(voice, sr=SR, thr_db=-30.0, ratio=4.0, attack=0.02, release=0.3, floor_db=-14.0):
    """Sidechain-style gain (per sample) that pulls the music down while the voice talks."""
    mono = np.abs(voice).mean(1) if voice.ndim == 2 else np.abs(voice)
    hop = int(0.01 * sr)
    nb = -(-len(mono) // hop)
    pp = np.zeros(nb * hop, np.float32); pp[:len(mono)] = mono
    rms = np.sqrt((pp.reshape(nb, hop) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    tgt = -np.clip((db - thr_db) * (1 - 1 / ratio), 0, -floor_db)
    a, r = math.exp(-0.01 / attack), math.exp(-0.01 / release)
    g = np.zeros(nb, np.float32)
    cur = 0.0
    for i in range(nb):
        k = a if tgt[i] < cur else r
        cur = k * cur + (1 - k) * tgt[i]
        g[i] = cur
    lin = 10 ** (g / 20)
    return np.interp(np.arange(len(mono)), np.arange(nb) * hop + hop / 2, lin).astype(np.float32)


def procedural_bed(dur, switch, sr=SR, bpm=100, seed=21):
    """A quiet code-made bed: dark minor drone with a soft pulse until `switch`, then a calm major pad + ticks."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    beat = 60 / bpm
    sw = switch if switch is not None else dur
    dark = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((55, .5, 0), (110, .35, .3), (130.81, .22, 1), (164.81, .18, 2)))
    dark *= 0.7 + 0.3 * np.sin(2 * np.pi * t / (beat * 8))
    ph = (t % beat) / beat
    pulse = np.sin(2 * np.pi * 50 * t) * np.exp(-ph * beat * 9)
    dark = fft_filter(dark * 0.6 + pulse * 0.5, hi=900)
    calm = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((130.81, .35, 0), (164.81, .3, .5), (196.0, .28, 1), (246.94, .22, 1.5), (329.63, .12, 2)))
    calm *= 0.8 + 0.2 * np.sin(2 * np.pi * t / (beat * 4))
    ph8 = (t % (beat / 2)) / (beat / 2)
    hat = fft_filter(_noise(n, seed), lo=6000) * np.exp(-ph8 * beat / 2 * 60) * 0.35
    calm = fft_filter(calm * 0.6, hi=3000) + hat
    xf = np.clip((t - (sw - 0.6)) / 1.0, 0, 1)
    bed = dark * (1 - xf) * 0.12 / 0.6 + calm * xf * 0.10 / 0.6
    bed *= np.clip(t / 0.5, 0, 1) * np.clip((dur - t) / 1.5, 0, 1)
    return _stereo(bed.astype(np.float32) * 0.5)


def music_bed(cfg, dur, voice, sr=SR):
    n = int(round(dur * sr))
    sw = cfg.get("switch")
    if cfg.get("procedural") and not (cfg.get("dark") or cfg.get("calm")):
        bed = procedural_bed(dur, sw)[:n]
    else:
        bed = np.zeros((n, 2), np.float32)
        t = np.arange(n) / sr
        if cfg.get("dark"):
            d = read_audio(cfg["dark"])
            end = (sw + 0.4) if sw is not None else dur
            m = min(len(d), int(end * sr), n)
            fo = np.clip(((sw - 1.0 + 1.4) - t[:m]) / 1.4, 0, 1) if sw is not None else np.ones(m)
            bed[:m] += d[:m] * (fo * cfg["dark_vol"])[:, None]
        if cfg.get("calm") and sw is not None:
            c = read_audio(cfg["calm"])
            c = c[int(cfg.get("calm_start", 0) * sr):]
            c = fft_filter(c, hi=5500)
            s0 = int(sw * sr)
            m = min(len(c), n - s0)
            if m > 0:
                fi = np.clip(np.arange(m) / (0.12 * sr), 0, 1)
                bed[s0:s0 + m] += c[:m] * (fi * cfg["calm_vol"])[:, None]
        bed *= np.clip((dur - t) / 1.5, 0, 1)[:, None]
    if voice is not None and np.abs(voice).max() > 1e-4:
        bed *= duck_gain(voice[:n])[:, None]
    return bed


# ============================================================================ the mix
def build_mix(reel, target_lufs=-14.0, ceiling_db=-1.0, verbose=True):
    n = int(round(reel.dur * SR))
    mix = np.zeros((n, 2), np.float32)
    voice = None
    if reel.voice_path:
        v = read_audio(reel.voice_path) * reel.voice_gain
        voice = np.zeros((n, 2), np.float32)
        s0 = int(round(reel.voice_start * SR))
        m = max(0, min(len(v), n - s0))
        voice[s0:s0 + m] = v[:m]
        mix += voice
    for c in reel.cues:
        x, g = load_sfx(c["name"])
        x = x[int(round(c["ms"] * SR)):]
        if c["dur"]:
            k = min(len(x), int(round(c["dur"] * SR)))
            x = x[:k].copy()
            f = min(k, int(0.012 * SR))
            if f > 0:
                x[-f:] *= np.linspace(1, 0, f)[:, None]
        s0 = int(round(c["t"] * SR))                 # frame-accurate: cue time -> exact sample
        m = max(0, min(len(x), n - s0))
        mix[s0:s0 + m] += x[:m] * (c["vol"] * g * SFX_MASTER_GAIN)
    if reel.music_cfg:
        mix += music_bed(reel.music_cfg, reel.dur, voice)
    has_voice = voice is not None and lufs(voice) > -60
    if has_voice:
        L = lufs(mix)
        if L > -70:
            gain = 10 ** ((target_lufs - L) / 20)
            gain = min(gain, 10 ** (24 / 20))         # never more than +24 dB
            mix *= gain
            if verbose:
                print(f"    loudness {L:.1f} LUFS -> {target_lufs:.1f} LUFS")
    elif verbose:
        print("    no voice-over (or a silent one): levels kept as written, peaks limited only")
    mix = limiter(mix, ceiling_db)
    if verbose:
        pk = 20 * np.log10(np.abs(mix).max() + 1e-12)
        print(f"    mix: {reel.dur:.2f}s, peak {pk:.1f} dBFS, {len(reel.cues)} SFX cues"
              + (", music bed" if reel.music_cfg else ""))
    return mix
