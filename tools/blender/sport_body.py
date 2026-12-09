"""Lumen GT - an original sport-sedan body for the shared platform (chassis_build.py + interior_build.py + car_rig.py).
Platform frame: +X forward, +Y left, Z up, cabin floor z = 0, ground z = -0.459, wheels x +-1.423 / y +-0.875 / r 0.393.

The shell is lofted from cross-sections. Every line below is a design key (x, value):
  HW    half width (wide hips over the rear wheels, tyres sit flush)
  ZB    bottom edge of the body side (16 cm ground clearance)
  ZSH   shoulder crease (low at the nose, rising to the rear haunch)
  ZR    top centre line: nose, hood, cowl, windscreen, roof, fastback glass, ducktail deck
  BELT  bottom of the side windows (rising toward the C-pillar)
  GWR   half width of the roof / glass top
Separate pieces (each later skinned to its bone in car_rig): body, doors (front/rear, l/r) with their glass, mirror,
handle and shut faces, hood, trunk lid, glass (windscreen, rear glass), lights, grille, diffuser, exhaust tips."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import interior_build as ib
from interior_build import M, mat, smooth

COL = "GTBody"
WX, WY, WZ = 1.423, 0.875, -0.066
XF, XR = 2.42, -2.42

HW = [(-2.42, 0.78), (-2.34, 0.88), (-2.20, 0.935), (-1.95, 0.97), (-1.45, 0.995), (-1.0, 0.972), (-0.5, 0.955), (0.3, 0.950),
      (0.95, 0.958), (1.42, 0.985), (1.90, 0.968), (2.18, 0.925), (2.34, 0.85), (2.42, 0.74)]
ZB = [(-2.42, -0.17), (-2.33, -0.245), (-2.10, -0.28), (-1.0, -0.30), (1.0, -0.30), (2.05, -0.285), (2.30, -0.25), (2.42, -0.17)]
ZSH = [(-2.42, 0.60), (-2.30, 0.632), (-1.75, 0.66), (-1.40, 0.648), (-0.6, 0.605), (0.4, 0.578), (1.35, 0.565), (1.90, 0.515),
       (2.22, 0.435), (2.36, 0.33), (2.42, 0.20)]
ZR = [(-2.42, 0.665), (-2.38, 0.728), (-2.30, 0.752), (-2.15, 0.758), (-2.05, 0.775), (-1.85, 0.842), (-1.60, 0.928), (-1.30, 0.998),
      (-1.0, 1.035), (-0.5, 1.055), (0.0, 1.06), (0.30, 1.045), (0.50, 1.012), (0.75, 0.945), (1.0, 0.838), (1.20, 0.735),
      (1.36, 0.648), (1.50, 0.605), (1.90, 0.535), (2.25, 0.465), (2.33, 0.43), (2.39, 0.36), (2.42, 0.24)]
BELT = [(-2.05, 0.772), (-1.85, 0.80), (-1.60, 0.775), (-1.2, 0.725), (-0.5, 0.68), (0.5, 0.665), (1.10, 0.668), (1.40, 0.632)]
GWR = [(-2.05, 0.66), (-1.6, 0.56), (-1.0, 0.575), (0.3, 0.60), (1.0, 0.68), (1.40, 0.75)]
GH0, GH1 = -2.05, 1.40            # greenhouse from the deck to the cowl

DOORS = {"front_l": (0.12, 0.98, 1), "front_r": (0.12, 0.98, -1), "rear_l": (-0.95, 0.06, 1), "rear_r": (-0.95, 0.06, -1)}
HOOD = (1.45, 2.30)
TRUNK = (-2.335, -2.07)
GAP = 0.0025


def cr(keys, x):
    """Catmull-Rom through the design keys (clamped ends)."""
    xs = [k[0] for k in keys]
    if x <= xs[0]:
        return keys[0][1]
    if x >= xs[-1]:
        return keys[-1][1]
    i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
    p0 = keys[max(i - 1, 0)]; p1 = keys[i]; p2 = keys[i + 1]; p3 = keys[min(i + 2, len(keys) - 1)]
    t = (x - p1[0]) / (p2[0] - p1[0])
    m1 = (p2[1] - p0[1]) / max(1e-6, (p2[0] - p0[0])) * (p2[0] - p1[0])
    m2 = (p3[1] - p1[1]) / max(1e-6, (p3[0] - p1[0])) * (p2[0] - p1[0])
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * p1[1] + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p2[1] + (t3 - t2) * m2


def section(x):
    """half section (y, z) points 0..12 from the bottom edge to the roof centre (left side, +Y)."""
    hw, zb, zsh, zr = cr(HW, x), cr(ZB, x), cr(ZSH, x), cr(ZR, x)
    g = smooth(GH0 - 0.02, GH0 + 0.20, x) * (1 - smooth(GH1 - 0.16, GH1, x))
    belt = cr(BELT, x) if GH0 <= x <= GH1 else zsh + 0.03
    belt = min(belt * g + (zsh + 0.03) * (1 - g), zr - 0.004)
    gwr = cr(GWR, x) * g + hw * 0.58 * (1 - g)
    gwb = hw - 0.085 * g - 0.10 * (1 - g)
    zsh = min(zsh, belt - 0.02)
    gm = (gwb + gwr) / 2 + 0.02 * g
    sc = smooth(-1.30, -0.95, x) * (1 - smooth(0.95, 1.30, x))      # sculpted (concave) lower door between the arches
    pts = [
        (hw - 0.13, zb),
        (hw - 0.035, zb + 0.022),
        (hw - 0.002 + 0.004 * sc, zb + 0.15),
        (hw + 0.004 - 0.045 * sc, zb + 0.46 * (zsh - zb)),
        (hw, zsh - 0.05),
        (hw - 0.010, zsh),
        (hw - 0.042, zsh + 0.026),
        (gwb, belt),
        (gm, belt + 0.55 * (zr - belt)),
        (gwr + 0.045, zr - 0.03),
        (gwr, zr - 0.006),
        (gwr * 0.5, zr + 0.004),
        (0.0, zr + 0.006),
    ]
    # round off the nose and the tail so the ends are not flat walls
    for xe, sg in ((XF, 1), (XR, -1)):
        d = (x - xe) * sg + 0.14
        if d > 0:
            t = min(1.0, d / 0.14)
            zc = (zb + zr) / 2
            fy = 1 - 0.26 * t ** 2; fz = 1 - 0.16 * t ** 2.5
            pts = [(py * fy, zc + (pz - zc) * fz) for py, pz in pts]
    return pts


def stations():
    xs = set()
    x = XR
    while x < XF - 1e-6:
        xs.add(round(x, 4)); x += 0.02
    xs.add(XF)
    for b in [d[0] for d in DOORS.values()] + [d[1] for d in DOORS.values()] + list(HOOD) + list(TRUNK):
        for dx in (-GAP, GAP):
            xs.add(round(b + dx, 4))
    xs = sorted(xs)
    # drop regular stations that sit too close to a gap pair
    out = []
    for x in xs:
        if out and x - out[-1] < 0.004 and not any(abs(x - (b + d)) < 1e-6 for b in _bounds() for d in (-GAP, GAP)):
            continue
        out.append(x)
    return out


def _bounds():
    return [d[0] for d in DOORS.values()] + [d[1] for d in DOORS.values()] + list(HOOD) + list(TRUNK)


# ------------------------------------------------------------------ piece classification
def classify(xm, k, side):
    """face between stations (mid x = xm) and section points k..k+1 on side (+1 / -1) -> piece name or None (gap)."""
    for nm, (x0, x1, s) in DOORS.items():
        if s == side and 2 <= k <= 8:
            if x0 - GAP < xm < x0 + GAP or x1 - GAP < xm < x1 + GAP:
                return None
            if x0 < xm < x1:
                return "door_" + nm + (":glass" if k >= 7 and _window(xm) else "")
    if HOOD[0] < xm < HOOD[1] and k >= 5:
        return "hood"
    if (HOOD[0] - GAP < xm < HOOD[0] + GAP or HOOD[1] - GAP < xm < HOOD[1] + GAP) and k >= 5:
        return None
    if TRUNK[0] < xm < TRUNK[1] and k >= 5:
        return "trunk"
    if (TRUNK[0] - GAP < xm < TRUNK[0] + GAP or TRUNK[1] - GAP < xm < TRUNK[1] + GAP) and k >= 5:
        return None
    if k >= 9 and 0.30 < xm < 1.34:
        return "glass_front"
    if k >= 9 and -2.02 < xm < -1.12:
        return "glass_rear"
    if k >= 9 and -1.12 <= xm <= 0.30:
        return "roof"
    if 7 <= k <= 8 and 0.02 <= xm <= 0.16:
        return "pillar"
    if 7 <= k <= 8 and _window(xm):
        return "glass_side"          # quarter windows behind the rear doors
    return "body"


def _window(xm):
    return (0.16 < xm < 1.28) or (-0.92 < xm < 0.02) or (-1.62 < xm < -0.98)


# ------------------------------------------------------------------ build
def coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL); bpy.context.scene.collection.children.link(c)
    return c


def mats():
    M["paint"] = mat("GTPaint", (0.012, 0.045, 0.16), 0.22, 0.85, coat=1.0)        # deep metallic Lumen blue
    M["glass"] = mat("GTGlass", (0.02, 0.025, 0.03), 0.02, 0.0)
    g = M["glass"]; b = g.node_tree.nodes["Principled BSDF"]
    b.inputs["Alpha"].default_value = 0.35
    try:
        g.surface_render_method = "BLENDED"
    except Exception:
        g.blend_method = "BLEND"
    M["blackgloss"] = mat("GTBlackGloss", (0.006, 0.006, 0.007), 0.12, 0.0, coat=1.0)
    M["trim"] = mat("GTTrimBlack", (0.015, 0.015, 0.016), 0.5)
    M["drl"] = mat("GTDRL", (0.9, 0.95, 1.0), 0.3, emit=(0.85, 0.92, 1.0), estr=8.0)
    M["tail"] = mat("GTTail", (0.5, 0.0, 0.0), 0.3, emit=(1.0, 0.02, 0.01), estr=6.0)
    M["lens"] = mat("GTLens", (0.05, 0.05, 0.06), 0.05, 0.6, coat=1.0)
    M["tip"] = mat("GTTip", (0.6, 0.6, 0.62), 0.25, 1.0)
    M["inner"] = mat("GTInner", (0.01, 0.01, 0.011), 0.8)
    M["mesh"] = mat("GTMesh", (0.01, 0.01, 0.011), 0.6, 0.0, bump=("voronoi", 90.0, 0.9))


PIECE_MAT = {"body": "paint", "hood": "paint", "trunk": "paint", "roof": "blackgloss", "glass_front": "glass",
             "glass_rear": "glass", "glass_side": "glass", "pillar": "blackgloss"}


def loft_pieces():
    xs = stations()
    secs = [section(x) for x in xs]
    pieces = {}

    def bmfor(nm):
        if nm not in pieces:
            pieces[nm] = (bmesh.new(), {})
        return pieces[nm]

    def vert(nm, key, co):
        bm, vm = bmfor(nm)
        if key not in vm:
            vm[key] = bm.verts.new(co)
        return vm[key]

    n = len(secs[0])
    for i in range(len(xs) - 1):
        xm = (xs[i] + xs[i + 1]) / 2
        for side in (1, -1):
            for k in range(n - 1):
                nm = classify(xm, k, side)
                if nm is None:
                    continue
                q = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
                vs = [vert(nm, (a, b, side if b < n - 1 else 0),
                           (xs[a], side * secs[a][b][0], secs[a][b][1])) for a, b in q]
                if side > 0:
                    vs = vs[::-1]          # outward normals on both sides
                bm, _ = pieces[nm]
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
    # nose / tail caps on the body
    bm, vm = bmfor("body")
    for idx, sgn in ((0, -1), (len(xs) - 1, 1)):
        ring = [vm.get((idx, k, 1)) for k in range(n - 1)] + [vm.get((idx, n - 1, 0))] + [vm.get((idx, k, -1)) for k in range(n - 2, -1, -1)]
        ring = [v for v in ring if v is not None]
        if len(ring) > 2:
            ring.append(bm.verts.new((xs[idx], 0.0, secs[idx][0][1])))
            c = sum((v.co for v in ring), Vector()) / len(ring)
            prev = ring
            for s_ in (0.86, 0.72, 0.58, 0.44, 0.30, 0.16):
                cur = [bm.verts.new(c + (v.co - c) * s_ + Vector((sgn * 0.035 * (1 - s_ * s_), 0, 0))) for v in ring]
                m_ = len(ring)
                for i_ in range(m_):
                    try:
                        f = bm.faces.new((prev[i_], prev[(i_ + 1) % m_], cur[(i_ + 1) % m_], cur[i_]))
                        f.normal_update()
                        if f.normal.x * sgn < 0:
                            f.normal_flip()
                    except ValueError:
                        pass
                prev = cur
            cv = bm.verts.new(c + Vector((sgn * 0.035, 0, 0)))
            for i_ in range(len(prev)):
                f = bm.faces.new((prev[i_], prev[(i_ + 1) % len(prev)], cv))
                f.normal_update()
                if f.normal.x * sgn < 0:
                    f.normal_flip()
    out = {}
    for nm, (bm, _) in pieces.items():
        base = nm.split(":")[1] if ":" in nm else nm
        matname = "glass" if base == "glass" else PIECE_MAT.get(base, "paint")
        o = ib.obj("gt_" + nm.replace(":", "_"), bm, matname)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll().objects.link(o)
        out[nm] = o
    return out


def solidify(o, t, offset=-1):
    m = o.modifiers.new("solid", "SOLIDIFY"); m.thickness = t; m.offset = offset
    m.material_offset = 0
    return m


def apply_all(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)


def arches(body):
    """cut the four wheel arches (r 0.425, 3 cm round the tyre) and add flared lips + black liners."""
    parts = []
    cutters = []
    for x in (WX, -WX):
        for s in (1, -1):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=0.425, radius2=0.425, depth=0.8)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
            bmesh.ops.translate(bm, verts=bm.verts, vec=(x, s * 1.02, WZ + 0.02))
            me = bpy.data.meshes.new("arch_cut"); bm.to_mesh(me); bm.free()
            c = bpy.data.objects.new("arch_cut", me); coll().objects.link(c); cutters.append(c)
            m = body.modifiers.new("arch", "BOOLEAN"); m.object = c; m.operation = "DIFFERENCE"; m.solver = "EXACT"
    apply_all(body)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    for x in (WX, -WX):
        for s in (1, -1):
            # lip following the arch edge on the body surface
            pts = []
            for i in range(41):
                a = math.radians(-8 + 196 * i / 40)
                px = x + 0.43 * math.cos(a); pz = WZ + 0.02 + 0.43 * math.sin(a)
                if pz < cr(ZB, px) + 0.01:
                    continue
                pts.append(Vector((px, s * (cr(HW, px) - 0.004), pz)))
            if len(pts) > 2:
                import chassis_build as cb
                lip = cb.tube("gt_arch_lip_%d_%d" % (int(x > 0), s), pts, 0.011, "paint", 10)
                for cc in list(lip.users_collection):
                    cc.objects.unlink(lip)
                coll().objects.link(lip); parts.append(lip)
            # liner (black half-cylinder inside the arch)
            bm = bmesh.new(); seg = 40; ya, yb = s * 0.60, s * (cr(HW, x) - 0.02)
            ring_a, ring_b = [], []
            for i in range(seg + 1):
                a = math.radians(-5 + 190 * i / seg)
                ring_a.append(bm.verts.new((x + 0.44 * math.cos(a), ya, WZ + 0.02 + 0.44 * math.sin(a))))
                ring_b.append(bm.verts.new((x + 0.44 * math.cos(a), yb, WZ + 0.02 + 0.44 * math.sin(a))))
            for i in range(seg):
                bm.faces.new((ring_a[i], ring_a[i + 1], ring_b[i + 1], ring_b[i]))
            o = ib.obj("gt_liner_%d_%d" % (int(x > 0), s), bm, "inner")
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            coll().objects.link(o); parts.append(o)
    return parts


def place(name, c, size, base, rot=(0, 0, 0), bevel=0.004):
    o = ib.rbox(name, c, size, base, rot=rot, bevel=bevel)
    for cc in list(o.users_collection):
        cc.objects.unlink(o)
    coll().objects.link(o)
    return o


def surf_x(bvh, y, z, front=True):
    """x of the body surface at (y, z), hitting from the front (+X) or the rear (-X)."""
    o = Vector((3.5 if front else -3.5, y, z)); d = Vector((-1 if front else 1, 0, 0))
    h = bvh.ray_cast(o, d)
    return h[0].x if h[0] else None


def surf_patch(name, bvh, front, y0, y1, zf0, zf1, nu, nv, base, off=0.003, depth=0.006):
    """thin shell that hugs the end faces: grid over y0..y1, z = zf0(y)..zf1(y), ray-cast from the front (+X) or rear.
    Rays that miss the end face (past a rounded corner or under the bumper) borrow the x of the nearest good hit."""
    d = Vector((-1, 0, 0)) if front else Vector((1, 0, 0))
    G = []
    for i in range(nu):
        y = y0 + (y1 - y0) * i / (nu - 1)
        row = []
        for j in range(nv):
            z = zf0(y) + (zf1(y) - zf0(y)) * j / (nv - 1)
            h = bvh.ray_cast(Vector((4.0 if front else -4.0, y, z)), d)
            ok = h[0] is not None and ((front and h[0].x > XF - 0.40) or ((not front) and h[0].x < XR + 0.40))
            row.append((Vector((0, y, z)), h[0] if ok else None, h[1] if ok else None))
        G.append(row)
    good = [(i, j) for i in range(nu) for j in range(nv) if G[i][j][1] is not None]
    if not good:
        return None
    bm = bmesh.new(); F = []; B = []
    for i in range(nu):
        rf, rb = [], []
        for j in range(nv):
            p, hit, n = G[i][j]
            if hit is None:                     # prefer a good hit in the same column (same y), then anywhere
                gi, gj = min(good, key=lambda g: (0 if g[0] == i else 1000) + (g[0] - i) ** 2 + (g[1] - j) ** 2)
                hit = Vector((G[gi][gj][1].x, p.y, p.z)); n = -d
            n = n.normalized()
            if n.dot(-d) < 0:
                n = -n
            rf.append(bm.verts.new(hit + n * off)); rb.append(bm.verts.new(hit + n * (off - depth)))
        F.append(rf); B.append(rb)
    ib.grid_solid(bm, F, B)
    o = ib.obj(name, bm, base, 1)
    for cc in list(o.users_collection):
        cc.objects.unlink(o)
    coll().objects.link(o)
    return o


OPENINGS = {   # name: (y0, y1, z0, z1, corner radius, x_back)  - real cut-outs in the nose
    "intake": (-0.58, 0.58, -0.165, 0.095, 0.055, 2.18),
    "curtain_l": (0.665, 0.80, -0.09, 0.17, 0.03, 2.10),
    "curtain_r": (-0.80, -0.665, -0.09, 0.17, 0.03, 2.10),
}


def rrect(y0, y1, z0, z1, r, n=6):
    pts = []
    for cy, cz, a0 in ((y1 - r, z1 - r, 0), (y0 + r, z1 - r, 90), (y0 + r, z0 + r, 180), (y1 - r, z0 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cy + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def prism(name, outline, x0, x1, base, inward=False):
    bm = bmesh.new()
    A = [bm.verts.new((x0, y, z)) for y, z in outline]; B = [bm.verts.new((x1, y, z)) for y, z in outline]
    n = len(outline)
    for i in range(n):
        bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    if not inward:
        bm.faces.new(A); bm.faces.new(B[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if inward:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return ib.obj(name, bm, base, 0)


def hex_panel(name, outline_box, x, cell=0.036, wall=0.0055, depth=0.014):
    """real honeycomb: hex rings (cell across-flats ~ cell) inside the opening, extruded."""
    y0, y1, z0, z1, r = outline_box
    bm = bmesh.new()
    R = cell / math.sqrt(3); Ri = R - wall / math.cos(math.radians(30))
    dy, dz = cell, 1.5 * R
    j = 0; z = z0 - R
    while z < z1 + R:
        y = y0 - cell + (cell / 2 if j % 2 else 0)
        while y < y1 + cell:
            # keep cells whose centre is inside the rounded opening (slightly larger so the edge is filled)
            if y0 - 0.01 < y < y1 + 0.01 and z0 - 0.01 < z < z1 + 0.01:
                o = [bm.verts.new((x, y + R * math.sin(math.radians(60 * k)), z + R * math.cos(math.radians(60 * k)))) for k in range(6)]
                i_ = [bm.verts.new((x, y + Ri * math.sin(math.radians(60 * k)), z + Ri * math.cos(math.radians(60 * k)))) for k in range(6)]
                for k in range(6):
                    bm.faces.new((o[k], o[(k + 1) % 6], i_[(k + 1) % 6], i_[k]))
            y += dy
        z += dz; j += 1
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=depth)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return ib.obj(name, bm, "trim", 0, smooth_=False)


def front_openings(body):
    """cut the intake and the two air curtains into the nose, then fill them: black duct walls, a real 3D honeycomb
    set back inside the intake, three vertical fins in each curtain, a gloss-black frame round every opening."""
    import chassis_build as cb
    parts = []
    cutters = []
    for nm, (y0, y1, z0, z1, r, xb) in OPENINGS.items():
        c = prism("cut_" + nm, rrect(y0, y1, z0, z1, r), 2.70, xb, "inner")
        for cc in list(c.users_collection):
            cc.objects.unlink(c)
        coll().objects.link(c); cutters.append(c)
        m = body.modifiers.new("cut_" + nm, "BOOLEAN"); m.object = c; m.operation = "DIFFERENCE"; m.solver = "EXACT"
    apply_all(body)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(body.data); bvh = BVHTree.FromBMesh(bm); bm.free()
    for nm, (y0, y1, z0, z1, r, xb) in OPENINGS.items():
        out = rrect(y0, y1, z0, z1, r)
        # duct walls (seen inside the opening), back wall
        xf = max((surf_x(bvh, y, z) or 2.3) for y, z in out[::4]) + 0.02
        duct = prism("gt_duct_" + nm, rrect(y0 + 0.002, y1 - 0.002, z0 + 0.002, z1 - 0.002, r), xf, xb + 0.02, "inner", inward=True)
        parts.append(link_body(duct, "body"))
        back = prism("gt_duct_back_" + nm, rrect(y0, y1, z0, z1, r), xb + 0.03, xb + 0.02, "inner")
        parts.append(link_body(back, "body"))
        # frame: gloss-black tube hugging the cut edge on the surface
        ring = []
        for y, z in out:
            h = bvh.ray_cast(Vector((3.5, y, z)), Vector((-1, 0, 0)))
            ring.append(Vector((h[0].x if h[0] else xf, y, z)))
        ring.append(ring[0])
        parts.append(link_body(cb.tube("gt_frame_" + nm, ring, 0.0065, "blackgloss", 8), "body"))
        if nm == "intake":
            xs = [p.x for p in ring]
            hp = hex_panel("gt_honeycomb", (y0, y1, z0, z1, r), min(xs) - 0.045)
            parts.append(link_body(hp, "body"))
        else:
            for k in range(3):
                y = y0 + (y1 - y0) * (k + 1) / 4
                parts.append(link_body(place("gt_curtain_fin_%s_%d" % (nm, k), (min(p.x for p in ring) - 0.03, y, (z0 + z1) / 2),
                                             (0.06, 0.006, z1 - z0 - 0.02), "blackgloss", rot=(0, 0, math.radians(-12 if y > 0 else 12)),
                                             bevel=0.002), "body"))
    return parts


def details(body, pieces):
    parts = []
    bm = bmesh.new(); bm.from_mesh(body.data); bm.transform(body.matrix_world)
    for pn in ("hood", "trunk"):
        bm.from_mesh(pieces[pn].data)
    bvh = BVHTree.FromBMesh(bm); bm.free()
    add = lambda o: o is not None and parts.append(o)
    for s in (1, -1):
        ya, yb = (0.46, 0.90) if s > 0 else (-0.90, -0.46)
        rise = lambda y: (abs(y) - 0.46) / 0.44
        # slim swept headlight: dark lens, LED blade along its top edge, a drop at the outer corner
        add(surf_patch("gt_head_lens_%d" % s, bvh, True, ya, yb, lambda y: 0.315 + 0.085 * rise(y),
                       lambda y: 0.365 + 0.085 * rise(y), 14, 4, "lens", 0.002, 0.008))
        add(surf_patch("gt_drl_%d" % s, bvh, True, ya, yb, lambda y: 0.356 + 0.085 * rise(y),
                       lambda y: 0.364 + 0.085 * rise(y), 14, 2, "drl", 0.004, 0.004))
        yc = s * 0.87
        add(surf_patch("gt_drl_drop_%d" % s, bvh, True, min(yc, yc - s * 0.02), max(yc, yc - s * 0.02),
                       lambda y: 0.20, lambda y: 0.39, 3, 6, "drl", 0.004, 0.004))
    # black lower valance that follows the nose, and a thin splitter lip joined to it (3-4 cm proud)
    add(surf_patch("gt_valance", bvh, True, -0.86, 0.86, lambda y: -0.255, lambda y: -0.175 + 0.03 * (y / 0.86) ** 2,
                   35, 4, "trim", 0.003, 0.012))
    lip = []
    for i in range(41):
        y = -0.80 + 1.60 * i / 40
        x = surf_x(bvh, y * 0.98, -0.20)
        lip.append((y, x if x is not None and x > XF - 0.40 else None))
    good = [l for l in lip if l[1] is not None]
    if good:
        bm = bmesh.new(); rows = []
        for y, x in lip:
            if x is None:
                x = min(good, key=lambda g: abs(g[0] - y))[1]
            e = (abs(y) / 0.80) ** 4
            curl = 0.012 * e                                      # ends sweep up slightly
            pr = 0.035 * (1 - e) + 0.004                          # and tuck back into the corner
            prof = [(x + pr, -0.262 + curl), (x + pr - 0.005, -0.250 + curl), (x - 0.12, -0.250), (x - 0.12, -0.266), (x + pr - 0.005, -0.270 + curl)]
            rows.append([bm.verts.new((px, y, pz)) for px, pz in prof])
        for r0, r1 in zip(rows, rows[1:]):
            for k in range(len(r0)):
                bm.faces.new((r0[k], r0[(k + 1) % len(r0)], r1[(k + 1) % len(r0)], r1[k]))
        bm.faces.new(rows[0]); bm.faces.new(rows[-1][::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = ib.obj("gt_splitter", bm, "blackgloss", 1)
        parts.append(link_body(o, "body"))
    # rear: full-width light bar inside a dark lens band, lower diffuser band
    tz = lambda y, a: a + 0.03 * (abs(y) / 0.9) ** 3          # the band lifts slightly as it wraps the corners
    add(surf_patch("gt_tail_lens", bvh, False, -0.90, 0.90, lambda y: tz(y, 0.488), lambda y: tz(y, 0.542), 45, 4, "lens", 0.002, 0.008))
    add(surf_patch("gt_tail_l", bvh, False, 0.075, 0.88, lambda y: tz(y, 0.507), lambda y: tz(y, 0.523) + 0.012 * (abs(y) > 0.70), 24, 2, "tail", 0.004, 0.004))
    add(surf_patch("gt_tail_r", bvh, False, -0.88, -0.075, lambda y: tz(y, 0.507), lambda y: tz(y, 0.523) + 0.012 * (abs(y) > 0.70), 24, 2, "tail", 0.004, 0.004))
    # LUMEN signature light line across the nose (gap in the middle for the lit emblem)
    for s_, (ya, yb) in ((1, (0.085, 0.47)), (-1, (-0.47, -0.085))):
        add(surf_patch("gt_lightline_%d" % s_, bvh, True, ya, yb, lambda y: 0.356, lambda y: 0.364, 12, 2, "drl", 0.004, 0.004))
    parts.extend(brand_bits(bvh))
    # 6 rear diffuser band: arched top edge, exhaust tips sit inside it, fins tucked under, closed under-tray
    add(surf_patch("gt_diffuser_band", bvh, False, -0.80, 0.80, lambda y: -0.25,
                   lambda y: -0.075 - 0.06 * (abs(y) / 0.8) ** 2, 33, 6, "trim", 0.003, 0.012))
    import chassis_build as cb
    xr = surf_x(bvh, 0, -0.16, front=False) or -2.33
    for k in range(5):
        parts.append(place("gt_diffuser_fin_%d" % k, (xr + 0.10, -0.30 + 0.15 * k, -0.222), (0.20, 0.008, 0.04), "trim",
                           rot=(0, math.radians(-10), 0), bevel=0.003))
    parts.append(place("gt_undertray_rear", (xr + 0.24, 0, -0.248), (0.42, 1.36, 0.01), "trim", bevel=0.003))
    for y in (-0.44, -0.31, 0.31, 0.44):
        o = cb.cyl("gt_tip_%d" % int(y * 100), (xr - 0.02, y, -0.14), 0.042, 0.09, (1, 0, 0), "tip", 28)
        for cc in list(o.users_collection):
            cc.objects.unlink(o)
        coll().objects.link(o); parts.append(o)
        o = cb.cyl("gt_tip_in_%d" % int(y * 100), (xr - 0.064, y, -0.14), 0.035, 0.004, (1, 0, 0), "inner", 28)
        for cc in list(o.users_collection):
            cc.objects.unlink(o)
        coll().objects.link(o); parts.append(o)
    # black side skirts (make the body look lower)
    for s in (1, -1):
        parts.append(place("gt_skirt_%d" % s, (0.0, s * (cr(HW, 0) - 0.03), -0.225), (2.0, 0.07, 0.16), "trim", bevel=0.025))
    return parts


def door_bits(pieces):
    """mirrors, flush handles, belt caps and shut faces that travel with each door (named for their bone)."""
    parts = []
    for nm, (x0, x1, s) in DOORS.items():
        bone = "door_" + nm
        hw = cr(HW, (x0 + x1) / 2)
        hx = x0 + 0.16 if nm.startswith("front") else x0 + 0.13      # at the trailing (free) edge, away from the hinge
        o = place("gt_handle_" + nm, (hx, s * (cr(HW, hx) + 0.004), 0.615), (0.16, 0.012, 0.022), "tip", bevel=0.006)
        o["bone"] = bone; parts.append(o)
        # belt cap between the inner panel (0.80) and the window (gwb)
        xm = (x0 + x1) / 2
        o = place("gt_beltcap_" + nm, (xm, s * 0.84, cr(BELT, xm) - 0.012), (x1 - x0 - 0.02, 0.10, 0.012), "trim", bevel=0.003)
        o["bone"] = bone; parts.append(o)
        for xe in (x0 + 0.006, x1 - 0.006):
            o = place("gt_shut_%s_%d" % (nm, int(xe * 1000)), (xe, s * 0.875, 0.17), (0.008, 0.15, 0.88), "paint", bevel=0.002)
            o["bone"] = bone; parts.append(o)
        if nm.startswith("front"):
            parts += door_mirror(nm, s, bone)
    return parts


def door_mirror(nm, s, bone):
    """outside mirror: a sail base sitting on the shoulder at the window corner, a swept arm, an aero housing with
    a flat back carrying the glass, and an amber repeater - all on the door's bone."""
    import chassis_build as cb
    parts = []
    xb = 0.905
    sec = section(xb)
    p6, p7 = Vector((xb, s * sec[6][0], sec[6][1])), Vector((xb, s * sec[7][0], sec[7][1]))
    base_c = (p6 + p7) / 2 + Vector((0, 0, 0.012))
    # sail base: a wedge that fills the corner between the shoulder and the glass
    def bf(u, v):            # u along x (-1 rear .. 1 front), v from the glass (0) to the shoulder edge (1)
        x = xb + 0.055 * u - 0.02 * v
        y = s * (sec[7][0] + (sec[6][0] + 0.012 - sec[7][0]) * v)
        z = sec[7][1] + (sec[6][1] - sec[7][1]) * v + 0.045 * (1 - v) * (1 - u * u) ** 0.5 + 0.004
        return Vector((x, y, z))
    o = ib.shell("gt_mirror_base_" + nm, 9, 6, bf, lambda u, v: Vector((0, 0, -0.03)), "blackgloss", 1)
    parts.append(link_body(o, bone))
    # housing (aero: round nose, flat back, slightly narrower at the outer end)
    hc = Vector((xb - 0.02, s * (sec[6][0] + 0.155), base_c.z + 0.055))
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    for v in bm.verts:
        out = (s * v.co.y + 1) / 2
        v.co.x *= 0.07 if v.co.x > 0 else 0.018
        v.co.z *= 0.058 * (1 - 0.12 * out)
        v.co.y *= 0.112
    o = ib.obj("gt_mirror_" + nm, bm, "paint", 1)
    o.location = hc; o.rotation_euler = (0, 0, -s * math.radians(5))
    parts.append(link_body(o, bone))
    # elliptical glass set just inside the flat back of the housing
    bmg = bmesh.new(); ring_ = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        ring_.append(bmg.verts.new((0, 0.100 * math.cos(a), 0.049 * math.sin(a))))
    bmg.faces.new(ring_)
    bmesh.ops.solidify(bmg, geom=bmg.faces[:], thickness=0.002)
    g = ib.obj("gt_mirror_glass_" + nm, bmg, "tip", 0, smooth_=False)
    g.location = hc + Vector((-0.0185, 0, 0)); g.rotation_euler = (0, 0, -s * math.radians(5))
    parts.append(link_body(g, bone))
    rep = place("gt_mirror_repeater_" + nm, hc + Vector((0.05, s * 0.065, -0.028)), (0.012, 0.055, 0.006), "amber",
                rot=(0, math.radians(-30), -s * math.radians(20)), bevel=0.002)
    rep["bone"] = bone; parts.append(rep)
    # arm from the base up and out into the housing
    a0 = base_c + Vector((0.0, s * 0.012, 0.012)); a1 = hc + Vector((0.01, -s * 0.085, -0.02))
    arm = cb.bar("gt_mirror_arm_" + nm, a0, a1, (0.045, 0.022), "blackgloss", bevel=0.009)
    parts.append(link_body(arm, bone))
    return parts


