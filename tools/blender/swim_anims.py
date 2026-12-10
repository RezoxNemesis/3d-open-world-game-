"""blender -b -P swim_anims.py : swimming loops on the UE mannequin (Manny), played on the hero in water.
A_Swim      1.2 s front crawl: body face-down and horizontal, arms in alternating circles (catch ahead, pull under the
            chest, recover above the water), flutter kick, head turning to breathe on the right every stroke cycle.
A_SwimIdle  2.0 s treading water: upright, chest at the surface, hands sculling side to side, legs eggbeater circles.
No root motion (the capsule moves); mannequin space: forward -Y, up +Z.  Outputs work/swim_anim/*.fbx + preview/*.png"""
import bpy, os, json, math
from mathutils import Vector, Matrix

W = os.path.expanduser("~/Games/LumenNYC/work")
RIG = os.environ.get("LUMEN_RIG", W + "/rider/manny.fbx")
OUT = W + "/swim_anim/"
os.makedirs(OUT + "preview", exist_ok=True)
FPS = 30

bpy.ops.wm.read_homefile(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
bpy.ops.import_scene.fbx(filepath=RIG)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
pb = arm.pose.bones
for b in pb:
    b.rotation_mode = "QUATERNION"
MW = arm.matrix_world
MWI = MW.inverted()
FWD, UP = Vector((0, -1, 0)), Vector((0, 0, 1))


def wpos(b):
    return MW @ pb[b].head


def reset():
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def rot_about(b, axis, deg, pivot=None):
    M = MW @ pb[b].matrix
    piv = M.to_translation() if pivot is None else pivot
    Rm = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized()) @ Matrix.Translation(-piv)
    pb[b].matrix = MWI @ (Rm @ M)
    bpy.context.view_layer.update()


def move(b, d):
    M = MW @ pb[b].matrix
    pb[b].matrix = MWI @ (Matrix.Translation(Vector(d)) @ M)
    bpy.context.view_layer.update()


def turn_bone(b, frm, to):
    q = frm.normalized().rotation_difference(to.normalized())
    M = MW @ pb[b].matrix
    piv = M.to_translation()
    pb[b].matrix = MWI @ (Matrix.Translation(piv) @ q.to_matrix().to_4x4() @ Matrix.Translation(-piv) @ M)
    bpy.context.view_layer.update()


LIMB = {"hand_l": ("upperarm_l", "lowerarm_l"), "hand_r": ("upperarm_r", "lowerarm_r"),
        "foot_l": ("thigh_l", "calf_l"), "foot_r": ("thigh_r", "calf_r")}


def two_bone(end, target, bend_dir):
    up, lo = LIMB[end]
    S, E, Wp = wpos(up), wpos(lo), wpos(end)
    a, b = (E - S).length, (Wp - E).length
    T = Vector(target)
    d = max(min((T - S).length, (a + b) * 0.995), abs(a - b) + 0.01)
    axis = (T - S).normalized()
    x = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - x * x, 0.0))
    bd = Vector(bend_dir)
    side = (bd - axis * bd.dot(axis)).normalized()
    turn_bone(up, E - S, (S + axis * x + side * h) - S)
    E, Wp = wpos(lo), wpos(end)
    turn_bone(lo, Wp - E, S + axis * d - E)


reset()
LEFT = Vector((1, 0, 0)) if wpos("upperarm_l").x > 0 else Vector((-1, 0, 0))
LAT = Vector((1, 0, 0))          # axis across the body
SIDE = {"l": LEFT, "r": -LEFT}
ARM = (wpos("upperarm_l") - wpos("lowerarm_l")).length + (wpos("lowerarm_l") - wpos("hand_l")).length
LEG = (wpos("thigh_l") - wpos("calf_l")).length + (wpos("calf_l") - wpos("foot_l")).length
print("SWIM MEASURE", json.dumps({"ARM": ARM, "LEG": LEG, "left_x": LEFT.x}))


def key_all(f):
    for b in pb:
        b.keyframe_insert("rotation_quaternion", frame=f)
        b.keyframe_insert("location", frame=f)


def make(name, T, pose_fn):
    act = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = act
    n = int(round(T * FPS))
    for f in range(n + 1):
        reset()
        pose_fn((f % n) / n)
        key_all(f)
    act.use_fake_user = True
    return act


