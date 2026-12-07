# Motion capture onto a MakeHuman body by joint POSITIONS (works for any source skeleton and any rest pose):
# every frame, each target bone is turned so it points from its joint to the next joint exactly where the source's joints are
# (in the source's proportions, scaled to the target's legs), with the hips' and chest's facing taken from the hip and shoulder
# lines and the knees' and elbows' hinge planes matched. Sources: Bandai Namco motion dataset (BVH), CMU (BVH, Bruce Hahne's
# conversion), Microsoft Rocketbox (FBX). Loops (walks, runs) are cut to one clean gait cycle automatically.
#
#   blender -b [hero.blend] --python bake_pos.py -- --target <hero|npc.glb> --out <file.glb> --clips name=path[@start-end][!loop],...
#
# Output: <out> with every clip as a named animation (NLA tracks), and <out minus .glb>_clips.json with speed (m/s), duration, loop.
import bpy, os, sys, json, math, re
from mathutils import Matrix, Vector, Quaternion

A = sys.argv[sys.argv.index('--') + 1:]
def arg(name, default=None):
    return A[A.index(name) + 1] if name in A else default
TARGET = arg('--target', 'hero'); OUT = os.path.expanduser(arg('--out')); CLIPS = arg('--clips', '')
C = bpy.context; sc = C.scene

if TARGET.endswith('.glb'):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = C.scene
    bpy.ops.import_scene.gltf(filepath=os.path.expanduser(TARGET))
tgt = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and 'Hero' in o.name or (o.type == 'ARMATURE' and o.name.endswith('.rig')))
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and (o.parent == tgt or o.find_armature() == tgt)]
for o in meshes: o.hide_viewport = True          # nothing to deform while baking: ten times faster
tgt.animation_data_create(); tgt.animation_data.action = None
for tr in list(tgt.animation_data.nla_tracks): tgt.animation_data.nla_tracks.remove(tr)
for pb in tgt.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
C.view_layer.update()
TW = tgt.matrix_world; TWI = TW.inverted()
def th(n): return TW @ tgt.pose.bones[n].head
def tr(n): return (TW @ tgt.pose.bones[n].matrix).to_quaternion()
def set_rot(n, q):
    pb = tgt.pose.bones[n]; head = pb.head.copy()
    pb.matrix = Matrix.Translation(head) @ (TWI.to_quaternion() @ q).to_matrix().to_4x4(); C.view_layer.update()

# ---------------------------------------------------------------- source skeletons
PROFILES = {
    'bandai': dict(hips='Hips', spine='Spine', chest='Chest', neck='Neck', head='Head',
                   sh_L='Shoulder_L', ua_L='UpperArm_L', la_L='LowerArm_L', hand_L='Hand_L', ul_L='UpperLeg_L', ll_L='LowerLeg_L', ft_L='Foot_L', toe_L='Toes_L',
                   sh_R='Shoulder_R', ua_R='UpperArm_R', la_R='LowerArm_R', hand_R='Hand_R', ul_R='UpperLeg_R', ll_R='LowerLeg_R', ft_R='Foot_R', toe_R='Toes_R'),
    'cmu': dict(hips='Hips', spine='LowerBack', chest='Spine1', neck='Neck', head='Head',
                sh_L='LeftShoulder', ua_L='LeftArm', la_L='LeftForeArm', hand_L='LeftHand', ul_L='LeftUpLeg', ll_L='LeftLeg', ft_L='LeftFoot', toe_L='LeftToeBase',
                sh_R='RightShoulder', ua_R='RightArm', la_R='RightForeArm', hand_R='RightHand', ul_R='RightUpLeg', ll_R='RightLeg', ft_R='RightFoot', toe_R='RightToeBase'),
    'rocketbox': dict(hips='Bip01 Pelvis', spine='Bip01 Spine', chest='Bip01 Spine2', neck='Bip01 Neck', head='Bip01 Head',
                      sh_L='Bip01 L Clavicle', ua_L='Bip01 L UpperArm', la_L='Bip01 L Forearm', hand_L='Bip01 L Hand', ul_L='Bip01 L Thigh', ll_L='Bip01 L Calf', ft_L='Bip01 L Foot', toe_L='Bip01 L Toe0',
                      sh_R='Bip01 R Clavicle', ua_R='Bip01 R UpperArm', la_R='Bip01 R Forearm', hand_R='Bip01 R Hand', ul_R='Bip01 R Thigh', ll_R='Bip01 R Calf', ft_R='Bip01 R Foot', toe_R='Bip01 R Toe0'),
}
# target chain: (bone, child joint, source from, source to)
CHAIN = [('spine05', 'spine03', 'spine', 'chest'), ('spine03', 'spine02', 'spine', 'chest'), ('spine02', 'neck01', 'chest', 'neck'), ('neck01', 'head', 'neck', 'head')]
for s in 'LR':
    CHAIN += [(f'clavicle.{s}', f'upperarm01.{s}', f'sh_{s}', f'ua_{s}'), (f'upperarm01.{s}', f'lowerarm01.{s}', f'ua_{s}', f'la_{s}'),
              (f'lowerarm01.{s}', f'wrist.{s}', f'la_{s}', f'hand_{s}'),
              (f'upperleg01.{s}', f'lowerleg01.{s}', f'ul_{s}', f'll_{s}'), (f'lowerleg01.{s}', f'foot.{s}', f'll_{s}', f'ft_{s}'), (f'foot.{s}', f'toe1-1.{s}', f'ft_{s}', f'toe_{s}')]

