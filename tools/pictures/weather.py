"""The light and the maps behind the living picture of the house: the card's weather mixer (tools/home-assistant/house-fx.js) mixes them by the real sun, the weather and the lamps.

    blender -b HOUSE.blend --factory-startup --python-exit-code 1 -P tools/pictures/cutaway.py -- HOME.toml weather [--small] [--again] [--cpu]
    .venv/bin/python tools/pictures/pack.py HOME.toml

Run by cutaway.py, after `all`: each lamp's picture is read from what `lights` drew. Written to the pictures folder's weather/:

    manifest.json           what there is, how bright each picture is at full white, the place, north and the camera
    tone.bin                the colours Blender shows for a linear colour, as a 33 x 33 x 33 table: the same look as base_day and base_night
    <look>/sky              the house under an even white sky: what is left when the sun is behind the clouds
    <look>/sun_<row>_<n>    the sun alone, white, from where it really stands. A row is a time of year (the sun's declination), n counts half hours through the day
    <look>/glow             what always glows: screens and the like
    <look>/lamp_<zone>      each zone of lamps alone
    <look>/detail           the house drawn 2.5 times as fine, as how much lighter or darker each point is than in sky: zoomed in, every light stays sharp
    <look>/maps             red: how far a thing bends in the wind; green: where rain is seen to land; blue: how much darker it gets when wet
    <look>/ground           red: grass; green: the house and garden against the empty background; blue: where water stands
    <look>/mirror           wet ground as a mirror. What it shows lies straight above it in this view: red is how far up, in 255ths of 8 m; green: whether there is anything;
                            blue, for a storey's look: where its patch lies over the open house

<look> is `open` (the roof off), `closed` (the roof on), or a storey's name (that storey lifted off, drawn only round its patch). All pictures but the maps are linear light,
divided by their `white` and raised to 1/2.2.

The sun is drawn apart from the sky so clouds can take away the sun alone, and every half hour for five times of the year, 7 degrees wide, so two neighbouring pictures blend
without a double shadow. Which materials are leaves, bark, paving, roof, grass and soil comes from [weather] materials in home.toml, or MATERIALS below for parts.py's own.
"""
import json
import math
import os

import bpy
import mathutils
import numpy as np

import isometric as iso

V = mathutils.Vector
STEP, SOFT, LID, FINE = 7.5, 7.0, .48, 2.5                           # degrees between two suns; how wide the sun is; how light the cut tops are, as a flat white board; detail's fineness
MATERIALS = {"leaf": ["Mat_Leaf", "Mat_Flower"], "bark": ["Mat_Bark"], "hard": ["Mat_Path", "Mat_Stone"], "roof": ["Mat_Slate"], "grass": ["Mat_Grass"], "earth": ["Mat_Soil"], "cloth": []}


