# Lumen City NYC: motion capture for the film hero. Rocketbox mocap clips (MIT, 3ds Max biped) are retargeted in Blender onto
# the hero's MakeHuman rig (direction-matched rest pose, then world-space rotation deltas per bone), made in-place, and exported
# with the hero as one .glb with named animations (idle, walk, run, sprint, ...).
#   blender -b <hero_game.blend> --python tools/chars/bake_anims.py -- <rocketbox Animations dir> <out .glb>
import bpy, os, sys, json, math
from mathutils import Matrix, Vector, Quaternion
argv = sys.argv[sys.argv.index('--') + 1:]
RB, OUT = os.path.expanduser(argv[0]), os.path.expanduser(argv[1])
C = bpy.context; sc = C.scene
CLIPS = [('idle', 'all_animations_max_motextr_static/m_idle_breathe_01'), ('walk', 'all_animations_max_motextr_xy/m_walk_neutral_01'),
         ('run', 'all_animations_max_motextr_xy/m_run_neutral_01'), ('sprint', 'all_animations_max_motextr_xy/m_run_fast_01'),
         ('jog', 'all_animations_max_motextr_xy/m_run_slow_01'), ('walk_fast', 'all_animations_max_motextr_xy/m_walk_fast_01')]
EXTRA = sys.argv[sys.argv.index('--extra') + 1].split(',') if '--extra' in sys.argv else []
PAIR = [('Bip01 Pelvis', 'root'), ('Bip01 Spine', 'spine05'), ('Bip01 Spine1', 'spine03'), ('Bip01 Spine2', 'spine02'), ('Bip01 Neck', 'neck01'), ('Bip01 Head', 'head'),
        ('Bip01 L Clavicle', 'clavicle.L'), ('Bip01 L UpperArm', 'upperarm01.L'), ('Bip01 L Forearm', 'lowerarm01.L'), ('Bip01 L Hand', 'wrist.L'),
        ('Bip01 R Clavicle', 'clavicle.R'), ('Bip01 R UpperArm', 'upperarm01.R'), ('Bip01 R Forearm', 'lowerarm01.R'), ('Bip01 R Hand', 'wrist.R'),
        ('Bip01 L Thigh', 'upperleg01.L'), ('Bip01 L Calf', 'lowerleg01.L'), ('Bip01 L Foot', 'foot.L'), ('Bip01 L Toe0', 'toe1-1.L'),
        ('Bip01 R Thigh', 'upperleg01.R'), ('Bip01 R Calf', 'lowerleg01.R'), ('Bip01 R Foot', 'foot.R'), ('Bip01 R Toe0', 'toe1-1.R')]
# the bone whose head each source bone's direction is measured to (child joint)
DIR = {'Bip01 Spine': 'Bip01 Spine1', 'Bip01 Spine1': 'Bip01 Spine2', 'Bip01 Spine2': 'Bip01 Neck', 'Bip01 Neck': 'Bip01 Head',
       'Bip01 L Clavicle': 'Bip01 L UpperArm', 'Bip01 L UpperArm': 'Bip01 L Forearm', 'Bip01 L Forearm': 'Bip01 L Hand',
       'Bip01 R Clavicle': 'Bip01 R UpperArm', 'Bip01 R UpperArm': 'Bip01 R Forearm', 'Bip01 R Forearm': 'Bip01 R Hand',
       'Bip01 L Thigh': 'Bip01 L Calf', 'Bip01 L Calf': 'Bip01 L Foot', 'Bip01 R Thigh': 'Bip01 R Calf', 'Bip01 R Calf': 'Bip01 R Foot'}
TDIR = {'spine05': 'spine03', 'spine03': 'spine02', 'spine02': 'neck01', 'neck01': 'head', 'clavicle.L': 'upperarm01.L', 'upperarm01.L': 'lowerarm01.L', 'lowerarm01.L': 'wrist.L',
        'clavicle.R': 'upperarm01.R', 'upperarm01.R': 'lowerarm01.R', 'lowerarm01.R': 'wrist.R', 'upperleg01.L': 'lowerleg01.L', 'lowerleg01.L': 'foot.L', 'upperleg01.R': 'lowerleg01.R', 'lowerleg01.R': 'foot.R'}

tgt = bpy.data.objects['Hero.rig']
for pb in tgt.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
C.view_layer.update()
TW = tgt.matrix_world
def tw_head(n): return TW @ tgt.pose.bones[n].head
def tw_rot(n): return (TW @ tgt.pose.bones[n].matrix).to_quaternion()
def set_world_rot(n, q):
    pb = tgt.pose.bones[n]; head = pb.head.copy()
    m = Matrix.Translation(head) @ (TW.inverted().to_quaternion() @ q).to_matrix().to_4x4()
    pb.matrix = m; C.view_layer.update()

def import_clip(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=True)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE')
    for o in new:
        if o.type != 'ARMATURE': bpy.data.objects.remove(o, do_unlink=True)
    return arm
def bone_names(arm): return {b.name for b in arm.data.bones}

