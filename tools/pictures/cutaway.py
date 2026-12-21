"""Pictures of a house for a Home Assistant dashboard: the roof off, every room in its place, and layers of the same size to lay over it.

    blender -b HOUSE.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py -- HOME.toml [frame|base|lights|zones|points|closed|top|all|weather] [--only NAME,NAME] [--small] [--again] [--cpu]
    .venv/bin/python tools/pictures/pack.py HOME.toml

Reads the model and never saves it. Everything about the house comes from home.toml. Written to its pictures folder, all of one size and from one camera:

    base_day, base_night        the house with its roof off, and the same at dusk with every lamp off
    light_<lamps>               each zone of lamps, to lay over the night with `mix-blend-mode: screen`
    zone_<name>                 a mask for each room, sprinkler station and alarm zone, as far as it can be seen
    <storey>/...                for a room over other rooms: day, night, light_ and zone_ of what lies under it, transparent elsewhere, to lay over the base when it is lifted off
    ..._closed                  the same view with the roof on
    points.json                 where everything is, in parts of the picture's width and height from its top left corner
    top.png                     the garden from straight above, for the garden map
    weather/                    with `weather`, after `all`: the light and maps the card mixes by the real sun and weather (weather.py says what is in it; --only light,maps,detail,lamps,sun)

`frame` prints the [view] lines to put in home.toml. Do that once. After that the camera never moves: new pictures are laid over old ones.
`--again` puts the pictures together from what was drawn before. `--small` draws at half the size, into small/. `--cpu` leaves the graphics card alone.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import mathutils
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import home  # noqa: E402
import isometric as iso  # noqa: E402
from isometric import V  # noqa: E402

h, args = home.from_args(sys.argv[sys.argv.index("--") + 1:])
flags = {a for a in args if a.startswith("--")}
only = set(args[args.index("--only") + 1].split(",")) if "--only" in flags else None
what = args[0] if args and not args[0].startswith("--") else "all"
small, again = "--small" in flags, "--again" in flags

scene = bpy.data.scenes[h["home"].get("scene", "House")]
bpy.context.window.scene = scene
cut = h.get("cut", {})
CUT = cut.get("height", 2.2)
STOREYS = h.get("storey", [])
THROUGH, OFF, HANG = set(cut.get("through", ["Walls", "Openings", "Fittings", "Floors"])), set(cut.get("off", ["Roofs"])), set(cut.get("hang", ["Lamps"]))
NEVER, GROUND = tuple(cut.get("never", ())), set(cut.get("ground", ["Ground"]))
GARDEN = set(cut.get("garden", ["Garden"]))
CORD = .75                                                            # how much of a hanging lamp is left when the ceiling is off

# always: seen in every look. lid: cut off, there only for its shadow when lamps burn. One more group for each storey. closed: the whole things, for the house with its roof on
parts = {"always": [], "lid": [], "closed": [], **{s["name"]: [] for s in STOREYS}}


def piece(name, me, where):
    if me is not None and len(me.polygons):
        obj = bpy.data.objects.new(name, me)
        scene.collection.objects.link(obj)
        parts[where].append(obj)


def storey_at(x, y, z):
    for s in STOREYS:
        x0, x1, y0, y1 = s["box"]
        if x0 <= x <= x1 and y0 <= y <= y1 and z >= s["floor"] - .2:
            return s


def take_apart():
    """Sort everything into parts, sawing through what the cut goes through."""
    deps = bpy.context.evaluated_depsgraph_get()
    lid, glow = iso.drawn("Cut", (1, 1, 1))
    for obj in [o for o in scene.objects if o.type == "MESH"]:
        colls, (x, y, z) = {c.name for c in obj.users_collection}, iso.extent(obj.evaluated_get(deps))
        mid = [(a + b) / 2 for a, b in (x, y, z)]
        if obj.name.startswith(NEVER) or obj.hide_render:
            obj.hide_render = True
            continue
        parts["closed"].append(obj)
        if colls & OFF:
            parts["lid"].append(obj)
        elif colls & THROUGH:
            if z[1] <= CUT:
                parts["always"].append(obj)
                continue
            low, rest = iso.halves(iso.mesh_of(obj, deps), 2, CUT, lid)
            piece(obj.name + "|low", low, "always")
            left = [rest]
            for s in STOREYS:                                        # what stands in a storey's box stays up to that storey's own cut
                outer = []
                for inner in left:
                    for axis, at, side in ((0, s["box"][0], 1), (0, s["box"][1], 0), (1, s["box"][2], 1), (1, s["box"][3], 0)):
                        if inner is None:
                            break
                        found = iso.halves(inner, axis, at)
                        inner, off = found[side], found[1 - side]
                        outer.append(off)
                    if inner is not None:
                        inner, top = iso.halves(inner, 2, s["cut"], lid)
                        piece(f"{obj.name}|{s['name']}", inner, s["name"])
                        piece(f"{obj.name}|{s['name']}|top", top, "lid")
                left = [o for o in outer if o is not None]
            for i, me in enumerate(left):
                piece(f"{obj.name}|high{i}", me, "lid")
        else:
            s = storey_at(*mid[:2], z[0])
            if s:
                parts[s["name"]].append(obj)
            elif colls & HANG and z[1] > CUT and z[1] - z[0] > CORD:
                low, high = iso.halves(iso.mesh_of(obj, deps), 2, z[0] + CORD)
                piece(obj.name + "|low", low, "always")
                piece(obj.name + "|high", high, "lid")
            elif z[0] >= CUT and not colls & (GARDEN | GROUND | HANG):
                parts["lid"].append(obj)
            else:
                parts["always"].append(obj)
    return glow


def look(name):
    """What the camera sees in a look, and what is only there for its shadow: open, closed, or under a storey."""
    if name == "closed":
        return parts["closed"], []
    lifted = [parts[s["name"]] for s in STOREYS if s["name"] == name]
    standing = [parts[s["name"]] for s in STOREYS if s["name"] != name]
    return parts["always"] + sum(standing, []), parts["lid"] + sum(lifted, [])


def show(name, lids=False):
    """Put one look before the camera. With `lids`, what was cut off is back in place but out of the camera's sight, so a lamp's light stays in its own room."""
    for group in parts.values():
        for obj in group:
            obj.hide_render, obj.visible_camera = True, True
    sees, hides = look(name)
    for obj in sees:
        obj.hide_render = False
    for obj in hides if lids else ():
        obj.hide_render = obj.visible_camera = False


# ---------------------------------------------------------------- lamps
class Lamps:
    """Every zone of lamps in home.toml, and everything else in the house that glows."""

    def __init__(self):
        self.zones, self.glows, self.own = h.get("lamps", {}), {}, {}
        names = [n for z in self.zones.values() for n in z["of"]]
        self.objects = {n: [o for o in bpy.data.objects if o.name == n or o.name.startswith(n + "_")] for n in names}
        missing = [n for n, found in self.objects.items() if not found]
        if missing:
            sys.exit("lamps in home.toml that are not in the model: " + ", ".join(missing))
        for mat in bpy.data.materials:
            if mat.use_nodes:
                for node in mat.node_tree.nodes:
                    if node.type in ("BSDF_PRINCIPLED", "EMISSION"):
                        s = node.inputs["Emission Strength" if node.type == "BSDF_PRINCIPLED" else "Strength"]
                        if s.default_value > 0 and not mat.name.startswith(("Cut", "Area")):
                            self.glows[mat.name] = s, s.default_value
        self.lights = {o.name: (o, o.data.energy) for o in scene.objects if o.type == "LIGHT" and o.data.type != "SUN"}
        for n, found in self.objects.items():
            self.own[n] = {m.name for o in found if o.type == "MESH" for m in o.data.materials if m} & set(self.glows), {o.name for o in found if o.type == "LIGHT"}
        self.mine = set().union(*(m for m, _ in self.own.values())) if self.own else set()

    def switch(self, zones=(), others=True):
        """Only these zones on. `others`: what glows all the time and belongs to no zone, such as a screen."""
        on = [n for z in zones for n in self.zones[z]["of"]]
        mats, lights = set().union(*(self.own[n][0] for n in on)) if on else set(), set().union(*(self.own[n][1] for n in on)) if on else set()
        for name, (s, was) in self.glows.items():
            s.default_value = was if name in mats or (others and name not in self.mine) else 0
        for name, (o, was) in self.lights.items():
            o.data.energy = was if name in lights else 0
        for o in [o for z in h.get("lamps", {}).values() for o in z.get("circuits", ())]:        # a model whose lamps follow an `on` figure with drivers
            bpy.data.objects[o]["on"] = 1.0 if any(o in self.zones[z].get("circuits", ()) for z in zones) else 0.0
            bpy.data.objects[o].update_tag()


# ---------------------------------------------------------------- areas
def heights(colls, names=()):
    """The height of what lies in these collections, as a function of x and y."""
    trees = []
    for o in scene.objects:
        if o.type == "MESH" and "|" not in o.name and ({c.name for c in o.users_collection} & colls or names and o.name.startswith(tuple(names))):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.transform(o.matrix_world)
            trees.append(mathutils.bvhtree.BVHTree.FromBMesh(bm))
            bm.free()

    def at(x, y, top=60):
        hits = [f[0].z for f in (t.ray_cast(V((x, y, top)), V((0, 0, -1)), 200) for t in trees) if f[0]]
        return max(hits) if hits else None
    return at


def own_ground(rings, height):
    """The height of the ground inside an outline: near its edge the height just inside, never that of what lies next to it. Holes are filled from their neighbours."""
    sides = [(a, b) for r in rings for a, b in zip(r, r[1:] + r[:1])]

    def edge(x, y):
        return min(math.hypot(x - a[0] - t * (b[0] - a[0]), y - a[1] - t * (b[1] - a[1])) for a, b in sides
                   for t in [max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1)))])

    def within(x, y):
        return sum((a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for a, b in sides) % 2 == 1
    xs, ys = [p[0] for p in rings[0]], [p[1] for p in rings[0]]
    step = max(.12, min(.4, min(max(xs) - min(xs), max(ys) - min(ys)) / 4))
    known = []
    for i in range(int((max(xs) - min(xs)) / step) + 1):
        for j in range(int((max(ys) - min(ys)) / step) + 1):
            x, y = min(xs) + (i + .5) * step, min(ys) + (j + .5) * step
            if within(x, y) and edge(x, y) > min(.14, step * .4) and (z := height(x, y)) is not None:
                known.append((x, y, z))
    if not known:
        sys.exit(f"nothing to stand on under the outline that starts at {rings[0][0]}: is its ground in one of {sorted(GROUND)}?")

    def at(x, y):
        if within(x, y) and edge(x, y) > .14 and (z := height(x, y)) is not None:
            return z
        return min(known, key=lambda k: (k[0] - x) ** 2 + (k[1] - y) ** 2)[2]
    return at


def flat(boxes, level):
    verts, faces = [], []
    for x0, x1, y0, y1 in boxes:
        n = len(verts)
        verts += [(x0, y0, level), (x1, y0, level), (x1, y1, level), (x0, y1, level)]
        faces.append((n, n + 1, n + 2, n + 3))
    me = bpy.data.meshes.new("flat")
    me.from_pydata(verts, [], faces)
    return me


def draped(areas, height, raised, cell=.5):
    """Outlines in metres laid over the ground. Beds lie `raised` higher, up among the leaves."""
    whole = bmesh.new()
    for rings, bed in areas:
        bm, ground = bmesh.new(), own_ground(rings, height)
        vs = [bm.verts.new((*p, 0)) for r in rings for p in r]
        for t in mathutils.geometry.tessellate_polygon([[V((*p, 0)) for p in r] for r in rings]):
            bm.faces.new([vs[i] for i in t])
        for axis in (0, 1):
            at = [p[axis] for p in rings[0]]
            for i in range(math.ceil(min(at) / cell), math.ceil(max(at) / cell)):
                where, way = V((0, 0, 0)), V((0, 0, 0))
                where[axis], way[axis] = i * cell, 1
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4, plane_co=where, plane_no=way)
        for v in bm.verts:
            v.co.z = ground(v.co.x, v.co.y) + .04 + (raised if bed else 0)
        one = bpy.data.meshes.new("one")
        bm.to_mesh(one)
        bm.free()
        whole.from_mesh(one)
    me = bpy.data.meshes.new("draped")
    whole.to_mesh(me)
    whole.free()
    return me


def square(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def areas():
    """Every room, station and alarm zone: {id: {group, name, object, over, storey, rings}}.

    A room has walls round it: its mask lies at the height of the cut, so it fills the opening one looks into, and nothing in the room hides it. Outside, the mask lies on the
    ground and walls and trees in front of it hide it; a bed's lies among its leaves and plants do not."""
    white, _ = iso.drawn("Area", (1, 1, 1))
    ground, garden, found = heights(GROUND), h.garden(), {}

    def add(key, group, name, me, over, storey=None, rings=(), **more):
        me.materials.append(white)
        obj = bpy.data.objects.new("Area_" + key, me)
        scene.collection.objects.link(obj)
        obj.hide_render = True
        found[key] = dict(group=group, name=name, object=obj, over=over, storey=storey, rings=rings, **more)

    def level_of(room):
        s = next((s for s in STOREYS if s["name"] == room.get("storey")), None)
        return (s["cut"] if s else CUT) + .01

    def lay(key, group, entry, room=None):
        if room or not entry.get("outside"):
            own = room or entry
            boxes, level = own["boxes"], level_of(own)
            add(key, group, entry["name"], flat(boxes, level), True, own.get("storey"), [[(x, y, level) for x, y in square(*b)] for b in boxes])
        else:
            rings = [square(*b) for b in entry["boxes"]]
            tall = [own_ground([r], ground) for r in rings]
            add(key, group, entry["name"], draped([([r], False) for r in rings], ground, 0), False, None, [[(x, y, g(x, y)) for x, y in r] for r, g in zip(rings, tall)])
    for key, room in h.get("rooms", {}).items():
        lay(key, "rooms", room)
    for s in garden["stations"]:
        mine = [a for a in garden["areas"] if a["station"] == s["key"]]
        if mine:
            beds = all(a["kind"] == "bed" for a in mine)
            tall = [(a, own_ground(a["rings"], ground), .35 if a["kind"] == "bed" else 0) for a in mine]
            add(s["key"].lower(), "stations", s["name"], draped([(a["rings"], a["kind"] == "bed") for a in mine], ground, .35), beds, None,
                [[(x, y, g(x, y) + up) for x, y in a["rings"][0]] for a, g, up in tall], drip=beds)
    for key, zone in h.get("alarm", {}).items():
        lay(key, "alarm", zone, h["rooms"][zone["room"]] if "room" in zone else None)
    return found


