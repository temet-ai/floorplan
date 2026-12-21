# Add more

The steps put the house on its dashboard with its rooms, its lamps, the roof and the storeys that lift off. Everything on this page is added afterwards, one piece at a time, when the house has it and its owner wants it. Each piece is a few lines in `home.toml`, sometimes a set of pictures, and a deploy. `example/home.toml` has every piece filled in.

| Piece | Adds | Needs |
|---|---|---|
| [The house's own weather](#the-houses-own-weather) | the real sun, clouds, rain and wind over the house | a `weather.` entity, about 16 more minutes of drawing |
| [Sprinklers and the garden map](#sprinklers-and-the-garden-map) | each lawn and bed tinted while its station waters | a sprinkler controller in Home Assistant |
| [Alarm zones](#alarm-zones) | a room or beam that lights up when its sensor trips | the alarm's zone sensors |
| [Cameras](#cameras) | a camera's live view in the sheet of its place | camera entities; go2rtc for live video |
| [Things to tap](#things-to-tap) | an icon on the picture for any device, at the place it hangs | the owner's marks |
| [Room temperature, reminders, replay](#room-temperature-reminders-replay) | a room's temperature, a reminder when something is left on, the last day played back | the entities |

After adding a piece, [step 10](10-changes.md) says what to run again.

## The house's own weather

```
B="blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py --"
$B HOME.toml weather              # after `all`; --small to try it first
.venv/bin/python tools/pictures/pack.py HOME.toml
```

This draws the light and the maps that the card's weather mixer (`tools/home-assistant/house-fx.js`) mixes in the browser by the real sun, clouds, rain, wind and lamps: for the open house, each storey lifted off, and the roof on. The sun is drawn by itself every half hour of daylight for five times of the year, so shadows fall where they fall at that hour and season; `[weather] rows` draws fewer times of the year. The example's full set is about 350 sun pictures and took 16 minutes on an 8 GB graphics card. `tools/pictures/weather.py` lists every picture.

What the rain wets, what the wind bends and where water stands are read from the materials. `[weather] materials` says which material names count as which kind, the way `MATERIALS` in `weather.py` does for `parts.py`'s own.

To look at it without Home Assistant, serve the repository's folder (`.venv/bin/python -m http.server 8767`) and open `http://localhost:8767/tools/home-assistant/weather-bench.html?base=/HOUSE/build/pictures/`, which has sliders for the day, the hour, the weather, the lamps, the roof and the storeys. For stills to review, `node tools/home-assistant/bench.mjs` opens the same page headless and saves a screenshot for each set of sliders, with the frames per second and any errors; its header lists the options. `pack.py HOME.toml --against SHOT.png` checks that a screenshot lies exactly on the pictures.

`[home_assistant] weather` can be any `weather.` entity. The card reads its `condition`, `wind_speed`, `wind_bearing` and `cloud_coverage` attributes, and works out the rain from the condition. A provider that charges per call should be polled slowly: the first house polled conditions every 30 minutes and the forecast every 6 hours, about 1,600 calls a month. A template weather entity is written in the `template: - weather:` form; the old `weather: - platform: template` form raises a configuration error on current Home Assistant (`example/home-assistant/template.yaml` has the new form).

In `home.toml`: `[home_assistant] weather = "weather.NAME"`. With the weather pictures the card lights the house by the real sun for the time of day and year; without them, but with the entity, it draws simpler weather of its own.

## Sprinklers and the garden map

```
blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py -- HOME.toml top
.venv/bin/python tools/garden-map/serve.py HOME.toml          # http://localhost:8765
```

The page shows the garden from straight above. Put the stations in `garden/areas.json` first, with the names the sprinkler controller gives them (`{"key": "S1", "name": "Lawn by the pear tree", "what": "lawn"}`). Lawns and beds outlined there are where the page starts; with none, the owner draws them.

On the page the owner gives each area its station (Water), splits a lawn where one station ends (Split), draws a bed that is missing (Draw) and moves corners (Edit). It saves `garden-map.json` as it goes, with the save before kept beside it as `garden-map.previous.json`. The station masks and the dashboard read that file before `areas.json`.

![The garden map of the example: the stations listed on the left with the area each waters, and the garden from above with each lawn and bed coloured by its station](pictures/garden-map.jpg)

After the owner changes it, draw the station masks again from the same camera and deploy: `cutaway.py ... zones`, `pack.py`, `build_map.py ... deploy`.

In `home.toml`, `[home_assistant.stations]` ties each station to its valve: a switch (`s1 = { valve = "switch.lawn_by_the_gate" }`), or a station of an OpenSprinkler controller. A tap on a lawn opens its station's controls, and the lawn waters with a small animation while the valve is open.

## Alarm zones

`[alarm.ID]` in `home.toml` names a zone and what it covers: a whole room (`room = "kitchen"`), or oblongs outside for a beam. `[home_assistant.alarm]` ties each zone to its sensor. Draw the masks (`$B HOME.toml zones`), pack, and deploy; a zone lights red while its sensor is on, and stays lit for five minutes after.

Which zone covers which room or beam comes from the owner: the panel's list has numbers and names, not places. Before building on a sensor, look at its history in Home Assistant: some alarm integrations report indoor zones only while armed, or not at all.

## Cameras

A camera goes in `[things]` and `[home_assistant.things]` like any device, and in the `[home_assistant.rooms]` list of the room whose sheet should show it. A camera that gives live video only after a service starts it (some battery brands do) names those services on its line: `stream = { start = "...", stop = "...", limit = 120 }`; the card starts the stream when the sheet opens, waits until the camera reports it is streaming, and stops it when the sheet closes or after `limit` seconds. With `battery = true` the card shows the last picture and a button, and never wakes the camera. Live video in the browser needs Home Assistant's go2rtc, and an H.265 stream does not play in every desktop browser.

## Things to tap

```
.venv/bin/python tools/marks/serve.py HOME.toml               # http://localhost:8766; --lan to open it on a phone on the same Wi-Fi
```

It asks for what `[marks]` in `home.toml` lists. The owner picks a thing and taps where it is on the dashboard's picture: a point for a device, an outline for an alarm zone or a beam (`kind = "area"`), a point and the way it looks for a camera (`kind = "aim"`). Marks save as they are made, in parts of the picture's width and height. With `--lan` anyone on the same network can open and change the marks while it runs.

![The marking page of the example: the cottage's picture with the gate camera, the Wi-Fi point and the garden beam marked, and the list of things to mark beside it](pictures/marks.jpg)

Then:

```
blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/marks/place.py -- HOME.toml
```

`place.py` looks from the dashboard's camera through each mark and prints the thing in the model it lands on, as lines for `[things]` in `home.toml`. A tap on a slanted picture is a hand's width off, so give a thing the object it plainly is (`object = "Gate_Camera"`) rather than the tapped point, and leave the marks as they were made.

`[home_assistant.things]` then ties each thing to its entity, with the icon group it shows in. A plain light or switch toggles when its icon is tapped; anything with more controls opens its card.

## Room temperature, reminders, replay

- `[home_assistant.temperature]` tints a room by the temperature of a climate entity or sensor.
- `[[home_assistant.hint]]` shows a reminder when something is left on in a room where nothing has moved for a while.
- The replay, a clock button on the card, plays back the last day from Home Assistant's history for every lamp, station and zone on the map.

## What to ask the owner for these

Ask these once:

- what each thing is called, so the dashboard uses the owner's names: the alarm panel's zones carry the installer's names, the sprinkler controller has its own station names, and some devices have names of their own;
- which room an entity is in when its name does not say; never guess it from a name;
- which alarm zone covers which room or beam: the panel's list has numbers and names, not places;
- which cameras run on batteries.

Never ask the owner to measure anything: the drawings have the sizes.
