# Modern New York vehicles built from measurements: a yellow-cab sedan, a family SUV and a delivery van.
# The body is lofted from cross-sections along the car (rocker, flank, shoulder, glasshouse with tumblehome, roof) following a
# side profile (bumper, hood, windscreen, roof, back light, boot), closed at both ends, wheel arches cut out, then glass,
# lamps, grille, mirrors, handles, plates, seats, dash and steering wheel added. Same output as car_forge.py:
#   <out>/<name>_body.glb, _wheel.glb, _steer.glb, <name>.json   (front = Blender -Y, ground z = 0, origin between the axles)
# Run in an open Blender (scene "Vehicles", watchable) or: blender -b -P modern_car.py -- <out dir> [names...]
import bpy, bmesh, math, json, os, sys
from mathutils import Vector, Matrix
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.expanduser(args[0]) if args else os.path.expanduser('~/Games/LumenNYC/game_data/vehicles')
WANT = args[1:] or ['taxi', 'suv', 'van']
os.makedirs(OUT, exist_ok=True)

# x along the car from the front bumper (0) to the rear (L); profile points (x, top height); belt = waist height
PRESETS = {
    # taxi: fitted to a reference side view (ChatGPT sheet, tools/refs/ref_taxi.jpg), heights scaled to a 1.445 m sedan
    'taxi': dict(L=4.86, W=1.84, R=0.345, wb=2.83, fo=1.02, bot=0.16, belt=0.95, paint=(0.98, 0.72, 0.02), sign=True,
                 prof=[(0.0, 0.52), (0.19, 0.85), (0.39, 0.93), (0.58, 0.98), (0.97, 1.02), (1.36, 1.05), (1.55, 1.16), (1.75, 1.245), (1.94, 1.33),
                       (2.14, 1.39), (2.33, 1.42), (2.72, 1.438), (3.11, 1.443), (3.30, 1.427), (3.49, 1.40), (3.69, 1.355), (3.88, 1.29), (4.08, 1.22),
                       (4.27, 1.14), (4.46, 1.115), (4.66, 1.10), (4.86, 0.93)],
                 cab=(1.40, 4.25), lamp=(0.5, 0.065), grille=(0.62, 0.26), nose=0.75, spokes=10, chrome_trim=True),
    # suv / police: fitted to a reference sheet (tools/refs/ref_police.jpg) of a police utility interceptor
    'suv': dict(L=4.92, W=1.98, R=0.39, wb=2.87, fo=1.01, bot=0.24, belt=1.18, paint=(0.10, 0.11, 0.12), sign=False,
                prof=[(0.0, 0.74), (0.2, 1.06), (0.43, 1.16), (0.85, 1.2), (1.28, 1.24), (1.55, 1.29), (1.92, 1.52), (2.25, 1.68), (2.6, 1.71), (3.4, 1.72), (4.1, 1.71), (4.35, 1.66), (4.55, 1.55), (4.75, 1.3), (4.92, 0.76)], cab=(1.5, 4.6), lamp=(0.38, 0.08), grille=(0.58, 0.22), nose=0.5),
    'police': dict(L=4.92, W=1.98, R=0.39, wb=2.87, fo=1.01, bot=0.24, belt=1.18, paint=(0.95, 0.95, 0.96), sign=False, police=True,
                prof=[(0.0, 0.74), (0.2, 1.06), (0.43, 1.16), (0.85, 1.2), (1.28, 1.24), (1.55, 1.29), (1.92, 1.52), (2.25, 1.68), (2.6, 1.71), (3.4, 1.72), (4.1, 1.71), (4.35, 1.66), (4.55, 1.55), (4.75, 1.3), (4.92, 0.76)], cab=(1.5, 4.6), lamp=(0.38, 0.08), grille=(0.58, 0.22), nose=0.5),
    # van: fitted to a reference sheet (tools/refs/ref_van.jpg) of a high-roof delivery van
    'van': dict(L=6.0, W=2.05, R=0.37, wb=3.75, fo=1.1, bot=0.2, belt=1.15, paint=(0.92, 0.93, 0.94), sign=False,
                prof=[(0.0, 0.72), (0.26, 1.24), (0.52, 1.4), (0.78, 1.5), (1.05, 1.71), (1.31, 1.95), (1.57, 2.17), (1.83, 2.42), (2.09, 2.5), (2.35, 2.54), (5.74, 2.54), (5.9, 2.45), (6.0, 0.92)],
                cab=(1.0, 2.3), lamp=(0.32, 0.1), grille=(0.55, 0.2), nose=0.5),
}

