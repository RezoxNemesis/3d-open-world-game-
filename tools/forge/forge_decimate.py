# blender -b --factory-startup -P forge_decimate.py -- in.glb out.glb target_faces
import bpy, sys
a = sys.argv[sys.argv.index('--') + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=a[0])
ms = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
o = bpy.context.view_layer.objects.active
n = len(o.data.polygons); t = int(a[2])
if n > t:
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = t / n; m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='d')
print('FACES', n, '->', len(o.data.polygons))
bpy.ops.export_scene.gltf(filepath=a[1], export_format='GLB', use_selection=False, export_yup=True, export_apply=True)
