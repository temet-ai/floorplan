"""Builds a house from its script and saves it, keeping what its owner did by hand.

    blender -b --factory-startup --python-exit-code 1 -P tools/model/save.py -- HOME.toml [OUT.blend]

The house's build.py (named in home.toml) makes everything afresh. From the file saved before, this carries over every loose thing that was moved or turned, every object that
was added, and leaves out every loose thing that was deleted. The text block `Built` in the saved file says what the script made and where it stood, which is how it can tell.
A dated copy of the old file is kept beside it in before/.

With OUT the result goes there instead, and the house's own file is only read.
"""
import importlib.util
import json
import os
import shutil
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import home  # noqa: E402

h, rest = home.from_args(sys.argv[sys.argv.index("--") + 1:])
target = os.path.abspath(rest[0]) if rest else h.model
script = h.path(h["home"].get("build", "build.py"))


def place(obj):
    return [round(v, 5) for v in (*obj.location, *obj.rotation_euler, *obj.scale)]


def loose(obj):
    return bool(obj.get("loose"))


sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model"))     # so a build.py in any folder can `import parts`
spec = importlib.util.spec_from_file_location("house_build", script)
house = importlib.util.module_from_spec(spec)
spec.loader.exec_module(house)
house.build()
bpy.context.view_layer.update()
scene = bpy.context.scene
built = {"names": [o.name for o in scene.objects], "places": {o.name: place(o) for o in scene.objects if loose(o)}}
coming = set(built["names"])

moved, added, gone = [], [], []
if os.path.exists(h.model):
    copy = os.path.join(os.path.dirname(h.model), "before", f"{time.strftime('%Y-%m-%d_%H%M%S')}.blend")
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    shutil.copy2(h.model, copy)                                      # read from the copy: Blender will not write over a file it has read from
    with bpy.data.libraries.load(copy) as (there, here):
        here.texts = [n for n in there.texts if n == "Built"]
        names = list(there.objects)
    old = json.loads(here.texts[0].as_string()) if here.texts else None
    if here.texts:
        bpy.data.texts.remove(here.texts[0])
    if old:
        was = set(old["names"])
        new = [n for n in names if n not in was and n not in coming]
        stood = [n for n in old["places"] if n in names and n in built["places"]]
        with bpy.data.libraries.load(copy) as (there, here):
            here.objects = new + stood
        for name, obj in zip(new + stood, here.objects):
            if name in new:
                mine = bpy.data.collections.get("Added by hand") or bpy.data.collections.new("Added by hand")
                if mine.name not in scene.collection.children:
                    scene.collection.children.link(mine)
                mine.objects.link(obj)
                added.append(name)
                continue
            now = place(obj)
            if max(abs(a - b) for a, b in zip(now, old["places"][name])) > 5e-4:
                fresh = scene.objects[name]
                fresh.location, fresh.rotation_euler, fresh.scale = now[:3], now[3:6], now[6:9]
                moved.append(name)
            bpy.data.objects.remove(obj, do_unlink=True)
        for name in old["places"]:
            if name not in names and name in scene.objects:
                bpy.data.objects.remove(scene.objects[name], do_unlink=True)
                gone.append(name)
    print(f"KEPT moved {moved} | added {added} | deleted {gone}")

text = bpy.data.texts.new("Built")
text.write(json.dumps(built))
text.use_fake_user = True
bpy.data.orphans_purge(do_recursive=True)
os.makedirs(os.path.dirname(target), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=target, compress=True, relative_remap=True)
missing = [i.filepath for i in bpy.data.images if i.source == "FILE" and not os.path.exists(bpy.path.abspath(i.filepath))]
if missing:
    sys.exit("pictures that do not load: " + ", ".join(missing))
print("SAVED", target, len(scene.objects), "objects")
