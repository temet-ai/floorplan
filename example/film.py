"""Films the example with a made-up phone: a slow walk along the fence and round the corner, at eye height. Stands in for the owner's video, so the footage tools can be tried.

    blender -b example/build/model.blend --factory-startup --python-exit-code 1 -P example/film.py -- OUT_FOLDER

Writes clip.mp4 and truth.json, where the phone really was in each picture. A real clip has no truth.json; tests/test_footage.py uses it to mark points and to see how far off the tools are.
"""
import json
import math
import os
import subprocess
import sys

import bpy
from mathutils import Vector

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(os.path.join(out, "raw"), exist_ok=True)
s = bpy.context.scene
cam = bpy.data.objects.new("Phone", bpy.data.cameras.new("Phone"))
s.collection.objects.link(cam)
cam.data.lens, cam.data.sensor_width = 26, 36                         # a phone's main lens
s.camera = cam
FPS, N, W, H = 12, 216, 1280, 720
path = [(-1.5, 13.0), (2.5, 12.6), (6.5, 12.9), (10.0, 12.2), (12.6, 10.4), (13.6, 8.2)]      # on the lawn, inside the fence
aim = [(3.0, 7.2), (4.4, 7.2), (6.4, 7.2), (8.0, 7.2), (9.8, 7.0), (10.6, 5.4)]


def along(points, t):
    """A smooth way through the points."""
    k = min(int(t * (len(points) - 1)), len(points) - 2)
    u = t * (len(points) - 1) - k
    p = [points[max(0, min(len(points) - 1, k + i))] for i in (-1, 0, 1, 2)]
    return [.5 * (2 * p[1][i] + (p[2][i] - p[0][i]) * u + (2 * p[0][i] - 5 * p[1][i] + 4 * p[2][i] - p[3][i]) * u * u + (3 * p[1][i] - p[0][i] - 3 * p[2][i] + p[3][i]) * u ** 3) for i in (0, 1)]


s.world.node_tree.nodes["Background"].inputs[0].default_value = (.62, .76, 1, 1)
r = s.render
r.engine = "BLENDER_EEVEE"
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
r.image_settings.file_format, r.image_settings.quality = "JPEG", 93
truth = {"fps": FPS, "size": [W, H], "f": cam.data.lens / cam.data.sensor_width * W, "cameras": []}
for i in range(N):
    t = i / (N - 1)
    step = math.sin(i / FPS * 2 * math.pi * 1.7)                      # the bob of a walk
    cam.location = (*along(path, t), 1.55 + .015 * step)
    look = Vector((*along(aim, t), 1.75)) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    cam.rotation_euler.rotate_axis("Z", .012 * math.sin(i / FPS * 2.3))
    bpy.context.view_layer.update()
    truth["cameras"].append([list(row) for row in cam.matrix_world])
    r.filepath = os.path.join(out, "raw", f"{i + 1:04d}.jpg")
    bpy.ops.render.render(write_still=True)
with open(os.path.join(out, "truth.json"), "w") as f:
    json.dump(truth, f)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", os.path.join(out, "raw", "%04d.jpg"), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", os.path.join(out, "clip.mp4")], check=True)
print("FILMED", os.path.join(out, "clip.mp4"))