meta = {}; actions = []
first = True
for name, rel in CLIPS + [(e.split(':')[0], e.split(':')[1]) for e in EXTRA]:
    path = f'{RB}/{rel}.max.fbx' if not rel.endswith('.fbx') else f'{RB}/{rel}'
    if not os.path.exists(path): print('MISSING', path); continue
    src = import_clip(path); act = src.animation_data.action; f0, f1 = [int(round(x)) for x in act.frame_range]
    names = bone_names(src); SW = lambda: src.matrix_world
    pairs = [(s, t) for s, t in PAIR if s in names and t in tgt.pose.bones]
    # ---- calibration in the source's rest pose: turn the hero's limbs to the same directions
    src.data.pose_position = 'REST'; C.view_layer.update()
    for pb in tgt.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    C.view_layer.update()
    for s, t in pairs:
        if s not in DIR or t not in TDIR: continue
        sd = (SW() @ src.pose.bones[DIR[s]].head - SW() @ src.pose.bones[s].head).normalized()
        td = (tw_head(TDIR[t]) - tw_head(t)).normalized()
        q = td.rotation_difference(sd) @ tw_rot(t); set_world_rot(t, q)
    S0 = {s: (SW() @ src.pose.bones[s].matrix).to_quaternion() for s, t in pairs}
    T0 = {t: tw_rot(t) for s, t in pairs}
    hipS0 = SW() @ src.pose.bones['Bip01 Pelvis'].head; hipT0 = tw_head('root')
    legS = (SW() @ src.pose.bones['Bip01 L Thigh'].head - SW() @ src.pose.bones['Bip01 L Foot'].head).length
    legT = (tw_head('upperleg01.L') - tw_head('foot.L')).length; k = legT / legS
    src.data.pose_position = 'POSE'
    # forward drift of the clip (removed: the game moves the body); measured on the pelvis
    sc.frame_set(f0); pa = SW() @ src.pose.bones['Bip01 Pelvis'].head; sc.frame_set(f1); pb_ = SW() @ src.pose.bones['Bip01 Pelvis'].head
    drift = Vector((pb_.x - pa.x, pb_.y - pa.y, 0)) / max(1, f1 - f0)
    fps = sc.render.fps / sc.render.fps_base
    speed = drift.length * fps * k
    # ---- bake
    new = bpy.data.actions.new(name); tgt.animation_data_create(); tgt.animation_data.action = new
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        for pb in tgt.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
        C.view_layer.update()
        for s, t in pairs:
            q = (SW() @ src.pose.bones[s].matrix).to_quaternion() @ S0[s].inverted() @ T0[t]
            set_world_rot(t, q)
        # hips: the clip's bob and sway (drift removed), scaled to the hero's legs
        hp = SW() @ src.pose.bones['Bip01 Pelvis'].head - drift * (f - f0)
        want = hipT0 + (hp - hipS0) * k
        rb = tgt.pose.bones['root']; cur = tw_head('root'); delta_arm = TW.inverted().to_3x3() @ (want - cur)
        rb.matrix = Matrix.Translation(delta_arm) @ rb.matrix; C.view_layer.update()
        for pb in tgt.pose.bones:
            if any(pb.name == t for s, t in pairs):
                pb.keyframe_insert('rotation_quaternion', frame=f - f0)
        rb.keyframe_insert('location', frame=f - f0)
    new.use_fake_user = True; actions.append(new)
    meta[name] = {'speed': round(speed, 3), 'dur': round((f1 - f0) / fps, 3), 'frames': f1 - f0}
    print('CLIP', name, meta[name], flush=True)
    bpy.data.objects.remove(src, do_unlink=True)
# ---- JPEG pictures must be 3-channel: a JPEG written from an RGBA picture is not readable by every decoder (Godot's is one)
ims = sc.render.image_settings; ims.file_format = 'JPEG'; ims.color_mode = 'RGB'; ims.quality = 92
for im in bpy.data.images:
    if im.filepath and im.filepath.lower().endswith('.jpg') and im.size[0] > 0:
        p = bpy.path.abspath(im.filepath); im.save_render(p, scene=sc)
        im.source = 'FILE'; im.filepath = p; im.reload(); print('RGB JPEG', p, im.channels)
# ---- export: the hero with every action as an animation (NLA strips so glTF keeps them all)
tgt.animation_data.action = None
for a in actions:
    tr = tgt.animation_data.nla_tracks.new(); tr.name = a.name; tr.strips.new(a.name, 0, a)
for pb in tgt.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
exp = [tgt] + [o for o in bpy.data.objects if o.type == 'MESH' and (o.parent == tgt or o.find_armature() == tgt) and not o.hide_render]
for o in bpy.data.objects: o.select_set(False)
for o in exp: o.hide_set(False); o.select_set(True)
C.view_layer.objects.active = tgt
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=False, export_animations=True, export_animation_mode='NLA_TRACKS', export_skins=True,
                          export_morph=False, export_yup=True, export_image_format='AUTO', export_jpeg_quality=90, export_def_bones=False, export_optimize_animation_size=True)
json.dump(meta, open(OUT.replace('.glb', '_clips.json'), 'w'))
print('ANIM OK', OUT, meta)
