"""Taxi interior modelled in Blender from the owner's top-down picture (taxi_interior.png, 1086x1448).
Car space: +X forward, +Y = car's left (driver side), Z up, metres, floor at z=0.
Picture -> car: x = (Y0 - py) * S, y = (CX - px) * S   (front of the car is the top of the picture).
Every upward-facing face shows the real picture (planar projection from above), sides get the part's own
material, so from above it looks exactly like the reference and from any other angle it is clean geometry."""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

PIC = os.path.expanduser("~/Games/LumenCity/tests/checks/taxi_v5ref/taxi_interior.png")
W, H = 1086, 1448
CX, Y0 = 543.0, 640.0          # picture centre column, picture row of x = 0 (between the front and rear seats)
S = 1.52 / 700.0               # metres per picture pixel (cabin 1.52 m wide = 700 px)
COL = "TaxiInterior"


def P(px, py):                  # picture pixel -> car (x, y)
    return ((Y0 - py) * S, (CX - px) * S)


def coll():
    c = bpy.data.collections.get(COL)
    if not c:
        c = bpy.data.collections.new(COL); bpy.context.scene.collection.children.link(c)
    return c


def mat(name, col, rough=0.6, met=0.0, emit=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = 2.0
    return m


def photo_mat():
    m = bpy.data.materials.get("InteriorPhoto")
    if m:
        return m
    m = bpy.data.materials.new("InteriorPhoto"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(PIC, check_existing=True)
    t.interpolation = "Cubic"
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "TopPhoto"
    nt.links.new(uv.outputs["UV"], t.inputs["Vector"]); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    return m


M = {}


def mats():
    M["fabric"] = mat("SeatFabric", (0.035, 0.035, 0.038), 0.9)
    M["plastic"] = mat("DashPlastic", (0.028, 0.028, 0.03), 0.55)
    M["carpet"] = mat("Carpet", (0.015, 0.015, 0.016), 0.95)
    M["chrome"] = mat("Chrome", (0.85, 0.85, 0.87), 0.12, 1.0)
    M["belt"] = mat("Belt", (0.02, 0.02, 0.022), 0.7)
    M["red"] = mat("BuckleRed", (0.6, 0.02, 0.02), 0.4)
    M["screen"] = mat("Screen", (0.01, 0.01, 0.012), 0.2, emit=(0.05, 0.12, 0.2))
    M["meter"] = mat("MeterRed", (0.6, 0.02, 0.01), 0.3, emit=(1.0, 0.05, 0.02))
    M["photo"] = photo_mat()


def finish(o, base, bevel=0.0, sub=0):
    """material + photo on top faces + smooth."""
    me = o.data
    me.materials.clear(); me.materials.append(M[base]); me.materials.append(M["photo"])
    uv = me.uv_layers.new(name="TopPhoto")
    for p in me.polygons:
        if p.normal.z > 0.55:
            p.material_index = 1
        for li in p.loop_indices:
            co = o.matrix_world @ me.vertices[me.loops[li].vertex_index].co
            px = CX - co.y / S; py = Y0 - co.x / S
            uv.data[li].uv = (px / W, 1 - py / H)
        p.use_smooth = True
    if bevel:
        m = o.modifiers.new("bevel", "BEVEL"); m.width = bevel; m.segments = 3; m.limit_method = "ANGLE"
    if sub:
        m = o.modifiers.new("sub", "SUBSURF"); m.levels = sub; m.render_levels = sub
    return o


def obj(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); coll().objects.link(o)
    return o


def box(name, x0, x1, y0, y1, z0, z1, base, bevel=0.01, sub=0, taper=0.0):
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=r["verts"])
    if taper:   # narrower top (seat backs, dash)
        for v in bm.verts:
            if v.co.z > 0:
                v.co.y *= (1 - taper)
    o = obj(name, bm)                       # geometry centred on the object's origin (so it can tilt)
    o.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    bpy.context.view_layer.update()
    return finish(o, base, bevel, sub)


def cyl(name, c, r, depth, axis, base, seg=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=c)
    return finish(obj(name, bm), base)


# ------------------------------------------------------------------ parts
def backrest(name, base_x, yc, width, height, recline, base_z, thick=0.14, sub=1):
    """upright back built at the origin, tilted back around its bottom edge, then placed with that edge at base_x."""
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(thick, width, height), verts=r["verts"])
    for v in bm.verts:                       # slightly narrower at the top, lumbar curve at the front
        if v.co.z > 0:
            v.co.y *= 0.92
    bmesh.ops.translate(bm, vec=(-thick / 2, 0, height / 2), verts=bm.verts)
    o = obj(name, bm)
    o.location = (base_x, yc, base_z)
    o.rotation_euler = (0, math.radians(-recline), 0)
    bpy.context.view_layer.update()
    return finish(o, "fabric", 0.04, sub)