def crawl(u):
    """u 0..1 over one full stroke cycle (both arms)"""
    # body: lower into the water and lay face-down, a little body roll with the strokes
    move("pelvis", (0, 0, 0.36))      # swimming capsule floats ~0.54 m under the surface: body just under it
    rot_about("pelvis", LAT, 78.0)
    roll = 14.0 * math.sin(2 * math.pi * u)
    rot_about("pelvis", FWD, roll)
    ahead = (wpos("head") - wpos("pelvis")).normalized()       # along the body, towards the head
    down = -UP
    for s, ph in (("l", 0.0), ("r", math.pi)):
        phi = 2 * math.pi * u + ph
        S = wpos("upperarm_" + s)
        reach = ARM * 0.92
        tgt = S + ahead * (reach * math.cos(phi)) + down * (reach * 0.75 * max(math.sin(phi), -0.35)) + SIDE[s] * 0.10
        if math.sin(phi) < 0:            # recovery: hand swings over the water, a little out to the side
            tgt += SIDE[s] * (0.18 * -math.sin(phi)) + UP * (0.12 * -math.sin(phi))
        two_bone("hand_" + s, tgt, UP * 1.0 + SIDE[s] * 0.6)
    # flutter kick: three beats per arm cycle, thighs and calves out of phase
    for s, ph in (("l", 0.0), ("r", math.pi)):
        k = math.sin(6 * math.pi * u + ph)
        rot_about("thigh_" + s, LAT, 14.0 * k)
        rot_about("calf_" + s, LAT, -6.0 + 9.0 * max(k, 0.0))
    # breathe: head turns to the right while the right arm recovers
    br = max(0.0, math.sin(2 * math.pi * u + math.pi * 0.35))
    rot_about("neck_01", ahead, -35.0 * br * (1 if LEFT.x > 0 else -1))
    rot_about("neck_01", LAT, -12.0)


def tread(u):
    """treading water: upright, chest at the surface"""
    move("pelvis", (0, 0, -0.08))     # shoulders at the surface
    rot_about("pelvis", LAT, 10.0 + 3.0 * math.sin(2 * math.pi * u))
    for s, ph in (("l", 0.0), ("r", math.pi)):
        S = wpos("upperarm_" + s)
        sw = math.sin(2 * math.pi * u * 2 + ph)
        tgt = S + SIDE[s] * (0.32 + 0.16 * sw) + FWD * 0.30 + (-UP) * 0.22
        two_bone("hand_" + s, tgt, -UP + SIDE[s] * 0.8)
        H = wpos("thigh_" + s)
        a = 2 * math.pi * u + ph
        ft = H + (-UP) * (LEG * 0.72) + SIDE[s] * (0.16 + 0.10 * math.cos(a)) + FWD * (0.10 * math.sin(a))
        two_bone("foot_" + s, ft, FWD + SIDE[s] * 0.4)


def dive(u):
    """diving down: body pitched head-down (~35 deg below horizontal), breaststroke arms and a frog kick, 1.4 s"""
    move("pelvis", (0, 0, 0.30))
    rot_about("pelvis", LAT, 78.0 + 35.0)
    ahead = (wpos("head") - wpos("pelvis")).normalized()
    # arms: glide ahead (0..0.25), sweep out and back to the chest (0.25..0.6), shoot forward again (0.6..1)
    for s in ("l", "r"):
        S = wpos("upperarm_" + s)
        if u < 0.25:
            tgt = S + ahead * (ARM * 0.95)
        elif u < 0.6:
            k = (u - 0.25) / 0.35
            tgt = S + ahead * (ARM * (0.95 - 0.75 * k)) + SIDE[s] * (ARM * 0.55 * math.sin(math.pi * min(1.0, k * 1.4)))
        else:
            k = (u - 0.6) / 0.4
            tgt = S + ahead * (ARM * (0.2 + 0.75 * k)) + SIDE[s] * 0.05
        two_bone("hand_" + s, tgt, -ahead + SIDE[s] * 0.5)
    # legs: frog kick - knees draw up (0.3..0.6), feet sweep out and snap together (0.6..0.85), glide straight
    for s in ("l", "r"):
        if 0.3 < u < 0.6:
            k = math.sin(math.pi * (u - 0.3) / 0.3)
            rot_about("thigh_" + s, LAT, 35.0 * k)
            rot_about("calf_" + s, LAT, -70.0 * k)
        elif 0.6 <= u < 0.85:
            k = math.sin(math.pi * (u - 0.6) / 0.25)
            rot_about("thigh_" + s, FWD, (12.0 if s == "l" else -12.0) * k)
    rot_about("neck_01", LAT, -18.0)


acts = {"A_Swim": make("A_Swim", 1.2, crawl), "A_SwimIdle": make("A_SwimIdle", 2.0, tread), "A_SwimDive": make("A_SwimDive", 1.4, dive)}

# previews
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 640, 400
for o in meshes:
    o.color = (0.95, 0.55, 0.3, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
for nm, act in acts.items():
    arm.animation_data.action = act
    for fr in (0, 9, 18, 27):
        sc.frame_set(fr)
        for tag, loc in (("side", (3.2, 0.0, 0.8)), ("front", (0.0, -3.4, 1.4))):
            cam.location = loc
            cam.rotation_euler = (Vector((0, -0.3, 0.6)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = OUT + "preview/%s_%02d_%s.png" % (nm, fr, tag)
            bpy.ops.render.render(write_still=True)

for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
for nm, act in acts.items():
    arm.animation_data.action = act
    sc.frame_start, sc.frame_end = int(act.frame_range[0]), int(act.frame_range[1])
    bpy.ops.export_scene.fbx(filepath=OUT + nm + ".fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, armature_nodetype="NULL")
print("SWIM DONE")
