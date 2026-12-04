#!/usr/bin/env python3
"""Measure every title line in Anton and say what size fits (SKILL.md "Titles").

Line 1 = 92 px, letter-spacing 0.015em.  Line 2 = 140 px, letter-spacing 0.03em. Both start at x = 97 px; a line may
be at most 862 px wide (about 80% of the 1080 frame; calibrated on the approved V4 titles). Only Line 2 shrinks
(never below 110 px); a Line 1 that is too long must be reworded. The engine runs the same check on every title()
call, and `python reel.py --check` lists them all.

Usage:
  python3 fit_titles.py "KHANE KE BAAD|GARAM CHAI?" "AAPKE PET MEIN|ROZ KYA KARTI?"
  python3 fit_titles.py --file titles.txt        (one "line1|line2" per line)
Needs: Pillow.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mm_engine import L2_MIN, L2_SIZE, TITLE_MAX_W, fit_title  # noqa: E402


def fit(l1, l2):
    s, ok1, ok2, w1, w2 = fit_title(l1, l2)
    note = []
    if not ok1:
        note.append("LINE 1 TOO LONG: reword (2-4 words)")
    if not ok2:
        note.append(f"LINE 2 TOO LONG even at {L2_MIN}px: reword")
    size = "" if s == L2_SIZE else f"  -> title(..., size2={s})"
    print(f"{l1!r:28} {w1:5.0f}px | {l2!r:22} {w2:5.0f}px @ {s}px{size}  {' / '.join(note)}")
    return not note


def main(a):
    if not a:
        print(__doc__)
        return 2
    pairs = open(a[1]).read().splitlines() if a[0] == "--file" else a
    ok = all(fit(*(p.split("|") + [""])[:2]) for p in pairs if p.strip())
    print(f"ALL FIT (max {TITLE_MAX_W}px)" if ok else "SOME TITLES NEED REWORDING")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
