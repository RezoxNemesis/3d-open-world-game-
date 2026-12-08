"""Blender CLI: move the Offroad template's wheel corners to another car's wheel positions.

blender -b -P vehicle_skel.py -- <SKM_Offroad.fbx> <pivots.json> <out.fbx>

Every bone whose name ends in _FL/_FR/_BL/_BR (hub, wheel, suspension arm ends) moves by
that corner's offset, so the Offroad Chaos setup, control rig and anim BP drive the new car.
pivots.json comes from taxi_rig.py (Blender metres, car facing +X, +Y = left).
"""
import bpy, json, sys
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
src, piv, out = a[0], json.load(open(a[1])), a[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src, use_prepost_rot=True)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
mw = arm.matrix_world
targets = {}
for k, p in piv["_wheels"].items():
    p = Vector(p)
    corner = ("F" if p.x > 0 else "B") + ("L" if p.y > 0 else "R")
    targets[corner] = p
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones
inv = mw.inverted()
delta = {}
for c, t in targets.items():
    vw = eb.get("VisWheel_" + c)
    cur = mw @ vw.head
    delta[c] = inv.to_3x3() @ (t - cur)          # world offset -> armature space
    print("CORNER", c, "from", [round(x, 3) for x in cur], "to", [round(x, 3) for x in t])
for b in eb:
    c = b.name[-2:]
    if b.name[-3:-2] == "_" and c in delta:
        b.translate(delta[c])
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, add_leaf_bones=False, bake_anim=False,
                         apply_unit_scale=True, object_types={"ARMATURE", "MESH"},
                         primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False)
print("SKEL_OK", out, arm.name)
