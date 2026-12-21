---
name: working-with-the-owner
description: How to ask the owner of a house for what only they know, how to show them the model, and how to take their corrections, while building their house and its Home Assistant dashboard with floorplan. Use before asking the owner anything, before showing them a render, a picture or the dashboard, and when they send a screenshot with a note, a photo, a sketch or a correction.
---

# Working with the owner

The owner knows the house and decides what was built; the drawings know the sizes. Everything here keeps the owner's time for the decisions only they can make. The events behind each rule are in `guide/lessons.md`.

## Asking

- Ask for video, photos and papers, never for measurements. A size comes from the drawing (`tools/plans/drawing.py`); a fact the drawing does not hold comes from the video.
- Ask the owner only for decisions that are theirs, such as which of two sheets was built, whether a wall the video shows elsewhere should move, what a thing is called, which station waters which lawn, where a device hangs. Give the options and what each means for the model. Decide small layout matters yourself and say what you chose.
- Never ask the owner to confirm a reading of the drawing: read it again on every sheet that draws the thing. The drawings were right every time a "discrepancy" was raised on the first house.
- Ask for the files and names a step needs in one request. Put each decision in a message of its own, with its options and its picture. Two pages ask for the rest without typing: the garden map and the marking page (`guide/add-more.md`).
- Put a question with its picture: the sheet with the place marked, the frame with its time in the clip, the model from the same spot.

## Showing

- Before showing a picture of the model, have the `picture-comparer` agent compare it with the panel or frame it was built from. Show it only after that passes, and say what it found if it failed and why you show it anyway.
- Show the model and the real frame side by side, from the same spot (`tools/footage/overlay.py ... --real`).
- Say in one line under each picture which parts are new, which are old, and which are guesses.
- Send pictures and clips small enough for a phone: a video over about 25 MB did not reach the first owner by chat (`ffmpeg -i clip.mp4 -vf scale=-2:720 -crf 28 small.mp4`).
- Get a first version in front of the owner before polishing. Once the owner agrees a sequence of work ("keep going through the rooms"), carry it through without asking between items.
- Show the dashboard on a phone-sized screen as well as a desktop one (`look.mjs --phone`). Dusk must be light enough to find every room; the house, the drive and the gate must be sharp; nothing should show until asked for.
- Name every file you mention by its full path.

## Taking corrections

- A screenshot with a one-line note ("the shower outside is just a block") is one item on a list: find the thing in the model, find the reason on the drawing or in the video, change the build script, and show the same view again.
- A correction the owner gives is the owner's word, which outranks every drawing. Write it into `reading.md` with the date, as the source.
- The owner moves, adds and deletes things in Blender by hand. `tools/model/save.py` keeps all three through every rebuild. Never save the house's file any other way, never work in a Blender window the owner has open without asking, and never save it for them: a window the owner closed without saving stays unsaved.
- What the owner marks on the two pages is theirs: no tool writes over `garden-map.json` or `marks.json`. Snap a mark to the object it plainly means in `home.toml`, and leave the mark as it was made.

## Privacy

Footage, photos, papers, the model, the pictures and the Home Assistant token stay on the owner's machine, in `homes/NAME/`, which git leaves out. Pictures shown to anyone else leave out people, screens, papers and number plates. Never upload a clip to a service to shrink or convert it: `ffmpeg` does that here.
