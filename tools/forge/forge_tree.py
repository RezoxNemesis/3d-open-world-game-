# OREZ Forge · trees, inside out: trunk and branches first, then the leaves as their own part (they sway in the game).
#   blender -b --factory-startup -P forge_tree.py -- <in.glb> <out.glb> <name>
# The leaves are found on the generated model by colour (green, or autumn yellow/orange/red with some saturation)
# and by place (out in the crown, away from the trunk). Stages: 01 trunk + branches, 02 leaves, 03 the tree.
# The leaves' material is named ForgeLeaves_*: the game gives it a wind sway.
import bpy, bmesh, sys, os, json
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, NAME = a[0], a[1], a[2]
STAGES = os.environ.get('FORGE_STAGES') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(OUT))), 'stages')
os.makedirs(STAGES, exist_ok=True)
log = lambda *x: print('TREE', *x, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
ms = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
T = bpy.context.view_layer.objects.active
bpy.ops.object.select_all(action='DESELECT'); T.select_set(True)
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o != T: bpy.data.objects.remove(o, do_unlink=True)
me = T.data

# texture colour per face
def texture():
    for m in me.materials:
        if not (m and m.use_nodes): continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image is not None:
                w, h = n.image.size; px = np.empty(w * h * 4, np.float32); n.image.pixels.foreach_get(px)
                return px.reshape(h, w, 4)
    return None
TX = texture()
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
uvl = bm.loops.layers.uv.active
C = np.array([f.calc_center_median()[:] for f in bm.faces])
H = C[:, 2].max()
# the trunk axis: the middle of the lowest tenth
low = C[C[:, 2] < C[:, 2].min() + 0.1 * H]
ax = np.median(low[:, :2], 0) if len(low) else np.zeros(2)
rad = np.linalg.norm(C[:, :2] - ax, axis=1)
r_trunk = float(np.percentile(np.linalg.norm(low[:, :2] - ax, axis=1), 80)) if len(low) else 0.15
leaf = np.zeros(len(C), bool)
if TX is not None and uvl is not None:
    th, tw = TX.shape[:2]
    for i, f in enumerate(bm.faces):
        u = np.mean([l[uvl].uv[0] for l in f.loops]); v = np.mean([l[uvl].uv[1] for l in f.loops])
        r, g, b = TX[int(np.clip(v, 0, 0.9999) * th), int(np.clip(u, 0, 0.9999) * tw), :3]
        mx, mn = max(r, g, b), min(r, g, b); sat = (mx - mn) / (mx + 1e-4)
        green = g > r * 1.02 and g > b * 1.05 and sat > 0.12
        autumn = r > g * 1.1 and r > b * 1.4 and sat > 0.35 and C[i, 2] > 0.3 * H
        leaf[i] = green or autumn
# place: out in the crown counts as leaves, the trunk core never does
leaf |= (C[:, 2] > 0.35 * H) & (rad > r_trunk * 3.0)
leaf &= ~((rad < r_trunk * 1.3) & (C[:, 2] < 0.6 * H))
log('leaves', int(leaf.sum()), 'of', len(C), 'faces; trunk radius %.2f m' % r_trunk)

def split(keep):
    nb = bm.copy()
    nb.faces.ensure_lookup_table()
    bmesh.ops.delete(nb, geom=[nb.faces[i] for i in range(len(nb.faces)) if not keep[i]], context='FACES')
    m = bpy.data.meshes.new('x'); nb.to_mesh(m); nb.free()
    for mt in me.materials: m.materials.append(mt)
    return m
trunk_m = split(~leaf); leaves_m = split(leaf)
TR = bpy.data.objects.new('Trunk', trunk_m); bpy.context.scene.collection.objects.link(TR)
LV = bpy.data.objects.new('Leaves', leaves_m); bpy.context.scene.collection.objects.link(LV)
bpy.data.objects.remove(T, do_unlink=True)
# the leaves get their own copy of the material, named for the game's wind sway
for i, mt in enumerate(list(LV.data.materials)):
    if mt is None: continue
    c = mt.copy(); c.name = 'ForgeLeaves_' + mt.name; LV.data.materials[i] = c

def stage(n, label, objs):
    path = os.path.join(STAGES, f'{n:02d}_{label.lower().replace(" ", "_")}.glb')
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True)
    print('STAGE', n, label, path, flush=True)
stage(1, 'Trunk and branches', [TR])
stage(2, 'Leaves', [LV])
stage(3, 'Tree', [TR, LV])
bpy.ops.object.select_all(action='DESELECT'); TR.select_set(True); LV.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_yup=True)
json.dump({'trunk_faces': len(trunk_m.polygons), 'leaf_faces': len(leaves_m.polygons), 'trunk_radius': round(r_trunk, 3),
           'height': round(float(H), 3)}, open(OUT.replace('.glb', '_tree.json'), 'w'), indent=1)
print('TREE OK')
