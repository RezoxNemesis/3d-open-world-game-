"""Blender CLI: render a front/side preview of one or more glb characters.  blender -b -P preview_glb.py -- out.png a.glb [b.glb ...]"""
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
out, files = a[0], a[1:]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
for i, f in enumerate(files):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f)
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.location.x += i * 1.9
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
w = 1.9 * (len(files) - 1)
cam.location = (w / 2, -2.6 - 1.25 * len(files), 1.0)
cam.rotation_euler = (math.radians(88), 0, 0)
cam.data.lens = 50
sc.camera = cam
for loc, en in (((2, -3, 3), 900), ((-3, -2, 2), 400), ((0, 3, 3), 600)):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
    l.data.energy = en; l.data.size = 3; l.location = loc
    l.rotation_euler = (Vector((w / 2, 0, 1)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(l)
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.4
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 300 * len(files), 700
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("PREVIEW_OK", out)
