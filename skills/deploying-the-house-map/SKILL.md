---
name: deploying-the-house-map
description: Puts a floorplan house on Home Assistant - ties the pictures to entities in home.toml, checks every entity exists, copies the files over ssh into Home Assistant's www folder, registers the house map card and saves the dashboard - then looks at it in a headless browser. Use when filling in [home_assistant] in home.toml, deploying or redeploying the house map, when the card shows an old version, an entity is missing, a camera or sprinkler does not respond, or the dashboard has to be put back.
---

# Deploying the house map

The repository's folder: `cd -P "${CLAUDE_SKILL_DIR}/../.." && pwd`. The commands are in `guide/09-home-assistant.md`. Deploy to the example's own Home Assistant first (`guide/02-try-the-example.md`) whenever the card or `build_map.py` changed.

## Entities

- `build_map.py HOME.toml find WORD` lists entities by id or name; `check` lists every entity `home.toml` names that Home Assistant has not. Run `check` before every deploy; `deploy` stops on it too.
- Never guess an entity from its name. On the owner's earlier dashboards, ids that looked right and were not (`sensor.enviro_*` for `sensor.enviro_sensor_*`) were the largest group of more than 40 failures.
- Which room an entity is in, which alarm zone covers which room, and which cameras run on batteries come from the owner (`working-with-the-owner`), not from names.
- A Home Assistant MCP server (such as `ha-mcp`) helps look things up, but `find` and `check` are what the deploy trusts.

## Getting files there

- `FLOORPLAN_HA_URL` and `FLOORPLAN_HA_TOKEN` in `homes/NAME/.env`. Never print the token or put it anywhere else.
- `[home_assistant] host` is the name ssh knows the Home Assistant machine by (Terminal & SSH add-on, key-based), `www` is `/config/www/house`, `base` is `/local/house/`. `check_setup.py HOME.toml` tests both.
- Every deploy keeps the dashboard and the card resources that were there in `build/ha-before/`. Before the first deploy to a real Home Assistant, tell the owner, have them take a backup, and get a yes.
- On a Home Assistant the household is using, look first with `node tools/home-assistant/preview.mjs HOME.toml OUT/ ...`: the real frontend with live states, every change dropped.

## When it goes wrong

- Home Assistant's log: `ssh HOST ha core logs`; `/api/error_log` is empty on current versions. The card writes unexplained view jumps there under `house_map_card`, with the touches that came before.
- Touch bugs: reproduce with real touch through the DevTools protocol (`Input.dispatchTouchEvent`), fingers lifting in different orders; made-up pointer events missed the first house's pinch faults for five releases.
- Inside the SSH add-on, `SUPERVISOR_TOKEN` is refused by the API; use the long-lived token.
- A slow phone: unregister card resources nothing uses; each loads on every dashboard.
- Dashboards in YAML mode: `deploy` cannot register the card or save the dashboard; add both by hand.

## After a deploy

- The card's resource and every picture get a new `?v=` when they change, so phones do not keep old copies; a phone still needs one pull to refresh, or the app closed and opened.
- Look with the `dashboard-reviewer` agent, on a phone size and a desktop size. On a phone nothing shows until asked for: every icon at once was "quite busy with no way to hide items".
- A camera that streams only on demand is started when its sheet opens and stopped when it closes, within two minutes; a battery camera is never woken by the card. Live video needs go2rtc.
- Weather integrations change their terms: one began to charge and was replaced, and a weather entity in the old `platform: template` form raised a configuration error until written in the new form.

## Done when

`check` is clean, `deploy` ends with the dashboard's address, the `dashboard-reviewer` passes, and a lamp, a valve and an alarm sensor switched in Home Assistant show on the map.
