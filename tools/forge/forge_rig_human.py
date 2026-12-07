# OREZ Forge Object Mode, characters: build a standard humanoid skeleton (Mixamo bone names) inside the AI model,
# skin it with automatic weights, test-pose it, export a rigged GLB.
#   blender -b --factory-startup -P forge_rig_human.py -- fitted.glb out_dir name [faces]
# Expects the model standing in an A- or T-pose, real height, ground at 0 (fit.py output).
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, NAME = a[0], a[1], a[2]
FACES = int(a[3]) if len(a) > 3 else 40000
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=SRC)
ms = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
M = bpy.context.view_layer.objects.active; M.parent = None; M.name = NAME
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o.type != 'MESH': bpy.data.objects.remove(o)
# forge frame: front = +Y in Blender. Humanoid convention (Mixamo/Blender): face toward -Y.
M.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
n = len(M.data.polygons)
if n > FACES:
    d = M.modifiers.new('d', 'DECIMATE'); d.ratio = FACES / n; bpy.ops.object.modifier_apply(modifier='d')
bpy.ops.object.shade_smooth()
V = np.array([v.co[:] for v in M.data.vertices])
V[:, 0] -= (V[:, 0].min() + V[:, 0].max()) / 2; V[:, 1] -= np.median(V[:, 1])
M.data.transform(Matrix.Translation((-(np.array([v.co.x for v in M.data.vertices]).min() + np.array([v.co.x for v in M.data.vertices]).max()) / 2, 0, 0)))
V = np.array([v.co[:] for v in M.data.vertices])
H = V[:, 2].max(); cy = float(np.median(V[:, 1]))

def slice_x(z, tol=0.012):
    s = V[np.abs(V[:, 2] - z) < tol * H]
    return np.sort(s[:, 0]) if len(s) else np.array([])

def clusters(xs, gap):
    if len(xs) == 0: return []
    out, st = [], xs[0]
    for i in range(1, len(xs)):
        if xs[i] - xs[i - 1] > gap: out.append((st, xs[i - 1])); st = xs[i]
    out.append((st, xs[-1])); return out

# crotch: the highest slice where the legs are two separate pieces near the centre
crotch = 0.45 * H
for z in np.linspace(0.30 * H, 0.60 * H, 61):
    cs = [c for c in clusters(slice_x(z), 0.015 * H) if abs((c[0] + c[1]) / 2) < 0.25 * H]
    if len(cs) >= 2 and cs[0][1] < 0 < cs[-1][0]: crotch = z
leg_x = []
for z in (crotch - 0.06 * H, crotch - 0.10 * H):
    cs = [c for c in clusters(slice_x(z), 0.015 * H) if abs((c[0] + c[1]) / 2) < 0.25 * H]
    if len(cs) >= 2: leg_x.append((abs((cs[0][0] + cs[0][1]) / 2), abs((cs[-1][0] + cs[-1][1]) / 2)))
lx = float(np.mean([v for p in leg_x for v in p])) if leg_x else 0.09 * H / 1.75
# torso width at the chest (the central cluster; the arms hang apart from it in an A-pose)
def torso_half(z):
    cs = clusters(slice_x(z), 0.02 * H)
    mid = [c for c in cs if c[0] <= 0 <= c[1]] or cs
    c = min(mid, key=lambda c: abs((c[0] + c[1]) / 2)) if mid else (-0.1 * H, 0.1 * H)
    return (c[1] - c[0]) / 2
