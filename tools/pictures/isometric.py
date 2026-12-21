"""What every picture of a house for a dashboard needs: one camera that never moves, daylight, dusk, darkness, linear pictures, and the colours Blender would show.

Used by cutaway.py inside Blender. Nothing here knows any house.
"""
import math
import os

import bmesh
import bpy
import bpy_extras
import mathutils
import numpy as np

V = mathutils.Vector

# Dusk is light enough to find every room with all the lamps off: the night picture is a map first
DAY = dict(colour=(.78, .87, 1.0), strength=.95, sun_way=(.15, .75, .95), sun_colour=(1, .93, .82), sun=3.4, soft=6)
DUSK = dict(colour=(.34, .47, .80), strength=.36, sun_way=(-.35, .75, .8), sun_colour=(.62, .75, 1.0), sun=.55, soft=9)
DARK = dict(colour=(0, 0, 0), strength=0, sun_way=(0, 0, 1), sun_colour=(1, 1, 1), sun=0, soft=1)
LID_DAY, LID_DUSK, LID_DARK = (.80, .81, .83), (.085, .105, .150), (0, 0, 0)      # the cut tops of the walls, in each light
BRIGHT_DAY, BRIGHT_DUSK = .42, 1.5                                                 # stops


# ---------------------------------------------------------------- cutting
def extent(obj):
    ps = [obj.matrix_world @ V(b) for b in obj.bound_box]
    return [(min(p[i] for p in ps), max(p[i] for p in ps)) for i in range(3)]


def drawn(name, colour):
    """A flat colour that only the camera sees. The cut tops of walls have it: in an ordinary material they would light the rooms."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out, glow, path, mix, black = (nodes.new("ShaderNode" + n) for n in ("OutputMaterial", "Emission", "LightPath", "MixShader", "BsdfDiffuse"))
    black.inputs["Color"].default_value = (.5, .5, .5, 1)
    glow.inputs["Color"].default_value = (*colour, 1)
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(black.outputs[0], mix.inputs[1])
    links.new(glow.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    return mat, glow


def mesh_of(obj, deps):
    """The thing as it stands now, modifiers and open doors and all, in the world's metres."""
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
    world = obj.evaluated_get(deps).matrix_world
    me.transform(world)
    if world.determinant() < 0:
        me.flip_normals()
    return me


def halves(me, axis, at, lid=None):
    """The mesh on either side of a plane, as (below, above), each None when there is nothing. The lower half gets a lid of the drawn colour."""
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    c = co.reshape(-1, 3)[:, axis]
    if not len(c) or c.max() <= at + 1e-4:
        return me, None
    if c.min() >= at - 1e-4:
        return None, me
    where, way, found = V((0, 0, 0)), V((0, 0, 0)), []
    where[axis], way[axis] = at, 1
    for low in (True, False):
        bm = bmesh.new()
        bm.from_mesh(me)
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=where, plane_no=way, clear_outer=low, clear_inner=not low)
        half = bpy.data.meshes.new(me.name + ("_low" if low else "_high"))
        for m in me.materials:
            half.materials.append(m)
        if lid is not None and low:
            rim = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            half.materials.append(lid)
            if rim:
                made = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=rim, normal=way)
                for f in made["geom"]:
                    if isinstance(f, bmesh.types.BMFace):
                        f.material_index, f.smooth = len(half.materials) - 1, False
        bm.to_mesh(half)
        bm.free()
        found.append(half if len(half.polygons) else None)
    return found


