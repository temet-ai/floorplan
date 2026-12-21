#!/usr/bin/env bash
# Draws guide/pictures/path.jpg for the README: the example's ground floor plan and its model with the roof off side by side, and under them its dashboard at night,
# raining, the gate lawn watering, and the loft lifted off so the front room and kitchen under it show with their lamps on.
# Needs the example built, its pictures packed and deployed to its own Home Assistant (README, "Try it on the example"), ImageMagick, and PLAYWRIGHT_FROM set.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(mktemp -d)
lamps="set:input_boolean.front_room_lamp=turn_on set:input_boolean.kitchen_lamp=turn_on set:input_boolean.bedroom_lamp=turn_on set:input_boolean.porch_lamp=turn_on
       set:input_boolean.bathroom_lamp=turn_off set:input_boolean.loft_lamp=turn_off"
water="set:input_boolean.water_1=turn_off set:input_boolean.water_2=turn_on set:input_boolean.water_3=turn_off set:input_boolean.water_4=turn_off"
node tools/home-assistant/look.mjs example/home.toml "$out" $lamps $water set:input_select.weather=rainy storey:loft wait:3000 shot:dashboard \
  set:input_select.weather=partlycloudy set:input_boolean.water_2=turn_off
magick example/plans/panels/floor-plans/ground-floor.png -trim -bordercolor white -border 40 -resize x1000 "$out/plan.png"
magick example/build/pictures/base_day.webp -background '#1b2026' -flatten -trim -bordercolor '#1b2026' -border 40 -resize x1000 "$out/model.png"
magick "$out/plan.png" "$out/model.png" -bordercolor '#1b2026' -border 10 +append -resize 2400x "$out/top.png"
magick "$out/dashboard.png" -crop 1184x832+256+68 -bordercolor '#1b2026' -border 8 -resize 2400x "$out/board.png"
magick "$out/top.png" "$out/board.png" -append -quality 84 guide/pictures/path.jpg
rm -r "$out"
echo guide/pictures/path.jpg
