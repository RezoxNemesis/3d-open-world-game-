"""blender -b -P india_fleet.py -- <out_dir>
Lumen City street vehicles of an Indian coastal city, same 7 slots as the traffic fleet (TC_Paint is tinted per
vehicle in Unreal): Auto (auto-rickshaw: three wheels, canvas hood, open sides), KaaliPeeli (rounded classic taxi:
black body, roof in the paint colour), Tempo (three-wheel cargo carrier with an open bed).
Origin on the ground under the centre, +X forward, metres (FBX converts to cm). Writes SM_TC_<Name>.fbx + india.png."""
import bpy, math, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import traffic_fleet as tf

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)


def cyl(c, r, depth, mat, mats, rot=(0, 0, 0), v=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=depth, location=c, rotation=rot)
    o = bpy.context.object
    o.data.materials.append(mats[mat])
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def tyre(x, y, r, w, mats):
    return tf.wheel(x, y, r, w, mats)


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = "SM_TC_" + name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def auto(mats):
    """auto-rickshaw, 2.75 m long, 1.35 m wide, 1.78 m tall"""
    L = 2.75
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    o = []
    # lower tub: wide at the rear seat, narrowing to the nose
    o.append(tf.loft(sh([(0.0, 0.6, 0.3, 0.72), (0.15, 0.66, 0.26, 0.8), (1.45, 0.66, 0.26, 0.8), (2.05, 0.5, 0.26, 0.78),
                          (2.5, 0.3, 0.24, 0.9), (2.75, 0.22, 0.3, 1.0)]), "tub", "TC_Paint", mats, sq=0.35))
    # front cowl up to the windscreen, with the headlight on its nose
    o.append(tf.loft(sh([(2.15, 0.42, 0.78, 0.82), (2.35, 0.4, 0.78, 1.12), (2.6, 0.24, 0.8, 1.05), (2.72, 0.16, 0.85, 0.98)]),
                     "cowl", "TC_Paint", mats, sq=0.35))
    o.append(cyl((L / 2 + 0.02, 0, 0.92), 0.075, 0.06, "TC_Head", mats, rot=(0, math.pi / 2, 0)))
    # canvas hood: rounded roof from the back to over the driver, black
    o.append(tf.loft(sh([(0.05, 0.62, 1.05, 1.62), (0.15, 0.69, 1.5, 1.76), (2.15, 0.69, 1.55, 1.78), (2.42, 0.6, 1.5, 1.68)]),
                     "hood", "TC_Black", mats, sq=0.25))
    # windscreen, slightly raked
    ws = tf.box((L / 2 - 0.42, 0, 1.3), (0.025, 1.02, 0.42), "TC_Glass", mats, rot_y=-0.12)
    o.append(ws)
    # roof posts (four, chrome) and the rear seat
    for x in (0.25, 2.25):
        for s in (1, -1):
            o.append(cyl((x - L / 2, s * 0.63, 1.15), 0.02, 0.8, "TC_Metal", mats))
    o.append(tf.box((0.55 - L / 2, 0, 0.92), (0.45, 1.15, 0.22), "TC_Black", mats))
    o.append(tf.box((0.32 - L / 2, 0, 1.2), (0.1, 1.15, 0.5), "TC_Black", mats))
    # handlebar and the driver's seat
    o.append(cyl((2.12 - L / 2, 0, 1.05), 0.018, 0.62, "TC_Metal", mats, rot=(math.pi / 2, 0, 0)))
    o.append(tf.box((1.75 - L / 2, 0, 0.88), (0.32, 0.4, 0.12), "TC_Black", mats))
    # tail lights and a mudguard over the front wheel
    for s in (1, -1):
        o.append(tf.box((-L / 2 - 0.01, s * 0.48, 0.62), (0.03, 0.1, 0.08), "TC_Tail", mats))
    o.append(tf.loft(sh([(2.3, 0.12, 0.38, 0.47), (2.48, 0.13, 0.42, 0.5), (2.66, 0.12, 0.38, 0.46)]), "guard", "TC_Black", mats))
    # wheels: two at the rear, one in front
    for s in (1, -1):
        o += tyre(0.42 - L / 2, s * 0.58, 0.21, 0.12, mats)
    o += tyre(2.48 - L / 2, 0.0, 0.21, 0.11, mats)
    return join(o, "Auto")


