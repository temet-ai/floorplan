---
name: reading-drawings
description: Reads an architect's CAD PDFs for floorplan - makes the catalog of every view, reads sizes, levels, openings and stairs from the PDF's vectors with tools/plans/drawing.py, registers each sheet so its millimetres become the model's metres, and settles two sheets that disagree. Use when starting a house's drawings, before building any part of the model, whenever a size, level or count is in doubt, and before calling anything a difference between the model, the video and a drawing.
---

# Reading drawings

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The commands are in `guide/05-drawings.md`; this is how to use them well. For many crops, hand the reading to the `drawing-reader` agent so the pictures stay out of your context.

## The rule above the others

The drawings are right. When a reading clashes with the model, the video, a photo or another sheet, read the drawing again at full zoom on every sheet that draws the thing before writing anything down as a difference. On the first house every "discrepancy between sheets" that was written down was a misreading or an earlier design.

## Making the catalog

1. `catalog.py HOME.toml sheets` writes every page as a 150 dpi picture and prints its size. A page reported as "a picture only" is a scan: ask the person for the CAD export before reading it.
2. Look at each page and write one `panels.json` entry per view (plan, section, elevation, detail, schedule): `name` (short, lower case, what it is: `ground-floor`, `section-a-a`), `title` with the sheet number and revision, `group` (by area and view type), `source`, `box_px` as left, top, width, height in the sheet picture, and `status` from the title block.
3. A view replaced by a later revision gets `superseded_by`; keep it.
4. `catalog.py HOME.toml` cuts the panels and writes `index.html`. Use it to find views, never to measure.

## Reading a size

- Crop wide first (`drawing.py crop`), the whole room or wall run, and look at it before measuring any part.
- `drawing.py text` finds figures and labels; `drawing.py lines --dir v|h` gives each line, the steps between lines and the pen width.
- A written figure and its lines must agree. Where figures are drawn as lines, `text` misses them and the crop shows them.
- Measure between two faces of a span, never from one face: a single face matched to the other face of the same wall passes a spot check and is out by the wall's thickness.
- Room labels such as `3,8m x 4,7m` can give the depth first; the lines decide.
- Walls, dimension lines, furniture and door swings look alike in a picture; the pen width tells them apart.
- Step lines on a plan are risers; a flight has one tread fewer than risers.
- Dash-dot lines are above the cut: a loft edge, an overhang, a beam. Find them solid on the floor above.
- The title block's scale is a guess until a written dimension agrees with the lines; `--scale` overrides it.
- Levels: one floor is zero, every other level is written against it, all from one source.
- Never measure the drawing against the model, or anchor a registration on the model: the model's error goes into every reading after it. Anchor on the sheet: a corner, a level line, a boundary peg.

## Two sheets that disagree

The owner's word first, then the highest status (CONSTRUCTION, TENDER, COUNCIL, INFORMATION), then the later date. Electrical, plumbing and garden sheets are often later and closer to what was built. Write both readings with their sheets in `reading.md`; the video shows which was built; when it shows the other, the owner decides.

## Registering a sheet

`[plans.sheets.NAME] corner` is where the panel's top left corner lies in the model in metres: `x - X / 1000`, `y + Y / 1000` for a point at model x, y and panel X, Y mm. Check it on a second point far from the first: `drawing.py` must print the model position the build script gives that point. Register every sheet whose points go into the model or the plan check.

## Done when

Every fact the model needs is a line in `reading.md` with its sheet, status and date; every clash is written with both readings; every sheet used is registered and checked on a second point.
