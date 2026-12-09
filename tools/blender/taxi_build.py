"""Clean NYC taxi built from code in Blender (run inside Blender: exec(open(path).read())).
Space: +X front, +Y left, Z up, ground z=0, metres. Left-hand drive (driver at +Y).
Wheel centres x +-1.423, y +-0.875, z 0.393 (r 0.393) to fit the existing Unreal vehicle rig."""
import bpy, bmesh, math
from mathutils import Vector

WX, WY, WZ, WR = 1.423, 0.875, 0.393, 0.393
COL = "TaxiNew"


# ------------------------------------------------------------------ helpers
def lerp_keys(keys, x):
    """keys: sorted list of (x, v) ascending x; smooth (cosine) interpolation."""
    if x <= keys[0][0]:
        return keys[0][1]
    for (x0, v0), (x1, v1) in zip(keys, keys[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            t = (1 - math.cos(t * math.pi)) / 2
            return v0 + (v1 - v0) * t
    return keys[-1][1]


def coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL)
        bpy.context.scene.collection.children.link(c)
    return c


def new_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    o = bpy.data.objects.new(name, me)
    coll().objects.link(o)
    return o


MATS = {
    # name: (base rgba, metallic, roughness, extra)
    "Paint": ((0.80, 0.33, 0.0, 1), 0.0, 0.16, {"coat": 1.0}),
    "Glass": ((0.08, 0.10, 0.11, 0.25), 0.0, 0.03, {"alpha": 0.25}),
    "Trim": ((0.025, 0.025, 0.028, 1), 0.0, 0.55, {}),
    "Chrome": ((0.9, 0.9, 0.92, 1), 1.0, 0.08, {}),
    "Rubber": ((0.02, 0.02, 0.02, 1), 0.0, 0.85, {}),
    "Rim": ((0.80, 0.81, 0.83, 1), 1.0, 0.22, {}),
    "Headliner": ((0.55, 0.53, 0.5, 1), 0.0, 0.9, {}),
    "Dash": ((0.05, 0.05, 0.055, 1), 0.0, 0.6, {}),
    "Seat": ((0.09, 0.085, 0.08, 1), 0.0, 0.5, {}),
    "Carpet": ((0.04, 0.04, 0.04, 1), 0.0, 0.95, {}),
    "DoorCard": ((0.12, 0.115, 0.11, 1), 0.0, 0.7, {}),
    "Well": ((0.015, 0.015, 0.015, 1), 0.0, 0.9, {}),
    "HeadLight": ((0.95, 0.95, 0.9, 1), 0.0, 0.05, {"emit": (1, 0.97, 0.9)}),
    "TailLight": ((0.6, 0.02, 0.02, 1), 0.0, 0.1, {"emit": (1, 0.05, 0.03)}),
    "Indicator": ((1.0, 0.45, 0.02, 1), 0.0, 0.1, {}),
    "Mirror": ((0.95, 0.95, 0.95, 1), 1.0, 0.0, {}),
    "SignLight": ((0.95, 0.92, 0.8, 1), 0.0, 0.2, {"emit": (1, 0.95, 0.75)}),
    "Plate": ((0.92, 0.88, 0.6, 1), 0.0, 0.5, {}),
    "Gauge": ((0.02, 0.02, 0.03, 1), 0.0, 0.2, {"emit": (0.2, 0.5, 1.0)}),
    "Partition": ((0.12, 0.14, 0.15, 0.10), 0.0, 0.03, {"alpha": 0.10}),
    "Lens": ((0.95, 0.95, 0.97, 0.12), 0.0, 0.02, {"alpha": 0.12}),
    "TailDark": ((0.25, 0.01, 0.01, 1), 0.0, 0.08, {}),
    "Checker": ((0.012, 0.012, 0.012, 1), 0.0, 0.35, {}),
    "MeterRed": ((0.9, 0.02, 0.01, 1), 0.0, 0.2, {"emit": (1, 0.05, 0.02)}),
    "Leather": ((0.03, 0.028, 0.026, 1), 0.0, 0.42, {}),
    "Dial": ((0.01, 0.01, 0.012, 1), 0.0, 0.25, {}),
    "Needle": ((1.0, 0.25, 0.02, 1), 0.0, 0.3, {"emit": (1, 0.3, 0.05)}),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, met, rough, ex = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = col
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rough
    if "coat" in ex:
        b.inputs["Coat Weight"].default_value = ex["coat"]
        b.inputs["Coat Roughness"].default_value = 0.03
    if "alpha" in ex:
        b.inputs["Alpha"].default_value = ex["alpha"]
        m.surface_render_method = "BLENDED" if hasattr(m, "surface_render_method") else None
    if "emit" in ex:
        b.inputs["Emission Color"].default_value = (*ex["emit"], 1)
        b.inputs["Emission Strength"].default_value = 0.0
    m.diffuse_color = col
    return m


def set_mats(o, names):
    idx = [p.material_index for p in o.data.polygons]
    o.data.materials.clear()
    for n in names:
        o.data.materials.append(mat(n))
    for p, i in zip(o.data.polygons, idx):
        p.material_index = i


def mod_apply(o, m):
    bpy.context.view_layer.objects.active = o
    for s in bpy.context.selected_objects:
        s.select_set(False)
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)


def boolean(o, cutter, op="DIFFERENCE"):
    m = o.modifiers.new("b", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    try:
        m.material_mode = "TRANSFER"
    except Exception:
        pass
    mod_apply(o, m)


def box(name, x0, x1, y0, y1, z0, z1, matname=None):
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = y0 if v.co.y < 0 else y1
        v.co.z = z0 if v.co.z < 0 else z1
    o = new_obj(name, bm)
    if matname:
        set_mats(o, [matname])
    return o


def cyl_y(name, x, z, r, y0, y1, seg=48, matname=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=abs(y1 - y0))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 2, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, (y0 + y1) / 2, z))
    o = new_obj(name, bm)
    if matname:
        set_mats(o, [matname])
    return o


