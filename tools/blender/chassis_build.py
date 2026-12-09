"""Taxi rolling chassis - everything that makes the car a car, around the interior (interior_build.py).
Read from the owner's references (side / top / front cut-away views) and fitted to the taxi's real rig:
wheels at x +-1.423, y +-0.875, radius 0.393 (taxi_build.py), cabin floor at z = 0.
Side view: wheel centre sits 20 px (0.066 m) below the cabin floor, ground 115 px (0.38 m) below it.

Parts (collection TaxiChassis), every one a separate named object:
  structure  : floor pan, sills, firewall, kick panels, frame rails, strut towers/aprons, subframes, crash beams, B-pillars
  wheels     : tyres (tread grooves), 5 double-spoke alloys, brake discs, calipers, hubs (wheel_FL/FR/RL/RR + pivots)
  suspension : coil-over struts (yellow springs), lower arms, knuckles, anti-roll bars, rear arms
  powertrain : engine, gearbox, drive shafts + CV boots, radiator + hoses, battery, exhaust + muffler, fuel tank
  steering   : rack, tie rods, intermediate shaft
  doors      : four inner door panels (armrest, pull handle, chrome lever, window switches, speaker, pocket)"""
import bpy, bmesh, math
from mathutils import Vector, Matrix
import interior_build as ib
from interior_build import M, mat, smooth

COL = "TaxiChassis"
WX, WY, WR = 1.423, 0.875, 0.393          # wheel rig
WZ = -0.066                               # wheel centre relative to the cabin floor
GROUND = WZ - WR
TYRE_W, RIM_R = 0.225, 0.216              # 225 tyre, 17" rim


def coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL); bpy.context.scene.collection.children.link(c)
    return c


def into(o):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll().objects.link(o)
    return o


def mats():
    M["frame"] = mat("FrameEcoat", (0.018, 0.018, 0.02), 0.45, 0.3, bump=("noise", 600.0, 0.05))
    M["steel"] = mat("RawSteel", (0.35, 0.35, 0.36), 0.4, 1.0)
    M["alu"] = mat("CastAlu", (0.55, 0.56, 0.58), 0.35, 1.0, bump=("noise", 900.0, 0.08))
    M["rim"] = mat("RimGunmetal", (0.16, 0.165, 0.175), 0.25, 1.0, coat=0.6)
    M["rimface"] = mat("RimMachined", (0.45, 0.46, 0.48), 0.2, 1.0)
    M["tyre"] = mat("TyreRubber", (0.02, 0.02, 0.021), 0.85, bump=("noise", 1500.0, 0.15))
    M["disc"] = mat("BrakeDisc", (0.32, 0.31, 0.30), 0.45, 1.0, bump=("noise", 3000.0, 0.1))
    M["caliper"] = mat("Caliper", (0.03, 0.03, 0.032), 0.4, 0.2)
    M["spring"] = mat("SpringYellow", (0.85, 0.58, 0.04), 0.35, 0.1, coat=0.5)
    M["zinc"] = mat("ZincGold", (0.75, 0.55, 0.15), 0.3, 1.0)
    M["hose"] = mat("Hose", (0.012, 0.012, 0.012), 0.6)
    M["core"] = mat("RadiatorCore", (0.03, 0.03, 0.032), 0.5, 0.6, bump=("voronoi", 900.0, 0.5))
    M["exhaust"] = mat("Exhaust", (0.30, 0.27, 0.24), 0.5, 1.0, bump=("noise", 400.0, 0.2))
    M["battery"] = mat("Battery", (0.02, 0.02, 0.022), 0.5)
    M["doorvinyl"] = mat("DoorVinyl", (0.035, 0.035, 0.037), 0.6, bump=("noise", 1200.0, 0.15))


def P(*a):
    return Vector(a)


def tube(name, pts, r, base, seg=12, closed=False):
    """round tube along a polyline / sampled curve."""
    bm = bmesh.new(); rings = []
    pts = [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.orthogonal().normalized(); b = t.cross(a)
        rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * r) for k in range(seg)])
    for A, B in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return into(ib.obj(name, bm, base))


def bar(name, a, b, size, base, bevel=0.006):
    """rectangular member from a to b, section size (w, h)."""
    a, b = Vector(a), Vector(b); d = b - a
    o = ib.rbox(name, (a + b) / 2, (d.length, size[0], size[1]), base, bevel=bevel)
    q = Vector((1, 0, 0)).rotation_difference(d.normalized())
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q
    return into(o)


