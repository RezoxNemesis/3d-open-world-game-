"""Blender CLI: build the city motorbike from scratch (a modern naked street bike), in parts for Unreal:
  body.glb     frame, tank, seat, tail, engine, exhaust, swingarm, rear shock, pegs   (origin = bike origin)
  front.glb    fork, triple clamps, handlebar + grips, headlight, mirrors, mudguard  (origin = steering head)
  wheel_F.glb / wheel_R.glb   tyre (real section, tread grooves), 17" rim with 5 split spokes, discs, hub (origin = axle)
  bike.json    axles, radius, widths, steering head + rake, grips (Blender metres, +X forward, +Y left)
  preview.png  three-quarter render
blender -b -P bike_build.py -- <out_dir>
Axles, wheel radius and length match the old bike (the Chaos physics underneath stays as it is)."""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

AF = Vector((0.7216, 0.0, 0.3448))      # front axle
AR = Vector((-0.6731, 0.0, 0.3448))     # rear axle
R = 0.3448                              # tyre outer radius
RAKE = math.radians(25.0)
HEAD = Vector((AF.x - (0.90 - AF.z) * math.tan(RAKE) - 0.03, 0.0, 0.90))   # steering head (top of the head tube)
AXIS_UP = Vector((-math.sin(RAKE), 0, math.cos(RAKE)))                     # steering axis, pointing up
GRIP_Y = 0.36
PIVOT = Vector((-0.06, 0.0, 0.46))      # swingarm pivot


# ---------------------------------------------------------------- materials
def mat(name, col, metal=0.0, rough=0.5, emit=None, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 4.0
    return m


PAINT = mat("Bike_Paint", (0.55, 0.02, 0.02), 0.0, 0.28, coat=1.0)
BLACK = mat("Bike_Black", (0.02, 0.02, 0.022), 0.0, 0.45)
METAL = mat("Bike_Metal", (0.62, 0.62, 0.64), 1.0, 0.25)
DARKM = mat("Bike_DarkMetal", (0.08, 0.08, 0.09), 1.0, 0.35)
RUBBER = mat("Bike_Rubber", (0.018, 0.018, 0.018), 0.0, 0.85)
SEAT = mat("Bike_Seat", (0.03, 0.028, 0.026), 0.0, 0.7)
GLASS = mat("Bike_Light", (0.9, 0.92, 1.0), 0.0, 0.05, emit=(1.0, 0.97, 0.9))
RED = mat("Bike_Tail", (0.6, 0.0, 0.0), 0.0, 0.2, emit=(1.0, 0.02, 0.0))
GOLD = mat("Bike_Fork", (0.75, 0.55, 0.15), 1.0, 0.22)

PARTS = {"body": [], "front": [], "wheel_F": [], "wheel_R": []}


def add(part, obj, m):
    obj.data.materials.clear()
    obj.data.materials.append(m)
    for p in obj.data.polygons:
        p.use_smooth = True
    PARTS[part].append(obj)
    return obj


def cyl(part, m, a, b, r, verts=20, r2=None, fill=True):
    """cylinder (or cone with r2) from point a to point b; fill=False leaves the ends open (a tube)"""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=d.length,
                                    location=(a + b) / 2, end_fill_type="NGON" if fill else "NOTHING")
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return add(part, o, m)


def box(part, m, c, size, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.scale = size
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        bpy.ops.object.modifier_apply(modifier="b")
    return add(part, o, m)


def sphere(part, m, c, s, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=c)
    o = bpy.context.object
    o.scale = s
    bpy.ops.object.transform_apply(scale=True)
    return add(part, o, m)


def loft(part, m, sections, close_ends=True):
    """sections: list of (x, half_width, z_bottom, z_top) - a rounded box section lofted along X (tank, tail, seat)"""
    bm = bmesh.new()
    rings = []
    N = 16
    for x, hw, zb, zt in sections:
        ring = []
        cz, hz = (zb + zt) / 2, (zt - zb) / 2
        for i in range(N):
            t = 2 * math.pi * i / N
            c, s = math.cos(t), math.sin(t)
            # superellipse: squarer than an ellipse
            y = hw * math.copysign(abs(c) ** 0.6, c)
            z = cz + hz * math.copysign(abs(s) ** 0.6, s)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(N):
            bm.faces.new((r0[i], r0[(i + 1) % N], r1[(i + 1) % N], r1[i]))
    if close_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    me = bpy.data.meshes.new("loft")
    bm.to_mesh(me)
    o = bpy.data.objects.new("loft", me)
    bpy.context.scene.collection.objects.link(o)
    mod = o.modifiers.new("s", "SUBSURF")
    mod.levels = 1
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="s")
    return add(part, o, m)


