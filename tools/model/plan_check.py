"""Cuts the model at wall height and holds every wall face against the lines of the architect's PDF.

    .venv/bin/python tools/model/plan_check.py HOME.toml [MODEL.blend]

For each [[plans.check]] in home.toml it prints every wall face with no plan line within 10 mm, and how far off it is; every wall the plan draws that the model has not (when the plans
have a `wall_pen`, the width of pen walls are drawn with); and every wall that stands in a room. A picture of each cut goes to build/plan-check/: plan grey, faces green when they agree
and red when they do not.

Ends with an error when anything is off, so a build can stop on it.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import home  # noqa: E402

TOL, FAR, SHORT = .010, .150, .20                                     # metres: good enough, too far to be the same wall, and too short to be worth a line


def in_blender():
    """Where the walls are at each height, as pieces of line in metres, and which walls stand in which room."""
    import bpy
    from mathutils import Vector, geometry
    from mathutils.bvhtree import BVHTree
    h, (out, *_) = home.from_args(sys.argv[sys.argv.index("--") + 1:])
    coll = set(h["plans"].get("walls", ["Walls"]))
    walls = []
    for o in bpy.data.objects:
        if o.type == "MESH" and {c.name for c in o.users_collection} & coll:
            walls.append((o.name, [o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]))
    cuts = {}
    for check in h["plans"]["check"]:
        rows = []
        for z in check["heights"]:
            z += 1e-4                                                # never just on an edge
            for name, vs, polys in walls:
                for p in polys:
                    if abs(geometry.normal([vs[i] for i in p]).z) > .1:
                        continue
                    hit = [vs[a].lerp(vs[b], (z - vs[a].z) / (vs[b].z - vs[a].z)) for a, b in zip(p, p[1:] + p[:1]) if (vs[a].z - z) * (vs[b].z - z) < 0]
                    if len(hit) == 2:
                        rows.append((name, z, hit[0].x, hit[0].y, hit[1].x, hit[1].y))
        cuts[check["name"]] = rows
    rooms = {}
    for r in h.get("rooms", {}).values():
        if r.get("outside"):
            continue
        s = next((s for s in h.get("storey", []) if s["name"] == r.get("storey")), None)
        z0, z1 = (s["floor"], s["cut"]) if s else (0, h["cut"]["height"])
        for x0, x1, y0, y1 in r["boxes"]:
            box = [Vector((x, y, z)) for x in (x0 + .02, x1 - .02) for y in (y0 + .02, y1 - .02) for z in (z0 + .05, z1 - .05)]
            tree = BVHTree.FromPolygons(box, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
            for name, vs, polys in walls:
                inside = any(all(box[0][k] < v[k] < box[7][k] for k in range(3)) for v in vs)
                if inside or BVHTree.FromPolygons(vs, polys).overlap(tree):
                    rooms.setdefault(r["name"], []).append(name)
    json.dump({"cuts": cuts, "rooms": rooms}, open(out, "w"))


def plan_lines(h, panel):
    """Every straight line of a panel in the model's metres, with the width of its pen."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plans"))
    import drawing
    import pymupdf
    pdf, n, area = drawing.open_panel(h, panel)
    sheet = h["plans"]["sheets"][panel]
    k, (cx, cy) = drawing.PT * sheet["scale"] / 1000, sheet["corner"]
    return [(cx + (a.x - area.x0) * k, cy - (a.y - area.y0) * k, cx + (b.x - area.x0) * k, cy - (b.y - area.y0) * k, w) for a, b, w, _ in drawing.segments(pymupdf.open(pdf)[n], area)]


