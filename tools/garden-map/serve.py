"""The garden map: which sprinkler station waters which lawn and bed, drawn and named by the owner on a picture of the garden from above.

    blender -b HOUSE.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py -- HOME.toml top        # the picture, once
    .venv/bin/python tools/garden-map/serve.py HOME.toml [PORT]                                                       # then open http://localhost:8765

Opens with areas.json from the house's garden folder: the stations, and the outlines to start from, in the model's metres. With no outlines yet, draw them on the page. What is changed is
saved to garden-map.json, with the save before it in garden-map.previous.json. Every other tool reads garden-map.json first, so it is the owner's word and nothing writes over it.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import home  # noqa: E402

h, rest = home.from_args(sys.argv[1:])
FOLDER = h.path(h["home"].get("garden", "garden"))
SAVED, BEFORE, START, VIEW = (os.path.join(FOLDER, n) for n in ("garden-map.json", "garden-map.previous.json", "areas.json", "top.json"))
FILES = {"/": (HERE, "index.html", "text/html; charset=utf-8"), "/polygon-clipping.min.js": (HERE, "polygon-clipping.min.js", "text/javascript"), "/top.png": (FOLDER, "top.png", "image/png")}


def read(path):
    with open(path) as f:
        return json.load(f)


def checked(data):
    """Only a whole map is ever written over the last one."""
    stations = {s["key"] for s in data["stations"]}
    if not (stations and data["areas"]):
        raise ValueError("a map without stations or areas")
    for a in data["areas"]:
        if a["kind"] not in ("lawn", "bed") or not (a["station"] is None or a["station"] in stations) or not isinstance(a["name"], str):
            raise ValueError(f"an area that is not whole: {str(a)[:80]}")
        if not a["rings"] or not all(len(r) >= 3 and all(len(p) == 2 and all(isinstance(v, (int, float)) and abs(v) < 5000 for v in p) for p in r) for r in a["rings"]):
            raise ValueError(f"an outline that is not whole: {a['name']}")
    return data


class Handler(BaseHTTPRequestHandler):
    def answer(self, code, body=b"", kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/map":
            data = read(SAVED if os.path.exists(SAVED) else START)
            return self.answer(200, json.dumps({**data, "name": h.name, "view": read(VIEW)}, ensure_ascii=False).encode())      # the frame belongs to the picture, which may have been drawn again since
        if self.path not in FILES:
            return self.answer(404)
        folder, name, kind = FILES[self.path]
        with open(os.path.join(folder, name), "rb") as f:
            self.answer(200, f.read(), kind)

    def do_PUT(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/map" or not 0 < size < 2_000_000 or self.headers.get("Content-Type") != "application/json":
            return self.answer(400)
        try:
            data = checked(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError) as e:
            return self.answer(400, json.dumps({"error": str(e)}).encode())
        for k in ("view", "name"):
            data.pop(k, None)
        with open(SAVED + ".new", "w") as f:
            json.dump(data, f, indent=0, ensure_ascii=False)
        if os.path.exists(SAVED):
            os.replace(SAVED, BEFORE)
        os.replace(SAVED + ".new", SAVED)
        self.answer(200, b"{}")

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    if not os.path.exists(VIEW):
        sys.exit("draw the garden from above first: cutaway.py ... top")
    port = int(rest[0]) if rest else 8765
    print(f"http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
