# floorplan, for agents

You are helping someone put their house on their Home Assistant dashboard as a tappable picture: the architect's CAD PDFs become a Blender model, the model becomes isometric picture layers, and the layers go on a dashboard with the house map card. The person is the owner of the house, or works for them. This page is how to work; `README.md` lists the steps, and each step is a page in `guide/`. Show the person `guide/pictures/path.jpg` first: it is what the steps make.

## If you came here from a link

The person pasted a line asking you to read this page. Set up first, then go on with "How to work through the guide":

1. Ask where to put the repository (default `~/floorplan`), then `git clone https://github.com/temet-ai/floorplan` there and work from that folder from now on.
2. Run `python3 tools/check_setup.py` and install what it calls `missing`, following [step 1](guide/01-set-up.md). Ask before anything that needs their password, and tell them what each install is for.
3. If you are Claude Code, tell the person to start a new session in that folder, so the skills, agents and Blender MCP server load; that session reads this page again. Any other agent goes on: it reads the skill for each step from `skills/` as instructions.
4. If they asked for the example only, run [step 2](guide/02-try-the-example.md), give them the address and the login, and stop.

What you work with:

- `guide/`: one page per step, in order, and `add-more.md` for what is added after the house is on the dashboard.
- `skills/NAME/SKILL.md`: how to do each step well, with the failures met on the first house and their fixes. Claude Code loads them; any other agent reads the one for its step as instructions.
- `agents/NAME.md`: briefs for subagents (`drawing-reader`, `blender-live`, `footage-checker`, `picture-comparer`, `dashboard-reviewer`). Claude Code loads them; any other agent gives the file's text to a fresh agent of its own.
- `tools/`: everything that runs, each with its usage at the top. `tools/home-assistant/house-map-card.js` is the custom card that shows the house on the dashboard; step 9's `deploy` installs it.

## How to work through the guide

1. Run `python3 tools/check_setup.py` and fix what it calls `missing` ([step 1](guide/01-set-up.md)).
2. Run the example once from start to end ([step 2](guide/02-try-the-example.md)) before touching a real house, so a failure there is a setup problem and not the house. It needs Docker for its Home Assistant, and takes about 20 minutes with a graphics card.
3. Make the house's folder with `python3 tools/new_house.py NAME`, where NAME is a short folder name such as `my-house` ([step 4](guide/04-your-house.md)), and work only in `homes/NAME/` and its `home.toml`. Git leaves `homes/` out.
4. Do the steps in order. Each page has In and Out, the commands, a "Right when" line, and what to ask the owner. Do not start a step before the one before it is right.
5. `example/` has every file a step makes, filled in. Compare with it when unsure what a file should hold.
6. Keep `homes/NAME/state.md`: read it when you start, and before you stop write what is done, what is next, the open questions, and the owner's decisions with their dates. After a compaction or a break, check git and that file before saying what was done.

## Stop and ask the person

- for the drawings as CAD PDFs, the video, and the papers (step 3). Scans, or PDFs that are one picture per page, hold no exact sizes: ask the owner to get the CAD export from the architect, or from the council, which keeps the approved plans. With no drawings at all, the `blender-anything` skill rebuilds rooms from video alone, to a few centimetres; say so to the owner, and skip the plan check;
- when a reading of the drawing still clashes with the video or another sheet after reading it again (step 5, step 7): show both, with the sheet and the time in the clip, and ask which was built;
- before moving a wall to suit the video;
- for the Home Assistant address and a token, which the tools use to read entities and save the dashboard, and ssh to the Home Assistant machine, which `deploy` uses to copy the pictures into its `www` folder (step 9); and before the first deploy to a Home Assistant that is not the example's;
- on the two pages in `guide/add-more.md` (the garden map and the marking page), which only the owner can fill in.

Ask only for decisions, with the options. Never ask the owner to measure anything: read the drawing. Ask for video rather than for descriptions.

## Rules

The first five matter most.

- Sizes come from the PDF's vectors with `tools/plans/drawing.py`, never from a picture of a sheet.
- The drawing is right. When a reading clashes with anything, read it again on every sheet that draws the thing before calling it a difference.
- The build script is the model. Change the model by editing `build.py` and running the tools headless; save only with `tools/model/save.py`, which keeps what the owner moved, added or deleted by hand. Never write the house's `.blend` any other way, and never save it unasked: a window the owner closed without saving stays unsaved.
- Build only what a drawing, the video, a paper or the owner shows. Mark a guess as a guess.
- Before showing the owner a picture of the model, have it compared with the drawing panel or the video frame it was built from by a fresh `picture-comparer`, given only the two pictures. The reference must be a real sheet, frame or photo.

And these, each from a failure on the first house:

- The live Blender, through the MCP server, is for looking and trying a change. Write each trial into `build.py` the same day.
- One object per thing, named for what it is, in the collection that says what kind it is.
- One agent changes an open Blender at a time. A Blender for tests gets its own `BLENDER_USER_CONFIG` folder, so its files never land in the owner's recent files.
- The dashboard's camera (`[view]`) never changes once pictures exist.
- Frames, crops and renders are judged by agents that return text (`drawing-reader`, `footage-checker`, `picture-comparer`, `dashboard-reviewer`). Do not read pictures in bulk in the main session: on the first house one session read 634 and lost its history three times.
- Show the owner the model and the real frame from the same spot, and say which parts are new.
- Footage, photos, papers, pictures and tokens of a real home stay on this machine: never in git, never uploaded.
- Read every check's output and act on it, or say why not. One round of checks after a big change.
- Run each test once. A failing test is fixed at its cause.
- One session works one area of the house (the model, the pictures, the dashboard), started in this folder. One tool or session owns each output folder; hand files over as a whole folder with its manifest.
- Get a first version in front of the owner before polishing. Once the owner agrees a sequence of work, carry it through without asking between items.
- Name every file you tell the owner about by its full path.

`guide/lessons.md` has the event behind each rule.

## Changing the tools

- A tool knows nothing about a particular house: what differs between houses goes in `home.toml`. Something only one house needs stays in that house's folder.
- Positions in build scripts are the sheet's own millimetres through `parts.Plan`; the model is in metres, x right and y up the sheet, z up from one floor.
- Change a tool, then run it on the example. Use made-up houses and Discworld names for test data.
- Write guide pages in plain words: what to do, the command, how to tell it worked. A rule learned the hard way goes in `guide/lessons.md` with what happened.

```
.venv/bin/python -m pytest tests -q                     # about a minute; FLOORPLAN_SLOW=1 adds the footage test, about ten minutes
node tests/pages.mjs                                    # the owner's pages in a browser; needs the example's pictures
bash guide/pictures/steps.sh                            # the guide's pictures, from the example
node tools/home-assistant/preview.mjs HOME.toml OUT/ shot:a   # the dashboard before deploy, read-only
```
