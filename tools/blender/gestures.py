"""blender -b -P gestures.py : standing gesture animations for city people and the hero, on the UE mannequin (Manny).

Built like car_anims.py: every frame is posed procedurally (pelvis/spine/head rotations, two-bone IK for arms and legs,
finger curls) and keyed, then exported one FBX per action.  Feet stay planted, weight shifts and breathing keep it alive.
A_NPC_Phone   (6 s loop)  phone at the right ear, left hand on the hip, slow look around, weight shift
A_NPC_Talk    (6 s loop)  talking with both hands, nods
A_NPC_Arms    (6 s loop)  arms crossed, looking around
A_NPC_Wave    (2.4 s)     waves with the right hand
A_NPC_Watch   (4 s)       lifts the left wrist and checks the watch
A_NPC_Cower   (2 s loop)  ducks, hands up over the head (scared)
A_NPC_Point   (3 s)       points ahead with the right hand
A_NPC_Idle    (6 s loop)  relaxed stand, shifts weight, glances around
Outputs: work/gestures/*.fbx and preview/*.png"""
import bpy, os, json, math
from mathutils import Vector, Matrix

W = os.path.expanduser("~/Games/LumenNYC/work")
OUT = W + "/gestures/"
os.makedirs(OUT + "preview", exist_ok=True)
FPS = 30
V = Vector

bpy.ops.wm.read_homefile(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.fbx(filepath=W + "/rider/manny.fbx")
sc.render.fps, sc.render.fps_base = FPS, 1.0
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
pb = arm.pose.bones
for b in pb:
    b.rotation_mode = "QUATERNION"
MW = arm.matrix_world
MWI = MW.inverted()


def wpos(b, tail=False):
    return MW @ (pb[b].tail if tail else pb[b].head)


def reset():
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


reset()
L = (wpos("upperarm_l") - wpos("upperarm_r")); L.z = 0; L.normalize()          # character's left
F = (wpos("ball_l") - wpos("foot_l")); F.z = 0; F.normalize()                   # forward
F = (F - L * F.dot(L)).normalized()
UP = V((0, 0, 1))
REST_PELVIS = MW @ pb["pelvis"].matrix
REST_FOOT = {s: (MW @ pb["foot_" + s].matrix) for s in ("l", "r")}
FOOT0 = {s: wpos("foot_" + s) for s in ("l", "r")}
ARM_LEN = (wpos("upperarm_l") - wpos("lowerarm_l")).length + (wpos("lowerarm_l") - wpos("hand_l")).length
print("AXES F", tuple(round(x, 3) for x in F), "L", tuple(round(x, 3) for x in L), "ARM", ARM_LEN)


def rot_about(b, axis, deg, pivot=None):
    M = MW @ pb[b].matrix
    piv = M.to_translation() if pivot is None else pivot
    Rm = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, V(axis).normalized()) @ Matrix.Translation(-piv)
    pb[b].matrix = MWI @ (Rm @ M)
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
    T = V(target)
    d = max(min((T - S).length, (a + b) * 0.995), abs(a - b) + 0.01)
    axis = (T - S).normalized()
    x = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - x * x, 0.0))
    bd = V(bend_dir)
    side = (bd - axis * bd.dot(axis))
    side = side.normalized() if side.length > 1e-4 else UP
    turn_bone(up, E - S, (S + axis * x + side * h) - S)
    E, Wp = wpos(lo), wpos(end)
    turn_bone(lo, Wp - E, S + axis * d - E)


def grip(side, amount, index=None):
    if amount <= 0.01 and not index:
        return
    k = (wpos("index_01_" + side) - wpos("pinky_01_" + side)).normalized()
    if side == "r":
        k = -k
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        a = amount if not (f == "index" and index is not None) else index
        for i, deg in ((1, 38), (2, 50), (3, 35)):
            n = "%s_%02d_%s" % (f, i, side)
            if n in pb and a > 0.01:
                rot_about(n, k, -deg * a * (0.5 if f == "thumb" else 1.0))


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def track(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0))
            return v0.lerp(v1, u) if isinstance(v0, Vector) else v0 + (v1 - v0) * u
    return keys[-1][1]


