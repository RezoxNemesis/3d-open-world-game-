"""Blender CLI: render the current taxi (work/taxi2/taxi_clean.blend) for reference: exterior 3/4 and interior.
blender -b <taxi_clean.blend> -P taxi_render.py -- <out_dir>"""
import bpy, sys, math, os
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1536, 1024
if not sc.world:
    sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bgn = sc.world.node_tree.nodes["Background"]
bgn.inputs[0].default_value = (0.62, 0.63, 0.65, 1)      # bright photo studio, like the reference sheet
bgn.inputs[1].default_value = 1.0
try:
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -1.1
except Exception:
    pass
import bmesh
gm = bpy.data.meshes.new("floor"); bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30); bm.to_mesh(gm); bm.free()
fl = bpy.data.objects.new("floor", gm); sc.collection.objects.link(fl)
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.56, 0.58, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
gm.materials.append(fm)
for loc, en in (((4, -4, 5), 1500), ((-4, 3, 4), 800), ((0, 0, 6), 600)):
    l = bpy.data.objects.new("key", bpy.data.lights.new("key", "AREA"))
    l.data.energy = en; l.data.size = 4; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0.6)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(l)
cam = bpy.data.objects.new("refcam", bpy.data.cameras.new("refcam"))
sc.collection.objects.link(cam)
sc.camera = cam


def shot(name, loc, target, lens):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    sc.render.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


shot("taxi_exterior.png", (4.6, -3.6, 1.7), (0.1, 0, 0.7), 45)
shot("taxi_rear.png", (-4.6, 3.2, 1.6), (0, 0, 0.7), 45)
# driver seat (+Y side, left-hand drive), looking forward at the dash
shot("taxi_interior.png", (-0.25, 0.40, 1.22), (1.2, 0.30, 0.95), 18)
# hide roof/doors so the interior shows from above
print("RENDER_OK", out)
