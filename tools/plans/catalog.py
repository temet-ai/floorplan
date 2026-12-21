"""Makes a catalog of the architect's drawings: every sheet as a picture, every view on a sheet as its own panel, and a page to browse them.

    .venv/bin/python tools/plans/catalog.py HOME.toml sheets        # 1. every page of every PDF as a picture, with its size
    .venv/bin/python tools/plans/catalog.py HOME.toml               # 2. the panels named in panels.json, and index.html

Between the two, look at the sheets and write panels.json in the plans folder: one entry for each view on a sheet.

    {"name": "ground-floor", "title": "Ground floor, W-01", "group": "floor-plans", "source": "sheets/weatherwax-cottage_p1.png", "box_px": [236, 118, 1535, 1180], "status": "CONSTRUCTION"}

box_px is left, top, width and height in the sheet's picture, which is 150 dpi. A view that a later revision replaces gets "superseded_by": the name of the new one; it is kept and
no longer shown. The panels are for finding and looking. Sizes are read from the PDF with drawing.py, never off a panel.
"""
import html
import json
import os
import re
import sys

import pymupdf
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import home  # noqa: E402

DPI = 150


def slug(name):
    return re.sub(r"[^A-Za-z0-9]+", "-", re.sub(r"\.pdf$", "", name, flags=re.I)).strip("-").lower()


h, rest = home.from_args(sys.argv[1:])
folder = h.path(h["plans"]["folder"])
pdfs = h.path(h["plans"].get("pdfs", h["plans"]["folder"]))

for where, _, files in sorted(os.walk(pdfs)):
    for f in sorted(files):
        if f.lower().endswith(".pdf"):
            doc = pymupdf.open(os.path.join(where, f))
            for n, page in enumerate(doc, 1):
                out = os.path.join(folder, "sheets", f"{slug(f)}_p{n}.png")
                if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(os.path.join(where, f)):
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    page.get_pixmap(dpi=DPI).save(out)
                lines = len(page.get_drawings())
                how = f"{lines} drawn lines" if lines > 50 else "a picture only: no lines to measure, ask for the CAD export"
                print(f"{os.path.relpath(out, folder):60s} {Image.open(out).size}  {how}")
if rest[:1] == ["sheets"]:
    sys.exit()

panels = json.load(open(os.path.join(folder, "panels.json")))
cards = {}
for p in panels:
    x, y, w, hh = p["box_px"]
    out = os.path.join(folder, "panels", p["group"], p["name"] + ".png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.open(os.path.join(folder, p["source"])).crop((x, y, x + w, y + hh)).save(out)
    if not p.get("superseded_by"):
        cards.setdefault(p["group"], []).append(p)
part = "".join(
    f'<section><h2>{html.escape(g.replace("-", " ").capitalize())}</h2><div>' + "".join(
        f'<a href="panels/{g}/{p["name"]}.png"><img loading="lazy" src="panels/{g}/{p["name"]}.png" alt=""><b>{html.escape(p["title"])}</b><code>{p["name"]}</code><span>{html.escape(p.get("status", ""))}</span></a>'
        for p in ps) + "</div></section>" for g, ps in cards.items())
with open(os.path.join(folder, "index.html"), "w") as f:
    f.write(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(h.name)}: drawings</title>
<style>body{{margin:24px;font:15px/1.45 system-ui,sans-serif;color:#1d2429;background:#f3f4f2}}h1{{font-size:24px;margin:0 0 4px}}h2{{font-size:17px;margin:28px 0 10px}}
section div{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}}a{{display:grid;gap:2px;background:#fff;border:1px solid #d9dcd8;border-radius:8px;padding:10px;color:inherit;text-decoration:none}}
a:hover{{border-color:#2b6cb0}}img{{width:100%;height:190px;object-fit:contain}}code{{font-size:13px;color:#2b6cb0}}span{{font-size:13px;color:#5b666d}}</style>
<h1>{html.escape(h.name)}: drawings</h1>{part}</html>""")
print(f"{len(panels)} panels, {sum(map(len, cards.values()))} shown in {os.path.join(folder, 'index.html')}")
