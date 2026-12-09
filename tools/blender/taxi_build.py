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
    "Paint": ((0.98, 0.70, 0.02, 1), 0.0, 0.18, {"coat": 1.0}),
    "Glass": ((0.08, 0.10, 0.11, 0.25), 0.0, 0.03, {"alpha": 0.25}),
    "Trim": ((0.025, 0.025, 0.028, 1), 0.0, 0.55, {}),
    "Chrome": ((0.9, 0.9, 0.92, 1), 1.0, 0.08, {}),
    "Rubber": ((0.02, 0.02, 0.02, 1), 0.0, 0.85, {}),
    "Rim": ((0.6, 0.61, 0.63, 1), 1.0, 0.3, {}),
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
    "Partition": ((0.8, 0.85, 0.9, 0.15), 0.0, 0.05, {"alpha": 0.15}),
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
    o.data.materials.clear()
    for n in names:
        o.data.materials.append(mat(n))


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
HW = [(-2.50, 0.80), (-2.42, 0.885), (-2.25, 0.925), (-1.8, 0.935), (1.6, 0.935), (2.10, 0.92), (2.30, 0.875), (2.40, 0.79)]
CROWN = [(-2.5, 0.01), (-1.6, 0.03), (-1.0, 0.0), (0.93, 0.0), (1.2, 0.04), (2.4, 0.02)]


def section(x):
    W, b, t, cr = lerp_keys(HW, x), lerp_keys(BOT, x), lerp_keys(TOP, x), lerp_keys(CROWN, x)
    h = t - b
    half = [(0.0, b), (0.55 * W, b), (0.88 * W, b + 0.015), (0.975 * W, b + 0.10 * h), (W, b + 0.34 * h),
            (W, b + 0.60 * h), (0.99 * W, b + 0.80 * h), (0.955 * W, b + 0.93 * h), (0.84 * W, t),
            (0.45 * W, t + 0.8 * cr), (0.0, t + cr)]
    ring = [(y, z) for (y, z) in half]                       # right side is -y? we go +y side first
    ring += [(-y, z) for (y, z) in reversed(half[1:-1])]     # other side
    return ring                                              # closed loop, len 20


def build_lower():
    xs = [-2.50, -2.47, -2.42, -2.35, -2.25, -2.1, -1.95, -1.8, -1.6, -1.3, -1.0, -0.6, -0.2, 0.2, 0.6,
          0.93, 1.2, 1.5, 1.8, 2.0, 2.15, 2.27, 2.35, 2.39, 2.40]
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
        boolean(o, t, "UNION")
        delete(t)
    for sx in (WX, -WX):
        for sy in (1, -1):
            c = cyl_y("tx_cut", sx, WZ + 0.02, 0.455, sy * 0.655, sy * 1.2, matname="Well")
            boolean(o, c)
            delete(c)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ------------------------------------------------------------------ greenhouse (roof, pillars, glass)
BELT = 0.985


def roof_z(x):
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
    bm = bmesh.new()
    rings = []
    fr = [0.0, 0.06, 0.40, 0.80, 0.97, 1.0]         # height fractions of side+corner
    for x in xs:
        rz = roof_z(x)
        base = BELT + (0.045 if x < -1.0 else 0.0) * (x + 1.0) / -0.64
        base = min(base, rz)
        s = rz - base
        half = []
        for k, f in enumerate(fr):
            y = 0.875 - (0.875 - 0.70) * f ** 1.3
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
        yi, yo = (0.80, 1.3) if sd > 0 else (-1.3, -0.80)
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


if __name__ == "__main__" or True:
    for ob in list(coll().objects):
        delete(ob)
    lower = build_lower()
    green = build_greenhouse()
    doors = cut_doors(lower, green)
