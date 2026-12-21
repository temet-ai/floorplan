"""Says what this machine has and lacks for each step of the guide, and the one thing to do about each gap. Runs with any Python 3.11 or newer.

    python3 tools/check_setup.py                    # the programs
    python3 tools/check_setup.py HOME.toml          # and the house: its files, its Home Assistant and the ssh to it

Each line is `ok`, `missing` (a step needs it) or `optional` (a step can do without it, or only some houses need it). Ends with an error while anything is missing.
"""
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV = os.path.join(ROOT, ".venv", "bin", "python")
PACKAGES = {"numpy": "numpy", "scipy": "scipy", "PIL": "pillow", "cv2": "opencv-python-headless", "pymupdf": "pymupdf", "shapely": "shapely", "pycolmap": "pycolmap",
            "websocket": "websocket-client", "pytest": "pytest"}
missing = 0


def say(state, what, note=""):
    global missing
    missing += state == "missing"
    print(f"{state:9}{what}" + (f": {note}" if note else ""))


def run(*cmd, timeout=20):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def programs():
    if os.path.exists(VENV):
        code, out = run(VENV, "-c", "import importlib.util as u, json; print(json.dumps([m for m in %r if not u.find_spec(m)]))" % list(PACKAGES))
        gone = json.loads(out) if code == 0 else list(PACKAGES)
        say("missing" if gone else "ok", ".venv" + (f" lacks {', '.join(PACKAGES[m] for m in gone)}" if gone else " with every package in requirements.txt"),
            "uv pip install --python .venv -r requirements.txt" if gone else "")
    else:
        say("missing", ".venv", "every step: uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt")

    code, out = run("blender", "--version") if shutil.which("blender") else (1, "")
    version = re.search(r"Blender (\d+)\.(\d+)", out)
    if version and int(version[1]) >= 5:
        say("ok", f"blender {version[1]}.{version[2]}")
    else:
        say("missing", "blender 5 or newer as `blender` on the PATH" + (f" (found {version[0]})" if version else ""), "steps 2 and 6 to 10: download it from blender.org")

    say("ok" if shutil.which("ffmpeg") else "optional", "ffmpeg", "" if shutil.which("ffmpeg") else "step 7, checking against video: install it with your package manager")
    if shutil.which("docker"):
        code, out = run("docker", "info", "--format", "{{.ServerVersion}}")
        say("ok" if code == 0 else "optional", "docker" + (f" {out}" if code == 0 else " is installed but its daemon does not answer"),
            "" if code == 0 else "step 2's own Home Assistant: start Docker, and let your user run it")
    else:
        say("optional", "docker", "step 2's own Home Assistant: install Docker, or try the example on a Home Assistant you have")

    node = shutil.which("node")
    if node:
        code, out = run("node", "-e", "const r=require('module').createRequire(process.cwd()+'/');let p;try{p=r.resolve(process.env.PLAYWRIGHT_FROM||'playwright')}catch(e){};console.log(p||'')")
        say("ok" if out else "optional", "playwright" + (f" at {os.path.dirname(out)}" if out else ""),
            "" if out else "looking at the dashboard in a browser (step 9) and tests/pages.mjs: npm install && npx playwright install chromium")
    else:
        say("optional", "node", "looking at the dashboard in a browser (step 9) and tests/pages.mjs: install Node.js 18 or newer, then npm install")

    if shutil.which("nvidia-smi"):
        code, out = run("nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader")
        say("ok", f"graphics card: {out} free" if code == 0 else "graphics card: nvidia-smi gave no answer")
    else:
        say("optional", "graphics card", "step 8 draws on the processor with --cpu; the example's pictures then take much longer than 15 minutes")
    say("ok" if shutil.which("magick") else "optional", "ImageMagick", "" if shutil.which("magick") else "only to draw the guide's own pictures again (guide/pictures/*.sh)")

    say("ok" if shutil.which("claude") else "optional", "Claude Code", "" if shutil.which("claude") else "to have an agent take you through the steps: guide/01-set-up.md")
    mcp = shutil.which("blender-mcp")
    say("ok" if mcp else "optional", "blender-mcp, the Blender MCP server", "" if mcp else "for an agent to work in your open Blender: guide/01-set-up.md#the-blender-mcp-server")
    with socket.socket() as s:
        s.settimeout(1)
        listening = s.connect_ex(("127.0.0.1", 9876)) == 0
    say("ok" if listening else "optional", "Blender's MCP add-on" + (" listening on 127.0.0.1:9876" if listening else " is not listening on 127.0.0.1:9876"),
        "" if listening else "only while you want an agent in your open Blender: open Blender with the MCP add-on enabled")


def house(file):
    with open(file, "rb") as f:
        h = tomllib.load(f)
    folder = os.path.dirname(os.path.abspath(file))
    at = lambda p: os.path.join(folder, os.path.expanduser(p))  # noqa: E731
    print(f"\n{h.get('home', {}).get('name', file)}")
    pdfs = at(h.get("plans", {}).get("pdfs", "plans"))
    found = glob.glob(os.path.join(pdfs, "*.pdf")) + glob.glob(os.path.join(pdfs, "*.PDF"))
    say("ok" if found else "missing", f"{len(found)} PDFs in {pdfs}", "" if found else "step 5: put the architect's PDFs there, or point [plans] pdfs at them")
    build = at(h.get("home", {}).get("build", "build.py"))
    say("ok" if os.path.exists(build) else "missing", build, "" if os.path.exists(build) else "step 6: python3 tools/new_house.py makes one to start from")
    for key, step in (("place", "4"), ("view", "8"), ("home_assistant", "10")):
        say("ok" if key in h else "optional", f"[{key}] in home.toml", "" if key in h else f"filled in at step {step}")

    ha = h.get("home_assistant")
    if not ha:
        return
    env = dict(os.environ)
    if os.path.exists(at(".env")):
        for line in open(at(".env")):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                env.setdefault(k, v.strip("\"'"))
    url, token = env.get("FLOORPLAN_HA_URL"), env.get("FLOORPLAN_HA_TOKEN")
    if not (url and token):
        say("missing", "FLOORPLAN_HA_URL and FLOORPLAN_HA_TOKEN", f"step 9: put them in {at('.env')}")
    else:
        try:
            r = urllib.request.urlopen(urllib.request.Request(url.rstrip("/") + "/api/", headers={"Authorization": f"Bearer {token}"}), timeout=10)
            say("ok", f"Home Assistant at {url} answers: {json.load(r).get('message', '')}")
        except urllib.error.HTTPError as e:
            say("missing", f"Home Assistant at {url}", f"it answered {e.code}: make a new long-lived token on your profile page in Home Assistant, under Security")
        except OSError as e:
            say("missing", f"Home Assistant at {url}", f"no answer ({e}): is it running, and is the address right? The example's own: .venv/bin/python example/home-assistant/start.py")
    host = ha.get("host")
    if host:
        code, out = run("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, "ls", ha.get("www", "/config/www").rsplit("/", 1)[0])
        say("ok" if code == 0 else "missing", f"ssh {host}", "" if code == 0 else f"{out.splitlines()[-1] if out else 'no answer'}: guide/09-home-assistant.md#reaching-home-assistant-over-ssh")


programs()
if len(sys.argv) > 1:
    house(sys.argv[1])
sys.exit(1 if missing else 0)