def mat(name, col, metal=0.0, rough=0.5, alpha=1.0, emit=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    b.inputs['Alpha'].default_value = alpha
    if alpha < 1.0: m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 3.0
    return m

def interp(prof, x):
    # monotone cubic (Fritsch-Carlson) through the profile points: smooth, no bumps or overshoot between them
    xs_ = [p[0] for p in prof]; zs_ = [p[1] for p in prof]; n = len(prof)
    if x <= xs_[0]: return zs_[0]
    if x >= xs_[-1]: return zs_[-1]
    d = [(zs_[i + 1] - zs_[i]) / max(1e-6, xs_[i + 1] - xs_[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if d[i] == 0: m[i] = m[i + 1] = 0.0; continue
        a, b = m[i] / d[i], m[i + 1] / d[i]
        if a * a + b * b > 9: t_ = 3 / math.sqrt(a * a + b * b); m[i] = t_ * a * d[i]; m[i + 1] = t_ * b * d[i]
    for i in range(n - 1):
        if xs_[i] <= x <= xs_[i + 1]:
            h = xs_[i + 1] - xs_[i]; t = (x - xs_[i]) / max(1e-6, h)
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
            return h00 * zs_[i] + h10 * h * m[i] + h01 * zs_[i + 1] + h11 * h * m[i + 1]
    return zs_[-1]

def build(name, P):
    sc = bpy.data.scenes.get('Vehicles') or bpy.data.scenes.new('Vehicles')
    if bpy.context.window: bpy.context.window.scene = sc
    for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
    L, W, R, bot, belt = P['L'], P['W'], P['R'], P['bot'], P['belt']
    hw = W / 2
    paint = mat(f'Paint_{name}', P['paint'], 0.6, 0.28)
    glass = mat('Car_Glass_ALPHA', (0.05, 0.07, 0.08), 0.2, 0.05, 0.45)
    black = mat('Car_Trim', (0.02, 0.02, 0.022), 0.1, 0.6)
    chrome = mat('Car_Chrome', (0.8, 0.8, 0.82), 1.0, 0.12)
    head = mat('Car_HeadLamp', (0.9, 0.9, 0.95), 0.3, 0.05, emit=(1.0, 0.95, 0.85))
    tail = mat('Car_TailLamp', (0.6, 0.02, 0.02), 0.1, 0.2, emit=(0.9, 0.02, 0.02))
    tyre = mat('Car_Tyre', (0.03, 0.03, 0.03), 0.0, 0.85)
    rim = mat('Car_Rim', (0.55, 0.56, 0.58), 1.0, 0.25)
    seatm = mat('Car_Seat', (0.08, 0.075, 0.07), 0.0, 0.8)
    plate = mat('Car_Plate', (0.92, 0.9, 0.82), 0.0, 0.4)
    # ---- loft
    xs = [0.0, 0.015, 0.04, 0.08, 0.13, 0.2] + [0.2 + i * (L - 0.4) / 70 for i in range(1, 70)] + [L - 0.2, L - 0.13, L - 0.08, L - 0.04, L - 0.015, L]
    cab0, cab1 = P['cab']
    bm = bmesh.new()
    rings = []
    for x in xs:
        top = interp(P['prof'], x)
        endk = min(1.0, x / P.get('nose', 0.35), (L - x) / 0.35)   # ends taper in plan (rounded corners; a longer curve at a modern nose)
        w = hw * (0.86 + 0.14 * math.sqrt(endk))
        # wheel-arch flares: the flank swells a little over each wheel, like pressed steel
        flare = sum(0.022 * math.exp(-((x - wx_) / 0.42) ** 2) for wx_ in (P['fo'], P['fo'] + P['wb']))
        zb = min(belt, top - 0.02)
        incab = cab0 <= x <= cab1 and top > belt + 0.15
        zt = top
        sec = [(w * 0.92, bot), (w * 0.975, bot + 0.04), (w * 0.995 + flare * 0.5, bot + 0.12), (w + flare, bot + 0.26), (w + flare, (bot + zb) / 2), (w + flare * 0.6, zb - 0.16), (w * 1.003 + flare * 0.3, zb - 0.09), (w * 0.985, zb - 0.03), (w * 0.955, zb)]
        if incab: sec += [(w * 0.84, zt - 0.2), (w * 0.76, zt - 0.07), (w * 0.68, zt - 0.025), (w * 0.45, zt - 0.003), (0.0, zt)]
        else:
            hz = max(zt, zb + 0.02)
            sec += [(w * 0.93, zb + (hz - zb) * 0.35), (w * 0.86, zb + (hz - zb) * 0.7), (w * 0.7, hz - 0.004), (w * 0.4, hz), (0.0, hz + 0.004)]
        row = []
        for (yy, zz) in sec: row.append(bm.verts.new((-yy, -(x - L / 2), zz)))                # left side, bottom -> roof centre
        for (yy, zz) in reversed(sec[:-1]): row.append(bm.verts.new((yy, -(x - L / 2), zz)))  # right side, roof -> bottom
        rings.append((row, incab, x))
    n = len(rings[0][0])
    faces_glass = []
    for i in range(len(rings) - 1):
        a, cab_a, xa = rings[i]; b, cab_b, xb = rings[i + 1]
        for j in range(n - 1):
            f = bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
            # side glass: between shoulder and roof edge on both sides inside the cabin, minus A/B/C pillars
            k = j if j < n // 2 else n - 2 - j          # distance from the left bottom edge, mirrored
            xm = (xa + xb) / 2
            pillar = abs(xm - (cab0 + (cab1 - cab0) * 0.48)) < 0.07 or xm < cab0 + 0.18 or xm > cab1 - 0.14
            if cab_a and cab_b and k in (8, 9) and not pillar: faces_glass.append(f)
            # windscreen / back light: the sloping centre panels at the cabin ends
            if cab_a and cab_b and k >= 8 and (xm < cab0 + 0.5 or xm > cab1 - 0.45) and abs(interp(P['prof'], xa) - interp(P['prof'], xb)) > 0.03: faces_glass.append(f)
    # end caps (fan)
    for row in (rings[0][0], rings[-1][0]):
        c = bm.verts.new(sum((v.co for v in row), Vector()) / len(row)); c.co.z = bot + 0.25
        for j in range(n - 1): bm.faces.new((row[j], row[j + 1], c))
        bm.faces.new((row[-1], row[0], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + '_shell'); bm.to_mesh(me)
    gi = set(f.index for f in faces_glass); bm.free()
    body = bpy.data.objects.new(name + '_Body', me); sc.collection.objects.link(body)
    body.data.materials.append(paint); body.data.materials.append(glass)
    for p in me.polygons:
        if p.index in gi: p.material_index = 1
    sub = body.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    sol = body.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.012; sol.offset = -1
    # wheel arches: cut cylinders a little larger than the tyre
    wf = P['fo']; wr = wf + P['wb']
    for wx in (wf, wr):
        bpy.ops.mesh.primitive_cylinder_add(radius=R + 0.06, depth=W + 0.4, location=(0, -(wx - L / 2), R), rotation=(0, math.pi / 2, 0), vertices=40)
        cutter = bpy.context.object
        bo = body.modifiers.new('arch', 'BOOLEAN'); bo.object = cutter; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
        cutter.hide_set(True); cutter.hide_render = True; cutter.name = 'ArchCut'
    bpy.context.view_layer.objects.active = body
    for m in list(body.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    for o in [o for o in sc.objects if o.name.startswith('ArchCut')]: bpy.data.objects.remove(o, do_unlink=True)
    body.data.shade_smooth_by_angle(angle=math.radians(40)) if hasattr(body.data, 'shade_smooth_by_angle') else None
    parts = [body]
    def box(nm, size, loc, m, rot=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = nm; o.scale = size
        o.rotation_euler.z = rot; bpy.ops.object.transform_apply(scale=True, rotation=True)
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = min(size) * 0.25; bv.segments = 2; bpy.ops.object.modifier_apply(modifier='b')
        o.data.materials.append(m); parts.append(o); return o
    fy = -(0 - L / 2); ry = -(L - L / 2)
    hz = interp(P['prof'], 0.12)
    for s in (-1, 1):
        lw_, lh_ = P.get('lamp', (0.36, 0.11))
        box('HeadL', (lw_, 0.06, lh_), (s * (hw - 0.1 - lw_ / 2), fy - 0.03, hz - 0.03 - lh_ / 2), head)
        box('HeadBezel', (lw_ + 0.04, 0.05, lh_ + 0.04), (s * (hw - 0.1 - lw_ / 2), fy - 0.05, hz - 0.03 - lh_ / 2), black)
        box('DRL', (0.3, 0.02, 0.018), (s * (hw - 0.27), fy + 0.004, hz - 0.015), mat('Car_DRL', (0.95, 0.95, 1.0), 0, 0.2, emit=(0.9, 0.95, 1.0)))
        box('Fog', (0.12, 0.04, 0.06), (s * (hw - 0.32), fy - 0.02, bot + 0.27), head)
        box('TailL', (0.34, 0.06, 0.12), (s * (hw - 0.24), ry + 0.03, min(interp(P['prof'], L - 0.12) - 0.1, belt + 0.05)), tail)
        box('Mirror', (0.14, 0.08, 0.1), (s * (hw + 0.05), -(P['cab'][0] + 0.35 - L / 2), belt + 0.08), paint)
        for dx in (0.35, 1.2):
            if P['cab'][0] + dx < P['cab'][1] - 0.3:
                box('Handle', (0.02, 0.16, 0.03), (s * (hw + 0.005), -(P['cab'][0] + dx + 0.2 - L / 2), belt - 0.06), chrome)
    gw_, gh_ = P.get('grille', (0.5, 0.18))
    if 'grille' in P:
        box('Grille', (W * gw_, 0.05, gh_), (0, fy - 0.0, bot + 0.2 + gh_ / 2), mat('Car_Mesh', (0.015, 0.015, 0.017), 0.2, 0.7))
        box('GrilleTop', (W * 0.5, 0.04, 0.03), (0, fy - 0.03, hz - 0.1), black)
    else: box('Grille', (W * 0.5, 0.05, 0.18), (0, fy - 0.02, hz - 0.2), black)
    if 'grille' in P:   # modern: body-colour bumpers, a black lip and diffuser
        box('LipF', (W * 0.8, 0.1, 0.05), (0, fy - 0.04, bot + 0.04), black)
        box('Diffuser', (W * 0.8, 0.1, 0.1), (0, ry + 0.04, bot + 0.08), black)
    else:
        box('BumperF', (W * 0.96, 0.12, 0.16), (0, fy + 0.02, bot + 0.18), black)
        box('BumperR', (W * 0.96, 0.12, 0.16), (0, ry - 0.02, bot + 0.18), black)
    box('PlateF', (0.52, 0.02, 0.11), (0, fy - 0.05, bot + 0.3), plate)
    box('PlateR', (0.52, 0.02, 0.11), (0, ry + 0.05, interp(P['prof'], L - 0.1) - 0.32), plate)
    # chrome / black trim under the side windows along the cabin
    cl = P['cab'][1] - P['cab'][0] - 0.25
    for s_ in (-1, 1):
        box('BeltTrim', (0.018, cl, 0.022), (s_ * (hw * 0.955 + 0.006), -((P['cab'][0] + P['cab'][1]) / 2 - L / 2), belt + 0.005), chrome if P.get('chrome_trim') else black)
    box('Sill', (0.04, P['wb'] - 2 * R - 0.2, 0.1), (hw - 0.02, -((wf + wr) / 2 - L / 2), bot + 0.08), black)
    box('Sill2', (0.04, P['wb'] - 2 * R - 0.2, 0.1), (-hw + 0.02, -((wf + wr) / 2 - L / 2), bot + 0.08), black)
    if P['sign']:
        rz = interp(P['prof'], (P['cab'][0] + P['cab'][1]) / 2)
        box('TaxiSign', (0.62, 0.2, 0.2), (0, -(((P['cab'][0] + P['cab'][1]) / 2) - L / 2), rz + 0.11), mat('Taxi_Sign', (0.98, 0.75, 0.05), 0, 0.3, emit=(0.5, 0.36, 0.02)))
        for k_ in range(8):
            box(f'Chk{k_}', (0.07, 0.205, 0.05), (-0.245 + k_ * 0.07, -(((P['cab'][0] + P['cab'][1]) / 2) - L / 2), rz + 0.14 + (0.05 if k_ % 2 else 0.0)), black)
        box('Checker', (0.012, 1.6, 0.06), (hw + 0.004, -((P['cab'][0] + 1.0) - L / 2), belt - 0.22), black)
        box('Checker2', (0.012, 1.6, 0.06), (-hw - 0.004, -((P['cab'][0] + 1.0) - L / 2), belt - 0.22), black)
    if P.get('police'):
        # NYPD: light bar (red left, blue right, the game flashes them), dark blue side stripe, push bar
        rz = interp(P['prof'], P['cab'][0] + 0.9)
        box('Bar', (1.3, 0.28, 0.06), (0, -((P['cab'][0] + 0.9) - L / 2), rz + 0.05), black)
        box('BarRed', (0.6, 0.24, 0.1), (-0.33, -((P['cab'][0] + 0.9) - L / 2), rz + 0.12), mat('Police_Red', (0.8, 0.05, 0.05), 0.1, 0.2, emit=(1.0, 0.05, 0.05)))
        box('BarBlue', (0.6, 0.24, 0.1), (0.33, -((P['cab'][0] + 0.9) - L / 2), rz + 0.12), mat('Police_Blue', (0.05, 0.1, 0.8), 0.1, 0.2, emit=(0.05, 0.2, 1.0)))
        navy = mat('Police_Stripe', (0.02, 0.06, 0.28), 0.3, 0.4); sky_ = mat('Police_Pin', (0.2, 0.55, 0.95), 0.3, 0.4)
        for sx in (-1, 1):
            box('Stripe', (0.014, 2.9, 0.2), (sx * (hw + 0.04), -((P["cab"][0] + 1.0) - L / 2), belt - 0.33), navy)
            box('PinA', (0.016, 3.6, 0.025), (sx * (hw + 0.045), -((P["cab"][0] + 1.0) - L / 2), belt - 0.2), sky_)
            box('PinB', (0.016, 3.2, 0.025), (sx * (hw + 0.045), -((P["cab"][0] + 1.0) - L / 2), belt - 0.46), sky_)
            box('Spot', (0.12, 0.12, 0.12), (sx * (hw + 0.02), -((P['cab'][0] + 0.12) - L / 2), belt + 0.28), chrome) if sx < 0 else None
        # push bumper: two uprights and two cross bars in front of the grille
        for ux in (-0.32, 0.32): box('PushUp', (0.07, 0.08, 0.62), (ux, fy + 0.13, bot + 0.45), black)
        box('PushX1', (0.8, 0.07, 0.06), (0, fy + 0.13, bot + 0.62), black); box('PushX2', (0.8, 0.07, 0.06), (0, fy + 0.13, bot + 0.3), black)
    # interior: two rows of seats, dash, steering wheel (SW_ = separate part the game turns)
    cx0 = P['cab'][0]
    for row, dx in ((0, 0.95), (1, 1.85)):
        if cx0 + dx > P['cab'][1] - 0.2: continue
        for s in ((-1, 1) if row == 0 else (0,)):
            wd = 0.5 if row == 0 else W * 0.8
            box('SeatCushion', (wd, 0.5, 0.14), (s * 0.4 if row == 0 else 0, -(cx0 + dx - L / 2), bot + 0.32), seatm)
            box('SeatBack', (wd, 0.12, 0.6), (s * 0.4 if row == 0 else 0, -(cx0 + dx + 0.28 - L / 2), bot + 0.68), seatm, 0)
    box('Dash', (W * 0.86, 0.45, 0.22), (0, -(cx0 + 0.3 - L / 2), belt - 0.02), black)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18, minor_radius=0.018, location=(-0.4, -(cx0 + 0.58 - L / 2), belt + 0.08), rotation=(math.radians(70), 0, 0))
    swo = bpy.context.object; swo.name = 'SW_wheel'; swo.data.materials.append(black)
    # ---- wheel: tyre (lathed profile with sidewall bulge) + 5-spoke alloy
    bm = bmesh.new()
    prof = [(R * 0.66, -0.11), (R * 0.9, -0.115), (R * 0.99, -0.095), (R, 0.0), (R * 0.99, 0.095), (R * 0.9, 0.115), (R * 0.66, 0.11)]
    seg = 40; rings2 = []
    for i in range(seg):
        a = i / seg * math.tau
        rings2.append([bm.verts.new((z, math.cos(a) * r, math.sin(a) * r)) for r, z in prof])
    for i in range(seg):
        A, B = rings2[i], rings2[(i + 1) % seg]
        for j in range(len(prof) - 1): bm.faces.new((A[j], A[j + 1], B[j + 1], B[j]))
    me = bpy.data.meshes.new('tyre'); bm.to_mesh(me); bm.free()
    ty = bpy.data.objects.new('Wheel_FL', me); sc.collection.objects.link(ty); ty.data.materials.append(tyre)
    ty.data.shade_smooth() if hasattr(ty.data, 'shade_smooth') else None
    bpy.ops.mesh.primitive_cylinder_add(radius=R * 0.66, depth=0.2, vertices=40, location=(0, 0, 0), rotation=(0, math.pi / 2, 0))
    disc = bpy.context.object; disc.data.materials.append(rim)
    bpy.ops.mesh.primitive_cylinder_add(radius=R * 0.6, depth=0.3, vertices=40, location=(0.1, 0, 0), rotation=(0, math.pi / 2, 0))
    hole = bpy.context.object
    bo = disc.modifiers.new('h', 'BOOLEAN'); bo.object = hole; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    bpy.context.view_layer.objects.active = disc; bpy.ops.object.modifier_apply(modifier='h'); bpy.data.objects.remove(hole, do_unlink=True)
    spokes = [disc]
    nsp = P.get('spokes', 5)
    for k in range(nsp):
        a = k / nsp * math.tau
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.07, math.cos(a) * R * 0.32, math.sin(a) * R * 0.32))
        sp = bpy.context.object; sp.scale = (0.04, 0.07 * 5 / nsp + 0.012, R * 0.62); sp.rotation_euler.x = a - math.pi / 2; bpy.ops.object.transform_apply(scale=True, rotation=True)
        sp.data.materials.append(rim); spokes.append(sp)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=0.09, vertices=20, location=(-0.08, 0, 0), rotation=(0, math.pi / 2, 0))
    hub = bpy.context.object; hub.data.materials.append(chrome); spokes.append(hub)
    disc_m = mat('Car_Brake', (0.35, 0.35, 0.36), 0.9, 0.4); cal_m = mat('Car_Caliper', (0.55, 0.06, 0.04), 0.2, 0.4)
    bpy.ops.mesh.primitive_cylinder_add(radius=R * 0.55, depth=0.025, vertices=32, location=(0.03, 0, 0), rotation=(0, math.pi / 2, 0))
    bd = bpy.context.object; bd.data.materials.append(disc_m); spokes.append(bd)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.01, 0, R * 0.42)); cal = bpy.context.object; cal.scale = (0.06, 0.16, 0.07)
    bpy.ops.object.transform_apply(scale=True); cal.data.materials.append(cal_m); spokes.append(cal)
    for k in range(3):                 # circumferential tread grooves
        bpy.ops.mesh.primitive_torus_add(major_radius=R - 0.004, minor_radius=0.006, major_segments=40, minor_segments=4, location=(-0.06 + k * 0.06, 0, 0), rotation=(0, math.pi / 2, 0))
        g = bpy.context.object; g.data.materials.append(black); spokes.append(g)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in spokes + [ty]: o.select_set(True)
    bpy.context.view_layer.objects.active = ty; bpy.ops.object.join()
    wheel = bpy.context.object; wheel.name = name + '_Wheel'
    # ---- join body parts, export like car_forge
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = body; bpy.ops.object.join(); B = bpy.context.object
    # built with the front at +Y; the game's convention is front = -Y: mirror along Y (left stays left)
    B.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); B.data.flip_normals()
    info = {'name': name, 'radius': R, 'wheel_side': 'left', 'wheels': {}}
    for key, (wx, sx) in {'FL': (wf, -1), 'FR': (wf, 1), 'RL': (wr, -1), 'RR': (wr, 1)}.items():
        info['wheels'][key] = [round(sx * (hw - 0.13), 4), round(wx - L / 2, 4), round(R, 4)]
    sw = bpy.data.objects['SW_wheel']; pc = sw.location.copy(); pc.y = -pc.y; sw.rotation_euler.x = -sw.rotation_euler.x
    sw.data.transform(Matrix.Translation(Vector((0, 0, 0)))); sw.location = (0, 0, 0)
    info['steer'] = [round(pc.x, 4), round(pc.y, 4), round(pc.z, 4)]
    bb = [B.matrix_world @ Vector(b) for b in B.bound_box]
    info['min'] = [round(min(p.x for p in bb), 3), round(min(p.y for p in bb), 3), round(min(p.z for p in bb), 3)]
    info['max'] = [round(max(p.x for p in bb), 3), round(max(p.y for p in bb), 3), round(max(p.z for p in bb), 3)]
    info['length'] = L; info['width'] = W; info['height'] = info['max'][2]
    # the tyre's outer face is at -x (left wheel)
    wheel.location = (0, 0, 0)
    for part, file in [(B, 'body'), (wheel, 'wheel'), (sw, 'steer')]:
        for o in bpy.context.view_layer.objects: o.select_set(False)
        part.select_set(True); bpy.context.view_layer.objects.active = part
        bpy.ops.export_scene.gltf(filepath=f'{OUT}/{name}_{file}.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
    json.dump(info, open(f'{OUT}/{name}.json', 'w'), indent=1)
    # for the watcher: put the wheels on for the look
    for key, p in info['wheels'].items():
        w = wheel.copy(); sc.collection.objects.link(w); w.location = p
        if p[0] > 0: w.rotation_euler.z = math.pi
    B.location = (0, 0, 0); sw.location = pc
    print('CAR OK', name, json.dumps(info), flush=True)
    return info

done = [build(n, PRESETS[n]) for n in WANT]
