"""blender -b -P rider_measure.py : print mannequin bone positions and key points on the bike body (bike space, metres)."""
import bpy, os, json
from mathutils import Vector

W = os.path.expanduser("~/Games/LumenNYC/work")
bpy.ops.wm.read_homefile(use_empty=True)
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=W + "/rider/manny.fbx")
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
mid = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=W + "/bike/body.glb")
bike = [o for o in bpy.data.objects if o not in mid and o.type == "MESH"]
out = {"arm": arm.name, "arm_rot": list(arm.rotation_euler), "arm_scale": list(arm.scale)}
for b in ("root", "pelvis", "spine_03", "head", "upperarm_l", "hand_l", "hand_r", "thigh_l", "calf_l", "foot_l", "ball_l"):
    pb = arm.pose.bones.get(b)
    if pb:
        out[b] = [round(v, 3) for v in arm.matrix_world @ pb.head]
dg = bpy.context.evaluated_depsgraph_get()
ws = [o.matrix_world @ Vector(c) for o in bike for c in o.bound_box]
out["bike_min"] = [round(min(v[i] for v in ws), 3) for i in range(3)]
out["bike_max"] = [round(max(v[i] for v in ws), 3) for i in range(3)]
sc = bpy.context.scene


def ray(o, d):
    ok, loc, n, i, ob, m = sc.ray_cast(dg, Vector(o), Vector(d))
    return [round(v, 3) for v in loc] if ok else None


# top profile along the centre line, and width at a few heights
out["top"] = {round(x, 2): ray((x, 0, 3), (0, 0, -1)) for x in [i / 10 for i in range(-9, 10)]}
out["side"] = {round(z, 2): {round(x, 2): ray((x, 2, z), (0, -1, 0)) for x in (-0.3, -0.1, 0.1, 0.3, 0.5, 0.6)} for z in (0.3, 0.45, 0.9, 1.05)}
print("MEASURE " + json.dumps(out))