# ---------------------------------------------------------------- the camera
class View:
    """The one camera. `where` and `metres` are written in home.toml once and never changed: every picture, mask and point is laid on the others."""

    def __init__(self, scene, v):
        self.scene, self.size = scene, tuple(v.get("size", (2400, 1600)))
        self.turn, self.tilt = math.radians(v.get("turn", 135)), math.radians(v.get("tilt", 54.7356))
        self.cam = None
        if "where" in v:
            self.stand(v["where"], v["metres"])

    def ways(self):
        """Right, up and towards the camera, in the model."""
        m = mathutils.Euler((self.tilt, 0, self.turn)).to_matrix()
        return m @ V((1, 0, 0)), m @ V((0, 1, 0)), m @ V((0, 0, 1))

    def frame(self, points, margin=.04):
        """Where the camera has to stand, and how many metres wide the picture has to be, for all the points to be in it."""
        r, u, back = self.ways()
        a, b = [p.dot(r) for p in points], [p.dot(u) for p in points]
        wide = max((max(a) - min(a)) * (1 + margin), (max(b) - min(b)) * (1 + margin) * self.size[0] / self.size[1])
        return r * (max(a) + min(a)) / 2 + u * (max(b) + min(b)) / 2 + back * 120, wide

    def stand(self, where, metres):
        data = bpy.data.cameras.new("Dashboard")
        data.type, data.ortho_scale, data.sensor_fit, data.clip_start, data.clip_end = "ORTHO", metres, "HORIZONTAL", .1, 600
        self.cam = bpy.data.objects.new("Dashboard", data)
        self.cam.rotation_euler, self.cam.location = (self.tilt, 0, self.turn), where
        self.scene.collection.objects.link(self.cam)
        bpy.context.view_layer.update()                              # a new camera stands in the middle of the world until this

    def at(self, point):
        """Where a point of the house lies in the picture, in parts of its width and height from the top left corner."""
        self.scene.render.resolution_x, self.scene.render.resolution_y = self.size
        x, y, _ = bpy_extras.object_utils.world_to_camera_view(self.scene, self.cam, V(point))
        return x, 1 - y


# ---------------------------------------------------------------- light
def sky(scene, sun_lamp, colour, strength, sun_way, sun_colour, sun, soft):
    tree = scene.world.node_tree
    tree.nodes.clear()
    out, back = tree.nodes.new("ShaderNodeOutputWorld"), tree.nodes.new("ShaderNodeBackground")
    back.inputs["Color"].default_value, back.inputs["Strength"].default_value = (*colour, 1), strength
    tree.links.new(back.outputs[0], out.inputs["Surface"])
    sun_lamp.hide_render = sun <= 0
    sun_lamp.data.energy, sun_lamp.data.color, sun_lamp.data.angle = sun, sun_colour, math.radians(soft)
    sun_lamp.rotation_euler = V(sun_way).to_track_quat("Z", "Y").to_euler()


