"""blender -b -P car_anims.py : the driver animations for the Lumen GT platform, on the UE mannequin (Manny).

A_GT_Enter  (3.9 s) walk up, open the driver door by its handle, turn, sit, swing the legs in, pull the door shut,
            hands to the wheel.  Played BACKWARDS it is the exit (push the door open, legs out, stand, close it).
A_GT_Sit    seated, hands at 10 and 2 (last frame of Enter).
A_GT_LookBack  seated, twisted to look out of the rear window over the right shoulder, right arm on the passenger seat.

Everything is choreographed in CAR space (metres, +X forward, +Y left, cabin floor z=0, ground z=-0.459) and turned
into mannequin space with BX.  The mannequin root stays at the origin = attach point A in the car (no root motion):
Unreal attaches the character to the car at A (written to attach.json in UE cm) and plays the sequence.
The door angle the hands follow is written to door_curve.json so the car's door bone moves with the hands exactly.
Outputs: work/car_anim/*.fbx, attach.json, door_curve.json, preview frames in work/car_anim/preview/."""
import bpy, os, json, math
from mathutils import Vector, Matrix, Quaternion

W = os.path.expanduser("~/Games/LumenNYC/work")
RIG = os.environ.get("LUMEN_RIG", W + "/rider/manny.fbx")      # LUMEN_RIG=.../vikas_body.fbx builds them on the hero's own MetaHuman body
SUF = os.environ.get("LUMEN_SUFFIX", "")                         # e.g. "_MH" -> A_GT_Enter_MH
OUT = W + "/car_anim/"
os.makedirs(OUT + "preview", exist_ok=True)
FPS = 30
ZG = -0.459                                   # ground in car space
A = Vector((0.17, 0.39, ZG))                  # attach point: under the seated hips
R = Matrix.Rotation(-math.pi / 2, 4, "Z")     # car +X (forward) -> mannequin -Y (forward)
BX = R @ Matrix.Translation(-A)               # car space -> mannequin space

bpy.ops.wm.read_homefile(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
bpy.ops.import_scene.fbx(filepath=RIG)
for _o in [o for o in bpy.data.objects if o.type == "MESH"][1:]:
    pass
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
manny_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=W + "/lumen_gt/LumenGT_LOD2.fbx")
car_objs = [o for o in bpy.data.objects if o not in before]
car_arm = [o for o in car_objs if o.type == "ARMATURE"][0]
car_mesh = [o for o in car_objs if o.type == "MESH"]
car_arm.matrix_world = BX @ car_arm.matrix_world
sc.render.fps, sc.render.fps_base = FPS, 1.0          # the FBX importer set the scene to the file's rate
bpy.context.view_layer.update()
pb = arm.pose.bones
for b in pb:
    b.rotation_mode = "QUATERNION"
MW = arm.matrix_world
MWI = MW.inverted()


def C(p):
    """car-space point -> mannequin world space"""
    return BX @ Vector(p)


def CD(d):
    """car-space direction -> mannequin world"""
    return (R.to_3x3() @ Vector(d)).normalized()


def wpos(b, tail=False):
    return MW @ (pb[b].tail if tail else pb[b].head)


def reset():
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


reset()
REST_FOOT = {s: (MW @ pb["foot_" + s].matrix).to_3x3() for s in ("l", "r")}
REST_PELVIS = MW @ pb["pelvis"].matrix                     # world rest matrix of the pelvis
PH = REST_PELVIS.to_translation().z                        # standing pelvis height above the feet
ANK = wpos("foot_l").z                                     # ankle height when standing
ARM_L = (wpos("upperarm_l") - wpos("lowerarm_l")).length + (wpos("lowerarm_l") - wpos("hand_l")).length
STAND = ZG + PH - 0.025                                    # car z of the pelvis when standing, knees soft
SEATZ = 0.215 + 0.085                                      # cushion rear top + hip joint above it
print("MEASURE", json.dumps({"PH": PH, "ANK": ANK, "ARM": ARM_L}))


# ------------------------------------------------------------------ helpers on the pose
def rot_about(b, axis, deg, pivot=None):
    M = MW @ pb[b].matrix
    piv = M.to_translation() if pivot is None else pivot
    Rm = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized()) @ Matrix.Translation(-piv)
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


