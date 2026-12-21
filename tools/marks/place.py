"""Where in the model each mark lies: looks from the dashboard's camera through every mark, and says which thing it meets first and where, as lines for home.toml.

    blender -b HOUSE.blend --factory-startup --python-exit-code 1 -P tools/marks/place.py -- HOME.toml

A hand-set mark is off by a hand's width or more. So read what is printed as `near`, and give a thing the object it plainly is (object = "...") before a bare place (at = [...]).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "pictures"), os.path.dirname(HERE)]
import bpy  # noqa: E402
import home  # noqa: E402
import isometric as iso  # noqa: E402
import mathutils  # noqa: E402

h, _ = home.from_args(sys.argv[sys.argv.index("--") + 1:])
scene = bpy.data.scenes[h["home"].get("scene", "House")]
view = iso.View(scene, h["view"])
with open(h.path("marks.json")) as f:
    marks = json.load(f)
cut, deps, trees = h.get("cut", {}), bpy.context.evaluated_depsgraph_get(), []
top, off = cut.get("height", 2.2), set(cut.get("off", ["Roofs"]))
for o in scene.objects:
    if o.type == "MESH" and not {c.name for c in o.users_collection} & off:
        me = iso.mesh_of(o, deps)
        mid = iso.extent(o)
        storey = next((s for s in h.get("storey", []) if s["box"][0] <= sum(mid[0]) / 2 <= s["box"][1] and s["box"][2] <= sum(mid[1]) / 2 <= s["box"][3]), None)
        low, _ = iso.halves(me, 2, storey["cut"] if storey else top)
        if low:
            trees.append((o.name, mathutils.bvhtree.BVHTree.FromPolygons([v.co for v in low.vertices], [tuple(p.vertices) for p in low.polygons])))
right, up, back = view.ways()
wide, high = h["view"]["metres"], h["view"]["metres"] * view.size[1] / view.size[0]


def met(p):
    eye = iso.V(h["view"]["where"]) + right * (p[0] - .5) * wide + up * (.5 - p[1]) * high
    hits = [(d, name, at) for name, t in trees for at, _, _, d in [t.ray_cast(eye, -back, 400)] if at]
    return min(hits) if hits else None


for key, m in marks.items():
    spots = [("", m["point"])] if m.get("point") else [(f" corner {i + 1}", p) for s in m.get("shapes", []) for i, p in enumerate(s)]
    print(f"\n# {m['name']}" + (f", looks towards {met(m['aim'])[1]}" if m.get("aim") and met(m["aim"]) else ""))
    if m["kind"] != "area":
        print(f"[things.{key}]\nname = {json.dumps(m['name'], ensure_ascii=False)}")
    for label, p in spots:
        hit = met(p)
        print(f"at = {[round(v, 2) for v in hit[2]]}{'':4s}# near {hit[1]}{label}" if hit else f"# {label or 'the mark'} is off the house and its ground")
print()
