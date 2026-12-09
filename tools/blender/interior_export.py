"""blender -b taxi_interior_v3.blend -P interior_export.py -- out.glb : export the TaxiInterior collection
(modifiers applied, every part a separate named mesh, steering wheel keeps its pivot/axis as extras)."""
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
c = bpy.data.collections["TaxiInterior"]
bpy.ops.object.select_all(action="DESELECT")
for o in c.objects:
    o.hide_set(False); o.select_set(True)
bpy.context.view_layer.objects.active = c.objects[0]
bpy.ops.export_scene.gltf(filepath=out, use_selection=True, export_apply=True, export_extras=True, export_yup=True)
print("EXPORT_OK", out, len(c.objects))
