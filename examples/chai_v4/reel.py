"""V4 chai demo ("Chai & Iron", approved 2026-11-23), ported 1:1 from the HyperFrames index.html to mm_engine.

39.5 s, 14 sets, 24 beats, 17 title pairs. Every image comes from assets/library (no copies here).
The original voice-over and music bed were removed from the shared skill (they were silent placeholders), so
this example plays SFX + a code-made dark -> calm music bed. Put a voice in with R.voice(...) to hear it voiced.

    python reel.py --snap      beat-end stills + contact sheet
    python reel.py --preview   540x960 quick video
    python reel.py             final 1080x1920 MP4 in out/ (+ motion QC)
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

R = Reel(39.5, name="chai_v4")
tl = R.tl
SH = [("shadow", 0, 4, 4, "#000", .35)]             # SVG feDropShadow 0 4 4 .35
GLOW = [("glow", 9)]                                 # SVG feGaussianBlur 9 merged under the source
RED3D = ("lin", 135, [(0, "#FF4A64"), (.5, "#D3122E"), (1, "#7A0617")])
TICK = "M 20 110 L 80 168 L 200 30"

# ===== A 0.00-3.10  teal cloth: thali slides in, chai drops (hook action 1+2) =====
A = R.scene("teal_cloth_top.jpg")
thaliA = A.prop("thali_top.png", 110, 980, 620)
glassA = A.prop("chai_glass_top.png", 690, 880, 300, contact=True)
STEAM = (700, 560, 280, 420, 0, 0, 200, 300)
st1 = A.stroke("M 75 290 Q 45 210 85 150 T 70 20", width=16, color="rgba(255,255,255,.5)", svg=STEAM,
               filters=[("blur", 7)], opacity=0)
st2 = A.stroke("M 120 295 Q 150 220 115 150 T 135 30", width=13, color="rgba(255,255,255,.42)", svg=STEAM,
               filters=[("blur", 7)], opacity=0)

# ===== B 2.80-5.35  same hand + chai, background swaps on each word (hook action 3) =====
B = R.scene()
bB2 = B.bg("kitchen_blur.jpg")
bB3 = B.bg("office_desk_blur.jpg", opacity=0)
bB4 = B.bg("chai_tapri_dusk_blur.jpg", opacity=0)
handB = B.prop("hand_holding_chai.png", 120, 930, 960)

# ===== C 4.90-9.47  mustard: ? draws, stomach + chai drop, glow travels =====
C = R.scene("mustard_paper.jpg", ruled=True)
qsvg = C.group(340, 700, 400, 520, filters=[("shadow", 10, 22, 14, "#3a2500", .55)])
qc = qsvg.stroke("M 112 160 C 112 60, 300 40, 300 160 C 300 245, 200 240, 200 340", width=58, grad=RED3D, draw=0)
qg = qsvg.stroke("M 128 150 C 132 82, 262 68, 278 150", width=10, color="rgba(255,255,255,.55)", draw=0)
qdot = qsvg.shape("ellipse", (200, 448, 36, 36), RED3D)
stoGlowC = C.blob(470, 820, 560, 560, [(0, "rgba(255,170,60,.75)"), (1, "rgba(255,140,40,0)")], opacity=0)
stoC = C.prop("stomach_3d.png", 480, 760, 520)
glassC = C.prop("chai_glass_top.png", 150, 1060, 260, contact=True)
pathC = C.stroke("M 285 1060 C 300 800, 560 640, 696 786", width=18, color="#E3243B", draw=0, filters=SH)
arrowC = C.shape("poly", [(34, 0), (-18, -26), (-18, 26)], "#E3243B", transform=(696, 786, 47), filters=SH, opacity=0)

# ===== D 9.18-15.85  walnut desk: India map, 57% plate, red fill, NFHS card, chai slams down =====
D = R.scene("walnut_desk_top.jpg")
mapW = D.group(160, 560, 760, 760 * 1000 / 821, shadow="pw")
mapW.image("india_map_paper.png", 0, 0, 760)
mapRed = mapW.image("india_map_paper_red.png", 0, 0, 760, clip=0, clip_at=(.42, .40))
p57 = D.counter(610, 600, "##", "%")
card = D.card(80, 1080, "NFHS-5 · 2019–21", "57.0% of women aged 15–49 in India are anaemic",
              "National Family Health Survey, Ministry of Health & Family Welfare")
dustD = D.blob(349, 830, 260, 260, [(0, "rgba(230,210,180,.7)"), (1, "rgba(230,210,180,0)")], opacity=0)
glassD = D.prop("chai_glass_top.png", 349, 798, 260, contact=True)
ringD = D.stroke(points=circle_points(479, 953, 200, -90), width=12, color="#FD6272", draw=0)

# ===== F 15.62-17.96  inside the chai: tannin molecules =====
F = R.scene("tea_liquid_macro.jpg")
fGlowF = F.blob(140, 780, 800, 800, [(0, "rgba(113,250,253,.35)"), (1, "rgba(113,250,253,0)")], opacity=0)
bubbles = [F.bubble(x, y, s) for x, y, s in ((90, 1500, 34), (250, 1700, 22), (410, 1580, 40), (560, 1760, 26),
                                             (700, 1540, 30), (860, 1680, 44), (960, 1480, 20), (330, 1840, 28))]
tnF1 = F.prop("molecule_amber.png", 300, 760, 480, shadow="soft")
tnF2 = F.prop("molecule_amber.png", 60, 1200, 340, shadow="soft")
tnF3 = F.prop("molecule_amber.png", 640, 1300, 320, shadow="soft")

# ===== G 17.52-23.26  stomach: food + chai meet, tannin grabs iron, LOCK =====
G = R.scene("stomach_cutaway_burgundy.jpg")
poolG = G.blob(470, 930, 560, 460, [(0, "rgba(255,170,60,.7)"), (1, "rgba(255,140,40,0)")], opacity=0)
foodG = G.prop("thali_top.png", 0, 0, 230)
chaiG = G.prop("chai_glass_top.png", 0, 0, 170)
irs = G.group(0, 0, 1080, 1920)
irons = [irs.prop("iron_sphere_glow.png", x, y, w, shadow="soft")
         for x, y, w in ((610, 1075, 96), (745, 1010, 84), (690, 1190, 90), (820, 1140, 80))]
tg1 = G.prop("molecule_amber.png", 540, 1000, 150, shadow="soft")
tg2 = G.prop("molecule_amber.png", 800, 1060, 140, shadow="soft")
tg3 = G.prop("molecule_amber.png", 650, 1250, 140, shadow="soft")
lockW = G.group(680, 1000, 150, 150 * 954 / 591, shadow="pw")
lockOpen = lockW.image("padlock_open.png", 0, 0, 150)
lockClosed = lockW.image("padlock_closed.png", 0, 0, 150, opacity=0)

# ===== J 22.96-30.22  mustard: result — 10 iron tablets, 6 go grey, healthy food can't fix it =====
J = R.scene("mustard_paper.jpg", ruled=True)
p60 = J.counter(330, 640, "−##", "%")
tray = J.prop("wood_tray_10_slots.png", 110, 940, 860)
tbs = [J.prop("red_tablet_top.png", x, y, 118) for y in (997, 1148) for x in (162, 323, 485, 646, 805)]
bowl1 = J.prop("bowl_palak_top.png", 150, 1390, 330, contact=True)
bowl2 = J.prop("bowl_chana_top.png", 600, 1390, 330, contact=True)

# ===== L 29.92-31.96  teal: chai mat chhodo — hand rises, green tick =====
L = R.scene("teal_cloth_top.jpg")
handL = L.prop("hand_holding_chai.png", 120, 840, 960)
tickL = L.stroke(TICK, width=34, color="#3BE07A", svg=(400, 720, 260, 220, 0, 0, 220, 200), draw=0, filters=GLOW)

# ===== M 31.52-35.62  emerald tiles: brass clock, 1-hour wedge =====
M = R.scene("emerald_tiles.jpg")
clockW = M.group(160, 700, 760, 760 * 944 / 903, shadow="pw")
clockW.image("brass_clock_no_hands.png", 0, 0, 760)
CSVG = (0, 0, 760, 799, 0, 0, 760, 799)
wedge = clockW.pie(375, 383, 250, "rgba(252,190,81,.62)", -90, svg=CSVG)
hourH = clockW.line(375, 383, 375, 228, 16, "#1d1510", pivot=(375, 383), svg=CSVG)
minH = clockW.line(375, 383, 375, 150, 10, "#1d1510", pivot=(375, 383), svg=CSVG)
clockW.shape("ellipse", (375, 383, 16, 16), "#B8862E", svg=CSVG)

# ===== N 35.32-39.50  mustard: khana alag, chai alag, poora fayda =====
N = R.scene("mustard_paper.jpg", ruled=True)
thaliN = N.prop("thali_top.png", 40, 840, 430)
glassN = N.prop("chai_glass_top.png", 785, 900, 250)
divN = N.dashed(625, 820, 480)
pillN = N.pill("1 GHANTA", 513, 1020, 230)
trs = [N.prop("red_tablet_top.png", 155 + 80 * i, 1540, 72) for i in range(10)]
tickN1 = N.stroke(TICK, width=30, color="#3BE07A", svg=(195, 1305, 150, 136, 0, 0, 220, 200), draw=0, filters=GLOW)
tickN2 = N.stroke(TICK, width=30, color="#3BE07A", svg=(835, 1225, 150, 136, 0, 0, 220, 200), draw=0, filters=GLOW)

# ======================================================================== timeline
# ----- A 0-3.10
show(A, 0, 3.10)
tl.set(A.cam, 0, ox=840, oy=1060)
tl.fromTo(A.cam, 0, dict(scale=1), 1.6, "none", scale=1.04)
tl.fromTo(thaliA, 0.03, dict(x=-560, y=420, rot=-16), 0.6, "power3.out", x=0, y=0, rot=0)
drop(glassA, 1.48, -20)
tl.to(A.cam, 1.95, 0.45, "power3.out", scale=1.17)
tl.to(A.cam, 2.40, 0.45, "none", scale=1.2)
tl.fromTo(st1, 1.95, dict(opacity=0, y=40), 0.85, "sine.out", opacity=0.7, y=-50)
tl.fromTo(st2, 2.05, dict(opacity=0, y=50), 0.85, "sine.out", opacity=0.6, y=-45)
whip_out(A, 2.80)

# ----- B 2.80-5.36
show(B, 2.80, 5.36)
whip_in(B, 2.80)
tl.fromTo(bB2, 2.80, dict(scale=1.1), 0.7, "power2.out", scale=1.0)
tl.set(bB3, 3.40, opacity=1); tl.fromTo(bB3, 3.40, dict(scale=1.1), 0.6, "power2.out", scale=1.0)
tl.set(bB4, 3.88, opacity=1); tl.fromTo(bB4, 3.88, dict(scale=1.1), 1.4, "power2.out", scale=1.0)
tl.fromTo(handB, 2.85, dict(y=160, rot=4), 0.5, "power3.out", y=0, rot=0)
tl.to(handB, 3.35, 1.5, "sine.inOut", y=-16, rot=-1.5)
tilt_out(B, 4.90, 1920)

# ----- C 4.90-9.47
show(C, 4.90, 9.47)
tilt_in(C, 4.90, -1920)
tl.set(C.cam, 4.90, ox=740, oy=1080)
tl.fromTo(C.cam, 4.90, dict(scale=1), 3.25, "none", scale=1.04)
tl.to(C.cam, 8.15, 0.45, "expo.out", scale=1.32)
tl.to(C.cam, 8.60, 0.6, "none", scale=1.36)
draw(qc, 5.05, 0.7); draw(qg, 5.15, 0.6)
tl.fromTo(qdot, 5.75, dict(y=-140, opacity=0), 0.32, "bounce.out", y=0, opacity=1)
tl.to(qsvg, 6.40, 0.4, "power3.inOut", x=-210, y=-70, scale=0.62)
tl.to(qsvg, 7.12, 0.2, "power2.in", opacity=0, scale=0.3)
drop(stoC, 6.45, 12, 0.45)
drop(glassC, 7.08, -15, 0.42)
draw(pathC, 7.72, 0.7)
tl.fromTo(arrowC, 8.40, dict(opacity=0, scale=0.2), 0.18, "back.out(3)", opacity=1, scale=1)
tl.to(stoGlowC, 8.45, 0.5, "power2.out", opacity=0.85)
whip_out(C, 9.18)

# ----- D 9.18-15.85
show(D, 9.18, 15.85)
whip_in(D, 9.18)
tl.set(D.cam, 9.18, ox=479, oy=953)
tl.fromTo(D.cam, 9.46, dict(scale=1), 4.7, "none", scale=1.06)
tl.to(D.cam, 14.20, 0.55, "expo.out", scale=1.36)
tl.to(D.cam, 15.32, 0.48, "power3.in", scale=7)                       # zoom-through into the glass
tl.fromTo(mapW, 9.30, dict(y=900, rot=-10), 0.6, "expo.out", y=0, rot=-3)
tl.fromTo(p57, 9.55, dict(y=-70, opacity=0, rot=-9), 0.3, "back.out(2)", y=0, opacity=1, rot=-3)
roll(p57, 57, 9.69, 0.85)
tl.fromTo(mapRed, 10.90, dict(clip=0), 0.8, "power2.inOut", clip=150)  # red fill spreads from a point
tl.fromTo(card, 12.25, dict(y=1000, rot=-9, opacity=0), 0.5, "expo.out", y=0, rot=-3, opacity=1)
tl.fromTo(card, 12.70, dict(pin_s=2.2, pin_o=0), 0.15, "power3.out", pin_s=1, pin_o=1)
drop(glassD, 13.68, 25, 0.4)
tl.fromTo(dustD, 14.08, dict(scale=0.3, opacity=0.7), 0.5, "power2.out", scale=1.8, opacity=0)
draw(ringD, 14.35, 0.4)

# ----- F 15.62-17.96
show(F, 15.62, 17.96)
tl.fromTo(F, 15.62, dict(opacity=0), 0.18, "none", opacity=1)
tl.set(F.cam, 15.62, ox=540, oy=1100)
tl.fromTo(F.cam, 15.62, dict(scale=1.6), 0.63, "expo.out", scale=1.0)
tl.to(F.cam, 16.25, 1.65, "none", scale=1.05)
tl.fromTo(tnF1, 15.95, dict(x=760, rot=-50), 0.9, "power3.out", x=0, rot=0)
tl.fromTo(tnF2, 16.12, dict(x=-700, rot=40), 0.9, "power3.out", x=0, rot=0)
tl.fromTo(tnF3, 16.30, dict(x=700, rot=35), 0.9, "power3.out", x=0, rot=0)
tl.to([tnF1, tnF2, tnF3], 17.00, 0.9, "sine.inOut", y=-24, rot=8)
tl.to(fGlowF, 16.80, 0.3, "power2.out", opacity=1)
for i, b in enumerate(bubbles):
    tl.fromTo(b, 15.70 + (i % 4) * 0.08, dict(y=0, opacity=0), 2.2, "none", y=-760 - (i % 3) * 120, opacity=0.85)
tilt_out(F, 17.52, -1920)

# ----- G 17.52-23.26
show(G, 17.52, 23.26)
tilt_in(G, 17.52, 1920)
tl.set(G.cam, 17.52, ox=740, oy=1150)
tl.fromTo(G.cam, 17.95, dict(scale=1), 2.25, "none", scale=1.04)
tl.to(G.cam, 20.22, 0.48, "expo.out", scale=1.5)
tl.keyframes(G.cam, 21.86, [dict(x=12, dur=.05), dict(x=-9, dur=.05), dict(x=5, dur=.05), dict(x=0, dur=.05)])
# note #3: the real thali and chai fall from the top, through the food pipe, into the stomach
tl.set([foodG, chaiG], 0, xp=-50, yp=-50)
tl.set(foodG, 17.52, x=444, y=-300, scale=1, rot=-20)
tl.keyframes(foodG, 17.62, [dict(x=444, y=470, rot=0, dur=.38, ease="power2.in"),
                            dict(x=470, y=690, scale=.62, dur=.25, ease="none"),
                            dict(x=560, y=860, scale=.55, dur=.22, ease="none"),
                            dict(x=640, y=1140, scale=.9, rot=10, dur=.3, ease="power2.out")])
tl.set(chaiG, 17.52, x=444, y=-300, scale=1, rot=25)
tl.keyframes(chaiG, 18.44, [dict(x=444, y=470, rot=0, dur=.36, ease="power2.in"),
                            dict(x=470, y=690, scale=.68, dur=.24, ease="none"),
                            dict(x=560, y=860, scale=.6, dur=.2, ease="none"),
                            dict(x=830, y=1110, scale=.95, rot=-8, dur=.3, ease="power2.out")])
tl.to(foodG, 19.20, 0.35, "power2.inOut", x=665, rot=0)                 # "saath milte hain": they meet
tl.to(chaiG, 19.20, 0.35, "power2.inOut", x=845, rot=0)
tl.to([foodG, chaiG], 20.15, 0.3, "power2.in", opacity=0, scale=0.3)   # make room for iron + tannin
tl.to(poolG, 19.25, 0.5, "power2.out", opacity=0.8)
for i, s in enumerate(irons):
    tl.fromTo(s, 20.40 + i * 0.07, dict(scale=0, opacity=0), 0.3, "back.out(2.2)", scale=1, opacity=1)
tl.fromTo(tg1, 20.80, dict(x=-640, y=-160, rot=-70, opacity=0), 0.7, "power3.out", x=0, y=0, rot=0, opacity=1)
tl.fromTo(tg2, 20.92, dict(x=560, y=-120, rot=60, opacity=0), 0.7, "power3.out", x=0, y=0, rot=0, opacity=1)
tl.fromTo(tg3, 21.04, dict(x=-480, y=300, rot=50, opacity=0), 0.7, "power3.out", x=0, y=0, rot=0, opacity=1)
tl.fromTo(lockW, 21.56, dict(y=-1900, opacity=0), 0.3, "power4.in", y=0, opacity=1)
tl.set(lockOpen, 21.88, opacity=0); tl.set(lockClosed, 21.88, opacity=1)   # state swap: the lock snaps shut
tl.fromTo(lockW, 21.88, dict(scale=1.15), 0.18, "power2.out", scale=1)
tl.fromTo(irs, 21.92, dict(gray=0, bright=1), 0.4, "power2.out", gray=0.6, bright=0.45)
whip_out(G, 22.96)

# ----- J 22.96-30.22
show(J, 22.96, 30.22)
whip_in(J, 22.96)
tl.set(J.cam, 22.96, ox=540, oy=1130)
tl.fromTo(J.cam, 23.24, dict(scale=1), 2.7, "none", scale=1.03)
tl.to(J.cam, 25.80, 0.5, "expo.out", scale=1.16)                     # punch-in on "iron absorb"
tl.to(J.cam, 26.30, 1.5, "none", scale=1.19)
for k, i in enumerate((1, 4, 6, 9)):                                  # the 4 that still absorb pulse
    tl.fromTo(tbs[i], 26.35 + k * 0.12, dict(scale=1), 0.22, "power2.out", scale=1.14, yoyo=True, repeat=1)
tl.to(J.cam, 27.85, 0.5, "power2.inOut", scale=1.0)
tl.to(J.cam, 28.35, 1.6, "none", scale=1.03)
tl.fromTo(tray, 23.10, dict(y=900, rot=6), 0.5, "expo.out", y=0, rot=0)
for i in range(10):
    drop(tbs[i], 24.10 + i * 0.075, (1 if i % 2 else -1) * (20 + i * 3), 0.42)
for k, i in enumerate((0, 2, 3, 5, 7, 8)):
    tl.fromTo(tbs[i], 25.05 + k * 0.08, dict(gray=0, bright=1), 0.3, "power2.out", gray=1, bright=0.55)
    tl.to(tbs[i], 25.05 + k * 0.08, 0.3, "power2.out", scale=0.8)
tl.fromTo(p60, 24.95, dict(y=-70, opacity=0, rot=6), 0.3, "back.out(2)", y=0, opacity=1, rot=2)
roll(p60, 60, 25.05, 0.8)
drop(bowl1, 28.00, -28, 0.4)
drop(bowl2, 28.28, 24, 0.4)
whip_out(J, 29.92)

# ----- L 29.92-31.96
show(L, 29.92, 31.96)
whip_in(L, 29.92)
tl.set(L.cam, 29.92, ox=540, oy=1100)
tl.fromTo(L.cam, 29.95, dict(scale=1), 2.0, "none", scale=1.06)
tl.fromTo(handL, 30.00, dict(y=760, rot=8), 0.55, "power3.out", y=0, rot=0)
draw(tickL, 30.84, 0.26, "power2.out")
tilt_out(L, 31.52, -1920)

# ----- M 31.52-35.62
show(M, 31.52, 35.62)
tilt_in(M, 31.52, 1920)
tl.set(M.cam, 31.52, ox=535, oy=1083)
tl.fromTo(M.cam, 31.95, dict(scale=1), 1.1, "none", scale=1.05)
tl.to(M.cam, 33.05, 1.85, "power1.inOut", scale=1.15)
tl.to(M.cam, 34.90, 0.7, "none", scale=1.17)
tl.fromTo(clockW, 31.68, dict(x=900, rot=14), 0.5, "expo.out", x=0, rot=0)
tl.set(hourH, 31.52, rot=30)
tl.fromTo(minH, 33.10, dict(rot=0), 1.8, "power2.inOut", rot=360)
tl.to(hourH, 33.10, 1.8, "power2.inOut", rot=60)
tl.to(wedge, 33.10, 1.8, "power2.inOut", sweep=1)
tl.to(wedge, 34.90, 0.25, "power1.out", alpha=0.85)
whip_out(M, 35.32)

# ----- N 35.32-39.50
show(N, 35.32, 39.6)
whip_in(N, 35.32)
tl.set(N.cam, 35.32, ox=540, oy=1100)
tl.fromTo(N.cam, 35.60, dict(scale=1.12), 3.9, "power1.out", scale=1.0)
tl.fromTo(thaliN, 35.48, dict(x=-800, rot=-15), 0.45, "expo.out", x=0, rot=0)
tl.fromTo(glassN, 36.38, dict(x=800, rot=15), 0.42, "expo.out", x=0, rot=0)
tl.fromTo(divN, 36.55, dict(sy=0), 0.3, "power3.out", sy=1)
tl.fromTo(pillN, 36.80, dict(scale=0), 0.3, "back.out(2)", scale=1)
for i, b in enumerate(trs):
    tl.fromTo(b, 37.40 + i * 0.06, dict(scale=0, y=40), 0.28, "back.out(2.5)", scale=1, y=0)
draw(tickN1, 38.00, 0.26, "power2.out")
draw(tickN2, 38.30, 0.26, "power2.out")

# ======================================================================== titles (17 pairs)
title("KHANE KE BAAD", "GARAM CHAI?", "gold", 0.10, 1.47, 2.78)
title("INDIA MEIN HAR GHAR KI", "AADAT", "peach", 2.90, 3.85, 4.80)
title("PAR KYA AAPKO", "PATA HAI?", "gold", 5.10, 5.58, 6.30)
title("AAPKE PET MEIN", "ROZ KYA KARTI?", "pink", 6.40, 7.70, 9.15, size2=128)
title("INDIA MEIN", "57% IRON KAMI", "pink", 9.40, 10.00, 13.30, size2=132)
title("AUR EK BADA REASON", "YAHI AADAT", "peach", 13.60, 14.40, 15.30)
title("CHAI MEIN HOTA HAI", "TANNIN", "cyan", 15.85, 16.80, 17.50)
title("KHANA + CHAI", "SAATH MILTE HI", "gold", 17.70, 19.12, 20.10)
title("TANNIN IRON KO", "PAKAD LETA HAI", "cyan", 20.25, 20.84, 21.52)
title("TANNIN IRON KO", "LOCK KAR DETA", "pink", 21.54, 21.59, 22.93, instant=True)
title("ISKA", "RESULT?", "gold", 23.05, 23.24, 23.98)
title("AAPKI BODY", "60% TAK KAM", "pink", 24.05, 24.51, 27.62)
title("KHANA KITNA BHI", "HEALTHY HO", "gold", 27.90, 28.38, 29.88)
title("TO CHAI CHHODNI", "NAHI HAI", "lime", 30.05, 30.84, 31.48)
title("BAS EK RULE", "1 GHANTE KA GAP", "gold", 31.70, 33.10, 35.28, size2=130)
title("KHANA ALAG", "CHAI ALAG", "lime", 35.48, 36.38, 37.15)
title("TABHI DONO KA", "POORA FAYDA", "lime", 37.28, 37.83)

# ======================================================================== sound
# R.voice("assets/audio/voiceover.wav")            # the original voice was removed from the shared skill
R.music(procedural=True, switch=29.0)               # dark -> calm on the first fix line ("to chai chhodni nahi hai")
# the V4 cue list, unchanged (old names map to the code-made SFX: see mm_audio.ALIASES)
CUES = """whoosh_soft 0.03 1.2 .40|swoosh_light 1.50 .6 .35|boom_low 1.93 1.0 .38|whoosh_soft 2.76 .9 .42
metal_click 3.40 .4 .30|metal_click 3.88 .4 .30|whoosh_riser 4.80 1.0 .40|swoosh_light 5.05 .8 .35
metal_click 5.92 .4 .40|boom_low 6.90 1.0 .42|metal_click 7.50 .4 .40|whoosh_soft 7.72 .9 .35
whoosh_soft 9.15 .9 .42|swoosh_light 9.32 .8 .38|metal_click 9.80 .3 .35|metal_click 10.05 .3 .35
metal_click 10.30 .3 .35|metal_click 10.55 .3 .40|boom_low 10.90 1.2 .42|swoosh_light 12.25 .8 .38
metal_click 12.72 .4 .40|boom_impact 14.08 1.2 .45|whoosh_riser 15.15 1.0 .42|riser_clean 16.60 .9 .30 1.3
whoosh_soft 17.48 .9 .40|swoosh_light 17.62 .8 .38|swoosh_light 18.44 .8 .38|boom_low 19.20 .9 .30
metal_click 38.00 .4 .35|riser_clean 20.20 1.3 .32 1.3|metal_click 21.86 .4 .50|boom_impact 21.88 1.2 .45
whoosh_soft 22.93 .9 .42|swoosh_light 23.12 .7 .35|metal_click 24.52 .3 .28|metal_click 24.75 .3 .28
metal_click 24.97 .3 .28|metal_click 25.20 .3 .30|boom_low 25.10 1.2 .40|metal_click 25.55 .3 .35
metal_click 25.85 .3 .38|boom_low 28.38 .8 .30|boom_low 28.66 .8 .30|whoosh_soft 29.88 .9 .42
ding_bell 30.86 1.2 .35|whoosh_riser 31.45 .9 .38|metal_click 33.20 .3 .30|metal_click 33.55 .3 .30
metal_click 33.90 .3 .30|metal_click 34.25 .3 .30|metal_click 34.60 .3 .30|ding_bell 34.90 1.4 .40
whoosh_soft 35.28 .9 .42|swoosh_light 36.38 .8 .38|metal_click 36.82 .4 .40|riser_clean 37.30 1.0 .32 1.3
ding_bell 38.30 1.2 .40"""
for c in CUES.replace("\n", "|").split("|"):
    f = c.split()
    R.sfx(f[0], float(f[1]), float(f[3]), float(f[2]), float(f[4]) if len(f) > 4 else 0.0)

if __name__ == "__main__":
    R.run()
