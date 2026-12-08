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

arm_data = bpy.data.armatures.new(NAME + '.rig'); R = bpy.data.objects.new(NAME + '.rig', arm_data)   # MakeHuman names: the game's bakers and clips fit
bpy.context.scene.collection.objects.link(R)
bpy.context.view_layer.objects.active = R; bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones
def bone(name, h, t, parent=None, connect=False):
    b = eb.new(name); b.head = Vector(h); b.tail = Vector(t)
    if parent: b.parent = eb[parent]; b.use_connect = connect
    return b
hip = crotch + 0.04 * H
bone('root', (0, cy, hip), (0, cy, hip + 0.07 * H))
bone('spine05', (0, cy, hip + 0.07 * H), (0, cy, hip + 0.15 * H), 'root', True)
bone('spine03', (0, cy, hip + 0.15 * H), (0, cy, chest_z), 'spine05', True)
bone('spine02', (0, cy, chest_z), (0, cy, sh_z - 0.01 * H), 'spine03', True)
bone('neck01', (0, cy, sh_z + 0.02 * H), (0, cy - 0.005 * H, 0.885 * H), 'spine02')
bone('head', (0, cy - 0.005 * H, 0.885 * H), (0, cy - 0.005 * H, H), 'neck01', True)
for sd, nm, sx, sh, el, wr, tp in ((1, 'Left', 'L', lsh, lel, lwr, ltp), (-1, 'Right', 'R', rsh, rel, rwr, rtp)):
    bone('clavicle.' + sx, (sd * 0.025 * H, cy, sh_z - 0.01 * H), tuple(sh), 'spine02')
    bone('upperarm01.' + sx, tuple(sh), tuple(el), 'clavicle.' + sx, True)
    bone('lowerarm01.' + sx, tuple(el), tuple(wr), 'upperarm01.' + sx, True)
    bone('wrist.' + sx, tuple(wr), tuple(tp), 'lowerarm01.' + sx, True)
    hx = sd * lx
    bone('upperleg01.' + sx, (hx, cy, hip - 0.02 * H), (hx, cy, 0.285 * H), 'root')
    bone('lowerleg01.' + sx, (hx, cy, 0.285 * H), (hx, cy + 0.01 * H, 0.05 * H), 'upperleg01.' + sx, True)
    bone('foot.' + sx, (hx, cy + 0.01 * H, 0.05 * H), (hx, cy - 0.07 * H, 0.015 * H), 'lowerleg01.' + sx, True)
    bone('toe1-1.' + sx, (hx, cy - 0.07 * H, 0.015 * H), (hx, cy - 0.12 * H, 0.012 * H), 'foot.' + sx, True)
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
method = 'heat' if ok and empty <= len(M.data.vertices) * 0.05 else ''
if not method:
    # AI meshes are rarely watertight, and bone heat needs that. Solve the weights on a watertight voxel copy of the body,
    # then copy them onto the real mesh by nearest surface - smooth, complete weights instead of crude envelopes.
    print('heat weights incomplete (%d unweighted) -> voxel proxy' % empty)
    for g in list(M.vertex_groups): M.vertex_groups.remove(g)
    for md in list(M.modifiers):
        if md.type == 'ARMATURE': M.modifiers.remove(md)
    if M.parent is not None:
        mw = M.matrix_world.copy(); M.parent = None; M.matrix_world = mw
    try:
        bpy.ops.object.select_all(action='DESELECT'); M.select_set(True); bpy.context.view_layer.objects.active = M
        bpy.ops.object.duplicate(); P = bpy.context.object; P.name = 'WeightProxy'
        for g in list(P.vertex_groups): P.vertex_groups.remove(g)
        rm = P.modifiers.new('rm', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = max(0.004, H * 0.0042)      # fine enough that an arm near the hip stays separate; rm.use_smooth_shade = True
        bpy.ops.object.modifier_apply(modifier='rm')
        if len(P.data.polygons) > 60000:
            dc = P.modifiers.new('dc', 'DECIMATE'); dc.ratio = 60000 / len(P.data.polygons); bpy.ops.object.modifier_apply(modifier='dc')
        # bone heat sometimes gives up on small (metre-scale) meshes: if so, solve again with everything ten times bigger
        for k_ in (1.0, 10.0, 40.0):
            for g in list(P.vertex_groups): P.vertex_groups.remove(g)
            for md in list(P.modifiers):
                if md.type == 'ARMATURE': P.modifiers.remove(md)
            P.parent = None
            R.scale = (k_, k_, k_); P.scale = (k_, k_, k_); R.location = R.location * 0 if False else R.location
            p0 = P.location.copy(); r0 = R.location.copy(); P.location = p0 * k_; R.location = r0 * k_
            bpy.context.view_layer.update()
            bpy.ops.object.select_all(action='DESELECT'); P.select_set(True); R.select_set(True); bpy.context.view_layer.objects.active = R
            try: bpy.ops.object.parent_set(type='ARMATURE_AUTO')
            except Exception as e: print('heat at x%g failed' % k_, e)
            P.parent = None; R.scale = (1, 1, 1); P.scale = (1, 1, 1); P.location = p0; R.location = r0
            bpy.context.view_layer.update()
            pv = np.zeros(len(P.data.vertices), bool)
            for v in P.data.vertices:
                if any(g.weight > 0.01 for g in v.groups): pv[v.index] = True
            print('proxy weights at x%g: %d of %d vertices weighted' % (k_, int(pv.sum()), len(pv)))
            if pv.mean() > 0.97: break
        if pv.mean() > 0.97 and len(P.vertex_groups) > 10:
            bpy.ops.object.select_all(action='DESELECT'); M.select_set(True); bpy.context.view_layer.objects.active = M
            dt = M.modifiers.new('dt', 'DATA_TRANSFER'); dt.object = P; dt.use_vert_data = True
            dt.data_types_verts = {'VGROUP_WEIGHTS'}; dt.vert_mapping = 'POLYINTERP_NEAREST'
            dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
            bpy.ops.object.datalayout_transfer(modifier='dt')
            bpy.ops.object.modifier_apply(modifier='dt')
            am = M.modifiers.new('Armature', 'ARMATURE'); am.object = R
            mw = M.matrix_world.copy(); M.parent = R; M.matrix_parent_inverse = R.matrix_world.inverted(); M.matrix_world = mw
            method = 'heat (voxel proxy)'
        bpy.data.objects.remove(P, do_unlink=True)
    except Exception as e:
        print('proxy weights failed', e)
    if not method:
        print('-> envelope weights')
        for g in list(M.vertex_groups): M.vertex_groups.remove(g)
        for md in list(M.modifiers):
            if md.type == 'ARMATURE': M.modifiers.remove(md)
        bpy.ops.object.select_all(action='DESELECT'); M.select_set(True); R.select_set(True); bpy.context.view_layer.objects.active = R
        bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')
        method = 'envelope'
info = {'name': NAME, 'height': round(float(H), 3), 'skeleton': 'makehuman', 'bones': [b.name for b in arm_data.bones],
        'weights': method, 'unweighted': empty}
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
pb['upperarm01.L'].rotation_mode = 'XYZ'; pb['upperarm01.L'].rotation_euler = (0, 0, math.radians(35))
pb['upperarm01.R'].rotation_mode = 'XYZ'; pb['upperarm01.R'].rotation_euler = (0, 0, math.radians(-35))
pb['lowerarm01.L'].rotation_mode = 'XYZ'; pb['lowerarm01.L'].rotation_euler = (math.radians(-40), 0, 0)
pb['upperleg01.R'].rotation_mode = 'XYZ'; pb['upperleg01.R'].rotation_euler = (math.radians(-30), 0, 0)
pb['lowerleg01.R'].rotation_mode = 'XYZ'; pb['lowerleg01.R'].rotation_euler = (math.radians(40), 0, 0)
pb['head'].rotation_mode = 'XYZ'; pb['head'].rotation_euler = (0, math.radians(25), 0)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/{NAME}_posed.blend')
# a posed copy (armature applied) so the preview shows the deformation; turned back to the forge frame (front +Y)
dg = bpy.context.evaluated_depsgraph_get()
me2 = bpy.data.meshes.new_from_object(M.evaluated_get(dg)); P2 = bpy.data.objects.new(NAME + '_posed', me2)
bpy.context.scene.collection.objects.link(P2); P2.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
bpy.ops.object.select_all(action='DESELECT'); P2.select_set(True); bpy.context.view_layer.objects.active = P2
bpy.ops.export_scene.gltf(filepath=f'{OUT}/{NAME}_posed_preview.glb', export_format='GLB', use_selection=True, export_yup=True)
# ---- build stages (inside out): 1 the skeleton, 2 the body, 3 the weights (each body part in the colour of the bone
# that moves it), 4 the test pose. Shown live in the app's viewer.
try:
    STG = os.environ.get('FORGE_STAGES') or os.path.join(os.path.dirname(os.path.abspath(OUT)), 'stages')
    os.makedirs(STG, exist_ok=True)
    def stage(n, label, objs):
        path = os.path.join(STG, f'{n:02d}_{label.lower().replace(" ", "_")}.glb')
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_skins=False)
        print('STAGE', n, label, path, flush=True)
    turn = Matrix.Rotation(math.pi, 4, 'Z')               # back to the forge frame (front +Y), like the previews
    # 1 skeleton: a stick for every bone, a ball at every joint
    sb = bmesh.new()
    for b in R.data.bones:
        h = R.matrix_world @ b.head_local; t = R.matrix_world @ b.tail_local
        d = t - h; L_ = d.length
        if L_ < 1e-4: continue
        g = bmesh.ops.create_cone(sb, cap_ends=True, segments=8, radius1=0.012, radius2=0.006, depth=L_)
        q = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.transform(sb, matrix=Matrix.Translation((h + t) / 2) @ q, verts=g['verts'])
        g2 = bmesh.ops.create_uvsphere(sb, u_segments=8, v_segments=6, radius=0.02)
        bmesh.ops.transform(sb, matrix=Matrix.Translation(h), verts=g2['verts'])
    skm = bpy.data.meshes.new('Skeleton'); sb.to_mesh(skm); sb.free(); skm.transform(turn)
    sko = bpy.data.objects.new('Skeleton', skm); bpy.context.scene.collection.objects.link(sko)
    km = bpy.data.materials.new('Bone'); km.use_nodes = True
    km.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1.0, 0.75, 0.1, 1); skm.materials.append(km)
    stage(1, 'Skeleton', [sko])
    # 2 body (rest pose)
    bm2 = bpy.data.meshes.new_from_object(M); bm2.transform(turn)
    bo = bpy.data.objects.new('Body', bm2); bpy.context.scene.collection.objects.link(bo)
    stage(2, 'Body', [bo, sko])
    # 3 weights: each face takes the colour of the region of its strongest bone
    regions = [('head', (0.95, 0.85, 0.2)), ('neck', (0.95, 0.6, 0.2)), ('spine', (0.9, 0.3, 0.3)), ('pelvis', (0.6, 0.2, 0.6)),
               ('clavicle', (0.3, 0.6, 0.9)), ('upperarm', (0.2, 0.5, 0.95)), ('lowerarm', (0.2, 0.8, 0.9)), ('wrist', (0.3, 0.9, 0.6)),
               ('finger', (0.5, 0.95, 0.4)), ('metacarpal', (0.5, 0.95, 0.4)), ('upperleg', (0.95, 0.45, 0.6)), ('lowerleg', (0.85, 0.3, 0.85)),
               ('foot', (0.6, 0.6, 0.6)), ('toe', (0.6, 0.6, 0.6))]
    wm = bpy.data.meshes.new_from_object(M); wm.transform(turn)
    wo = bpy.data.objects.new('Weights', wm); bpy.context.scene.collection.objects.link(wo)
    gname = {g.index: g.name for g in M.vertex_groups}
    best = {}
    for v in M.data.vertices:
        if v.groups:
            gmax = max(v.groups, key=lambda g: g.weight); best[v.index] = gname.get(gmax.group, '')
    mats = {}
    wm.materials.clear()
    for key, col in regions + [('other', (0.35, 0.35, 0.35))]:
        mm = bpy.data.materials.new('W_' + key); mm.use_nodes = True
        mm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*col, 1)
        mats[key] = len(wm.materials); wm.materials.append(mm)
    for p_ in wm.polygons:
        names_ = [best.get(i, '') for i in p_.vertices]
        nm = max(set(names_), key=names_.count) if names_ else ''
        key = next((k for k, _ in regions if k in nm.lower()), 'other')
        p_.material_index = mats[key]
    stage(3, 'Weights', [wo])
    pp = bpy.data.objects.get(NAME + '_posed')
    if pp: stage(4, 'Test pose', [pp])
except Exception as e:
    print('stage previews failed:', e)
print('RIG OK', json.dumps(info))
