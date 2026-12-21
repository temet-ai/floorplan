# 8. Draw the dashboard's pictures

In: the checked model from [step 7](07-check.md) and `home.toml`. Out: `build/pictures/`, a set of pictures of one size from one camera that lie exactly over each other, and `points.json`, where everything is on them.

```
B="blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py --"
$B HOME.toml frame               # once: prints [view] for home.toml
$B HOME.toml all --small         # half size, in small/, to look at first
$B HOME.toml all                 # the whole set
.venv/bin/python tools/pictures/pack.py HOME.toml
```

## Fill in home.toml first

| Section | What it says | Example |
|---|---|---|
| `[cut]` | the height everything is sawn at, which collections are sawn, and which come off whole | `height = 2.20`, `through = ["Walls", "Openings", "Fittings", "Floors"]`, `off = ["Roofs"]` |
| `[[storey]]` | a room over other rooms: `box`, `floor` and `cut`, in metres | the example's loft |
| `[lamps.ID]` | a zone of lamps that switch together, by object name; `stronger` makes it show from the camera's distance | `of = ["Lamp_Kitchen_1", "Lamp_Kitchen_2"]` |
| `[rooms.ID]` | each room as oblongs inside its walls, in metres; `outside = true` for a garden | `boxes = [[0.25, 6.20, 0.25, 3.30]]` |
| `[alarm.ID]` | each alarm zone: a whole room, or oblongs for a beam outside | `room = "kitchen"` |
| `[things.ID]` | each thing to press: an object, or a place in metres | `object = "Gate"` |

Sprinkler stations, when the house has them, come from `garden/areas.json` or the garden map in [Add more](add-more.md#sprinklers-and-the-garden-map).

## The camera never moves

`frame` works out an isometric camera that holds the whole plot, and prints it. Choose its corner first (`[view] turn`): the corner that shows the entrances, the garage doors and the main outdoor space, where no storey hides another one the owner needs. Plan the storeys that lift off at the same time. Put the camera in `home.toml` once and never change it: every picture, mask and point is laid over the others, and over pictures drawn months before, so a change to the house is drawn from that same camera.

## What comes out

| File | What it is |
|---|---|
| `base_day`, `base_night` | the house with its roof off, by day and at dusk with every lamp off. Dusk is light enough to find every room |
| `light_ID` | each zone of lamps alone, to lay over the dusk picture with `mix-blend-mode: screen` |
| `zone_ID`, `zone_ID_tint` | a mask for each room, sprinkler station and alarm zone, as far as it can be seen; the tint is blue for water and red for an alarm |
| `STOREY/...` | for a room over other rooms: what lies under it, with its lamps and masks, transparent elsewhere |
| `..._closed` | the same view with the roof on |
| `points.json` | where every room, station, zone, lamp and thing is, in parts of the picture's width and height, also with the roof on |
| `top.png` (with `top`) | the garden from straight above, for the garden map |

![Four of the example's layers: the day picture, dusk with every lamp off, dusk with each lamp layer screened over it, and the day picture with the masks of two sprinkler stations in blue and an alarm zone in red](pictures/layers.jpg)

## How each layer is made

- **The cut.** Everything in the collections in `[cut] through` is sawn at `[cut] height`, and the cut faces get a flat colour only the camera sees, which follows the daylight. Roofs come off whole. A hanging lamp keeps a short end of cord.
- **Lamp layers.** What was cut off is put back, hidden from the camera, so a lamp lights only its own room. Each zone is drawn alone in the dark and added to the dusk picture while both are still linear light; the layer that gives exactly that sum when screened over the dusk picture is what is saved.
- **What always glows** (screens, a growing tent) is in both base pictures and in no lamp layer.
- **A room over other rooms** is drawn in its place, with a patch to lay over the base when it is lifted off. The patch covers everything that changes when the room goes, its shadow too.
- **Masks.** A room's mask lies level with the top of the cut walls, so it fills the opening one looks into and nothing in the room hides it. Outside, a mask lies on the ground, and walls and trees in front hide it; a bed's mask lies among its leaves.
- **Tilt-shift**, when `[view] focus` names two points of the house: sharp along the house, softer further out. Keep the house, the drive and the gate sharp.
- **Graphics memory.** Blender uses the graphics card when there is one. Before each picture the tools wait until the card has `[render] need_mib` free (4200 by default), and draw on the processor while it has less than `keep_mib` (1200), so a second job on the card slows the set down instead of taking the machine down. Still run one big drawing job at a time; `--cpu` leaves the card alone.

## Have the pictures judged

Before the owner sees a set, give a fresh reviewer (the `dashboard-reviewer` agent) numbered stills with plain names (`1-open-sunny-1630.png`, `2-roof-on-dusk-lamps.png`), the last picture the owner approved as the reference, what each picture is for and what the owner has said about earlier ones; never your own verdict or numbers. Fix what it finds, have a fresh one look once more, and write down any finding you disagree with and why. On the first house this found fog over the gate, rain as a flat sheet and white smears on the wet drive before the owner saw them.

## Check the layers line up

`pack.py` checks every new base picture, and each storey's, against the copy it kept from the last set (`build/pictures/.last/`), part by part, and ends with an error when any part has moved by more than a pixel. After a change you meant, such as a new extension on the house, delete `.last/` to take the new set as the reference. `tools/pictures/align.py A B` checks any two pictures the same way.

Right when: `pack.py` reports one size for every picture, nothing it expected missing, no point off the picture and no part moved; and laid over each other, every lamp's light stays in its own room, every mask lies on its room, a lifted storey's patch blends into the base, and with every lamp off every room can still be told apart at dusk.

## Which file is the contract

The pictures and the card meet in three places: `points.json` (where everything is, in parts of the picture), the weather set's `manifest.json` (the camera, north, the storeys and every picture), and `window.HouseFx` in `house-fx.js`, which the card calls. Keep those stable when changing one side, and one agent can own the pictures while another owns the card.

## On the first house

Two parts of the first house stand over other rooms, so they lift off to show what is under them. The first version drew the rooms under them 2.15 times larger in the corners of the picture, which confused the owner; drawn in place with a patch, the house reads as one place to move round. The first dusk was "very dark", and went up about 1.5 stops. A first tilt-shift blurred the garage, the drive and the gate, which are what the owner looks at most; only the outer hedges and lawns are soft now. The full set of 112 pictures at 2400 by 1600 took 37.6 minutes on an 8 GB card, about 20 seconds a picture. A second Blender drawing on the same card at the same time filled its memory and the machine had to be restarted.
