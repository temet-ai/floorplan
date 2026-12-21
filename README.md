# floorplan

A step-by-step guide, with the tools for each step, for putting a house on its Home Assistant dashboard as a picture you can tap. The picture shows the house from above at an angle with the roof off. Lamps that are on glow in it, sprinklers water, alarm zones light up, and a tap on a room opens its controls.

![A made-up cottage on the way from its plan to Home Assistant: its ground floor plan and the model with its roof off, and below them the dashboard at night in the rain, with the gate lawn watering and the loft lifted off](guide/pictures/path.jpg)

The picture is drawn from a Blender model of the house. A script builds the model from the architect's CAD drawings, and every wall is checked against them to within 10 mm. You need those drawings as PDFs, a Home Assistant, and a computer that runs Blender 5; phone video of the house helps. The guide is written so that a coding agent can carry out the steps and stop where it needs you: [AGENTS.md](AGENTS.md) is its starting page.

It was made on one real house, and `example/` holds a made-up cottage that goes the whole way, from a PDF plan to a Home Assistant running in Docker on your own machine.

## The steps

| Step | What you do | What you have at the end |
|---|---|---|
| [1. Set up](guide/01-set-up.md) | install Blender, uv and Docker, make the Python environment, and give your agent the skills and the Blender MCP server | `tools/check_setup.py` passing |
| [2. Try the example](guide/02-try-the-example.md) | run every step on the made-up cottage | the cottage on a Home Assistant of its own |
| [3. Collect](guide/03-collect.md) | get the drawings, video, photos, papers and names your house needs | the inputs, and which one counts when two disagree |
| [4. Start your house](guide/04-your-house.md) | make the house's folder | `homes/NAME/home.toml` |
| [5. Read the drawings](guide/05-drawings.md) | catalog the sheets and read every size from the PDF | `reading.md`, the sheets registered |
| [6. Build the model](guide/06-model.md) | write the build script | `build/model.blend` |
| [7. Check the model](guide/07-check.md) | hold it against the PDF, the video and the photos | a clean plan check, and a list of differences for the owner |
| [8. Draw the pictures](guide/08-pictures.md) | draw the dashboard's layers from one fixed camera | `build/pictures/` |
| [9. Put it on Home Assistant](guide/09-home-assistant.md) | tie the pictures to your entities and deploy | the house map dashboard |
| [10. Keep it up to date](guide/10-changes.md) | what to run again after a change | |

Those ten steps put the house on its dashboard with its rooms, its lamps, the roof and the storeys that lift off. [Add more](guide/add-more.md) adds the rest one piece at a time, when a house has it: the house's own weather, sprinklers and a garden map, alarm zones, cameras, and icons for any device.

Each page says what goes in and comes out, the commands, how to tell it is right, what to ask the owner, and what happened on the first house. [guide/lessons.md](guide/lessons.md) holds every rule the first house left behind, with what happened.

## Quick start

```
git clone https://github.com/temet-ai/floorplan && cd floorplan
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
python3 tools/check_setup.py
```

Then [step 2](guide/02-try-the-example.md) runs the example. With Claude Code, open this folder and ask it to take you through `guide/02-try-the-example.md`: it loads the skills in `skills/` and the agents in `agents/`, and offers the Blender MCP server from `.mcp.json`.

## What is in the folder

| Folder | What it holds |
|---|---|
| `guide/` | the steps, the lessons, and the scripts that draw the guide's pictures from the example |
| `tools/` | one folder per step: `plans/` reads the PDFs, `model/` builds and checks, `footage/` checks against video, `pictures/` draws the layers, `garden-map/` and `marks/` are the owner's pages, `home-assistant/` deploys, previews and looks at the dashboard and holds the house map card. `check_setup.py` and `new_house.py` are for steps 1 and 4 |
| `example/` | the made-up cottage, from its PDF to its own Home Assistant |
| `homes/` | your houses, one folder each; git leaves them out |
| `skills/`, `agents/` | the skills and subagents an agent works through the steps with; `.claude/` points at them, with the allowed commands in `.claude/settings.json` |
| `tests/` | the build, the plan check and kept hand edits (under a minute); the footage check on a made-up film (`FLOORPLAN_SLOW=1`, about ten minutes); the owner's pages in a browser (`node tests/pages.mjs`) |

## Status

Used on one house. The example covers one storey with a loft over part of it, a garden, lamps, sprinkler valves, alarm zones and a camera. The card's touch handling was tested with real touch input in a headless browser, not yet on a phone. The first house also had, in scripts of its own that are not in floorplan yet: its wiring, plumbing and irrigation as layers in the model, solar panels, and a walk-through film.

## Licence

MIT (`LICENSE`). What it ships from others, and the programs and packages it uses, with their licences: `THIRD-PARTY-NOTICES.md`.