chest_z = 0.72 * H; sh_z = 0.815 * H
sh_half = min(torso_half(0.78 * H), 0.13 * H)
# hands: outermost points below the shoulders
left_pts = V[(V[:, 0] > sh_half * 0.9) & (V[:, 2] < sh_z) & (V[:, 2] > 0.3 * H)]
right_pts = V[(V[:, 0] < -sh_half * 0.9) & (V[:, 2] < sh_z) & (V[:, 2] > 0.3 * H)]
def hand_tip(P, sd):
    if len(P) == 0: return np.array([sd * 0.3 * H, cy, 0.5 * H])
    far = P[np.argsort(sd * P[:, 0])[-max(5, len(P) // 200):]]        # the farthest few percent
    return far.mean(0)
lt, rt = hand_tip(left_pts, 1), hand_tip(right_pts, -1)
def chain(tip, sd):
    sh = np.array([sd * sh_half, cy, sh_z])
    arm = tip - sh; Lr = np.linalg.norm(arm)
    wrist = sh + arm * (1 - 0.105 * H / max(Lr, 1e-3))
    elbow = sh + (wrist - sh) * 0.5 + np.array([0, 0.012 * H, 0])     # elbows slightly back
    return sh, elbow, wrist, tip
lsh, lel, lwr, ltp = chain(lt, 1); rsh, rel, rwr, rtp = chain(rt, -1)
print('height %.2f crotch %.2f leg_x %.3f shoulder_half %.3f hands' % (H, crotch, lx, sh_half), np.round(lt, 2), np.round(rt, 2))

arm_data = bpy.data.armatures.new(NAME + '_Rig'); R = bpy.data.objects.new(NAME + '_Rig', arm_data)
bpy.context.scene.collection.objects.link(R)
bpy.context.view_layer.objects.active = R; bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones
def bone(name, h, t, parent=None, connect=False):
    b = eb.new(name); b.head = Vector(h); b.tail = Vector(t)
    if parent: b.parent = eb[parent]; b.use_connect = connect
    return b
hip = crotch + 0.04 * H
bone('Hips', (0, cy, hip), (0, cy, hip + 0.07 * H))
bone('Spine', (0, cy, hip + 0.07 * H), (0, cy, hip + 0.15 * H), 'Hips', True)
bone('Spine1', (0, cy, hip + 0.15 * H), (0, cy, chest_z), 'Spine', True)
bone('Spine2', (0, cy, chest_z), (0, cy, sh_z - 0.01 * H), 'Spine1', True)
bone('Neck', (0, cy, sh_z + 0.02 * H), (0, cy - 0.005 * H, 0.885 * H), 'Spine2')
bone('Head', (0, cy - 0.005 * H, 0.885 * H), (0, cy - 0.005 * H, H), 'Neck', True)
for sd, nm, sh, el, wr, tp in ((1, 'Left', lsh, lel, lwr, ltp), (-1, 'Right', rsh, rel, rwr, rtp)):
    bone(nm + 'Shoulder', (sd * 0.025 * H, cy, sh_z - 0.01 * H), tuple(sh), 'Spine2')
    bone(nm + 'Arm', tuple(sh), tuple(el), nm + 'Shoulder', True)
    bone(nm + 'ForeArm', tuple(el), tuple(wr), nm + 'Arm', True)
    bone(nm + 'Hand', tuple(wr), tuple(tp), nm + 'ForeArm', True)
    hx = sd * lx
    bone(nm + 'UpLeg', (hx, cy, hip - 0.02 * H), (hx, cy, 0.285 * H), 'Hips')
    bone(nm + 'Leg', (hx, cy, 0.285 * H), (hx, cy + 0.01 * H, 0.05 * H), nm + 'UpLeg', True)
    bone(nm + 'Foot', (hx, cy + 0.01 * H, 0.05 * H), (hx, cy - 0.07 * H, 0.015 * H), nm + 'Leg', True)
    bone(nm + 'ToeBase', (hx, cy - 0.07 * H, 0.015 * H), (hx, cy - 0.12 * H, 0.012 * H), nm + 'Foot', True)
bpy.ops.object.mode_set(mode='OBJECT')
# skin: bone heat (automatic weights); envelopes if heat fails on a messy mesh
bpy.ops.object.select_all(action='DESELECT'); M.select_set(True); R.select_set(True); bpy.context.view_layer.objects.active = R
try:
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    ok = sum(1 for g in M.vertex_groups) > 10
except Exception as e:
    print('auto weights failed', e); ok = False
empty = 0
if ok:
    vg_any = np.zeros(len(M.data.vertices), bool)
    for v in M.data.vertices:
        if any(g.weight > 0.01 for g in v.groups): vg_any[v.index] = True
    empty = int((~vg_any).sum())
if not ok or empty > len(M.data.vertices) * 0.05:
    print('heat weights incomplete (%d unweighted) -> envelope weights' % empty)
    for g in list(M.vertex_groups): M.vertex_groups.remove(g)
    bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')
info = {'name': NAME, 'height': round(float(H), 3), 'skeleton': 'mixamo', 'bones': [b.name for b in arm_data.bones],
        'weights': 'heat' if ok and empty <= len(M.data.vertices) * 0.05 else 'envelope', 'unweighted': empty}
# export rest pose
bpy.ops.object.select_all(action='DESELECT'); M.select_set(True); R.select_set(True)
bpy.ops.export_scene.gltf(filepath=f'{OUT}/{NAME}_rigged.glb', export_format='GLB', use_selection=True, export_yup=True,
                          export_skins=True, export_animations=False)
json.dump(info, open(f'{OUT}/{NAME}_rig.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/{NAME}_rigged.blend')
# test pose for the preview: arms down, one knee forward, head turned
pb = R.pose.bones
bpy.context.view_layer.objects.active = R; bpy.ops.object.mode_set(mode='POSE')
def rot(b, ax, deg):
    if b in pb: pb[b].rotation_mode = 'XYZ'; setattr(pb[b].rotation_euler, ax, math.radians(deg))
rot('LeftArm', 'y', 0); rot('LeftArm', 'z', 0)
pb['LeftArm'].rotation_mode = 'XYZ'; pb['LeftArm'].rotation_euler = (0, 0, math.radians(35))
pb['RightArm'].rotation_mode = 'XYZ'; pb['RightArm'].rotation_euler = (0, 0, math.radians(-35))
pb['LeftForeArm'].rotation_mode = 'XYZ'; pb['LeftForeArm'].rotation_euler = (math.radians(-40), 0, 0)
pb['RightUpLeg'].rotation_mode = 'XYZ'; pb['RightUpLeg'].rotation_euler = (math.radians(-30), 0, 0)
pb['RightLeg'].rotation_mode = 'XYZ'; pb['RightLeg'].rotation_euler = (math.radians(40), 0, 0)
pb['Head'].rotation_mode = 'XYZ'; pb['Head'].rotation_euler = (0, math.radians(25), 0)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/{NAME}_posed.blend')
# a posed copy (armature applied) so the preview shows the deformation; turned back to the forge frame (front +Y)
dg = bpy.context.evaluated_depsgraph_get()
me2 = bpy.data.meshes.new_from_object(M.evaluated_get(dg)); P2 = bpy.data.objects.new(NAME + '_posed', me2)
bpy.context.scene.collection.objects.link(P2); P2.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
bpy.ops.object.select_all(action='DESELECT'); P2.select_set(True); bpy.context.view_layer.objects.active = P2
bpy.ops.export_scene.gltf(filepath=f'{OUT}/{NAME}_posed_preview.glb', export_format='GLB', use_selection=True, export_yup=True)
print('RIG OK', json.dumps(info))
