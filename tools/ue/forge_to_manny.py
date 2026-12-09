"""Blender CLI: put a Forge character (Mixamo-named rig) onto Unreal's mannequin skeleton.

blender -b -P forge_to_manny.py -- <SKM_Manny.fbx> <forge_rigged.glb> <out.fbx>

1. The Forge body is posed so every limb points the way the mannequin's bone points (Manny's A-pose)
   and that pose is baked in as the new rest shape.
2. The mannequin skeleton is moved onto the Forge body's joints (positions only: each Manny bone keeps
   its own orientation, so Unreal animations play unchanged).
3. The body's weights are renamed from Mixamo to Manny bones and the body is bound to that skeleton.
Import the result in Unreal onto SK_Mannequin.
"""
import bpy, sys, math
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index("--") + 1:]
manny_fbx, forge_glb, out = a[0], a[1], a[2]

MAP = {
    "Hips": "pelvis", "Spine": "spine_01", "Spine1": "spine_03", "Spine2": "spine_05",
    "Neck": "neck_01", "Head": "head",
    "LeftShoulder": "clavicle_l", "LeftArm": "upperarm_l", "LeftForeArm": "lowerarm_l", "LeftHand": "hand_l",
    "RightShoulder": "clavicle_r", "RightArm": "upperarm_r", "RightForeArm": "lowerarm_r", "RightHand": "hand_r",
    "LeftUpLeg": "thigh_l", "LeftLeg": "calf_l", "LeftFoot": "foot_l", "LeftToeBase": "ball_l",
    "RightUpLeg": "thigh_r", "RightLeg": "calf_r", "RightFoot": "foot_r", "RightToeBase": "ball_r",
}
# MakeHuman "game engine" rig (the Forge NPCs)
MAP.update({"root": "pelvis", "spine05": "spine_01", "spine03": "spine_03", "spine02": "spine_05",
            "neck01": "neck_01", "head": "head"})
for s_, s in ((".L", "l"), (".R", "r")):
    MAP.update({"clavicle" + s_: "clavicle_" + s, "upperarm01" + s_: "upperarm_" + s, "lowerarm01" + s_: "lowerarm_" + s,
                "wrist" + s_: "hand_" + s, "upperleg01" + s_: "thigh_" + s, "lowerleg01" + s_: "calf_" + s,
                "foot" + s_: "foot_" + s, "toe1-1" + s_: "ball_" + s})
for side, s in (("Left", "l"), ("Right", "r")):
    for f, m in (("Thumb", "thumb"), ("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Pinky", "pinky")):
        for i in (1, 2, 3):
            MAP["%sHand%s%d" % (side, f, i)] = "%s_%02d_%s" % (m, i, s)


def strip(n):
    return n.split(":")[-1]


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=manny_fbx)
manny = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    bpy.data.objects.remove(o)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=forge_glb)
new = [o for o in bpy.data.objects if o not in before]
farm = next(o for o in new if o.type == "ARMATURE")
fmesh = [o for o in new if o.type == "MESH" and len(o.vertex_groups) > 0]
for o in [o for o in new if o.type == "MESH" and len(o.vertex_groups) == 0]:
    bpy.data.objects.remove(o)
bpy.context.view_layer.update()

# rigs that already use Unreal mannequin bone names (MPFB "game engine" rig) map onto themselves
for b in manny.data.bones:
    MAP.setdefault(b.name, b.name)
mw_m = manny.matrix_world
# Manny world-space bone heads/tails (rest)
mh = {b.name: mw_m @ b.head_local for b in manny.data.bones}
mt = {b.name: mw_m @ b.tail_local for b in manny.data.bones}
# Manny "pointing" direction per bone = towards the mapped child joint when there is one
child_of = {}
for fb in farm.data.bones:
    m = MAP.get(strip(fb.name))
    if m and fb.parent and MAP.get(strip(fb.parent.name)):
        child_of.setdefault(MAP[strip(fb.parent.name)], m)

# 1. pose the Forge rig into Manny's directions, parents first
bpy.context.view_layer.objects.active = farm
bpy.ops.object.mode_set(mode="POSE")
mwf = farm.matrix_world
for pb in farm.pose.bones:     # pose.bones are in hierarchy order
    m = MAP.get(strip(pb.name))
    c = child_of.get(m) if m else None
    if not c:
        continue
    fchild = next((ch for ch in pb.children if MAP.get(strip(ch.name)) == c), None)
    if fchild is None:
        continue
    bpy.context.view_layer.update()
    cur = (mwf @ fchild.head) - (mwf @ pb.head)
    tgt = mh[c] - mh[m]
    if cur.length < 1e-5 or tgt.length < 1e-5:
        continue
    q = cur.normalized().rotation_difference(tgt.normalized())
    # apply the world rotation about the bone head
    M = pb.matrix.copy()
    loc = M.to_translation()
    R = (mwf.inverted().to_3x3() @ q.to_matrix() @ mwf.to_3x3()).to_4x4()
    pb.matrix = Matrix.Translation(loc) @ R @ Matrix.Translation(-loc) @ M
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()
# bake the pose into the meshes
for o in fmesh:
    mod = next((md for md in o.modifiers if md.type == "ARMATURE"), None)
    if mod:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.context.view_layer.update()
fhead = {MAP[strip(pb.name)]: mwf @ pb.head for pb in farm.pose.bones if strip(pb.name) in MAP}

# 2. move the Manny skeleton onto the Forge joints (orientation kept)
scale = (fhead["head"] - fhead["pelvis"]).length / (mh["head"] - mh["pelvis"]).length
bpy.context.view_layer.objects.active = manny
bpy.ops.object.mode_set(mode="EDIT")
inv = mw_m.inverted()
newhead = {}
for eb in manny.data.edit_bones:        # parents before children
    oh, ot = mh[eb.name], mt[eb.name]
    if eb.name in fhead:
        h = fhead[eb.name]
    elif eb.parent and eb.parent.name in newhead:
        h = newhead[eb.parent.name] + (oh - mh[eb.parent.name]) * scale
    else:
        h = oh * scale if eb.name != "root" else oh
    newhead[eb.name] = h
    vec = (ot - oh) * scale
    eb.head = inv @ h
    eb.tail = inv @ (h + vec)
bpy.ops.object.mode_set(mode="OBJECT")

# 3. rename weights and bind to Manny
for o in fmesh:
    for vg in o.vertex_groups:
        n = strip(vg.name)
        vg.name = MAP.get(n, "unused_" + n)
    mw = o.matrix_world.copy(); o.parent = manny; o.matrix_world = mw
    md = o.modifiers.new("Armature", "ARMATURE"); md.object = manny
bpy.data.objects.remove(farm)
bpy.ops.object.select_all(action="DESELECT")
manny.select_set(True)
for o in fmesh:
    o.select_set(True)
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, add_leaf_bones=False, bake_anim=False,
                         apply_unit_scale=True, object_types={"ARMATURE", "MESH"},
                         primary_bone_axis="Y", secondary_bone_axis="X", path_mode="COPY", embed_textures=True)
print("MANNY_OK", out, "height scale", round(scale, 3), "mapped", len(fhead))
