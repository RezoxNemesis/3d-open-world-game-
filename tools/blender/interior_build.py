"""Taxi interior v3 - sculpted in Blender from the owner's three reference views
(tests/checks/taxi_v5ref/interior_topside.png = top + side, interior_front.png = front).

Car space: +X forward, +Y = car's left (driver side), Z up, metres, cabin floor at z = 0.
Every number below was read off the reference pictures:
  side view (crop of interior_topside.png, x 670.., y 240..):  X = -0.072 - (px - 580) * 0.0033,  Z = (305 - py) * 0.0033
  top view  (crop x 40..):                                    Y = (292 - px) * 0.00369
  front view: used for widths/heights of seat backs, headrests, dash top and vents.
Parts are separate objects (seats, bench, dash, console, wheel...) so they can move / be animated."""
import bpy, bmesh, math
from mathutils import Vector, Matrix

COL = "TaxiInterior"


def SX(px):
    return -0.072 - (px - 580) * 0.0033


def SZ(py):
    return (305 - py) * 0.0033


def TY(px):
    return (292 - px) * 0.00369


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def groove(u, v, ue, v0, v1, d=0.008, w=0.035):
    """sewn seam groove around an insert panel (|u| < ue, v0 < v < v1)."""
    gu = math.exp(-((abs(u) - ue) / w) ** 2) * (1 if v0 - 0.03 < v < v1 + 0.03 else 0)
    gv = (math.exp(-((v - v0) / w) ** 2) + math.exp(-((v - v1) / w) ** 2)) * (1 if abs(u) < ue + 0.03 else 0)
    return -d * min(1.0, gu + gv)


# ------------------------------------------------------------------ scene / materials
def coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL); bpy.context.scene.collection.children.link(c)
    return c


def _bump(nt, b, kind, scale, strength, detail=6.0):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "voronoi":
        t = nt.nodes.new("ShaderNodeTexVoronoi"); t.inputs["Scale"].default_value = scale
        out = t.outputs["Distance"]
    else:
        t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail; out = t.outputs["Fac"]
    nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(out, bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


def mat(name, col, rough=0.6, met=0.0, emit=None, estr=2.0, bump=None, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = estr
    if bump:
        _bump(nt, b, *bump)
    m.diffuse_color = (*col, 1)
    return m


M = {}


def mats():
    M["fabric"] = mat("SeatFabric", (0.040, 0.040, 0.043), 0.92, bump=("noise", 650.0, 0.25))
    M["insert"] = mat("SeatInsert", (0.055, 0.055, 0.058), 0.95, bump=("voronoi", 260.0, 0.45))
    M["plastic"] = mat("DashPlastic", (0.030, 0.030, 0.032), 0.55, bump=("noise", 1400.0, 0.08))
    M["soft"] = mat("SoftTouch", (0.045, 0.045, 0.048), 0.7, bump=("noise", 900.0, 0.12))
    M["gloss"] = mat("PianoBlack", (0.008, 0.008, 0.009), 0.15, coat=1.0)
    M["carpet"] = mat("Carpet", (0.018, 0.018, 0.019), 0.98, bump=("noise", 1800.0, 0.6))
    M["rubber"] = mat("MatRubber", (0.012, 0.012, 0.012), 0.8)
    M["chrome"] = mat("Chrome", (0.85, 0.85, 0.87), 0.12, 1.0)
    M["satin"] = mat("SatinSilver", (0.55, 0.56, 0.58), 0.35, 1.0)
    M["belt"] = mat("Belt", (0.025, 0.025, 0.027), 0.75, bump=("noise", 2500.0, 0.3))
    M["red"] = mat("BuckleRed", (0.70, 0.02, 0.02), 0.35)
    M["screen"] = mat("Screen", (0.01, 0.01, 0.012), 0.15, emit=(0.06, 0.16, 0.30), estr=1.5)
    M["dial"] = mat("Dial", (0.006, 0.006, 0.007), 0.3)
    M["dialmark"] = mat("DialMarks", (0.9, 0.9, 0.9), 0.4, emit=(0.95, 0.95, 1.0), estr=1.2)
    M["needle"] = mat("DialNeedle", (1.0, 0.25, 0.05), 0.4, emit=(1.0, 0.2, 0.02), estr=2.0)
    M["led"] = mat("MeterRed", (0.6, 0.02, 0.01), 0.3, emit=(1.0, 0.05, 0.02), estr=6.0)
    M["ledglass"] = mat("MeterGlass", (0.08, 0.0, 0.0), 0.1, emit=(0.5, 0.01, 0.0), estr=1.5)
    M["amber"] = mat("ButtonAmber", (0.9, 0.55, 0.05), 0.4, emit=(1.0, 0.5, 0.0), estr=1.0)
    M["grille"] = mat("VentDark", (0.004, 0.004, 0.004), 0.6)


# ------------------------------------------------------------------ geometry helpers
def obj(name, bm, base, sub=0, smooth_=True, extra=()):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); coll().objects.link(o)
    me.materials.append(M[base])
    for e in extra:
        me.materials.append(M[e])
    for p in me.polygons:
        p.use_smooth = smooth_
    if sub:
        m = o.modifiers.new("sub", "SUBSURF"); m.levels = sub; m.render_levels = sub
    return o


def grid_solid(bm, F, B):
    """two (nu x nv) vertex grids (front / back) closed into one solid."""
    nu, nv = len(F), len(F[0])
    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append(bm.faces.new((F[i][j], F[i + 1][j], F[i + 1][j + 1], F[i][j + 1])))
            bm.faces.new((B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]))
    for j in range(nv - 1):
        bm.faces.new((F[0][j], F[0][j + 1], B[0][j + 1], B[0][j]))
        bm.faces.new((F[-1][j], B[-1][j], B[-1][j + 1], F[-1][j + 1]))
    for i in range(nu - 1):
        bm.faces.new((F[i][0], B[i][0], B[i + 1][0], F[i + 1][0]))
        bm.faces.new((F[i][-1], F[i + 1][-1], B[i + 1][-1], B[i][-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return faces


def shell(name, nu, nv, front, depth, base, sub=2, insert=None):
    """solid from a front surface front(u, v) (u -1..1 across, v 0..1 along) and back = front + depth(u, v).
    insert(u, v) -> True marks front faces that get the textured insert fabric."""
    bm = bmesh.new()
    U = [-1 + 2 * i / (nu - 1) for i in range(nu)]; V = [j / (nv - 1) for j in range(nv)]
    F = [[bm.verts.new(front(u, v)) for v in V] for u in U]
    B = [[bm.verts.new(front(u, v) + depth(u, v)) for v in V] for u in U]
    faces = grid_solid(bm, F, B)
    if insert:
        k = 0
        for i in range(nu - 1):
            for j in range(nv - 1):
                if insert((U[i] + U[i + 1]) / 2, (V[j] + V[j + 1]) / 2):
                    faces[k].material_index = 1
                k += 1
    return obj(name, bm, base, sub, extra=("insert",) if insert else ())


def _inset(prof, k):
    cx = sum(p[0] for p in prof) / len(prof); cz = sum(p[1] for p in prof) / len(prof)
    return [(cx + (x - cx) * k, cz + (z - cz) * k) for x, z in prof]


def loft(name, stations, base, sub=2, cap=True, flat_ends=True):
    """stations: list of (y, [(x, z), ...]) closed profiles with the same point count -> solid along Y.
    flat_ends adds an inset ring at both ends so the subdivided caps stay flat instead of ballooning."""
    if flat_ends:
        (y0, p0), (y1, p1) = stations[0], stations[-1]
        stations = [(y0, _inset(p0, 0.9))] + stations + [(y1, _inset(p1, 0.9))]
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for (x, z) in prof] for y, prof in stations]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if cap:
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj(name, bm, base, sub)


def _crisp(pts, keep=0.012):
    """add a support point either side of every corner so the subdivided outline keeps its edges."""
    out = []
    n = len(pts)
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        da, dc = (a - b), (c - b)
        out.append(tuple(b + da.normalized() * min(keep, da.length * 0.3)))
        out.append(tuple(b))
        out.append(tuple(b + dc.normalized() * min(keep, dc.length * 0.3)))
    return out


def _loft_unused(name, stations, base, sub=2, cap=True):
    """stations: list of (y, [(x, z), ...]) closed profiles with the same point count -> solid along Y."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for (x, z) in prof] for y, prof in stations]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if cap:
        bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj(name, bm, base, sub)


def loft_x(name, stations, base, sub=2):
    """stations: list of (x, [(y, z), ...]) closed profiles -> solid along X."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x, prof in stations]
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj(name, bm, base, sub)


def rbox(name, c, size, base, rot=(0, 0, 0), bevel=0.005, seg=3, sub=0):
    """box of size (sx, sy, sz) centred at c, rotated (euler radians), bevelled edges."""
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=r["verts"])
    o = obj(name, bm, base, sub)
    o.location = c; o.rotation_euler = rot
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL"); m.width = bevel; m.segments = seg
        o.modifiers.move(len(o.modifiers) - 1, 0)
    return o


