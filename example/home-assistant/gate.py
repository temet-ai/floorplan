"""Draws what the camera over the front door sees, for the example's Home Assistant:  blender -b example/build/model.blend --factory-startup -P example/home-assistant/gate.py"""
import os

import bpy
from mathutils import Vector

cam = bpy.data.objects.new("Gate_Camera", bpy.data.cameras.new("Gate_Camera"))
bpy.context.scene.collection.objects.link(cam)
cam.location, cam.data.lens = (5.75, 7.4, 2.3), 20
cam.rotation_euler = (Vector((6.4, 13.5, .2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
s = bpy.context.scene
s.camera, s.render.engine, s.cycles.samples, s.cycles.use_denoising = cam, "CYCLES", 48, True
s.render.resolution_x, s.render.resolution_y = 960, 540
s.world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .72, 1, 1)
s.render.image_settings.file_format, s.render.image_settings.quality = "JPEG", 82
for k in dir(s.render):                                              # no file path, date or scene name written into the picture
    if k.startswith("use_stamp"):
        setattr(s.render, k, False)
s.render.filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.jpg")
bpy.ops.render.render(write_still=True)
