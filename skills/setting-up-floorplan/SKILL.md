---
name: setting-up-floorplan
description: Gets a machine ready for floorplan's steps and fixes what stops a step from running - Blender 5 on the PATH, the Python environment, the Blender MCP server and add-on, Playwright and a browser, Docker for the example's Home Assistant, the Home Assistant address, token and ssh, and graphics memory. Use at the start of work on a new machine, when tools/check_setup.py reports something missing, when the mcp__blender__ tools are absent or cannot reach Blender, or when a command fails before it does any work.
---

# Setting up floorplan

The repository's folder, which every path starts from: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The page for people is `guide/01-set-up.md`; this is how to get there and what to do when it does not work.

## Order

1. `python3 tools/check_setup.py`. Each line is `ok`, `missing` or `optional`, with the step that needs it and the fix. Do the `missing` ones first; an `optional` one only when a step you are about to do names it.
2. The Python environment: `uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt`. Every tool outside Blender runs as `.venv/bin/python`. Blender brings its own Python and numpy; never install into Blender's Python.
3. `.venv/bin/python -m pytest tests -q`, once. Under a minute: it builds the example, holds its walls against the PDF, and checks hand edits survive a rebuild. A failure here is a setup problem; read its output before anything else.
4. Run the example end to end (`guide/02-try-the-example.md`) before any real house.
5. With a house: `python3 tools/check_setup.py homes/NAME/home.toml` checks its PDFs, build script, Home Assistant and ssh.

Do the installs yourself where you can. Ask the person only for what needs them: installing system packages with their password, a Home Assistant token, adding an ssh key on the Home Assistant machine, and turning on Blender's add-on in their window.

## When it does not work

| What happens | Why | Do |
|---|---|---|
| `blender: command not found`, or Blender 4.x | the tools need Blender 5 as `blender` | install Blender 5 and link its binary onto the PATH; on macOS, `/Applications/Blender.app/Contents/MacOS/Blender` |
| a Blender command prints `SAVED`-free output and exits 1 | `--python-exit-code 1` turns a Python error into exit 1 | read the traceback above the exit; the tools never fail silently |
| no `mcp__blender__` tools in the session | the server was registered after the session started, or `blender-mcp` is not installed | `uv tool install "git+https://projects.blender.org/lab/blender_mcp"`, then start a new Claude Code session in this folder and approve the `blender` server from `.mcp.json` |
| the tools are there but every call fails to reach Blender | Blender is not open, the add-on is off, or Online Access is off | open Blender, enable the MCP add-on, allow Online Access in Preferences, System; check that something listens on 127.0.0.1:9876 (`ss -ltnp` on Linux, `lsof -i :9876` on macOS) |
| a screenshot call fails while code calls work | the window screenshot can fail on its own | render with `render_viewport_to_path` and read the file instead |
| `look.mjs` or `tests/pages.mjs` cannot find `playwright` | the package is not installed here | `npm install && npx playwright install chromium` in the repository, or set `PLAYWRIGHT_FROM` to a folder that has it |
| the browser does not start | no Chrome where the scripts look | set `CHROME` to a Chrome or Chromium binary, or leave it unset after `npx playwright install chromium` |
| `start.py` fails at `docker run` | Docker is not running, or the user may not use it | start Docker; on Linux add the user to the `docker` group and log in again |
| Blender stops part way through drawing pictures, or the machine freezes | the graphics card ran out of memory | check free memory with `nvidia-smi` first; run one big drawing job at a time; close other Blender windows; draw with `--cpu` while anything else uses the card |
| Home Assistant answers 401 | the token is wrong or expired | a new long-lived token from the profile page in Home Assistant, Security, into `homes/NAME/.env` |
| `ssh HOST` asks for a password or is refused | the key is not on the Home Assistant machine | add the public key in the Terminal & SSH add-on's settings and restart it |

## Done when

`check_setup.py` has no `missing` line for the steps ahead, the tests pass, and the example is on its own Home Assistant.