def top_of(back, height):
    """world position of the top-centre of a reclined back."""
    return back.matrix_world @ Vector((-0.07, 0, height))


def seat(prefix, pcx, py_front, py_back, width_px):
    """bucket seat read from the top-down picture: cushion from py_front to the backrest base, backrest leaning
    back so its top (and the headrest) lands near py_back - exactly where the picture shows them."""
    yc = P(pcx, 0)[1]
    w = width_px * S
    xf = P(0, py_front)[0]
    xbase = P(0, py_front + (py_back - py_front) * 0.55)[0]
    xtop = P(0, py_back)[0]
    h = 0.62
    recline = math.degrees(math.asin(min(0.6, (xbase - xtop) / h)))
    parts = [box(prefix + "_cushion", xbase - 0.02, xf, yc - w / 2, yc + w / 2, 0.30, 0.44, "fabric", 0.04, 1)]
    for s_ in (-1, 1):    # side bolsters of the cushion
        yb = yc + s_ * (w / 2 - 0.045)
        parts.append(box(prefix + "_bolster%d" % s_, xbase, xf - 0.03, yb - 0.045, yb + 0.045, 0.40, 0.50, "fabric", 0.03, 1))
    back = backrest(prefix + "_back", xbase, yc, w * 0.96, h, recline, 0.42)
    parts.append(back)
    for s_ in (-1, 1):    # back bolsters
        bb = backrest(prefix + "_backbolster%d" % s_, xbase + 0.03, yc + s_ * (w / 2 - 0.04), 0.08, h * 0.8, recline, 0.44, thick=0.18)
        parts.append(bb)
    t = top_of(back, h)
    parts.append(box(prefix + "_headrest", t.x - 0.06, t.x + 0.05, yc - 0.13, yc + 0.13, t.z + 0.07, t.z + 0.26, "fabric", 0.04, 1))
    for s_ in (-1, 1):
        parts.append(cyl(prefix + "_hrpost%d" % s_, (t.x - 0.005, yc + s_ * 0.07, t.z + 0.03), 0.007, 0.09, (0, 0, 1), "chrome", 12))
    parts.append(box(prefix + "_rail", xbase, xf - 0.06, yc - w / 2 + 0.06, yc + w / 2 - 0.06, 0.02, 0.30, "plastic", 0.01))
    parts.append(box(prefix + "_buckle", xbase - 0.01, xbase + 0.06, yc - w / 2 - 0.03, yc - w / 2, 0.38, 0.46, "red", 0.005))
    return parts


