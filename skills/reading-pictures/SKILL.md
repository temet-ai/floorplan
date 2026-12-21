---
name: reading-pictures
description: How to read the owner's photos, screenshots with a one-line note, hand sketches and video frames for a floorplan house, take sizes and counts from them, and settle them against the drawing and the model - what to look for, how to get a size from a frame, which source wins, the mistakes made reading pictures on the first house and their fixes, and how to show the result back. Use whenever a photo, frame, screenshot or sketch is the evidence for a change to the model, and before telling the owner the model differs from the house.
---

# Reading pictures

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. Each tip here comes from something that happened on the first house. The tools are in `guide/07-check.md` and the `check-with-footage` skill. Hand a whole clip to the `footage-checker` agent and a render-against-reference judgement to `picture-comparer`, so the frames stay out of your context.

## Look and count first

- Count before you measure: steps and landings, panes, posts, doors, downlighters. A frame counted "2 steps, landing, 2 steps, landing, 5 in the bottom flight" against a model with 7 found the stair fault before any camera was placed.
- Believe the video for what was built when it and the sheet count differently (a bathroom with 4 windows where the tender plan has 5; 2 downlighters where 4 are drawn), and write both down.
- Note which way each door opens and which side its hinges are, with the time in the clip.
- Look above the obvious: glass can run up into a gable; two panes side by side can have a fixed post between them.
- Name a room by something you can see in it and by its place, never by a number you assumed.

## A size from a frame

- Use a size the drawing gives that is in the same frame as the ruler: a window opening of 1000 mm gave a 41 mm beam.
- Brick courses make a ruler: 13 courses to 1.5 m on a retaining wall.
- Test each drawn size that could be right by how well it fits the frame, not by eye: a pier of 690 mm fitted a frame to 1 px, 600 mm only to 5 px.
- Take a size from two or more views before trusting it; a wall read from outside and from inside agreed at 1.90 m, a slope from three frames agreed to 15 cm.
- When unsure, give a range and leave the drawing's figure in the model: a roof measured at 5.3 to 6.4 degrees over 40 fits against 10 degrees on every sheet stayed at 10 until the owner said.
- Place a loose thing by a drawn distance in its frame (a trunk 0.9 m from the paving's far edge).
- A tree's height needs two views, and the model's height read back afterwards: one tree was 3.3 m in the video and 5.7 m in the model.
- In a picture of a drawing, never count pixels: a stair start read by pixels was 217 mm out against the dimension chain.

## The camera

- Check a solved camera's height against eye height, about 1.6 to 1.7 m. A camera placed too low gave a wrong wall top; corrected, it agreed within 6 cm.
- Borrow the lens from a clip off the same phone that tracked well (`one_frame.py --lens`); each clip can be cropped slightly differently.
- Expect depth errors when views are close together: positions seen from less than 10 degrees apart were up to 10 cm out in depth.

## Placing one photo or frame

- Mark six or more points, at different heights, not on one line or one wall (`one_frame.py`).
- Take each point's position from the reading of the drawing, never from the model: a checker that measured against its own reading reported 0 mm on a misread wall.
- When one group of marks misses by 15 px or more and the rest fit, suspect that group's sheet: it found an outside wall 33 cm from where the plan had it, as a later sheet drew it.
- Check every mark at full size: marks were 39 to 75 px off, and one group was on the wrong flight of steps, a landing too high.
- `fit.py`'s `CHECK` is a reason to look again, not proof: a correct point on a public test clip was flagged at 99 mm.

## Which source wins

1. The owner's word.
2. The drawing, read again on every sheet that draws the thing. Every clash raised on the first house was a misreading of a correct drawing, or an earlier design: a label `3,8m` was the depth, not the width.
3. When the reading still clashes with the video, the house was built differently. Write it down as "built as is", with the time in the clip, and let the owner decide.
4. A later sheet can beat the plan the model was built from; the footage settles which.
5. Furniture, fittings and finishes come from the video; a cupboard on the sheet is a design (a fridge and freezer 1190 mm wide where one 910 mm fridge is drawn).

## Mistakes made on the first house

| Mistake | Fix |
|---|---|
| a dimension chain on an elevation read as a wall when it was the roof edge | find what each chain's ends touch on the plan before using it |
| filling what is out of frame with something plausible: a window, a fireplace, a plinth, an angle that is not there | build only what a picture shows; write the rest down as guesses ("behind the cloth", "inside the cupboards") |
| comparing with a different file than the one the owner had open | check the file's path and time first |
| reading off a registered plan picture that was 6.5 m out | check a registration on a second known point before reading anything off it |
| fixing a planter "in a bunch of dirt" by guess | look at the video before changing anything |
| fixing the owner's words instead of the cause ("the garage floor is weird" was a soil material with 4 cm bumps) | find the cause in the model; the note names the symptom |
| missing two surfaces in one place | red hatching in an overlay, or black in a render, means two surfaces overlap |
| trusting a room label's numbers | the lines decide; one label had no matching figure in any chain |

## Hand sketches and photos of the building work

- A sketch drawn over a printed plan is good to about 0.3 m. Build what comes from it solid only where the sketch shows it, dashed where its route is a guess, and ask what it leaves out (which water each line carries).
- A photo from the building work can settle which of two drawn routes was built: a pipe in the trench beside the sewer.

## The owner's screenshot notes

- Find where the screenshot was taken by rendering the model from likely spots, then find that spot in the clip and make "real above, model below" from the phone's position.
- Read the drawing and the video for the note again before fixing.
- Answer a list of notes with a table, `the note | what was wrong | now`, and one picture per fix from the same view as the screenshot.

## Showing it back

- The real frame and the model from the same spot, one above the other.
- Give `picture-comparer` real frames, never a render: one comparison got a render named like a frame and rightly refused to judge.
- A fresh agent given only the pictures finds what the builder cannot: on the first house, a path too long, planter boxes too tall, bushes with the wrong leaves, and 25 differences over 22 frames.
- Say which parts are new, which old and which guessed before the owner looks.
