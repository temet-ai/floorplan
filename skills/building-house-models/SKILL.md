---
name: building-house-models
description: Writes and changes a house's build.py for floorplan, the script that builds the whole Blender model from the drawing's readings in the sheet's own millimetres with tools/model/parts.py, saves it with tools/model/save.py so the owner's hand edits survive, and adds missing parts to parts.py for every house after. Use when building a house's model, changing any part of it, adding furniture, lamps, doors or garden, or when a live change in Blender has to go into the script.
---

# Building house models

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The commands and the rules the tools depend on are in `guide/06-model.md`; `example/build.py` is a whole house. Read `reading.md` before writing a line: every number in the script is a line there.

## Working

- The script is the model. A change made anywhere else (live in Blender, by hand in a `.blend`) goes into `build.py` the same day, or the next rebuild loses it.
- Build only what a drawing, the video, a paper or the owner shows. Where something must be there and nothing shows it, build it, name it as a guess in a comment, and tell the owner. On the first house a pergola, windows, a kerb and a fence were invented and had to be found and taken out later. List what was taken out under "Taken out as invented" in `differences.md`, so no later session builds it again.
- Build the house as it stands. A design that was drawn and never built goes in a folder of its own, not in the model.
- Positions are the sheet's millimetres through `parts.Plan`, counted from the point the drawing's dimension chains start at. Each part of the house can have its own `Plan` for the sheet it is read from (the garden from the garden plan, the lamps from the electrical sheet), with that sheet's registration.
- One object per thing, named for what it is, in the collection that says its kind. Never codes like `T-01`.
- Anything that can be picked up has `loose` set and stands on its own foot; a thing that opens has its origin on its hinge and an `open` figure; each lamp has its own glowing material and light.
- A fact true of the whole house (every window double glazed, every door frame the same) goes into the part that makes it, once, so everything built after has it.
- A part another house will need goes into `tools/model/parts.py`, tried on the example.

## Saving

`blender -b --factory-startup --python-exit-code 1 -P tools/model/save.py -- HOME.toml` is the only way the house's file is written. It keeps what the owner moved, added or deleted by hand. Before saving, look for an open Blender window on that file with unsaved changes, and ask. A test Blender gets its own `BLENDER_USER_CONFIG` folder.

## Big changes

When a block of the house moves (a wing read again 1.83 m off, on the first house), check every object against a build made before the change, not a few: spot checks passed while a retaining wall had turned inside out, a planter floated, a door was left without its wall and the ground had a 4 m cliff.

## Live in the owner's Blender

Use the `blender-live` agent with the Blender MCP server. One agent in that Blender at a time. Each call runs in a fresh namespace: call a function directly. Write what worked into `build.py` and rebuild.

## Materials that look wrong

Before changing a shader, find which object and material fill the pixels in question with a ray cast from the camera, and compare the feature size with a pixel: a gravel texture of 26 mm stones seen at 60 mm a pixel averages to grey whatever the node tree. In Blender's Mix node set to colour, `inputs['A']` is the number socket; pick sockets by type.

## Done when

`save.py` ends with `SAVED`; the plan check is clean (`checking-house-models`); a rebuild keeps the owner's moved furniture; every guess is named as one.
