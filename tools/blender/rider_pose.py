"""blender -b -P rider_pose.py : seat the UE mannequin on the motorbike, bake a riding pose, export it as an FBX animation.
The mannequin stays at the origin (so the animation is clean for Unreal); the bike is moved under it.
Writes work/rider/A_Ride.fbx, work/rider/attach.json (where the character root sits in bike space, UE cm) and a preview."""
import bpy, os, json, math
from mathutils import Vector, Matrix, Euler

W = os.path.expanduser("~/Games/LumenNYC/work")
SHOT = os.path.expanduser("~/Games/LumenCity/shots/")
bpy.ops.wm.read_homefile(use_empty=True)
bpy.ops.import_scene.fbx(filepath=W + "/rider/manny.fbx")
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
manny_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
mid = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=W + "/bike/body.glb")
bike = [o for o in bpy.data.objects if o not in mid and o.type == "MESH"]
for f in ("wheel_F", "wheel_R"):
    m2 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=W + "/bike/%s.glb" % f)
    js = json.load(open(W + "/bike/bike.json"))
    for o in bpy.data.objects:
        if o not in m2 and o.type == "MESH":
            c = js[f[-1]]["axle"]
            o.location = Vector(c)
            bike.append(o)
bpy.context.view_layer.update()


def bike_ray(origin, d):
    best = None
    for o in bike:
        inv = o.matrix_world.inverted()
        lo = inv @ Vector(origin)
        ld = (inv.to_3x3() @ Vector(d)).normalized()
        ok, loc, n, i = o.ray_cast(lo, ld)
        if ok:
            w = o.matrix_world @ loc
            dist = (w - Vector(origin)).length
            if best is None or dist < best[0]:
                best = (dist, w)
    return best[1] if best else None


# ---- measure the bike in its own space (x forward, y left, ground 0)
tops = {}
for i in range(-60, 61):
    x = i / 100.0
    p = bike_ray((x, 0, 3), (0, 0, -1))
    if p:
        tops[x] = p.z
# saddle: lowest top point behind the tank (rear half, above 0.7 m)
rear = {x: z for x, z in tops.items() if -0.55 < x < 0.05 and z > 0.7}
seat_x = min(rear, key=lambda x: rear[x]) if rear else -0.3
seat_z = rear.get(seat_x, 0.85)
# grips: the widest points of the handlebar region
grip = None
for i in range(15, 70, 2):
    x = i / 100.0
    for k in range(90, 125, 2):
        z = k / 100.0
        p = bike_ray((x, 2.0, z), (0, -1, 0))
        if p and (grip is None or p.y > grip.y):
            grip = p
if grip is None or grip.z > 1.16:
    grip = Vector((0.33, 0.31, 1.08))
# pegs: bike width low down, a little ahead of the saddle
peg_x = seat_x + 0.22
pw = bike_ray((peg_x, 2.0, 0.40), (0, -1, 0))
peg = Vector((peg_x, (pw.y if pw else 0.15) + 0.07, 0.40))
meas = {"seat": [seat_x, seat_z], "grip": list(grip), "peg": list(peg), "tops": {str(k): round(v, 3) for k, v in sorted(tops.items())[::10]}}

# ---- move the bike under the mannequin. Mannequin faces -Y; bike faces +X -> rotate bike -90 deg about Z.
pelvis_rest = arm.matrix_world @ arm.pose.bones["pelvis"].head
R = Matrix.Rotation(-math.pi / 2, 4, "Z")
seat_w = R @ Vector((seat_x + 0.06, 0, seat_z))
T = Matrix.Translation(Vector((pelvis_rest.x - seat_w.x, pelvis_rest.y - seat_w.y, pelvis_rest.z - 0.11 - seat_w.z)))
BX = T @ R                                   # bike space -> mannequin space
for o in bike:
    o.matrix_world = BX @ o.matrix_world


def to_m(p):
    return BX @ Vector(p)


# ---- IK targets
def empty(name, loc):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    return e


