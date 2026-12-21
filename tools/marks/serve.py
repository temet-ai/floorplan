"""The marking page: the owner points out on the picture where things are, in the owner's own words, when nobody else can know.

    .venv/bin/python tools/marks/serve.py HOME.toml [PORT]            # then open http://localhost:8766, also from a phone with --lan

What to mark comes from [marks] in home.toml: a point for a thing, an area for a zone, an aim for a camera (where it hangs, then where it looks). More can be added on the page.
Marks are saved to marks.json beside home.toml, in parts of the picture's width and height. place.py turns them into places in the model.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import home  # noqa: E402

h, rest = home.from_args(sys.argv[1:])
SAVED = h.path("marks.json")
PICTURE = next((p for p in (os.path.join(h.pictures, n) for n in ("base_day.webp", "base_day.png")) if os.path.exists(p)), None)


def checked(marks):
    for key, m in marks.items():
        spots = [m[k] for k in ("point", "aim") if m.get(k)] + [p for s in m.get("shapes", []) for p in s]
        if m["kind"] not in ("point", "area", "aim") or not isinstance(m["name"], str) or not all(0 <= v <= 1 for p in spots for v in p):
            raise ValueError(f"a mark that is not whole: {key}")
    return marks


class Handler(BaseHTTPRequestHandler):
    def answer(self, code, body=b"", kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                return self.answer(200, f.read(), "text/html; charset=utf-8")
        if self.path == "/picture":
            with open(PICTURE, "rb") as f:
                return self.answer(200, f.read(), "image/" + PICTURE.rsplit(".", 1)[1])
        if self.path == "/marks":
            saved = {}
            if os.path.exists(SAVED):
                with open(SAVED) as f:
                    saved = json.load(f)
            return self.answer(200, json.dumps({"name": h.name, "ask": h.get("marks", {}), "marks": saved}, ensure_ascii=False).encode())
        self.answer(404)

    def do_PUT(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/marks" or not 0 < size < 2_000_000 or self.headers.get("Content-Type") != "application/json":
            return self.answer(400)
        try:
            data = checked(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError) as e:
            return self.answer(400, json.dumps({"error": str(e)}).encode())
        with open(SAVED + ".new", "w") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(SAVED + ".new", SAVED)
        self.answer(200, b"{}")

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    if not PICTURE:
        sys.exit("draw the pictures first: cutaway.py ... base, then pack.py")
    lan = "--lan" in rest
    port = int(next((a for a in rest if a.isdigit()), 8766))
    print(f"http://localhost:{port}" + (", and on this machine's own address for a phone on the same Wi-Fi: anyone on it can see and change the marks" if lan else ""), flush=True)
    ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", port), Handler).serve_forever()
