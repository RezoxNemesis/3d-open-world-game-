"""blender -b --factory-startup --python polish_compare.py -- a.glb b.glb out.png  : side-by-side studio renders"""
import bpy, sys, math, os
from mathutils import Vector
a, b, out = sys.argv[sys.argv.index("--") + 1:][:3]
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1100, 760
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.65, 1)
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.8
for loc, en in (((4, -4, 5), 1500), ((-4, 3, 4), 700)):
    l = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); l.data.energy = en; l.data.size = 4; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
paths = []
for i, g in enumerate((a, b)):
    for o in list(sc.objects):
        if o.type == "MESH" or o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=g)
    ms = [o for o in sc.objects if o.type == "MESH"]
    lo = Vector((min(min((o.matrix_world @ Vector(c)).x for c in o.bound_box) for o in ms), min(min((o.matrix_world @ Vector(c)).y for c in o.bound_box) for o in ms), min(min((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in ms)))
    hi = Vector((max(max((o.matrix_world @ Vector(c)).x for c in o.bound_box) for o in ms), max(max((o.matrix_world @ Vector(c)).y for c in o.bound_box) for o in ms), max(max((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in ms)))
    c = (lo + hi) / 2; r = (hi - lo).length / 2
    cam.location = c + Vector((1.3, -1.0, 0.55)).normalized() * r * 2.6
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 50
    p = out + "_%d.png" % i; sc.render.filepath = p; bpy.ops.render.render(write_still=True); paths.append(p)
ims = [bpy.data.images.load(p) for p in paths]
import numpy as np
arr = [np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4) for im in ims]
both = np.concatenate(arr, 1)
im = bpy.data.images.new("both", both.shape[1], both.shape[0]); im.pixels[:] = both.ravel()
im.filepath_raw = out; im.file_format = "PNG"; im.save()
print("COMPARE_OK", out)