def cyl(name, c, r, depth, axis, base, seg=32, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    return obj(name, bm, base)


def torus(name, c, R, r, axis, base, seg=48, rs=10, sy=1.0):
    bm = bmesh.new(); rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; ring = []
        for j in range(rs):
            t = 2 * math.pi * j / rs
            ring.append(bm.verts.new(((R + r * math.cos(t)) * math.cos(a), (R + r * math.cos(t)) * math.sin(a), r * sy * math.sin(t))))
        rings.append(ring)
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(rs):
            bm.faces.new((A[j], B[j], B[(j + 1) % rs], A[(j + 1) % rs]))
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    return obj(name, bm, base)


def ell(name, c, radii, base, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=bm.verts)
    o = obj(name, bm, base); o.location = c; o.rotation_euler = rot
    return o


# ------------------------------------------------------------------ front bucket seats
SEAT_W = 0.52                 # top view: 140 px
SEAT_Y = 0.39                 # top view: seat centres 106 px either side of the console
F_CUSH_XB, F_CUSH_XF = SX(528), SX(405)         # 0.100 .. 0.506
F_BACK_BASE = Vector((SX(528), 0, SZ(245)))     # front-bottom of the backrest (0.100, 0.198)
F_RECLINE = 22.0              # side view: front edge (525,245) -> (588,85)
F_BACK_H = 0.56


def frame(base, recline):
    r = math.radians(recline)
    return base, Vector((-math.sin(r), 0, math.cos(r))), Vector((math.cos(r), 0, math.sin(r)))


def backrest_front(u, v, o0, up, fwd, w, h, bolster, lumbar, top_round):
    half = w / 2 * (1 - 0.07 * v ** 2)
    # rounded shoulders: the outline pulls in near the top like the front view
    if v > 1 - top_round:
        t = (v - (1 - top_round)) / top_round
        half *= math.sqrt(max(0.0, 1 - 0.55 * t ** 2.2))
    x = bolster * smooth(0.45, 0.95, abs(u)) * (1 - v ** 3) + groove(u, v, 0.58, 0.10, 0.80) \
        + lumbar * math.sin(math.pi * min(1.0, v * 1.7)) * (1 - u * u) \
        - 0.012 * (1 - u * u) * smooth(0.55, 0.9, v)
    z = h * v - 0.045 * abs(u) ** 5 * v ** 6
    return o0 + up * z + fwd * x + Vector((0, u * half, 0))


def front_seat(prefix, yc):
    parts = []
    w = SEAT_W
    # cushion: rear 0.215 high, front nose 0.254, thigh bolsters +5 cm, rolled nose, bottom 0.10
    xb, xf = F_CUSH_XB, F_CUSH_XF
    def cf(u, v):
        half = w / 2 * (0.93 + 0.07 * v)
        x = xb + (xf - xb) * v
        z = SZ(240) + (SZ(228) - SZ(240)) * smooth(0, 0.8, v)
        z += 0.075 * smooth(0.45, 0.95, abs(u)) * math.sin(math.pi * min(1.0, 0.15 + v * 1.1))   # thigh bolsters
        z += groove(u, v, 0.56, 0.12, 0.84)
        z -= 0.010 * (1 - u * u) * math.sin(math.pi * v)                        # seated dip
        nose = smooth(0.86, 1.0, v)
        z -= 0.045 * nose ** 2; x -= 0.015 * nose ** 3
        return Vector((x, yc + u * half, z))
    def cd(u, v):
        return Vector((0, 0, -(cf(u, v).z - 0.10)))
    parts.append(shell(prefix + "_cushion", 17, 15, cf, cd, "fabric", 2,
                       insert=lambda u, v: abs(u) < 0.56 and 0.12 < v < 0.84))
    # backrest
    o0, up, fwd = frame(F_BACK_BASE + Vector((0, yc, 0)), F_RECLINE)
    bf = lambda u, v: backrest_front(u, v, o0, up, fwd, w * 0.98, F_BACK_H, 0.10, 0.022, 0.22)
    bd = lambda u, v: -fwd * (0.21 - 0.06 * v ** 1.5 - 0.02 * abs(u) ** 4 + 0.015 * (1 - u * u) * math.sin(math.pi * v))
    parts.append(shell(prefix + "_back", 17, 19, bf, bd, "fabric", 2,
                       insert=lambda u, v: abs(u) < 0.58 and 0.10 < v < 0.80))
    # headrest: 0.25 wide x 0.19 tall x 0.11 deep, tilted 14 deg, 4 cm above the backrest
    h0, hup, hfwd = frame(o0 + up * (F_BACK_H + 0.02) - fwd * 0.03, 12.0)
    def hf(u, v):
        half = 0.13 * (1 - 0.10 * v * v)
        z = 0.21 * v - 0.03 * abs(u) ** 4 * (v ** 4 + (1 - v) ** 6 * 0.4)
        return h0 + hup * z + hfwd * (-0.012 * (1 - u * u) * math.sin(math.pi * v)) + Vector((0, u * half, 0))
    hd = lambda u, v: -hfwd * (0.13 - 0.03 * v)
    parts.append(shell(prefix + "_headrest", 11, 9, hf, hd, "fabric", 2))
    for s in (-1, 1):
        p0 = o0 + up * (F_BACK_H - 0.03) - fwd * 0.07 + Vector((0, s * 0.075, 0))
        parts.append(cyl("%s_hrpost%d" % (prefix, s), p0 + up * 0.05, 0.0065, 0.12, up, "chrome", 12))
        parts.append(cyl("%s_hrguide%d" % (prefix, s), p0 + up * 0.003, 0.012, 0.012, up, "plastic", 14))
    # seat base: pedestal, outboard side shield with power-seat switches, rails
    out = 1 if yc > 0 else -1
    parts.append(rbox(prefix + "_pedestal", (SX(480), yc, 0.055), (0.36, 0.40, 0.11), "plastic", bevel=0.01))
    for s in (-1, 1):
        parts.append(rbox("%s_rail%d" % (prefix, s), (SX(470), yc + s * 0.17, 0.012), (0.55, 0.035, 0.024), "satin", bevel=0.004))
    ys = yc + out * (w / 2 + 0.012)
    def sf(u, v):        # u along x (rear..front), v up
        x = SX(560) + (SX(405) - SX(560)) * (u + 1) / 2
        ztop = 0.115 + 0.075 * smooth(-1, 0.2, u) - 0.03 * smooth(0.6, 1.0, u)
        return Vector((x, ys, 0.015 + (ztop - 0.015) * v))
    parts.append(shell(prefix + "_shield", 11, 5, sf, lambda u, v: Vector((0, -out * 0.03, 0)), "plastic", 1))
    parts.append(rbox(prefix + "_switch_long", (SX(462), ys + out * 0.004, 0.085), (0.075, 0.012, 0.018), "satin", bevel=0.006))
    parts.append(rbox(prefix + "_switch_back", (SX(487), ys + out * 0.004, 0.095), (0.016, 0.012, 0.05), "satin",
                      rot=(0, math.radians(-15), 0), bevel=0.006))
    parts.append(cyl(prefix + "_recliner", (F_CUSH_XB - 0.03, ys, 0.19), 0.055, 0.03, (0, 1, 0), "plastic", 28))
    # red belt buckle on the inboard side, between cushion and backrest
    yi = yc - out * (w / 2 + 0.015)
    parts.append(rbox(prefix + "_buckle_stalk", (F_CUSH_XB + 0.01, yi, 0.17), (0.03, 0.018, 0.12), "belt",
                      rot=(0, math.radians(-25), 0), bevel=0.004))
    parts.append(rbox(prefix + "_buckle", (F_CUSH_XB - 0.01, yi, 0.245), (0.03, 0.022, 0.055), "red",
                      rot=(0, math.radians(-25), 0), bevel=0.006))
    return parts


# ------------------------------------------------------------------ rear bench (one continuous back, sewn in 3)
B_YO = 0.685                                    # top view: cushion 372 px wide
B_SEAM = 0.16                                   # seams between the three places
B_CUSH_XB, B_CUSH_XF = SX(832), SX(685)        # -0.904 .. -0.419
B_BACK_BASE = Vector((SX(836), 0, SZ(215)))     # (-0.917, 0.297)
B_RECLINE = 17.5
B_BACK_H = 0.47


def seam_dip(y, depth=0.018, wdt=0.018):
    d = min(abs(y - B_SEAM), abs(y + B_SEAM))
    return -depth * math.exp(-(d / wdt) ** 2)


def bench():
    parts = []
    xb, xf = B_CUSH_XB, B_CUSH_XF
    def cf(u, v):
        y = u * B_YO
        x = xb + (xf - xb) * v
        z = SZ(210) + (SZ(192) - SZ(210)) * smooth(0, 0.75, v)
        z += seam_dip(y, 0.02)
        z += 0.025 * smooth(0.8, 1.0, abs(u)) * math.sin(math.pi * min(1.0, v * 1.2))   # outer bolsters
        z -= 0.008 * math.sin(math.pi * v)
        nose = smooth(0.84, 1.0, v)
        z -= 0.05 * nose ** 2; x -= 0.02 * nose ** 3
        return Vector((x, y, z))
    cd = lambda u, v: Vector((0, 0, -(cf(u, v).z - 0.06)))
    def ins_c(u, v):
        y = abs(u * B_YO)
        return 0.12 < v < 0.82 and (y < B_SEAM - 0.04 or B_SEAM + 0.05 < y < B_YO - 0.10)
    parts.append(shell("bench_cushion", 41, 15, cf, cd, "fabric", 2, insert=ins_c))
    parts.append(rbox("bench_riser", ((xb + xf) / 2 - 0.02, 0, 0.03), (0.52, 2 * B_YO - 0.04, 0.06), "carpet", bevel=0.01))
    o0, up, fwd = frame(B_BACK_BASE, B_RECLINE)
    def bf(u, v):
        y = u * B_YO
        half_scale = 1 - 0.03 * v
        if v > 0.82:
            t = (v - 0.82) / 0.18
            half_scale *= math.sqrt(max(0.0, 1 - 0.18 * t ** 2.5 * smooth(0.7, 1.0, abs(u))))
        x = 0.022 * math.sin(math.pi * min(1.0, v * 1.7)) + seam_dip(y, 0.022) * (1 - smooth(0.85, 1.0, v))
        x += 0.045 * smooth(0.82, 1.0, abs(u)) * (1 - v ** 2)          # outer bolsters
        z = B_BACK_H * v - 0.05 * smooth(0.75, 1.0, abs(u)) ** 2 * v ** 6
        return o0 + up * z + fwd * x + Vector((0, y * half_scale, 0))
    bd = lambda u, v: -fwd * (0.22 - 0.06 * v ** 1.5)
    def ins_b(u, v):
        y = abs(u * B_YO)
        return 0.10 < v < 0.78 and (y < B_SEAM - 0.04 or B_SEAM + 0.05 < y < B_YO - 0.11)
    parts.append(shell("bench_back", 45, 17, bf, bd, "fabric", 2, insert=ins_b))
    # headrests (front view: three, same height), top view centres at +0.40 / 0 / -0.42
    for i, yh in enumerate((0.41, 0.0, -0.41)):
        h0, hup, hfwd = frame(o0 + up * (B_BACK_H + 0.02) - fwd * 0.04 + Vector((0, yh, 0)), 12.0)
        def hf(u, v, h0=h0, hup=hup, hfwd=hfwd):
            half = 0.115 * (1 - 0.10 * v * v)
            z = 0.18 * v - 0.03 * abs(u) ** 4 * (v ** 4 + (1 - v) ** 6 * 0.4)
            return h0 + hup * z + hfwd * (-0.01 * (1 - u * u) * math.sin(math.pi * v)) + Vector((0, u * half, 0))
        parts.append(shell("bench_headrest%d" % i, 11, 9, hf, lambda u, v, hfwd=hfwd: -hfwd * (0.11 - 0.02 * v), "fabric", 2))
        for s in (-1, 1):
            p0 = o0 + up * (B_BACK_H - 0.03) - fwd * 0.07 + Vector((0, yh + s * 0.07, 0))
            parts.append(cyl("bench_hrpost%d_%d" % (i, s), p0 + up * 0.045, 0.0065, 0.11, up, "chrome", 12))
    # belts lying on the backrest (top view straps at +-0.56, +-0.20) and red buckles at the seam line
    for i, yb in enumerate((0.56, 0.20, -0.20, -0.56)):
        def sfront(u, v, yb=yb):
            p = bf(yb / B_YO + u * 0.025 / B_YO, 0.05 + 0.93 * v)
            return p + fwd * 0.006
        parts.append(shell("bench_belt%d" % i, 3, 12, sfront, lambda u, v: -fwd * 0.004, "belt", 0))
    for i, yb in enumerate((0.18, -0.18)):
        parts.append(rbox("bench_buckle%d" % i, (xb + 0.005, yb, SZ(192) + 0.01), (0.03, 0.026, 0.06), "red",
                          rot=(0, math.radians(-20), 0), bevel=0.006))
        parts.append(rbox("bench_tongue%d" % i, (xb + 0.01, yb - 0.035 * (1 if yb > 0 else -1), SZ(192) + 0.0), (0.028, 0.03, 0.035),
                          "satin", rot=(0, math.radians(-20), 0), bevel=0.004))
    return parts


# ------------------------------------------------------------------ dashboard (lofted cross-sections across Y)
DASH_Y = 0.76
HOOD_Y0, HOOD_Y1 = 0.18, 0.60        # driver gauge hood, top view crop px 136-248
STACK_Y = 0.14                       # centre stack half width, crop px 260-332


def dash_profile(y):
    """closed XZ loop (counter-clockwise from the bottom-front). Side view: top 0.70 from the windscreen (X 1.20)
    to the edge (X 0.82), face down to the knee panel; the centre stack bulges back to X 0.68 and down into the
    console; the driver's hood rises 5 cm and overhangs the gauges."""
    ay = abs(y)
    hood = smooth(HOOD_Y0 - 0.04, HOOD_Y0 + 0.03, y) * (1 - smooth(HOOD_Y1 - 0.03, HOOD_Y1 + 0.04, y))
    stack = 1 - smooth(STACK_Y - 0.02, STACK_Y + 0.04, ay)
    end = smooth(DASH_Y - 0.08, DASH_Y, ay)            # ends tuck in towards the doors
    top = 0.705 + 0.008 * (1 - (y / DASH_Y) ** 2)      # slight crown across the car
    lift = 0.15 * smooth(0.62, DASH_Y, ay) * (1 - stack)   # lower edge curves up toward the doors
    lift += 0.05 * (1 - smooth(0.10, 0.16, abs(y - SEAT_Y)))   # knee cut-out under the steering column
    pts = [
        (1.20, 0.60 + 0.3 * lift),                      # front face bottom (thin front lip like the front view)
        (1.228, 0.645),
        (1.218, 0.69),                                  # front lip
        (1.17, top),
        (1.02, top + 0.004 + 0.045 * hood),             # top, hood rises over the gauges
        (0.88 - 0.01 * hood, top - 0.005 + 0.058 * hood),
        (0.815 - 0.03 * hood + 0.03 * end, top - 0.03 + 0.05 * hood),   # rounded rear edge / hood visor
        (0.805 + 0.135 * hood - 0.02 * stack + 0.03 * end, 0.62 + 0.095 * hood),   # upper face / under the hood visor
        (0.83 + 0.11 * hood - 0.07 * stack + 0.03 * end, 0.53 + 0.06 * hood),   # gauge recess back wall
        (0.87 + 0.02 * hood - 0.15 * stack + 0.03 * end, 0.45 - 0.04 * hood - 0.08 * stack + lift),   # knee panel / stack
        (0.93 - 0.17 * stack + 0.02 * end, 0.40 - 0.05 * hood - 0.12 * stack + lift),
        (1.02 - 0.12 * stack, 0.43 - 0.14 * stack + lift * 0.8),     # underside rising to the firewall
        (1.12 - 0.05 * stack, 0.52 - 0.10 * stack + lift * 0.5),
    ]
    return _crisp(pts, 0.018)


def dash():
    parts = []
    n = 61
    ys = [DASH_Y - 2 * DASH_Y * i / (n - 1) for i in range(n)]
    ys = [DASH_Y] + [DASH_Y - 0.012] + ys[1:-1] + [-DASH_Y + 0.012, -DASH_Y]
    st = [(y, dash_profile(y)) for y in ys]
    parts.append(loft("dash_main", st, "soft", 2))
    # gauges in the hood recess, facing the driver (2 big dials + a small centre one)
    gc = Vector((0.925, SEAT_Y, 0.668)); gn = Vector((-1, 0, 0.30)).normalized()
    for k, (dy, r) in enumerate(((0.068, 0.050), (-0.068, 0.050), (0.0, 0.026))):
        c = gc + Vector((0, dy, -0.012 if r < 0.04 else 0))
        parts.append(cyl("gauge%d" % k, c, r, 0.006, gn, "dial", 40))
        parts.append(torus("gauge_ring%d" % k, c + gn * 0.0035, r * 0.88, 0.0018, gn, "dialmark", 40, 6))
        parts.append(torus("gauge_bezel%d" % k, c + gn * 0.002, r + 0.004, 0.0035, gn, "satin", 40, 8))
        nd = rbox("gauge_needle%d" % k, c + gn * 0.005 + Vector((0, 0.0, r * 0.3)), (0.002, 0.003, r * 0.6), "needle", bevel=0)
        nd.rotation_euler = (math.radians(-35 if dy >= 0 else 35), math.radians(-17), 0)
        parts.append(nd)
    # hood: an arched visor over the dials (top view: the arch outline around the gauges)
    def hood_f(u, v):          # u across the hood, v from the dash top (front) to the visor lip (rear)
        y = SEAT_Y + u * 0.20
        arch = math.sqrt(max(0.0, 1 - u * u))
        x = 0.98 - 0.15 * v - 0.025 * arch * v
        z = 0.70 + 0.065 * arch ** 0.6 * (0.4 + 0.6 * math.sin(math.pi / 2 * min(1, v * 1.4))) - 0.02 * smooth(0.85, 1.0, v)
        return Vector((x, y, z))
    parts.append(shell("gauge_hood", 21, 9, hood_f, lambda u, v: Vector((0.0, 0, -0.035 - 0.03 * (1 - u * u))), "soft", 2))
    parts.append(rbox("gauge_backplate", gc - gn * 0.008, (0.012, 0.24, 0.12), "gloss", rot=(0, math.radians(-17), 0), bevel=0.01))
    # centre stack: piano-black panel with the screen, hazard, climate panel + 2 knobs
    sn = Vector((-1, 0, 0.42)).normalized(); rot_st = (0, math.radians(-23), 0)
    parts.append(rbox("stack_panel", (0.80, 0.0, 0.565), (0.02, 0.25, 0.17), "gloss", rot=rot_st, bevel=0.012))
    parts.append(rbox("stack_screen", (0.79, 0.0, 0.585), (0.012, 0.19, 0.09), "screen", rot=rot_st, bevel=0.003))
    parts.append(rbox("stack_trim", (0.802, 0.0, 0.565), (0.012, 0.262, 0.182), "satin", rot=rot_st, bevel=0.012))
    parts.append(rbox("hazard", (0.775, 0.0, 0.52), (0.015, 0.03, 0.02), "red", rot=rot_st, bevel=0.004))
    parts.append(rbox("climate_panel", (0.735, 0.0, 0.445), (0.02, 0.24, 0.07), "gloss", rot=(0, math.radians(-38), 0), bevel=0.01))
    for k, yk in enumerate((0.085, -0.085)):
        c = Vector((0.722, yk, 0.452))
        parts.append(cyl("knob%d" % k, c, 0.022, 0.025, Vector((-1, 0, 0.75)), "satin", 28))
        parts.append(torus("knob_ring%d" % k, c + Vector((0.004, 0, -0.003)), 0.027, 0.003, Vector((-1, 0, 0.75)), "chrome", 28, 6))
    for k in range(5):
        parts.append(rbox("climate_btn%d" % k, (0.727, -0.04 + 0.02 * k, 0.448), (0.006, 0.014, 0.009), "satin",
                          rot=(0, math.radians(-38), 0), bevel=0.002))
    # side vents on the rear face (top view crop (112,172) / (472,172)) + two centre vents beside the screen
    for k, yv in enumerate((0.665, -0.665)):
        parts.append(rbox("vent_side%d" % k, (0.828, yv, 0.625), (0.02, 0.085, 0.06), "satin", rot=(0, math.radians(-12), 0), bevel=0.012))
        parts.append(rbox("vent_side_grille%d" % k, (0.821, yv, 0.625), (0.016, 0.072, 0.047), "grille", rot=(0, math.radians(-12), 0), bevel=0.004))
        for s in range(5):
            parts.append(rbox("vent_side_slat%d_%d" % (k, s), (0.815, yv, 0.607 + 0.009 * s), (0.008, 0.07, 0.0025), "plastic",
                              rot=(0, math.radians(-12), 0), bevel=0))
    # defrost grilles on top along the windscreen (top view: 3 grilles) and the 5 front-face vents (front view)
    for k, (ya, yb) in enumerate(((0.50, 0.24), (0.09, -0.10), (-0.25, -0.52))):
        parts.append(rbox("defrost%d" % k, (1.16, (ya + yb) / 2, 0.712), (0.035, abs(ya - yb), 0.006), "grille", bevel=0.002))
        for s in range(int(abs(ya - yb) / 0.012)):
            parts.append(rbox("defrost_slat%d_%d" % (k, s), (1.16, ya - 0.006 - 0.012 * s, 0.714), (0.03, 0.003, 0.004), "plastic", bevel=0))
    for k, (ya, yb) in enumerate(((0.745, 0.66), (0.52, 0.32), (0.10, -0.10), (-0.32, -0.52), (-0.66, -0.745))):
        parts.append(rbox("front_vent%d" % k, (1.222, (ya + yb) / 2, 0.625), (0.012, abs(ya - yb), 0.032), "grille", bevel=0.003))
    # chrome trim strip across the passenger side + glovebox outline
    parts.append(rbox("trim_pass", (0.812, -0.40, 0.655), (0.008, 0.46, 0.012), "chrome", rot=(0, math.radians(-15), 0), bevel=0.003))
    parts.append(rbox("glovebox", (0.845, -0.40, 0.525), (0.018, 0.32, 0.12), "soft", rot=(0, math.radians(-20), 0), bevel=0.012))
    parts.append(rbox("glovebox_handle", (0.838, -0.30, 0.565), (0.012, 0.07, 0.016), "satin", rot=(0, math.radians(-20), 0), bevel=0.004))
    parts += taxi_meter()
    return parts


def taxi_meter():
    """the taxi meter on the dash top: 0.24 x 0.12 x 0.07, angled toward the driver (top view ~25 deg)."""
    parts = []
    c = Vector((1.00, -0.07, 0.705)); yaw = math.radians(25)
    R = Matrix.Rotation(yaw, 3, "Z")
    def at(local):
        return c + R @ Vector(local)
    rot = (0, 0, yaw)
    parts.append(rbox("meter_mount", at((0.0, 0, 0.012)), (0.08, 0.16, 0.024), "plastic", rot=rot, bevel=0.006))
    parts.append(rbox("meter_body", at((0.0, 0, 0.06)), (0.12, 0.24, 0.072), "plastic", rot=rot, bevel=0.012))
    parts.append(rbox("meter_face", at((-0.061, 0, 0.06)), (0.004, 0.225, 0.06), "gloss", rot=rot, bevel=0.004))
    parts.append(rbox("meter_display", at((-0.064, 0.0, 0.07)), (0.003, 0.15, 0.026), "led", rot=rot, bevel=0.002))
    parts.append(rbox("meter_display_glass", at((-0.066, 0.0, 0.07)), (0.002, 0.16, 0.032), "ledglass", rot=rot, bevel=0.002))
    for k in range(6):
        parts.append(rbox("meter_btn%d" % k, at((-0.064, -0.075 + 0.03 * k, 0.042)), (0.005, 0.018, 0.009),
                          "amber" if k in (0, 5) else "satin", rot=rot, bevel=0.002))
    parts.append(rbox("meter_top_label", at((0.0, -0.06, 0.097)), (0.05, 0.07, 0.002), "satin", rot=rot, bevel=0.001))
    return parts


# ------------------------------------------------------------------ centre console
def console():
    parts = []
    def prof(w, zt, r=0.025):
        """rounded rectangle section in YZ, width w, top zt, floor 0."""
        h = w / 2
        return [(h, 0.0), (h, zt - r), (h - r * 0.3, zt - r * 0.3), (h - r, zt), (-h + r, zt), (-h + r * 0.3, zt - r * 0.3),
                (-h, zt - r), (-h, 0.0)]
    st = []
    for x in (0.74, 0.70, 0.62, 0.50, 0.40, 0.33, 0.30, 0.04, 0.0):
        w = 0.25 if x > 0.36 else 0.215
        zt = 0.30 + 0.03 * smooth(0.40, 0.30, x) if x < 0.70 else 0.26
        st.append((x, prof(w, zt)))
    parts.append(loft_x("console", st, "plastic", 1))
    # gear surround: satin bezel, piano-black plate, lever + knob (side view knob top ~0.42)
    parts.append(rbox("gear_bezel", (0.565, 0, 0.302), (0.18, 0.15, 0.012), "satin", bevel=0.01))
    parts.append(rbox("gear_plate", (0.565, 0, 0.307), (0.165, 0.135, 0.01), "gloss", bevel=0.008))
    parts.append(rbox("gear_gate", (0.565, -0.012, 0.3125), (0.12, 0.012, 0.004), "grille", bevel=0.002))
    parts.append(cyl("gear_boot", (0.57, -0.012, 0.32), 0.022, 0.02, (0, 0, 1), "rubber", 20, r2=0.016))
    parts.append(cyl("gear_stem", (0.565, -0.012, 0.36), 0.008, 0.07, (-0.25, 0, 1), "satin", 14))
    parts.append(ell("gear_knob", (0.555, -0.012, 0.415), (0.03, 0.022, 0.042), "plastic", rot=(0, math.radians(-14), 0)))
    parts.append(rbox("gear_button", (0.53, -0.012, 0.43), (0.01, 0.014, 0.02), "satin", rot=(0, math.radians(-14), 0), bevel=0.003))
    # cupholders and switches
    for k, yk in enumerate((0.045, -0.045)):
        parts.append(cyl("cupholder%d" % k, (0.425, yk, 0.302), 0.037, 0.012, (0, 0, 1), "grille", 28))
        parts.append(torus("cupholder_rim%d" % k, (0.425, yk, 0.309), 0.038, 0.003, (0, 0, 1), "satin", 28, 6))
    for k in range(2):
        parts.append(rbox("console_switch%d" % k, (0.665, -0.05 + 0.1 * k, 0.268), (0.03, 0.025, 0.008), "satin", bevel=0.003))
    # armrest lid (side view px 480-535, top ~0.40)
    def af(u, v):
        x = 0.05 + 0.25 * v
        z = 0.395 + 0.012 * (1 - u * u) - 0.02 * smooth(0.85, 1.0, v)
        return Vector((x, u * 0.105, z))
    parts.append(shell("armrest", 9, 9, af, lambda u, v: Vector((0, 0, -0.07)), "soft", 2))
    parts.append(rbox("console_rear_vent", (0.0, 0, 0.22), (0.01, 0.12, 0.04), "grille", bevel=0.004))
    return parts


# ------------------------------------------------------------------ floor, tunnel, mats, pedals, rear deck
def floor():
    parts = [rbox("floor", (-0.25, 0, -0.012), (2.55, 1.52, 0.024), "carpet", bevel=0.0)]
    st = []
    for x in (1.00, 0.95, -0.80, -0.86):
        e = 0.0 if x in (1.00, -0.86) else 1.0
        h = 0.03 + 0.10 * e
        st.append((x, [(0.17, 0.0), (0.15, h * 0.7), (0.09, h), (-0.09, h), (-0.15, h * 0.7), (-0.17, 0.0)]))
    parts.append(loft_x("tunnel", st, "carpet", 2))
    for nm, (x0, x1, yc, w) in {"mat_driver": (0.56, 0.98, 0.42, 0.44), "mat_pass": (0.56, 0.98, -0.42, 0.44),
                                 "mat_rear_l": (-0.42, -0.06, 0.42, 0.42), "mat_rear_r": (-0.42, -0.06, -0.42, 0.42)}.items():
        parts.append(rbox(nm, ((x0 + x1) / 2, yc, 0.005), (x1 - x0, w, 0.01), "rubber", bevel=0.012))
    # pedals (driver)
    parts.append(rbox("pedal_brake", (0.90, 0.33, 0.17), (0.022, 0.085, 0.065), "rubber", rot=(0, math.radians(-25), 0), bevel=0.008))
    parts.append(rbox("pedal_brake_arm", (0.95, 0.33, 0.27), (0.02, 0.02, 0.20), "plastic", rot=(0, math.radians(-25), 0), bevel=0.004))
    parts.append(rbox("pedal_accel", (0.96, 0.47, 0.13), (0.015, 0.05, 0.15), "rubber", rot=(0, math.radians(-35), 0), bevel=0.008))
    parts.append(rbox("pedal_accel_arm", (0.99, 0.47, 0.26), (0.012, 0.012, 0.14), "plastic", rot=(0, math.radians(-15), 0), bevel=0.003))
    parts.append(rbox("footrest", (0.95, 0.65, 0.07), (0.02, 0.06, 0.12), "rubber", rot=(0, math.radians(-45), 0), bevel=0.008))
    # rear deck behind the bench with the boot-floor hatch (top view)
    parts.append(rbox("rear_deck", (-1.50, 0, 0.012), (0.30, 1.40, 0.024), "plastic", bevel=0.006))
    parts.append(rbox("rear_deck_hatch", (-1.52, 0, 0.026), (0.07, 0.26, 0.004), "grille", bevel=0.003))
    return parts


# ------------------------------------------------------------------ steering wheel (side view: centre (370,128), 24 deg)
def steering():
    c = Vector((SX(370), SEAT_Y, SZ(128)))          # (0.621, 0.39, 0.584)
    n = Vector((-0.914, 0.0, 0.405)).normalized()   # faces the driver
    R, r = 0.188, 0.017
    bm = bmesh.new(); seg, rs = 72, 14; rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; ring = []
        grip = 1 + 0.15 * math.exp(-((math.cos(a) - 0.0) ** 2 + (abs(math.sin(a)) - 1) ** 2) / 0.05)
        for j in range(rs):
            t = 2 * math.pi * j / rs
            rr = r * grip
            ring.append(bm.verts.new(((R + rr * math.cos(t)) * math.cos(a), (R + rr * math.cos(t)) * math.sin(a), rr * 1.25 * math.sin(t))))
        rings.append(ring)
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(rs):
            bm.faces.new((A[j], B[j], B[(j + 1) % rs], A[(j + 1) % rs]))
    # airbag hub: rounded pad
    rr = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=12, radius=1.0)
    bmesh.ops.scale(bm, vec=(0.06, 0.07, 0.028), verts=rr["verts"])
    bmesh.ops.translate(bm, vec=(0, 0, 0.012), verts=rr["verts"])
    # spokes at 3, 9 and 6 o'clock (local +-Y and -X when the wheel is upright)
    for ang, ln, wd in ((90, 0.115, 0.05), (270, 0.115, 0.05), (180, 0.12, 0.04)):
        rr = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(ln, wd, 0.022), verts=rr["verts"])
        bmesh.ops.translate(bm, vec=(0.07 + ln / 2 - 0.02, 0, -0.002), verts=rr["verts"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(ang), 3, "Z"), verts=rr["verts"])
    rr = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.032, radius2=0.038, depth=0.22)
    bmesh.ops.translate(bm, vec=(0, 0, -0.13), verts=rr["verts"])
    # local frame: z = wheel normal, x = up along the rim plane (so the 6 o'clock spoke points down)
    zl = n; xl = Vector((0.405, 0, 0.914)); yl = zl.cross(xl)
    Mx = Matrix((xl, yl, zl)).transposed().to_4x4()
    bmesh.ops.transform(bm, matrix=Mx, verts=bm.verts)
    o = obj("steering_wheel", bm, "soft", 1)
    o.location = c
    o["pivot"] = list(c); o["axis"] = list(n)
    parts = [o]
    # chrome spoke inserts + buttons, the logo, the column shroud
    for s in (-1, 1):
        p = c + yl * s * 0.12 + n * 0.006
        parts.append(rbox("wheel_trim%d" % s, p, (0.012, 0.06, 0.012), "satin", rot=_euler_from(Mx), bevel=0.003))
        for b in range(2):
            parts.append(rbox("wheel_btn%d_%d" % (s, b), c + yl * s * 0.10 + xl * (0.012 - 0.024 * b) + n * 0.014,
                              (0.016, 0.016, 0.004), "satin", rot=_euler_from(Mx), bevel=0.002))
    parts.append(cyl("wheel_logo", c + n * 0.047, 0.018, 0.003, n, "satin", 28))
    parts.append(rbox("column_shroud", c - n * 0.17 + Vector((0, 0, -0.01)), (0.16, 0.11, 0.10), "plastic",
                      rot=(0, math.radians(-24), 0), bevel=0.02))
    for s in (-1, 1):
        parts.append(rbox("stalk%d" % s, c - n * 0.12 + yl * s * 0.07 + Vector((0, 0, -0.005)), (0.012, 0.11, 0.012), "plastic",
                          rot=(0, 0, 0), bevel=0.004))
    return parts


def _euler_from(M4):
    return M4.to_3x3().to_euler()


def build():
    for o in list(coll().objects):
        bpy.data.objects.remove(o, do_unlink=True)
    mats()
    parts = []
    parts += front_seat("seat_driver", SEAT_Y)
    parts += front_seat("seat_pass", -SEAT_Y)
    parts += bench() + dash() + console() + floor() + steering()
    return parts


if __name__ == "__main__":
    ps = build()
    print("INTERIOR_OK", len(ps))