def delete(o):
    if o and o.name in bpy.data.objects:
        bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ lower body
TOP = [(-2.50, 0.90), (-2.40, 0.99), (-2.15, 1.035), (-1.62, 1.03), (-1.0, 1.0), (0.0, 0.99), (0.93, 0.975),
       (1.40, 0.93), (1.90, 0.875), (2.22, 0.815), (2.40, 0.74)]
BOT = [(-2.50, 0.40), (-2.35, 0.30), (-2.0, 0.26), (-1.85, 0.22), (1.85, 0.22), (2.10, 0.26), (2.32, 0.30), (2.40, 0.36)]
HW = [(-2.50, 0.87), (-2.46, 0.91), (-2.30, 0.93), (-1.8, 0.935), (1.6, 0.935), (2.20, 0.93), (2.36, 0.915), (2.40, 0.88)]   # boxy ends (Guided Mode: front 3/4 view)
CROWN = [(-2.5, 0.01), (-1.6, 0.03), (-1.0, 0.0), (0.93, 0.0), (1.2, 0.04), (2.4, 0.02)]


# ---- OREZ Forge Guided Mode: body keys traced from the reference picture (profile_fit.json)
PROFILE = None
try:
    import os as _os
    _pp = globals().get("TX_PROFILE") or _os.path.expanduser("~/Games/LumenNYC/work/taxi3/profile_fit.json")
    if _os.path.isfile(_pp) and not globals().get("TX_NO_PROFILE"):
        import json as _json
        PROFILE = _json.load(open(_pp))
except Exception:
    PROFILE = None
if PROFILE:
    _ws, _rg = PROFILE.get("WS", 0.95) - 0.02, PROFILE.get("RG", -1.64) + 0.04
    TOP = sorted([tuple(k) for k in PROFILE["TOP"]] + [k for k in TOP if _rg <= k[0] <= _ws])
    BOT = sorted([tuple(k) for k in PROFILE["BOT"] if not (-1.75 < k[0] < 1.75)] + [k for k in BOT if -1.75 <= k[0] <= 1.75])
    XMIN, XMAX = PROFILE["xmin"], PROFILE["xmax"]
    HW = [((k[0] + 2.5) / 4.9 * (XMAX - XMIN) + XMIN, k[1]) for k in HW]
    CROWN = [((k[0] + 2.5) / 4.9 * (XMAX - XMIN) + XMIN, k[1]) for k in CROWN]
else:
    XMIN, XMAX = -2.50, 2.40


def section(x):
    W, b, t, cr = lerp_keys(HW, x), lerp_keys(BOT, x), lerp_keys(TOP, x), lerp_keys(CROWN, x)
    h = t - b
    # tight loops at the shoulder and the sill keep crisp character lines after smoothing
    half = [(0.0, b), (0.55 * W, b), (0.90 * W, b + 0.01), (0.985 * W, b + 0.07 * h), (W, b + 0.30 * h),
            (W, b + 0.66 * h), (0.997 * W, b + 0.84 * h), (0.985 * W, b + 0.905 * h), (0.93 * W, b + 0.965 * h),
            (0.80 * W, t), (0.42 * W, t + 0.8 * cr), (0.0, t + cr)]
    ring = [(y, z) for (y, z) in half]                       # right side is -y? we go +y side first
    ring += [(-y, z) for (y, z) in reversed(half[1:-1])]     # other side
    return ring                                              # closed loop, len 20


