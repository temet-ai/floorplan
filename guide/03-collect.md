# 3. Collect what the house needs

In: the owner, and whoever has the house's papers. Out: the drawings as CAD PDFs, video of the house, photos, the building's papers, the place, and the owner's names for things, each kept on this machine and out of git.

| What | Settles | Needed |
|---|---|---|
| [The architect's drawings, as CAD PDFs](#the-architects-drawings) | every size, level, wall, opening, lamp point and pipe the sheets show | yes |
| [Video of the house](#video-of-the-house) | whether the drawings were read right, what was built differently, everything no sheet shows | strongly advised |
| [Pictures and sketches](#pictures-and-sketches) | single places the video missed, and what is wrong with a model | when there are any |
| [The building's papers](#the-buildings-papers) | fittings, finishes, what changed during building, services the sheets leave out | when there are any |
| [The place](#the-place) | the sun, the shadows and the wind | yes |
| [Home Assistant's entities and the owner's names](#home-assistant-and-the-owners-names) | what each room, lamp, zone and station is called and switched by | yes, by step 9 |

## The architect's drawings

Ask the architect for the drawing set as PDFs exported from their CAD program. In such a PDF every wall, dimension line and figure is a vector with an exact position, so sizes can be read to the millimetre. A scan, or a PDF that is one picture per page, has none of that: `catalog.py ... sheets` says "a picture only" for such a page. Ask again for the CAD export before reading sizes off pixels.

Collect every revision you can find, and for each sheet note:

- its number and revision (`Dwg 600 Rev E`),
- its date,
- its status, written in the title block: INFORMATION, COUNCIL, TENDER or CONSTRUCTION,
- its scale, from the title block.

Keep the PDFs outside the repository, or in the house's own folder under `homes/`, which git leaves out. `home.toml` says where they are (`[plans] pdfs`).

### Which drawing counts

The design moves on between statuses, so two sheets that disagree are usually an earlier and a later design, not a mistake. In this order:

1. The owner's word.
2. The highest status: CONSTRUCTION, then TENDER, then COUNCIL, then INFORMATION.
3. Within one status, the later date. Electrical, plumbing and garden sheets are often drawn after the plans and show the house as built more closely.

Write down both readings and the sheets they came from. The video then shows which was built; when it shows the other one, the owner decides what the model follows.

The other sources rank after the drawings: the video confirms or questions a reading and shows what no sheet draws, the papers settle fittings and services, and a guess comes last and is marked as one.

## Video of the house

Video shows what was built. It checks the reading of the drawings and shows everything the sheets leave out: furniture, fittings, planting, lamps, what changed during building.

Ask for it like this:

- Walk slowly round the place being filmed. Turning on the spot gives the tracker no depth.
- One lens, no zoom, the phone held one way for the whole clip. HDR video and extra stabilisation off, lights on.
- Keep the floor or the ground in view, and finish where you started.
- A room: round its edge, 30 to 60 seconds. A staircase: up and down, with both sides and the floor at each end in view. How rooms join: one walk through every doorway. Outside: along each wall, then the corners.
- One long walk-round through the whole house is worth more than many short clips: it holds how everything joins. On the first house a walk-round of 7 minutes 21 seconds built most of the model.

Ask for video, never for measurements.

Copy the clip straight off the phone. A chat app such as WhatsApp shrinks it and strips what the tracker needs. With an Android phone, wireless debugging on, and `adb` paired:

```
adb shell ls -t /sdcard/DCIM/Camera | head
adb pull /sdcard/DCIM/Camera/NAME.mp4 homes/NAME/footage/CLIP/clip.mp4
```

A 4K clip of seven minutes is about 1.5 GB: keep it on the machine, and send the owner a smaller copy to look at (`ffmpeg -i clip.mp4 -vf scale=-2:720 -crf 28 small.mp4`; a file over about 25 MB did not reach the first owner's phone by chat).

Footage of a home stays on the machine, out of git and off any upload. Pictures made from it that will be shown to anyone else leave out people, screens, papers and number plates.

## Pictures and sketches

**Photos** fill single places a clip missed: the inside of a cupboard, a lamp, a fitting's make. A folder of 30 to 60 overlapping photos tracks like a clip, all from one lens and held the same way round. A single photo can still be placed from six or more marked points that do not all lie on one line or one wall ([step 7](07-check.md)).

**Screenshots of the model with a note** are how the owner reports what is wrong: flying through it, taking a picture, and saying in one line what is seen ("the main bedroom has a little patio", "the shower outside is just a block"). Each one is a list item: find it in the model, find the reason on the drawing or in the video, fix it in the build script, and show the same view again.

**The owner's own sketches** are often the only source for what is under the ground: water mains, cables and drains drawn by hand over a printed plan after digging. They are good to about 30 cm. Mark everything built from one as such, and draw it dashed where its exact route is a guess. The first house's pipes came from two such sketches, found as photos in a chat with the builder.

**Photos of the building work** (from the builder, the owner's phone, defect reports) show what is inside walls and under floors before it was closed up.

## The building's papers

Papers settle what the sheets leave out. Search them as text (`pdftotext`, or `drawing.py text --pdf FILE --page N --scale 1 WORD`) rather than reading them whole.

| Paper | What it settled on the first house |
|---|---|
| Specification (sanitaryware, finishes) | which basin, bath, taps and mixers stand in each room, and how high a shower head hangs |
| Site meeting minutes | instructions given during building: a tap moved, a pipe run behind a cupboard, a bath turned freestanding. An instruction is not proof it was done: the video confirms it |
| Variations list at the end of the contract | the final list of changes against the drawings |
| Council drawings of the drains | the only sheet with every waste line, rodding eye and level |
| Certificates (gas, electrical) | lengths and routes of services, such as 15 m of gas pipe with 12.5 m buried |
| Suppliers' papers | the solar panels: 15 of 550 W in three rows of five, where the model had 20 small ones |
| Quotes and bills of quantities | garden walls: lengths, heights, brick |

Write each fact down with its source and page, and say whether it is drawn, written, seen in a photo, or inferred.

## The place

- **Map pin.** Latitude and longitude from a pin on a map; three decimals is enough for the sun. They go in `home.toml` under `[place]`.
- **North.** From the site plan's north arrow, as degrees anticlockwise from up the sheet. Every sun and wind direction depends on it. `build_map.py` prints the compass bearing the dashboard's camera looks towards, worked out from `north`; check it against the map before drawing the weather.
- **The sun.** Worked out from the place and the date by the tools; never placed by eye in a picture where shadows matter.
- **Hills.** Public terrain tiles (from SRTM, about 30 m a point) give the land round the house: enough for a horizon and for when the sun goes behind a hill, never for the garden itself. The garden's levels come from the drawings. floorplan has no tool for this yet.

## Home Assistant and the owner's names

The dashboard ties each room, lamp, sprinkler station, alarm zone and device in the pictures to an entity in Home Assistant. Finding and checking the entities is part of [step 9](09-home-assistant.md); what only the owner can say is asked in [Add more](add-more.md#what-to-ask-the-owner-for-these).

You need a long-lived access token (your profile in Home Assistant, Security) and, to copy the files across, ssh to the Home Assistant machine ([step 9](09-home-assistant.md#reaching-home-assistant-over-ssh)).
