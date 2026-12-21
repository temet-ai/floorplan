"""Starts a folder for a house of your own: home.toml with the sections each step fills in, a build script to grow, the page for the drawing's readings, and the garden's start.

    python3 tools/new_house.py NAME [--pdfs FOLDER] [--title "The house's name"]

Makes homes/NAME/. Git leaves homes/ out, so the house stays on this machine; `git init` inside it to keep its own history. Never writes over a file that is there.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HOME_TOML = '''# {title}. Every tool reads this file; tools/home.py says how. Paths count from this folder. Each section says which step of the guide fills it in.

[home]                         # step 4
name = "{title}"
build = "build.py"
model = "build/model.blend"
pictures = "build/pictures"
garden = "garden"

[plans]                        # step 5: where the architect's PDFs are, and the catalog made from them
folder = "plans"
pdfs = "{pdfs}"
# wall_pen = 0.8               # the narrowest pen walls are drawn with; drawing.py lines shows the pens. With it, the plan check also finds walls the model left out

# [plans.sheets.ground-floor]  # step 5: where a panel's top left corner lies in the model, in metres, and the sheet's scale
# corner = [0.0, 0.0]
# scale = 50

# [[plans.check]]              # step 7: cut the model at these heights and hold it against these panels
# name = "ground floor"
# heights = [1.5]
# panels = ["ground-floor"]
# area = [-0.5, 12.0, -0.5, 8.0]    # x from, x to, y from, y to, in metres

[place]                        # step 4: for the sun and the wind. The pin on a map, and the site plan's north arrow
latitude = 0.0
longitude = 0.0
north = 0                      # degrees that north lies anticlockwise from up the sheet (+y in the model)

# [view]                       # step 8: printed by `cutaway.py ... frame`. Put it in once and never change it

# [cut]                        # step 8: what comes off, so the rooms show
# height = 2.20
# through = ["Walls", "Openings", "Fittings", "Floors"]
# off = ["Roofs"]

# [[storey]]                   # step 8: a room over other rooms, lifted off to see what is under it
# name = "loft"
# says = "Loft"
# box = [0.0, 3.8, 0.0, 7.2]
# floor = 2.75
# cut = 4.00

# [lamps.kitchen]              # step 8: a zone of lamps, by the names of their objects in the model
# name = "Kitchen lamps"
# of = ["Lamp_Kitchen_1", "Lamp_Kitchen_2"]
# stronger = 2

# [rooms.kitchen]              # step 8: oblongs in metres inside the walls, [x from, x to, y from, y to]
# name = "Kitchen"
# boxes = [[0.25, 6.20, 0.25, 3.30]]

# [alarm.z1]                   # step 8: an alarm zone: a whole room, or oblongs outside for a beam
# name = "Zone 1 Kitchen"
# room = "kitchen"

# [things.gate]                # step 8 or 9: something to press: an object in the model, or a place in metres
# name = "Gate"
# object = "Gate"

# [marks.camera_front]         # guide/add-more.md: what the marking page asks you to point out
# name = "Front camera"
# kind = "aim"                 # a point and where it looks; "area" for an outline; leave out for a point

# [home_assistant]             # step 9: which entity belongs to what. example/home.toml has every section
# url_path = "house-map"
# title = "House"
# base = "/local/house/"
# host = "the name ssh knows your Home Assistant by"
# www = "/config/www/house"
'''

BUILD = '''"""Builds {title} from reading.md and saves it.

    blender -b --factory-startup --python-exit-code 1 -P tools/model/save.py -- {home}

save.py runs build() and keeps whatever was moved by hand in the saved file. Write every position in the sheet's own millimetres, so each number can be found in reading.md and on the sheet.
example/build.py is a whole house built this way.
"""
import parts                                                          # tools/model, put on the path by tools/model/save.py

p = parts.Plan(origin=(0.0, 0.0))                                     # the model's x and y, in metres, of the sheet point the millimetres count from


def build():
    parts.fresh("House")                                              # an empty scene called House, which the picture tools look for
    # p.wall("Wall_Street", (0, 0, 10800, 250), z0=-.3, z1=2.75, holes=[(1200, 2700, 1.2, 2.4)])
'''

READING = '''# What the drawings say

Read from the PDFs with `tools/plans/drawing.py` before anything is built. Sheet millimetres: X right, Y down, from the point named in build.py. One line per fact, with its sheet,
and how it is known: drawn, written, seen in the video (with the time), the owner's word (with the date), or a guess.
example/reading.md is the form.

| What | Value | Sheet | Known from |
|---|---|---|---|
'''

STATE = """# {title}: where it stands

Read this when you start; before you stop, write what is done, what is next, the open questions and the owner's decisions with their dates.

## Done

## Next

## Open questions

## The owner's decisions
"""

GARDEN = '''{
 "stations": [],
 "areas": []
}
'''


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    name = re.sub(r"[^a-z0-9]+", "-", args[0].lower()).strip("-")
    flag = lambda f, d: args[args.index(f) + 1] if f in args else d  # noqa: E731
    title, pdfs = flag("--title", args[0]), flag("--pdfs", "plans")
    folder = os.path.join(ROOT, "homes", name)
    home = os.path.relpath(os.path.join(folder, "home.toml"), ROOT)
    files = {"home.toml": HOME_TOML.format(title=title, pdfs=pdfs), "build.py": BUILD.format(title=title, home=home), "reading.md": READING, "state.md": STATE.format(title=title),
             "garden/areas.json": GARDEN, "plans/.keep": ""}
    for rel, text in files.items():
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            print(f"kept     {os.path.relpath(path, ROOT)}")
            continue
        with open(path, "w") as f:
            f.write(text)
        print(f"made     {os.path.relpath(path, ROOT)}")
    print(f"\nNext: put the architect's PDFs in {os.path.relpath(os.path.join(folder, pdfs), ROOT) if pdfs == 'plans' else pdfs}, fill in [place], "
          f"then guide/05-drawings.md with HOME.toml = {home}")


if __name__ == "__main__":
    main()