def build_lower():
    xs = [-2.50, -2.47, -2.42, -2.35, -2.25, -2.1, -1.95, -1.8, -1.6, -1.3, -1.0, -0.6, -0.2, 0.2, 0.6,
          0.93, 1.2, 1.5, 1.8, 2.0, 2.15, 2.27, 2.35, 2.39, 2.40]
    if PROFILE:
        ends = [x for x in xs if x < -1.6 or x > 0.93]
        xs = sorted(set([x for x in xs if -1.6 <= x <= 0.93] +
                        [(XMIN + (x + 2.5) / 0.9 * (-1.6 - XMIN)) if x < -1.6 else (0.93 + (x - 0.93) / 1.47 * (XMAX - 0.93)) for x in ends]))
    bm = bmesh.new()
    rings = []
    for x in xs:
        rings.append([bm.verts.new((x, y, z)) for (y, z) in section(x)])
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    # caps: shrink an inner ring and fan to keep quads-ish
    for ring, sgn in ((rings[0], -1), (rings[-1], 1)):
        c = Vector((0, 0, 0))
        for v in ring:
            c += v.co
        c /= len(ring)
        inner = [bm.verts.new(c + (v.co - c) * 0.55 + Vector((sgn * 0.012, 0, 0))) for v in ring]
        for i in range(n):
            j = (i + 1) % n
            f = (ring[i], ring[j], inner[j], inner[i]) if sgn > 0 else (ring[j], ring[i], inner[i], inner[j])
            bm.faces.new(f)
        bm.faces.new(inner if sgn > 0 else list(reversed(inner)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = new_obj("tx_lower", bm)
    set_mats(o, ["Paint"])
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    mod_apply(o, sub)
    # hollow cabin (firewall x 0.93, rear bulkhead -1.52, floor 0.36, side walls ~7 cm)
    c = box("tx_cut", -1.52, 0.93, -0.865, 0.865, 0.36, 1.5, "Carpet")
    boolean(o, c)
    delete(c)
    # rear wheel tubs inside the cabin, then the arches (black well material)
    for sy in (1, -1):
        t = cyl_y("tx_tub", -WX, WZ + 0.02, 0.51, sy * 0.60, sy * 0.90, matname="Carpet")
        k = box("tx_clip", -2.2, -0.6, -1.0, 1.0, 0.36, 1.2)
        boolean(t, k, "INTERSECT")
        delete(k)
        boolean(o, t, "UNION")
        delete(t)
    for sx in (WX, -WX):
        for sy in (1, -1):
            c = cyl_y("tx_cut", sx, WZ + 0.015, 0.428, sy * 0.655, sy * 1.2, matname="Well")
            boolean(o, c)
            delete(c)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ------------------------------------------------------------------ greenhouse (roof, pillars, glass)
BELT = 0.985


def roof_z(x):
    if PROFILE and PROFILE.get("ROOF"):
        rk = [tuple(k) for k in PROFILE["ROOF"]]
        return max(BELT, lerp_keys(rk, x))
    if x > 0.05:
        t = (0.95 - x) / 0.90                      # windshield
        return BELT + (1.45 - BELT) * math.sin(min(max(t, 0), 1) * math.pi / 2) ** 0.9
    if x < -0.88:
        t = (x + 1.64) / 0.76                      # rear glass
        return 1.03 + (1.445 - 1.03) * math.sin(min(max(t, 0), 1) * math.pi / 2) ** 0.8
    return 1.45 + 0.008 * math.cos((x + 0.4) / 0.6)


def build_greenhouse():
    xs = [0.95, 0.90, 0.82, 0.72, 0.60, 0.46, 0.32, 0.18, 0.05, -0.07, -0.13, -0.19, -0.35, -0.55, -0.75,
          -0.88, -1.0, -1.12, -1.24, -1.36, -1.48, -1.58, -1.64]
    if PROFILE and PROFILE.get("WS"):
        ws, rg = PROFILE["WS"], PROFILE["RG"]
        xs = [ws + (x - 0.95) * (ws - 0.05) / 0.90 if x > 0.05 else
              (x if x > -1.24 else -1.24 + (x + 1.24) * (rg + 1.24) / -0.40) for x in xs]
    bm = bmesh.new()
    rings = []
    fr = [0.0, 0.06, 0.40, 0.80, 0.97, 1.0]         # height fractions of side+corner
    for x in xs:
        rz = roof_z(x)
        base = BELT + (0.045 if x < -1.0 else 0.0) * (x + 1.0) / -0.64
        base = min(base, rz, lerp_keys(TOP, x) + 0.005)     # sit on the body's shoulder, never above it
        s = rz - base
        half = []
        for k, f in enumerate(fr):
            y = 0.812 - (0.812 - 0.665) * f ** 1.3
            half.append((y, base + s * f))
        half += [(0.36, rz + 0.012), (0.0, rz + 0.016)]
        ring = half + [(-y, z) for (y, z) in reversed(half[:-1])]
        rings.append([bm.verts.new((x, y, z)) for (y, z) in ring])
    n = len(rings[0])
    nseg = len(fr) - 1                                # side segments per half
    for xi, (a, b) in enumerate(zip(rings, rings[1:])):
        xm = (xs[xi] + xs[xi + 1]) / 2
        for i in range(n - 1):
            f = bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
            seg = i if i < n // 2 else n - 2 - i       # 0 = belt strip ... nseg-1 = corner, >= nseg top
            if seg == 0:
                m = 2                                   # black belt moulding
            elif seg < nseg - 1:                        # side windows
                if -1.36 < xm < -0.19 or -0.07 < xm < 0.80:
                    m = 1
                elif -0.19 <= xm <= -0.07:
                    m = 2                               # B pillar black
                else:
                    m = 0
            elif seg == nseg - 1:                       # roof rail / A and C pillars
                m = 0
            else:
                m = 1 if (xm > 0.10 or xm < -0.90) else 0
            f.material_index = m
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    if top.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = new_obj("tx_green", bm)
    set_mats(o, ["Paint", "Glass", "Trim", "Headliner", "Glass", "Trim"])
    # make sure normals face outward (centre of car is inside)
    o.data.update()
    sm = o.modifiers.new("solid", "SOLIDIFY")
    sm.thickness = 0.03
    sm.offset = -1
    sm.material_offset = 3
    sm.use_even_offset = True
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = 1
    mod_apply(o, sm)
    mod_apply(o, sub)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ------------------------------------------------------------------ doors (cut out of the lower body with real gaps)
DOORS = {  # name: (x_back, x_front, side)  side -1 = -Y
    "door_FL": (-0.118, 0.962, -1), "door_FR": (-0.118, 0.962, 1),
    "door_RL": (-1.20, -0.150, -1), "door_RR": (-1.20, -0.150, 1),
}
GAP = 0.0045


def cut_doors(lower, green):
    out = {}
    for name, (x0, x1, sd) in DOORS.items():
        ya, yb = sorted((sd * 0.839, sd * 0.851))
        for (a0, a1, b0, b1) in ((x0 - 0.02, x0 + 0.03, 0.30, BELT - 0.01), (x1 - 0.03, x1 + 0.02, 0.30, BELT - 0.01),
                                 (x0 - 0.02, x1 + 0.02, 0.30, 0.34)):
            j = box(name + "_jamb", a0, a1, ya, yb, b0, b1, "Trim")
            boolean(lower, j, "UNION")
            delete(j)
        yi, yo = (0.856, 1.3) if sd > 0 else (-1.3, -0.856)
        dup = lower.copy()
        dup.data = lower.data.copy()
        coll().objects.link(dup)
        dup.name = name
        k = box("tx_cut", x0, x1, min(yi, yo), max(yi, yo), 0.285, BELT + 0.02, "DoorCard")
        boolean(dup, k, "INTERSECT")
        delete(k)
        k = box("tx_cut", x0 - GAP, x1 + GAP, min(yi, yo), max(yi, yo), 0.285 - GAP, BELT + 0.05, "Trim")
        boolean(lower, k)
        delete(k)
        out[name] = dup
    # move the side glass inside each door range from the greenhouse into the door
    bm = bmesh.new()
    bm.from_mesh(green.data)
    glass_idx = {1, 4}
    for name, (x0, x1, sd) in DOORS.items():
        faces = [f for f in bm.faces if f.material_index in glass_idx
                 and x0 + 0.03 < f.calc_center_median().x < x1 - 0.03
                 and f.calc_center_median().y * sd > 0.55]
        if not faces:
            continue
        gb = bmesh.new()
        vmap = {}
        for f in faces:
            vs = []
            for v in f.verts:
                if v not in vmap:
                    vmap[v] = gb.verts.new(v.co)
                vs.append(vmap[v])
            gb.faces.new(vs)
        go = new_obj(name + "_glass", gb)
        set_mats(go, ["Glass"])
        out[name + "_glass"] = go
        bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.to_mesh(green.data)
    bm.free()
    return out


# ------------------------------------------------------------------ generic shapes
def rbox(name, c, size, rot=(0, 0, 0), matname="Trim", bevel=0.01, seg=2):
    """Rounded box centred at c with full size (sx, sy, sz), rotation in degrees (x, y, z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=seg,
                        affect="EDGES", profile=0.5)
    from mathutils import Euler
    m = Euler([math.radians(a) for a in rot]).to_matrix()
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=m)
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    o = new_obj(name, bm)
    set_mats(o, [matname])
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.shade_smooth() if hasattr(o.data, "shade_smooth") else None
    return o


def torus(name, c, R, r, normal, matname, seg=48, rseg=12):
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring = []
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(seg):
        for j in range(rseg):
            a, b = rings[i], rings[(i + 1) % seg]
            bm.faces.new((a[j], b[j], b[(j + 1) % rseg], a[(j + 1) % rseg]))
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    o = new_obj(name, bm)
    set_mats(o, [matname])
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def cyl(name, a, b, r, matname, seg=24):
    a, b = Vector(a), Vector(b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=(b - a).length)
    q = Vector((0, 0, 1)).rotation_difference((b - a).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=(a + b) / 2)
    o = new_obj(name, bm)
    set_mats(o, [matname])
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def hit(obj, origin, direction):
    ok, loc, nor, idx = obj.ray_cast(Vector(origin), Vector(direction).normalized())
    return (loc, nor) if ok else (None, None)


def on_surface(name, body, y, z, dx, thick, size_y, size_z, matname, front=True, bevel=0.008):
    """A flush panel (lamp, grille, plate) on the front (front=True) or back of the car at (y, z)."""
    o0 = (3.5 if front else -3.5, y, z)
    loc, nor = hit(body, o0, (-1 if front else 1, 0, 0))
    if loc is None:
        return None
    x = loc.x + (-dx if front else dx)
    return rbox(name, (x, y, z), (thick, size_y, size_z), matname=matname, bevel=bevel)


# ------------------------------------------------------------------ interior (left-hand drive: driver at +Y)
DRV_Y = 0.40
STEER_C = Vector((0.50, DRV_Y, 0.985))
STEER_N = Vector((-1.0, 0.0, 0.42)).normalized()     # wheel faces the driver, tilted up


def seat(prefix, x, y, width):
    parts = [
        rbox(prefix + "_cush", (x + 0.05, y, 0.50), (0.52, width, 0.13), matname="Leather", bevel=0.045, seg=3),
        rbox(prefix + "_back", (x - 0.24, y, 0.86), (0.13, width, 0.66), rot=(0, -14, 0), matname="Leather", bevel=0.05, seg=3),
        rbox(prefix + "_base", (x + 0.05, y, 0.40), (0.40, width * 0.8, 0.08), matname="Trim", bevel=0.01),
    ]
    if width < 0.6:
        parts.append(rbox(prefix + "_head", (x - 0.31, y, 1.27), (0.09, width * 0.55, 0.17), rot=(0, -8, 0),
                          matname="Leather", bevel=0.035, seg=3))
    return parts


def build_interior():
    p = []
    p += seat("tx_seatD", -0.02, DRV_Y, 0.50)
    p += seat("tx_seatP", -0.02, -DRV_Y, 0.50)
    p += seat("tx_bench", -0.98, 0.0, 1.46)
    # dashboard: main body + top pad + glovebox line
    p.append(rbox("tx_dash", (0.80, 0, 0.83), (0.34, 1.70, 0.26), rot=(0, 8, 0), matname="Dash", bevel=0.05, seg=3))
    p.append(rbox("tx_dashtop", (0.74, 0, 0.965), (0.42, 1.68, 0.05), rot=(0, 6, 0), matname="Dash", bevel=0.02))
    p.append(rbox("tx_cluster", (0.63, DRV_Y, 1.058), (0.14, 0.40, 0.035), rot=(0, -6, 0), matname="Dash", bevel=0.015))
    p.append(rbox("tx_clusterbk", (0.625, DRV_Y, 0.985), (0.04, 0.36, 0.13), matname="Dial", bevel=0.01))
    p.append(rbox("tx_screen", (0.63, 0.0, 0.90), (0.015, 0.22, 0.12), rot=(0, -12, 0), matname="Gauge", bevel=0.005))
    p.append(rbox("tx_vents", (0.62, -DRV_Y, 0.92), (0.02, 0.30, 0.04), matname="Trim", bevel=0.005))
    # console, gear lever
    p.append(rbox("tx_console", (0.30, 0, 0.50), (0.62, 0.24, 0.22), matname="Dash", bevel=0.03))
    p.append(cyl("tx_gear", (0.40, 0, 0.60), (0.36, 0, 0.72), 0.012, "Chrome"))
    p.append(rbox("tx_gearknob", (0.355, 0, 0.73), (0.05, 0.04, 0.035), matname="Trim", bevel=0.015))
    # steering column + wheel (wheel is its own part so it can turn in-game)
    col_end = STEER_C - STEER_N * 0.05
    p.append(cyl("tx_column", col_end, col_end - STEER_N * 0.30, 0.03, "Dash"))
    # pedals
    for k, dy in enumerate((0.15, 0.0, -0.13)):
        p.append(rbox("tx_pedal%d" % k, (0.80, DRV_Y + dy - 0.02, 0.47), (0.02, 0.07 if k else 0.10, 0.09), rot=(0, 20, 0),
                      matname="Rubber", bevel=0.005))
    # NYC partition behind the front seats: solid lower panel + clear upper screen
    p.append(rbox("tx_part_low", (-0.40, 0, 0.62), (0.04, 1.66, 0.42), matname="Trim", bevel=0.01))
    # rear-view mirror
    p.append(rbox("tx_rvm", (0.80, 0, 1.36), (0.03, 0.26, 0.07), matname="Trim", bevel=0.015))
    p.append(rbox("tx_rvm_glass", (0.783, 0, 1.36), (0.004, 0.24, 0.055), matname="Mirror", bevel=0.0))
    return p


def build_partition_glass():
    return rbox("tx_part_glass", (-0.40, 0, 1.08), (0.012, 1.58, 0.52), matname="Partition", bevel=0.0)


def build_steering():
    parts = [torus("tx_wheelrim", STEER_C, 0.185, 0.017, STEER_N, "Trim"),
             cyl("tx_hub", STEER_C - STEER_N * 0.02, STEER_C + STEER_N * 0.025, 0.055, "Trim")]
    up = Vector((0, 0, 1))
    side = STEER_N.cross(up).normalized()
    upv = side.cross(STEER_N).normalized()
    for ang in (0, 180, 270):
        a = math.radians(ang)
        d = side * math.cos(a) + upv * math.sin(a)
        parts.append(cyl("tx_spoke%d" % ang, STEER_C + d * 0.04, STEER_C + d * 0.175, 0.012, "Trim"))
    return parts


# ------------------------------------------------------------------ exterior details
def build_details(body):
    p = []
    for s in (1, -1):
        HZ = 0.66
        p.append(on_surface("tx_headbez%d" % s, body, s * 0.635, HZ, 0.024, 0.05, 0.40, 0.165, "Trim"))
        p.append(on_surface("tx_headrefl%d" % s, body, s * 0.635, HZ, 0.012, 0.05, 0.37, 0.14, "Chrome"))
        for k, yy in enumerate((0.55, 0.70)):
            p.append(on_surface("tx_bulb%d%d" % (s, k), body, s * yy, HZ + 0.01, 0.010, 0.05, 0.10, 0.09, "HeadLight", bevel=0.025))
        p.append(on_surface("tx_headamb%d" % s, body, s * 0.79, HZ, 0.010, 0.05, 0.06, 0.12, "Indicator", bevel=0.01))
        p.append(on_surface("tx_head%d" % s, body, s * 0.635, HZ, 0.006, 0.05, 0.37, 0.145, "Lens"))

        p.append(on_surface("tx_tailbez%d" % s, body, s * 0.64, 0.86, 0.020, 0.05, 0.40, 0.17, "Chrome", front=False))
        p.append(on_surface("tx_tail%d" % s, body, s * 0.68, 0.86, 0.012, 0.05, 0.30, 0.15, "TailDark", front=False))
        p.append(on_surface("tx_tailin%d" % s, body, s * 0.70, 0.875, 0.008, 0.05, 0.20, 0.07, "TailLight", front=False, bevel=0.01))
        p.append(on_surface("tx_tailamb%d" % s, body, s * 0.70, 0.815, 0.008, 0.05, 0.20, 0.03, "Indicator", front=False, bevel=0.005))
        p.append(on_surface("tx_rev%d" % s, body, s * 0.485, 0.86, 0.012, 0.05, 0.08, 0.15, "Lens", front=False))
        p.append(on_surface("tx_revin%d" % s, body, s * 0.485, 0.86, 0.016, 0.05, 0.06, 0.12, "HeadLight", front=False))
    p.append(on_surface("tx_grilleframe", body, 0.0, 0.655, 0.022, 0.05, 0.84, 0.19, "Chrome", bevel=0.012))
    p.append(on_surface("tx_grille", body, 0.0, 0.655, 0.015, 0.05, 0.78, 0.16, "Trim"))
    for k in range(6):
        p.append(on_surface("tx_slat%d" % k, body, 0.0, 0.595 + k * 0.024, 0.010, 0.05, 0.76, 0.008, "Chrome", bevel=0.003))
    p.append(on_surface("tx_plateF", body, 0.0, 0.40, -0.112, 0.012, 0.52, 0.12, "Plate", bevel=0.004))
    p.append(on_surface("tx_platerecR", body, 0.0, 0.66, 0.018, 0.05, 0.58, 0.17, "Trim", front=False))
    p.append(on_surface("tx_plateR", body, 0.0, 0.66, -0.006, 0.012, 0.52, 0.12, "Plate", front=False, bevel=0.004))
    p.append(on_surface("tx_trunklip", body, 0.0, 0.93, 0.010, 0.05, 1.10, 0.018, "Chrome", front=False, bevel=0.005))
    p.append(bumper(body, False))
    p.append(bumper(body, True))
    # side mirrors: housing + mirror glass on the back face
    for s in (1, -1):
        p.append(rbox("tx_mirror%d" % s, (0.84, s * 1.00, 1.06), (0.12, 0.17, 0.10), matname="Paint", bevel=0.03, seg=3))
        p.append(rbox("tx_mirrorarm%d" % s, (0.86, s * 0.92, 1.03), (0.06, 0.08, 0.03), matname="Trim", bevel=0.01))
        p.append(rbox("tx_mirrorglass%d" % s, (0.775, s * 1.00, 1.06), (0.005, 0.15, 0.085), matname="Mirror", bevel=0.0))
    # roof sign
    p.append(rbox("tx_signbase", (-0.25, 0, 1.475), (0.40, 0.18, 0.03), matname="Trim", bevel=0.01))
    p.append(rbox("tx_sign", (-0.25, 0, 1.56), (0.36, 0.14, 0.14), matname="Trim", bevel=0.025, seg=3))
    p.append(rbox("tx_signcap", (-0.25, 0, 1.64), (0.38, 0.155, 0.025), matname="Trim", bevel=0.01))
    p.append(rbox("tx_signfoot", (-0.25, 0, 1.495), (0.38, 0.155, 0.03), matname="Trim", bevel=0.01))
    for sx in (1, -1):
        t = bpy.data.curves.new("tx_txt", "FONT")
        t.body = "TAXI"
        t.size = 0.10
        try:
            t.font = bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', check_existing=True)
        except Exception:
            pass
        t.extrude = 0.002
        t.align_x = "CENTER"
        t.align_y = "CENTER"
        to = bpy.data.objects.new("tx_signtxt%d" % sx, t)
        coll().objects.link(to)
        to.location = (-0.25 + sx * 0.181, 0, 1.56)
        to.rotation_euler = (math.radians(90), 0, math.radians(90 if sx > 0 else -90))
        bpy.context.view_layer.objects.active = to
        for s_ in bpy.context.selected_objects:
            s_.select_set(False)
        to.select_set(True)
        bpy.ops.object.convert(target="MESH")
        to = bpy.context.view_layer.objects.active
        set_mats(to, ["SignLight"])
        p.append(to)
    return p


def bumper(body, front):
    """Wrap-around bumper bar: black lower bar with a chrome top strip, standing proud of the body."""
    loc, nor = hit(body, (3.5 if front else -3.5, 0, 0.42), (-1 if front else 1, 0, 0))
    if loc is None:
        return None
    sx = 1 if front else -1
    x = loc.x + sx * 0.035
    x = loc.x + sx * 0.012
    b = rbox("tx_bump%s" % ("F" if front else "R"), (x, 0, 0.41), (0.10, 1.84, 0.17), matname="Paint", bevel=0.045, seg=4)
    lip = rbox("tx_bumpl%s" % ("F" if front else "R"), (x + sx * 0.02, 0, 0.325), (0.08, 1.60, 0.03), matname="Trim", bevel=0.012)
    parts = [b, lip]
    if front:
        parts.append(rbox("tx_intakeF", (x + 0.045, 0, 0.375), (0.02, 1.20, 0.06), matname="Trim", bevel=0.01))
    return join(parts, "tx_bumper%s" % ("F" if front else "R"))


def door_text(doors, name, text, z=0.64, size=0.075):
    x0, x1, sd = DOORS[name]
    xc = (x0 + x1) / 2 - 0.05
    loc, nor = hit(doors[name], (xc, sd * 2.0, z), (0, -sd, 0))
    if loc is None:
        return None
    t = bpy.data.curves.new("tx_dtxt", "FONT")
    t.body = text
    t.size = size
    t.extrude = 0.0012
    t.align_x = "CENTER"
    t.align_y = "CENTER"
    try:
        t.font = bpy.data.fonts.load("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", check_existing=True)
    except Exception:
        pass
    to = bpy.data.objects.new(name + "_text", t)
    coll().objects.link(to)
    to.location = (xc, loc.y + sd * 0.0022, z)
    to.rotation_euler = (math.radians(90), 0, 0 if sd < 0 else math.pi)
    for s_ in bpy.context.selected_objects:
        s_.select_set(False)
    bpy.context.view_layer.objects.active = to
    to.select_set(True)
    bpy.ops.object.convert(target="MESH")
    to = bpy.context.view_layer.objects.active
    set_mats(to, ["Trim"])
    return to


def build_handles(doors):
    p = []
    for name, (x0, x1, sd) in DOORS.items():
        d = doors[name]
        x = x0 + 0.20
        loc, nor = hit(d, (x, sd * 2.0, 0.88), (0, -sd, 0))
        if loc is None:
            continue
        rec = rbox(name + "_hrec", (x, loc.y + sd * 0.0005, 0.88), (0.18, 0.006, 0.05), matname="Trim", bevel=0.012)
        bar = rbox(name + "_hbar", (x, loc.y + sd * 0.009, 0.88), (0.14, 0.012, 0.016), matname="Chrome", bevel=0.006)
        h = join([rec, bar], name + "_handle")
        p.append((name, h))
    return p


# ------------------------------------------------------------------ wheel (centred at origin, axle along Y, outer face -Y)
def build_wheel(name="tx_wheel"):
    bm = bmesh.new()
    # low-profile tyre on a big rim (18"), square shoulders like a real 235/55
    prof = [(0.300, 0.106), (0.318, 0.114), (0.360, 0.116), (0.384, 0.110), (0.392, 0.094), (0.393, 0.07),
            (0.393, -0.07), (0.392, -0.094), (0.384, -0.110), (0.360, -0.116), (0.318, -0.114), (0.300, -0.106)]
    seg = 48
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rings.append([bm.verts.new((r * math.cos(a), y, r * math.sin(a))) for (r, y) in prof])
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(len(prof) - 1):
            bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    tire = new_obj(name + "_tire", bm)
    set_mats(tire, ["Rubber"])
    for p_ in tire.data.polygons:
        p_.use_smooth = True
    # rim: barrel + face with five spokes + hub
    parts = [tire]
    barrel = cyl(name + "_barrel", (0, -0.10, 0), (0, 0.10, 0), 0.303, "Rim", seg=48)
    inner = cyl(name + "_inner", (0, -0.105, 0), (0, 0.105, 0), 0.285, "Well", seg=48)
    boolean(barrel, inner)
    delete(inner)
    parts.append(barrel)
    parts.append(cyl(name + "_hub", (0, -0.095, 0), (0, -0.02, 0), 0.075, "Rim", seg=32))
    parts.append(cyl(name + "_cap", (0, -0.10, 0), (0, -0.09, 0), 0.04, "Chrome", seg=24))
    for k in range(10):                       # five split (double) spokes like the reference alloy
        a = 2 * math.pi * (k // 2) / 5 + (0.13 if k % 2 else -0.13)
        d = Vector((math.cos(a), 0, math.sin(a)))
        parts.append(rbox(name + "_spoke%d" % k, d * 0.19 + Vector((0, -0.08, 0)), (0.215, 0.03, 0.042),
                          rot=(0, -math.degrees(a), 0), matname="Rim", bevel=0.012))
    parts.append(cyl(name + "_disc", (0, 0.02, 0), (0, 0.04, 0), 0.29, "Well", seg=48))
    parts.append(torus(name + "_lip", Vector((0, -0.103, 0)), 0.296, 0.008, Vector((0, 1, 0)), "Rim", seg=48, rseg=8))
    return parts


# ------------------------------------------------------------------ checker stripe + richer cockpit (ChatGPT sheet, Dec 2026)
CHK = 0.036          # checker square size (m)
CHK_Z = 0.80         # stripe centre height


def checker_on(target, x0, x1, sd, name, z=CHK_Z):
    """Two rows of black squares laid on the side surface of `target` (ray cast), as one mesh."""
    bm = bmesh.new()
    n = int((x1 - x0) / CHK)
    for i in range(n):
        x = x0 + (i + 0.5) * CHK
        for row in (0, 1):
            if (i + row) % 2:
                continue
            zc = z + (row - 0.5) * CHK
            loc, nor = hit(target, (x, sd * 2.0, zc), (0, -sd, 0))
            if loc is None or abs(nor.y) < 0.6:
                continue
            y = loc.y + sd * 0.0018
            h = CHK / 2
            vs = [bm.verts.new((x - h, y, zc - h)), bm.verts.new((x + h, y, zc - h)),
                  bm.verts.new((x + h, y, zc + h)), bm.verts.new((x - h, y, zc + h))]
            bm.faces.new(vs if sd > 0 else list(reversed(vs)))
    if not bm.faces:
        bm.free()
        return None
    o = new_obj(name, bm)
    set_mats(o, ["Checker"])
    return o


def build_cockpit_extras():
    p = []
    n = Vector((-1.0, 0.0, 0.18)).normalized()       # gauge faces look back at the driver
    for k, dy in enumerate((0.085, -0.085)):
        c = Vector((0.578, DRV_Y + dy, 0.985))
        p.append(torus("tx_gring%d" % k, c, 0.058, 0.006, n, "Chrome", seg=32, rseg=8))
        p.append(cyl("tx_gface%d" % k, c + n * 0.002, c - n * 0.004, 0.055, "Dial", seg=32))
        p.append(rbox("tx_gneedle%d" % k, c + n * 0.004 + Vector((0, 0.012, 0.012)), (0.003, 0.004, 0.04),
                      rot=(45, 0, 0), matname="Needle", bevel=0.0))
    # taxi meter on the dash top, red fare display facing the driver/passenger
    p.append(rbox("tx_meter", (0.66, -0.08, 1.03), (0.10, 0.20, 0.06), matname="Trim", bevel=0.008))
    p.append(rbox("tx_meterled", (0.609, -0.08, 1.035), (0.004, 0.16, 0.03), matname="MeterRed", bevel=0.0))
    # radio + climate stack in the centre
    p.append(rbox("tx_radio", (0.62, 0.0, 0.80), (0.03, 0.20, 0.07), rot=(0, -12, 0), matname="Trim", bevel=0.006))
    p.append(rbox("tx_radiolcd", (0.604, 0.0, 0.805), (0.004, 0.09, 0.025), rot=(0, -12, 0), matname="Indicator", bevel=0.0))
    for k, dy in enumerate((-0.06, 0.0, 0.06)):
        p.append(cyl("tx_knob%d" % k, (0.62, dy, 0.70), (0.595, dy, 0.70), 0.018, "Chrome", seg=16))
    # round outer vents
    for k, y in enumerate((DRV_Y + 0.30, -DRV_Y - 0.30)):
        p.append(torus("tx_vent%d" % k, Vector((0.64, y, 0.93)), 0.04, 0.008, Vector((-1, 0, 0)), "Chrome", seg=24, rseg=8))
        p.append(cyl("tx_ventin%d" % k, (0.645, y, 0.93), (0.625, y, 0.93), 0.036, "Dial", seg=20))
    # partition payment tray
    p.append(rbox("tx_paytray", (-0.40, -0.10, 0.88), (0.06, 0.26, 0.10), matname="Chrome", bevel=0.01))
    return p


# ------------------------------------------------------------------ hood + trunk as hinged parts, door cards
PANELS = {  # name: (x0, x1, z0, hinge pivot)  (moved to the traced cabin ends below)
    "hood": (0.985, 2.55, 0.80, (0.985, 0.0, 0.975)),
    "trunk": (-2.60, -1.665, 0.95, (-1.665, 0.0, 1.035)),
}
if PROFILE and PROFILE.get("WS"):
    _hx = PROFILE["WS"] + 0.035
    _tx = PROFILE["RG"] - 0.025
    _tz = lerp_keys(TOP, _tx - 0.15) - 0.07
    PANELS["hood"] = (_hx, XMAX + 0.1, 0.80, (_hx, 0.0, lerp_keys(TOP, _hx) - 0.01))
    PANELS["trunk"] = (XMIN - 0.1, _tx, _tz, (_tx, 0.0, lerp_keys(TOP, _tx) - 0.01))


def cut_panels(lower):
    out = {}
    for name, (x0, x1, z0, piv) in PANELS.items():
        dup = lower.copy()
        dup.data = lower.data.copy()
        coll().objects.link(dup)
        dup.name = name
        k = box("tx_cut", x0, x1, -0.80, 0.80, z0, 1.40, "Well")
        boolean(dup, k, "INTERSECT")
        delete(k)
        k = box("tx_cut", x0 - GAP, x1 + GAP, -0.80 - GAP, 0.80 + GAP, z0 - GAP, 1.45, "Well")
        boolean(lower, k)
        delete(k)
        dup["pivot"] = list(piv)
        out[name] = dup
    return out


def door_cards(doors):
    for name, (x0, x1, sd) in DOORS.items():
        xm = (x0 + x1) / 2
        y = sd * 0.79
        parts = [doors[name],
                 rbox(name + "_card", (xm, y, 0.66), (x1 - x0 - 0.14, 0.03, 0.40), matname="DoorCard", bevel=0.012),
                 rbox(name + "_arm", (xm - 0.05, y - sd * 0.035, 0.66), (0.42, 0.07, 0.05), matname="Leather", bevel=0.02, seg=3),
                 rbox(name + "_pull", (x0 + 0.22, y - sd * 0.02, 0.78), (0.12, 0.02, 0.02), matname="Chrome", bevel=0.006)]
        if name in ("door_FL", "door_FR"):
            parts.append(rbox(name + "_sw", (xm + 0.05, y - sd * 0.07, 0.69), (0.14, 0.05, 0.01), matname="Trim", bevel=0.003))
        doors[name] = join(parts, name)


def join(objs, name):
    objs = [o for o in objs if o]
    for s in bpy.context.selected_objects:
        s.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


if __name__ == "__main__" or True:
    for ob in list(coll().objects):
        delete(ob)
    lower = build_lower()
    green = build_greenhouse()
    doors = cut_doors(lower, green)
    panels = cut_panels(lower)
    details = build_details(lower)
    interior = build_interior() + build_cockpit_extras()
    part_glass = build_partition_glass()
    steering = join(build_steering(), "tx_steering")
    for name, h in build_handles(doors):
        doors[name] = join([doors[name], h], name)
    door_cards(doors)
    for dn in ("door_FL", "door_FR"):
        tx = door_text(doors, dn, "NYC TAXI", size=0.12)
        if tx:
            doors[dn] = join([doors[dn], tx], dn)
    # checker stripe: on every door (moves with it) and on the fixed fenders/quarters
    for dn, (x0, x1, sd) in DOORS.items():
        loc, nor = hit(doors[dn], ((x0 + x1) / 2, sd * 2.0, 0.55), (0, -sd, 0))
        if loc is not None:
            rs = rbox(dn + "_rub", ((x0 + x1) / 2, loc.y + sd * 0.006, 0.55), (x1 - x0 - 0.03, 0.02, 0.035), matname="Trim", bevel=0.01)
            doors[dn] = join([doors[dn], rs], dn)
        ck = checker_on(doors[dn], x0 + 0.01, x1 - 0.01, sd, dn + "_chk")
        if ck:
            doors[dn] = join([doors[dn], ck], dn)
    for sd in (1, -1):
        for nm, (a, b) in (("F", (1.00, 2.05)), ("R", (-2.25, -1.24))):
            ck = checker_on(lower, a, b, sd, "tx_chk%s%d" % (nm, sd))
            if ck:
                details.append(ck)
    # black rocker strip along each side below the doors
    for sd in (1, -1):
        loc, nor = hit(lower, (0.0, sd * 2.0, 0.27), (0, -sd, 0))
        if loc is not None:
            details.append(rbox("tx_rocker%d" % sd, (-0.12, loc.y, 0.265), (1.95, 0.05, 0.06), matname="Trim", bevel=0.015))
    wheel = join(build_wheel(), "tx_wheel_FL")
    # preview copies of the wheel at the four corners
    wheel.location = (WX, -WY, WZ)
    for k, (sx, sy) in enumerate(((WX, WY), (-WX, -WY), (-WX, WY))):
        w2 = wheel.copy()
        w2.data = wheel.data
        coll().objects.link(w2)
        w2.name = "tx_wheel_prev%d" % k
        w2.location = (sx, sy, WZ)
        if sy > 0:
            w2.rotation_euler = (0, 0, math.pi)
    body = join([lower, green] + details + interior, "tx_body")
