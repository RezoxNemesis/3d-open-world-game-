"""blender -b interior.blend -P interior_render.py -- out_dir : top view (to compare with the picture) + two 3/4 views"""
import bpy, sys, os, math
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1086, 1448
if not sc.world: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.65, 0.66, 0.68, 1)
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -1.6
for loc, en in (((2, -2, 4), 500), ((-2, 2, 3), 250), ((0, 0, 5), 250)):
    l = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); l.data.energy = en; l.data.size = 3; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0.3)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
def shot(name, loc, tgt, lens=None, ortho=None, up_y=False):
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'X' if up_y else 'Y').to_euler()
    if ortho: cam.data.type = 'ORTHO'; cam.data.ortho_scale = ortho
    else: cam.data.type = 'PERSP'; cam.data.lens = lens
    sc.render.filepath = os.path.join(out, name); bpy.ops.render.render(write_still=True)
# straight down, front of the car at the top of the picture, same framing as the owner's picture
S = 1.52 / 700.0
cam.location = ((640 - 724) * S, 0, 5); cam.rotation_euler = (0, 0, -math.pi / 2)
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1448 * S
sc.render.filepath = os.path.join(out, "top.png"); bpy.ops.render.render(write_still=True)
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
shot("three_quarter.png", (2.4, 1.9, 2.0), (-0.1, 0, 0.45), lens=28)
shot("rear_view.png", (-2.6, -1.6, 1.8), (0.1, 0, 0.5), lens=28)
print("RENDER_OK")
