---
name: checking-house-models
description: Checks a floorplan house model before anyone sees it - the plan check of every wall face against the PDF, the footage check, and an independent comparison of a render with the panel or frame it was built from - and turns what is off into a list for the owner. Use after building or changing the model, before showing the owner any picture of it, and when the owner says something is wrong.
---

# Checking house models

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The commands are in `guide/07-check.md`. Run the checks in this order; each finds what the one before cannot.

## 1. Against the drawings

`.venv/bin/python tools/model/plan_check.py HOME.toml`, with a `[[plans.check]]` for every floor. Read its lines:

| Line | Means | Do |
|---|---|---|
| `OFF  NAME: face at x ..., the plan is +60 mm from it` | a wall face with no plan line within 10 mm | read the drawing again for that wall; if the reading holds, fix `build.py` |
| `MISSING a wall face at y ...` | the plan draws a wall the model has not (needs `[plans] wall_pen`) | find it on the sheet; build it, or note why it is not a wall |
| `IN THE ROOM ROOM: NAME` | something in Walls stands inside a room | a rail or a counter may be meant; otherwise a wall is in the wrong place |

The pictures in `build/plan-check/` show the plan grey and the faces green or red. Never move a wall to make the check pass without reading the sheet again; never move one to suit the video without the owner's yes.

## 2. The model against itself

`blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/model/model_check.py -- HOME.toml`: doors and drawers that hit something when swung, loose things floating or sunk more than 3 cm, holes and cliffs in the ground. Fix each in `build.py`; a thing meant to hang gets `check_skip = "hangs"` (also `into`, `swing`, `ground`), never an exception by name. On the first house nobody read this check's output after it ran; read it and act on every line, or say why not.

## 3. Against the footage

The `check-with-footage` skill, or the `footage-checker` agent for a whole clip. Watch and count first: most of what was wrong with the first house was found by counting steps, panes and posts in one walk-round, before any camera was placed.

## 4. An independent look

Render the changed part from the same place as the panel or frame it was built from. Give a fresh `picture-comparer` agent the two image paths and no numbers or claims. It returns PASS or FAIL per feature. Fix what fails, render again, and ask a new one: one that has seen your fix is no longer independent. On the first house such a reviewer, given only frames and a render, found a path too long, planter boxes too tall and bushes with the wrong leaves in a part of the garden already placed from the video.

Keep checks in proportion: one round after a change, not a sweep of every view.

## 5. The list for the owner

One line per difference: what, the sheet, the time in the clip, and the path of the picture of the model over the frame. Ask which was built when the drawing and the video disagree; change the build script after the answer. Keep the list in the house's folder with what was done about each.

## Done when

The plan check prints nothing off and nothing missing; `model_check.py` has nothing to look at; every reading the footage can see is `ok`; a fresh `picture-comparer` passes; every difference on the list has the owner's answer.
