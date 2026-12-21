# 9. Put it on Home Assistant

In: the packed pictures and `points.json` from [step 8](08-pictures.md), and a Home Assistant. Out: a dashboard with the house map card, at `/house-map` (`[home_assistant] url_path`).

Try it on the example's own Home Assistant first ([step 2](02-try-the-example.md)); it is made afresh each time and nothing on it matters. Before the first deploy to a real one, take a backup (Settings, System, Backups, or `ha backups new` over ssh). `deploy` never restarts Home Assistant.

## The address and the token

Make a long-lived access token: your profile in Home Assistant, Security, at the bottom. Put it and the address in `.env` beside `home.toml`, which git leaves out with the rest of `homes/`:

```
FLOORPLAN_HA_URL=http://homeassistant.local:8123
FLOORPLAN_HA_TOKEN=...
```

They can also come from the environment. Every command here and `look.mjs` read them. The token is a full login to the owner's Home Assistant: keep it in that file only, never in a chat, a committed file or an MCP configuration that is shared. Inside the Terminal & SSH add-on, its own `SUPERVISOR_TOKEN` is refused (401) by the API these tools use; use the long-lived token there too.

### Reaching Home Assistant over ssh

`deploy` copies the pictures, the map and the card into Home Assistant's `www` folder, which Home Assistant serves at `/local/`. On a Home Assistant OS machine:

1. Install the Terminal & SSH add-on, give it your public key, and start it.
2. Give the machine a name in `~/.ssh/config`, such as `Host ha` with its address and `User root`, and check that `ssh ha ls /config` lists its configuration.
3. In `home.toml`: `host = "ha"` and `www = "/config/www/house"` under `[home_assistant]`, and `base = "/local/house/"`.

Without `host`, `deploy` copies into the folder `www` names on this machine; that is how the example works, and how a Home Assistant Container or Core install, which has no add-ons, works when its config folder is mounted here. If `/config/www` did not exist before, Home Assistant serves `/local/` only after a restart.

Anything in `www` is served without a login to whoever can reach Home Assistant, the pictures of the inside of the house included.

`python3 tools/check_setup.py HOME.toml` checks that Home Assistant answers with the token, and that ssh reaches the `www` folder.

## Tie the pictures to the entities

```
.venv/bin/python tools/home-assistant/build_map.py HOME.toml find light       # entities whose id or name has this word
.venv/bin/python tools/home-assistant/build_map.py HOME.toml check            # what home.toml names that Home Assistant does not have
```

Fill in the tables under `[home_assistant]` in `home.toml`; `example/home.toml` has every one:

| Table | Ties |
|---|---|
| `[home_assistant.lamps]` | each lamp zone from step 8 to the light or switch that turns it on |
| `[home_assistant.rooms]` | each room to the entities shown when it is tapped |
| `[home_assistant.stations]` | each sprinkler station to its valve: a switch (`valve = "switch..."`), or a station of an OpenSprinkler controller |
| `[home_assistant.alarm]` | each alarm zone to its sensor |
| `[home_assistant.things]` | each thing to press to its entity, with the icon group it shows in |
| `[home_assistant.temperature]`, `[[home_assistant.hint]]` | a room's temperature; a reminder when something is left on in a room where nothing has moved |
| `weather`, `drawer` | the weather entity for the sky, and the entities in the card's drawer |

A camera that gives live video only after a service starts it (some battery brands do) names those services on its line in `[home_assistant.things]` (`stream = { start = "...", stop = "...", limit = 120 }`), and `battery = true` when it runs on batteries; `example/home.toml` shows the line.

Never guess an entity from its name: an id that looks right and is not was the largest group of failures in the first owner's earlier dashboards. `check` lists each one Home Assistant does not have.

## Look before you deploy

```
node tools/home-assistant/preview.mjs HOME.toml shots/ shot:open --phone shot:phone
```

`preview.mjs` shows the dashboard as `deploy` would make it, in the real Home Assistant with its live states, without changing anything there: it serves the map, the card and the pictures from this machine and drops every message that could change something, then lists what it dropped. It takes the same steps as `look.mjs` below. Use it on a Home Assistant that people in the house are using.

## Deploy

```
.venv/bin/python tools/home-assistant/build_map.py HOME.toml deploy
```

