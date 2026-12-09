"""blender -b lumen_gt_rig.blend -P brand_check.py -- out_dir : close-ups of the brand pieces and mirrors."""
import bpy, sys, os
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
names = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.6
w = sc.world or bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.52, 0.55, 1)
for loc, en in (((4, 3, 4), 700), ((-3, -3, 3.5), 400), ((0, 0, 5), 500), ((5, 0, 1), 300)):
    l = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); l.data.energy = en; l.data.size = 3; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_start = 0.01
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
for n, loc, tgt, lens in (("nose", (3.6, 0.9, 0.6), (2.38, 0, 0.3), 45), ("tail", (-3.7, -0.8, 0.7), (-2.4, 0, 0.45), 45),
                          ("mirror", (1.55, 1.75, 0.95), (0.9, 1.05, 0.74), 40), ("mirror_r", (1.6, -1.7, 0.95), (0.9, -1.05, 0.74), 40),
                          ("cabin_mirror", (-0.15, 0.39, 0.92), (0.33, 0.05, 0.92), 30), ("wheel_cap", (1.45, 1.9, -0.05), (1.423, 0.95, -0.066), 50),
                          ("hub", (0.05, 0.39, 0.82), (0.62, 0.39, 0.58), 40), ("sill", (0.55, 0.3, 0.55), (0.55, 0.80, 0.06), 35)):
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(out, n + ".png"); bpy.ops.render.render(write_still=True)
print("BRAND_OK")
