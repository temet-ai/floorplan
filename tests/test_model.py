"""The example house from plan to checked model, once each. Needs Blender on PATH.

    .venv/bin/python -m pytest tests -q
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blender(script, *args, file=None):
    r = subprocess.run(["blender", "-b", *([file] if file else []), "--factory-startup", "--python-exit-code", "1", "-P", script, "--", *args], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-3000:]
    return r.stdout


def python(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=ROOT)


@pytest.fixture(scope="module")
def house(tmp_path_factory):
    """A copy of the example in its own folder, built."""
    import shutil
    folder = tmp_path_factory.mktemp("cottage") / "example"
    shutil.copytree(os.path.join(ROOT, "example"), folder, ignore=shutil.ignore_patterns("build", "sheets", "panels"))
    assert python("tools/plans/catalog.py", str(folder / "home.toml")).returncode == 0
    blender("tools/model/save.py", str(folder / "home.toml"))
    return folder


def test_every_wall_lies_on_the_plan(house):
    r = python("tools/model/plan_check.py", str(house / "home.toml"))
    assert r.returncode == 0, r.stdout


def test_a_misread_wall_is_named(house, tmp_path):
    """One inner wall 60 mm out, as when its dimension is read off a picture, and one left out."""
    script = tmp_path / "shift.py"
    out = str(tmp_path / "wrong.blend")
    script.write_text(f"import bpy\nbpy.data.objects['Wall_Larder'].location.x += .06\nbpy.data.objects.remove(bpy.data.objects['Wall_Bedroom'])\nbpy.ops.wm.save_as_mainfile(filepath={out!r})\n")
    blender(str(script), file=str(house / "build/model.blend"))
    r = python("tools/model/plan_check.py", str(house / "home.toml"), out)
    assert r.returncode == 1
    assert "Wall_Larder: face at x 9.060" in r.stdout and "the plan is -60 mm from it" in r.stdout
    assert "a wall face at y 3.000, from 6.32 to 10.55, is on the plan and not in the model" in r.stdout


def model_check(file, house):
    return subprocess.run(["blender", "-b", str(file), "--factory-startup", "--python-exit-code", "1", "-P", "tools/model/model_check.py", "--", str(house / "home.toml")], capture_output=True, text=True, cwd=ROOT)


def test_the_example_passes_the_model_check(house):
    r = model_check(house / "build/model.blend", house)
    assert r.returncode == 0 and "nothing to look at" in r.stdout, r.stdout[-3000:] + r.stderr[-1500:]


def test_a_lifted_chair_and_a_door_into_its_wall_are_named(house, tmp_path):
    """A chair half a metre in the air, and the front door made to swing right round into the wall it hangs in."""
    script = tmp_path / "spoil.py"
    out = str(tmp_path / "spoilt.blend")
    script.write_text("import bpy\no = bpy.data.objects\no['Kitchen_Chair_1'].location.z += .5\n"
                      "o['Front_Door'].animation_data.drivers.find('rotation_euler', index=2).driver.expression = 'o * 3.1416'\n"
                      f"bpy.ops.wm.save_as_mainfile(filepath={out!r})\n")
    blender(str(script), file=str(house / "build/model.blend"))
    r = model_check(out, house)
    assert r.returncode == 1, r.stdout[-3000:] + r.stderr[-1500:]
    assert "HANGS    Kitchen_Chair_1: nothing under its foot within 3 cm, the nearest is 0.50 m below" in r.stdout, r.stdout
    assert any(line.startswith("   HITS     Front_Door, open at") and line.endswith(")") and "goes into Wall_Street" in line for line in r.stdout.splitlines()), r.stdout


def test_an_inside_out_wall_is_refused(tmp_path):
    """Given from right to left, a wall is refused by name instead of being quietly put the right way round."""
    script = tmp_path / "backwards.py"
    script.write_text(f"import sys\nsys.path.insert(0, {os.path.join(ROOT, 'tools', 'model')!r})\nimport parts\np = parts.Plan()\n"
                      "p.wall('Wall_Ok', (0, 0, 10800, 250), 0, 2.6)\n"
                      "try:\n    p.wall('Wall_Backwards', (10800, 0, 0, 250), 0, 2.6)\nexcept parts.InsideOut as e:\n    print('REFUSED', e)\n"
                      "try:\n    parts.boxes('Box_Flat', [(0, 1, 0, 1, .5, .5)], 'oak', 'Furniture')\nexcept parts.InsideOut as e:\n    print('REFUSED', e)\n")
    said = blender(str(script))
    assert "REFUSED Wall_Backwards: the rectangle in X (sheet mm) runs from 10800 to 0" in said, said
    assert "REFUSED Box_Flat: block 1 in z runs from 0.5 to 0.5" in said, said


def test_what_the_owner_moved_stays_moved(house, tmp_path):
    """Moved, deleted and added by hand, then built again from the script, twice."""
    script = tmp_path / "by_hand.py"
    script.write_text("import bpy\no = bpy.data.objects['Sofa']\no.location.x += 1.0\no.rotation_euler.z = .5\nbpy.data.objects.remove(bpy.data.objects['Broomstick'])\n"
                      "bpy.ops.mesh.primitive_cube_add(size=.3, location=(3, 3, .15))\nbpy.context.object.name = 'Cauldron'\nbpy.ops.wm.save_mainfile()\n")
    blender(str(script), file=str(house / "build/model.blend"))
    for _ in range(2):
        blender("tools/model/save.py", str(house / "home.toml"))
    look = tmp_path / "look.py"
    look.write_text("import bpy\no = bpy.data.objects\nprint('FOUND', round(o['Sofa'].location.x, 3), round(o['Sofa'].rotation_euler.z, 3), 'Cauldron' in o, 'Broomstick' in o, 'Cauldron.001' in o)\n")
    assert "FOUND 3.3 0.5 True False False" in blender(str(look), file=str(house / "build/model.blend"))
