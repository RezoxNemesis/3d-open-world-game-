# OREZ Forge Object Mode, Blender stage: materials, separate parts and the rig.
#   blender -b --factory-startup -P forge_parts.py -- fitted.glb bp.json out_dir name category [body_faces]
# Input: the fitted AI model (forge frame: glTF -Z = front, Y up, real size, ground at 0) and the blueprint json.
# Output (vehicles): <name>_body.glb, <name>_wheel.glb, <name>_door_FL/FR/RL/RR.glb, <name>_bonnet.glb, <name>_boot.glb,
#   <name>_interior.glb, <name>.json (wheels, parts with hinge + axis + open angle, light groups, sizes).
#   Body materials: ForgePaint, ForgeGlass, ForgeTrim, ForgeChrome, ForgeLight_Head/Brake/IndL/IndR (game sets emission).
# Output (props): <name>.glb with materials split the same way (paint/metal/glass) and real-world roughness.
import bpy, bmesh, sys, json, math, os
from mathutils import Vector, Matrix
import numpy as np

a = sys.argv[sys.argv.index('--') + 1:]
SRC, BPF, OUT, NAME, CAT = a[0], a[1], a[2], a[3], a[4]
FACES = int(a[5]) if len(a) > 5 else (160000 if CAT == 'car' else 8000)   # cars keep the generator's surface; the game uses a light copy far away
bp = json.load(open(BPF))
L = bp['L']; H = bp['H']
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for m in list(bpy.data.materials): bpy.data.materials.remove(m)
bpy.ops.import_scene.gltf(filepath=SRC)
ms = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
B = bpy.context.view_layer.objects.active
B.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o.type != 'MESH': bpy.data.objects.remove(o)
# forge frame -> Blender: x = right, y = L/2 - x_car (front +y), z up.  Game frame: front at -y.
B.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
me = B.data

# ---------------------------------------------------------------- texture access (classify faces by their colour)
mat0 = me.materials[0] if me.materials else None
tex_img = None
if mat0 and mat0.use_nodes:
    for n in mat0.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image is not None:
            for l in mat0.node_tree.links:
                if l.from_node == n and l.to_socket.name == 'Base Color': tex_img = n.image
TW, TH = (tex_img.size[0], tex_img.size[1]) if tex_img else (1, 1)
TPX = np.array(tex_img.pixels[:], dtype=np.float32).reshape(TH, TW, 4)[..., :3] if tex_img else None   # linear, bottom-up

def face_colour(bm, f, uvl):
    if TPX is None: return np.array([0.5, 0.5, 0.5])
    cs = []
    uvs = [l[uvl].uv for l in f.loops]
    cu = sum(u.x for u in uvs) / len(uvs); cv = sum(u.y for u in uvs) / len(uvs)
    for (u, v) in [(cu, cv)] + [((cu + uv.x) / 2, (cv + uv.y) / 2) for uv in uvs]:
        x = int(min(TW - 1, max(0, u * TW))); y = int(min(TH - 1, max(0, v * TH)))
        cs.append(TPX[y, x])
    c = np.median(np.array(cs), 0)
    return np.clip(c, 0, 1) ** (1 / 2.2)                     # sRGB-ish 0..1

def hsv(c):
    mx, mn = float(c.max()), float(c.min())
    s = 0.0 if mx < 1e-4 else (mx - mn) / mx
    r, g, b = c
    if mx - mn < 1e-5: h = 0.0
    elif mx == r: h = ((g - b) / (mx - mn)) % 6
    elif mx == g: h = (b - r) / (mx - mn) + 2
    else: h = (r - g) / (mx - mn) + 4
    return h * 60, s, mx