# ---------------------------------------------------------------- wheels
def wheel(part, width, disc_r, center=Vector((0, 0, 0))):
    """tyre with a real (rounded) section + tread grooves, rim, 5 split spokes, hub, brake disc(s); axle along Y"""
    rim_r = 0.216                      # 17 inch rim
    sec_h = R - rim_r                  # tyre section height
    bm = bmesh.new()
    NU, NV = 96, 18
    rings = []
    for i in range(NU):
        u = 2 * math.pi * i / NU
        groove = 1.0 - (0.012 if (i % 6) in (0, 1) else 0.0)   # tread blocks on the crown
        ring = []
        for j in range(NV):
            v = math.pi * j / (NV - 1)          # 0..pi across the section, bead to bead
            # section: half ellipse (rounded crown, slightly squared shoulders)
            yy = -math.cos(v) * width / 2
            rr = rim_r + sec_h * (math.sin(v) ** 0.7) * (groove if 0.25 < v < 2.9 else 1.0)
            ring.append(bm.verts.new((rr * math.cos(u), yy, rr * math.sin(u))))
        rings.append(ring)
    for i in range(NU):
        r0, r1 = rings[i], rings[(i + 1) % NU]
        for j in range(NV - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    me = bpy.data.meshes.new("tyre")
    bm.to_mesh(me)
    tyre = bpy.data.objects.new("tyre", me)
    bpy.context.scene.collection.objects.link(tyre)
    add(part, tyre, RUBBER)
    # rim: a thin band + flanges
    rw = width * 0.78
    cyl(part, BLACK, (0, -rw / 2, 0), (0, rw / 2, 0), rim_r - 0.002, 64, fill=False)
    for s in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=rim_r + 0.004, minor_radius=0.008, major_segments=64, minor_segments=8,
                                         location=(0, s * rw / 2, 0), rotation=(math.pi / 2, 0, 0))
        add(part, bpy.context.object, METAL)
    # hollow the rim band visually: inner dark disc set back (spokes in front)
    # spokes: 5 split (10 arms), slightly dished
    for k in range(5):
        for off in (-0.13, 0.13):
            ang = 2 * math.pi * k / 5 + off
            a = Vector((0.045 * math.cos(ang), 0, 0.045 * math.sin(ang)))
            b = Vector(((rim_r - 0.01) * math.cos(ang + off * 0.6), 0, (rim_r - 0.01) * math.sin(ang + off * 0.6)))
            cyl(part, BLACK, a, b, 0.009, 8, 0.006)
    cyl(part, METAL, (0, -width * 0.42, 0), (0, width * 0.42, 0), 0.05, 24)          # hub
    cyl(part, DARKM, (0, -width * 0.55, 0), (0, width * 0.55, 0), 0.012, 12)         # axle
    for s in ((-1, 1) if disc_r > 0.13 else (1,)):
        y = s * (width * 0.36)
        cyl(part, METAL, (0, y - 0.0025, 0), (0, y + 0.0025, 0), disc_r, 48)       # brake disc
        cyl(part, DARKM, (0, y - 0.003, 0), (0, y + 0.003, 0), 0.07, 24)          # carrier
    # the tyre itself in the middle of the rim band
    return width


wheel("wheel_F", 0.12, 0.155)
wheel("wheel_R", 0.17, 0.11)

