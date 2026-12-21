#!/usr/bin/env bash
# Draws the pictures on the guide's step pages from the example cottage: a crop of its drawing with the ruler, its plan check, its picture layers, and the two pages for the owner.
# Needs the example built and its pictures drawn and packed (guide/02-try-the-example.md), ImageMagick, and PLAYWRIGHT_FROM set for the two pages.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(mktemp -d)
pics=example/build/pictures
to=guide/pictures
font=$(fc-match -f '%{file}' sans)                                    # any sans the machine has

.venv/bin/python tools/plans/drawing.py crop --home example/home.toml --panel ground-floor --box 0,0,6000,4000 "$out/crop.png" > /dev/null
magick "$out/crop.png" -resize 1400x -quality 84 "$to/drawing.jpg"

mkdir -p "$out/cottage/build"                                         # the plan check on a copy with one wall 60 mm out and one left out, as in tests/test_model.py
cp -r example/home.toml example/plans "$out/cottage/" && cp example/build/model.blend "$out/cottage/build/"
blender -b "$out/cottage/build/model.blend" --factory-startup --python-exit-code 1 --python-expr \
  "import bpy; o = bpy.data.objects; o['Wall_Larder'].location.x += .06; o.remove(o['Wall_Bedroom']); bpy.ops.wm.save_mainfile()" > /dev/null
.venv/bin/python tools/model/plan_check.py "$out/cottage/home.toml" > "$out/check.txt" || true
grep -A3 "^ground floor" "$out/check.txt" || cat "$out/check.txt"
magick "$out/cottage/build/plan-check/ground-floor.png" -trim -bordercolor white -border 20 -resize 1400x -quality 84 "$to/plan-check.jpg"

box=$(magick $pics/base_day.webp -trim -format '%wx%h%X%Y' info:)                    # the same part of every layer
tile() { magick -size 2400x1600 xc:'#1b2026' "$1" -compose over -composite "${@:2}" -crop "$box" +repage -resize 900x -gravity south -background '#1b2026' -splice 0x0 "$out/t$n.png"; n=$((n + 1)); }
label() { magick "$out/t$1.png" -gravity north -background '#1b2026' -fill '#e8e8e8' -font "$font" -pointsize 26 -splice 0x48 -annotate +0+10 "$2" "$out/t$1.png"; }
n=0
tile $pics/base_day.webp
tile $pics/base_night.webp
tile $pics/base_night.webp $(for l in $pics/light_*.webp; do case $l in *_closed.webp) ;; *) printf '( %s -background black -flatten ) -compose screen -composite ' "$l";; esac; done)
tile $pics/base_day.webp $pics/zone_s1_tint.webp -compose over -composite $pics/zone_s3_tint.webp -compose over -composite $pics/zone_z1_tint.webp -compose over -composite
label 0 "base_day"; label 1 "base_night: dusk, every lamp off"; label 2 "base_night with each light_ layer screened over it"
label 3 "zone_s1, zone_s3 and zone_z1 tinted over base_day"
magick \( "$out/t0.png" "$out/t1.png" +append \) \( "$out/t2.png" "$out/t3.png" +append \) -append -bordercolor '#1b2026' -border 8 -quality 84 "$to/layers.jpg"

node tests/pages.mjs "$out" > /dev/null
magick "$out/garden.png" -resize 1400x -quality 84 "$to/garden-map.jpg"
magick "$out/marks.png" -resize 1400x -quality 84 "$to/marks.jpg"
rm -r "$out"
ls "$to"/*.jpg
