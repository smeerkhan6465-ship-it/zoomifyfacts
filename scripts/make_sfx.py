#!/usr/bin/env python3
"""Make the skill's 8 tactile sound effects in pure Python (NumPy + wave): no samples, no ffmpeg, free to share.

  python3 scripts/make_sfx.py [OUT_DIR]        default: the skill's assets/sfx
Sounds: whoosh pop thud click tick paper ding_soft riser (48 kHz stereo WAV).
The V4 cue names still work in reels: whoosh_soft, swoosh_light, whoosh_riser, riser_clean, boom_low,
boom_impact, metal_click, ding_bell (mapped in mm_audio.ALIASES).
Want other sounds? Drop your own CC0 WAVs in with the same names.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_audio  # noqa: E402
import mm_env  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(mm_env.ASSETS, "sfx")
for p in mm_audio.make_all(out):
    print("  ", p)
print("Done: 8 SFX made in code.")
