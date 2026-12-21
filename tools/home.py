"""Reads a house's home.toml. Every tool here starts from that one file, so a new house is a new folder and no new code.

    import home; h = home.load("example/home.toml"); h["view"]["size"]; h.path("build/model.blend")

Paths in home.toml count from the folder it stands in. Positions are the model's metres, unless a name says mm.
"""
import os
import tomllib


class Home(dict):
    """home.toml as a dict, with the folder it came from."""

    def __init__(self, file):
        with open(file, "rb") as f:
            super().__init__(tomllib.load(f))
        self.file, self.folder = os.path.abspath(file), os.path.dirname(os.path.abspath(file))

    def path(self, *parts):
        return os.path.join(self.folder, *(os.path.expanduser(p) for p in parts))

    @property
    def name(self):
        return self["home"]["name"]

    @property
    def model(self):
        return self.path(self["home"].get("model", "build/model.blend"))

    @property
    def pictures(self):
        return self.path(self["home"].get("pictures", "build/pictures"))

    def boxes(self, entry):
        """The oblongs of a room or zone as [x0, x1, y0, y1]. A zone that names a room has that room's."""
        if "room" in entry:
            return self["rooms"][entry["room"]]["boxes"]
        return entry["boxes"]

    def garden(self):
        """The garden map: what the owner saved on the page, else the outlines it starts from, else nothing."""
        import json
        for name in ("garden-map.json", "areas.json"):
            file = self.path(self["home"].get("garden", "garden"), name)
            if os.path.exists(file):
                with open(file) as f:
                    return json.load(f)
        return {"stations": [], "areas": []}


def load(file):
    return Home(file)


def from_args(args):
    """The home.toml named first on a command line, and the rest of the line."""
    if not args or not args[0].endswith(".toml"):
        raise SystemExit("say which house first: the path of its home.toml")
    return Home(args[0]), args[1:]
