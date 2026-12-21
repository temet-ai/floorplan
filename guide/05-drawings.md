# 5. Catalog the drawings and read them

In: the architect's PDFs ([what to ask for](03-collect.md#the-architects-drawings)). Out: `plans/panels.json` and a page to browse every view, the sheets registered in `home.toml`, and `reading.md`, every fact the model will be built from, each with its sheet.

## Make the catalog

```
.venv/bin/python tools/plans/catalog.py HOME.toml sheets        # every page of every PDF as a picture at 150 dpi, with its size
```

Look at each page and write `panels.json` in the plans folder: one entry for each view on a sheet (a floor plan, a section, an elevation, a detail), with the box it fills on the page in pixels:

```json
[{"name": "ground-floor", "title": "Ground floor, W-01", "group": "floor-plans", "source": "sheets/weatherwax-cottage_p1.png", "box_px": [236, 118, 1535, 1180], "status": "CONSTRUCTION"}]
```

`box_px` is left, top, width and height. A view that a later revision replaces gets `"superseded_by"` with the new one's name; it is kept and no longer shown. Then:

```
.venv/bin/python tools/plans/catalog.py HOME.toml               # cuts the panels, writes plans/index.html
```

`index.html` is for finding a view and looking at it. Never measure on a panel picture: at 150 dpi one pixel is 8.5 mm at 1:50 and 17 mm at 1:100, and a line one pixel wide can sit a wall's thickness away from where it is drawn.

## Read sizes from the PDF

The PDF holds every line and figure as a vector with an exact position. `drawing.py` reads them:

```
.venv/bin/python tools/plans/drawing.py text  --home HOME.toml --panel ground-floor 'bed|^\d{3,5}$'
.venv/bin/python tools/plans/drawing.py crop  --home HOME.toml --panel ground-floor --box 0,0,6000,4000 crop.png
.venv/bin/python tools/plans/drawing.py lines --home HOME.toml --panel ground-floor --box 0,0,6000,4000 --dir v --min 600
```

- `text` finds where a word or a figure is written.
- `crop` makes a sharp picture with a ruler in real millimetres, for looking.
- `lines` lists the lines that run one way, with the steps between them and the width of the pen.

Positions are real millimetres from the panel's top left corner, x to the right and y down. Once the sheet is registered (below), each line also prints where it lies in the model.

![A crop of the example's ground floor at 1:50 with a ruler every 500 mm along the edges: the corner of the front room, its wall, the 1200, 1500 and 1900 dimensions above it, and the dash-dot edge of the loft over it](pictures/drawing.jpg)

How to read a sheet:

- Crop wide first, so the whole thing is in the picture before any part of it is measured.
- A written figure and the spacing of its lines must agree. On some sheets the figures are drawn as lines, so `text` misses them and the crop shows them.
- Room labels such as `3,8m x 4,7m` can give the depth first. Check them against the lines.
- Tell walls from dimension lines, furniture and door swings by the pen's width in `lines`: on the example, walls are drawn at 0.9 and dimension lines at 0.3.
- Step lines on a plan are risers. A flight has one tread fewer than it has risers.
- Dash-dot lines are above the cut of the plan: a loft edge, a roof overhang, a beam. They are real; find them drawn solid on the floor above.
- A scale from the title block is a guess until one written dimension agrees with the lines (`--scale` overrides it).
- Find north on the site plan and put it in `home.toml` (`[place] north`).
- Levels: pick one floor as zero and write every other level against it (`model z = (level - zero) / 1000`). Sheets of different statuses can carry different figures for the same floor; take them all from one source.
- When two sheets disagree, the rule in [which drawing counts](03-collect.md#which-drawing-counts) decides. Write down both readings and their sheets.

When a reading clashes with another sheet, the model or the video, read the drawing again at full zoom on every sheet that draws the thing before calling it a difference. On the first house every "discrepancy between sheets" that was written down turned out to be a misreading or an earlier design ([lessons](lessons.md#reading-the-drawings)).

## Write the readings down

Before building anything, write each fact in `reading.md`, one line per fact, with the sheet it came from and how it is known: drawn, written on a sheet, seen in the video, the owner's word, or a guess. `example/reading.md` is the form:

| What | Value | Sheet |
|---|---|---|
| Outside of the cottage | 10800 x 7200, walls 250, inner walls 120 | W-01 |
| Windows, street side | X 1200 to 2700 and 7600 to 9100, sill 900, head 2100 | W-01 |

## Register a sheet

So that a panel's millimetres turn into the model's metres, give it a corner and a scale in `home.toml`:

```toml
[plans.sheets.ground-floor]
corner = [-1.5019, 8.7009]     # where the panel's top left corner lies in the model, in metres
scale = 50
```

Choose one point of the sheet as the model's origin first: the build script counts its millimetres from there (the example uses the house's top left corner, at x 0, y 7.2). Call that point's model position x, y in metres, and its position on the panel X, Y in millimetres, read with `drawing.py lines`. The corner is then `x - X / 1000` and `y + Y / 1000`. Check it on a second point far from the first: `drawing.py` must print the model position the build script gives it.

Register every sheet that the model and the plan check use: each floor, the site plan, and the electrical, plumbing and garden sheets when their points go into the model.

## Ask the owner

Only when two sheets of the same status and date disagree, or a reading still clashes with the video after reading it again: show both sheets with the place marked, and the frame of video, and ask which was built.

Right when: every number in `reading.md` names its sheet; every sheet the model and the plan check use is registered; and `drawing.py` prints, for a second known corner, the model position the build script gives it.

## On the first house

The drawing set was 28 pages of PDF, cut into 95 views. The first model was measured off pictures of the sheets, and the owner corrected it 36 times in its first month, mostly for misread drawings and parts never drawn: the stairs 9 times, the site and fences 8 times. Reading the PDF's lines instead got every flight, landing and turn of the garage stair right on the first try.
