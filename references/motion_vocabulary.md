# Motion vocabulary: camera moves, prop moves, counters

What the reference reels do and how to build each move with `mm_engine` (all on the one timeline `R.tl`, GSAP-style:
`tl.to(node, t, dur, ease, **props)`, `tl.fromTo(node, t, dict(from), dur, ease, **to)`, `tl.set(node, t, **props)`,
`tl.keyframes(node, t, [...])`). Values marked *(m)* were measured, *(s)* read off contact sheets; the rest are
starting values to tune by eye. Every helper named here (`drop`, `roll`, `draw`, `whip_in`, `tilt_in`, `title`,
`source_card`, `particles`) is in `scripts/mm_engine.py`, used in `templates/starter/reel.py` and `examples/chai_v4/reel.py`.

Props you can tween on any layer: `x y rot scale sx sy xp yp opacity blur gray bright` (+ `draw` on strokes, `clip`
on images, `sweep`/`alpha` on a pie, `pin_s`/`pin_o` on a card, `d0 d1…` on counters). On a scene: `opacity x y
blur mblur vblur`; on its camera `S.cam`: `scale x y ox oy`. Randomness is seeded (`rnd()`, `RNG(seed)`), so every
render is identical.

**Render-proven in mm_engine (the whole V4 chai demo was ported and matched frame by frame against the
HyperFrames original):** transforms and opacity, `keyframes`, yoyo/repeat pulses, stroke draw-ons, circle
`clip` reveals, gradient titles with glow, `blur` / `gray` / `bright` filters on props and groups, clock hands
rotating around a pivot, the time wedge (`pie`), the scale-7 zoom-through. Whips use a real **directional**
(horizontal) motion blur, tilts a vertical one. Starting point for any new reel: `examples/chai_v4/reel.py`.

### 3a. Camera moves (on the scene camera `S.cam`)
Which move to use for which line, and the `look` / `follow` / `shake` / `rack` / `depth` helpers: `references/camera_to_explain.md`.

| Move | Seen in | Build (starting values) |
|---|---|---|
| Drift | every shot | `scale 1.00→1.05`, ease `none`, whole scene (`drift(S, t0, t1, x, y)`) |
| Reframe on a word | map: Americas → India; bed: family → slippers | `look(S, t, x, y, s, 0.6–0.9, "power3.inOut")` to a new region of the plate |
| Punch-in | bed wide → man's face; molecule → blood cell | `scale ×1.3–1.6` in 0.35 s `expo.out` toward the subject |
| Tilt transition | pink wall + tap → sunset sky (hook) | `tilt_out(A, t, 1920)` + `tilt_in(B, t, -1920)` (0.45 s `power2.inOut`, vertical motion blur), or one tall 1080×3840 plate and `look()` down it |
| Whip-pan | man → wife on the same bed; bowl entering | `whip_out(A, t)` + `whip_in(B, t)`: `x ±1080` in 0.28 s (`power3.in` out, `power3.out` in) with horizontal motion blur (`mblur 16→0`) |
| Zoom-through | dark hole in a pot → next scene; into a molecule | `tl.to(S.cam, t, 0.45, "power3.in", scale=7)` with the origin on the dark/central point; next scene starts at `scale 1.25–1.6→1` `expo.out` |
| Pull-back out of a frame | face inside a phone/mirror frame → full face | start `scale 0.55` with the frame PNG on top, tween to 1.0 and fade the frame |