FINGERS = ["index", "middle", "ring", "pinky"]


def grip(side, amount):
    """curl the fingers (amount 0..1) about the palm's knuckle line"""
    if amount <= 0.01:
        return
    k = (wpos("index_01_" + side) - wpos("pinky_01_" + side)).normalized()
    if side == "r":
        k = -k
    for f in FINGERS:
        for i, deg in ((1, 38), (2, 50), (3, 35)):
            n = "%s_%02d_%s" % (f, i, side)
            if n in pb:
                rot_about(n, k, -deg * amount)


# ------------------------------------------------------------------ choreography (car space)
def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def door_angle(t):
    """driver door angle in degrees: pulled open by the outside handle 0.45-1.05 s, pulled shut from inside 2.9-3.3 s"""
    if t < 0.45:
        return 0.0
    if t < 1.05:
        return 65.0 * ease((t - 0.45) / 0.60)
    if t < 2.9:
        return 65.0
    if t < 3.3:
        u = (t - 2.9) / 0.4
        return 65.0 * (1 - u * u)
    return 0.0


HINGE = Vector((0.98, 0.90))
HANDLE_D, HANDLE_Z = 0.70, 0.615          # flush handle at x 0.28 (0.70 behind the hinge), belt height


def door_point(phi, d, z, inner=False):
    a = math.radians(phi)
    p = HINGE + d * Vector((-math.cos(a), math.sin(a)))
    n = Vector((math.sin(a), math.cos(a)))            # door outer normal (points out of the car)
    p = p + n * (0.035 if not inner else -0.07)
    return Vector((p.x, p.y, z))


def lerp(a, b, u):
    return a + (b - a) * u


