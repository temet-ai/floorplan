"""Run by overlay.py inside background Blender: render a model from the solved cameras. Saves no .blend."""
import json, os, sys
import bpy
from mathutils import Matrix, Vector

job = json.load(open(sys.argv[sys.argv.index('--') + 1])); sol = json.load(open(job['solution'])); S = bpy.context.scene; w, h = sol['image_size']
if job['model']:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    f = job['model']; ext = os.path.splitext(f)[1].lower()
    if ext == '.stl': bpy.ops.wm.stl_import(filepath=f)
    elif ext == '.obj': bpy.ops.wm.obj_import(filepath=f, forward_axis='Y', up_axis='Z')
    elif ext == '.ply': bpy.ops.wm.ply_import(filepath=f)
    elif ext in ('.glb', '.gltf'): bpy.ops.import_scene.gltf(filepath=f)
    else: sys.exit(f'cannot read {ext}')
shown = 0; box = []
for o in S.objects:
    if o.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT'): o.hide_render = True; continue
    if any(o.name.startswith(x) for x in job['hide']) or (job['only'] and not any(o.name.startswith(x) for x in job['only'])): o.hide_render = True
    if not o.hide_render: shown += 1; box += [o.matrix_world @ Vector(c) for c in o.bound_box]; o.color = [((hash(o.name) >> s) % 200 + 40) / 255 for s in (0, 9, 18)] + [1]
if not shown: sys.exit('nothing to draw: check --only and --hide against the object names')
size = max((max(b[i] for b in box) - min(b[i] for b in box)) for i in range(3)); print(f'NOTE: {shown} objects drawn from {os.path.basename(job["model"] or bpy.data.filepath)}')
d = bpy.data.cameras.new('check'); cam = bpy.data.objects.new('check', d); S.collection.objects.link(cam); S.camera = cam; d.sensor_fit = 'HORIZONTAL'; d.sensor_width = 36; d.lens = sol['f'] / w * 36; d.clip_start = size / 5000; d.clip_end = size * 50
r = S.render; own = {'engine': r.engine, 'view': S.view_settings.view_transform, 'look': S.view_settings.look}; r.engine = 'BLENDER_WORKBENCH'; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; r.film_transparent = False; r.use_compositing = r.use_sequencer = False; r.image_settings.file_format = 'PNG'; S.view_settings.view_transform = 'Standard'; S.view_settings.look = 'None'; S.view_settings.exposure = 0; S.view_settings.gamma = 1
sh = S.display.shading; sh.show_cavity = sh.show_shadows = sh.show_object_outline = sh.show_xray = False; mats = [l.name for l in bpy.context.preferences.studio_lights if l.type == 'MATCAP']; facing = next((m for m in mats if 'check_normal' in m), None)
for i in job['ids']:
    c = sol['cameras'][str(i)]; R = c['R']; cam.matrix_world = Matrix.Translation(Vector(c['pos'])) @ Matrix((R[0], [-x for x in R[1]], [-x for x in R[2]])).transposed().to_4x4()
    for kind in ('facing', 'object', 'look'):
        S.display.render_aa = '8' if kind == 'look' else 'OFF'; sh.light = {'facing': 'MATCAP', 'object': 'FLAT', 'look': 'STUDIO'}[kind]; sh.color_type = {'facing': 'SINGLE', 'object': 'OBJECT', 'look': 'OBJECT'}[kind]; sh.single_color = (1, 1, 1)
        if kind == 'facing' and facing: sh.studio_light = facing
        r.filepath = os.path.join(job['out'], f'{kind}_{i:03d}.png'); bpy.ops.render.render(write_still=True)
if job.get('real'):                                                                # the model as it really looks, with its own materials and light
    r.engine = own['engine'] if own['engine'] != 'BLENDER_WORKBENCH' else 'BLENDER_EEVEE'; S.view_settings.view_transform = own['view']; S.view_settings.look = own['look']; S.view_settings.exposure = job['real']
    for o in S.objects:
        if o.type == 'LIGHT': o.hide_render = False
    for i in job['ids']:
        c = sol['cameras'][str(i)]; R = c['R']; cam.matrix_world = Matrix.Translation(Vector(c['pos'])) @ Matrix((R[0], [-x for x in R[1]], [-x for x in R[2]])).transposed().to_4x4()
        r.filepath = os.path.join(job['out'], f'look_{i:03d}.png'); bpy.ops.render.render(write_still=True)