def engine(scene, samples, cpu=False):
    """Cycles on the graphics card when there is one, unless told not to."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    if not cpu:
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
            except TypeError:                                        # this Blender was built without it
                continue
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                device = "GPU"
                break
    r, c = scene.render, scene.cycles
    r.engine, c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CYCLES", device, samples, True, .02
    c.use_denoising, c.denoiser, c.denoising_input_passes = True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL"
    c.denoising_use_gpu = device == "GPU"                            # on the processor the clean-up took four times as long as the drawing
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces, c.sample_clamp_indirect = 8, 4, 3, 40, 4
    c.caustics_reflective = c.caustics_refractive = False
    r.film_transparent, r.use_persistent_data, r.resolution_percentage = True, False, 100
    r.use_compositing = r.use_sequencer = False
    return device


# ---------------------------------------------------------------- room on the graphics card
class GpuRoom:
    """Waits for room on the graphics card before each drawing, and gives the card up when something else fills it.

    On an 8 GB card a film and the house open in a Blender window together filled it, the driver failed and the machine had to be restarted. So before each
    drawing on the card: while less than `need` MiB is free it waits, and when less than `keep` MiB is free, or it has waited `wait` seconds, it draws on the
    processor instead, and goes back to the card once there is room again. What this Blender holds itself counts as free. Without `nvidia-smi` it does nothing.
    From home.toml `[render] need_mib`, `keep_mib` and `wait_s`."""

    def __init__(self, need=4200, keep=1200, wait=600, poll=15, free=None, sleep=None, say=print):
        import shutil
        import time
        self.need, self.keep, self.wait, self.poll, self.say = need, keep, wait, poll, say
        self.sleep = sleep or time.sleep
        self.free = free or (self._free if shutil.which("nvidia-smi") else None)
        self.gave = False

    @classmethod
    def of(cls, home, **more):
        r = home.get("render", {})
        return cls(r.get("need_mib", 4200), r.get("keep_mib", 1200), r.get("wait_s", 600), **more)

    @staticmethod
    def _free():
        """Free MiB on the first card, with what this process holds on it counted as free; None when nvidia-smi cannot say."""
        import subprocess
        try:
            free = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()[0])
            apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return None
        own = [line.split(",") for line in apps.splitlines()]
        return free + sum(int(f[1]) for f in own if len(f) > 1 and f[0].strip() == str(os.getpid()) and f[1].strip().isdigit())

    def before(self, scene):
        """Call before each drawing. Returns the device it will draw on."""
        if self.free is None or not (scene.cycles.device == "GPU" or self.gave):
            return scene.cycles.device
        waited, free = 0, self.free()
        while free is not None and self.keep <= free < self.need and waited < self.wait:
            if not waited:
                self.say(f"waiting for the graphics card: {free} MiB free, {self.need} needed", flush=True)
            self.sleep(self.poll)
            waited += self.poll
            free = self.free()
        if free is None:
            return scene.cycles.device
        room = free >= self.need
        if room and self.gave:
            self.say(f"back on the graphics card: {free} MiB free", flush=True)
        elif not room and not self.gave:
            self.say(f"drawing on the processor: only {free} MiB free on the graphics card " + (f"(below {self.keep})" if free < self.keep else f"after waiting {waited} s"), flush=True)
        self.gave = not room
        scene.cycles.device = "GPU" if room else "CPU"
        scene.cycles.denoising_use_gpu = room
        return scene.cycles.device


# ---------------------------------------------------------------- pictures
class Pictures:
    def __init__(self, view, out, work, again=False, room=None):
        self.view, self.out, self.work, self.again, self.done, self.room = view, out, work, again, set(), room
        os.makedirs(out, exist_ok=True)
        os.makedirs(work, exist_ok=True)

    def draw(self, name, samples, reuse=False):
        """Draw what is shown now, as linear light, and read it back with its rows from the top down. Drawn once in a run: asked for again, it is only read.
        With `reuse` (or --again for every picture) one drawn in an earlier run is read instead of drawn."""
        scene, file = self.view.scene, os.path.join(self.work, name + ".exr")
        if not (name in self.done or (self.again or reuse) and os.path.exists(file)):
            self.done.add(name)
            r = scene.render
            r.resolution_x, r.resolution_y = self.view.size
            r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "OPEN_EXR", "RGBA", "16"
            r.filepath, scene.camera, scene.cycles.samples = file, self.view.cam, samples
            if self.room:
                self.room.before(scene)
            bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(file, check_existing=False)
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(h, w, 4)[::-1]

    def save(self, name, rgb, alpha=None):
        h, w = rgb.shape[:2]
        file = os.path.join(self.out, name + ".png")
        os.makedirs(os.path.dirname(file), exist_ok=True)
        img = bpy.data.images.new("out", w, h, alpha=True)
        img.colorspace_settings.name, img.alpha_mode = "sRGB", "STRAIGHT"
        full = np.dstack([rgb, np.ones((h, w)) if alpha is None else alpha]).astype(np.float32)[::-1]
        img.pixels.foreach_set(full.ravel())
        img.filepath_raw, img.file_format = file, "PNG"
        img.save()
        bpy.data.images.remove(img)
        print("DRAWN", name, flush=True)


_tone = {}


def seen(rgb, exposure, look="AgX - Medium High Contrast"):
    """Linear light to the colours on the screen, as Blender shows them."""
    import PyOpenColorIO as ocio
    if look not in _tone:
        cfg = ocio.Config.CreateFromFile(os.path.join(bpy.utils.system_resource("DATAFILES", path="colormanagement"), "config.ocio"))
        _tone[look] = cfg.getProcessor(ocio.LookTransform(src="Linear Rec.709", dst="AgX Base sRGB", looks=look)).getDefaultCPUProcessor()
    a = np.ascontiguousarray(rgb * 2 ** exposure, np.float32)
    _tone[look].applyRGB(a)
    return richer(np.clip(a, 0, 1))


def richer(rgb, by=1.16):
    grey = (rgb @ np.array([.2126, .7152, .0722], np.float32))[..., None]
    return np.clip(grey + (rgb - grey) * by, 0, 1)


def straight(a):
    """A picture's colours without its transparency."""
    return a[..., :3] / np.maximum(a[..., 3:4], 1e-4)