# ---------------------------------------------------------------- front (fork, bars, light) - built in bike space, origin moved to HEAD later
fork_y = 0.085
axis_up = AXIS_UP
bot = AF + Vector((0, 0, 0))
for s in (-1, 1):
    y = Vector((0, s * fork_y, 0))
    top = HEAD + y + axis_up * 0.06
    lower_top = AF + y + axis_up * 0.36
    cyl("front", GOLD, AF + y + axis_up * 0.03, lower_top, 0.031, 20)        # lower legs (gold, upside-down fork)
    cyl("front", BLACK, lower_top, top, 0.026, 20)                             # stanchions
    cyl("front", DARKM, AF + y + Vector((0, s * 0.01, 0)), AF + y + axis_up * 0.05 + Vector((0, s * 0.01, 0)), 0.035, 12)  # axle clamp
    # brake caliper
    box("front", GOLD, AF + y * 1.05 + Vector((-0.11, 0, 0.09)), (0.07, 0.03, 0.09), 0.008, (0, math.radians(-35), 0))
for h in (0.0, -0.16):                                                       # triple clamps
    c = HEAD + axis_up * (0.04 + h)
    box("front", DARKM, c, (0.09, 0.24, 0.025), 0.006, (0, -RAKE, 0))
# handlebar: tapered tube, slight sweep back, risers
bar_c = HEAD + axis_up * 0.12 + Vector((-0.04, 0, 0))
cyl("front", DARKM, bar_c + Vector((0, 0, -0.06)), bar_c, 0.016, 12)
GRIPS = {}
for s in (-1, 1):
    end = bar_c + Vector((-0.07, s * GRIP_Y, 0.03))
    mid = bar_c + Vector((-0.01, s * 0.16, 0.01))
    cyl("front", DARKM, bar_c, mid, 0.014, 12)
    cyl("front", DARKM, mid, end - Vector((-0.02, s * 0.11, 0.004)), 0.012, 12)
    g0 = end - Vector((-0.02, s * 0.12, 0.004))
    cyl("front", RUBBER, g0, end, 0.017, 16)                                 # grip
    cyl("front", METAL, end, end + Vector((0, s * 0.012, 0)), 0.018, 16)     # bar end
    GRIPS["L" if s > 0 else "R"] = list((g0 + end) / 2)
    # levers
    cyl("front", METAL, g0 + Vector((0.01, -s * 0.02, 0.0)), g0 + Vector((0.07, s * 0.08, -0.02)), 0.006, 8)
    # mirrors
    stem_top = mid + Vector((-0.02, s * 0.06, 0.16))
    cyl("front", BLACK, mid + Vector((0, s * 0.04, 0.01)), stem_top, 0.006, 8)
    sphere("front", BLACK, stem_top + Vector((0, s * 0.04, 0.02)), (0.02, 0.06, 0.035))
# headlight: round, with a black bowl, in front of the head
hl = HEAD + axis_up * -0.13 + Vector((0.17, 0, 0))
sphere("front", BLACK, hl, (0.08, 0.1, 0.1))
cyl("front", GLASS, hl + Vector((0.055, 0, 0)), hl + Vector((0.075, 0, 0)), 0.088, 32)
# small dash + front mudguard
box("front", BLACK, HEAD + axis_up * 0.08 + Vector((0.04, 0, 0.0)), (0.08, 0.12, 0.05), 0.01, (0, -0.6, 0))
mg_pts = []
for k in range(9):
    a = math.radians(25 + 12 * k)
    mg_pts.append(AF + Vector((math.cos(a) * (R + 0.03), 0, math.sin(a) * (R + 0.03))))
for p0, p1 in zip(mg_pts, mg_pts[1:]):
    box("front", PAINT, (p0 + p1) / 2, ((p1 - p0).length + 0.01, 0.13, 0.008), 0.0,
        (0, -math.atan2(p1.z - p0.z, p1.x - p0.x), 0))