def bench():
    """rear bench: cushion from py 885 (front) to the backrest base, backrest leaning back to py 1230,
    three headrests where the picture shows them (py ~1150-1210)."""
    yl, yr = P(222, 0)[1], P(862, 0)[1]
    xf = P(0, 885)[0]; xbase = P(0, 1070)[0]; xtop = P(0, 1215)[0]
    h = 0.60
    recline = math.degrees(math.asin(min(0.6, (xbase - xtop) / h)))
    parts = [box("bench_cushion", xbase - 0.02, xf, yr, yl, 0.28, 0.44, "fabric", 0.04, 1)]
    for i, (pa, pb) in enumerate(((222, 435), (435, 650), (650, 862))):
        ya, yb = P(pa, 0)[1], P(pb, 0)[1]
        yc = (ya + yb) / 2
        b = backrest("bench_back%d" % i, xbase, yc, (ya - yb) - 0.01, h, recline, 0.42)
        parts.append(b)
        t = top_of(b, h)
        parts.append(box("bench_headrest%d" % i, t.x - 0.06, t.x + 0.05, yc - 0.12, yc + 0.12, t.z + 0.05, t.z + 0.20, "fabric", 0.04, 1))
    for i, pc in enumerate((470, 615)):     # red buckles in the picture
        y = P(pc, 0)[1]
        parts.append(box("bench_buckle%d" % i, xbase - 0.02, xbase + 0.05, y - 0.02, y + 0.02, 0.42, 0.48, "red", 0.005))
    for i, pc in enumerate((285, 445, 640, 800)):   # belt straps down the backrest
        y = P(pc, 0)[1]
        parts.append(box("bench_belt%d" % i, xtop - 0.02, xbase + 0.02, y - 0.025, y + 0.025, 0.44, 0.452, "belt", 0.0))
    return parts


def dash():
    xf, xb = P(0, 120)[0], P(0, 330)[0]
    yl, yr = P(200, 0)[1], P(888, 0)[1]
    dm = box("dash_main", xb, xf, yr, yl, 0.42, 0.98, "plastic", 0.06, 1)
    for v in dm.data.vertices:                      # top slopes down toward the windscreen
        if v.co.z > 0 and v.co.x > 0:
            v.co.z -= 0.16
        if v.co.z < 0 and v.co.x < 0:              # knee area set back under the driver-facing edge
            v.co.x += 0.10
    parts = [dm]
    # instrument cluster hood + gauges (driver side)
    gx, gy = P(370, 262)
    parts.append(box("cluster_hood", gx - 0.06, gx + 0.08, gy - 0.20, gy + 0.20, 0.96, 1.03, "plastic", 0.02, 1))
    for k, pc in enumerate((330, 410)):
        y = P(pc, 0)[1]
        parts.append(cyl("gauge%d" % k, (gx - 0.055, y, 0.92), 0.055, 0.01, (1, 0, 0.35), "screen", 40))
    # centre stack: screen, controls, hazard
    sx, sy = P(545, 305)
    parts.append(box("centre_screen", sx - 0.015, sx + 0.01, sy - 0.11, sy + 0.11, 0.80, 0.92, "screen", 0.005))
    parts.append(box("centre_controls", sx - 0.02, sx + 0.01, sy - 0.12, sy + 0.12, 0.66, 0.78, "plastic", 0.005))
    for k, pc in enumerate((505, 545, 585)):
        y = P(pc, 0)[1]
        parts.append(cyl("knob%d" % k, (sx - 0.03, y, 0.70), 0.018, 0.02, (1, 0, 0), "chrome", 20))
    # air vents (4 across)
    for k, pc in enumerate((240, 470, 625, 850)):
        y = P(pc, 0)[1]
        parts.append(box("vent%d" % k, xb - 0.005, xb + 0.01, y - 0.06, y + 0.06, 0.86, 0.91, "chrome", 0.006))
    # glovebox line (passenger)
    gy2 = P(715, 0)[1]
    parts.append(box("glovebox", xb - 0.004, xb + 0.01, gy2 - 0.16, gy2 + 0.16, 0.60, 0.74, "plastic", 0.01))
    # taxi meter on the dash top
    mx, my = P(596, 228)
    parts.append(box("taxi_meter", mx - 0.05, mx + 0.05, my - 0.10, my + 0.10, 0.98, 1.05, "plastic", 0.008))
    parts.append(box("taxi_meter_led", mx - 0.055, mx - 0.045, my - 0.08, my + 0.08, 0.995, 1.035, "meter", 0.0))
    return parts


