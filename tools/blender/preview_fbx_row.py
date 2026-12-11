"""blender -b -P preview_fbx_row.py -- <dir> <out.png> : imports every fbx in dir, lines them up, workbench render."""
import bpy, glob, os, sys, math
a = sys.argv[sys.argv.index("--") + 1:]
D, OUT = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
x = 0.0
for f in sorted(glob.glob(D + "/*.fbx")):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    w = 0
    for o in new:
        xs = [(o.matrix_world @ v.co).x for v in o.data.vertices]
        ys = [(o.matrix_world @ v.co).y for v in o.data.vertices]
        w = max(w, max(xs) - min(xs), max(ys) - min(ys))
        o.location.x += x
    x += max(w, 1.5) + 1.5
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.color_type = 'MATERIAL'
sc.display.shading.light = 'STUDIO'
sc.render.resolution_x, sc.render.resolution_y = 1800, 700
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
sc.collection.objects.link(cam)
cam.data.type = 'ORTHO'; cam.data.ortho_scale = x + 2
cam.location = (x / 2, -40, 14); cam.rotation_euler = (math.radians(78), 0, 0)
sc.camera = cam
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("PREVIEW OK")
