# 10. Keep it up to date

What to run again after each kind of change. The camera in `[view]` never changes, so every new picture lies exactly over the ones already on the dashboard.

```
B="blender -b HOUSE/build/model.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py --"
```

| After | Run |
|---|---|
| a change to `build.py` | `save.py`, `plan_check.py`, `model_check.py`, then `$B HOME.toml all` (and `weather` if the house has it), `pack.py`, `build_map.py ... deploy` |
| the owner moved, added or deleted furniture in Blender and saved | `save.py` keeps it; then the pictures as above |
| a new lamp | the lamp in `build.py` with its own glowing material and light, `[lamps.ID]` and `[home_assistant.lamps]`, then `save.py`, `$B HOME.toml lights`, `$B HOME.toml closed` (the same with the roof on), `$B HOME.toml points`, `pack.py`, `deploy` |
| a new room, station or alarm zone | `[rooms]`, `garden/areas.json` or `[alarm]`, then `$B HOME.toml zones` (it writes the points too), `pack.py`, `deploy` |
| the owner changed the garden map | `$B HOME.toml zones`, `pack.py`, `deploy` |
| a new device to tap | `[marks]` and the marking page, `place.py`, then `[things]` and `[home_assistant.things]`, `$B HOME.toml points`, `deploy` |
| an entity renamed in Home Assistant | `home.toml`, then `build_map.py ... check` and `deploy` |
| a new version of floorplan's card | `deploy`: the card gets a new address, so phones load it after one pull to refresh |

`cutaway.py` does one of `frame`, `base`, `lights`, `zones`, `points`, `closed`, `top`, `all` or `weather` per run. `--only NAME,NAME` limits it to the named lamps or zones. `--again` puts the pictures together again from what was drawn before, without drawing.

`deploy` keeps the dashboard that was there before in `build/ha-before/`, so a bad deploy can be put back.

## Changes to the house that the camera cannot take

When the house grows past the edges of the picture (an extension, a new outbuilding), the camera has to move. Then every picture is drawn again with the new `[view]` from `frame`, and every mark is made again, since the marks are in parts of the old picture.

Right when: `pack.py` reports one size for every picture, `build_map.py ... check` finds every entity, and the dashboard shows the change.