def B(f, l, z):
    """body-relative offset -> world vector"""
    return F * f + L * l + UP * z


# ------------------------------------------------------------------ one pose
def pose(t, length, g):
    """g: dict of channel functions of t -> values (all optional)"""
    reset()
    loop = 2 * math.pi * t / length
    sway = g.get("sway", 0.025) * math.sin(loop)                       # weight shift side to side
    drop = g.get("drop", lambda t: 0.0)(t) + 0.012 + 0.004 * math.sin(2 * loop)   # soft knees + breathing
    P = REST_PELVIS.to_translation() + L * sway - UP * drop + F * g.get("pfwd", lambda t: 0.0)(t)
    M = Matrix.Translation(P) @ Matrix.Rotation(math.radians(sway * 120), 4, F) @ REST_PELVIS.to_3x3().to_4x4()
    pb["pelvis"].matrix = MWI @ M
    bpy.context.view_layer.update()
    lean = g.get("lean", lambda t: 0.0)(t)
    tw = g.get("twist", lambda t: 0.0)(t)
    for b, s in (("spine_01", 0.2), ("spine_02", 0.25), ("spine_03", 0.25), ("spine_04", 0.15), ("spine_05", 0.15)):
        if b in pb:
            rot_about(b, L, lean * s)                                  # + lean = forward
            rot_about(b, F, -sway * 100 * s)                           # counter the hip tilt
            rot_about(b, UP, tw * s)
            rot_about(b, L, -0.8 * math.sin(2 * loop) * s)             # breathing
    yaw, pitch, tilt = g.get("head", lambda t: (0.0, 0.0, 0.0))(t)
    for b, s in (("neck_01", 0.4), ("neck_02", 0.2), ("head", 0.4)):
        if b in pb:
            rot_about(b, UP, yaw * s)
            rot_about(b, L, -pitch * s)
            rot_about(b, F, tilt * s)
    # legs stay planted
    for s in ("l", "r"):
        two_bone("foot_" + s, FOOT0[s], F * 1.0 + L * (0.12 if s == "l" else -0.12))
        Mf = MW @ pb["foot_" + s].matrix
        pb["foot_" + s].matrix = MWI @ (Matrix.Translation(Mf.to_translation()) @ REST_FOOT[s].to_3x3().to_4x4())
        bpy.context.view_layer.update()
    # arms
    hands = g.get("hands", lambda t: {})(t)
    for s in ("l", "r"):
        out = L * (1 if s == "l" else -1)
        sh = wpos("upperarm_" + s)
        relaxed = sh - UP * ARM_LEN * 0.96 + out * 0.07 + F * 0.03
        h = hands.get(s)
        if h is None:
            swing = 0.02 * math.sin(loop + (0 if s == "l" else math.pi))
            two_bone("hand_" + s, relaxed + F * swing, out * 0.6 - F * 0.4 - UP * 0.2)
            grip(s, 0.25)
            continue
        tgt, w, bend = h["at"], h.get("w", 1.0), h.get("bend", out * 0.8 - UP * 0.6)
        two_bone("hand_" + s, relaxed.lerp(tgt, w), bend)
        if "dir" in h and w > 0.3:                                     # where the fingers point
            hd = wpos("middle_01_" + s) - wpos("hand_" + s)
            turn_bone("hand_" + s, hd, hd.lerp(h["dir"], min(1.0, w)))
        if "palm" in h and w > 0.3:                                    # roll the palm about the finger axis
            hd = (wpos("middle_01_" + s) - wpos("hand_" + s)).normalized()
            rot_about("hand_" + s, hd, h["palm"] * w)
        grip(s, h.get("grip", 0.3) * w + 0.25 * (1 - w), h.get("index"))


