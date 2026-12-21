---
name: drawing-dashboard-pictures
description: Draws a house's Home Assistant pictures with floorplan's tools/pictures/cutaway.py - the fixed isometric camera, the roof-off day and dusk pictures, a light layer per lamp zone, a mask per room, sprinkler station and alarm zone, storeys that lift off, the roof-on set and the house's own weather - packs and checks them. Use when drawing or redrawing a house's dashboard pictures, when a layer does not line up, glows in the wrong room, looks too dark or blurred, or when adding a lamp, room, zone or storey to the pictures.
---

# Drawing dashboard pictures

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The commands, the home.toml sections and what comes out are in `guide/08-pictures.md`.

## Before drawing

- The model is checked (`checking-house-models`) and `[cut]`, `[[storey]]`, `[lamps]`, `[rooms]`, `[alarm]` and `[things]` are in `home.toml`; stations come from `garden/areas.json` or the owner's garden map.
- The tools wait for `[render] need_mib` of free graphics memory before each picture and draw on the processor below `keep_mib`. Still run one big drawing job at a time: on the first house a second Blender drawing on the same 8 GB card filled it and the machine went down.
- Draw `all --small` first and look at it before the full set.

## The camera

`cutaway.py HOME.toml frame` prints `[view]` once. After the first pictures exist it never changes: every layer, mask and point is laid on the others and on pictures drawn months before. If a new camera is made in code, call `bpy.context.view_layer.update()` before using it: without it the camera stands at the world's middle, and on the first house the tilt-shift's sharp band fell across the garage and the gate.

## What makes the layers right

- Lamps are added as light, before the tone curve: each zone drawn alone in the dark, added to dusk while both are linear, and the layer solved so that screening it over the dusk picture gives that sum.
- What was cut off is put back for the lamp layers, hidden from the camera; with the roof simply off, a lamp lit the rooms beside it.
- What always glows (screens, a grow tent) is in the base pictures and in no lamp layer.
- Cut faces get a flat colour only the camera sees, changed with the daylight; in an ordinary material they light the rooms and glow at dusk.
- Dusk must be light enough to find every room with every lamp off; the first was "very dark" and went up about 1.5 stops.
- A room over other rooms is drawn in its place with a patch to lift it off. Rooms drawn larger in the picture's corners confused the owner. The patch is masked by where the two finished pictures differ, so it takes the storey's shadow with it.
- A mask in a bed set in paving needs the height of paving and soil together, holes filled from neighbours; otherwise the bed's mask goes missing.
- Tilt-shift: keep the house, the drive and the gate sharp; soften only the outer garden.
- Clean up noise on the graphics card too (`denoising_use_gpu`); on the processor it took four times as long as drawing the picture.

## The weather

`cutaway.py HOME.toml weather` after `all`. The sky and the sun are drawn apart, so a sun is never baked into a picture the weather mixer lights again. Work out where north is on the screen first: `build_map.py` prints the bearing the camera looks towards; on the first house the wind blew the wrong way for a day. Rain lands only where the sky is overhead; fog lies mostly over plants and grass, so doors and the gate stay readable. A set's manifest is written only after every file in it is made, and the card treats a missing picture as dark.

## Checking

`pack.py HOME.toml` must report one size for every picture, nothing missing, no point off the picture, and no part moved against the last set (`build/pictures/.last/`; delete it only after a change you meant). `align.py A B` checks two pictures; `pack.py HOME.toml --against SHOT.png` checks a screenshot from `bench.mjs` against the base. Then lay the layers over each other (the weather bench, or the example's `guide/pictures/steps.sh` way of screening them) and check each lamp lights only its room, each mask lies on its place, a lifted storey leaves no hard shadow edge, and at dusk every room can be found. Hand the pictures to a fresh reviewer given only the stills before showing the owner.

## Done when

`pack.py` is clean, the layered pictures pass the checks above, and the owner has seen the set on the dashboard.
