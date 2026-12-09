"""blender -b work/lumen_gt/lumen_gt_rig.blend -P gt_reexport.py : re-export LumenGT (+LODs) with FBX unit scaling so the
bones come into Unreal at scale 1 (FBX_SCALE_ALL gave every bone scale 100 -> giant physics boxes)."""
import bpy, os, sys, json
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_finish
out = os.path.expanduser("~/Games/LumenNYC/work/lumen_gt")
arm = bpy.data.objects["TaxiSkeleton"]
info = {"objects": [o.name for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]}
mesh = bpy.data.objects["LumenGT"]
lods = sorted([o for o in bpy.data.objects if o.name.startswith("LumenGT_LOD")], key=lambda o: o.name)
if not lods:
    lods = car_finish.make_lods(mesh)
# the physics/vehicle bone must have an identity frame in Unreal: point 'body' along +Y like 'root'
bpy.context.view_layer.objects.active = arm
arm.hide_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones["body"]
eb.tail = eb.head + Vector((0, 0.3, 0))
eb.roll = 0.0
bpy.ops.object.mode_set(mode="OBJECT")
# centimetre scene: unit scale 0.01, everything x100 and applied, so the FBX carries cm and every bone is scale 1
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 0.01
for o in bpy.context.view_layer.objects:
    o.select_set(False)
kids = [o for o in bpy.data.objects if o.parent == arm]
for o in [arm] + kids:
    o.hide_set(False)
    o.select_set(True)
arm.scale = (100, 100, 100)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True, properties=True)
info["arm_scale"] = list(arm.scale)
info["mesh_dim"] = list(mesh.dimensions)
car_finish.export(arm, mesh, os.path.join(out, "LumenGT.fbx"))
for k, o in enumerate(lods, 1):
    car_finish.export(arm, o, os.path.join(out, "LumenGT_LOD%d.fbx" % k))
info["lods"] = [(o.name, [round(v, 1) for v in o.dimensions], o.parent.name if o.parent else None) for o in lods]
print("REEXPORT", json.dumps(info))
