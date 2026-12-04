#!/usr/bin/env python3
"""Start a new reel from the starter: reel.py (every helper used once), the demo coin, and the four planning
templates (SCRIPT, BEAT_SHEET, IMAGES_NEEDED, PROGRESS).

Usage:  python3 scripts/new_reel.py TARGET_DIR [DURATION_SECONDS]
Then:   put the voice-over in TARGET_DIR/assets/audio/ and follow SKILL.md "Workflow".
Never overwrites: each attempt is a new folder (_v1, _v2 ...).
"""
import os
import shutil
import sys

SKILL = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def main(a):
    if not a:
        print(__doc__)
        return 2
    T = os.path.abspath(a[0])
    D = float(a[1]) if len(a) > 1 else 10.0
    if os.path.exists(os.path.join(T, "reel.py")):
        print(f"{T}/reel.py exists: not overwriting. Pick a new folder (_vN).")
        return 1
    for sub in ("assets/img", "assets/audio", "assets/images_in", "out"):
        os.makedirs(os.path.join(T, sub), exist_ok=True)
    src = open(os.path.join(SKILL, "templates", "starter", "reel.py")).read()
    src = src.replace('SKILL_HINT = ""', f'SKILL_HINT = {SKILL!r}')
    src = src.replace("END = 10.0", f"END = {D:g}")
    open(os.path.join(T, "reel.py"), "w").write(src)
    shutil.copy(os.path.join(SKILL, "templates", "starter", "demo_coin.png"), os.path.join(T, "assets", "img", "demo_coin.png"))
    for name, out in (("SCRIPT_TEMPLATE.md", "SCRIPT.md"), ("BEAT_SHEET_TEMPLATE.md", "BEAT_SHEET.md"),
                      ("IMAGES_NEEDED_TEMPLATE.md", "IMAGES_NEEDED.md"), ("PROGRESS_TEMPLATE.md", "PROGRESS.md")):
        shutil.copy(os.path.join(SKILL, "templates", name), os.path.join(T, out))
    print(f"new reel at {T} ({D:g} s). Next: voice-over -> align_voice.py -> BEAT_SHEET.md -> IMAGES_NEEDED.md -> reel.py")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
