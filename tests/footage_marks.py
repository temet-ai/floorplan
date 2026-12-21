"""Marks for the example's made-up film, as a person would set them: each point of the drawing where it shows in a few frames, within a pixel. One reading is wrong on purpose.

    .venv/bin/python tests/footage_marks.py WORK/truth.json WORK/work/track.json WORK/work/marks.json
"""
import json
import random
import sys

import numpy as np

truth, track, out = (json.load(open(a)) if a.endswith("truth.json") or a.endswith("track.json") else a for a in sys.argv[1:4])
# what reading.md says, in the model's metres. The bedroom window's right side is read as X 9220, not 9100: a figure read off a picture
READ = {
    "front room window, left head": (1.2, 7.2, 2.1), "front room window, left sill": (1.2, 7.2, .9), "front room window, right head": (2.7, 7.2, 2.1),
    "door, left head": (4.6, 7.2, 2.05), "door, right head": (5.6, 7.2, 2.05), "bedroom window, left sill": (7.6, 7.2, .9), "bedroom window, left head": (7.6, 7.2, 2.1),
    "bedroom window, right head (misread)": (9.22, 7.2, 2.1), "corner, top of the wall": (10.8, 7.2, 2.75), "side window, front head": (10.8, 5.8, 2.1),
    "side window, back sill": (10.8, 4.3, .9), "side window, back head": (10.8, 4.3, 2.1),
}
TRUE = dict(READ, **{"bedroom window, right head (misread)": (9.1, 7.2, 2.1)})
k = track["image_size"][0] / truth["size"][0]
f, (W, H) = truth["f"] * k, track["image_size"]
rnd = random.Random(1)
points = {}
for name, p in TRUE.items():
    seen = {}
    for frame, t in sorted(track["frame_is"].items(), key=lambda q: int(q[0])):
        M = np.array(truth["cameras"][min(len(truth["cameras"]) - 1, round(t * truth["fps"]))])
        c = np.linalg.inv(M) @ np.array([*p, 1.0])
        if c[2] > -.5:
            continue
        u, v = W / 2 + f * c[0] / -c[2], H / 2 - f * c[1] / -c[2]
        if 30 < u < W - 30 and 30 < v < H - 30 and frame in track["cameras"]:
            seen[frame] = [round(u + rnd.uniform(-.7, .7), 1), round(v + rnd.uniform(-.7, .7), 1)]
    pick = list(seen)[::max(1, len(seen) // 6)][:6]                   # a few frames from far apart, as one would choose them
    points[name] = {"xyz": list(READ[name]), "from": "reading.md", "obs": {q: seen[q] for q in pick}}
json.dump({"units": "m", "points": points}, open(out, "w"), indent=1)
print(f"{len(points)} points, marked in {sum(len(p['obs']) for p in points.values())} places")