def link_body(o, bone):
    for cc in list(o.users_collection):
        cc.objects.unlink(o)
    coll().objects.link(o); o["bone"] = bone
    return o


def cabin_bits():
    """inside rear-view mirror on the windscreen, sun visors and a headliner that follows the roof."""
    import chassis_build as cb
    parts = []
    zt = cr(ZR, 0.40) - 0.012
    parts.append(link_body(place("gt_rvm_mount", (0.40, 0, zt - 0.012), (0.07, 0.06, 0.025), "trim", bevel=0.008), "body"))
    parts.append(link_body(place("gt_rvm_sensor", (0.43, 0, zt - 0.008), (0.06, 0.10, 0.02), "trim", bevel=0.006), "body"))
    rc = Vector((0.315, 0.0, zt - 0.105)); yaw = math.radians(-9)      # turned a little toward the driver (+Y)
    stem = cb.tube("gt_rvm_stem", [Vector((0.39, 0, zt - 0.02)), Vector((0.36, 0, zt - 0.055)), rc + Vector((0.018, 0, 0.012))], 0.008, "trim", 10)
    parts.append(link_body(stem, "body"))
    parts.append(link_body(cb.cyl("gt_rvm_ball", rc + Vector((0.018, 0, 0.012)), 0.012, 0.02, (1, 0, 0), "trim", 16), "body"))
    o = place("gt_rvm_body", rc, (0.03, 0.27, 0.072), "trim", rot=(0, math.radians(-6), yaw), bevel=0.014)
    parts.append(link_body(o, "body"))
    g = place("gt_rvm_glass", rc + Vector((-0.0155, 0, 0)), (0.003, 0.25, 0.06), "tip", rot=(0, math.radians(-6), yaw), bevel=0.012)
    parts.append(link_body(g, "body"))
    for s in (1, -1):
        v = place("gt_visor_%d" % s, (0.25, s * 0.37, cr(ZR, 0.25) - 0.035), (0.17, 0.36, 0.022), "soft",
                  rot=(0, math.radians(8), 0), bevel=0.01)
        parts.append(link_body(v, "body"))
        parts.append(link_body(place("gt_visor_clip_%d" % s, (0.30, s * 0.17, cr(ZR, 0.30) - 0.03), (0.02, 0.02, 0.02), "trim",
                                     bevel=0.004), "body"))
    def hf(u, v):
        x = 0.26 - 1.33 * v
        return Vector((x, u * (cr(GWR, x) - 0.03), cr(ZR, x) - 0.022 - 0.01 * (1 - u * u)))
    o = ib.shell("gt_headliner", 15, 21, hf, lambda u, v: Vector((0, 0, 0.008)), "fabric", 1)
    parts.append(link_body(o, "body"))
    return parts


