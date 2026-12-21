"""Turns the pictures of cutaway.py into WebP for the dashboard, colours the masks, and checks the set.

    .venv/bin/python tools/pictures/pack.py HOME.toml [--small]
    .venv/bin/python tools/pictures/pack.py HOME.toml --against SHOT.png [--base base_night]      only hold a picture, such as a bench screenshot, against a base


A station's mask comes out blue and an alarm zone's red, as zone_<name>_tint.webp. Prints what is empty, what points.json names and is not there, and what lies off the picture.
The weather pictures (weather/), when there are any, are packed too, and their manifest is written again listing only what was packed: the card never asks for a picture
that is not there.
Each base picture (by day and at dusk, open, closed and each storey's) is held against the one packed before with align.py, which pack keeps in .last/: a part shifted by
more than a point is listed, the earlier picture is kept as the one to compare with, and pack ends with 1. When the shift is meant, delete .last/ and pack again.
"""
import glob
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import home  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align  # noqa: E402

TINT = {"stations": (40, 150, 255), "alarm": (255, 60, 70)}
h, rest = home.from_args(sys.argv[1:])
folder = os.path.join(h.pictures, "small") if "--small" in rest else h.pictures
if "--against" in rest:
    shot = rest[rest.index("--against") + 1]
    name = rest[rest.index("--base") + 1] if "--base" in rest else "base_day"
    sys.exit(0 if align.check(os.path.join(folder, name + ".webp"), shot) else 1)
points = json.load(open(os.path.join(folder, "points.json")))
storeys = list(points["patches"])
kind = {k: g for g in TINT for k in points[g]}
paths = sorted(p for part in ("", *storeys) for p in glob.glob(os.path.join(folder, part, "*.png")))


def pack(path):
    name = os.path.basename(path)[:-4]
    img = Image.open(path)
    img = img.convert("RGB" if name.startswith("light_") else "RGBA")                     # lamps lie on black, for mix-blend-mode: screen
    empty = not (img.getbbox() if img.mode == "RGB" else img.getchannel("A").getbbox())
    out = path[:-4] + ".webp"
    img.save(out, quality=85, method=6, alpha_quality=90)
    made = [(os.path.relpath(out, folder), img.size, os.path.getsize(out) / 1024, empty)]
    key = name.removeprefix("zone_").removesuffix("_closed")
    if name.startswith("zone_") and key in kind:
        tint = Image.new("RGBA", img.size, (*TINT[kind[key]], 0))
        tint.putalpha(img.getchannel("A").point(lambda v: min(255, int(v * 1.25))))
        out = path[:-4] + "_tint.webp"
        tint.save(out, quality=85, method=6)
        made.append((os.path.relpath(out, folder), img.size, os.path.getsize(out) / 1024, False))
    return made


with ThreadPoolExecutor(8) as pool:
    rows = [r for made in pool.map(pack, paths) for r in made]
for name, _, kb, empty in rows:
    print(f"{name:44s}{kb:8.0f} KB{'   EMPTY' if empty else ''}")
names = {r[0][:-5] for r in rows}
wanted = {"base_day", "base_night", "base_day_closed", "base_night_closed", *(f"light_{k}" for k in points["lamps"]), *(f"zone_{k}" for g in ("rooms", "stations", "alarm") for k in points[g]),
          *(f"{s}/{p}" for s in storeys for p in ("day", "night"))}
off = sorted(k for g in ("rooms", "stations", "alarm", "lamps", "things") for k, p in points[g].items() if not (0 <= p["x"] <= 1 and 0 <= p["y"] <= 1))
sizes = sorted({r[1] for r in rows})
print(f"{len(rows)} pictures, {sum(r[2] for r in rows) / 1024:.1f} MB, sizes {sizes}; not drawn yet: {sorted(wanted - names) or 'none'}; points off the picture: {off or 'none'}")
if len(sizes) != 1:
    sys.exit("the pictures are not all of one size, so they will not lie on each other")


def aligned():
    """Each base picture against the one packed before; True when all lie on them. A new one becomes the one to compare with only when it lies on the old."""
    last, ok = os.path.join(folder, ".last"), True
    for name in sorted(n for n in names if n.startswith("base_") or n.split("/")[0] in storeys and n.split("/")[-1] in ("day", "night")):
        new, old = os.path.join(folder, name + ".webp"), os.path.join(last, name + ".webp")
        if os.path.exists(old):
            if Image.open(old).size != Image.open(new).size:
                print(f"align {name}: the earlier picture is {Image.open(old).size}, this one {Image.open(new).size}; the camera must not change")
                ok = False
                continue
            if not align.check(old, new, lambda s: print("align", s.replace(folder + os.sep, ""))):
                ok = False
                continue
        os.makedirs(os.path.dirname(old), exist_ok=True)
        shutil.copyfile(new, old)
    return ok


lies = aligned()


def weather():
    """Each weather picture at the fineness weather.py gave it; then the manifest, with only what is there."""
    where = os.path.join(folder, "weather")
    file = os.path.join(where, "manifest.json")
    if not os.path.exists(file):
        return
    about = json.load(open(file))

    def one(job):
        look, name, quality = job
        src, out = (os.path.join(where, look, name + e) for e in (".png", ".webp"))
        if os.path.exists(src):
            Image.open(src).convert("RGB").save(out, **(dict(lossless=True, quality=70) if quality == 100 else dict(quality=quality)), method=4)
            os.remove(src)
        return look, name, os.path.getsize(out) / 1024 if os.path.exists(out) else None
    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(one, [(v, n, q) for v, d in about["views"].items() for n, q in d.get("quality", {}).items()]))
    there = {(v, n) for v, n, kb in done if kb}
    for v, d in about["views"].items():
        for k in ("quality", "white"):
            d[k] = {n: x for n, x in d.get(k, {}).items() if (v, n) in there}
    with open(file, "w") as f:
        json.dump(about, f, indent=1)
    kb = {(v, n): s for v, n, s in done if s}
    for v in about["views"]:
        suns = sorted(s for (w, n), s in kb.items() if w == v and n.startswith("sun_"))
        rest = sum(s for (w, n), s in kb.items() if w == v and n in ("sky", "glow", "maps", "ground", "mirror"))
        print(f"weather {v}: {len(suns)} suns; by day a phone loads about {rest + 2 * (suns[len(suns) // 2] if suns else 0):.0f} KB for it")
    print(f"weather: {len(kb)} pictures, {sum(kb.values()) / 1024:.1f} MB; missing: {sorted(f'{v}/{n}' for v, n, s in done if not s) or 'none'}")


weather()
if not lies:
    sys.exit("some base pictures moved against the ones packed before (above); the earlier ones are kept in .last/")
