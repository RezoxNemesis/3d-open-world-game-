"""blender -b work/lumen_gt/lumen_gt_rig.blend -P gt_reexport.py : re-export LumenGT (+LODs) with FBX unit scaling so the
bones come into Unreal at scale 1 (FBX_SCALE_ALL gave every bone scale 100 -> giant physics boxes)."""
import bpy, os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_finish
out = os.path.expanduser("~/Games/LumenNYC/work/lumen_gt")
arm = bpy.data.objects["TaxiSkeleton"]
info = {"objects": [o.name for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]}
mesh = bpy.data.objects["LumenGT"]
lods = sorted([o for o in bpy.data.objects if o.name.startswith("LumenGT_LOD")], key=lambda o: o.name)
if not lods:
    lods = car_finish.make_lods(mesh)
car_finish.export(arm, mesh, os.path.join(out, "LumenGT.fbx"))
for k, o in enumerate(lods, 1):
    car_finish.export(arm, o, os.path.join(out, "LumenGT_LOD%d.fbx" % k))
info["lods"] = [o.name for o in lods]
print("REEXPORT", json.dumps(info))
