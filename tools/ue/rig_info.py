import bpy, sys, json
f = sys.argv[sys.argv.index("--") + 1]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
if f.endswith(".fbx"):
    bpy.ops.import_scene.fbx(filepath=f)
else:
    bpy.ops.import_scene.gltf(filepath=f)
for o in bpy.data.objects:
    print("OBJ", o.type, o.name, tuple(round(v, 3) for v in o.scale), tuple(round(v, 3) for v in o.rotation_euler), o.parent.name if o.parent else None)
    if o.type == "ARMATURE":
        for n in ("pelvis", "spine_01", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "head"):
            b = o.data.bones.get(n)
            if b:
                print("  BONE", n, tuple(round(v, 3) for v in (o.matrix_world @ b.head_local)), tuple(round(v, 3) for v in (o.matrix_world @ b.tail_local)), b.parent.name if b.parent else None)