def box(name, c, s, base, rot=(0, 0, 0), bevel=0.006):
    return into(ib.rbox(name, c, s, base, rot=rot, bevel=bevel))


def cyl(name, c, r, d, axis, base, seg=32, r2=None):
    return into(ib.cyl(name, c, r, d, axis, base, seg, r2))


def revolve(name, prof, base, seg=64):
    """profile [(radius, y)] spun around the Y axis (wheel axis), returned at the origin."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * k / seg), y, r * math.sin(2 * math.pi * k / seg))) for (r, y) in prof]
             for k in range(seg)]
    n = len(prof)
    for k in range(seg):
        A, B = rings[k], rings[(k + 1) % seg]
        for j in range(n - 1):
            bm.faces.new((A[j], A[j + 1], B[j + 1], B[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return into(ib.obj(name, bm, base))


def helix(name, c, R, wire, h, turns, base, axis=(0, 0, 1)):
    pts = []
    n = int(turns * 24)
    for i in range(n + 1):
        t = i / n; a = 2 * math.pi * turns * t
        # closed (flat) end coils like a real spring
        z = h * (0.06 + 0.88 * smooth(0.0, 1.0, t) * 0 + 0.88 * t) if 0.06 < t < 0.94 else h * (t * 0.5 if t <= 0.06 else 1 - (1 - t) * 0.5)
        pts.append(Vector((R * math.cos(a), R * math.sin(a), z)))
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized()).to_matrix()
    pts = [Vector(c) + q @ p for p in pts]
    return tube(name, pts, wire, base, 10)


# ------------------------------------------------------------------ wheels
def tyre_profile():
    """225/45 R17 section: bead -> sidewall bulge -> shoulder -> tread with 4 grooves -> back."""
    hw = TYRE_W / 2; Rt = WR
    p = [(RIM_R + 0.005, -hw + 0.012), (RIM_R + 0.04, -hw - 0.004), (RIM_R + 0.11, -hw - 0.008), (Rt - 0.03, -hw + 0.002),
         (Rt - 0.008, -hw + 0.015)]
    gx = [-0.07, -0.025, 0.025, 0.07]
    y = -hw + 0.02
    for g in gx:                         # circumferential grooves (visible in the top & front views)
        p += [(Rt, g - 0.009), (Rt - 0.009, g - 0.006), (Rt - 0.009, g + 0.006), (Rt, g + 0.009)]
    p += [(Rt - 0.008, hw - 0.015), (Rt - 0.03, hw - 0.002), (RIM_R + 0.11, hw + 0.008), (RIM_R + 0.04, hw + 0.004),
          (RIM_R + 0.005, hw - 0.012)]
    return p


def wheel(tag, x, y):
    side = 1 if y > 0 else -1          # +1 = left side of the car; the wheel's face points outward (+side*Y)
    c = Vector((x, y, WZ))
    parts = []
    t = revolve("tyre_" + tag, tyre_profile(), "tyre", 72); parts.append(t)
    # rim barrel (inner) + lip
    barrel = [(RIM_R - 0.012, -TYRE_W / 2 + 0.01), (RIM_R, -TYRE_W / 2 + 0.005), (RIM_R + 0.012, -TYRE_W / 2 + 0.008),
              (RIM_R - 0.004, -TYRE_W / 2 + 0.03), (RIM_R - 0.012, 0.0), (RIM_R - 0.012, TYRE_W / 2 - 0.03),
              (RIM_R + 0.004, TYRE_W / 2 - 0.008), (RIM_R + 0.018, TYRE_W / 2 - 0.004), (RIM_R + 0.012, TYRE_W / 2 + 0.006),
              (RIM_R - 0.012, TYRE_W / 2 + 0.002)]
    parts.append(revolve("rim_barrel_" + tag, barrel, "rim", 72))
    # face: 5 double spokes (machined faces) + centre
    hub_y = TYRE_W / 2 - 0.035
    for k in range(5):
        for s in (-1, 1):
            a = 2 * math.pi * k / 5 + s * math.radians(9)
            r0, r1 = 0.055, RIM_R - 0.012
            p0 = Vector((r0 * math.cos(a - s * 0.10), hub_y + 0.006, r0 * math.sin(a - s * 0.10)))
            p1 = Vector((r1 * math.cos(a), hub_y - 0.012, r1 * math.sin(a)))
            o = bar("spoke_%s_%d_%d" % (tag, k, s), p0, p1, (0.022, 0.026), "rim", bevel=0.007)
            parts.append(o)
            o2 = bar("spokeface_%s_%d_%d" % (tag, k, s), p0 + Vector((0, 0.014, 0)), p1 + Vector((0, 0.002, 0)), (0.012, 0.004), "rimface", bevel=0.001)
            parts.append(o2)
    parts.append(cyl("rim_centre_" + tag, (0, hub_y, 0), 0.07, 0.03, (0, 1, 0), "rim", 40, 0.06))
    parts.append(cyl("rim_cap_" + tag, (0, hub_y + 0.017, 0), 0.03, 0.006, (0, 1, 0), "rimface", 32))
    for k in range(5):
        a = 2 * math.pi * (k + 0.5) / 5
        parts.append(cyl("lugnut_%s_%d" % (tag, k), (0.045 * math.cos(a), hub_y + 0.016, 0.045 * math.sin(a)), 0.009, 0.012, (0, 1, 0), "steel", 6))
    # brake: disc + hat behind the spokes, caliper at the rear-top
    parts.append(cyl("disc_" + tag, (0, -0.005, 0), 0.165, 0.026, (0, 1, 0), "disc", 48))
    parts.append(cyl("disc_hat_" + tag, (0, 0.012, 0), 0.075, 0.02, (0, 1, 0), "steel", 32))
    cal = box("caliper_" + tag, (0, 0.0, 0), (0.13, 0.06, 0.05), "caliper", bevel=0.012)
    cal.location = (-0.10 * (1 if x > 0 else -1) * 0.0 - 0.09, 0.0, 0.11)
    parts.append(cal)
    # bake every part into world space: right-hand wheels are mirrored (faces point outward), then moved to the hub
    for o in parts:
        o.data.transform(o.matrix_basis)
        o.matrix_basis = Matrix.Identity(4)
        bm = bmesh.new(); bm.from_mesh(o.data)
        if side < 0:
            for v in bm.verts:
                v.co.y = -v.co.y
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bmesh.ops.translate(bm, verts=bm.verts, vec=c)
        bm.to_mesh(o.data); bm.free()
    return parts


# ------------------------------------------------------------------ structure
def structure():
    p = []
    p.append(box("floor_pan", (-0.27, 0, -0.035), (2.70, 1.56, 0.022), "frame"))
    for s in (-1, 1):
        y = s * 0.80
        p.append(box("sill_%d" % s, (-0.0, y, -0.02), (2.05, 0.10, 0.16), "frame", bevel=0.012))
        p.append(box("sill_flange_%d" % s, (0.0, s * 0.855, -0.09), (2.0, 0.012, 0.03), "frame", bevel=0.002))
        for k in range(9):         # zinc bolts along the sill like the reference
            p.append(cyl("sill_bolt_%d_%d" % (s, k), (-0.95 + 0.24 * k, s * 0.851, -0.02), 0.009, 0.008, (0, 1, 0), "zinc", 6))
        # B-pillar stub between the doors + A-pillar base + C-pillar base
        p.append(box("b_pillar_%d" % s, (0.06, s * 0.79, 0.36), (0.09, 0.06, 0.62), "doorvinyl", bevel=0.02))
        p.append(box("a_pillar_base_%d" % s, (1.10, s * 0.78, 0.30), (0.12, 0.07, 0.62), "frame", bevel=0.02))
        p.append(box("c_pillar_base_%d" % s, (-1.00, s * 0.78, 0.30), (0.10, 0.07, 0.62), "frame", bevel=0.02))
        # front frame rail, apron (upper rail), strut tower; rear rail + tower
        p.append(bar("rail_front_%d" % s, (1.10, s * 0.45, -0.07), (1.92, s * 0.45, 0.02), (0.09, 0.12), "frame"))
        p.append(bar("apron_rail_%d" % s, (1.12, s * 0.76, 0.48), (1.88, s * 0.62, 0.22), (0.07, 0.08), "frame"))
        p.append(cyl("strut_tower_%d" % s, (WX + 0.02, s * 0.66, 0.44), 0.10, 0.06, (0, 0, 1), "frame", 28))
        p.append(bar("tower_brace_%d" % s, (WX + 0.02, s * 0.66, 0.42), (WX + 0.02, s * 0.76, 0.46), (0.08, 0.05), "frame"))
        p.append(bar("rail_rear_%d" % s, (-0.95, s * 0.50, -0.06), (-1.86, s * 0.50, 0.05), (0.09, 0.11), "frame"))
        p.append(cyl("rear_tower_%d" % s, (-WX + 0.03, s * 0.66, 0.36), 0.09, 0.05, (0, 0, 1), "frame", 28))
        p.append(bar("rear_tower_post_%d" % s, (-WX + 0.03, s * 0.74, 0.36), (-WX + 0.12, s * 0.79, 0.0), (0.06, 0.05), "frame"))
        p.append(bar("crash_can_f_%d" % s, (1.92, s * 0.45, 0.0), (2.02, s * 0.45, 0.0), (0.08, 0.08), "steel"))
        p.append(bar("crash_can_r_%d" % s, (-1.86, s * 0.50, 0.0), (-1.95, s * 0.50, 0.0), (0.08, 0.08), "steel"))
    # firewall + kick panels behind the dash
    p.append(box("firewall", (1.235, 0, 0.30), (0.02, 1.50, 0.64), "frame", rot=(0, math.radians(8), 0)))
    p.append(box("cowl", (1.26, 0, 0.62), (0.10, 1.50, 0.03), "frame"))
    # crash beams (front with holes look = dark recesses, rear)
    p.append(box("crash_beam_front", (2.05, 0, 0.0), (0.07, 1.55, 0.15), "frame", bevel=0.015))
    for k in range(5):
        p.append(cyl("beam_hole_%d" % k, (2.086, -0.48 + 0.24 * k, 0.0), 0.016, 0.004, (1, 0, 0), "hose", 16))
    p.append(box("crash_beam_rear", (-1.98, 0, 0.0), (0.07, 1.45, 0.14), "frame", bevel=0.015))
    # front subframe (cradle under the engine) + rear subframe
    p.append(bar("subframe_f_front", (1.72, -0.40, -0.20), (1.72, 0.40, -0.20), (0.07, 0.06), "frame"))
    p.append(bar("subframe_f_rear", (1.18, -0.42, -0.21), (1.18, 0.42, -0.21), (0.08, 0.07), "frame"))
    for s in (-1, 1):
        p.append(bar("subframe_f_side_%d" % s, (1.18, s * 0.42, -0.21), (1.72, s * 0.40, -0.20), (0.07, 0.06), "frame"))
        p.append(bar("subframe_f_post_%d" % s, (1.70, s * 0.43, -0.19), (1.80, s * 0.45, -0.05), (0.05, 0.05), "frame"))
    p.append(bar("subframe_r", (-WX + 0.15, -0.62, -0.16), (-WX + 0.15, 0.62, -0.16), (0.09, 0.08), "frame"))
    p.append(bar("subframe_r2", (-WX - 0.18, -0.55, -0.12), (-WX - 0.18, 0.55, -0.12), (0.06, 0.06), "frame"))
    p.append(bar("radiator_support_top", (1.80, -0.48, 0.33), (1.80, 0.48, 0.33), (0.05, 0.05), "frame"))
    for s in (-1, 1):
        p.append(bar("radiator_support_side_%d" % s, (1.80, s * 0.48, 0.33), (1.84, s * 0.46, -0.06), (0.05, 0.05), "frame"))
    return p


# ------------------------------------------------------------------ suspension + steering
def suspension():
    p = []
    for s in (-1, 1):
        for fr, x in (("f", WX), ("r", -WX)):
            y_hub = s * (WY - 0.10)
            knuckle = box("knuckle_%s_%d" % (fr, s), (x, y_hub, WZ + 0.02), (0.07, 0.05, 0.22), "alu", bevel=0.015)
            p.append(knuckle)
            p.append(cyl("hub_%s_%d" % (fr, s), (x, s * (WY - 0.06), WZ), 0.05, 0.05, (0, 1, 0), "steel", 24))
            # coil-over: lower seat on the knuckle, damper, yellow spring, top mount in the tower
            top = Vector((x + (0.02 if fr == "f" else 0.03), s * 0.66, 0.42 if fr == "f" else 0.34))
            bot = Vector((x, s * (WY - 0.12), WZ + 0.14))
            ax = (top - bot).normalized()
            L = (top - bot).length
            p.append(tube("damper_%s_%d" % (fr, s), [bot, bot + ax * L * 0.55], 0.024, "frame", 16))
            p.append(tube("damper_rod_%s_%d" % (fr, s), [bot + ax * L * 0.5, top], 0.009, "steel", 12))
            p.append(cyl("spring_seat_lo_%s_%d" % (fr, s), bot + ax * L * 0.30, 0.062, 0.012, ax, "spring", 28))
            p.append(cyl("spring_seat_hi_%s_%d" % (fr, s), bot + ax * L * 0.92, 0.066, 0.014, ax, "alu", 28))
            p.append(helix("spring_%s_%d" % (fr, s), bot + ax * L * 0.31, 0.056, 0.0105, L * 0.60, 6.5, "spring", ax))
            p.append(cyl("top_mount_%s_%d" % (fr, s), top + ax * 0.01, 0.045, 0.03, ax, "alu", 24))
            p.append(cyl("bump_stop_%s_%d" % (fr, s), bot + ax * L * 0.75, 0.02, 0.06, ax, "hose", 16))
            # lower control arm (A-arm) to the subframe, bushes
            if fr == "f":
                a1, a2 = Vector((x + 0.22, s * 0.40, -0.20)), Vector((x - 0.20, s * 0.42, -0.21))
            else:
                a1, a2 = Vector((x + 0.25, s * 0.55, -0.15)), Vector((x - 0.15, s * 0.52, -0.13))
            ball = Vector((x, s * (WY - 0.13), WZ - 0.11))
            p.append(tube("arm_a_%s_%d" % (fr, s), [a1, ball], 0.016, "frame", 12))
            p.append(tube("arm_b_%s_%d" % (fr, s), [a2, ball], 0.016, "frame", 12))
            for k, a in enumerate((a1, a2)):
                p.append(cyl("bush_%s_%d_%d" % (fr, s, k), a, 0.025, 0.05, (1, 0, 0), "hose", 16))
            p.append(cyl("balljoint_%s_%d" % (fr, s), ball, 0.022, 0.03, (0, 0, 1), "steel", 16))
            if fr == "r":   # trailing arm to the sill
                p.append(tube("trailing_arm_%d" % s, [Vector((-0.92, s * 0.74, -0.08)), Vector((x, s * (WY - 0.12), WZ - 0.04))], 0.02, "frame", 12))
        # anti-roll bars (front + rear) and drop links
    for fr, x, z in (("f", WX - 0.16, -0.14), ("r", -WX + 0.25, -0.10)):
        pts = [(x + 0.06, -0.70, z + 0.04), (x, -0.55, z), (x, 0.55, z), (x + 0.06, 0.70, z + 0.04)]
        p.append(tube("antiroll_" + fr, pts, 0.011, "frame", 10))
    # steering rack, tie rods, intermediate shaft up to the column
    p.append(tube("steering_rack", [(WX - 0.17, -0.42, -0.12), (WX - 0.17, 0.42, -0.12)], 0.022, "alu", 16))
    for s in (-1, 1):
        p.append(cyl("rack_boot_%d" % s, (WX - 0.17, s * 0.46, -0.12), 0.022, 0.07, (0, 1, 0), "hose", 16, 0.012))
        p.append(tube("tie_rod_%d" % s, [(WX - 0.17, s * 0.48, -0.12), (WX - 0.12, s * (WY - 0.13), WZ - 0.03)], 0.009, "steel", 10))
    p.append(tube("steering_shaft", [(WX - 0.17, 0.30, -0.10), (1.18, 0.36, 0.20), (0.80, 0.39, 0.48)], 0.013, "steel", 10))
    return p


# ------------------------------------------------------------------ powertrain
def powertrain():
    p = []
    # transverse 4-cylinder: block, head, valve cover, intake, oil pan; gearbox on the left
    p.append(box("engine_block", (1.50, -0.06, 0.03), (0.30, 0.50, 0.30), "alu", bevel=0.02))
    p.append(box("engine_oilpan", (1.50, -0.06, -0.15), (0.26, 0.44, 0.08), "alu", bevel=0.015))
    p.append(box("engine_head", (1.49, -0.06, 0.23), (0.26, 0.50, 0.12), "alu", rot=(0, math.radians(-8), 0), bevel=0.015))
    p.append(box("valve_cover", (1.48, -0.06, 0.31), (0.20, 0.48, 0.06), "frame", rot=(0, math.radians(-8), 0), bevel=0.02))
    for k in range(4):
        p.append(cyl("coil_%d" % k, (1.47, -0.24 + 0.12 * k, 0.345), 0.018, 0.04, (0, 0, 1), "hose", 12))
    p.append(tube("intake", [(1.36, 0.20, 0.25), (1.32, 0.0, 0.28), (1.34, -0.30, 0.26)], 0.035, "frame", 16))
    p.append(cyl("gearbox", (1.46, 0.32, -0.02), 0.13, 0.22, (0, 1, 0), "alu", 32, 0.10))
    p.append(cyl("bellhousing", (1.48, 0.20, 0.0), 0.16, 0.05, (0, 1, 0), "alu", 32))
    # drive shafts with CV boots
    for s in (-1, 1):
        a = Vector((1.44, 0.43 if s > 0 else -0.30, -0.05)); b = Vector((WX, s * (WY - 0.12), WZ))
        p.append(tube("driveshaft_%d" % s, [a, b], 0.014, "steel", 12))
        for t, r in ((0.12, 0.035), (0.88, 0.04)):
            p.append(cyl("cv_boot_%d_%d" % (s, int(t * 10)), a.lerp(b, t), r, 0.08, b - a, "hose", 16, r * 0.5))
    # radiator + condenser + fan + hoses
    p.append(box("radiator_tank_l", (1.76, 0.40, 0.13), (0.06, 0.05, 0.40), "frame", bevel=0.01))
    p.append(box("radiator_tank_r", (1.76, -0.40, 0.13), (0.06, 0.05, 0.40), "frame", bevel=0.01))
    p.append(box("radiator_core", (1.76, 0, 0.13), (0.04, 0.76, 0.36), "core", bevel=0.004))
    p.append(box("condenser", (1.81, 0, 0.11), (0.02, 0.74, 0.32), "core", bevel=0.004))
    p.append(cyl("fan_shroud", (1.71, 0, 0.13), 0.17, 0.05, (1, 0, 0), "frame", 32))
    p.append(tube("hose_upper", [(1.74, 0.36, 0.28), (1.66, 0.30, 0.30), (1.60, 0.18, 0.27)], 0.022, "hose", 14))
    p.append(tube("hose_lower", [(1.74, -0.36, -0.02), (1.66, -0.32, -0.08), (1.58, -0.24, -0.06)], 0.022, "hose", 14))
    p.append(tube("intercooler_pipe", [(1.80, 0.38, -0.04), (1.70, 0.52, 0.05), (1.55, 0.50, 0.20), (1.40, 0.30, 0.27)], 0.03, "hose", 14))
    # battery + air box
    p.append(box("battery", (1.58, -0.50, 0.28), (0.17, 0.25, 0.18), "battery", bevel=0.01))
    p.append(box("battery_label", (1.58, -0.50, 0.372), (0.12, 0.18, 0.002), "red", bevel=0.001))
    p.append(box("airbox", (1.58, 0.50, 0.30), (0.22, 0.20, 0.14), "frame", bevel=0.02))
    # exhaust: manifold -> under the tunnel -> muffler -> tailpipe; fuel tank under the rear bench
    ex = [(1.42, -0.10, -0.10), (1.30, -0.05, -0.20), (1.0, -0.02, -0.12), (0.0, -0.02, -0.11), (-0.80, -0.02, -0.11),
          (-1.05, -0.15, -0.12), (-1.40, -0.30, -0.13)]
    p.append(tube("exhaust_pipe", ex, 0.026, "exhaust", 14))
    p.append(cyl("catalyst", (0.85, -0.02, -0.115), 0.055, 0.30, (1, 0, 0), "exhaust", 24))
    p.append(cyl("muffler", (-1.60, -0.30, -0.13), 0.10, 0.40, (1, 0, 0), "exhaust", 32))
    p.append(tube("tailpipe", [(-1.80, -0.30, -0.13), (-2.0, -0.38, -0.12)], 0.028, "steel", 16))
    for s in (-1, 1):
        p.append(cyl("heat_shield_hanger_%d" % s, (-0.4 + s * 0.4, -0.02, -0.08), 0.008, 0.06, (0, 0, 1), "hose", 8))
    p.append(box("fuel_tank", (-0.70, 0.05, -0.15), (0.48, 0.95, 0.20), "frame", bevel=0.04))
    p.append(tube("fuel_filler", [(-0.75, 0.52, -0.10), (-1.10, 0.70, 0.10), (-1.25, 0.78, 0.30)], 0.02, "hose", 12))
    return p


# ------------------------------------------------------------------ inner door panels (side view, both doors)
def door(tag, x0, x1, s):
    """inner trim panel at y = s*0.80 from x0 to x1: armrest, pull pocket, chrome handle, switch pod, speaker, pocket."""
    p = []
    y = s * 0.795
    def f(u, v):
        x = x0 + (x1 - x0) * (u + 1) / 2
        z = 0.06 + 0.64 * v
        # belt-line roll at the top, armrest bulge at 0.30-0.40, map pocket shelf at the bottom
        inw = 0.025 * smooth(0.88, 1.0, v) + 0.045 * math.exp(-((v - 0.48) / 0.06) ** 2) + 0.03 * math.exp(-((v - 0.16) / 0.05) ** 2)
        inw *= 1 - smooth(0.85, 1.0, abs(u))
        return Vector((x, y - s * inw, z))
    p.append(into(ib.shell("door_panel_" + tag, 19, 21, f, lambda u, v: Vector((0, s * 0.03, 0)), "doorvinyl", 2)))
    mid = (x0 + x1) / 2
    # inset fabric band (like the reference) above the armrest
    p.append(box("door_insert_" + tag, (mid - 0.03, y - s * 0.012, 0.47), ((x1 - x0) * 0.70, 0.012, 0.10), "insert", bevel=0.01))
    # chrome lever + recess near the front of the panel at belt height
    hx = x1 - 0.20 if tag.startswith("f") else x1 - 0.17
    p.append(box("door_handle_recess_" + tag, (hx, y - s * 0.006, 0.585), (0.12, 0.012, 0.035), "gloss", bevel=0.008))
    p.append(box("door_handle_" + tag, (hx, y - s * 0.014, 0.585), (0.09, 0.012, 0.014), "chrome", bevel=0.005))
    # window switch pod on the armrest
    p.append(box("door_switches_" + tag, (x1 - 0.30, y - s * 0.06, 0.375), (0.12 if tag.startswith("f") else 0.06, 0.05, 0.02),
                 "gloss", bevel=0.006))
    for k in range(2 if tag.startswith("f") else 1):
        p.append(box("door_switch_%s_%d" % (tag, k), (x1 - 0.32 + 0.04 * k, y - s * 0.06, 0.388), (0.02, 0.02, 0.008), "satin", bevel=0.003))
    p.append(box("door_pull_" + tag, (mid, y - s * 0.055, 0.35), (0.20, 0.03, 0.04), "plastic", bevel=0.012))
    # speaker grille low at the front + pocket lip
    p.append(cyl("door_speaker_" + tag, (x1 - 0.18, y - s * 0.02, 0.17), 0.075, 0.01, (0, 1, 0), "grille", 32))
    p.append(torus_into("door_speaker_ring_" + tag, (x1 - 0.18, y - s * 0.026, 0.17), 0.078, 0.004, (0, 1, 0), "satin"))
    return p


def torus_into(name, c, R, r, axis, base):
    return into(ib.torus(name, c, R, r, axis, base, 40, 6))


def doors():
    p = []
    for s in (-1, 1):
        p += door("front_%s" % ("l" if s > 0 else "r"), 0.12, 1.05, s)
        p += door("rear_%s" % ("l" if s > 0 else "r"), -0.95, 0.01, s)
    return p


def build():
    for o in list(coll().objects):
        bpy.data.objects.remove(o, do_unlink=True)
    mats()
    parts = structure() + suspension() + powertrain() + doors()
    for tag, x, y in (("FL", WX, WY), ("FR", WX, -WY), ("RL", -WX, WY), ("RR", -WX, -WY)):
        parts += wheel(tag, x, y)
    return parts


if __name__ == "__main__":
    print("CHASSIS_OK", len(build()))
