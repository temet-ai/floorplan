# 7. Check the model

In: the model from [step 6](06-model.md), the PDFs, and the video and photos from [step 3](03-collect.md). Out: a plan check with nothing off, a list of the differences between the model and the house for the owner, and pictures that show them.

Check against the drawings first, then the video, then by looking. Each finds what the one before cannot.

## Against the drawings

Say where to cut the model and which panel to hold it against, in `home.toml`:

```toml
[[plans.check]]
name = "ground floor"
heights = [1.5]                # metres above the floor's zero
panels = ["ground-floor"]
area = [-0.5, 11.3, -0.5, 7.7] # x from, x to, y from, y to, in metres
```

```
.venv/bin/python tools/model/plan_check.py HOME.toml
```

It cuts the model at each height and holds every wall face against the lines of the PDF:

```
== ground floor: 54 of 56 wall faces within 10 mm of a plan line
   OFF     Wall_Larder: face at x 9.060, from 0.25 to 2.88: the plan is +60 mm from it
   OFF     Wall_Larder: face at x 9.180, from 0.25 to 2.88: the plan is -60 mm from it
   MISSING a wall face at y 3.000, from 6.32 to 10.55, is on the plan and not in the model
```

- `OFF`: a face with no plan line within 10 mm, and how far the nearest one is.
- `MISSING`: a wall the plan draws and the model has not. It is found only when `[plans] wall_pen` gives the narrowest pen the walls are drawn with.
- `IN THE ROOM`: something in the Walls collection that stands inside a room. A rail or a counter can be meant to be there.

A picture of each cut goes to `build/plan-check/`: the plan in grey, faces green where they agree and red where they do not. The command ends with an error while anything is off.

![The example's plan check with one inner wall 60 mm out, drawn red, and the bedroom wall left out, which shows only as the plan's grey lines](pictures/plan-check.jpg)

Read the sheet again before moving anything, and move a wall only with the owner's yes.

## The model against itself

```
blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/model/model_check.py -- HOME.toml
```

It swings everything with an `open` figure through five positions and lists what each hits; lists every loose thing that hangs more than 3 cm above what is under it or goes more than 3 cm into something; and finds holes and cliffs over 0.3 m in the ground. A thing meant to hang or to stand in something gets `check_skip` (`hangs`, `into`, `swing` or `ground`) in the build script, never an exception by name. On its first run on the example it found a door hitting a bookcase, six pieces of furniture floating 6 to 10 cm off the floor, a broomstick through a wall, and no floor under two doorways.

## Against the video

The `check-with-footage` skill (`skills/check-with-footage/SKILL.md`) takes an agent through it. With `W` a work folder for one clip:

```
.venv/bin/python tools/footage/track.py HOUSE/footage/CLIP/clip.mp4 W            # where the phone was in each frame
.venv/bin/python tools/footage/follow.py W/marks.json W/frames W/track.json      # after marking 8 or more points once in marks.json
.venv/bin/python tools/footage/fit.py W/track.json W/marks.json W/solution.json  # each reading of the drawing: ok, CHECK or weak
.venv/bin/python tools/footage/overlay.py W/solution.json W/frames W/out 12 31 60 --model HOUSE/build/model.blend --hide Roof
```

1. Look at the clip's facts first. `ffprobe -hide_banner clip.mp4` gives its length, frame rate, size and rotation. A clip filmed in HDR, or turned part way, tracks badly; ask for another rather than fight it.
2. Watch and count first. Steps, windows, panes, posts, doors and which way each opens, with the time in the clip. Most of what was wrong with the first house was found this way, before any camera was placed.
3. Place the phone. `track.py` works out where the phone was in each frame. Most frames placed with a miss under a pixel is good.
4. Check the readings. Mark 8 or more points that are sharp in both the drawing and the frames: door heads, window corners, wall ends, step corners, at different heights and on more than one wall. Each point's position comes from `reading.md`, never from the model, or an error in the model agrees with itself. `fit.py` says `ok` when a reading and the footage agree, `CHECK` when the mark names another spot or the drawing was misread, and `weak` when the point was seen from too few angles. One misread number shows as one point off by about that amount.
5. Lay the model over the frames. `overlay.py` draws each frame, the frame with the model's edges in red, and the model alone; `--real 0.5` outside or `--real 2` inside makes the third a proper render, which is what the owner should see. List what is in the frame and not the model, in the model and not the frame, and edges beside the real ones.
6. A single photo or a view that will not track: mark 6 or more points in one frame that do not all lie on one line or one wall, and place it with `one_frame.py`.

It finds what exists, how many, which way round, and errors above about 5 cm in a room. On the example's made-up film it found a window misread by 120 mm as 122 mm off, with the other eleven readings within 18 mm.

## By looking

Render the changed part from the same place as the panel or the frame it was built from. Give the two pictures to someone who did not build it (on the first house, a fresh agent given only the pictures, with no numbers and no claims) and ask what does not match, feature by feature. Fix, render again, and ask again with a fresh one.

## The list for the owner

Each difference goes to the owner as one line: what, the sheet, the time in the clip, and the picture of the model over the frame. The owner decides which is built; the build script changes after that. Keep the list in the house's folder as `differences.md`, in groups the owner can answer at a glance:

```
## Built as it is in the video (the owner's yes, date)
- Steps beside the bedroom wing: 9 risers in the video (1:08, 4:40), 8 on the plan W-01. Built with 9.

## Open
- Kitchen roof: 5.3 to 6.4 degrees over 40 fits, 10 degrees on every sheet. Kept at 10 until the owner says.

## Already right
## Guesses (nothing shows them)
## Taken out as invented: never build again
```

The last group stops a later session building again what was taken out.

Right when: the plan check prints nothing off and nothing missing; `model_check.py` has nothing to look at; `fit.py` says `ok` for every reading the footage can see; an independent comparison of picture and drawing passes; and every difference on the list has the owner's answer.

## On the first house

One walk-round of 7 minutes 21 seconds found 31 differences between the model and the house. The garage stair, tracked in two pieces at 0.4 px, gave step heights within about a centimetre of the section's 175 mm. An agent given only frames and a render found a path too long, planter boxes too tall and bushes with the wrong leaves, in a part of the garden already placed from the video.
