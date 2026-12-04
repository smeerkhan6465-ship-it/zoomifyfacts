"""Meanwhile Mayank style reel: STARTER (10 s). Every helper is used once.

Replace the three demo scenes with your own beat sheet; keep the titles, the sound block and R.run().
Full worked film to copy moves from: examples/chai_v4/reel.py

    python reel.py --check      titles fit + pacing
    python reel.py --snap       a still at the end of every beat + one contact sheet (look at it!)
    python reel.py --preview    540x960 quick video
    python reel.py              final 1080x1920 30 fps MP4 in out/ (+ motion QC)
    python reel.py --budget 25  for sandboxes with a time limit: renders what fits, run again to resume
"""
import os
import sys

SKILL_HINT = ""     # new_reel.py writes the skill folder here; if it moved (new chat, new upload) it is searched for


def _find_skill():
    here = os.path.dirname(os.path.abspath(__file__))
    cands, d = [os.environ.get("MM_SKILL"), SKILL_HINT], here
    for _ in range(6):                                    # this folder and its parents
        cands.append(d)
        d = os.path.dirname(d)
    for root in (os.getcwd(), os.path.dirname(here)):     # anywhere below the working folder (an unzipped upload)
        for dp, dn, fn in os.walk(root):
            if dp[len(root):].count(os.sep) > 3:
                dn[:] = []
            elif "mm_engine.py" in fn and os.path.basename(dp) == "scripts":
                cands.append(os.path.dirname(dp))
    for c in cands:
        if c and os.path.exists(os.path.join(c, "scripts", "mm_engine.py")):
            return c
    sys.exit("Can't find the skill folder (with scripts/mm_engine.py). Unzip the skill here or set MM_SKILL.")


SKILL = _find_skill()
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from mm_engine import *  # noqa: E402,F401

END = 10.0
R = Reel(END)
tl = R.tl

# ===== A 0.00-3.30  mustard notebook: coins drop & stack into a column, punch-in (drop & settle, stack) =====
A = R.scene("mustard_paper.jpg", ruled=True)
coins = [A.prop("demo_coin.png", 360, 1400 - 30 * i, 360, contact=(i == 0)) for i in range(6)]

# ===== B 3.10-6.70  walnut desk: whip in, counter plate rolls to 57 %, evidence card slides up (counter, card) =====
B = R.scene("walnut_desk_top.jpg")
pB = B.counter(300, 720, "##", "%")

# ===== C 6.40-10.00  emerald tiles: tilt in, spotlight, red arrow draws into the target, tick below
#       + the camera EXPLAINS: push to the coin, ride the arrow, push to the tick, shake on the hit =====
C = R.scene("emerald_tiles.jpg")
spotC = C.blob(340, 900, 640, 640, [(0, "rgba(255,226,140,.55)"), (1, "rgba(255,200,80,0)")], opacity=0)
coinC = C.prop("demo_coin.png", 480, 1110, 360)
SHADOW = [("shadow", 0, 4, 4, "#000", .35)]
arrowC = C.stroke("M 250 1000 C 290 830, 480 830, 560 1080", width=18, color="#E3243B", draw=0, filters=SHADOW)
headC = C.shape("poly", [(34, 0), (-18, -26), (-18, 26)], "#E3243B", transform=(560, 1080, 68), filters=SHADOW, opacity=0)
tickC = C.stroke("M 590 1390 L 640 1440 L 740 1330", width=26, color="#3BE07A", draw=0, filters=[("glow", 9)])

# ===== A: drift, coins drop one by one into a column, punch-in on the last =====
show(A, 0, 3.30)
tl.set(A.cam, 0, ox=540, oy=1350)
tl.fromTo(A.cam, 0, dict(scale=1), 2.0, "none", scale=1.06)
tl.fromTo(A.cam, 0, dict(y=0), 2.1, "sine.inOut", y=40)             # camera tilts up with the growing stack (edges stay covered)
for i, c in enumerate(coins):
    drop(c, 0.10 + i * 0.30, (rnd() - 0.5) * 40)