def brand_bits(bvh):
    """LUMEN emblem on the nose (lit star) and in the tail bar, LUMEN + GT on the tail, emblems on the wheel caps and
    the steering wheel hub, lit sill plates, cyan calipers and a cyan ambient strip on the dash."""
    import brand, chassis_build as cb
    brand.mats()
    parts = []
    def on_end(name, y, z, front, dia, up=(0, 0, 1), kind="emblem", text=None, h=0.03):
        d = Vector((-1, 0, 0)) if front else Vector((1, 0, 0))
        hit = bvh.ray_cast(Vector((4.0 if front else -4.0, y, z)), d)
        if hit[0] is None:
            return None
        n = hit[1].normalized()
        if n.dot(-d) < 0:
            n = -n
        if kind == "emblem":
            o = brand.emblem(name, dia)
        else:
            o = brand.text_mesh(name, text, h, "logo", 0.003, 1.5)
        link_body(o, "body")
        brand.orient(o, hit[0] + n * 0.004, n, up)
        o["bone"] = "body"; parts.append(o)
        return o
    on_end("lumen_emblem_front", 0.0, 0.36, True, 0.11)
    on_end("lumen_emblem_rear", 0.0, 0.515, False, 0.085)
    on_end("lumen_wordmark_rear", 0.0, 0.445, False, 0, kind="text", text="LUMEN", h=0.034)
    on_end("lumen_gt_badge", -0.50, 0.445, False, 0, kind="text", text="GT", h=0.03)
    # wheel caps (face outward, logo upright), steering wheel hub
    for tag, x, y in (("FL", WX, WY), ("FR", WX, -WY), ("RL", -WX, WY), ("RR", -WX, -WY)):
        sd = 1 if y > 0 else -1
        o = link_body(brand.emblem("lumen_cap_" + tag, 0.05), "wheel_" + tag)
        brand.orient(o, Vector((x, y + sd * 0.105, WZ)), Vector((0, sd, 0)), (0, 0, 1))
        o["bone"] = "wheel_" + tag; parts.append(o)
    c = Vector((ib.SX(370), ib.SEAT_Y, ib.SZ(128))); n = Vector((-0.914, 0, 0.405)).normalized()
    o = link_body(brand.emblem("lumen_wheel_hub", 0.055), "steering_wheel")
    brand.orient(o, c + n * 0.05, n, (0.405, 0, 0.914)); o["bone"] = "steering_wheel"; parts.append(o)
    # lit sill plates at both door openings, both sides
    for s in (1, -1):
        for x in (0.55, -0.45):
            p = place("lumen_sill_%d_%d" % (s, int(x * 100)), (x, s * 0.80, 0.064), (0.30, 0.05, 0.006), "sill", bevel=0.003)
            p["bone"] = "body"; parts.append(p)
            t = brand.text_mesh("lumen_sill_txt_%d_%d" % (s, int(x * 100)), "LUMEN", 0.022, "cyan_lit", 0.002, 1.6)
            link_body(t, "body")
            brand.orient(t, Vector((x, s * 0.80, 0.0685)), (0, 0, 1), (0, s, 0))
            t["bone"] = "body"; parts.append(t)
    # cyan ambient strip under the dash top edge
    strip = cb.tube("lumen_ambient_dash", [Vector((0.812, y, 0.652)) for y in [0.12 - 0.80 * i / 20 for i in range(21)]], 0.0035, "cyan_lit", 8)
    parts.append(link_body(strip, "body"))
    # brand colour on the calipers (shared platform material)
    cm = bpy.data.materials.get("Caliper")
    if cm:
        b = cm.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*brand.CYAN, 1); b.inputs["Roughness"].default_value = 0.3
        cm.diffuse_color = (*brand.CYAN, 1)
    return parts