1. Writes `house-map.json` (everything the card knows about the house) and `dashboard.json`.
2. Stops if `check` finds an entity that is not there.
3. Copies the pictures, the map and the card into the `www` folder.
4. Keeps the dashboard and the list of card resources that were there before in `build/ha-before/`.
5. Registers the card as a resource with a new `?v=` whenever the card changes, and gives every picture one too, so no phone keeps an old copy.
6. Saves the dashboard.

## Look at it

```
PLAYWRIGHT_FROM=... node tools/home-assistant/look.mjs HOME.toml shots/ shot:open storey:loft shot:lifted roof shot:closed
```

`look.mjs` opens the dashboard in a headless browser, does its steps in order and saves a picture at each `shot:`. `storey:ID` lifts a storey off or puts it back, `roof` puts the roof on or off, `zoom:U0,V0,U1,V1` and `home` zoom in and out, `show:GROUP` shows a group of icons, `tap:U,V` presses the picture, `set:ENTITY=STATE` switches an entity, `--phone` uses a phone's screen. It ends by saying whether the browser complained about the house map. After `npm install` in this folder, `PLAYWRIGHT_FROM` can be left out; `CHROME` names another browser.

## The card

`tools/home-assistant/house-map-card.js` knows nothing about a house but what `house-map.json` says.

- A tap on a room, lawn or zone opens one sheet with every station, zone and control there.
- Icons show by group, and every group starts hidden: a chip shows each.
- Lamps glow over the dusk picture; stations water with a small animation; alarm zones light up.
- The roof goes on and off, and a storey lifts off with its button. Nothing is shown or hidden because of where the view happens to be (the card option `auto_lift: true` brings back lifting on zoom, for a house where it works): on the first house, lifting a storey when the view was zoomed near it made a room vanish while the owner was zooming towards it.
- With the weather pictures from step 8, the house lies under its own sun, clouds, rain and wind, mixed by `house-fx.js` from the weather entity and `sun.sun`; without them the card draws simpler weather.
- A replay plays back the last day from Home Assistant's history.
- A camera that streams only on demand is started when its sheet opens and stopped when it closes, after two minutes at most; a battery camera shows its last picture and a button, and is never woken by the card. Live video in the browser needs Home Assistant's go2rtc.

After a new card, a phone needs one pull to refresh, or the app closed and opened. The card writes its version to the browser's console (`house-map-card 1.13.0`); check that number before testing a fix on a phone. When the view jumps without a gesture that explains it, the card writes a line to Home Assistant's log (logger `house_map_card`) with the view before and after and the last touches, at most 20 a page load: that is how an agent sees what happened on the owner's phone.

## When something is wrong

| What happens | Do |
|---|---|
| `check` lists an entity as missing | `find WORD` for the real id; never take one from its name. After removing an integration, run `check` for every dashboard that used it |
| the phone shows the old card | pull to refresh, or close and open the app; check the version in the console |
| the view jumps on the owner's phone | read the `house_map_card` lines in Home Assistant's log |
| Home Assistant's log is needed | `ssh HOST ha core logs` or Settings, System, Logs; the API's `/api/error_log` is empty on current Home Assistant |
| the dashboard loads slowly on a phone | every registered card resource loads on every dashboard: on the first house, unregistering unused community cards took a slow phone from 23.7 s to 12.8 s. The house map needs only its own card and Home Assistant's own cards |
| dashboards are kept in YAML | `deploy` writes dashboards and resources through Home Assistant's storage; in YAML mode add the card under `lovelace: resources:` and the dashboard in `configuration.yaml` yourself |
| a camera shows a still picture | the camera needs go2rtc for live video, and an on-demand camera must report it is streaming before its player is made; an H.265 stream does not play in every desktop browser |
| a sensor never lights its zone | look at its history first: some alarm integrations report indoor zones only while armed, or not at all |
| the dashboard has to go back | the file in `build/ha-before/` is the dashboard as it was |

One agent changes the card and the dashboard at a time, as with an open Blender.

## On the first house

The first dashboard was Home Assistant's own picture-elements card with every icon on the picture at once; the owner found it "quite busy with no way to hide items", and the custom card with hidden groups and one sheet per place replaced it the same day. The owner uses it mostly on a phone. Pinch-zoom took six releases to settle, because the first fixes were tested with made-up pointer events; test touch with the browser's real touch input (`Input.dispatchTouchEvent` through the DevTools protocol), fingers lifting in different orders.

Right when: `deploy` ends with the dashboard's address, `look.mjs` saves its pictures and reports no complaints from the browser, and the dashboard follows a lamp, a valve and an alarm sensor switched in Home Assistant.