def kaali_peeli(mats):
    """rounded 1960s-style taxi, 4.1 m: black lower body, roof in the paint colour (yellow), roof sign"""
    L, W = 4.1, 1.62
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    o = []
    o.append(tf.loft(sh([(0.0, W * 0.42, 0.34, 0.84), (0.22, W * 0.49, 0.3, 0.92), (1.0, W * 0.5, 0.28, 0.95),
                          (L - 1.05, W * 0.5, 0.28, 0.95), (L - 0.25, W * 0.48, 0.3, 0.86), (L, W * 0.4, 0.36, 0.74)]),
                     "body", "TC_Black", mats, sq=0.6))
    o.append(tf.loft(sh([(0.85, W * 0.38, 0.9, 0.95), (1.15, W * 0.44, 0.9, 1.38), (L - 1.75, W * 0.44, 0.9, 1.4),
                          (L - 1.3, W * 0.42, 0.9, 0.98)]), "glass", "TC_Glass", mats, sq=0.25))
    o.append(tf.loft(sh([(1.05, W * 0.42, 1.3, 1.36), (1.2, W * 0.465, 1.33, 1.5), (L - 1.8, W * 0.465, 1.35, 1.52),
                          (L - 1.62, W * 0.44, 1.32, 1.4)]), "roof", "TC_Paint", mats, sq=0.3))
    o.append(tf.box((1.95 - L / 2, 0, 1.55), (0.3, 0.55, 0.14), "TC_Paint", mats))
    for s in (1, -1):
        o.append(cyl((L / 2 + 0.02, s * 0.56, 0.72), 0.085, 0.05, "TC_Head", mats, rot=(0, math.pi / 2, 0)))
        o.append(tf.box((-L / 2 - 0.01, s * 0.6, 0.76), (0.03, 0.1, 0.12), "TC_Tail", mats))
    o.append(tf.box((L / 2 + 0.03, 0, 0.42), (0.08, W * 0.95, 0.12), "TC_Metal", mats))
    o.append(tf.box((-L / 2 - 0.03, 0, 0.44), (0.08, W * 0.95, 0.12), "TC_Metal", mats))
    o.append(tf.box((L / 2 + 0.01, 0, 0.62), (0.03, 0.62, 0.18), "TC_Metal", mats))       # grille
    for x in (0.8, L - 0.85):
        for s in (1, -1):
            o += tyre(x - L / 2, s * (W / 2 - 0.1), 0.3, 0.18, mats)
    return join(o, "KaaliPeeli")


def tempo(mats):
    """three-wheel cargo carrier, 3.4 m: closed cab in front, open bed with low sides behind"""
    L = 3.4
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    o = []
    o.append(tf.loft(sh([(2.35, 0.62, 0.35, 1.65), (2.45, 0.66, 0.3, 1.75), (3.1, 0.6, 0.3, 1.7), (3.32, 0.4, 0.32, 1.1),
                          (3.4, 0.28, 0.38, 0.95)]), "cab", "TC_Paint", mats, sq=0.3))
    o.append(tf.box((3.18 - L / 2, 0, 1.35), (0.03, 1.0, 0.4), "TC_Glass", mats, rot_y=-0.25))
    o.append(cyl((L / 2 + 0.01, 0, 0.82), 0.075, 0.05, "TC_Head", mats, rot=(0, math.pi / 2, 0)))
    o.append(tf.box((1.15 - L / 2, 0, 0.62), (2.3, 1.45, 0.08), "TC_Black", mats))          # bed floor
    for s in (1, -1):
        o.append(tf.box((1.15 - L / 2, s * 0.72, 0.85), (2.3, 0.04, 0.4), "TC_Paint", mats))
        o.append(tf.box((-L / 2 - 0.01, s * 0.55, 0.62), (0.03, 0.1, 0.08), "TC_Tail", mats))
    o.append(tf.box((0.02 - L / 2, 0, 0.85), (0.04, 1.45, 0.4), "TC_Paint", mats))
    o.append(tf.box((1.15 - L / 2, 0, 0.42), (2.0, 0.3, 0.2), "TC_Black", mats))            # chassis
    for s in (1, -1):
        o += tyre(0.55 - L / 2, s * 0.62, 0.24, 0.14, mats)
    o += tyre(2.9 - L / 2, 0.0, 0.24, 0.13, mats)
    return join(o, "Tempo")


