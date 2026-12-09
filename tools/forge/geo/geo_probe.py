import bpy, sys, numpy as np
from mathutils import Vector
g = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=g)
for o in bpy.context.scene.objects:
    print("OBJ", o.name, o.type, o.parent.name if o.parent else None, tuple(round(x,3) for x in o.matrix_world.translation))
    if o.type == "MESH":
        me = o.data
        P = np.array([o.matrix_world @ v.co for v in me.vertices])
        print(" verts", len(me.vertices), "faces", len(me.polygons), "uv", [u.name for u in me.uv_layers], "mats", [m.name for m in me.materials])
        print(" lo", P.min(0).round(3), "hi", P.max(0).round(3), "mean", P.mean(0).round(3))
        C = np.cov((P - P.mean(0)).T); w, V = np.linalg.eigh(C); print(" pca", w.round(4), V.T.round(3))