def console():
    xf, xb = P(0, 390)[0], P(0, 750)[0]
    yl, yr = P(498, 0)[1], P(588, 0)[1]
    parts = [box("console", xb, xf, yr, yl, 0.0, 0.32, "plastic", 0.02)]
    parts.append(box("armrest", xb, P(0, 575)[0], yr - 0.01, yl + 0.01, 0.32, 0.44, "fabric", 0.03, 1))
    gx, gy = P(540, 450)
    parts.append(cyl("gear_stem", (gx, gy, 0.40), 0.012, 0.14, (0, 0, 1), "chrome", 16))
    parts.append(cyl("gear_knob", (gx, gy, 0.48), 0.028, 0.06, (0, 0, 1), "plastic", 24))
    for k, pc in enumerate((535, 572)):
        cx_, cy_ = P(pc, 520)
        parts.append(cyl("cupholder%d" % k, (cx_, cy_, 0.315), 0.04, 0.01, (0, 0, 1), "carpet", 28))
    return parts


def floor():
    xf, xb = P(0, 330)[0], P(0, 1240)[0]
    yl, yr = P(210, 0)[1], P(876, 0)[1]
    parts = [box("floor", xb, xf, yr, yl, -0.02, 0.0, "carpet", 0.0)]
    # floor mats (driver, passenger, rear) slightly raised
    for nm, (pa, pb, qa, qb) in {"mat_front_l": (250, 470, 400, 470), "mat_front_r": (615, 840, 400, 470),
                                  "mat_rear": (240, 850, 805, 895)}.items():
        xa, ya = P(pa, qa); xbb, yb = P(pb, qb)
        parts.append(box(nm, min(xa, xbb), max(xa, xbb), min(ya, yb), max(ya, yb), 0.0, 0.01, "carpet", 0.002))
    return parts


def steering():
    c = Vector((*P(362, 365), 0.86)); n = Vector((-1.0, 0.0, 0.55)).normalized()   # faces the driver
    R, r = 0.19, 0.018
    bm = bmesh.new(); seg, rs = 64, 14; rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; ring = []
        for j in range(rs):
            t = 2 * math.pi * j / rs
            ring.append(bm.verts.new(((R + r * math.cos(t)) * math.cos(a), (R + r * math.cos(t)) * math.sin(a), r * 1.2 * math.sin(t))))
        rings.append(ring)
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for j in range(rs):
            bm.faces.new((A[j], B[j], B[(j + 1) % rs], A[(j + 1) % rs]))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=R * 0.36, radius2=R * 0.30, depth=R * 0.22)
    for ang in (0, 180, 270):
        rr = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(R * 0.72, R * 0.16, R * 0.07), verts=rr["verts"])
        bmesh.ops.translate(bm, vec=(R * 0.62, 0, 0), verts=rr["verts"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(ang), 3, "Z"), verts=rr["verts"])
    rr = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.035, radius2=0.04, depth=0.28)
    bmesh.ops.translate(bm, vec=(0, 0, -0.16), verts=rr["verts"])
    q = Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=q, verts=bm.verts)
    o = obj("steering_wheel", bm); o.location = c
    o["pivot"] = list(c); o["axis"] = list(n)
    o.data.materials.append(M["plastic"])
    for p in o.data.polygons:
        p.use_smooth = True
    return [o]


def build():
    for o in list(coll().objects):
        bpy.data.objects.remove(o, do_unlink=True)
    mats()
    parts = []
    parts += seat("seat_driver", 355, 480, 790, 265)
    parts += seat("seat_pass", 731, 480, 790, 265)
    parts += bench() + dash() + console() + floor() + steering()
    return parts


if __name__ == "__main__":
    ps = build()
    print("INTERIOR_OK", len(ps))