def police(mats):
    """boxy police SUV, 4.4 m: paint (white in game), black lower band and bumpers, red/white light bar on the roof"""
    L, W = 4.4, 1.82
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    o = []
    o.append(tf.loft(sh([(0.0, W * 0.47, 0.45, 1.12), (0.12, W * 0.5, 0.42, 1.18), (L - 0.95, W * 0.5, 0.42, 1.18),
                          (L - 0.25, W * 0.49, 0.44, 1.12), (L, W * 0.46, 0.48, 0.98)]), "body", "TC_Paint", mats, sq=0.18))
    o.append(tf.loft(sh([(0.1, W * 0.46, 1.15, 1.2), (0.2, W * 0.47, 1.15, 1.9), (L - 1.6, W * 0.47, 1.15, 1.92),
                          (L - 1.05, W * 0.45, 1.15, 1.22)]), "glass", "TC_Glass", mats, sq=0.18))
    o.append(tf.loft(sh([(0.18, W * 0.47, 1.86, 1.94), (L - 1.6, W * 0.47, 1.88, 1.96)]), "roof", "TC_Paint", mats, sq=0.2))
    for s_ in (1, -1):
        o.append(tf.box((L / 2 - 1.9, s_ * (W / 2 + 0.005), 0.78), (3.6, 0.02, 0.16), "TC_Black", mats))   # side band
        o.append(tf.box((-0.35, s_ * 0.3, 2.04), (0.28, 0.55, 0.12), "TC_Tail" if s_ > 0 else "TC_Head", mats))  # light bar
        o.append(tf.box((L / 2 + 0.02, s_ * 0.62, 0.92), (0.04, 0.26, 0.12), "TC_Head", mats))
        o.append(tf.box((-L / 2 - 0.02, s_ * 0.7, 0.98), (0.04, 0.14, 0.2), "TC_Tail", mats))
    o.append(tf.box((L / 2 + 0.06, 0, 0.55), (0.14, W * 0.98, 0.2), "TC_Black", mats))
    o.append(tf.box((-L / 2 - 0.06, 0, 0.58), (0.14, W * 0.98, 0.2), "TC_Black", mats))
    o.append(tf.box((-L / 2 - 0.04, 0, 1.25), (0.1, 0.45, 0.45), "TC_Black", mats))               # spare wheel
    for x in (0.85, L - 0.95):
        for s_ in (1, -1):
            o += tyre(x - L / 2, s_ * (W / 2 - 0.12), 0.36, 0.24, mats)
    return join(o, "Police")


def bus(mats):
    """single-deck city bus, 10.5 m: paint body (red in game), long window band, doors on the left side"""
    L, W = 10.5, 2.5
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    o = []
    o.append(tf.loft(sh([(0.0, W * 0.48, 0.35, 2.95), (0.1, W * 0.5, 0.32, 3.05), (L - 0.12, W * 0.5, 0.32, 3.05),
                          (L, W * 0.48, 0.38, 2.9)]), "body", "TC_Paint", mats, sq=0.12))
    for s_ in (1, -1):
        o.append(tf.box((0.0, s_ * (W / 2 + 0.005), 1.95), (L - 1.0, 0.02, 1.0), "TC_Glass", mats))
        o.append(tf.box((-L / 2 + 0.02, s_ * 0.85, 0.9), (0.04, 0.16, 0.25), "TC_Tail", mats))
        o.append(tf.box((L / 2 + 0.02, s_ * 0.9, 0.75), (0.04, 0.3, 0.16), "TC_Head", mats))
    o.append(tf.box((L / 2 + 0.01, 0, 1.9), (0.03, W * 0.92, 1.35), "TC_Glass", mats))          # windscreen
    o.append(tf.box((L / 2 + 0.02, 0, 2.78), (0.03, 1.6, 0.25), "TC_Head", mats))               # route board
    for x in (L - 1.6, L / 2 - 0.4):
        o.append(tf.box((x - L / 2, W / 2 + 0.01, 1.45), (1.1, 0.03, 2.1), "TC_Black", mats))   # doors (left)
    o.append(tf.box((0, 0, 0.36), (L - 0.4, W * 0.96, 0.12), "TC_Black", mats))
    for x in (2.2, L - 2.0):
        for s_ in (1, -1):
            o += tyre(x - L / 2, s_ * (W / 2 - 0.16), 0.5, 0.3, mats)
    return join(o, "Bus")


BUILD = {"Auto": auto, "KaaliPeeli": kaali_peeli, "Tempo": tempo, "Police": police, "Bus": bus}
for name, fn in BUILD.items():
    mats = tf.reset()
    o = fn(mats)
    tf.export(o, os.path.join(OUT, "SM_TC_%s.fbx" % name))
    print("BUILT", name, [round(v, 2) for v in o.dimensions], flush=True)

# line-up render, the paint slot coloured as in the game (auto green-yellow, taxi yellow roof, tempo blue)
mats = tf.reset()
paint = {"Auto": (0.25, 0.45, 0.05), "KaaliPeeli": (0.95, 0.62, 0.02), "Tempo": (0.05, 0.2, 0.55), "Police": (0.85, 0.85, 0.85),
         "Bus": (0.6, 0.05, 0.04)}
for k, (name, fn) in enumerate(BUILD.items()):
    o = fn(mats)
    m = mats["TC_Paint"].copy()
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*paint[name], 1)
    for i, s in enumerate(o.material_slots):
        if s.material and s.material.name.startswith("TC_Paint"):
            o.material_slots[i].material = m
    o.location = (-k * 1.0 - (4 if name == "Bus" else 0), k * 3.4, 0)
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 1600, 800
w = bpy.data.worlds.new("w"); w.use_nodes = True; scn.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.65, 0.7, 1)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 3, 0))
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(30)))
bpy.context.object.data.energy = 3
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
cam.location = (14, -9, 6.0)
cam.data.lens = 32
cam.rotation_euler = (Vector((-3, 6, 1.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scn.camera = cam
scn.render.filepath = os.path.join(OUT, "india.png")
bpy.ops.render.render(write_still=True)
print("INDIA OK")