# ------------------------------------------------------------------ anchors
HEAD0 = wpos("head")
CHEST = wpos("spine_05") if "spine_05" in pb else wpos("spine_04")
HIP = {s: wpos("thigh_" + s) for s in ("l", "r")}
SH = {s: wpos("upperarm_" + s) for s in ("l", "r")}


def env(t, a, b, fade=0.35):
    """0 -> 1 between a and b with soft edges"""
    return ease((t - a) / fade) * (1 - ease((t - b) / fade))


G = {}
G["A_NPC_Idle"] = (6.0, {"sway": 0.035,
                         "head": lambda t: (track([(0, 0), (1.5, 0), (2.3, 28), (3.4, 28), (4.2, -18), (5.2, -18), (6, 0)], t), 2.0, 0.0)})
G["A_NPC_Phone"] = (6.0, {
    "head": lambda t: (track([(0, -8), (2, 12), (4, -14), (6, -8)], t), 4.0, -9.0),
    "hands": lambda t: {
        "r": {"at": HEAD0 + B(0.03, -0.085, -0.01), "bend": B(0.1, -0.6, -1.0), "dir": B(0.0, 0.0, 1.0), "palm": 60, "grip": 0.55},
        "l": {"at": HIP["l"] + B(-0.02, 0.07, 0.10) if not (2.2 < t < 3.8) else HIP["l"].lerp(CHEST + B(0.32, 0.12, -0.12), env(t, 2.3, 3.6)),
              "bend": B(-0.6, 1.0, 0.0), "dir": B(0.0, -0.3, -1.0) if not (2.2 < t < 3.8) else B(1.0, 0.2, 0.0), "grip": 0.3,
              "w": 1.0}}})
G["A_NPC_Talk"] = (6.0, {
    "head": lambda t: (8 * math.sin(2 * math.pi * t / 3.0), 4 * math.sin(2 * math.pi * t / 0.9), 0.0),
    "lean": lambda t: 3.0,
    "hands": lambda t: {
        "r": {"at": CHEST + B(0.30, -0.16 + 0.05 * math.sin(2 * math.pi * t / 1.5), -0.22 + 0.08 * max(0, math.sin(2 * math.pi * t / 1.5))),
              "bend": B(-0.3, -1.0, -0.6), "dir": B(1.0, 0.0, 0.25), "palm": -50, "grip": 0.2, "w": 0.4 + 0.6 * env(t % 6, 0.3, 4.2, 0.6)},
        "l": {"at": CHEST + B(0.28, 0.15 + 0.04 * math.sin(2 * math.pi * t / 2.0 + 1), -0.25 + 0.06 * max(0, math.sin(2 * math.pi * t / 2.0 + 1))),
              "bend": B(-0.3, 1.0, -0.6), "dir": B(1.0, 0.0, 0.25), "palm": 50, "grip": 0.2, "w": 0.3 + 0.7 * env(t % 6, 1.4, 5.4, 0.6)}}})
G["A_NPC_Arms"] = (6.0, {
    "head": lambda t: (track([(0, 0), (1.8, 0), (2.6, -25), (3.8, -25), (4.6, 10), (6, 0)], t), 0.0, 0.0),
    "lean": lambda t: -3.0,
    "hands": lambda t: {
        "r": {"at": SH["l"] + B(0.12, -0.04, -0.20), "bend": B(0.2, -1.0, -0.7), "dir": B(-0.1, 1.0, 0.2), "grip": 0.5},
        "l": {"at": SH["r"] + B(0.10, 0.06, -0.24), "bend": B(0.2, 1.0, -0.7), "dir": B(-0.1, -1.0, 0.1), "grip": 0.5}}})
G["A_NPC_Wave"] = (2.4, {
    "head": lambda t: (0.0, -3.0, 6.0 * env(t, 0.3, 2.0)),
    "hands": lambda t: {
        "r": {"at": SH["r"] + B(0.22, -0.24 + 0.09 * math.sin(2 * math.pi * t / 0.55), 0.20), "w": env(t, 0.15, 2.1, 0.35),
              "bend": B(-0.2, -1.0, -0.8), "dir": B(0.05, -0.1 + 0.4 * math.sin(2 * math.pi * t / 0.55), 1.0), "palm": -80, "grip": 0.05}}})