# ---------------------------------------------------------------- body
# frame: twin spars from the head to the swingarm pivot + down tubes
for s in (-1, 1):
    y = Vector((0, s * 0.11, 0))
    cyl("body", DARKM, HEAD + Vector((0.02, 0, -0.08)) + y * 0.5, PIVOT + Vector((0.05, 0, 0.16)) + y, 0.028, 12)
    cyl("body", DARKM, PIVOT + Vector((0.05, 0, 0.16)) + y, PIVOT + y, 0.028, 12)
    cyl("body", DARKM, HEAD + Vector((0.0, 0, -0.16)) + y * 0.4, Vector((0.30, s * 0.07, 0.30)), 0.022, 12)
    # subframe to the tail
    cyl("body", DARKM, PIVOT + Vector((0.05, 0, 0.16)) + y * 0.9, Vector((-0.55, s * 0.07, 0.80)), 0.014, 10)
cyl("body", DARKM, HEAD + Vector((0.02, 0, -0.17)), HEAD + Vector((-0.06, 0, 0.02)), 0.035, 16)   # head tube
# tank (muscular, wider at the knees' front)
loft("body", PAINT, [(0.40, 0.08, 0.80, 0.93), (0.30, 0.17, 0.74, 1.02), (0.12, 0.18, 0.72, 1.03), (-0.04, 0.15, 0.74, 0.97), (-0.14, 0.11, 0.78, 0.92)])
# side panels under the tank (radiator shrouds)
for s in (-1, 1):
    box("body", BLACK, Vector((0.30, s * 0.17, 0.66)), (0.20, 0.03, 0.16), 0.02, (0, 0.25, s * 0.15))
# seat (rider + pillion step)
loft("body", SEAT, [(-0.10, 0.12, 0.84, 0.88), (-0.25, 0.15, 0.84, 0.90), (-0.42, 0.14, 0.86, 0.92), (-0.50, 0.10, 0.90, 0.97), (-0.66, 0.08, 0.93, 0.99)])
# tail unit + tail light
loft("body", PAINT, [(-0.45, 0.11, 0.78, 0.88), (-0.62, 0.09, 0.83, 0.93), (-0.80, 0.05, 0.88, 0.96)])
box("body", RED, Vector((-0.805, 0, 0.915)), (0.02, 0.07, 0.03), 0.005)
cyl("body", BLACK, (-0.74, 0, 0.84), (-0.86, 0, 0.62), 0.012, 8)            # number plate hanger
box("body", BLACK, Vector((-0.87, 0, 0.56)), (0.01, 0.17, 0.12), 0.004, (0, 0.35, 0))
# engine: crankcase, cylinder block leaning forward, head, cover, sump
box("body", DARKM, Vector((0.12, 0, 0.42)), (0.36, 0.30, 0.22), 0.03)
box("body", DARKM, Vector((0.22, 0, 0.62)), (0.20, 0.27, 0.22), 0.02, (0, math.radians(-25), 0))
for k in range(5):                                                           # cooling fins
    box("body", METAL, Vector((0.25 - k * 0.012, 0, 0.56 + k * 0.035)), (0.22, 0.29, 0.006), 0.0, (0, math.radians(-25), 0))
box("body", BLACK, Vector((0.30, 0, 0.77)), (0.18, 0.26, 0.08), 0.02, (0, math.radians(-25), 0))
for s in (-1, 1):
    cyl("body", METAL, (0.08, s * 0.15, 0.42), (0.08, s * 0.17, 0.42), 0.10, 32)   # side covers
box("body", BLACK, Vector((0.42, 0, 0.62)), (0.04, 0.30, 0.24), 0.01, (0, math.radians(-15), 0))   # radiator
# exhaust: header down from the head, under the engine, up to a short can on the right
hdr = [Vector((0.36, -0.06, 0.62)), Vector((0.40, -0.08, 0.40)), Vector((0.30, -0.10, 0.22)), Vector((-0.05, -0.12, 0.22)),
       Vector((-0.30, -0.16, 0.36))]
for p0, p1 in zip(hdr, hdr[1:]):
    cyl("body", METAL, p0, p1, 0.022, 14)
    sphere("body", METAL, p1, (0.022, 0.022, 0.022), 12)