class Set:
    """One house's weather pictures, and the manifest that lists them."""

    def __init__(self, c, masks):
        self.c, self.masks = c, masks
        self.out = os.path.join(c.pics.out, "weather")
        os.makedirs(self.out, exist_ok=True)
        w = c.h.get("weather", {})
        place = c.h.get("place", {})
        self.lat, self.lon, self.north = place.get("latitude", 0.0), place.get("longitude", 0.0), place.get("north", 0.0)
        n = w.get("rows", 5)
        self.rows = [round(-23.4 + 46.8 * i / (n - 1), 2) for i in range(n)] if n > 1 else [0.0]
        self.kinds = {**MATERIALS, **w.get("materials", {})}
        self.samples = c.samples
        self.soft = iso.softness(c.view, c.h["view"]["focus"]) if c.h.get("view", {}).get("focus") else np.zeros(c.view.size[::-1], np.float32)
        self.cover = {}
        r, u, back = c.view.ways()
        rooms = [b for room in c.h.get("rooms", {}).values() if not room.get("outside") for b in room["boxes"]]
        mid = [(min(b[0] for b in rooms) + max(b[1] for b in rooms)) / 2, (min(b[2] for b in rooms) + max(b[3] for b in rooms)) / 2, c.CUT] if rooms else [0, 0, 0]
        self.file = os.path.join(self.out, "manifest.json")
        self.manifest = {"size": list(c.view.size), "rows": [{"declination": d, "hours": self.hours(d)} for d in self.rows], "latitude": self.lat, "longitude": self.lon,
                         "north": self.north, "metres": c.view.cam.data.ortho_scale, "middle": [round(v, 3) for v in mid],
                         "camera": {"right": [round(v, 6) for v in r], "up": [round(v, 6) for v in u], "back": [round(v, 6) for v in back], "where": [round(v, 5) for v in c.view.cam.location]},
                         "storeys": [s["name"] for s in c.STOREYS], "views": {}}
        if os.path.exists(self.file):                                 # a run of one part keeps what the others made
            with open(self.file) as f:
                old = json.load(f)
            self.manifest.update({k: old[k] for k in ("views", "detail") if k in old})

    # ---------------------------------------------------------------- the sun
    def towards(self, declination, hour):
        """Towards the sun in the model's axes, and its height in degrees. `hour` is its hour angle in degrees: 0 at noon, negative before."""
        d, hr, f, t = (math.radians(v) for v in (declination, hour, self.lat, self.north))
        up = math.sin(f) * math.sin(d) + math.cos(f) * math.cos(d) * math.cos(hr)
        north, east = math.cos(f) * math.sin(d) - math.sin(f) * math.cos(d) * math.cos(hr), -math.cos(d) * math.sin(hr)
        return V((-north * math.sin(t) + east * math.cos(t), north * math.cos(t) + east * math.sin(t), up)), math.degrees(math.asin(max(-1, min(1, up))))

    def hours(self, declination):
        return [k * STEP for k in range(-16, 17) if self.towards(declination, k * STEP)[1] > 1.2]

    # ---------------------------------------------------------------- drawing
    def light(self, sky=0.0, way=None, glow=False):
        """White light from all round, or white light from one side. The cut tops are a flat colour, so they are told how much light there is."""
        c = self.c
        iso.sky(c.scene, c.sun, (1, 1, 1), sky, way or (0, 0, 1), (1, 1, 1), 1.0 if way else 0.0, SOFT)
        there = LID * (sky + (max(V(way).normalized().z, 0) / math.pi if way else 0))
        c.glow.inputs["Color"].default_value = (there, there, there, 1)
        c.lamps.switch((), others=glow)

    def only_part(self, look):
        """A storey's look is only ever seen through its patch, so only that part of it is drawn."""
        r, m = self.c.scene.render, self.masks.get(look)
        r.use_border, r.use_crop_to_border = m is not None, False
        if m is not None:
            ys, xs = np.nonzero(m > .02)
            h, w = m.shape
            r.border_min_x, r.border_max_x = max(xs.min() / w - .02, 0), min(xs.max() / w + .02, 1)
            r.border_min_y, r.border_max_y = max(1 - ys.max() / h - .02, 0), min(1 - ys.min() / h + .02, 1)

    def draw(self, name, samples=None, reuse=False):
        return iso.tilt_shift(self.c.pics.draw(name, samples or self.samples, reuse), self.soft)

    def keep(self, look, name, a, white=None, quality=84):
        """Write one picture of light: the colour itself, not darkened where the edge of the garden is half covered."""
        rgb = np.maximum(iso.straight(a), 0)
        full = a[..., 3] > .5
        if white is None:
            white = float(np.percentile(rgb[full].max(1), 99.7)) if full.any() else 1.0
        white = max(white, 1e-5)
        self.write(look, name, np.clip(rgb / white, 0, 1) ** (1 / 2.2), quality)
        self.manifest["views"].setdefault(look, {}).setdefault("white", {})[name] = round(white, 6)

    def write(self, look, name, rgb, quality):
        import OpenImageIO as oiio
        os.makedirs(os.path.join(self.out, look), exist_ok=True)
        at = os.path.join(self.out, look, name + ".png")
        a = (np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8)
        out = oiio.ImageOutput.create(at)
        out.open(at, oiio.ImageSpec(a.shape[1], a.shape[0], 3, "uint8"))
        out.write_image(np.ascontiguousarray(a))
        out.close()
        self.manifest["views"].setdefault(look, {}).setdefault("quality", {})[name] = quality
        print("DRAWN weather", look, name, flush=True)

    def done(self):
        with open(self.file, "w") as f:
            json.dump(self.manifest, f, indent=1)
            f.write("\n")

    # ---------------------------------------------------------------- the layers
    def light_layers(self, look):
        self.c.show(look)
        self.only_part(look)
        self.light(sky=1.0)
        a = self.draw(f"weather_sky_{look}")
        self.cover[look] = a[..., 3]
        self.keep(look, "sky", a, quality=88)
        self.light(glow=True)
        self.keep(look, "glow", self.draw(f"weather_glow_{look}"), quality=70)

    def lamp_layers(self, look):
        """Each zone of lamps as light. What `lights` drew is read again; a zone it did not draw is drawn now, the same way."""
        c = self.c
        for zone, z in c.h.get("lamps", {}).items():
            c.lamps.switch((zone,), others=False)
            c.show(look, lids=True)
            iso.sky(c.scene, c.sun, **iso.DARK)
            c.glow.inputs["Color"].default_value = (0, 0, 0, 1)
            a = self.draw(f"light_{zone}_{look}", reuse=True)
            if (a[..., :3].max(2) > 1e-4).any():
                a[..., :3] *= z.get("stronger", 4)
                self.keep(look, "lamp_" + zone, a, quality=78)

    def sun_layers(self, look):
        c = self.c
        c.show(look)
        self.only_part(look)
        c.scene.render.use_persistent_data = True                    # only the sun moves from here on: the house stays on the graphics card
        for row, d in enumerate(self.rows):
            for n, hr in enumerate(self.hours(d)):
                way, _ = self.towards(d, hr)
                self.light(way=tuple(way))
                self.keep(look, f"sun_{row}_{n}", self.draw(f"weather_sun_{look}_{row}_{n}", max(48, self.samples // 3)), white=1 / math.pi, quality=80)
            self.done()
        c.scene.render.use_border = c.scene.render.use_persistent_data = False

    def detail_layer(self, look):
        """The same even light, drawn finer round the house, as how much lighter or darker each point is than the picture it is laid over."""
        c = self.c
        rooms = [b for room in c.h.get("rooms", {}).values() if not room.get("outside") for b in room["boxes"]]
        if not rooms or look in self.masks:
            return
        ps = [c.view.at((x, y, z)) for b in rooms for x in b[:2] for y in b[2:] for z in (0, c.CUT)]
        x0, y0 = max(min(p[0] for p in ps) - .03, 0), max(min(p[1] for p in ps) - .04, 0)
        x1, y1 = min(max(p[0] for p in ps) + .03, 1), min(max(p[1] for p in ps) + .03, 1)
        c.show(look)
        self.light(sky=1.0)
        (w, h), r = c.view.size, c.scene.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
        size, c.view.size = c.view.size, (round(w * FINE), round(h * FINE))
        try:
            fine = c.pics.draw(f"weather_detail_{look}", self.samples)
        finally:
            c.view.size = size
            r.use_border = r.use_crop_to_border = False
        H_, W_ = fine.shape[:2]
        rough = self.draw(f"weather_sky_{look}")
        ys, xs = (np.arange(H_) + .5) / H_ * (y1 - y0) * h + y0 * h - .5, (np.arange(W_) + .5) / W_ * (x1 - x0) * w + x0 * w - .5

        def enlarged(a):
            """What the browser's own smooth enlarging makes of the rough picture at each fine point."""
            i, j = np.clip(np.floor(ys).astype(int), 0, h - 2), np.clip(np.floor(xs).astype(int), 0, w - 2)
            v, u = (ys - i)[:, None, None].astype(np.float32), (xs - j)[None, :, None].astype(np.float32)
            return (a[i][:, j] * (1 - u) + a[i][:, j + 1] * u) * (1 - v) + (a[i + 1][:, j] * (1 - u) + a[i + 1][:, j + 1] * u) * v
        ratio = (iso.straight(fine) + .004) / (enlarged(iso.straight(rough)) + .004)
        sharp = np.clip(1 - enlarged(self.soft[..., None]) / (1.2 * w / 2400), 0, 1) * (fine[..., 3:4] > .5) * (enlarged(rough[..., 3:4]) > .5)       # what is soft on purpose stays soft
        v, u = np.mgrid[0:H_, 0:W_].astype(np.float32)
        rim = np.clip(np.minimum.reduce([u, v, W_ - 1 - u, H_ - 1 - v]) / 60, 0, 1)[..., None]
        self.write(look, "detail", np.sqrt((1 + (np.clip(ratio, 0, 4) - 1) * sharp * rim) / 4), 80)
        self.manifest["detail"] = [round(v, 4) for v in (x0, y0, x1, y1)]

    def passes(self, name, cam, size):
        """One ray through the middle of every point, for what it hits: (number of the object, number of its material, place, which way the face looks)."""
        import OpenImageIO as oiio
        c = self.c
        at = os.path.join(c.pics.work, name + ".exr")
        if not (c.pics.again and os.path.exists(at)):
            r, cy, layer = c.scene.render, c.scene.cycles, c.scene.view_layers[0]
            kept = cy.use_denoising, cy.pixel_filter_type, r.image_settings.media_type, cy.samples
            layer.use_pass_object_index = layer.use_pass_material_index = layer.use_pass_position = layer.use_pass_normal = True
            cy.samples, cy.use_denoising, cy.pixel_filter_type, cy.use_adaptive_sampling = 1, False, "BOX", False
            r.resolution_x, r.resolution_y = size
            r.image_settings.media_type = "MULTI_LAYER_IMAGE"
            r.image_settings.file_format, r.image_settings.color_depth = "OPEN_EXR_MULTILAYER", "32"
            r.filepath, c.scene.camera = at, cam
            bpy.ops.render.render(write_still=True)
            cy.use_denoising, cy.pixel_filter_type, r.image_settings.media_type, cy.samples = kept
            cy.use_adaptive_sampling = True
            layer.use_pass_object_index = layer.use_pass_material_index = layer.use_pass_position = layer.use_pass_normal = False
        img = oiio.ImageInput.open(at)
        found, n = {}, 0
        while img.seek_subimage(n, 0):
            spec = img.spec()
            a = img.read_image(n, 0, 0, spec.nchannels, "float")
            for i, channel in enumerate(spec.channelnames):
                found[".".join(channel.split(".")[-2:])] = a[..., i]
            n += 1
        img.close()
        pick = lambda *names: next(found[k] for n_ in names for k in found if k.replace(" ", "").lower() == n_.lower())
        return pick("ObjectIndex.X", "IndexOB.X").round().astype(int), pick("MaterialIndex.X", "IndexMA.X").round().astype(int), \
            np.stack([pick("Position." + k) for k in "XYZ"], -1), np.stack([pick("Normal." + k) for k in "XYZ"], -1)

    def map_layers(self, looks):
        """Where the wind bends things, where the rain lands and what it does there, read off the model point by point."""
        c = self.c
        for i, o in enumerate(o for o in c.scene.objects if o.type == "MESH"):
            o.pass_index = i + 1
        materials = list(bpy.data.materials)
        for i, m in enumerate(materials):
            m.pass_index = i + 1
        kind = lambda k: np.array([False] + [m.name.startswith(tuple(self.kinds[k])) if self.kinds[k] else False for m in materials])
        leaf, bark, hard, roof, grass, earth, cloth = (kind(k) for k in ("leaf", "bark", "hard", "roof", "grass", "earth", "cloth"))

        # Straight down on the house with its roof on: the highest thing over every spot. What lies lower than that stays dry
        c.show("closed")
        ground = [iso.extent(o) for o in c.scene.objects if {k.name for k in o.users_collection} & c.GROUND]
        box = (min(e[0][0] for e in ground) - 1, max(e[0][1] for e in ground) + 1, min(e[1][0] for e in ground) - 1, max(e[1][1] for e in ground) + 1)
        fine = min(24, 2400 / (box[1] - box[0]))
        data = bpy.data.cameras.new("Weather_Above")
        data.type, data.ortho_scale, data.sensor_fit, data.clip_end = "ORTHO", box[1] - box[0], "HORIZONTAL", 400
        above = bpy.data.objects.new("Weather_Above", data)
        above.location = ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, 100)
        c.scene.collection.objects.link(above)
        _, _, place, _ = self.passes("weather_above", above, (int((box[1] - box[0]) * fine), int((box[3] - box[2]) * fine)))
        top = widest(place[..., 2], max(1, round(fine / 6)))              # slats and gaps a few centimetres wide keep the ground under them dry
        soil = c.heights(c.GROUND | {"Floors"})
        xs, ys = np.arange(box[0], box[1], .5), np.arange(box[2], box[3], .5)
        low = np.array([[z if (z := soil(float(x), float(y))) is not None else np.nan for x in xs] for y in ys], np.float32)
        low = np.where(np.isnan(low), np.nanmedian(low), low)

        def under(table, p, per):
            j = np.clip(((p[..., 0] - box[0]) * per).astype(int), 0, table.shape[1] - 1)
            i = np.clip(((p[..., 1] - box[2]) * per).astype(int), 0, table.shape[0] - 1)
            return table[i, j]

        for look in looks:
            c.show(look)
            c.scene.render.use_border = False
            w, h = c.view.size
            _, mat, p, n = self.passes(f"weather_maps_{look}", c.view.cam, c.view.size)
            there = mat > 0
            mat = np.clip(mat, 0, len(materials))
            tall = np.clip(p[..., 2] - under(low, p, 2), 0, 12) * there
            # a metre-high shrub bends a little and the top of a tree most
            bend = np.where(leaf[mat], np.clip(tall / 5.5, 0, 1) ** .75 * .9 + .10, 0) + np.where(bark[mat], np.clip((tall - .8) / 5.5, 0, 1) ** 1.4 * .8, 0) + np.where(cloth[mat], .15, 0)
            sky_over = there & (p[..., 2] > under(top[::-1], p, fine) - .30)
            flat = np.clip((n[..., 2] - .55) / .35, 0, 1) * sky_over
            lands = flat * np.select([hard[mat], roof[mat], earth[mat], grass[mat]], [1, .75, .35, .25], .5 * ~leaf[mat])
            soaks = np.select([hard[mat], roof[mat], earth[mat], grass[mat], leaf[mat] | bark[mat]], [1, .55, .9, .35, .30], .35) * sky_over
            soaks = np.where(sky_over & (n[..., 2] < .55) & ~leaf[mat] & ~bark[mat], .18, soaks)       # the walls only a little, at the foot of the rain
            stands = flat * hard[mat] * (n[..., 2] > .97)
            point = w / 2400
            far = mirrored(c.view, p, sky_over & (n[..., 2] > .93) & hard[mat])
            bend = widest(bend, max(1, round(8 * point)))
            bend = np.where(there & ~(leaf[mat] | bark[mat] | grass[mat] | earth[mat]), bend * .15, bend)       # walls and paving beside a tree stand still
            soft = lambda a, r: np.clip(blurred(a, r * point), 0, 1)
            self.write(look, "maps", np.stack([soft(bend, 6), soft(lands, 1.2), soft(soaks, 1.2)], -1), 92)
            cover = self.cover.get(look)
            if cover is None:
                cover = c.pics.draw(f"weather_sky_{look}", self.samples, True)[..., 3]
            self.write(look, "ground", np.stack([soft(grass[mat] * sky_over, 2), np.clip(cover, 0, 1), soft(stands, 1.5)], -1), 100)
            bare = self.masks.get(look, np.zeros_like(far))
            self.write(look, "mirror", np.stack([np.clip(far / 8, 0, 1), soft(far > 0, 1.5), bare], -1), 100)
            print(f"{look}: mirrors {float((far > 0).mean()):.1%}, bends {float((bend > .02).mean()):.1%}, rain lands {float((lands > .02).mean()):.1%}, "
                  f"water stands {float((stands > .02).mean()):.1%}, grass {float(grass[mat].mean()):.1%}", flush=True)
        bpy.data.objects.remove(above)

    def table(self):
        """Every linear colour through Blender's own view transform: the same look as the finished pictures."""
        n = 33
        level = 2.0 ** (np.arange(n) / (n - 1) * 18 - 12) - 2.0 ** -12  # from black to 64 times white, in even steps of brightness
        b, g, r = np.meshgrid(level, level, level, indexing="ij")
        out = iso.seen(np.stack([r, g, b], -1).reshape(1, -1, 3).astype(np.float32), 0)
        with open(os.path.join(self.out, "tone.bin"), "wb") as f:
            f.write((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8).tobytes())


def mirrored(view, p, flat):
    """For every level point of the ground: how many metres along the mirrored line of sight the first thing stands, by walking along it through the picture's own depths."""
    w, h = view.size
    r, u, back = (np.array(v) for v in view.ways())
    into = -back
    goes = into * (1, 1, -1)                                         # the line of sight after the ground has thrown it back: over the picture it goes straight up
    per = w / view.cam.data.ortho_scale
    deep = p @ into
    ys, xs = np.nonzero(flat)
    at, found = deep[ys, xs], np.zeros(len(ys), np.float32)
    for far in np.arange(.12, 8, .08):
        y = np.round(ys - far * (goes @ u) * per).astype(int)
        ok = (y >= 0) & (found == 0)
        there = deep[np.clip(y, 0, h - 1), xs]
        on = at + far * (goes @ into)
        hit = ok & (there < on + .02) & (there > on - .60) & (np.abs(p[np.clip(y, 0, h - 1), xs]).sum(-1) > 0)
        found[hit] = far
    out = np.zeros((h, w), np.float32)
    out[ys, xs] = found
    return out


def blurred(a, r):
    return iso.blurred(a.astype(np.float32), r)


def widest(a, r):
    """Each point takes the largest value within r points of it, so what stands just behind a moving leaf moves with it."""
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r and (dx or dy):
                out = np.maximum(out, np.roll(a, (dy, dx), (0, 1)))
    return out


def run(c, masks, parts_=("light", "maps", "detail", "lamps", "sun")):
    """Everything, look by look. The manifest is written after each part, so a stopped run can go on with --again."""
    s = Set(c, masks)
    looks = ["open", *masks, "closed"]
    s.table()
    for look in looks:
        if "light" in parts_:
            s.light_layers(look)
            s.done()
    if "maps" in parts_:
        s.map_layers(looks)
        s.done()
    for look in looks:
        if "detail" in parts_:
            s.detail_layer(look)
        if "lamps" in parts_:
            s.lamp_layers(look)
        s.done()
        if "sun" in parts_:
            s.sun_layers(look)
    s.done()
