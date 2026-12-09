"""blender -b --factory-startup --python geo_views.py -- out.png a.glb [b.glb ...]
Studio renders (plain grey background, EEVEE): rows = models, columns = top / 3-4 / front / side views.
Every model is framed with the FIRST model's bounds so before/after line up pixel for pixel."""
import bpy, sys, math
import numpy as np
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
out, glbs = args[0], args[1:]
views = ["top", "q34", "front", "side"]
if "--views" in glbs:
    i = glbs.index("--views"); views = glbs[i + 1].split(","); glbs = glbs[:i] + glbs[i + 2:]
RES = 900
sc = bpy.context.scene
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = sc.render.resolution_y = RES
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.55, 0.55, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
sc.view_settings.view_transform = "Standard"
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 2.5
sun.rotation_euler = (math.radians(35), math.radians(15), math.radians(30)); sc.collection.objects.link(sun)
box = None
tiles = []
for g in glbs:
    for o in list(sc.objects):
        if o.type in ("MESH", "EMPTY"):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=g)
    ms = [o for o in sc.objects if o.type == "MESH"]
    if box is None:
        P = np.concatenate([np.array([o.matrix_world @ Vector(c) for c in o.bound_box]) for o in ms])
        lo, hi = P.min(0), P.max(0); c = Vector(((lo + hi) / 2).tolist()); ext = (hi - lo)
        box = (c, ext)
    c, ext = box
    row = []
    for v in views:
        cam.data.type = "ORTHO"
        if v == "top":
            cam.location = c + Vector((0, 0, ext[2] * 3 + 1)); cam.rotation_euler = (0, 0, 0)
            cam.data.ortho_scale = max(ext[0], ext[1]) * 1.06
        elif v == "front":
            cam.location = c + Vector((0, -(ext[1] * 3 + 1), 0)); cam.rotation_euler = (math.radians(90), 0, 0)
            cam.data.ortho_scale = max(ext[0], ext[2]) * 1.06
        elif v == "side":
            cam.location = c + Vector((ext[0] * 3 + 1, 0, 0)); cam.rotation_euler = (math.radians(90), 0, math.radians(90))
            cam.data.ortho_scale = max(ext[1], ext[2]) * 1.06
        else:
            cam.data.type = "PERSP"; cam.data.lens = 50
            d = Vector((0.9, -1.0, 0.9)).normalized()
            cam.location = c + d * max(ext) * 2.1
            cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.clip_end = 1000
        p = out + "_tmp.png"; sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p)
        row.append(np.array(im.pixels[:], np.float32).reshape(RES, RES, 4)[::-1].copy())
        bpy.data.images.remove(im)
    tiles.append(np.concatenate(row, 1))
grid = np.concatenate(tiles, 0)[::-1]
im = bpy.data.images.new("grid", grid.shape[1], grid.shape[0]); im.pixels[:] = grid.ravel()
im.filepath_raw = out; im.file_format = "PNG"; im.save()
print("VIEWS_OK", out)
