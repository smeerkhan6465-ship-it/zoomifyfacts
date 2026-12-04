# Worked example: the V4 chai demo ("Chai & Iron", approved 2026-11-23)

The approved reel built with this style: 39.5 s, 14 sets, 24 beats, 17 title pairs. It passed the user's review
after 5 notes (all fixed) and the motion gate. This `reel.py` is a line-by-line port of the approved HyperFrames
`index.html` (in `growithAST/mm-reels`) to `mm_engine`, checked frame by frame against stills of the original.

`python3 reel.py --snap` (stills) · `python3 reel.py --preview` · `python3 reel.py` (final MP4, ~1 min on 4 cores).
Measured: render 59 s on 4 cores, motion gate PASS, median 8.34, 0% still (HyperFrames original: 7.72).

All images come from `assets/library/` by name; nothing is copied here. The original voice-over and music bed
were removed from the shared skill, so this plays the 57 V4 SFX cues (code-made) and a code-made dark → calm bed
switching at 29.0 s. Add your own voice with `R.voice("…wav")` to hear it voiced.

What to copy from `reel.py`:
| Want | Look at |
|---|---|
| Hook: thali slides in, chai glass drops, punch-in, steam | scene A |
| Same hand + glass while the background swaps on each word | scene B |
| Red 3D `?` drawn stroke by stroke (gradient stroke), red arrow with a popping head | scene C |
| Printed map, red fill spreading from a point (`clip`), split-flap `57%`, pinned NFHS-5 card, zoom-through | scene D |
| Floating molecules, bubbles | scene F |
| Food + chai falling through the food pipe (keyframes), padlock drops and snaps shut (state swap), shake | scene G |
| Tablets raining into a tray, 6 turn grey (`gray`, `bright`), 4 pulse (yoyo) | scene J |
| Brass clock with code hands (`line` + `rot`) and a gold time wedge (`pie`) | scene M |
| Side-by-side with divider + pill, ticks below both items | scene N |

- `BEAT_SHEET.md`: how the voice-over became 24 beats (written before the review; `reel.py` has the fixes).
- `IMAGES_NEEDED.md`: the 8 plate and 15 prop prompts that worked (now in the library under plain names:
  `P1_thali` = `thali_top.png`, `P2` = `chai_glass_top`, `P3` = `hand_holding_chai`, `P4/P4b` = `india_map_paper(_red)`,
  `P5` = `molecule_amber`, `P6` = `iron_sphere_glow`, `P7/P7b` = `padlock_open/closed`, `P8` = `wood_tray_10_slots`,
  `P9` = `red_tablet_top`, `P10` = `bowl_palak_top`, `P11` = `bowl_chana_top`, `P13` = `brass_clock_no_hands`,
  `P14` = `stomach_3d`; plates `B1` teal_cloth_top, `B2` kitchen_blur, `B3` office_desk_blur, `B4` chai_tapri_dusk_blur,
  `B6` walnut_desk_top, `B7` tea_liquid_macro, `B8` stomach_cutaway_burgundy, `B10` emerald_tiles, `B11` mustard_paper).
- Differences from the HyperFrames original: the source card uses Noto Serif (Georgia isn't free to ship), so
  its headline wraps one word differently; whips use a directional motion blur instead of a round blur.