# rider's left is the bike's +Y
tgt = {
    "hand_l": empty("t_hand_l", to_m((grip.x - 0.03, grip.y - 0.04, grip.z))),
    "hand_r": empty("t_hand_r", to_m((grip.x - 0.03, -grip.y + 0.04, grip.z))),
    "foot_l": empty("t_foot_l", to_m((peg.x, peg.y, peg.z + 0.06))),
    "foot_r": empty("t_foot_r", to_m((peg.x, -peg.y, peg.z + 0.06))),
}
pole = {
    "hand_l": empty("p_elbow_l", to_m((seat_x, 0.9, 1.0))),
    "hand_r": empty("p_elbow_r", to_m((seat_x, -0.9, 1.0))),
    "foot_l": empty("p_knee_l", to_m((peg.x + 0.8, 0.45, 1.0))),
    "foot_r": empty("p_knee_r", to_m((peg.x + 0.8, -0.45, 1.0))),
}
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
pb = arm.pose.bones
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()


def bend_forward(bone, deg):
    """rotate a pose bone about the world X axis (pitch the torso towards -Y)."""
    b = pb[bone]
    M = arm.matrix_world @ b.matrix
    piv = M.to_translation()
    rot = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, "X") @ Matrix.Translation(-piv)
    b.matrix = arm.matrix_world.inverted() @ (rot @ M)
    bpy.context.view_layer.update()


LIMB = {"hand_l": ("upperarm_l", "lowerarm_l"), "hand_r": ("upperarm_r", "lowerarm_r"),
        "foot_l": ("thigh_l", "calf_l"), "foot_r": ("thigh_r", "calf_r")}


def wpos(b):
    return arm.matrix_world @ pb[b].head


def rotate_bone_world(b, frm, to):
    """rotate pose bone b about its head so world direction frm turns into to."""
    q = frm.normalized().rotation_difference(to.normalized())
    M = arm.matrix_world @ pb[b].matrix
    piv = M.to_translation()
    R = Matrix.Translation(piv) @ q.to_matrix().to_4x4() @ Matrix.Translation(-piv)
    pb[b].matrix = arm.matrix_world.inverted() @ (R @ M)
    bpy.context.view_layer.update()


def two_bone(end, target, bend_dir):
    up, lo = LIMB[end]
    S, E, W = wpos(up), wpos(lo), wpos(end)
    a, b = (E - S).length, (W - E).length
    T = Vector(target)
    d = min((T - S).length, (a + b) * 0.999)
    axis = (T - S).normalized()
    # elbow/knee position: along axis by x, offset towards bend_dir by h
    x = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - x * x, 0.0))
    side = (Vector(bend_dir) - axis * Vector(bend_dir).dot(axis)).normalized()
    E2 = S + axis * x + side * h
    rotate_bone_world(up, E - S, E2 - S)
    E, W = wpos(lo), wpos(end)
    rotate_bone_world(lo, W - E, S + axis * d - E)



def rot_world(bone, axis, deg):
    b = pb[bone]
    M = arm.matrix_world @ b.matrix
    piv = M.to_translation()
    R = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-piv)
    b.matrix = arm.matrix_world.inverted() @ (R @ M)
    bpy.context.view_layer.update()


def grip(side):
    """close the fingers round the grip"""
    k = (wpos("index_01_" + side) - wpos("pinky_01_" + side)).normalized()
    if side == "r":
        k = -k
    for f in ("index", "middle", "ring", "pinky"):
        for i, deg in ((1, 40), (2, 55), (3, 35)):
            n = "%s_%02d_%s" % (f, i, side)
            if n in pb:
                rot_world(n, k, -deg)
    if "thumb_02_" + side in pb:
        rot_world("thumb_02_" + side, k, -25)