def main():
    import cv2
    import numpy as np
    h, rest = home.from_args(sys.argv[1:])
    tmp = os.path.join(tempfile.mkdtemp(), "cuts.json")
    run = subprocess.run(["blender", "-b", rest[0] if rest else h.model, "--factory-startup", "--python-exit-code", "1", "-P", os.path.abspath(__file__), "--", h.file, tmp], capture_output=True, text=True)
    if run.returncode:
        sys.exit(run.stdout[-2000:] + run.stderr[-2000:])
    found, folder, wrong = json.load(open(tmp)), h.path("build", "plan-check"), 0
    os.makedirs(folder, exist_ok=True)
    for check in h["plans"]["check"]:
        rows, lines = found["cuts"][check["name"]], [l for p in check["panels"] for l in plan_lines(h, p)]
        x0, x1, y0, y1 = check["area"]
        inside = lambda a: x0 <= min(a[0], a[2]) and max(a[0], a[2]) <= x1 and y0 <= min(a[1], a[3]) and max(a[1], a[3]) <= y1
        solid = {}
        for name, z, *seg in rows:
            solid.setdefault((name, z), []).append(seg)

        def within(x, y, k):
            return sum((p[1] > y) != (p[3] > y) and x < p[0] + (y - p[1]) / (p[3] - p[1]) * (p[2] - p[0]) for p in solid[k]) % 2 == 1

        def joint(name, z, a):
            """Both sides of this bit of face are inside a wall: two walls meet here, and nobody sees it."""
            long = math.hypot(a[2] - a[0], a[3] - a[1])
            nx, ny, mx, my = (a[3] - a[1]) / long * .006, -(a[2] - a[0]) / long * .006, (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
            return all(any(within(mx + s * nx, my + s * ny, k) for k in solid if k[1] == z) for s in (1, -1))
        s = 1800 / max(x1 - x0, y1 - y0)
        img = np.full((int((y1 - y0) * s), int((x1 - x0) * s), 3), 255, np.uint8)
        pt = lambda x, y: (int((x - x0) * s * 16), int((y1 - y) * s * 16))
        for l in lines:
            cv2.line(img, pt(*l[:2]), pt(*l[2:4]), (190, 190, 190), 1, cv2.LINE_AA, 4)
        flat = [[(l[a], *sorted((l[1 - a], l[3 - a])), l[4]) for l in lines if abs(l[a] - l[a + 2]) < .003] for a in (0, 1)]        # 0: up the sheet, 1: across it
        # a wall's face is in pieces between its holes: put together what lies in one line
        faces, off = {}, []
        for name, z, *a in rows:
            if inside(a) and not joint(name, z, a):
                way = 0 if abs(a[0] - a[2]) < .003 else 1 if abs(a[1] - a[3]) < .003 else None
                if way is not None:
                    faces.setdefault((name, way, round(a[way], 3)), []).append(sorted((a[1 - way], a[3 - way])))
        good = total = 0
        mine = [[], []]
        for (name, way, c), spans in sorted(faces.items()):
            joined = []
            for lo, hi in sorted(spans):
                if joined and lo <= joined[-1][1] + .002:
                    joined[-1][1] = max(joined[-1][1], hi)
                else:
                    joined.append([lo, hi])
            for lo, hi in joined:
                mine[way].append((c, lo, hi))
                if hi - lo < SHORT:
                    continue
                total += 1
                near = [l[0] - c for l in flat[way] if min(l[2], hi) - max(l[1], lo) > min(.12, .3 * (hi - lo))]
                d = min(near, key=abs) if near else 9
                ok = abs(d) <= TOL
                good += ok
                if not ok:
                    off.append(f"{name}: face at {'x' if way == 0 else 'y'} {c:.3f}, from {lo:.2f} to {hi:.2f}" + (f": the plan is {d * 1000:+.0f} mm from it" if abs(d) < FAR else ": the plan draws nothing there"))
                a, b = ((c, lo), (c, hi)) if way == 0 else ((lo, c), (hi, c))
                cv2.line(img, pt(*a), pt(*b), (60, 160, 40) if ok else (40, 40, 230), 3, cv2.LINE_AA, 4)
        print(f"== {check['name']}: {good} of {total} wall faces within {TOL * 1000:.0f} mm of a plan line")
        for t in off:
            print("   OFF    ", t)
        pen, lost = h["plans"].get("wall_pen"), []
        if pen:
            for way in (0, 1):
                for c, lo, hi, w in flat[way]:
                    a = (c, lo, c, hi) if way == 0 else (lo, c, hi, c)
                    if w >= pen and hi - lo > .4 and inside(a) and not any(abs(m[0] - c) < FAR and min(m[2], hi) - max(m[1], lo) > .5 * (hi - lo) for m in mine[way]):
                        lost.append(f"a wall face at {'x' if way == 0 else 'y'} {c:.3f}, from {lo:.2f} to {hi:.2f}, is on the plan and not in the model")
        for t in lost:
            print("   MISSING", t)
        wrong += len(off) + len(lost)
        cv2.imwrite(os.path.join(folder, check["name"].replace(" ", "-") + ".png"), img)
    for room, names in found["rooms"].items():
        print(f"   IN THE ROOM {room}: {', '.join(names)}")
        wrong += len(names)
    print(f"{wrong or 'nothing'} to look at; pictures in {folder}")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    in_blender() if "--" in sys.argv else main()