def lamp_layer(night, lamp, cover, shown, stronger):
    """The picture of one lamp to lay over the night with `mix-blend-mode: screen`.

    Light adds up, colours on a screen do not. So the lamp is drawn alone in the dark, added to the night while both are still linear, turned into colours together, and then
    the layer is worked out that gives exactly that when it is screened over the night: 1 - (1 - both) / (1 - night)."""
    lamp = np.where(cover > .01, lamp[..., :3] / np.maximum(cover, .01), 0) * stronger
    both = seen(night + lamp, BRIGHT_DUSK)
    return np.clip(1 - (1 - both) / np.maximum(1 - shown, .02), 0, 1) * cover


# ---------------------------------------------------------------- blurs
def disc(radius, h, w):
    """A round spot of light, as a lens out of focus makes it, ready to multiply in frequencies."""
    k = int(math.ceil(radius)) + 1
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    spot = np.clip(radius + .5 - np.hypot(x, y), 0, 1)
    full = np.zeros((h, w), np.float32)
    full[:2 * k + 1, :2 * k + 1] = spot / spot.sum()
    return np.fft.rfft2(np.roll(full, (-k, -k), (0, 1)))


def blurred(a, radius):
    return np.fft.irfft2(np.fft.rfft2(a) * disc(radius, *a.shape), a.shape)


def grown(a, radius):
    """A mask made wider on every side."""
    return np.clip(blurred(a, radius) * math.pi * max(radius, 1) ** 2, 0, 1)


def softness(view, focus, sharp=.115, soft=.36, most=.0042):
    """How blurred each point is, in points, for the look of a photographed model: sharp in a band through two places of the house, softer the further from it."""
    w, h = view.size
    (ax, ay), (bx, by) = [(x * w, y * h) for x, y in (view.at(p) for p in focus)]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    off = np.abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / math.hypot(bx - ax, by - ay) / w
    return (np.clip((off - sharp) / (soft - sharp), 0, 1) ** 1.15 * most * w).astype(np.float32)


def tilt_shift(a, soft):
    """Blur a linear picture by the softness at each point, between a few blurs of fixed size."""
    most = float(soft.max())
    if most < .5:
        return a
    h, w = a.shape[:2]
    pad = int(most) + 8
    waves = [np.fft.rfft2(np.pad(a[..., c], pad)) for c in range(a.shape[2])]
    sizes, out, before = [0] + [most * f for f in (.12, .25, .45, .7, 1.0)], np.zeros_like(a), a
    for low, high in zip(sizes, sizes[1:]):
        spot = disc(high, h + 2 * pad, w + 2 * pad)
        now = np.dstack([np.fft.irfft2(f * spot, (h + 2 * pad, w + 2 * pad))[pad:pad + h, pad:pad + w] for f in waves]).astype(np.float32)
        here, t = ((soft >= low) & (soft <= high))[..., None], np.clip((soft - low) / (high - low), 0, 1)[..., None]
        out, before = np.where(here, before * (1 - t) + now * t, out), now
    return np.maximum(out, 0)
