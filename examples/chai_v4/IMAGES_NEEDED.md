# V4 chai demo — images to generate (23 needed + 1 optional)

*(Kept as written for the original project.)* Put every file in **`06_Edit/demo_chai_v4/assets/images_in/`** with the exact file name below (`.png` or `.jpg`).
The props are cut out afterwards (`scripts/cutout.py`), so you don't need transparent backgrounds.

## General rules for every image
- **No text, no letters, no numbers, no logos, no watermark** anywhere in the image.
- Photorealistic, soft studio light, rich colour, slight film grain, like a premium science-explainer still.

**Backgrounds (B):**
- Portrait **9:16**, the biggest size your tool gives (at least 1080x1920; 1440x2560 is better).
- **Keep the top 30% calm and empty.** The titles go there.
- No objects in the middle, because I place the props there.

**Props (P):**
- Square **1:1**, at least 1024x1024.
- **ONE object only**, whole, not cropped, centred, filling about 70% of the frame.
- Plain **flat light grey background (#D9D9D9)**, no shadow on the background, soft top light.
- Same camera angle as written in the prompt.

---

## Backgrounds (8 needed + 1 optional)

| File name | Prompt |
|---|---|
| `B1_teal_cloth.png` | Overhead top-down photo of an empty table covered with a deep teal textured cotton tablecloth, soft warm window light from the left, subtle wrinkles, dark vignette at the edges, empty, nothing on it, 9:16, no text |
| `B2_kitchen.png` | Warm Indian home kitchen in the morning, steel utensils and spice jars on shelves, sunlight through a small window, shallow depth of field, everything softly blurred, empty foreground, 9:16, no people, no text |
| `B3_office.png` | Modern Indian office desk in the evening, laptop and papers, warm desk lamp, city lights through the window behind, shallow depth of field, everything softly blurred, empty foreground, 9:16, no people, no text |
| `B4_tapri.png` | Roadside chai tapri stall in India at dusk, kettle steam, string lights, orange-purple sky, strong bokeh, everything softly blurred, empty foreground, 9:16, no people, no text |
| `B6_walnut_desk.png` | Overhead top-down photo of an empty dark walnut wood desk, rich grain, soft spotlight from the top centre, dark warm vignette, empty, nothing on it, 9:16, no text |
| `B7_tea_macro.png` | Extreme macro inside a glass of milky Indian masala chai, warm amber-brown liquid filling the whole frame, tiny bubbles, light rays shining through the liquid, dreamy depth, 9:16, no glass edges visible, no text |
| `B8_stomach_cutaway.png` | 3D anatomical cross-section of a human stomach, glossy pink-red tissue, interior visible with soft folds, centred in the lower 70% of the frame, on a deep burgundy (#3B0B1E) studio background with soft rim light, premium medical 3D render, 9:16, no labels, no text |
| `B10_emerald_tiles.png` | Straight-on photo of a wall of small glossy deep emerald green square tiles (#0F4A3E), soft light from the top, slight vignette, empty, 9:16, no text |
| `B11_mustard_paper.png` *(optional)* | Flat warm mustard-yellow (#E2B93B) paper studio backdrop, very subtle paper grain, soft spotlight in the centre, darker edges, empty, 9:16, no text. If you skip it, I draw the mustard in code. |

## Props (15 images, flat light grey background, one object each)

| File name | Prompt |
|---|---|
| `P1_thali.png` | Top-down view of a round steel thali with two rotis, a bowl of yellow dal, a bowl of aloo sabzi and a little salad, realistic Indian home food, isolated on a flat light grey background |
| `P2_chai_glass_top.png` | Top-down view of a small Indian cutting-chai glass full of hot milky masala chai, light foam on top, isolated on a flat light grey background |
| `P3_hand_chai.png` | Side view of an Indian man's hand holding a small glass of hot milky masala chai, the wrist entering from the right edge of the frame, natural skin, isolated on a flat light grey background |
| `P4_india_map.png` | Top-down view of a printed paper map of India on slightly aged cream paper, beige land with thin brown state borders, pale blue sea, the whole sheet visible with its paper edges, flat, no text, no labels, isolated on a flat light grey background |
| `P4b_india_map_red.png` | **The same map as P4, same framing and size**, but the whole India land area is filled with crimson red (#E02A4A), everything else identical, no text, isolated on a flat light grey background *(easiest: edit P4 in your tool and ask it to colour only the land red)* |
| `P5_tannin_molecule.png` | Glossy 3D ball-and-stick molecule model, amber and dark brown spheres with golden sticks, premium science render, isolated on a flat light grey background |
| `P6_iron_sphere.png` | A single glossy metallic sphere, dark red with orange glowing core, like an iron atom in a science render, isolated on a flat light grey background |
| `P7_padlock_open.png` | Front view of a brass padlock with its shackle open, realistic metal, isolated on a flat light grey background |
| `P7b_padlock_closed.png` | **The same brass padlock as P7, same angle and size**, shackle closed and locked, isolated on a flat light grey background |
| `P8_wood_tray.png` | Top-down view of a rectangular light wooden tray with 10 round empty slots in two rows of five, isolated on a flat light grey background |
| `P9_iron_tablet.png` | Top-down view of a single round glossy dark red iron supplement tablet, no markings, isolated on a flat light grey background |
| `P10_palak.png` | Top-down view of a small bowl of palak (spinach) sabzi, isolated on a flat light grey background |
| `P11_chana.png` | Top-down view of a small bowl of boiled kala chana, isolated on a flat light grey background |
| `P13_brass_clock.png` | Front view of a vintage brass wall clock with a cream face and black numbers, **WITHOUT any clock hands** (empty centre), isolated on a flat light grey background |
| `P14_stomach.png` | 3D glossy human stomach organ, pink-red, realistic medical render, whole organ visible, isolated on a flat light grey background |

*(There is no P12: I dropped beetroot, since two healthy bowls are enough.)*

## Things I draw in code (you don't need images for these)
Mustard studio (if B11 is skipped), red 3D question mark, steam, flip-counter plates (57%, −60%), the NFHS-5 evidence
card, green ticks, rings, the amber tea stream, crumbs, bubbles, the clock hands + gold time wedge, the divider + "60 MIN" pill,
titles, the notebook fold and holes.

## Sound
I use the free SFX already in this project (`06_Edit/demo_chai/assets/audio`): whoosh, swoosh, metal click, boom, ding,
riser, plus the same quiet dark bed. Nothing to generate.
