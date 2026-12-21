"""The footage tools on a made-up film of the example: track the phone, lay the drawing on it, and find the one reading that is wrong. About ten minutes.

    FLOORPLAN_SLOW=1 .venv/bin/python -m pytest tests/test_footage.py -q
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(not os.environ.get("FLOORPLAN_SLOW"), reason="slow: set FLOORPLAN_SLOW=1")


def run(*args):
    r = subprocess.run(args, capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return r.stdout


def test_a_misread_window_is_found(tmp_path):
    model = os.path.join(ROOT, "example/build/model.blend")
    assert os.path.exists(model), "build the example first: tools/model/save.py"
    run("blender", "-b", model, "--factory-startup", "--python-exit-code", "1", "-P", "example/film.py", "--", str(tmp_path))
    said = run(sys.executable, "tools/footage/track.py", str(tmp_path / "clip.mp4"), str(tmp_path / "work"), "--fps", "4")
    placed, of = (int(n) for n in said.split("track.json: ")[1].split(" frames")[0].split(" of "))
    assert placed >= .8 * of
    run(sys.executable, "tests/footage_marks.py", str(tmp_path / "truth.json"), str(tmp_path / "work/track.json"), str(tmp_path / "work/marks.json"))
    said = run(sys.executable, "tools/footage/fit.py", str(tmp_path / "work/track.json"), str(tmp_path / "work/marks.json"), str(tmp_path / "work/solution.json"), "--tol", "0.03")
    checks = [line for line in said.splitlines() if "CHECK" in line and "off by" in line]
    assert len(checks) == 1 and "(misread)" in checks[0]
    assert abs(float(checks[0].split(" x ")[1].split()[0]) + .12) < .03       # off along x, by about what was misread
    agree = int(said.split(" of 12 readings agree")[0].rsplit(" ", 1)[1])
    assert agree >= 8                                                 # the rest are ok or weak: how many a track sees from enough angles varies from run to run