# ---------------------------------------------------------------- materials
def mkmat(name, col=None, rough=0.5, metal=0.0, alpha=1.0, emit=None, use_tex=True, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    if use_tex and tex_img is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = tex_img
        if col is not None:            # tinted texture (keeps detail, pulls toward the class colour)
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['Factor'].default_value = 0.0
            nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        else:
            nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    elif col is not None:
        b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if coat > 0:
        try: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.08
        except KeyError: pass
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: m.blend_method = 'BLEND'
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 0.0
    return m

if CAT == 'car':
    MATS = {
        'paint': mkmat('ForgePaint', rough=0.42, metal=0.0, coat=0.35),     # satin car paint, not oily
        'glass': mkmat('ForgeGlass', col=(0.03, 0.04, 0.05), rough=0.04, alpha=0.38, use_tex=False),
        'trim': mkmat('ForgeTrim', rough=0.65),                             # black plastic, grilles, seals
        'chrome': mkmat('ForgeChrome', rough=0.18, metal=1.0),
        'head': mkmat('ForgeLight_Head', rough=0.08, emit=(1.0, 0.95, 0.85)),
        'brake': mkmat('ForgeLight_Brake', rough=0.1, emit=(1.0, 0.05, 0.02)),
        'indL': mkmat('ForgeLight_IndL', rough=0.1, emit=(1.0, 0.55, 0.05)),
        'indR': mkmat('ForgeLight_IndR', rough=0.1, emit=(1.0, 0.55, 0.05)),
        'rubber': mkmat('ForgeRubber', rough=0.9),
    }
else:
    MATS = {
        'paint': mkmat('ForgePaint', rough=0.6),
        'metal': mkmat('ForgeMetal', rough=0.45, metal=0.6),
        'glass': mkmat('ForgeGlass', col=(0.05, 0.06, 0.07), rough=0.05, alpha=0.4, use_tex=False),
        'wood': mkmat('ForgeWood', rough=0.75),
    }
ORDER = list(MATS.keys())
me.materials.clear()
for k in ORDER: me.materials.append(MATS[k])

bm = bmesh.new(); bm.from_mesh(me)
bm.faces.ensure_lookup_table()
uvl = bm.loops.layers.uv.active
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
hw = max(abs(min(xs)), abs(max(xs))); ymin, ymax = min(ys), max(ys); ztop = max(zs)
info = {'name': NAME, 'forge': 'objectmode2', 'category': CAT}

def classify_car(f, c, cen, n):
    h, s, v = hsv(c)
    yr = (cen.y - ymin) / (ymax - ymin)          # 0 = front bumper, 1 = rear
    zr = cen.z / ztop
    side = -1 if cen.x < 0 else 1
    belt = 0.56
    # lights first (position + colour). Head lamps sit 0.45-1.2 m up and must be brighter than the paint around them
    # (on a white cab the whole front is bright: only near-white-hot pixels count there)
    head_v = min(0.96, max(0.62, BODY_V + 0.16, FRONT_V + 0.12))
    if yr < 0.09 and 0.45 < cen.z < 1.25 and zr < 0.72 and v > head_v and s < 0.35:
        return 'indL' if (abs(cen.x) > hw * 0.62 and side < 0) else ('indR' if abs(cen.x) > hw * 0.62 else 'head')
    if yr > 0.88 and 0.35 < cen.z < 1.8 and zr < 0.85 and (h < 25 or h > 330) and s > 0.3 and v > 0.12:
        return 'brake' if abs(cen.x) < hw * 0.7 else ('indL' if side < 0 else 'indR')
    if zr > belt and v < 0.42 and s < 0.45 and abs(n.z) < 0.97 and not (zr > 0.93 and n.z > 0.9):
        return 'glass'
    # chrome only where cars have it (grille, bumpers, trims at the ends); bright grey panels elsewhere are white paint
    if v > 0.82 and s < 0.1 and not WHITE and (yr < 0.1 or yr > 0.92) and zr < 0.55:
        return 'chrome'
    if v < 0.24 and s < 0.4:
        return 'trim'
    return 'paint'

def classify_prop(f, c, cen, n):
    # props keep ONE material: per-triangle splits on a decimated mesh look like cracked glass (worn paint stays paint)
    return 'paint'
    h, s, v = hsv(c)
    if v < 0.28 and s < 0.35: return 'metal'
    if 15 < h < 50 and s > 0.35 and v < 0.6: return 'wood'
    return 'paint'

# body colour: white / silver cars must not turn into chrome
WHITE = False; BODY_V = 0.5; FRONT_V = 0.0
if CAT == 'car':
    cols_ = [face_colour(bm, f, uvl) for f in list(bm.faces)[::max(1, len(bm.faces) // 4000)]
             if (f.normal.z > 0.8 and f.calc_center_median().z > 0.55 * ztop) or (abs(f.normal.x) > 0.7 and 0.25 * ztop < f.calc_center_median().z < 0.5 * ztop)]
    if cols_:
        med = np.median(np.array(cols_), 0); hh, ss, vv = hsv(med)
        # bonnet/roof + lower sides: a white or silver body is bright and grey across most of them
        arr = np.array(cols_); sat_ = (arr.max(1) - arr.min(1)) / np.maximum(arr.max(1), 1e-3)
        WHITE = float(((arr.max(1) > 0.6) & (sat_ < 0.18)).mean()) > 0.25
        BODY_V = float(vv)
    # the nose itself (bumper, grille, lamps): lamps must outshine it, so a white bumper is never taken for a lamp
    fv_ = [hsv(face_colour(bm, f, uvl))[2] for f in list(bm.faces)[::max(1, len(bm.faces) // 20000)]
           if (f.calc_center_median().y - ymin) / (ymax - ymin) < 0.09 and 0.3 < f.calc_center_median().z < 1.2]
    if len(fv_) > 20: FRONT_V = float(np.median(fv_)); print('front median brightness %.2f' % FRONT_V)
    if cols_: print('body colour', np.round(med, 2), 'white/silver' if WHITE else '')
cls_of = {}
for f in bm.faces:
    c = face_colour(bm, f, uvl); cen = f.calc_center_median()
    k = classify_car(f, c, cen, f.normal) if CAT == 'car' else classify_prop(f, c, cen, f.normal)
    cls_of[f.index] = k
# head lamps are small: if "head" covers far more than two lamps would (a white cab's bright front, a chrome bumper),
# it is paint, not light - better no glow than a glowing bumper
def _head_check(cls):
    ha = sum(f.calc_area() for f in bm.faces if cls.get(f.index) == 'head')
    if ha > 0.16:
        print('head lamp area %.2f m2 is too big: treated as paint' % ha)
        for f in bm.faces:
            if cls.get(f.index) == 'head': cls[f.index] = 'paint'
if CAT == 'car': _head_check(cls_of)
# smooth labels: a face takes its neighbours' majority if it is isolated (removes speckle)
for _ in range(2):
    new = {}
    for f in bm.faces:
        cnt = {}
        for e in f.edges:
            for g in e.link_faces:
                if g is not f: cnt[cls_of[g.index]] = cnt.get(cls_of[g.index], 0) + 1
        k = cls_of[f.index]
        if cnt:
            top = max(cnt, key=cnt.get)
            if top != k and cnt.get(k, 0) == 0: k = top
        new[f.index] = k
    cls_of = new
for f in bm.faces: f.material_index = ORDER.index(cls_of[f.index])
counts = {}
for k in cls_of.values(): counts[k] = counts.get(k, 0) + 1
info['material_faces'] = counts
print('classes', counts)

def split_off(faces, name):
    """Move faces into their own object (UVs + material slots kept)."""
    nb = bmesh.new()
    vmap = {}
    uvn = nb.loops.layers.uv.new('UVMap')
    for f in faces:
        vs = []
        for v in f.verts:
            if v not in vmap: vmap[v] = nb.verts.new(v.co)
            vs.append(vmap[v])
        try:
            nf = nb.faces.new(vs)
            for ls, ld in zip(f.loops, nf.loops): ld[uvn].uv = ls[uvl].uv
            nf.material_index = f.material_index
        except ValueError:
            pass
    m2 = bpy.data.meshes.new(name); nb.to_mesh(m2); nb.free()
    for mt in me.materials: m2.materials.append(mt)
    o = bpy.data.objects.new(name, m2); bpy.context.scene.collection.objects.link(o)
    return o

parts = {}
if CAT == 'car':
    R = bp['R']; wf, wr = bp['wheel_front'], bp['wheel_rear']; mid = (wf + wr) / 2
    # the model's own wheels: centre positions from the blueprint (forge x from the front bumper)
    yf = ymin + wf; yr_ = ymin + wr
    # the picture's wheel centres can be a little off (Hough on a photo): re-centre each axle on the model's own tyres,
    # the low, outermost vertices around the expected spot
    def recentre(yc):
        ys_ = [v.co.y for v in bm.verts if 0.04 < v.co.z < R * 0.8 and abs(v.co.x) > hw * 0.55 and abs(v.co.y - yc) < R * 1.3]
        if len(ys_) < 30: return yc
        lo, hi = np.percentile(ys_, 3), np.percentile(ys_, 97)
        c = (lo + hi) / 2
        return c if abs(c - yc) < R * 0.8 else yc
    yf2, yr2 = recentre(yf), recentre(yr_)
    print('axles from picture %.2f %.2f, re-centred on tyres %.2f %.2f' % (yf - ymin, yr_ - ymin, yf2 - ymin, yr2 - ymin))
    yf, yr_ = yf2, yr2
    def edge_x(yc, sd):
        best = 0.0
        for v in bm.verts:
            if abs(v.co.y - yc) < R * 0.6 and abs(v.co.z - R) < R * 0.5 and v.co.x * sd > best: best = v.co.x * sd
        return best
    tx = min(edge_x(yf, -1), edge_x(yf, 1), edge_x(yr_, -1), edge_x(yr_, 1))
    # clean panel cuts: bisect the surface along the panel lines first, so parts get straight edges
    glass_f = [f for f in bm.faces if cls_of[f.index] == 'glass']
    glass_ys = [f.calc_center_median().y for f in glass_f if f.normal.z > 0.3]
    ws_front = min(glass_ys) if glass_ys else ymin + L * 0.32
    rw_back = max(glass_ys) if glass_ys else ymax - L * 0.2
    side_gl = [f.calc_center_median().z for f in glass_f if abs(f.normal.x) > 0.5]
    roof_edge = (np.percentile(side_gl, 92) + 0.02) if side_gl else ztop * 0.88
    y_a = yf + R * 1.12; y_b = yr_ - R * 1.12; y_split = y_a + (y_b - y_a) * 0.52
    # trucks, vans with a box, fire engines (long, cab at the front): one door each side on the cab only, no bonnet / boot.
    # Buses (very long, glass all along): no opening doors at all.
    LONG = L > 5.8; BUS = L > 9.5 and len([1 for f in glass_f if abs(f.normal.x) > 0.5 and f.calc_center_median().y > ymin + L * 0.6]) > 30
    if LONG:
        cab_gl = [f.calc_center_median().y for f in glass_f if abs(f.normal.x) > 0.5 and f.calc_center_median().y < ymin + L * 0.45]
        cab_end = (np.percentile(cab_gl, 95) + 0.12) if len(cab_gl) > 5 else ymin + 2.2
        cab_end = min(cab_end, ymin + L * 0.45)
        y_a = max(ymin + 0.3, (np.percentile(cab_gl, 3) - 0.15) if len(cab_gl) > 5 else ymin + 0.4)
        y_b = cab_end; y_split = y_b
        print('long vehicle: cab', round(y_a - ymin, 2), '..', round(y_b - ymin, 2), 'm from the front', 'BUS' if BUS else '')
    z_lo = R * 0.55; z_hi = min(roof_edge, ztop - 0.06)
    x_in = hw * 0.5
    def cut(co, no):
        geom = list(set(bm.verts) | set(bm.edges) | set(bm.faces))
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=Vector(co), plane_no=Vector(no))
    for yv in (y_a, y_split, y_b): cut((0, yv, 0), (0, 1, 0))
    for zv in (z_lo, z_hi): cut((0, 0, zv), (0, 0, 1))
    for xv in (-x_in, x_in): cut((xv, 0, 0), (1, 0, 0))
    bon_front = ymin + L * 0.06
    cut((0, ws_front - 0.02, 0), (0, 1, 0)); cut((0, bon_front, 0), (0, 1, 0))
    cut((0, rw_back + 0.02, 0), (0, 1, 0))
    for xv in (-hw * 0.78, hw * 0.78): cut((xv, 0, 0), (1, 0, 0))
    bm.faces.ensure_lookup_table()
    # labels for the new (split) faces: nearest old label by colour again
    for f in bm.faces:
        if f.index not in cls_of or True:
            pass
    lab = {}
    for f in bm.faces:
        c = face_colour(bm, f, uvl); cen = f.calc_center_median()
        lab[f] = classify_car(f, c, cen, f.normal)
    cls_of = {f.index: lab[f] for f in bm.faces}
    _head_check(cls_of)
    for f in bm.faces: lab[f] = cls_of[f.index]
    for f in bm.faces: f.material_index = ORDER.index(lab[f])
    used = set()
    # the tyre + rim: inside the wheel circle (the arch liner sits just outside it), outermost 0.3 m only
    wheel_faces = {k: [] for k in ('FL', 'FR', 'RL', 'RR')}
    outer = {}
    for k, yc, sd in (('FL', yf, -1), ('FR', yf, 1), ('RL', yr_, -1), ('RR', yr_, 1)):
        # the lower half of the wheel circle is below the arch: only tyre there, so its outermost point is the tyre face
        xs_ = [v.co.x * sd for v in bm.verts
               if 0.04 < v.co.z < R * 0.9 and abs(v.co.y - yc) < R * 0.75 and v.co.x * sd > hw * 0.3]
        outer[k] = max(xs_) if xs_ else tx
    # the same track both sides of an axle (AI models are a little lopsided)
    for a_, b_ in (('FL', 'FR'), ('RL', 'RR')):
        m_ = (outer[a_] + outer[b_]) / 2; outer[a_] = outer[b_] = m_
    tw = 0.30
    # some AI models tuck the tyres deep inside the arches (or leave them out): then the wheel faces found are suspension
    # junk. Compare with the body side just above the arch; if the tyres sit far inside, put clean generated wheels
    # flush with the arches instead.
    def side_x(yc):
        xs2 = [abs(v.co.x) for v in bm.verts if abs(v.co.y - yc) < R * 1.1 and R * 1.05 < v.co.z < R * 1.7]
        return float(np.percentile(xs2, 97)) if len(xs2) > 30 else hw
    INSET = False
    for a_, yc in (('FL', yf), ('RL', yr_)):
        sx = side_x(yc)
        if outer[a_] < sx - 0.22:
            INSET = True
    if INSET:
        for k, yc in (('FL', yf), ('FR', yf), ('RL', yr_), ('RR', yr_)): outer[k] = side_x(yc) - 0.05
        print('wheel outer faces: tyres tucked inside the arches -> generated wheels at', {k: round(v, 3) for k, v in outer.items()})
        wb = bmesh.new()
        t_ = bmesh.ops.create_cone(wb, cap_ends=True, segments=36, radius1=R, radius2=R, depth=0.24)
        for v in t_['verts']: pass
        r_ = bmesh.ops.create_cone(wb, cap_ends=True, segments=36, radius1=R * 0.62, radius2=R * 0.62, depth=0.252)
        rim_v = set(r_['verts'])
        for f in wb.faces: f.material_index = 1 if all(v in rim_v for v in f.verts) else 0
        bmesh.ops.rotate(wb, verts=wb.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'))
        bmesh.ops.translate(wb, verts=wb.verts, vec=Vector((-(outer['FL'] - tw / 2), yf, R)))
        wm = bpy.data.meshes.new(NAME + '_wheel'); wb.to_mesh(wm); wb.free()
        wm.materials.append(mkmat('ForgeTyre', col=(0.03, 0.03, 0.03), rough=0.9, use_tex=False))
        wm.materials.append(mkmat('ForgeRim', col=(0.6, 0.61, 0.63), rough=0.3, metal=0.9, use_tex=False))
        for pl in wm.polygons: pl.use_smooth = True
        W = bpy.data.objects.new(NAME + '_wheel', wm); bpy.context.scene.collection.objects.link(W)
    else:
        for f in bm.faces:
            c = f.calc_center_median()
            for k, yc, sd in (('FL', yf, -1), ('FR', yf, 1), ('RL', yr_, -1), ('RR', yr_, 1)):
                if outer[k] - tw < c.x * sd < outer[k] + 0.08 and math.hypot(c.y - yc, c.z - R) < R * 0.99:
                    wheel_faces[k].append(f); break
        print('wheel outer faces', {k: round(v, 3) for k, v in outer.items()})
        W = split_off(wheel_faces['FL'], NAME + '_wheel')
        used |= set(f for g in wheel_faces.values() for f in g)
    door_faces = {k: [] for k in ('FL', 'FR', 'RL', 'RR')}
    for f in bm.faces:
        if f in used or BUS: continue
        c = f.calc_center_median()
        if y_a < c.y < y_b and z_lo < c.z < z_hi and abs(c.x) > x_in:
            door_faces[('F' if c.y < y_split else 'R') + ('L' if c.x < 0 else 'R')].append(f)
    bon, boot = [], []
    for f in bm.faces:
        if f in used: continue
        c = f.calc_center_median()
        if not LONG and abs(c.x) < hw * 0.78 and c.z > R * 1.7 and lab[f] != 'glass':
            if bon_front < c.y < ws_front - 0.02 and f.normal.z > 0.3: bon.append(f)
            elif rw_back + 0.02 < c.y < ymax - L * 0.02 and f.normal.z > 0.35: boot.append(f)
    def hinge(fs, kind):
        pts = [v.co for f in fs for v in f.verts]
        if not pts: return None
        mnv = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mxv = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        if kind == 'door':
            sd = -1 if (mnv.x + mxv.x) < 0 else 1
            return {'hinge': [round((mxv.x if sd > 0 else mnv.x), 3), round(mnv.y, 3), round((mnv.z + mxv.z) / 2, 3)],
                    'axis': [0, 0, 1], 'open_deg': round(-62 * sd, 1)}
        if kind == 'bonnet':
            return {'hinge': [0.0, round(mxv.y, 3), round(mxv.z, 3)], 'axis': [1, 0, 0], 'open_deg': -55.0}
        return {'hinge': [0.0, round(mnv.y, 3), round(mxv.z, 3)], 'axis': [1, 0, 0], 'open_deg': 60.0}
    part_objs = []
    for k, fs in door_faces.items():
        if len(fs) > 50:
            o = split_off(fs, f'{NAME}_door_{k}'); hg = hinge(fs, 'door'); hg['file'] = f'{NAME}_door_{k}.glb'
            hg['hinge'][1] = round(y_a if k[0] == 'F' else y_split, 3)
            parts['door_' + k] = hg; part_objs.append((o, hg)); used |= set(fs)
    for fs, k in ((bon, 'bonnet'), (boot, 'boot')):
        if len(fs) > 50:
            o = split_off(fs, f'{NAME}_{k}'); hg = hinge(fs, k); hg['file'] = f'{NAME}_{k}.glb'
            parts[k] = hg; part_objs.append((o, hg)); used |= set(fs)
    # light groups: centre + size of each emissive group (for real lights in the game)
    lights = {}
    for k in ('head', 'brake', 'indL', 'indR'):
        pts = [f.calc_center_median() for f in bm.faces if cls_of[f.index] == k]
        if pts:
            for sd in (-1, 1):
                ps = [p for p in pts if p.x * sd > 0] if k in ('head', 'brake') else pts
                if not ps: continue
                c = sum(ps, Vector()) / len(ps)
                lights.setdefault(k, []).append([round(c.x, 3), round(c.y, 3), round(c.z, 3)])
                if k not in ('head', 'brake'): break
    info['lights'] = lights
    # cabin floor height: the body's lower edge along the cab sides, measured before the doors are cut away
    sill = [v.co.z for v in bm.verts if abs(v.co.x) > hw * 0.75 and y_a < v.co.y < y_b and v.co.z > R * 0.6
            and abs(v.co.y - yf) > R * 1.25]
    sill_z = float(np.percentile(sill, 4)) if len(sill) > 50 else None
    # remove the cut parts from the body (doors leave openings: the interior shell fills the view)
    bmesh.ops.delete(bm, geom=list(used), context='FACES')
    bm.to_mesh(me); bm.free()
    # ---- interior module (v1): floor, dashboard, two seat rows and a steering wheel sized to the cabin
    cab_y0 = y_a + 0.05; cab_y1 = y_b - 0.05; cab_w = hw * 0.8
    inside = sum(1 for f in bm.faces if abs(f.calc_center_median().x) < hw * 0.55 and cab_y0 < f.calc_center_median().y < cab_y1
                 and R * 1.2 < f.calc_center_median().z < ztop * 0.75) if False else 0
    parts_int = []
    def box(cx, cy, cz, sx, sy, sz, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, cz)); o = bpy.context.object
        o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(scale=True)
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = min(sx, sy, sz) * 0.18; bv.segments = 3
        bpy.ops.object.modifier_apply(modifier='b')
        o.data.materials.append(mat); parts_int.append(o); return o
    seat = bpy.data.materials.new('ForgeSeat'); seat.use_nodes = True
    seat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.04, 0.04, 0.045, 1)
    seat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.55
    dash = bpy.data.materials.new('ForgeDash'); dash.use_nodes = True
    dash.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.025, 0.025, 0.03, 1)
    dash.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.7
    zf = R * 0.95                                              # cabin floor
    # tall cabs (step vans, trucks, buses): the floor is at the body's lower edge along the cab, not at the axle
    if sill_z is not None:
        zf = min(max(zf, sill_z + 0.04), ztop * 0.4)
    print('cabin floor at %.2f m' % zf)
    box(0, (cab_y0 + cab_y1) / 2, zf, cab_w * 2, (cab_y1 - cab_y0), 0.06, dash)
    box(0, cab_y0 + 0.18, zf + 0.42, cab_w * 2, 0.36, 0.34, dash)                         # dashboard
    rows = [cab_y0 + (cab_y1 - cab_y0) * 0.42, cab_y0 + (cab_y1 - cab_y0) * 0.8]
    for ri, ry in enumerate(rows):
        for sx in ((-cab_w * 0.48, cab_w * 0.48) if ri == 0 else (0,)):
            w_ = cab_w * 0.78 if ri == 0 else cab_w * 1.8
            box(sx, ry, zf + 0.22, w_, 0.5, 0.16, seat)                                       # cushion
            box(sx, ry + 0.26, zf + 0.55, w_, 0.12, 0.62, seat)                               # back
    bpy.ops.mesh.primitive_torus_add(major_radius=0.18, minor_radius=0.018, location=(-cab_w * 0.48, cab_y0 + 0.42, zf + 0.62),
                                     rotation=(math.radians(70), 0, 0))
    sw = bpy.context.object; sw.data.materials.append(dash)
    info['steer'] = [round(sw.location.x, 3), round(-sw.location.y, 3) * -1, round(sw.location.z, 3)]
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts_int: o.select_set(True)
    bpy.context.view_layer.objects.active = parts_int[0]; bpy.ops.object.join(); INT = bpy.context.object; INT.name = NAME + '_interior'
    # ---- centre everything between the axles (game convention), and export
    shift = Matrix.Translation((0, -(yf + yr_) / 2, 0))
    allp = [B, W, INT] + [o for o, _ in part_objs]
    for o in allp: o.data.transform(shift)
    yfc, yrc = yf - (yf + yr_) / 2, yr_ - (yf + yr_) / 2
    for _, hg in part_objs: hg['hinge'][1] = round(hg['hinge'][1] - (yf + yr_) / 2, 3)
    for k in info['lights']: info['lights'][k] = [[p[0], round(p[1] - (yf + yr_) / 2, 3), p[2]] for p in info['lights'][k]]
    info['steer'] = [round(sw.location.x, 3), round(sw.location.y - (yf + yr_) / 2, 3), round(sw.location.z, 3)]
    sw.location = (0, 0, 0)
    # wheel template centred, outer face at -x
    wv = [v.co for v in W.data.vertices]
    wc = Vector((sum(v.x for v in wv) / len(wv), yfc, R)) if wv else Vector((0, yfc, R))
    # origin = the middle of the tyre (outer face at -x for the left-wheel template)
    wcx = (min(v.x for v in wv) + max(v.x for v in wv)) / 2 if wv else -(outer['FL'] - tw / 2)
    W.data.transform(Matrix.Translation((-wcx, -yfc, -R)))
    info['radius'] = round(R, 4); info['wheel_side'] = 'left'; info['wheels'] = {}
    for k, yc, sd in (('FL', yfc, -1), ('FR', yfc, 1), ('RL', yrc, -1), ('RR', yrc, 1)):
        info['wheels'][k] = [round(sd * (outer[k] - tw / 2), 4), round(yc, 4), round(R, 4)]
    # door/bonnet/boot meshes: move each so its hinge is its origin (the game rotates the node)
    for o, hg in part_objs:
        h = Vector(hg['hinge']); o.data.transform(Matrix.Translation(-h))
    info['parts'] = parts
    # glass faces of the body face both ways (see out of the car too)
    targets = [(B, FACES), (W, 3000), (INT, 3000)] + [(o, 4000) for o, _ in part_objs]
else:
    bm.to_mesh(me); bm.free()
    targets = [(B, FACES)]
for obj, tgt in targets:
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    n = len(obj.data.polygons)
    if n > tgt:
        md = obj.modifiers.new('d', 'DECIMATE'); md.ratio = tgt / n; bpy.ops.object.modifier_apply(modifier='d')
    try: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(45))
    except Exception: bpy.ops.object.shade_smooth()
    # drop empty material slots so the game gets only the used ones
    used_idx = sorted(set(p.material_index for p in obj.data.polygons))
bb = [B.matrix_world @ Vector(c) for c in B.bound_box]
info['min'] = [round(min(p.x for p in bb), 3), round(min(p.y for p in bb), 3), 0.0]
info['max'] = [round(max(p.x for p in bb), 3), round(max(p.y for p in bb), 3), round(max(p.z for p in bb), 3)]
info['length'] = L; info['width'] = info['max'][0] - info['min'][0]; info['height'] = info['max'][2]
def export(obj, path):
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
if CAT == 'car':
    # one file for the body, its hinged parts and the cabin: they share ONE texture in the game (no copies per part)
    B.name = 'Body'; INT.name = 'Interior'
    for o, hg in part_objs:
        k = [kk for kk, vv in parts.items() if vv is hg][0]
        o.name = 'Part_' + k; hg['node'] = o.name; hg.pop('file', None)
    bpy.ops.object.select_all(action='DESELECT')
    for o in [B, INT] + [o for o, _ in part_objs]: o.select_set(True)
    bpy.context.view_layer.objects.active = B
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{NAME}_body.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
    export(W, f'{OUT}/{NAME}_wheel.glb'); export(sw, f'{OUT}/{NAME}_steer.glb')
    info['interior_node'] = 'Interior'
else:
    # props: forge frame expected by the city (front -Z): undo the turn
    B.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    export(B, f'{OUT}/{NAME}.glb')
json.dump(info, open(f'{OUT}/{NAME}.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/{NAME}_parts.blend')
print('PARTS OK', json.dumps({k: v for k, v in info.items() if k in ('parts', 'lights', 'material_faces')}))