### 3b. Prop moves
| Move | Seen in | Build (starting values) |
|---|---|---|
| **Drop & settle** | coins raining and stacking into bar columns; pots raining into a grid; products piling into a heap; coal falling into the stove; element tiles slamming down | `drop(node, t, rot)`: from `y:-2300, rot:±25, blur 6` to rest in 0.45 s `power4.in`, then a 0.16 s squash (`sy .86→1, sx 1.06→1`); `S.prop(..., contact=True)` adds the contact shadow that grows as it lands; stagger 0.06–0.12 s; a `tick`/`click` SFX per landing (or every 3rd for big piles) |
| **Stack into a chart** | coin columns on US/Brazil vs a short one on India | same drop, each coin lands `-14px` higher than the last; the column height is the data |
| **Traveller across cuts** | virus ball falls out of the night sky, lands on the map, rolls across countries, rolls off | put the prop on `R.traveller()` (a layer **above** the scenes), so it keeps moving while the scene under it changes; `x/y/rot` keyframes |
| **Fill spreads from a contact point** | each country turns red as the virus touches it; brain turns gold; stomach glows | a pre-coloured state image `img = G.image(..., clip=0, clip_at=(.42, .40))` revealed by `tl.fromTo(img, t, dict(clip=0), 0.4–0.8, "power2.inOut", clip=150)` |
| **State swap on the same plate** | window night → morning; coal lit → dead; lungs pink → grey; hair full → thin; heads → bald heads one by one | stack state B over A; reveal with a soft radial mask or 0.35 s opacity; for "one by one", reveal small masked spots in stagger |
| **Constant foreground, changing background** | the same hand + glass while festival → street → party swap behind it on each word | foreground PNG stays; background plates hard-swap on the words (0.08 s), a small push on each swap |
| **Hand action** | hand pushes the door bolt, breaks the glass, crushes a puri, lifts the stove, holds the phone | cut-out hand enters from the frame edge (`y +500 → 0`, 0.45 s `power3.out`), state swap for the action (whole → crushed + splash bits), exits down |
| **Light travelling along a path** | liquid going through the stomach; signal along a nerve | `S.stroke("M … C …", width, color, draw=0, filters=[("glow", 9)])` + `draw(stroke, t, dur)`; a clip reveal for "filling" |
| **Pinned evidence card** | Tribune headline with tape; research paper with a red pushpin | `source_card(S, x, y, "SOURCE · YEAR", "exact quote", "publisher", t)`: cream card slides up rotated −3°→−1.5°, 0.5 s `expo.out`; pin pops (`pin_s 1.4→1`); real serif text (Noto Serif), never baked into an image |
| **Tags and labels** | luggage tags with country names under each pot group; "30 CM" dimension line | tag PNG (`S.group` with the PNG + `label()`) drops and swings (`rot 12→-4→0`); dimension arrows draw outward from the centre |
| **Stamp** | rubber stamp hits and leaves red "DHT" | stamp drops, squashes, lifts away; ink mark `scale 1.3→1, rotation -8, opacity 0→0.9` at the hit frame |
| **Draw-on marks** | red X over sour food, green tick on the coated pan, ring around a region | strokes drawn with `draw(stroke, t, 0.3)`, 0.3 s each |
| **Spotlight reveal** | dark brown stage, a yellow spot fades up, then the molecule appears in it | `S.blob(...)` radial spot `scale 0.3→1, opacity 0→1`, prop pops 0.2 s later |
| **Ambient life** | dust in light beams, bubbles rising, sparks, confetti | `particles(S, t0, t1, n=…)`: 10–25 small elements on slow seeded drifts; keeps frames alive between beats |

### 3c. Counters (physical, not a UI widget)
- **Split-flap plate:** cream plate (`#F3E6CC`) with a thin red double border, dark tiles (`#2B2118`) with
  cream digits, and a **regular-weight red unit label printed on the plate** (`OILS`, `/100`, `%`). Slight
  rotation (−2°) and a soft drop shadow, so it reads as an object on the table.
- **Date plate:** brass/wood frame, tiles `14 | JANUARY | 2024`, the month tile in red.
- `c = S.counter(x, y, "##", "%")` (`"−##"` for a fixed minus tile) and `roll(c, 57, t)`: digits roll as vertical
  strips with a full turn, motion-blurred while moving and sharp at the end; one `click` per digit settle.
- Avoid the chai demo's red frame with a grey caption under it (`ANEMIA IN INDIA`): it reads as UI.
