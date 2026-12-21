# 2. Try it on the example cottage

In: the setup from [step 1](01-set-up.md). Out: Weatherwax Cottage, a made-up house, on a Home Assistant of its own at http://localhost:18123/house-map.

The cottage has one storey and a loft over part of it, six lamps, a garden with four sprinkler stations, three alarm zones and a gate camera. Its plan is a CAD PDF drawn by `example/draw_plan.py`, standing in for an architect's. Running it from the PDF to the dashboard shows what each step makes before you start on your own house, and that every program works.

![The cottage's ground floor plan and its model with the roof off, and below them its dashboard at night in the rain, with the gate lawn watering and the loft lifted off](pictures/path.jpg)

## Run it

```
.venv/bin/python example/draw_plan.py                                    # 1. the plan as a CAD PDF, in example/plans/
.venv/bin/python tools/plans/catalog.py example/home.toml sheets         # 2. every page as a picture
.venv/bin/python tools/plans/catalog.py example/home.toml                #    the panels, and example/plans/index.html to browse them
blender -b --factory-startup --python-exit-code 1 -P tools/model/save.py -- example/home.toml
                                                                         # 3. the model, example/build/model.blend; ends with SAVED
.venv/bin/python tools/model/plan_check.py example/home.toml             # 4. every wall face against the PDF; ends with nothing to look at
B="blender -b example/build/model.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py --"
$B example/home.toml all                                                 # 5. the dashboard's pictures: about 15 minutes on an 8 GB graphics card
.venv/bin/python tools/pictures/pack.py example/home.toml                #    WebP, coloured masks, and a check of the set
blender -b example/build/model.blend --factory-startup --python-exit-code 1 -P example/home-assistant/gate.py
                                                                         #    the still picture the made-up gate camera shows
.venv/bin/python example/home-assistant/start.py                         # 6. Home Assistant in Docker at http://localhost:18123
.venv/bin/python tools/home-assistant/build_map.py example/home.toml deploy
```

Open http://localhost:18123/house-map and sign in as `granny`, password `headology`. This Home Assistant listens only on your own machine and is made afresh each time `start.py` runs. `.venv/bin/python example/home-assistant/start.py stop` stops it.

To try the steps quicker first, `$B example/home.toml all --small` draws the pictures at half size in about four minutes, and `pack.py example/home.toml --small` packs them. On a machine with no graphics card add `--cpu`.

## What to try on the dashboard

Every lamp, valve and sensor of the cottage is a switch under Settings, Devices & services, Helpers, and the map follows them:

- Switch on "Switch: kitchen lamps": the kitchen glows in the dusk picture.
- Switch on "Valve: gate lawn": the lawn by the gate waters.
- Switch on "Pretend: movement in the front room": alarm zone 1 lights up.
- Press the loft's button: it lifts off and shows the front room and kitchen under it.
- Tap a room: one sheet with everything in it.

## The house's own weather

```
$B example/home.toml weather                                             # about 16 minutes on an 8 GB card; --small to try it
.venv/bin/python tools/pictures/pack.py example/home.toml
.venv/bin/python tools/home-assistant/build_map.py example/home.toml deploy
```

With these pictures the card lights the house by the real sun for the time of day and year, and mixes in clouds, rain and wind from Home Assistant's weather entity. Without them the card draws simpler weather of its own. To try it without Home Assistant: `.venv/bin/python -m http.server 8767`, then open http://localhost:8767/tools/home-assistant/weather-bench.html?base=/example/build/pictures/, which has sliders for the day, the hour, the weather, the lamps, the roof and the loft.

## Right when

- `save.py` ends with `SAVED`, and `plan_check.py` ends with no face off and no wall missing.
- `pack.py` reports one size for every picture and nothing missing.
- `build_map.py ... deploy` ends with the dashboard's address, and the dashboard follows the switches above.

`python3 tools/check_setup.py example/home.toml` names what is missing when one of these fails.
