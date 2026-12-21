---
name: floorplan
description: Builds a house in Blender from its architect's drawings, checks it against the owner's phone video, draws isometric cutaway pictures with lamp, room, sprinkler and alarm layers, and puts them on a Home Assistant dashboard as a live house map. Use when someone has floor plans, CAD PDFs or construction drawings of a home and wants a 3D model, a dashboard of the house, a picture to tap rooms on, or wants an existing house model checked, extended or redrawn; when a reading of a drawing, a level or a size is in doubt; and when adding a room, lamp, sprinkler station, alarm zone or camera to the house map.
---

# Floor plans to Home Assistant

The repository's folder, which every path below starts from: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`.

`AGENTS.md` says how to work through the steps, when to stop and ask the person, and the rules; read it first. The table gives each task its page, skill and agent.

| To | Read | Skill or agent |
|---|---|---|
| check this machine has what each step needs, set up the Blender MCP server | `guide/01-set-up.md` | `setting-up-floorplan` |
| try every step on a made-up house first | `guide/02-try-the-example.md` | |
| know what to collect: drawings, video, photos, papers, the place, the owner's names | `guide/03-collect.md` | `working-with-the-owner` |
| start a house of one's own | `guide/04-your-house.md` | `python3 tools/new_house.py NAME` |
| read sizes off the architect's PDFs, register a sheet, settle two sheets that disagree | `guide/05-drawings.md` | `reading-drawings`, agent `drawing-reader` |
| make sense of a photo, a screenshot with a note, a sketch or a video frame | `guide/03-collect.md#pictures-and-sketches` | `reading-pictures` |
| build or change the model | `guide/06-model.md` | `building-house-models`, agent `blender-live` |
| check the model against the plan, the video or photos | `guide/07-check.md` | `checking-house-models`, `check-with-footage`, agents `footage-checker`, `picture-comparer` |
| rebuild a place from video alone, with no drawing | | `blender-anything` |
| draw the dashboard's pictures and the house's own weather | `guide/08-pictures.md` | `drawing-dashboard-pictures` |
| add weather, sprinklers and the garden map, alarm zones, cameras or things to tap, after the main steps | `guide/add-more.md` | `working-with-the-owner` |
| put the house on Home Assistant and look at it | `guide/09-home-assistant.md` | `deploying-the-house-map`, agent `dashboard-reviewer` |
| change something after the house is on the dashboard | `guide/10-changes.md` | |
| change one of the tools, or do something they do not cover | `guide/lessons.md` first | |
| write bpy | | `blender-python-scripting`, `blender-modeling-modifiers`, `blender-shader-nodes`, `blender-scene-rendering` |

Every house is one folder under `homes/` with a `home.toml` that all the tools read; `example/` is a whole one, from its plan to its dashboard.

Rules that hold at every step:

- Sizes come from the PDF's vectors (`tools/plans/drawing.py`), never from a picture of a sheet.
- The drawing is right. When a reading clashes with anything, read the drawing again on every sheet that draws it; the owner decides what differs.
- The build script is the model. Write every change there; save with `tools/model/save.py`, which keeps what the owner moved by hand.
- Build only what a drawing, the video, a paper or the owner shows. Mark a guess as a guess.
- The dashboard's camera never moves once it is in `home.toml`.
- Never ask the owner to measure. Ask for video, and ask about a decision only when it is the owner's.
- Footage, pictures and papers of a real home stay on its owner's machine.
