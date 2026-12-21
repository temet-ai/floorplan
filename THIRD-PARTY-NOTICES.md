# Third-party notices

floorplan is under the MIT licence (`LICENSE`). It ships the following work by others, each under its own licence, and uses the programs and packages listed after them without shipping them.

## Shipped in this repository

| What | Where | From | Licence |
|---|---|---|---|
| polygon-clipping, with splaytree and tslib inside it | `tools/garden-map/polygon-clipping.min.js` | github.com/mfogel/polygon-clipping; splaytree by Alexander Milevski; tslib by Microsoft | MIT; splaytree MIT; tslib Apache-2.0. The notices are kept in the file |
| The `blender-anything` skill | `skills/blender-anything/` | github.com/TiElixir/blender-anything, commit 4b9a32c | MIT, `skills/blender-anything/LICENSE` |
| The `blender-python-scripting`, `blender-modeling-modifiers`, `blender-shader-nodes` and `blender-scene-rendering` skills, and `skills/blender-mcp-setup.md` | `skills/` | github.com/ra100/blender-claude-plugin, commit 78e9151 | MIT, `skills/BLENDER-SKILLS-LICENSE.txt` |

## What the user installs

Python packages, from `requirements.txt`:

| Package | Licence |
|---|---|
| numpy | BSD-3-Clause |
| scipy | BSD-3-Clause |
| pillow | MIT-CMU |
| opencv-python-headless | Apache-2.0 |
| PyMuPDF | GNU AGPL-3.0, or Artifex's commercial licence |
| shapely | BSD-3-Clause |
| pycolmap | BSD-3-Clause |
| websocket-client | Apache-2.0 |
| pytest | MIT |

PyMuPDF reads the architect's PDFs (`tools/plans/`). It is installed from PyPI by whoever runs the tools and is not part of this repository; anyone who distributes floorplan together with PyMuPDF takes on PyMuPDF's terms.

Programs the tools run:

| Program | Licence | Used for |
|---|---|---|
| Blender | GPL-3.0 or later | building the model and drawing the pictures; the scripts in `tools/` that run inside Blender use its Python API |
| Home Assistant (the Docker image) | Apache-2.0 | the example's own Home Assistant |
| Playwright and Chromium | Apache-2.0; BSD-3-Clause | looking at the dashboard in a headless browser |
| ffmpeg | LGPL-2.1 or later, GPL in some builds | reading video |

floorplan is independent and not affiliated with the Blender Foundation, Home Assistant or Nabu Casa.
