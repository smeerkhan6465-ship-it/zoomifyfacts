#!/usr/bin/env python3
"""Mix the sound of a reel on its own (the engine does this automatically at render time).

  python3 mix_audio.py --dur 39.5 --voice vo.wav --cue whoosh:0.03:0.40 --cue click:3.40:0.30:0.4 \\
         [--dark dark.mp3 --calm calm.mp3 --switch 29.0 --calm-start 8.42 | --procedural --switch 29.0] --out mix.wav
  python3 mix_audio.py --loudness FILE            measure integrated loudness (LUFS) and peak
  python3 mix_audio.py --mux VIDEO.mp4 MIX.wav OUT.mp4    put a mix on a video (needs ffmpeg or PyAV)

Cue = name:time[:volume[:duration[:media_start]]]. Voice is set to -14 LUFS, peaks limited to -1 dBFS, the music
bed is ducked under the voice. Pure NumPy; mp3 / m4a inputs need ffmpeg or PyAV to decode (WAV always works).
"""
import argparse
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_audio  # noqa: E402
import mm_env  # noqa: E402


class _Spec:
    pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dur", type=float)
    ap.add_argument("--voice")
    ap.add_argument("--voice-start", type=float, default=0.0)
    ap.add_argument("--cue", action="append", default=[])
    ap.add_argument("--dark")
    ap.add_argument("--calm")
    ap.add_argument("--switch", type=float)
    ap.add_argument("--calm-start", type=float, default=0.0)
    ap.add_argument("--procedural", action="store_true")
    ap.add_argument("--out", default="mix.wav")
    ap.add_argument("--loudness")
    ap.add_argument("--mux", nargs=3)
    a = ap.parse_args()
    if a.loudness:
        x = mm_audio.read_audio(a.loudness)
        print(f"{a.loudness}: {mm_audio.lufs(x):.1f} LUFS, peak {20 * np.log10(np.abs(x).max() + 1e-12):.1f} dBFS, "
              f"{len(x) / mm_audio.SR:.2f}s")
        return 0
    if a.mux:
        v, w, o = a.mux
        ff = mm_env.find_ffmpeg()
        if not ff:
            sys.exit("no ffmpeg here: render through reel.py instead (the engine muxes with PyAV or writes an AVI)")
        subprocess.run([ff, "-v", "error", "-y", "-i", v, "-i", w, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", o], check=True)
        print("wrote", o)
        return 0
    r = _Spec()
    r.voice_path = a.voice
    r.voice_start, r.voice_gain = a.voice_start, 1.0
    if a.dur is None:
        if not a.voice:
            sys.exit("--dur is needed when there is no voice")
        a.dur = len(mm_audio.read_audio(a.voice)) / mm_audio.SR + a.voice_start
    r.dur = a.dur
    r.cues = []
    for c in a.cue:
        f = c.split(":")
        r.cues.append(dict(name=f[0], t=float(f[1]), vol=float(f[2]) if len(f) > 2 else 0.4,
                           dur=float(f[3]) if len(f) > 3 and f[3] else None, ms=float(f[4]) if len(f) > 4 else 0.0))
    r.music_cfg = None
    if a.dark or a.calm or a.procedural:
        r.music_cfg = dict(dark=a.dark, calm=a.calm, switch=a.switch, calm_start=a.calm_start, dark_vol=0.12,
                           calm_vol=0.10, procedural=a.procedural)
    mix = mm_audio.build_mix(r)
    mm_audio.write_wav(a.out, mix)
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
