# 1. Set up

In: a computer that runs Blender 5. Out: the programs each step needs, the Python environment, and a setup check that passes.

Every command in the guide runs from the repository's folder. `HOME.toml` stands for a house's file, such as `example/home.toml`, and `HOUSE` for the folder it is in.

## Programs

| Program | Needed for | Get it |
|---|---|---|
| Blender 5, as `blender` on the PATH | building the model and drawing the pictures (steps 2, 6 to 10) | blender.org. The tools run it headless with `--factory-startup`, so it needs no add-ons |
| uv | the Python environment for every tool that runs outside Blender | docs.astral.sh/uv |
| Docker | the example's own Home Assistant (step 2) | your package manager, or Docker Desktop |
| ffmpeg | checking the model against video (step 7) | your package manager |
| Node.js 18 or newer, with Playwright | looking at the dashboard in a headless browser (step 9) and the page test | nodejs.org, then `npm install && npx playwright install chromium` here |
| A graphics card | drawing the pictures in minutes: the example takes about 15 minutes on an 8 GB card | without one, step 8 runs on the processor with `--cpu` and takes much longer |
| ImageMagick | only to draw this guide's own pictures again | your package manager |

## The Python environment

```
git clone https://github.com/temet-ai/floorplan && cd floorplan
uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt
python3 tools/check_setup.py
```

`check_setup.py` prints one line for each program: `ok`, `missing` (a step needs it) or `optional` (a step can do without it), with the step that needs it and what to do. Give it a house's file as well (`python3 tools/check_setup.py HOME.toml`) and it also checks the house's PDFs, its build script, its Home Assistant address and token, and the ssh connection to it.

Right when: `check_setup.py` ends without `missing`, and `.venv/bin/python -m pytest tests -q` passes (it builds the example, holds its walls against the PDF, and checks that hand edits survive a rebuild; under a minute).

## An agent to do the steps

The guide is written so that a coding agent can carry out each step and stop at the points where it needs you. `AGENTS.md` is its starting page: the rules it works by, and where each step's page is.

With Claude Code, open this folder and it loads the skills in `skills/` and the agents in `agents/` (through `.claude/skills` and `.claude/agents`) and offers the Blender MCP server from `.mcp.json`. For a session in another folder: `claude --plugin-dir /path/to/floorplan`, or keep it with `claude plugin marketplace add temet-ai/floorplan` and `claude plugin install floorplan@floorplan`.

| Skill | For |
|---|---|
| `floorplan` | finding the step a task belongs to, and its page, skill and agent; start here |
| `setting-up-floorplan` | this step, and what to do when a tool will not run |
| `working-with-the-owner` | what to ask the owner, how to show them the model, how to take their corrections |
| `reading-drawings` | the catalog, reading sizes from the PDF, registering sheets, two sheets that disagree (step 5) |
| `reading-pictures` | photos, screenshots with a note, sketches and video frames, and settling them against the drawing and the model |
| `building-house-models` | the build script, saving, and big changes (step 6) |
| `checking-house-models`, `check-with-footage` | the plan check, the footage check and the independent comparison (step 7) |
| `drawing-dashboard-pictures` | the layers, the camera, storeys and the weather (step 8) |
| `deploying-the-house-map` | entities, deploying, and what goes wrong on Home Assistant (step 9) |
| `blender-anything` | rebuilding a place from video alone, when there is no drawing |
| `blender-python-scripting`, `blender-modeling-modifiers`, `blender-shader-nodes`, `blender-scene-rendering` | writing Blender Python |

The agents in `agents/` take work that needs a context of its own or eyes that did not make the thing:

| Agent | Does |
|---|---|
| `drawing-reader` | reads facts off the PDFs and returns lines for `reading.md` with their sheets |
| `blender-live` | works in the owner's open Blender through the MCP server and reports the change as the build script would write it |
| `footage-checker` | checks the model against one clip or folder of photos and returns the differences with times and pictures |
| `picture-comparer` | compares a render with the panel or frame it was built from, given only the two pictures, and passes or fails each feature |
| `dashboard-reviewer` | looks at the dashboard on a phone and a desktop size and passes it or lists what to fix |

Where the skills come from: `skills/SOURCES.md`.

`.claude/settings.json` lets an agent run the kit's own commands without asking each time: the scripts in `tools/` and `example/`, Blender headless on those scripts, the tests, `ffmpeg`, and the installs on this page. Everything else still asks. Remove a line there to be asked for it again.

## The Blender MCP server

The tools themselves run Blender headless and need no MCP server. The server lets an agent work in the Blender window you have open: look at the scene, try a change in small steps, and take a screenshot to check. It is optional. On the first house, changing the model live this way lost work twice and left about 50 objects that existed only in the open file; the rebuild that worked was done by editing the build script and running the tools headless, about 300 runs with no live calls. Use the server to look and to try, and write each trial into the build script.

1. In Blender 5.1 or newer, install the MCP add-on from Blender Lab and enable it, with Online Access allowed. The add-on takes connections on `127.0.0.1:9876`, and only with Blender open.
2. Install the server: `uv tool install "git+https://projects.blender.org/lab/blender_mcp"`, which puts `blender-mcp` on the PATH.
3. Claude Code picks it up from `.mcp.json` in this folder. Restart Claude Code after installing; the `blender` tools appear only in a session started after that.

`skills/blender-mcp-setup.md` has the details and the problems it can have. `check_setup.py` says whether `blender-mcp` is installed and whether the add-on is listening.

Only one agent changes an open Blender at a time, and everything it does there is written into the build script the same day ([why](lessons.md#building-the-model)).

## Other MCP servers

| Server | What it does here | Needed |
|---|---|---|
| a Home Assistant one, such as `ha-mcp` | lets an agent look up entities, states and history while you fill in `[home_assistant]`. Pin its version (`uvx ha-mcp@X.Y`): on the first house `@latest` with a fixed Python version stopped it starting. Home Assistant's own Model Context Protocol Server integration offers only the Assist intents, too little for this | no: `build_map.py ... find` and `check` do the same, and are what `deploy` relies on |
| A browser one, such as Playwright's | lets an agent look at the dashboard | no: `tools/home-assistant/look.mjs` does it from the command line |