def track(keys, t):
    """keys: [(t, value)], eased between neighbours; value float or Vector"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0))
            return lerp(v0, v1, u) if not isinstance(v0, Vector) else v0.lerp(v1, u)
    return keys[-1][1]


V = Vector
# walk up beside the rear of the door facing forward, take the handle with the right hand, pull the door open while
# stepping forward with it, turn into the opening, right leg in, lower in head first, slide across, left leg in, sit
# square, reach out with the left hand and pull the door shut, both hands to the wheel.  Heading never turns outward.
# He stays OUTSIDE the door's swing (radius 0.98 m about the hinge) while it opens: the right hand pulls the handle
# to ~30 deg and lets go, the door swings on to 65, he leans back a little, then steps radially into the opening
# between the door and the body (well clear of the open door at 65 deg) and turns to sit.
PELVIS = [(0.0, V((-0.32, 1.40, STAND))), (0.45, V((-0.30, 1.40, STAND - 0.02))), (1.05, V((-0.36, 1.46, STAND - 0.02))),
          (1.50, V((0.20, 1.22, STAND - 0.03))), (1.95, V((0.22, 0.80, SEATZ + 0.12))), (2.45, V((0.18, 0.44, SEATZ + 0.01))),
          (2.7, V((0.17, 0.39, SEATZ))), (3.8, V((0.17, 0.39, SEATZ)))]
HEAD = [(0.0, -12.0), (0.45, -22.0), (1.05, -18.0), (1.45, -50.0), (1.95, -48.0), (2.45, -14.0), (2.7, 0.0), (3.8, 0.0)]
LEAN = [(0.0, 2.0), (0.45, 7.0), (1.05, 5.0), (1.45, 10.0), (1.95, 30.0), (2.45, 8.0), (2.7, -8.0), (3.0, -4.0),
        (3.3, -6.0), (3.8, -15.0)]
ROLL = [(0.0, 0.0), (2.75, 0.0), (3.0, 14.0), (3.3, 9.0), (3.6, 0.0), (3.8, 0.0)]   # + = lean out of the door
LOOK = [(0.0, -15.0), (0.3, -30.0), (1.05, -15.0), (1.5, -5.0), (2.75, 0.0), (2.95, 30.0), (3.35, 0.0), (3.8, 0.0)]


def foot_rest(P, H, side, fwd=0.04):
    """where a standing foot is planted under pelvis P facing heading H (car space)"""
    h = math.radians(H)
    f, l = Vector((math.cos(h), math.sin(h))), Vector((-math.sin(h), math.cos(h)))
    q = P.xy + f * fwd + l * (0.11 if side == "l" else -0.11)
    return Vector((q.x, q.y, ZG + ANK))


def at(keys, t):
    return track(keys, t)


PEDAL = {"r": V((0.85, 0.32, 0.17)), "l": V((0.79, 0.50, 0.09))}
R_IN = V((0.60, 0.58, 0.07))            # right foot planted in the footwell while sitting down
L_SILL = V((0.30, 1.14, ZG + 0.083))    # left foot beside the sill before it comes in
# steps: (t0, t1, foot, target, sill_arc)   target = key time to stand at, or a point
STEPS = [(0.30, 0.62, "r", 1.05, False), (0.50, 0.88, "l", 1.05, False),
         (1.05, 1.35, "r", V((0.12, 1.10, ZG + ANK)), False), (1.20, 1.52, "l", V((0.04, 1.36, ZG + ANK)), False),
         (1.52, 1.88, "r", R_IN, True), (1.62, 1.92, "l", L_SILL, False),
         (2.05, 2.60, "l", PEDAL["l"], True), (2.20, 2.62, "r", PEDAL["r"], False)]


def foot_target(side, t):
    pos = foot_rest(at(PELVIS, 0.0), at(HEAD, 0.0), side)
    for t0, t1, s, tgt, arc in STEPS:
        if s != side or t < t0:
            continue
        dest = tgt if isinstance(tgt, Vector) else foot_rest(at(PELVIS, tgt), at(HEAD, tgt), side)
        if t >= t1:
            pos = dest
            continue
        u = ease((t - t0) / (t1 - t0))
        if arc:                                          # over the sill: quadratic arc through a raised mid point
            mid = Vector(((pos.x + dest.x) / 2 + 0.05, 0.93, 0.32))
            return (1 - u) ** 2 * pos + 2 * u * (1 - u) * mid + u * u * dest
        return pos.lerp(dest, u) + Vector((0, 0, (0.09 if dest.z < 0 else 0.06) * math.sin(math.pi * u)))
    return pos


def wheel_point(clock_deg):
    """steering wheel rim point; clock angle from 12 o'clock, + towards the driver's left (car +Y)"""
    c, R_rim = V((0.621, 0.39, 0.584)), 0.188
    u, v = V((0, 1, 0)), V((0.405, 0, 0.914))
    a = math.radians(clock_deg)
    return c + R_rim * (math.sin(a) * u + math.cos(a) * v) + V((-0.914, 0, 0.405)) * 0.02


def hand_targets(t):
    """{side: (kind, car point, weight, _, grip)}; (None, 0) = relaxed hanging arm"""
    out = {"l": (None, 0.0), "r": (None, 0.0)}
    # right hand: the outside handle, held while the door swings open, let go; then the wheel at 2 o'clock
    if t < 0.75:
        handle = door_point(door_angle(t), HANDLE_D, HANDLE_Z)
        if t < 0.45:
            out["r"] = ("reach", handle, ease((t - 0.05) / 0.40), 0.0, (t - 0.32) / 0.13)
        else:
            out["r"] = ("hold", handle, 1.0, 0.0, 1.0)
    elif t < 1.05:
        # lets go at ~30 deg, the door swings on by itself
        out["r"] = ("release", door_point(door_angle(0.75), HANDLE_D, HANDLE_Z), 1 - ease((t - 0.75) / 0.3), 0.0, 0.0)
    elif 1.75 <= t < 2.3:
        # steadies himself on the seat cushion edge while lowering in
        out["r"] = ("reach", V((0.30, 0.20, 0.30)), ease((t - 1.75) / 0.25) * (1 - ease((t - 2.15) / 0.15)), 0.0, 0.0)
    elif t >= 2.55:
        out["r"] = ("reach", wheel_point(-60), ease((t - 2.55) / 0.40), 0.0, (t - 2.8) / 0.2)
    # left hand: on the roof edge while ducking in, then out to the door's inside pull, then 10 o'clock
    if 1.55 <= t < 2.3:
        w = ease((t - 1.55) / 0.25) * (1 - ease((t - 2.1) / 0.2))
        out["l"] = ("hold", V((0.30, 0.86, 0.98)), w, 0.0, 0.6)
    elif 2.75 <= t < 3.32:
        phi = min(door_angle(t), 25.0)
        p = door_point(phi, 0.62, 0.42, inner=True)
        w = ease((t - 2.75) / 0.25)
        out["l"] = ("hold" if door_angle(t) <= 25 else "reach", p, w, 0.0, 1.0 if door_angle(t) <= 25 else 0.3)
    elif t >= 3.32:
        out["l"] = ("reach", wheel_point(60), ease((t - 3.32) / 0.38), 0.0, (t - 3.55) / 0.2)
    return out

# ------------------------------------------------------------------ build a pose at time t
def side_axis(H):
    h = math.radians(H)
    return CD((-math.sin(h), math.cos(h), 0))          # character's left, mannequin world


def fwd_axis(H):
    h = math.radians(H)
    return CD((math.cos(h), math.sin(h), 0))


def relaxed_hand(side):
    sh = wpos("upperarm_" + side)
    return sh + V((0, 0, -ARM_L * 0.97))


def pose_at(t, extra=None):
    reset()
    P, H, lean, roll, look = at(PELVIS, t), at(HEAD, t), at(LEAN, t), at(ROLL, t), at(LOOK, t)
    if extra:
        P, H, lean, roll, look = extra.get("P", P), extra.get("H", H), extra.get("lean", lean), extra.get("roll", roll), extra.get("look", look)
    # pelvis: translate + yaw (car heading) + lean back/forward about the character's left axis
    Pm = C(P)
    rest_rot = REST_PELVIS.to_3x3().to_4x4()
    M = Matrix.Translation(Pm) @ Matrix.Rotation(math.radians(H), 4, "Z") @ rest_rot
    pb["pelvis"].matrix = MWI @ M
    bpy.context.view_layer.update()
    seated = P.z < STAND - 0.15
    # sitting: pelvis rolls back (thighs come up via IK), spine carries the lean
    rot_about("pelvis", side_axis(H), -(18.0 if seated else 0.0) * min(1.0, (STAND - P.z) / (STAND - SEATZ)) + lean * 0.3)
    for b, share in (("spine_01", 0.25), ("spine_02", 0.25), ("spine_03", 0.2)):
        rot_about(b, side_axis(H), lean * share)
        rot_about(b, fwd_axis(H), -roll * 0.33)
    for b, share in (("spine_03", 0.25), ("spine_04", 0.25), ("neck_01", 0.25), ("head", 0.25)):
        if extra and "twist" in extra and b in ("spine_03", "spine_04"):
            rot_about(b, (0, 0, 1), extra["twist"] * 0.5)
        rot_about(b, (0, 0, 1), look * share)
    rot_about("head", side_axis(H + look), -lean * 0.25)         # keep the eyes level-ish
    # legs
    fwd = fwd_axis(H)
    for s in ("l", "r"):
        ft = C(foot_target(s, t)) if not (extra and "feet" in extra) else C(extra["feet"][s])
        two_bone("foot_" + s, ft, fwd * 1.0 + V((0, 0, 0.4)) + side_axis(H) * (0.15 if s == "l" else -0.15))
        # foot: its rest (flat) orientation turned to the heading; toes up on the pedals, a little down in the air
        M = MW @ pb["foot_" + s].matrix
        rot = Matrix.Rotation(math.radians(H), 3, "Z") @ REST_FOOT[s]
        pb["foot_" + s].matrix = MWI @ (Matrix.Translation(M.to_translation()) @ rot.to_4x4())
        bpy.context.view_layer.update()
        fz = (C(foot_target(s, t)) if not (extra and "feet" in extra) else C(extra["feet"][s])).z
        if seated and fz > C((0, 0, 0)).z - 0.02:
            rot_about("foot_" + s, side_axis(H), -22.0 if s == "r" else -12.0)
        elif fz > C((0, 0, ZG + ANK + 0.04)).z:
            rot_about("foot_" + s, side_axis(H), 12.0)
    # arms
    hts = hand_targets(t) if not extra else extra.get("hands", hand_targets(t))
    for s in ("l", "r"):
        ht = hts[s]
        out_dir = side_axis(H) * (1.0 if s == "l" else -1.0)
        bend = out_dir * 0.8 + V((0, 0, -0.6)) - fwd * 0.3
        rel = relaxed_hand(s)
        if ht[0] is None:
            two_bone("hand_" + s, rel + fwd * 0.04 + out_dir * 0.06, bend)
            continue
        kind, p, w, _, g = ht
        tgt = C(p)
        if kind == "release":
            tgt = tgt.lerp(rel, 1 - w)
        else:
            tgt = rel.lerp(tgt, w)
        two_bone("hand_" + s, tgt, bend)
        hand_dir = (wpos("middle_01_" + s) - wpos("hand_" + s))
        if kind in ("hold", "reach") and w > 0.5:
            fdir = (tgt - wpos("lowerarm_" + s)).normalized()
            turn_bone("hand_" + s, hand_dir, hand_dir.lerp(fdir + V((0, 0, 0.15)), min(1.0, (w - 0.5) * 2)))
        grip(s, max(0.0, min(1.0, g)) if kind != "release" else 0.0)


def key_all(frame):
    for b in pb:
        b.keyframe_insert("location", frame=frame)
        b.keyframe_insert("rotation_quaternion", frame=frame)


def make_action(name, frames, fn):
    arm.animation_data_create()
    act = bpy.data.actions.new(name)
    arm.animation_data.action = act
    for f in frames:
        fn(f)
        key_all(f)
    return act


T_END = 3.8
N = int(round(T_END * FPS))
STEP = 2
enter = make_action("A_GT_Enter" + SUF, list(range(0, N + 1, STEP)) + ([N] if N % STEP else []), lambda f: pose_at(f / FPS))
sit = make_action("A_GT_Sit" + SUF, [0, 1], lambda f: pose_at(T_END))
LB = {"twist": -42.0, "look": -55.0, "lean": -6.0, "roll": 0.0, "P": V((0.17, 0.39, SEATZ)), "H": 0.0,
      "hands": {"l": ("hold", wheel_point(0), 1.0, 0.0, 1.0), "r": ("hold", V((0.02, -0.30, 0.83)), 1.0, 0.0, 0.6)},
      "feet": {"l": PEDAL["l"], "r": PEDAL["r"]}}
look = make_action("A_GT_LookBack" + SUF, [0, 1], lambda f: pose_at(T_END, LB))

# ------------------------------------------------------------------ getting OUT (its own choreography, not Enter reversed)
# push the door open from inside with the left hand, left leg out, slide and duck out steadying on the roof edge,
# stand, turn towards the back of the car walking forwards and push the door shut with the right hand.
EX_END = 3.6
def door_angle_exit(t):
    if t < 0.3:
        return 0.0
    if t < 0.85:
        return 65.0 * ease((t - 0.3) / 0.55)
    if t < 2.5:
        return 65.0
    if t < 3.05:
        u = (t - 2.5) / 0.55
        return 65.0 * (1 - ease(u))
    return 0.0


EX_PELVIS = [(0.0, V((0.17, 0.39, SEATZ))), (0.9, V((0.17, 0.40, SEATZ))), (1.4, V((0.20, 0.62, SEATZ + 0.04))),
             (1.9, V((0.22, 0.95, SEATZ + 0.15))), (2.35, V((0.18, 1.30, STAND - 0.06))), (2.6, V((0.12, 1.42, STAND - 0.02))),
             (3.1, V((0.02, 1.55, STAND - 0.02))), (3.6, V((-0.05, 1.62, STAND)))]
EX_HEAD = [(0.0, 0.0), (0.9, 10.0), (1.4, 40.0), (1.9, 70.0), (2.35, 90.0), (2.6, 110.0), (3.1, 150.0), (3.6, 160.0)]
EX_LEAN = [(0.0, -15.0), (0.5, -8.0), (1.4, 10.0), (1.9, 30.0), (2.35, 12.0), (2.7, 4.0), (3.6, 2.0)]
EX_ROLL = [(0.0, 0.0), (0.3, 8.0), (0.85, 10.0), (1.2, 0.0), (3.6, 0.0)]
EX_LOOK = [(0.0, 0.0), (0.3, 30.0), (0.9, 25.0), (1.9, 0.0), (2.6, -10.0), (3.0, -25.0), (3.6, 0.0)]
OUT_L = V((0.08, 1.24, ZG + ANK))
OUT_R = V((0.32, 1.20, ZG + ANK))


def foot_target_exit(side, t):
    steps = [(0.9, 1.45, "l", OUT_L, True), (1.6, 2.25, "r", OUT_R, True),
             (2.55, 2.9, "l", 3.1, False), (2.8, 3.25, "r", 3.6, False), (3.2, 3.55, "l", 3.6, False)]
    pos = V(PEDAL[side])
    for t0, t1, s_, tgt, arc in steps:
        if s_ != side or t < t0:
            continue
        dest = tgt if isinstance(tgt, Vector) else foot_rest(at(EX_PELVIS, tgt), at(EX_HEAD, tgt), side)
        if t >= t1:
            pos = dest
            continue
        u = ease((t - t0) / (t1 - t0))
        if arc:
            mid = Vector(((pos.x + dest.x) / 2 + 0.05, 0.93, 0.32))
            return (1 - u) ** 2 * pos + 2 * u * (1 - u) * mid + u * u * dest
        return pos.lerp(dest, u) + Vector((0, 0, 0.07 * math.sin(math.pi * u)))
    return pos


def hand_targets_exit(t):
    out = {"l": (None, 0.0), "r": (None, 0.0)}
    # left: wheel -> inside door pull, pushes the door open -> roof edge while ducking out
    if t < 0.25:
        out["l"] = ("hold", wheel_point(60), 1.0, 0.0, 1.0)
    elif t < 1.0:
        phi = door_angle_exit(t)
        out["l"] = ("hold", door_point(min(phi, 60.0), 0.62, 0.42, inner=True), min(1.0, (t - 0.1) / 0.2), 0.0, 0.8)
    elif 1.35 <= t < 2.3:
        out["l"] = ("hold", V((0.30, 0.86, 0.98)), ease((t - 1.35) / 0.25) * (1 - ease((t - 2.05) / 0.25)), 0.0, 0.6)
    # right: wheel -> seat edge to push up -> outside of the door edge, pushes it shut
    if t < 0.45:
        out["r"] = ("hold", wheel_point(-60), 1.0 - ease((t - 0.25) / 0.2), 0.0, 1.0)
    elif 1.2 <= t < 2.0:
        out["r"] = ("reach", V((0.30, 0.20, 0.30)), ease((t - 1.2) / 0.25) * (1 - ease((t - 1.8) / 0.2)), 0.0, 0.0)
    elif 2.35 <= t < 3.25:
        phi = door_angle_exit(t)
        w = ease((t - 2.35) / 0.2) * (1 - ease((t - 3.05) / 0.2))
        out["r"] = ("hold", door_point(phi, 0.55, 0.80), w, 0.0, 0.2)
    return out


_saved = (PELVIS, HEAD, LEAN, ROLL, LOOK, foot_target, hand_targets)
PELVIS, HEAD, LEAN, ROLL, LOOK, foot_target, hand_targets = EX_PELVIS, EX_HEAD, EX_LEAN, EX_ROLL, EX_LOOK, foot_target_exit, hand_targets_exit
NX = int(round(EX_END * FPS))
exit_act = make_action("A_GT_Exit" + SUF, list(range(0, NX + 1, STEP)) + ([NX] if NX % STEP else []), lambda f: pose_at(f / FPS))
PELVIS, HEAD, LEAN, ROLL, LOOK, foot_target, hand_targets = _saved
json.dump({"fps": FPS, "length": EX_END, "door_front_l_deg": [[round(f / FPS, 3), round(door_angle_exit(f / FPS), 2)] for f in range(0, NX + 1)],
           "end_car_space": [-0.05, 1.62, 160.0]}, open(OUT + "door_curve_exit.json", "w"))


# door curve + attach for Unreal
json.dump({"fps": FPS, "length": T_END, "door_front_l_deg": [[round(f / FPS, 3), round(door_angle(f / FPS), 2)] for f in range(0, N + 1)]},
          open(OUT + "door_curve.json", "w"))
att = {"root_in_car_ue_cm": [A.x * 100, -A.y * 100, A.z * 100], "yaw_ue": 0.0, "length_s": T_END}
json.dump(att, open(OUT + "attach.json", "w"), indent=1)


# ------------------------------------------------------------------ previews: car door follows the curve
def set_door(phi):
    cb = car_arm.pose.bones.get("door_front_l")
    if cb is None:
        return
    cb.rotation_mode = "XYZ"
    cb.rotation_euler = (0, math.radians(phi) * DOOR_SIGN, 0)
    bpy.context.view_layer.update()


# which sign opens the door outwards? test the rear edge
DOOR_SIGN = 1.0
def _door_rear_y():
    m = [o for o in car_mesh][0]
    dg = bpy.context.evaluated_depsgraph_get()
    me = m.evaluated_get(dg).to_mesh()
    vg = m.vertex_groups.get("door_front_l")
    best = None
    if vg:
        for v in me.vertices:
            for g in v.groups:
                if g.group == vg.index and g.weight > 0.9:
                    w = BX.inverted() @ (m.matrix_world @ v.co)
                    if best is None or w.x < best.x:
                        best = w.copy()
    m.evaluated_get(dg).to_mesh_clear()
    return best.y if best else 0.0
set_door(30)
y1 = _door_rear_y()
set_door(0)
y0 = _door_rear_y()
if y1 < y0:
    DOOR_SIGN = -1.0
print("DOORSIGN", DOOR_SIGN, y0, y1)
json.dump({"door_front_l_sign_blender_localY": DOOR_SIGN}, open(OUT + "door_sign.json", "w"))

sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 640, 480
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "OBJECT"
sc.display.shading.show_xray = True
sc.display.shading.xray_alpha = 0.55
for o in car_mesh:
    o.color = (0.25, 0.3, 0.38, 1)
for o in manny_meshes:
    o.color = (0.95, 0.55, 0.3, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam


def shoot(name, cpos, look_at, lens=28):
    cam.location = C(cpos)
    cam.data.lens = lens
    cam.rotation_euler = (C(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = OUT + "preview/" + name + ".png"
    bpy.ops.render.render(write_still=True)


arm.animation_data.action = enter
for tt in (0.0, 0.45, 0.8, 1.05, 1.45, 1.75, 1.95, 2.2, 2.45, 2.8, 3.1, 3.3, 3.8):
    sc.frame_set(int(round(tt * FPS)))
    set_door(door_angle(tt))
    shoot("enter_%04d_side" % int(tt * 100), (0.2, 4.2, 0.9), (0.2, 0.7, 0.2))
    shoot("enter_%04d_top" % int(tt * 100), (0.25, 0.9, 4.0), (0.25, 0.8, 0.0), lens=22)
arm.animation_data.action = exit_act
for tt in (0.0, 0.6, 1.2, 1.7, 2.2, 2.6, 3.0, 3.6):
    sc.frame_set(int(round(tt * FPS)))
    set_door(door_angle_exit(tt))
    shoot("exit_%04d_side" % int(tt * 100), (0.2, 4.2, 0.9), (0.2, 0.7, 0.2))
for nm, act in (("sit", sit), ("lookback", look)):
    arm.animation_data.action = act
    sc.frame_set(0)
    set_door(0)
    shoot(nm + "_in", (1.05, -0.25, 0.75), (0.15, 0.39, 0.55), lens=20)
    shoot(nm + "_side", (0.2, 3.0, 0.6), (0.2, 0.39, 0.4))

# ------------------------------------------------------------------ export (armature only + one action each)
for o in bpy.context.selected_objects:
    o.select_set(False)
for o in car_objs:
    bpy.data.objects.remove(o, do_unlink=True)
arm.select_set(True)
for o in manny_meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
for act in (enter, sit, look, exit_act):
    arm.animation_data.action = act
    sc.frame_start, sc.frame_end = int(act.frame_range[0]), int(act.frame_range[1])
    bpy.ops.export_scene.fbx(filepath=OUT + act.name + ".fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, armature_nodetype="NULL")
print("CARANIM DONE", json.dumps(att))