def cowl():
    """black cowl panel filling the trough between the hood's rear edge and the windscreen, with two wipers."""
    import chassis_build as cb
    xs = [1.325 + 0.13 * i / 8 for i in range(9)]
    bm = bmesh.new(); rows = []
    for x in xs:
        sec = section(x)
        pts = [(y, z) for y, z in sec[8:]]
        full = pts + [(-y, z) for y, z in pts[::-1][1:]]
        rows.append([bm.verts.new((x, y, z + 0.004)) for y, z in full])
    for r0, r1 in zip(rows, rows[1:]):
        for k in range(len(r0) - 1):
            bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.004)
    parts = [link_body(ib.obj("gt_cowl", bm, "trim", 1), "body")]
    for k, (y0, y1) in enumerate(((0.62, -0.08), (-0.05, -0.62))):
        pts = []
        for i in range(12):
            y = y0 + (y1 - y0) * i / 11
            x = 1.33 - 0.06 * math.sin(math.pi * i / 11)
            sec = section(x)
            z = max(p[1] for p in sec[9:]) + 0.012
            pts.append(Vector((x, y, z)))
        parts.append(link_body(cb.tube("gt_wiper_%d" % k, pts, 0.006, "blackgloss", 8), "body"))
    return parts


def window_line():
    import chassis_build as cb
    parts = []
    spans = [("body", 1.30, 0.985), ("door_front", 0.975, 0.125), ("body", 0.115, 0.065), ("door_rear", 0.055, -0.945),
             ("body", -0.955, -1.62)]
    for s in (1, -1):
        sd = "l" if s > 0 else "r"
        for k, (bn, xa, xb) in enumerate(spans):
            pts = []
            for i in range(25):
                x = xa + (xb - xa) * i / 24
                pz = section(x)[7]
                pts.append(Vector((x, s * (pz[0] + 0.004), pz[1] + 0.004)))
            o = cb.tube("gt_chrome_%s_%d" % (sd, k), pts, 0.0055, "tip", 8)
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            coll().objects.link(o)
            o["bone"] = (bn + "_" + sd) if bn != "body" else "body"
            parts.append(o)
    return parts