tl.to(A.cam, 2.10, 0.40, "expo.out", scale=1.35)
tl.to(A.cam, 2.50, 0.70, "none", scale=1.40)
whip_out(A, 3.10)

# ===== B: whip in, plate drops, digits roll to 57, card slides up, pin pops =====
show(B, 3.10, 6.70)
whip_in(B, 3.10)
tl.set(B.cam, 3.10, ox=540, oy=1000)
tl.fromTo(B.cam, 3.10, dict(scale=1), 2.6, "none", scale=1.05)      # drift ends where the reframe starts
tl.fromTo(pB, 3.35, dict(y=-1500, rot=-8), 0.45, "power4.in", y=0, rot=-2)
roll(pB, 57, 3.85, 0.85)
source_card(B, 230, 1120, "SOURCE · YEAR", "Quote the source exactly", "Publisher / survey name", 4.60)
tl.to(B.cam, 5.70, 0.7, "power3.inOut", scale=1.18, y=-120)        # reframe on the card
tilt_out(B, 6.40, 1920)

# ===== C: tilt in, spotlight + coin pop, arrow draws, head pops, tick below =====
show(C, 6.40)
tilt_in(C, 6.40, -1920)
drift(C, 6.40, 7.00, 660, 1240)                                     # settle after the tilt
look(C, 7.05, 660, 1290, 1.22, 0.40, "expo.out")                    # "this coin": push in as it pops
tl.fromTo(spotC, 6.95, dict(scale=0.3, opacity=0), 0.5, "power2.out", scale=1, opacity=1)
tl.fromTo(coinC, 7.15, dict(scale=0, opacity=0), 0.3, "back.out(2)", scale=1, opacity=1)
follow(C, 7.62, [(250, 1000), (400, 900), (560, 1080)], 1.25, 0.60)  # cause -> effect: ride the arrow
draw(arrowC, 7.70, 0.5)
tl.fromTo(headC, 8.20, dict(scale=0, opacity=0), 0.15, "back.out(3)", scale=1, opacity=1)
look(C, 8.55, 665, 1385, 1.32, 0.40, "power3.inOut")                # the result: reframe on the tick
draw(tickC, 8.90, 0.3)
shake(C, 8.95, 9, 0.24)                                             # impact on the ding
look(C, 9.35, 600, 1240, 1.0, 0.60, "power2.inOut")                 # recap: pull back to the whole set

# ===== titles: one pair per spoken phrase (fit is checked automatically) =====
title("LINE ONE SETUP", "PUNCH WORD?", "gold", 0.15, 0.95, 3.00)
title("BIG NUMBER", "57% SAY YES", "pink", 3.50, 4.80, 6.30)
title("THE MECHANISM", "GOES HERE", "cyan", 6.90, 7.60)

# ===== sound =====
# R.voice("assets/audio/voiceover.wav")                 # the user's voice-over (WAV always works; mp3/m4a need ffmpeg)
# R.music(procedural=True, switch=29.0)                  # or R.music(dark="dark.mp3", calm="calm.mp3", switch=29.0, calm_start=8.42)
# one SFX per physical event, volume 0.30-0.50: whoosh pop thud click tick paper ding_soft riser
for t in (0.55, 0.85, 1.15):
    R.sfx("click", t, 0.35, 0.4)
R.sfx("thud", 2.10, 0.40, 1.0)
R.sfx("whoosh", 3.08, 0.42, 0.9)
R.sfx("click", 4.25, 0.40, 0.3)
R.sfx("paper", 4.62, 0.38, 0.8)
R.sfx("pop", 5.05, 0.30)
R.sfx("riser", 6.35, 0.40, 1.0)
R.sfx("tick", 9.18, 0.35)
R.sfx("ding_soft", 8.95, 0.35, 1.0)

if __name__ == "__main__":
    R.run()