def import_src(path):
    before = set(bpy.data.objects)
    if path.lower().endswith('.bvh'):
        bpy.ops.import_anim.bvh(filepath=path, axis_forward='-Z', axis_up='Y', rotate_mode='NATIVE', update_scene_fps=False, update_scene_duration=False)
    else:
        bpy.ops.import_scene.fbx(filepath=path, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=True)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE')
    for o in new:
        if o is not arm: bpy.data.objects.remove(o, do_unlink=True)
    names = {b.name for b in arm.data.bones}
    prof = next(k for k, p in PROFILES.items() if p['hips'] in names and p['ul_L'] in names)
    return arm, PROFILES[prof], prof

def frame_of(up, lr):
    # orthonormal frame: x = left->right, z = up
    z = up.normalized(); x = (lr - z * lr.dot(z)).normalized(); y = z.cross(x)
    return Matrix((x, y, z)).transposed()

# target rest measurements
T_UP = th('neck01') - th('root'); T_LR = th('upperleg01.R') - th('upperleg01.L'); FT = frame_of(T_UP, T_LR)
hipT0 = th('root')
legT = (th('upperleg01.L') - th('lowerleg01.L')).length + (th('lowerleg01.L') - th('foot.L')).length
T_FWD = Vector((0, -1, 0))                       # the body faces -Y in Blender (glTF +Z)
REST_LOCAL = {}                                  # each limb's rest "bend-forward" vector in its own frame, for hinge matching
for n, fwd in (('upperleg01.L', T_FWD), ('upperleg01.R', T_FWD), ('upperarm01.L', -T_FWD), ('upperarm01.R', -T_FWD)):
    REST_LOCAL[n] = tr(n).inverted() @ fwd

