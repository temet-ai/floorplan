"""Starts a Home Assistant of its own for the example cottage, so the house map can be tried before it goes near a real one. Needs Docker.

    .venv/bin/python example/home-assistant/start.py            # http://localhost:18123, name `granny`, password `headology`
    .venv/bin/python example/home-assistant/start.py stop

Its files are in example/build/home-assistant/. It makes the user, takes a token and writes it to example/.env, which build_map.py reads.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import websocket

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.path.dirname(HERE), "build", "home-assistant")
ENV = os.path.join(os.path.dirname(HERE), ".env")
NAME, PORT = "floorplan-example", 18123
URL = f"http://localhost:{PORT}"


def call(path, data=None, form=False, token=None):
    body = None if data is None else (urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
    headers = {"Content-Type": "application/x-www-form-urlencoded" if form else "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
    return json.load(urllib.request.urlopen(urllib.request.Request(URL + path, body, headers), timeout=20))


subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
if sys.argv[1:] == ["stop"]:
    sys.exit()
subprocess.run(["docker", "run", "--rm", "-v", f"{os.path.dirname(CONFIG)}:/x", "--entrypoint", "rm", "ghcr.io/home-assistant/home-assistant:stable", "-rf", "/x/home-assistant"], capture_output=True)      # what it wrote belongs to root
os.makedirs(os.path.join(CONFIG, "www"), exist_ok=True)
for f in ("configuration.yaml", "template.yaml"):
    shutil.copy2(os.path.join(HERE, f), CONFIG)
shutil.copy2(os.path.join(HERE, "gate.jpg"), os.path.join(CONFIG, "www"))
subprocess.run(["docker", "run", "-d", "--name", NAME, "-p", f"127.0.0.1:{PORT}:8123", "-v", f"{CONFIG}:/config", "-e", "TZ=Australia/Sydney", "ghcr.io/home-assistant/home-assistant:stable"], check=True, stdout=subprocess.DEVNULL)
for _ in range(90):
    try:
        steps = call("/api/onboarding")
        break
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        time.sleep(2)
else:
    sys.exit(f"Home Assistant did not start: docker logs {NAME}")
client = URL + "/"
code = call("/api/onboarding/users", {"client_id": client, "name": "Granny", "username": "granny", "password": "headology", "language": "en"})["auth_code"]
token = call("/auth/token", {"grant_type": "authorization_code", "code": code, "client_id": client}, form=True)["access_token"]
for step in ("core_config", "analytics"):
    call(f"/api/onboarding/{step}", {}, token=token)
call("/api/onboarding/integration", {"client_id": client, "redirect_uri": client}, token=token)
ws = websocket.create_connection(URL.replace("http", "ws") + "/api/websocket")
ws.recv()
ws.send(json.dumps({"type": "auth", "access_token": token}))
ws.recv()
ws.send(json.dumps({"id": 1, "type": "auth/long_lived_access_token", "client_name": "floorplan", "lifespan": 30}))
long = json.loads(ws.recv())["result"]
ws.close()
with open(ENV, "w") as f:
    f.write(f"FLOORPLAN_HA_URL={URL}\nFLOORPLAN_HA_TOKEN={long}\n")
flow = call("/api/config/config_entries/flow", {"handler": "local_file", "show_advanced_options": False}, token=long)      # the camera at the gate shows one picture
call(f"/api/config/config_entries/flow/{flow['flow_id']}", {"file_path": "/config/www/gate.jpg"}, token=long)
for _ in range(30):                                                   # the templates come up a little after the rest
    there = {s["entity_id"] for s in call("/api/states", token=long)}
    if {"light.kitchen", "climate.bedroom"} <= there:
        break
    time.sleep(2)
print(f"{URL}  name granny, password headology, {len(there)} entities")