cyl("body", DARKM, hdr[-1], Vector((-0.62, -0.18, 0.55)), 0.055, 24, 0.045)
cyl("body", METAL, Vector((-0.62, -0.18, 0.55)), Vector((-0.65, -0.18, 0.57)), 0.03, 16)
# swingarm (two box arms) + rear shock + chain guard
for s in (-1, 1):
    a = PIVOT + Vector((0, s * 0.10, 0))
    b = AR + Vector((0, s * 0.10, 0))
    d = b - a
    box("body", DARKM, (a + b) / 2, (d.length, 0.035, 0.06), 0.008, (0, -math.atan2(d.z, d.x), 0))
cyl("body", GOLD, PIVOT + Vector((-0.20, 0, 0.08)), PIVOT + Vector((-0.08, 0, 0.36)), 0.03, 16)   # shock
cyl("body", RUBBER, Vector((AR.x, 0.11, AR.z)), Vector((AR.x, 0.125, AR.z)), 0.10, 32)        # sprocket stand-in
cyl("body", BLACK, PIVOT + Vector((0.18, 0.11, 0.0)), AR + Vector((0, 0.115, 0)), 0.012, 8)    # chain run
# rear mudguard hugger
for k in range(7):
    a0, a1 = math.radians(60 + 14 * k), math.radians(74 + 14 * k)
    p0 = AR + Vector((math.cos(a0) * (R + 0.02), 0, math.sin(a0) * (R + 0.02)))
    p1 = AR + Vector((math.cos(a1) * (R + 0.02), 0, math.sin(a1) * (R + 0.02)))
    box("body", BLACK, (p0 + p1) / 2, ((p1 - p0).length + 0.01, 0.16, 0.006), 0.0, (0, -math.atan2(p1.z - p0.z, p1.x - p0.x), 0))
# foot pegs + heel guards
PEG = {}
for s in (-1, 1):
    p = Vector((-0.12, s * 0.19, 0.40))
    cyl("body", METAL, Vector((p.x, s * 0.12, p.z)), p + Vector((0, s * 0.07, 0)), 0.011, 10)
    box("body", DARKM, p + Vector((-0.04, -s * 0.03, 0.05)), (0.10, 0.008, 0.12), 0.004)
    PEG["L" if s > 0 else "R"] = list(p)
# side stand (folded) and kickstand foot
cyl("body", DARKM, PIVOT + Vector((0.08, 0.12, -0.05)), PIVOT + Vector((-0.20, 0.16, -0.08)), 0.01, 8)


# ---------------------------------------------------------------- export
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    # bake the object transform into the mesh: the part's origin is the bike origin (glTF node = identity)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = name
    o.data.name = name
    return o


joined = {}
for part, objs in PARTS.items():
    joined[part] = join(objs, part)
# wheels were built at the origin; the front assembly moves to the steering head
fr = joined["front"]
fr.data.transform(Matrix.Translation(-HEAD))


def export(o, path):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_apply=True)


for part, o in joined.items():
    export(o, os.path.join(OUT, part + ".glb"))

info = {"F": {"axle": list(AF), "radius": R, "width": 0.12}, "R": {"axle": list(AR), "radius": R, "width": 0.17},
        "length": 2.05, "head": list(HEAD), "rake_deg": math.degrees(RAKE), "grips": GRIPS, "pegs": PEG,
        "seat": [-0.30, 0.89]}
json.dump(info, open(os.path.join(OUT, "bike.json"), "w"), indent=1)

# ---------------------------------------------------------------- preview: put the parts together and render
fr.data.transform(Matrix.Translation(HEAD))
joined["wheel_F"].location = AF
joined["wheel_R"].location = AR
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 1600, 900
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.68, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
scn.world = w
bpy.ops.mesh.primitive_plane_add(size=20)
add("body", bpy.context.object, mat("floor", (0.3, 0.3, 0.32), 0, 0.8))
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(30)))
bpy.context.object.data.energy = 4
shots = [((2.6, -2.4, 1.3), "preview.png"), ((-0.2, -3.2, 0.9), "side.png"), ((-1.0, 0.0, 1.9), "rider_view.png")]
for loc, name in shots:
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector((0.0, 0, 0.62)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 40
    scn.camera = cam
    scn.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
print("BIKE OK", json.dumps(info))
