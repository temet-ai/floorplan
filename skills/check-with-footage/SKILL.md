---
name: check-with-footage
description: Checks a 3D model of a building, a room or a part against the real thing using phone video or photos and the drawing it came from. Works out where the phone was in each frame, lays the drawing's points on the footage and says which readings it disagrees with, and draws the model's edges over the real frames. Use when the owner gives a clip or photos of the house; when a model is said to be wrong, misread or not as built; when a dimension read off a drawing is in doubt; or before correcting a house model from its plans.
compatibility: Needs the repository's .venv (requirements.txt), ffmpeg and Blender 5 on PATH
---

# Check a model with footage

The drawing says what size everything is. The footage shows whether the drawing was read correctly. When they clash, read the drawing again at full zoom on every sheet that draws the thing. If the reading still holds, the house was built differently: that goes to the owner with the sheet and the time in the clip, and the owner decides what the model follows. Never change a size to suit the video without that.

From the repository's folder (`cd -P "${CLAUDE_SKILL_DIR}/../.."`), with `PY=.venv/bin/python T=tools/footage HOUSE=example W=$HOUSE/footage/NAME/work`, where `HOUSE` is the house's folder and `$HOUSE/footage/NAME/clip.mp4` the clip. How to ask for footage and copy it off the phone: `guide/03-collect.md#video-of-the-house`.

## 1. Read the drawing

`tools/plans/drawing.py` with `text`, `crop` and `lines` (`guide/05-drawings.md#read-sizes-from-the-pdf`). Each reading is in the house's `reading.md`, one line per fact with its sheet; add a column for how it shows in the footage. For a staircase: risers and treads in each flight, going, rise, width, landings, which way it climbs, where it turns, the level at each end.

## 2. Watch and count

Steps, windows, panes, posts, doors and which way each opens, with the time in the clip. On the first house, most of what was wrong (31 differences from one walk-round) was found here, before any camera was solved.

## 3. Place the camera

```
$PY $T/track.py $HOUSE/footage/NAME/clip.mp4 $W            # or a folder of photos
```

Most frames placed and a miss under a pixel is good. A clip that breaks gives `track_2.json` and so on, each usable alone; to join them try `--fps 8`, then `--pairs all`, then ask for the gap to be filmed again. A place that will not track (plain walls, glass) can be marked by hand with the `blender-anything` skill.

## 4. Check the readings

Pick 8 or more points sharp in both the drawing and the frames: door heads, window corners, wall ends, step corners, at different heights and on more than one wall. Mark each once in `$W/marks.json` (format at the top of `fit.py`); `follow.py` finds it in the frames round it:

```
$PY $T/follow.py $W/marks.json $W/frames $W/track.json         # check follow.jpg: the cross stays on its spot along each row
$PY $T/fit.py $W/track.json $W/marks.json $W/solution.json
```

`xyz` comes from the drawing reading, never from the model, or an error in the model agrees with itself.

- `ok`: the reading and the footage agree.
- `CHECK`: the mark names a different spot, or the drawing was misread. Check the mark, then read the drawing again.
- `weak`: seen from too few angles to tell.

One misread number shows as one point off by about that amount, along the axis it was misread in. Every point off by a similar share is a wrong scale. Fewer than four agreeing means the placement itself is not to be trusted. A CHECK is a reason to look, not proof: on a public test clip one correct point was flagged too, at 99 mm.

## 5. Lay the model over the frames

```
$PY $T/overlay.py $W/solution.json $W/frames $W/out 12 31 60 --model $HOUSE/build/model.blend --hide Roof,Hedge
```

Each sheet shows the frame, the frame with the model's edges in red, and the model alone; `--real 0.5` (outside) or `--real 2` (inside) makes the third a proper render at that exposure, which is what to show the owner. List what is in the frame and not the model, in the model and not the frame, and edges beside the real ones. Red hatching means two surfaces lie in the same place.

For a lone photo or a view that will not track, mark 6 or more points in one frame: `$PY $T/one_frame.py FRAMES marks.json solution.json --lens OTHER/track.json`. Points all on one line or one wall do not hold it. One group of marks off by 15 px while the rest fit means that group's drawing is out of date or misread.

## 6. Fix and show

List the differences for the owner first, each with its sheet; walls move on the owner's yes. Changes go into the build script, never into the .blend by hand. Then run `overlay.py` again, ask a fresh agent what does not match on the new pictures alone, and send the owner those pictures whatever it answers.

## How good it is

- `tests/test_footage.py` films the example cottage with a made-up phone and misreads one window by 120 mm, and checks that `fit.py` flags that reading alone, along x and by about that much. In the first run the track placed 66 of 72 frames at a 0.48 px miss, the misread window came out 122 mm off, and the other eleven readings agreed within 18 mm.
- A public handheld clip with surveyed camera positions (TUM "desk", 20 s, 640x480): all 103 frames placed in 90 seconds, the camera 2.3 cm from its true place at the median, 4.6 cm for 95%.
- The first house's garage stair: two pieces at 0.4 px, step heights within about a centimetre of the section's 175 mm. Positions seen from under 10 degrees apart were up to 10 cm out in depth.

Trust it for what exists, how many, which way round, and errors above about 5 cm in a room.