meta = {}; actions = []
for spec in [c for c in CLIPS.split(',') if c.strip()]:
    m = re.match(r'([\w\-]+)=([^@!]+)(?:@(\d+)-(\d+))?(!loop)?', spec.strip())
    if not m: print('BAD SPEC', spec); continue
    name, path, a0, a1, loop = m.group(1), os.path.expanduser(m.group(2)), m.group(3), m.group(4), bool(m.group(5))
    if not os.path.exists(path): print('MISSING', path); continue
    src, P, prof = import_src(path)
    act = src.animation_data.action; f0, f1 = [int(round(x)) for x in act.frame_range]
    if a0: f0, f1 = int(a0), min(f1, int(a1))
    fps_src = 120.0 if prof == 'cmu' else (sc.render.fps / sc.render.fps_base if prof == 'rocketbox' else 30.0)
    step = max(1, int(round(fps_src / 30.0)))
    SW = src.matrix_world
    def sp(k): return SW @ src.pose.bones[P[k]].head
    # sample the whole range once
    frames = list(range(f0, f1 + 1, step)); S = []
    for f in frames:
        sc.frame_set(f); S.append({k: sp(k) for k in P})
    legS = sum(((s['ul_L'] - s['ll_L']).length + (s['ll_L'] - s['ft_L']).length) for s in S) / len(S)
    k = legT / legS
    # facing of the clip: average of the hips' forward; turn it to the target's forward
    fw = Vector((0, 0, 0))
    for s in S:
        lr = s['ul_R'] - s['ul_L']; up = s['neck'] - s['hips']
        fw += up.cross(lr).normalized()
    fw.z = 0; fw.normalize()
    yaw = math.atan2(T_FWD.y, T_FWD.x) - math.atan2(fw.y, fw.x)
    Rz = Matrix.Rotation(yaw, 3, 'Z')
    # one clean cycle for loops: the pair of frames, 0.5-1.6 s apart, whose feet and hands match best (relative to the hips)
    def sig(s): return [Rz @ (s[j] - s['hips']) for j in ('ft_L', 'ft_R', 'hand_L', 'hand_R', 'll_L', 'll_R')]
    i0, i1 = 0, len(S) - 1
    if loop and len(S) > 40:
        best = 1e9
        for a in range(5, min(len(S) - 20, 60)):
            sa = sig(S[a])
            for b in range(a + 12, min(len(S), a + 50)):
                sb = sig(S[b]); d = sum((u - v).length for u, v in zip(sa, sb))
                if d < best: best = d; i0, i1 = a, b
    seg = S[i0:i1 + 1]
    drift = (seg[-1]['hips'] - seg[0]['hips']); drift.z = 0; drift = drift / max(1, len(seg) - 1)
    hz = sorted(s['hips'].z for s in seg); h20 = hz[len(hz) // 5]
    speed = (Rz @ drift).length * 30.0 * k
    # ---- bake
    new = bpy.data.actions.new(name); tgt.animation_data.action = new
    for fi, s in enumerate(seg):
        for pb in tgt.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
        C.view_layer.update()
        def d(a, b): return (Rz @ (s[b] - s[a])).normalized()
        # hips: facing from the hip line and the trunk
        FS = frame_of(Rz @ (s['neck'] - s['hips']), Rz @ (s['ul_R'] - s['ul_L']))   # same landmarks as the target's frame
        q = (FS @ FT.inverted()).to_quaternion()
        set_rot('root', q @ tr('root'))
        hp = Rz @ (s['hips'] - seg[0]['hips'] - drift * fi)
        want = Vector((hipT0.x + hp.x * k, hipT0.y + hp.y * k, hipT0.z + (s['hips'].z - h20) * k))
        rb = tgt.pose.bones['root']; rb.matrix = Matrix.Translation(TWI.to_3x3() @ (want - th('root'))) @ rb.matrix; C.view_layer.update()
        for bone, child, a, b in CHAIN:
            if bone not in tgt.pose.bones or child not in tgt.pose.bones: continue
            cur = (th(child) - th(bone)).normalized(); want_d = d(a, b)
            if cur.length < 1e-6 or want_d.length < 1e-6: continue
            set_rot(bone, cur.rotation_difference(want_d) @ tr(bone))
            if bone == 'spine02':
                # chest twist: the shoulder line
                ax = (th('neck01') - th('spine02')).normalized()
                tl = th('upperarm01.R') - th('upperarm01.L'); sl = Rz @ (s['ua_R'] - s['ua_L'])
                tl -= ax * tl.dot(ax); sl -= ax * sl.dot(ax)
                if tl.length > 1e-4 and sl.length > 1e-4: set_rot(bone, tl.normalized().rotation_difference(sl.normalized()) @ tr(bone))
            if bone in REST_LOCAL:
                # hinge: turn the upper limb about its own axis so knee/elbow bends the way the source's does
                lower = 'lowerleg01' if 'leg' in bone else 'lowerarm01'; side = bone[-1]
                end = 'foot' if 'leg' in bone else 'wrist'
                ax = (th(f'{lower}.{side}') - th(bone)).normalized()
                lo = d(f'll_{side}' if 'leg' in bone else f'la_{side}', f'ft_{side}' if 'leg' in bone else f'hand_{side}')
                perp = lo - ax * lo.dot(ax)
                if perp.length > 0.17:            # bent enough to define a plane
                    bend_fwd = -perp.normalized()   # knee points forward / elbow backward, away from where the lower limb swings
                    cur_f = tr(bone) @ REST_LOCAL[bone]; cur_f -= ax * cur_f.dot(ax)
                    if cur_f.length > 1e-4:
                        set_rot(bone, cur_f.normalized().rotation_difference(bend_fwd) @ tr(bone))
        for pb in tgt.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=fi)
        tgt.pose.bones['root'].keyframe_insert('location', frame=fi)
    new.use_fake_user = True; actions.append(new)
    meta[name] = {'speed': round(speed, 3), 'dur': round((len(seg) - 1) / 30.0, 3), 'frames': len(seg) - 1, 'loop': loop, 'src': os.path.basename(path)}
    print('CLIP', name, meta[name], flush=True)
    a_ = src.animation_data.action
    bpy.data.objects.remove(src, do_unlink=True)
    if a_ and a_.users == 0: bpy.data.actions.remove(a_)

# ---- export: every clip as an NLA track so glTF keeps them all
tgt.animation_data.action = None
for a in actions:
    t = tgt.animation_data.nla_tracks.new(); t.name = a.name; t.strips.new(a.name, 0, a)
for pb in tgt.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
for o in meshes: o.hide_viewport = False
for o in bpy.data.objects: o.select_set(False)
for o in [tgt] + meshes: o.hide_set(False); o.select_set(True)
C.view_layer.objects.active = tgt
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=False, export_animations=True, export_animation_mode='NLA_TRACKS',
                          export_skins=True, export_morph=False, export_yup=True, export_image_format='AUTO', export_def_bones=False, export_optimize_animation_size=True)
json.dump(meta, open(OUT.replace('.glb', '_clips.json'), 'w'), indent=1)
print('BAKE OK', OUT, len(actions))