def middle(obj):
    """The middle of the sheet, or the nearest bit of it: some areas are bent."""
    c = [(p.center.copy(), p.area) for p in obj.data.polygons]
    m = sum((p * a for p, a in c), V((0, 0, 0))) / sum(a for _, a in c)
    return min((p for p, _ in c), key=lambda p: (p - m).length)


# ---------------------------------------------------------------- points
def points(view, made, patches):
    """Everything that can be pressed, at its place in the picture: in the open house and, under `closed`, with the roof on."""
    back, shut = view.ways()[2], []
    deps = bpy.context.evaluated_depsgraph_get()
    for o in parts["closed"]:
        if not {c.name for c in o.users_collection} & GARDEN:
            shut.append(mathutils.bvhtree.BVHTree.FromObject(o, deps) if o.matrix_world.is_identity else _tree(o, deps))

    def put(p, storey=None, true=None):
        u, v = view.at(p)
        where = V(true if true is not None else p)
        a, b = view.at(where)
        hidden = any(t.ray_cast(where + back * .25, back, 80)[0] for t in shut)
        under = next((s["name"] for s in STOREYS if storey is None and s["box"][0] < where.x < s["box"][1] and s["box"][2] < where.y < s["box"][3] and where.z < s["floor"]), None)
        return {"x": round(u, 5), "y": round(v, 5), **({"under": under} if under else {}), **({"storey": storey} if storey else {}), "closed": {"x": round(a, 5), "y": round(b, 5), "inside": hidden}}

    out = {"size": list(view.size), "note": "x and y are parts of the picture's width and height from its top left corner. `storey`: the one it stands in. `under`: the one that has to be lifted off to see it.",
           "rooms": {}, "stations": {}, "alarm": {}, "lamps": {}, "things": {}, "patches": patches}
    for key, a in made.items():
        m = middle(a["object"])
        floor = V((m.x, m.y, 1.0)) if a["group"] == "rooms" and a["over"] and not a["storey"] else m
        out[a["group"]][key] = {"name": a["name"], **put(m, a["storey"], floor), "shapes": [[[round(c, 5) for c in view.at(p)] for p in r] for r in a["rings"]], **({"drip": True} if a.get("drip") else {})}
    for key, z in h.get("lamps", {}).items():
        ps = [bpy.data.objects[n].matrix_world.translation for n in z["of"]]
        mid = sum(ps, V((0, 0, 0))) / len(ps)
        s = storey_at(*mid)
        out["lamps"][key] = {"name": z["name"], **put(mid, s and s["name"])}
    for key, t in h.get("things", {}).items():
        if "object" in t:
            e = iso.extent(bpy.data.objects[t["object"]])
            p = V([sum(v) / 2 for v in e])
        else:
            p = V(t["at"])
        s = storey_at(*p)
        top = s["cut"] if s else CUT
        indoors = any(b[0] < p.x < b[1] and b[2] < p.y < b[3] for r in h.get("rooms", {}).values() if not r.get("outside") for b in r["boxes"])
        shown = V((p.x, p.y, min(p.z, top))) if indoors else p       # a thing on a wall that was cut away is shown at the top of what is left of it
        out["things"][key] = {"name": t["name"], **put(shown, s and s["name"], p)}
    us = [r[k] for r in out["rooms"].values() for k in ("x",)]
    vs = [r["y"] for r in out["rooms"].values()]
    out["home"] = [round(sum(us) / len(us), 3), round(sum(vs) / len(vs), 3)] if us else [.5, .5]
    with open(os.path.join(pics.out, "points.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")


def _tree(o, deps):
    ev = o.evaluated_get(deps)
    me = ev.to_mesh()
    t = mathutils.bvhtree.BVHTree.FromPolygons([ev.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    ev.to_mesh_clear()
    return t


# ---------------------------------------------------------------- the pictures
def light(kind, lid):
    iso.sky(scene, sun, **kind)
    glow.inputs["Color"].default_value = (*lid, 1)


def base(name, samples, soft):
    """One look by day and at dusk. Gives back what the lamps' layers are worked out from."""
    close = "_closed" if name == "closed" else ""
    lamps.switch()
    light(iso.DAY, iso.LID_DAY)
    show(name)
    a = iso.tilt_shift(pics.draw(f"day_{name}", samples), soft)
    day = iso.seen(iso.straight(a), iso.BRIGHT_DAY), a[..., 3]
    light(iso.DUSK, iso.LID_DUSK)
    a = iso.tilt_shift(pics.draw(f"dusk_{name}", samples), soft)
    night, cover = iso.straight(a), a[..., 3:4]
    dusk = iso.seen(night, iso.BRIGHT_DUSK)
    if name in masks:
        pics.save(f"{name}/day", day[0], day[1] * masks[name])
        pics.save(f"{name}/night", dusk, cover[..., 0] * masks[name])
    else:
        pics.save("base_day" + close, *day)
        pics.save("base_night" + close, dusk, cover[..., 0])
    return night, cover, dusk


def lights(name, night, cover, dusk, samples, soft):
    light(iso.DARK, iso.LID_DARK)
    for zone, z in h.get("lamps", {}).items():
        if only and zone not in only:
            continue
        lamps.switch((zone,), others=False)                          # what always glows is in the base already
        show(name, lids=True)
        a = iso.tilt_shift(pics.draw(f"light_{zone}_{name}", samples), soft)
        layer = iso.lamp_layer(night, a, cover, dusk, z.get("stronger", 4))
        if name in masks:
            if (layer.max(2) * masks[name] > .05).sum() > 50:
                pics.save(f"{name}/light_{zone}", layer * masks[name][..., None])
        else:
            pics.save(f"light_{zone}" + ("_closed" if name == "closed" else ""), layer)


def zones(made):
    """Each area in white where it can be seen, for the open house, for what lies under a storey, and for the garden with the roof on."""
    scene.cycles.use_denoising = False
    looks = ["open", *masks, "closed"]
    for key, a in made.items():
        if only and key not in only:
            continue
        whole = None
        for name in looks:
            if name == "closed" and not (a["group"] == "stations" or (a["group"] == "alarm" and not a["over"])):
                continue
            if name in masks and a["storey"]:
                continue
            show(name)
            sees = look(name)[0]
            front = {o for s in STOREYS if s["name"] != name and s["name"] != a["storey"] for o in parts[s["name"]]} if name != "closed" else set()
            for o in sees:
                colls = {c.name for c in o.users_collection}
                o.is_holdout = True                                  # it hides the mask and is not seen itself
                if a["group"] == "stations" and a["over"]:
                    o.hide_render = bool(colls & (GARDEN | GROUND))
                elif a["over"]:
                    o.hide_render = o not in front                   # a room's colour lies over all that is in it, but a room over it stands in front
                else:
                    o.hide_render = bool(colls & GROUND)
            a["object"].hide_render = False
            seen_ = np.clip(pics.draw(f"zone_{key}_{name}", 24)[..., 3], 0, 1)
            a["object"].hide_render = True
            for o in sees:
                o.is_holdout = False
            white = np.ones((*seen_.shape, 3), np.float32)
            if name == "open":
                whole = seen_
            if name in masks:                                        # whole, and only when more or less of it is seen than in the open house
                if (np.abs(seen_ - whole) > .5).sum() > 60:
                    pics.save(f"{name}/zone_{key}", white, seen_ * .6)
            else:
                pics.save(f"zone_{key}" + ("_closed" if name == "closed" else ""), white, seen_ * .6)
    scene.cycles.use_denoising = True


def lifted(samples):
    """For each storey, the part of the picture that changes when it is lifted off: where it stood, and where its shadow lay. Its patch is laid exactly there."""
    found, boxes, (w, hh) = {}, {}, view.size

    def drawn(kind, lid, name):
        light(kind, lid)
        show(name)
        return pics.draw(f"{'day' if kind is iso.DAY else 'dusk'}_{name}", samples)
    if STOREYS:
        lamps.switch()
    for s in STOREYS:
        m = np.zeros((hh, w), np.float32)
        for kind, lid, bright in ((iso.DAY, iso.LID_DAY, iso.BRIGHT_DAY), (iso.DUSK, iso.LID_DUSK, iso.BRIGHT_DUSK)):
            a, b = (drawn(kind, lid, name) for name in ("open", s["name"]))
            m = np.maximum(m, np.abs(iso.seen(a[..., :3], bright) - iso.seen(b[..., :3], bright)).max(2))
        m = iso.blurred((m > .035).astype(np.float32), 3 * w / 2400)                        # single points that differ by chance go
        m = iso.grown((m > .5).astype(np.float32), max(2, 6 * w / 2400))
        m = np.clip(iso.blurred((m > .5).astype(np.float32), max(1.5, 4 * w / 2400)), 0, 1)
        found[s["name"]] = m
        ps = [view.at((x, y, z)) for x in s["box"][:2] for y in s["box"][2:] for z in (0, s["cut"])]
        boxes[s["name"]] = {"name": s.get("says", s["name"]), "box": [round(f(p[i] for p in ps), 4) for f in (min, max) for i in (0, 1)]}
    return found, boxes


def top(samples):
    """The garden from straight above, with the trees and roofs where they are, and the frame it shows in metres."""
    g = [iso.extent(o) for o in scene.objects if {c.name for c in o.users_collection} & GROUND]
    x0, x1, y0, y1 = min(e[0][0] for e in g) - .5, max(e[0][1] for e in g) + .5, min(e[1][0] for e in g) - .5, max(e[1][1] for e in g) + .5
    per = min(54, 3200 / (x1 - x0))
    down = iso.View(scene, {"turn": 0, "tilt": 0, "size": [round((x1 - x0) * per), round((y1 - y0) * per)], "where": [(x0 + x1) / 2, (y0 + y1) / 2, 60], "metres": x1 - x0})
    lamps.switch()
    light(dict(iso.DAY, sun_way=(.25, .55, 1.5), sun=2.8), iso.LID_DAY)
    show("closed")
    folder = h.path(h["home"].get("garden", "garden"))
    p = iso.Pictures(down, folder, pics.work, room=pics.room)
    a = p.draw("top", samples)
    p.save("top", iso.seen(iso.straight(a), iso.BRIGHT_DAY), a[..., 3])
    with open(os.path.join(folder, "top.json"), "w") as f:
        json.dump({"left": round(x0, 3), "right": round(x1, 3), "low": round(y0, 3), "high": round(y1, 3)}, f)


sun = next((o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"), None)
if sun is None:
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    scene.collection.objects.link(sun)
if scene.world is None:
    scene.world = bpy.data.worlds.new("World")
scene.world.use_nodes = True
v = dict(h.get("view", {}))
if small:
    v["size"] = [n // 2 for n in v.get("size", (2400, 1600))]
view = iso.View(scene, v)
if what == "frame":
    ps = [V((a, b, c)) for o in scene.objects if o.type == "MESH" and not o.name.startswith(NEVER or ("\0",)) for e in [iso.extent(o)] for a in e[0] for b in e[1] for c in e[2]]
    where, metres = view.frame(ps)
    print(f"\n[view]\nturn = {math.degrees(view.turn):g}\ntilt = {math.degrees(view.tilt):g}\nsize = {list(view.size)}\nwhere = {[round(c, 4) for c in where]}\nmetres = {round(metres, 4)}\n")
    sys.exit(0)
if view.cam is None:
    sys.exit("home.toml has no [view] where and metres: run this with `frame` and put in what it prints")
pics = iso.Pictures(view, os.path.join(h.pictures, "small") if small else h.pictures, os.path.join(h.pictures, "work", "small" if small else "full"), again, iso.GpuRoom.of(h))
samples = h.get("view", {}).get("samples", 48 if small else 160)
bpy.context.view_layer.update()
lamps = Lamps()
glow = take_apart()
print("DEVICE", iso.engine(scene, samples, "--cpu" in flags), {k: len(g) for k, g in parts.items()})
everything = what == "all"
if what == "top":
    masks = {}
    top(samples)
elif what == "weather":
    import types
    import weather
    pics.again = True
    masks, patches = lifted(samples)
    pics.again = again
    weather.run(types.SimpleNamespace(**globals()), masks, tuple(only) if only else ("light", "maps", "detail", "lamps", "sun"))
else:
    if what in ("zones", "points"):
        pics.again = True                                              # the day and dusk pictures are only needed for the storeys' patches
    masks, patches = lifted(samples)
    pics.again = again
    soft = iso.softness(view, h["view"]["focus"]) if h.get("view", {}).get("focus") else np.zeros((view.size[1], view.size[0]), np.float32)
    none = np.zeros_like(soft)
    if everything or what in ("base", "lights"):
        for name in ("open", *masks):
            found = base(name, samples, soft)
            if everything or what == "lights":
                lights(name, *found, samples, soft)
    if everything or what == "closed":
        found = base("closed", samples, soft)
        lights("closed", *found, samples, soft)
    if everything or what in ("zones", "points"):
        made = areas()
        points(view, made, patches)
        if what != "points":
            zones(made)
print("CUTAWAY DONE")