def fair(o):
    """fairing pass: Laplacian-smooth the surface only where the loft changes topology - the C-pillar / deck / tail
    corners and the cowl / A-pillar base - so those areas stop looking crumpled. Open edges (panel gaps) stay put."""
    me = o.data
    vg = o.vertex_groups.new(name="fair")
    bm = bmesh.new(); bm.from_mesh(me)
    w = {}
    for v in bm.verts:
        x, z = v.co.x, v.co.z
        if v.is_boundary or z < 0.50:
            continue
        a = smooth(-1.55, -1.85, x) if x < 0 else smooth(1.10, 1.28, x) * (1 - smooth(1.62, 1.80, x))
        if a > 0:
            w[v.index] = a
    bm.free()
    for i, a in w.items():
        vg.add([i], a, "REPLACE")
    m = o.modifiers.new("fair", "LAPLACIANSMOOTH")
    m.vertex_group = "fair"; m.iterations = 12; m.lambda_factor = 0.6; m.lambda_border = 0.0
    m.use_volume_preserve = True; m.use_normalized = True
    apply_all(o)
    g = o.vertex_groups.get("fair")
    if g:
        o.vertex_groups.remove(g)


def build():
    for o in list(coll().objects):
        bpy.data.objects.remove(o, do_unlink=True)
    mats()
    pieces = loft_pieces()
    parts = []
    for nm, o in pieces.items():
        base = nm.split(":")[0]
        bone = base if base.startswith("door_") else {"hood": "hood", "trunk": "trunk"}.get(base, "body")
        o["bone"] = bone
        if nm in ("body", "trunk", "hood"):
            fair(o)
        if "glass" not in nm:
            solidify(o, 0.010)
            if nm == "body":
                apply_all(o)
        parts.append(o)
    parts += arches(pieces["body"])
    parts += front_openings(pieces["body"])
    parts += details(pieces["body"], pieces)
    parts += door_bits(pieces)
    parts += window_line()
    parts += cabin_bits()
    parts += cowl()
    for o in parts:
        if "bone" not in o.keys():
            o["bone"] = "body"
        for p in o.data.polygons:
            p.use_smooth = True
    return parts


if __name__ == "__main__":
    print("GT_OK", len(build()))