G["A_NPC_Watch"] = (4.0, {
    "head": lambda t: (0.0, 28.0 * env(t, 0.7, 3.0, 0.4), 0.0),
    "hands": lambda t: {
        "l": {"at": CHEST + B(0.30, 0.02, -0.14), "w": env(t, 0.3, 3.2, 0.5), "bend": B(-0.3, 1.0, -0.8), "dir": B(0.2, -1.0, 0.0),
              "palm": 70, "grip": 0.4}}})
G["A_NPC_Cower"] = (2.0, {
    "sway": 0.01, "drop": lambda t: 0.20 + 0.01 * math.sin(2 * math.pi * t / 0.5), "lean": lambda t: 28.0, "pfwd": lambda t: -0.06,
    "head": lambda t: (6 * math.sin(2 * math.pi * t / 0.7), 22.0, 0.0),
    "hands": lambda t: {
        "r": {"at": HEAD0 + B(0.30, -0.07, -0.05) - UP * 0.25, "bend": B(-0.3, -1.0, -0.4), "dir": B(0.2, 0.3, 1.0), "palm": -40, "grip": 0.15},
        "l": {"at": HEAD0 + B(0.30, 0.07, -0.03) - UP * 0.25, "bend": B(-0.3, 1.0, -0.4), "dir": B(0.2, -0.3, 1.0), "palm": 40, "grip": 0.15}}})
G["A_NPC_Point"] = (3.0, {
    "head": lambda t: (-6.0 * env(t, 0.3, 2.6), -2.0, 0.0), "twist": lambda t: -8.0 * env(t, 0.3, 2.6),
    "hands": lambda t: {
        "r": {"at": SH["r"] + B(0.58, -0.12, 0.10), "w": env(t, 0.25, 2.5, 0.4), "bend": B(0.0, -1.0, -0.6),
              "dir": B(1.0, -0.15, 0.15), "palm": -80, "grip": 0.9, "index": 0.0}}})


def key_all(frame):
    for b in pb:
        b.keyframe_insert("location", frame=frame)
        b.keyframe_insert("rotation_quaternion", frame=frame)


acts = []
arm.animation_data_create()
for name, (length, g) in G.items():
    act = bpy.data.actions.new(name)
    arm.animation_data.action = act
    n = int(round(length * FPS))
    for f in list(range(0, n + 1, 2)) + ([n] if n % 2 else []):
        pose(f / FPS if f < n else length if name in ("A_NPC_Wave", "A_NPC_Watch", "A_NPC_Point") else 0.0, length, g)
        key_all(f)
    acts.append(act)

# previews: three views at a key moment
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 420, 560
sc.display.shading.light = "STUDIO"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
C0 = REST_PELVIS.to_translation() + UP * 0.1
MOM = {"A_NPC_Idle": 2.8, "A_NPC_Phone": 1.0, "A_NPC_Talk": 1.2, "A_NPC_Arms": 1.0, "A_NPC_Wave": 1.0,
       "A_NPC_Watch": 1.8, "A_NPC_Cower": 0.5, "A_NPC_Point": 1.4}
for act in acts:
    arm.animation_data.action = act
    sc.frame_set(int(MOM[act.name] * FPS))
    for tag, d in (("front", F * 3.2 + L * 0.8), ("side", -L * 3.2 + F * 0.6)):
        cam.location = C0 + d + UP * 0.25
        cam.rotation_euler = (C0 - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 50
        sc.render.filepath = OUT + "preview/%s_%s.png" % (act.name, tag)
        bpy.ops.render.render(write_still=True)

for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
for act in acts:
    arm.animation_data.action = act
    sc.frame_start, sc.frame_end = int(act.frame_range[0]), int(act.frame_range[1])
    bpy.ops.export_scene.fbx(filepath=OUT + act.name + ".fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, armature_nodetype="NULL")
print("GESTURES DONE", [a.name for a in acts])