def pose_frame(ph):
    """one frame of the riding loop; ph 0..1.  Base racing crouch, breathing, a slow look around, the torso
    rocking with the engine and the road; hands stay on the grips and feet on the pegs (IK every frame)."""
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    s1, s2 = math.sin(2 * math.pi * ph), math.sin(4 * math.pi * ph + 0.7)
    breathe = 1.2 * s2
    for b, d in (("spine_01", 10), ("spine_02", 12 + breathe), ("spine_03", 12 - breathe * 0.5), ("spine_04", 6)):
        if b in pb:
            bend_forward(b, d)
    # torso rock (roll about the forward axis -Y) and a little twist
    for b, d in (("spine_02", 1.6 * s1), ("spine_03", 1.2 * s1)):
        rot_world(b, (0, 1, 0), d)
    rot_world("spine_04", (0, 0, 1), 2.5 * s1)
    for b, d in (("neck_01", -14), ("head", -18)):
        if b in pb:
            bend_forward(b, d)
    # look around: mostly ahead, a glance to each side over the loop
    look = 14.0 * math.sin(2 * math.pi * ph) ** 3
    rot_world("neck_01", (0, 0, 1), look * 0.4)
    rot_world("head", (0, 0, 1), look * 0.6)
    two_bone("foot_l", tgt["foot_l"].location, (0.25, -1.0, 0.2))
    two_bone("foot_r", tgt["foot_r"].location, (-0.25, -1.0, 0.2))
    for sd in ("l", "r"):        # feet flat on the pegs (their standing orientation), toes a touch down
        M = arm.matrix_world @ pb["foot_" + sd].matrix
        pb["foot_" + sd].matrix = arm.matrix_world.inverted() @ (Matrix.Translation(M.to_translation()) @ REST_FOOT[sd].to_4x4())
        bpy.context.view_layer.update()
        rot_world("foot_" + sd, (1, 0, 0), 8)
    two_bone("hand_l", tgt["hand_l"].location, (0.9, 0.3, -0.6))
    two_bone("hand_r", tgt["hand_r"].location, (-0.9, 0.3, -0.6))
    # wrists: knuckles forward-up over the bar
    for sd in ("l", "r"):
        d = wpos("middle_01_" + sd) - wpos("hand_" + sd)
        rotate_bone_world("hand_" + sd, d, Vector((0.0, -1.0, 0.25)) + Vector((0.25 if sd == "l" else -0.25, 0, 0)))
        grip(sd)


for b in pb:
    b.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
REST_FOOT = {sd: (arm.matrix_world @ pb["foot_" + sd].matrix).to_3x3() for sd in ("l", "r")}
sc = bpy.context.scene
sc.render.fps = 30
for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
for b in pb:
    b.rotation_mode = "QUATERNION"
LOOP = 60
for f in range(1, LOOP + 2, 2):
    pose_frame((f - 1) / LOOP)
    for b in pb:
        b.keyframe_insert("location", frame=f)
        b.keyframe_insert("rotation_quaternion", frame=f)
sc.frame_start, sc.frame_end = 1, LOOP + 1
bpy.context.view_layer.update()
dbg = {e: [[round(v, 3) for v in arm.matrix_world @ pb[e].head], [round(v, 3) for v in tgt[e].location]] for e in tgt}
print("IKDBG " + json.dumps(dbg))
if arm.animation_data and arm.animation_data.action:
    arm.animation_data.action.name = "A_Ride"

# ---- preview render (workbench)
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 960, 720
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "OBJECT"
for o in bike:
    o.color = (0.2, 0.2, 0.25, 1)
for o in manny_meshes:
    o.color = (0.85, 0.6, 0.4, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
centre = Vector((pelvis_rest.x, pelvis_rest.y, 0.8))
shots = {}
for name, off in (("side", Vector((3.6, 0, 0.3))), ("front", Vector((1.5, -3.2, 0.5)))):
    cam.location = centre + off
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.frame_set(1)
    sc.render.filepath = SHOT + "rider_%s.png" % name
    bpy.ops.render.render(write_still=True)

# ---- export the animation
for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
for o in manny_meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=W + "/rider/A_Ride.fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                         add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                         bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, armature_nodetype="NULL")

# where the character root sits in bike space (UE cm; UE y = -blender y)
root_b = BX.inverted() @ Vector((0, 0, 0))
att = {"root_in_bike_ue": [root_b.x * 100, -root_b.y * 100, root_b.z * 100], "measure": meas}
json.dump(att, open(W + "/rider/attach.json", "w"), indent=1)
print("RIDER " + json.dumps(att))
