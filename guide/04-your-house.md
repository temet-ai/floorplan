# 4. Start your house's folder

In: a name for the house, and what you collected in [step 3](03-collect.md). Out: `homes/NAME/` with a `home.toml` that every later step reads.

```
python3 tools/new_house.py NAME --title "What you call the house" --pdfs ~/Documents/house-plans
```

It makes, and never writes over:

| File | What it is | Filled in at |
|---|---|---|
| `home.toml` | everything the tools know about the house; each section says which step fills it in | every step |
| `build.py` | the script that builds the model, empty but for the import and the origin | [6](06-model.md) |
| `reading.md` | every fact read from the drawings, one line each with its sheet | [5](05-drawings.md) |
| `state.md` | where the house stands: done, next, open questions, the owner's decisions with dates; an agent reads it when it starts and writes it before it stops | every step |
| `garden/areas.json` | optional: sprinkler stations, and the lawns and beds they water | [Add more](add-more.md) |
| `plans/` | the catalog of the drawings; also the PDFs, when `--pdfs` is left out | [5](05-drawings.md) |

Git leaves `homes/` out, except its README, so the house stays on your machine. To keep its history, run `git init` in its folder. `example/` is a whole house to compare with at every step; `example/home.toml` has every section filled in.

## Fill in now

```toml
[place]
latitude = -33.86              # the pin on a map; three decimals is enough for the sun
longitude = 151.21
north = 0                      # degrees that north lies anticlockwise from up the sheet, from the site plan's north arrow
```

The sun, the shadows and the wind on the dashboard depend on these three. Write `north` once you have the site plan in front of you in step 5.

## What each section of home.toml is for

| Section | Says | Step |
|---|---|---|
| `[home]` | the house's name, its build script, where the model and the pictures go | 4 |
| `[plans]` | where the PDFs and the catalog are; `wall_pen`, the narrowest pen the walls are drawn with | 5 |
| `[plans.sheets.NAME]` | where a panel's top left corner lies in the model, and its scale | 5 |
| `[[plans.check]]` | the heights and panels the plan check holds the model against | 7 |
| `[place]` | latitude, longitude, north | 4 |
| `[view]` | the dashboard's camera, printed once by `cutaway.py ... frame` and never changed | 8 |
| `[cut]`, `[[storey]]` | what is cut off to show the rooms; a room over other rooms that lifts off | 8 |
| `[lamps.ID]`, `[rooms.ID]`, `[alarm.ID]`, `[things.ID]` | the lamp zones, rooms, alarm zones and things to press, by object name or in metres | 8 |
| `[weather]` | optional: fewer times of year for the sun, and which materials get wet or sway | 8 |
| `[marks.ID]` | what the marking page asks you to point out | 9 |
| `[home_assistant]` and its tables | the entity each lamp, room, station, zone and thing belongs to, and where the files go | 10 |

Positions are the model's metres, x to the right and y up the sheet, unless a name says mm. Paths count from the folder `home.toml` is in.

Right when: `python3 tools/check_setup.py homes/NAME/home.toml` finds the PDFs and the build script.
