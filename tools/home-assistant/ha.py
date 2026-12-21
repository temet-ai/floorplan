"""Talks to Home Assistant: what it has, and putting a dashboard there. The address and the token come from the environment or from a .env beside home.toml:

    FLOORPLAN_HA_URL=http://homeassistant.local:8123
    FLOORPLAN_HA_TOKEN=...                                  a long-lived access token: your profile in Home Assistant, Security
"""
import json
import os
import urllib.error
import urllib.request

import websocket


def settings(h):
    found = dict(os.environ)
    file = h.path(".env")
    if os.path.exists(file):
        for line in open(file):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                found.setdefault(k, v.strip("\"'"))
    url, token = found.get("FLOORPLAN_HA_URL"), found.get("FLOORPLAN_HA_TOKEN")
    if not (url and token):
        raise SystemExit(f"set FLOORPLAN_HA_URL and FLOORPLAN_HA_TOKEN, in the environment or in {file}")
    return url.rstrip("/"), token


def states(h):
    """Every entity Home Assistant has, as {id: state}."""
    url, token = settings(h)
    request = urllib.request.Request(url + "/api/states", headers={"Authorization": f"Bearer {token}"})
    try:
        return {s["entity_id"]: s for s in json.load(urllib.request.urlopen(request, timeout=20))}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Home Assistant at {url} answered {e.code}: is the token right?") from None


class Socket:
    """One conversation over the websocket. ask() sends a message and gives back its result, or stops with what Home Assistant said."""

    def __init__(self, h):
        url, token = settings(h)
        self.ws, self.n = websocket.create_connection(url.replace("http", "ws", 1) + "/api/websocket", timeout=30), 0
        self.ws.recv()
        self.ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(self.ws.recv())["type"] != "auth_ok":
            raise SystemExit("Home Assistant did not take the token")

    def ask(self, kind, fail=True, **more):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "type": kind, **more}))
        while True:
            got = json.loads(self.ws.recv())
            if got.get("id") == self.n and got["type"] == "result":
                if got["success"]:
                    return got["result"]
                if fail:
                    raise SystemExit(f"{kind}: {got['error']['message']}")
                return None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.ws.close()
