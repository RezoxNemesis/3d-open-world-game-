# OREZ Forge · clean-shell vehicle build (Blender, background)
#   blender -b --factory-startup -P forge_cleanshell.py -- <game dir> <name> <raw_placed.glb>
# The outside of the car is the generator's own surface, untouched: no material split, no recolouring, no
# reduction up close. Forge only cuts what has to move and fills what is hidden:
#   1 the generated wheels come out (the game's own wheels turn and steer)
#   2 the doors are cut along straight panel lines, windows included, and given an edge and an inside
#   3 the clutter inside the cabin goes; the cabin tub goes in (seats, dash, wheel are added by forge_assemble)
#   4 a light closed copy for distance (LOD)
# Layout numbers (skeleton, cabin, doors, wheels) come from the inside-out pass in <name>.json.
# Frame = the game json frame: x right, -y front, z up.
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index('--') + 1:]
GDIR, NAME, RAW = a[0], a[1], a[2]
info = json.load(open(f'{GDIR}/{NAME}.json'))
log = lambda *x: print('CS', *x, flush=True)
STAGES = os.environ.get('FORGE_STAGES') or os.path.join(os.path.dirname(os.path.abspath(GDIR)), 'stages')
os.makedirs(STAGES, exist_ok=True)


def stage(n, label, objs):
    path = os.path.join(STAGES, f'{n:02d}_{label.lower().replace(" ", "_")}.glb')
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
    print('STAGE', n, label, path, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=RAW)
ms = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms:
    o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True)
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')     # the placement node from install_raw is baked in
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o != body:
        bpy.data.objects.remove(o, do_unlink=True)
body.name = 'Body'
me = body.data
sk = info['skeleton']; cab = info['cabin']
R = float(info['radius']); WH = info['wheels']
floor, roof, belt = sk['floor'], sk['roof_inner'], sk['belt']
doors_y = sk['doors']

bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()

# ---- symmetry check (and repair): cars are mirror images left to right. Rays from both sides measure the skin; where
# one side is much deeper than the other the generator left a hole or a dent. A clearly lopsided car is repaired by
# mirroring its complete half; a little asymmetry (mirrors, a fuel flap, a badge) is left as it is.
from mathutils.bvhtree import BVHTree as _BS
_bs = _BS.FromBMesh(bm)
_V = np.array([v.co[:] for v in bm.verts])
_ys = np.arange(_V[:, 1].min() + 0.05, _V[:, 1].max() - 0.05, 0.04); _zs = np.arange(0.12, _V[:, 2].max() - 0.03, 0.04)
xr, xl = [], []
for y in _ys:
    for z in _zs:
        hr = _bs.ray_cast(Vector((3.0, y, z)), Vector((-1, 0, 0)), 6.0)
        hl = _bs.ray_cast(Vector((-3.0, y, z)), Vector((1, 0, 0)), 6.0)
        if hr[0] is not None and hl[0] is not None:
            xr.append(hr[0].x); xl.append(hl[0].x)
xr = np.array(xr); xl = np.array(xl)
sym = {'checked': int(len(xr))}
if len(xr) > 50:
    cx = float(np.median((xr + xl) / 2))
    d = (xr - cx) + (xl - cx)                     # 0 when the two sides mirror each other
    bad = np.abs(d) > 0.08
    frac = float(bad.mean()); sym['asymmetric'] = round(frac, 4); sym['centre_x'] = round(cx, 4)
    right_short = ((xr - cx) < -(xl - cx)) & bad          # right side shallower (missing) at the bad cells
    worse = None
    if bad.sum():
        share = right_short.sum() / bad.sum()
        worse = 'R' if share > 0.75 else ('L' if share < 0.25 else None)
    log('symmetry: %.1f%% of the side measurements disagree left/right' % (frac * 100), ('; the %s side is the incomplete one' % ('right' if worse == 'R' else 'left')) if worse else '')
    if frac > 0.05 and worse and os.environ.get('FORGE_SYMMETRY', 'repair') == 'repair':
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(cx, 0, 0), plane_no=(1, 0, 0),
                               clear_outer=(worse == 'R'), clear_inner=(worse == 'L'))
        bmesh.ops.translate(bm, vec=(-cx, 0, 0), verts=list(bm.verts))
        bmesh.ops.mirror(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), axis='X', merge_dist=0.0008)
        bmesh.ops.translate(bm, vec=(cx, 0, 0), verts=list(bm.verts))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.faces.ensure_lookup_table()
        sym['repaired'] = 'mirrored the %s half onto the %s' % ('left' if worse == 'R' else 'right', 'right' if worse == 'R' else 'left')
        log('symmetry repaired:', sym['repaired'])
info['symmetry'] = sym
def centres():
    return np.array([f.calc_center_median()[:] for f in bm.faces])

# ---- 1 the generated wheels out: tyre and rim inside each wheel's circle, on the outer side
C = centres()
gone = np.zeros(len(C), bool)
for k, p in WH.items():
    px, py, pz = p
    r2 = (C[:, 1] - py) ** 2 + (C[:, 2] - pz) ** 2
    gone |= (r2 < (R * 1.02) ** 2) & (C[:, 0] * np.sign(px) > abs(px) - 0.17)
bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(gone)[0]], context='FACES')
bm.faces.ensure_lookup_table()
log('generated wheels removed:', int(gone.sum()), 'faces')

# local half-width of the skin: max |x| in (y, z) bins (after the wheels are gone)
V = np.array([v.co[:] for v in bm.verts])
ymin, ymax = V[:, 1].min(), V[:, 1].max(); ztop = V[:, 2].max()
YB = np.arange(ymin, ymax + 0.1, 0.1); ZB = np.arange(0, ztop + 0.1, 0.1)
hwt = np.zeros((len(YB), len(ZB)))
iy = np.clip(((V[:, 1] - ymin) / 0.1).astype(int), 0, len(YB) - 1); iz = np.clip((V[:, 2] / 0.1).astype(int), 0, len(ZB) - 1)
np.maximum.at(hwt, (iy, iz), np.abs(V[:, 0]))
_p = np.pad(hwt, 1, mode='edge')
hwt = np.max([_p[1 + dy:_p.shape[0] - 1 + dy, 1:_p.shape[1] - 1] for dy in (-1, 0, 1)], axis=0)    # along the car only:
# widening across heights made the inset side glass and belt line fall outside the door (a ragged gap at the belt)
def hw(y, z):
    return hwt[np.clip(((np.asarray(y) - ymin) / 0.1).astype(int), 0, len(YB) - 1), np.clip((np.asarray(z) / 0.1).astype(int), 0, len(ZB) - 1)]

# ---- 2 straight panel lines: cut the skin along every door outline
door_top = roof - 0.01; door_bot = max(floor - 0.12, R * 0.7)
for yv in sorted(set(v for d_ in doors_y for v in d_)):
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5, plane_co=(0, yv, 0), plane_no=(0, 1, 0))
for zv in (door_bot, door_top):
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5, plane_co=(0, 0, zv), plane_no=(0, 0, 1))
bm.faces.ensure_lookup_table()
C = centres(); N = np.array([f.normal[:] for f in bm.faces])
# what can be seen from outside: rays leave each face; one that reaches open sky makes it part of the outside
# (windscreen and windows included). Everything else in the cabin is the generator's inside clutter.
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromBMesh(bm)
dirs = np.random.default_rng(3).normal(size=(20, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
dirs[:, 2] = np.abs(dirs[:, 2]) * 0.6 + dirs[:, 2] * 0.4          # mostly sideways and upward: the road hides nothing
dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
visible = np.zeros(len(C), bool)
for i in range(len(C)):
    o = Vector(C[i]); n = Vector(N[i])
    for d in dirs:
        dv = Vector(d)
        if abs(dv.dot(n)) < 0.05:
            continue
        if bvh.ray_cast(o + dv * 0.004, dv, 30.0)[0] is None:
            visible[i] = True; break
log('seen from outside:', int(visible.sum()), 'of', len(C), 'faces')

# ---- 3 the cabin: whatever can't be seen from outside goes (skin, glass, roof and floor pan stay)
y0c, y1c = cab['y0'], cab['y1']
inside = ~visible & (C[:, 1] > y0c - 0.25) & (C[:, 1] < y1c + 0.1) & (C[:, 2] > floor + 0.02) & (C[:, 2] < roof + 0.05)
bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(inside)[0]], context='FACES')
bm.faces.ensure_lookup_table()
log('cabin cleared:', int(inside.sum()), 'faces')
visible = visible[~inside]
C = centres(); N = np.array([f.normal[:] for f in bm.faces])
def side_skin():
    # the outside of the sides: the panel band, and above the belt the glass that leans in (tumblehome)
    band = np.where(C[:, 2] > belt - 0.05, 0.32, 0.15)
    return visible & (np.abs(C[:, 0]) > hw(C[:, 1], C[:, 2]) - band)
skin = side_skin()

trim = bpy.data.materials.new('ForgeDoorTrim'); trim.use_nodes = True
trim.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.13, 0.13, 0.14, 1)   # door card: dark grey, readable in shade
trim.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8

# ---- joints: real hinge hardware at every opening part, put in by Forge itself (no reference needs to show them).
# The fixed half (knuckle + mounting plate) stays on the body; the moving half (strap / gooseneck arm) is part of
# the panel, so the panel visibly turns on its hinge.
hmat = bpy.data.materials.new('ForgeHinge'); hmat.use_nodes = True
_hb = hmat.node_tree.nodes['Principled BSDF']
_hb.inputs['Base Color'].default_value = (0.16, 0.16, 0.17, 1); _hb.inputs['Metallic'].default_value = 0.85
_hb.inputs['Roughness'].default_value = 0.38
HB = bmesh.new()                                   # the fixed halves, one object on the body

def h_cyl(bmx, centre, axis, r, length, segs=12):
    """A knuckle: closed cylinder along axis 'x'|'y'|'z'."""
    g = bmesh.ops.create_cone(bmx, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=length)
    rot = {'x': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'z': Matrix.Identity(4)}[axis]
    bmesh.ops.transform(bmx, matrix=Matrix.Translation(Vector(centre)) @ rot, verts=g['verts'])
    return g

def h_bar(bmx, a, b, w, t):
    """A flat strap from point a to point b, w wide, t thick."""
    a = Vector(a); b = Vector(b); d = b - a; L = d.length
    if L < 1e-4:
        return
    g = bmesh.ops.create_cube(bmx, size=1.0)
    up = Vector((0, 0, 1)) if abs(d.normalized().z) < 0.9 else Vector((1, 0, 0))
    xa = d.normalized(); ya = up.cross(xa).normalized(); za = xa.cross(ya)
    M = Matrix(((xa.x * L, ya.x * w, za.x * t, 0), (xa.y * L, ya.y * w, za.y * t, 0), (xa.z * L, ya.z * w, za.z * t, 0), (0, 0, 0, 1)))
    bmesh.ops.transform(bmx, matrix=Matrix.Translation((a + b) / 2) @ M, verts=g['verts'])

def mesh_from(bmx, name, mats):
    m = bpy.data.meshes.new(name); bmx.to_mesh(m)
    for mt in mats: m.materials.append(mt)
    return m
parts = {}; door_objs = []
names = ['F', 'R'] if len(doors_y) > 1 else ['F']

# ---- doors, made new: a fine grid laid onto the car's own surface inside each door outline, its picture baked from
# the generator's skin. Cutting faces out of the generated surface left ragged triangles at every edge; a grid has
# straight, clean edges, a proper rim and an inside, and still looks exactly like the car (the colours are baked).
bm.to_mesh(me); me.update()                    # the body as it is now: the surface the doors are taken from
from mathutils.bvhtree import BVHTree as _B
bvh2 = _B.FromBMesh(bm)
STEP = 0.012                                   # 1.2 cm cells: edges that don't step
def door_grid(y0_, y1_, sd):
    ys = np.linspace(y0_ + 0.003, y1_ - 0.003, max(8, int((y1_ - y0_) / STEP) + 1))
    zs = np.linspace(door_bot + 0.003, door_top - 0.003, max(8, int((door_top - door_bot) / STEP) + 1))
    P = np.full((len(ys), len(zs), 3), np.nan)
    def cast(y, z, x0):
        o = Vector((x0, y, z)); d = Vector((-sd, 0, 0))
        for _ in range(4):                     # step past anything sticking out (a mirror) to the panel behind it
            hit = bvh2.ray_cast(o, d, 4.0)
            if hit[0] is None:
                return None, None
            yield_p, n = hit[0], hit[1]
            return yield_p, n
        return None, None
    first = np.full((len(ys), len(zs)), np.nan)
    for i, y in enumerate(ys):
        for j, z in enumerate(zs):
            p, n = cast(y, z, sd * 3.0)
            if p is None:
                continue
            if z > belt - 0.05 and abs(n.x) < 0.45:      # windscreen / roof edge leaning over the outline
                continue
            P[i, j] = p
    # a mirror (or anything else sticking out) is not the door panel: take the panel behind it
    ax = np.abs(P[:, :, 0])
    med = np.nanmedian(ax, axis=0)
    for i in range(len(ys)):
        for j in range(len(zs)):
            if not np.isnan(ax[i, j]) and ax[i, j] > med[j] + 0.06:
                o = Vector(P[i, j]) - Vector((sd * 0.004, 0, 0)); hit = None
                for _ in range(6):
                    hit = bvh2.ray_cast(o, Vector((-sd, 0, 0)), 1.0)
                    if hit[0] is None or abs(hit[0].x) <= med[j] + 0.06:
                        break
                    o = hit[0] - Vector((sd * 0.004, 0, 0))
                P[i, j] = hit[0] if hit and hit[0] is not None and abs(hit[0].x) > med[j] - 0.12 else np.nan
    band = np.where(zs > belt - 0.05, 0.32, 0.15)
    hwg = hw(np.repeat(ys[:, None], len(zs), 1), np.repeat(zs[None, :], len(ys), 0))
    P[np.abs(P[:, :, 0]) < hwg - band[None, :]] = np.nan
    # a smooth top edge (the window frame line), not a staircase of grid cells: each column's top follows a
    # smoothed line and its last point is laid exactly on it
    ok = ~np.isnan(P[:, :, 0])
    top = np.array([zs[np.nonzero(ok[i])[0].max()] if ok[i].any() else np.nan for i in range(len(ys))])
    good = ~np.isnan(top)
    if good.sum() > 5:
        t = np.interp(np.arange(len(ys)), np.nonzero(good)[0], top[good])
        k = 7; tp = np.pad(t, k // 2, mode='edge')
        t = np.array([np.median(tp[i:i + k]) for i in range(len(t))])
        t = np.convolve(np.pad(t, 3, mode='edge'), np.ones(7) / 7, mode='valid')
        for i in range(len(ys)):
            if not good[i]:
                continue
            js = np.nonzero(zs <= t[i])[0]
            if not len(js):
                P[i] = np.nan; continue
            jt = js.max()
            P[i, jt + 1:] = np.nan
            if jt + 1 < len(zs) and t[i] - zs[jt] > 0.003:      # one more point, exactly on the line
                hit = bvh2.ray_cast(Vector((sd * 3.0, ys[i], t[i])), Vector((-sd, 0, 0)), 4.0)
                if hit[0] is not None and abs(abs(hit[0].x) - abs(P[i, jt, 0] if not np.isnan(P[i, jt, 0]) else hit[0].x)) < 0.06:
                    P[i, jt + 1] = hit[0]
    return ys, zs, P, med

def slim(o):
    """A baked grid panel is mostly flat-ish 1.2 cm squares: merge the squares that lie in one plane (its edges and
    curves stay, the picture is in its texture), so four doors don't cost more than the whole body."""
    bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = o; o.select_set(True)
    n0 = len(o.data.polygons)
    md = o.modifiers.new('slim', 'DECIMATE'); md.decimate_type = 'DISSOLVE'; md.angle_limit = math.radians(1.2)
    md.use_dissolve_boundaries = False; md.delimit = {'UV'}
    bpy.ops.object.modifier_apply(modifier='slim')
    if len(o.data.polygons) > 3000:          # still dense (a curved panel): collapse to a third, the edges kept
        md = o.modifiers.new('slim2', 'DECIMATE'); md.ratio = max(0.3, 3000 / len(o.data.polygons))
        bpy.ops.object.modifier_apply(modifier='slim2')
    return n0, len(o.data.polygons)

def bake_door(do, key):
    """The door's picture, baked from the body's surface onto the grid's own UVs."""
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 1
    mat = bpy.data.materials.new('ForgeDoor_' + key); mat.use_nodes = True; nt = mat.node_tree
    bs = nt.nodes['Principled BSDF']
    imgs = {}
    for kind, res in (('DIFFUSE', 1024), ('ROUGHNESS', 256)):
        im = bpy.data.images.new(f'{NAME}_{key}_{kind.lower()}', res, res, alpha=False)
        if kind == 'ROUGHNESS': im.colorspace_settings.name = 'Non-Color'
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = im; imgs[kind] = (im, tn)
    do.data.materials.clear(); do.data.materials.append(mat)
    for kind, (im, tn) in imgs.items():
        nt.nodes.active = tn
        bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); do.select_set(True)
        bpy.context.view_layer.objects.active = do
        kw = dict(type=kind, use_selected_to_active=True, cage_extrusion=0.03, max_ray_distance=0.12, margin=6)
        if kind == 'DIFFUSE':
            kw['pass_filter'] = {'COLOR'}
        bpy.ops.object.bake(**kw)
        im.pack()
    nt.links.new(imgs['DIFFUSE'][1].outputs['Color'], bs.inputs['Base Color'])
    # through Separate Color, so the glTF exporter packs roughness and metallic into one texture as glTF wants
    sr = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(imgs['ROUGHNESS'][1].outputs['Color'], sr.inputs['Color'])
    nt.links.new(sr.outputs['Green'], bs.inputs['Roughness'])
    # metallic: Cycles has no metallic pass, so the body's metallic input is shown as light for one bake
    src = [m for m in me.materials if m and m.use_nodes]
    met_val = 0.0; linked = []
    for m in src:
        b2 = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b2 is None:
            continue
        mi = b2.inputs['Metallic']
        if mi.is_linked:
            linked.append((m, b2, mi.links[0].from_socket))
        else:
            met_val = max(met_val, float(mi.default_value))
    if linked:
        im = bpy.data.images.new(f'{NAME}_{key}_metallic', 256, 256, alpha=False); im.colorspace_settings.name = 'Non-Color'
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = im; nt.nodes.active = tn
        saved = []
        for m, b2, sock in linked:
            ntm = m.node_tree; out = next(n for n in ntm.nodes if n.type == 'OUTPUT_MATERIAL')
            em = ntm.nodes.new('ShaderNodeEmission'); ntm.links.new(sock, em.inputs['Color'])
            old_l = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else None
            ntm.links.new(em.outputs['Emission'], out.inputs['Surface']); saved.append((ntm, out, em, old_l))
        bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); do.select_set(True)
        bpy.context.view_layer.objects.active = do
        bpy.ops.object.bake(type='EMIT', use_selected_to_active=True, cage_extrusion=0.03, max_ray_distance=0.12, margin=6)
        im.pack()
        for ntm, out, em, old_l in saved:
            if old_l is not None: ntm.links.new(old_l, out.inputs['Surface'])
            ntm.nodes.remove(em)
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tn.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Blue'], bs.inputs['Metallic'])
    else:
        bs.inputs['Metallic'].default_value = met_val
    return mat

for di, (y0_, y1_) in enumerate(doors_y):
    for sd, side in ((-1, 'L'), (1, 'R')):
        key = 'door_' + names[di] + side
        ys, zs, P, med = door_grid(y0_, y1_, sd)
        ok = ~np.isnan(P[:, :, 0])
        if ok.sum() < 40:
            continue
        # the side window: the glass inside the door's upper frame (the frame itself stays on the door).
        # It becomes its own part that slides down into the door.
        coltop = np.array([np.nanmax(P[i, :, 2]) if ok[i].any() else -9 for i in range(len(ys))])
        def in_window(c):
            i, j = c
            return (P[i, j, 2] > belt + 0.03 and P[i, j, 2] < coltop[i] - 0.045 and ys[i] > y0_ + 0.05 and ys[i] < y1_ - 0.05)
        def grid_mesh(want_window):
            nb = bmesh.new(); uvs = nb.loops.layers.uv.new('UVMap'); vid = {}
            for i in range(len(ys)):
                for j in range(len(zs)):
                    if ok[i, j]: vid[i, j] = nb.verts.new(Vector(P[i, j]))
            for i in range(len(ys) - 1):
                for j in range(len(zs) - 1):
                    q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    if not all(ok[c] for c in q):
                        continue
                    if want_window is not None and all(in_window(c) for c in q) != want_window:
                        continue
                    pts = [P[c] for c in q]
                    if max(np.linalg.norm(pts[k] - pts[(k + 1) % 4]) for k in range(4)) > 0.09:
                        continue                                   # a jump (edge of a panel): no stretched quad
                    vs = [vid[c] for c in q]
                    if sd > 0: vs = vs[::-1]
                    try:
                        f = nb.faces.new(vs)
                    except ValueError:
                        continue
                    for lp, c in zip(f.loops, (q if sd <= 0 else q[::-1])):
                        lp[uvs].uv = ((P[c][1] - ys[0]) / (ys[-1] - ys[0]), (P[c][2] - zs[0]) / (zs[-1] - zs[0] + STEP))
            loose = [v for v in nb.verts if not v.link_faces]
            bmesh.ops.delete(nb, geom=loose, context='VERTS')
            return nb
        wb_ = grid_mesh(True)
        win_obj = None
        if len(wb_.faces) > 60:
            wm = bpy.data.meshes.new('win_' + key[5:]); wb_.to_mesh(wm)
            win_obj = bpy.data.objects.new('Part_win_' + key[5:], wm); bpy.context.scene.collection.objects.link(win_obj)
            for poly in wm.polygons: poly.use_smooth = True
            bake_door(win_obj, 'win_' + key[5:]); slim(win_obj)
            bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = win_obj; win_obj.select_set(True)
            so = win_obj.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.006; so.offset = -1.0
            bpy.ops.object.modifier_apply(modifier='t')
        wb_.free()
        nb = grid_mesh(False if win_obj is not None else None)     # no window found: the door keeps its glass
        dm = bpy.data.meshes.new(key); nb.to_mesh(dm); nb.free()
        do = bpy.data.objects.new('Part_' + key, dm); bpy.context.scene.collection.objects.link(do)
        for poly in dm.polygons: poly.use_smooth = True
        mat = bake_door(do, key)
        slim(do)
        dm.materials.append(trim)
        bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = do; do.select_set(True)
        so = do.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.04; so.offset = -1.0
        so.material_offset = 0; so.material_offset_rim = 1; so.use_rim = True     # inside of the window = the glass
        bpy.ops.object.modifier_apply(modifier='t')
        # the door card: a clean inner panel under the window, with an armrest
        xs = np.array([v.co.x * sd for v in dm.vertices if v.co.z < belt])
        xin = (float(np.percentile(xs, 4)) - 0.015) * sd if len(xs) else sd * 0.7
        pb = bmesh.new(); pb.from_mesh(dm)
        ya, yb2, za, zb2 = y0_ + 0.03, y1_ - 0.03, door_bot + 0.04, belt - 0.02
        ya, yb2, za, zb2 = y0_ + 0.01, y1_ - 0.01, door_bot + 0.01, belt + 0.02
        def two_sided(pts):                     # seen from the cabin and from outside when open: both windings
            for order in (pts, pts[::-1]):
                f2 = pb.faces.new([pb.verts.new(q) for q in order]); f2.material_index = 1
        two_sided(((xin, ya, za), (xin, yb2, za), (xin, yb2, zb2), (xin, ya, zb2)))
        za2 = za + 0.42 * (zb2 - za); xa = xin - sd * 0.06
        two_sided(((xin, ya + 0.1, za2), (xin, yb2 - 0.1, za2), (xa, yb2 - 0.1, za2), (xa, ya + 0.1, za2)))
        pb.to_mesh(dm); pb.free()
        hx = float(np.percentile([v.co.x * sd for v in dm.vertices], 95)) * sd
        hinge = [round(hx, 3), round(float(y0_), 3), round(float((door_bot + door_top) / 2), 3)]
        # door hinges: two knuckles on the front edge (the pivot line), straps reaching back into the door
        hxp = hinge[0]
        door_bm = bmesh.new(); door_bm.from_mesh(dm)
        for zh in (door_bot + 0.2, belt - 0.1):
            h_cyl(HB, (hxp, y0_, zh), 'z', 0.013, 0.075)                                   # knuckle (body)
            h_bar(HB, (hxp - sd * 0.004, y0_ - 0.005, zh), (hxp - sd * 0.06, y0_ - 0.03, zh), 0.06, 0.008)   # plate into the pillar
            g0 = len(door_bm.faces)
            h_bar(door_bm, (hxp, y0_ + 0.005, zh), (hxp - sd * 0.05, y0_ + 0.07, zh), 0.05, 0.008)          # strap (door)
            door_bm.faces.ensure_lookup_table()
            for f in door_bm.faces[g0:]: f.material_index = 2
        dm.materials.append(hmat)
        door_bm.to_mesh(dm); door_bm.free()
        dm.transform(Matrix.Translation(-Vector(hinge)))
        parts[key] = {'hinge': hinge, 'axis': [0, 0, 1], 'open_deg': 62 if sd < 0 else -62, 'node': 'Part_' + key}
        door_objs.append(do)
        if win_obj is not None:
            wz = [v.co.z for v in win_obj.data.vertices]
            drop = round(float(max(wz) - min(wz)) * 0.92, 3)
            win_obj.data.transform(Matrix.Translation(-Vector(hinge)))      # in the door's own frame: it moves with the door
            wk = 'win_' + key[5:]
            parts[wk] = {'hinge': [0.0, 0.0, 0.0], 'parent': key, 'slide': [0.0, 0.0, -drop], 'node': 'Part_' + wk}
            door_objs.append(win_obj)
            log(wk, len(win_obj.data.polygons), 'faces, slides down', drop, 'm into the door')
        # the body loses what the door now is (the mirror, sticking out past the panel, stays on the body)
        zr = np.clip(np.searchsorted(zs, C[:, 2]), 0, len(zs) - 1)
        facing = (C[:, 2] < belt) | (np.abs(N[:, 0]) > 0.45)
        sel = skin & facing & (C[:, 0] * sd > 0) & (C[:, 1] > y0_) & (C[:, 1] < y1_) & (C[:, 2] > door_bot) & \
              (C[:, 2] < door_top) & (np.abs(C[:, 0]) <= np.nan_to_num(med[zr], nan=9.0) + 0.06)
        idx = np.nonzero(sel)[0]
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context='FACES'); bm.faces.ensure_lookup_table()
        visible = np.delete(visible, idx)
        C = centres(); N = np.array([f.normal[:] for f in bm.faces]); skin = side_skin()
        log(key, len(dm.polygons), 'faces (grid), body lost', len(idx), 'faces, hinge', hinge)

# ---- bonnet and boot lid: found on the car by Forge's own rules (no reference has to show them):
# along the centre line the bonnet is the near-level top from the nose back to the windscreen's base; the boot lid
# is the near-level top from the tail forward to the rear window. Each is made like the doors (a clean grid on the
# car's surface, its picture baked), gets two gooseneck hinges at its windscreen-side edge, and opens upward.
def centre_profile(y_from, y_to):
    ys_ = np.arange(y_from, y_to, 0.01 if y_to > y_from else -0.01)
    out = []
    for y in ys_:
        hit = bvh2.ray_cast(Vector((0, y, 3.0)), Vector((0, 0, -1)), 4.0)
        out.append((y, hit[0].z, abs(hit[1].z)) if hit[0] is not None else (y, np.nan, 0.0))
    return np.array(out)

def lid_grid(ya, yb, inset):
    ys_ = np.arange(min(ya, yb) + 0.004, max(ya, yb) - 0.004, STEP)
    xmax = float(np.max(hwt)) + 0.05
    xs_ = np.arange(-xmax, xmax + 1e-6, STEP)
    P = np.full((len(ys_), len(xs_), 3), np.nan)
    for i, y in enumerate(ys_):
        for j, x in enumerate(xs_):
            hit = bvh2.ray_cast(Vector((x, y, 3.0)), Vector((0, 0, -1)), 4.0)
            if hit[0] is None or abs(hit[1].z) < 0.45:
                continue
            if abs(x) > float(hw(y, hit[0].z)) - inset:
                continue
            P[i, j] = hit[0]
    # one clean panel: per row keep the run through the centre line, then smooth its two side edges
    ok = ~np.isnan(P[:, :, 0]); c0 = len(xs_) // 2
    lo = np.full(len(ys_), np.nan); hi = np.full(len(ys_), np.nan)
    for i in range(len(ys_)):
        if not ok[i, c0]:
            continue
        a = c0
        while a > 0 and ok[i, a - 1]: a -= 1
        b = c0
        while b < len(xs_) - 1 and ok[i, b + 1]: b += 1
        lo[i], hi[i] = xs_[a], xs_[b]
    g = ~np.isnan(lo)
    if g.sum() < 6:
        return ys_, xs_, None
    def smooth(v):
        v = np.interp(np.arange(len(v)), np.nonzero(g)[0], v[g]); k = 9; vp = np.pad(v, k // 2, mode='edge')
        v = np.array([np.median(vp[i:i + k]) for i in range(len(v))])
        return np.convolve(np.pad(v, 4, mode='edge'), np.ones(9) / 9, mode='valid')
    hi_s = np.minimum(smooth(hi), -smooth(lo)) ; hi_s = np.maximum(hi_s, 0)     # symmetric about the centre line
    # a panel's sides are straight shut lines: fit one line x = a + b*y to the half-width (both sides mirror it)
    b_, a_ = np.polyfit(ys_[g], hi_s[g], 1)
    line = a_ + b_ * ys_ - 0.004
    for i in range(len(ys_)):
        if not g[i]:
            P[i] = np.nan; continue
        P[i, np.abs(xs_) > line[i]] = np.nan
        # the side edges exactly on the shut line (not a 1.2 cm staircase): one more point per side, on the line
        okr = np.nonzero(~np.isnan(P[i, :, 0]))[0]
        if not len(okr):
            continue
        for jj, xe in ((okr.max() + 1, line[i]), (okr.min() - 1, -line[i])):
            if 0 <= jj < len(xs_) and abs(xe - xs_[okr.max() if xe > 0 else okr.min()]) > 0.002:
                hit = bvh2.ray_cast(Vector((xe, ys_[i], 3.0)), Vector((0, 0, -1)), 4.0)
                if hit[0] is not None:
                    P[i, jj] = hit[0]
    lid_grid.line = (float(a_), float(b_))
    return ys_, xs_, P

def build_lid(key, ys_, xs_, P):
    ok = ~np.isnan(P[:, :, 0])
    nb = bmesh.new(); uvs = nb.loops.layers.uv.new('UVMap'); vid = {}
    for i in range(len(ys_)):
        for j in range(len(xs_)):
            if ok[i, j]: vid[i, j] = nb.verts.new(Vector(P[i, j]))
    for i in range(len(ys_) - 1):
        for j in range(len(xs_) - 1):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if not all(ok[c] for c in q):
                continue
            if max(np.linalg.norm(P[q[k]] - P[q[(k + 1) % 4]]) for k in range(4)) > 0.06:
                continue
            q = q[::-1]                                   # face up
            try:
                f = nb.faces.new([vid[c] for c in q])
            except ValueError:
                continue
            for lp, c in zip(f.loops, q):
                lp[uvs].uv = ((P[c][0] - xs_[0]) / (xs_[-1] - xs_[0]), (P[c][1] - ys_[0]) / (ys_[-1] - ys_[0]))
    bmesh.ops.delete(nb, geom=[v for v in nb.verts if not v.link_faces], context='VERTS')
    dm = bpy.data.meshes.new(key); nb.to_mesh(dm); nb.free()
    do = bpy.data.objects.new('Part_' + key, dm); bpy.context.scene.collection.objects.link(do)
    for poly in dm.polygons: poly.use_smooth = True
    bake_door(do, key); slim(do)
    dm.materials.append(trim)
    bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = do; do.select_set(True)
    so = do.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.03; so.offset = -1.0
    so.material_offset = 0; so.material_offset_rim = 1; so.use_rim = True
    bpy.ops.object.modifier_apply(modifier='t')
    return do, dm

def lid_cut(P, ya, yb):
    """The body is cut along the lid's straight shut lines (two sides, front, back), then loses its own surface
    inside them: the opening has clean edges, like a real panel gap."""
    global C, N, visible, skin
    from mathutils.kdtree import KDTree
    a_, b_ = lid_grid.line
    oldC = C.copy()
    planes = [((0, ya, 0), (0, 1, 0)), ((0, yb, 0), (0, 1, 0))]
    for sx in (-1, 1):
        planes.append(((sx * a_, 0, 0), (1, -sx * b_, 0)))
    for co, no in planes:
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5, plane_co=co, plane_no=no)
    bm.faces.ensure_lookup_table()
    # the cuts split faces: each new piece keeps its parent's visibility (by position)
    kd0 = KDTree(len(oldC)); [kd0.insert(Vector(c), i) for i, c in enumerate(oldC)]; kd0.balance()
    C = centres(); N = np.array([f.normal[:] for f in bm.faces])
    visible = np.array([visible[kd0.find(Vector(c))[1]] for c in C])
    pts = P[~np.isnan(P[:, :, 0])]
    kd = KDTree(len(pts)); [kd.insert(Vector(p), i) for i, p in enumerate(pts)]; kd.balance()
    lo_, hi_ = min(ya, yb), max(ya, yb)
    idx = [i for i in range(len(C)) if lo_ < C[i, 1] < hi_ and abs(C[i, 0]) < a_ + b_ * C[i, 1] and abs(N[i, 2]) > 0.25
           and kd.find(Vector(C[i]))[2] < 0.035]
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context='FACES'); bm.faces.ensure_lookup_table()
    visible = np.delete(visible, idx)
    C = centres(); N = np.array([f.normal[:] for f in bm.faces]); skin = side_skin()
    return len(idx)

def clear_under(ya, yb, xw, z0, z1):
    """What the generator left under a lid (hidden) goes, so the bay can be fitted."""
    global C, N, visible, skin
    lo_, hi_ = min(ya, yb), max(ya, yb)
    idx = np.nonzero(~visible & (C[:, 1] > lo_) & (C[:, 1] < hi_) & (np.abs(C[:, 0]) < xw) & (C[:, 2] > z0) & (C[:, 2] < z1))[0]
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context='FACES'); bm.faces.ensure_lookup_table()
    visible = np.delete(visible, idx)
    C = centres(); N = np.array([f.normal[:] for f in bm.faces]); skin = side_skin()
    return len(idx)

BAY = bmesh.new()                       # engine bay and boot tub fittings (fixed, on the body)
bay_mats = {}
def bmat(name, rgba, metal=0.0, rough=0.6):
    if name not in bay_mats:
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = rgba; b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
        bay_mats[name] = (len(bay_mats), m)
    return bay_mats[name][0]
def box(c, s, mi):
    g = bmesh.ops.create_cube(BAY, size=1.0)
    bmesh.ops.transform(BAY, matrix=Matrix.Translation(Vector(c)) @ Matrix.Diagonal((s[0], s[1], s[2], 1)), verts=g['verts'])
    for f in {f for v in g['verts'] for f in v.link_faces}: f.material_index = mi

def cyl(c, axis, r, L, mi, segs=14):
    g = h_cyl(BAY, c, axis, r, L, segs)
    for f in {f for v in g['verts'] for f in v.link_faces}: f.material_index = mi

def engine_bay(y_bf, y_br, halfw, ztop):
    """A front-engined car's bay, laid out by rule to the bay's measured size: firewall, radiator and fan, engine
    block with head and cam cover, coil packs, oil cap, intake plenum and runners, air box and intake pipe,
    battery with terminals, coolant and washer tanks, strut towers."""
    L_ = y_br - y_bf; W_ = halfw * 2; yc = (y_bf + y_br) / 2
    zb = R * 1.05; hmax = max(0.25, ztop - zb - 0.07)               # everything stays under the closed bonnet
    m_bay = bmat('ForgeBay', (0.045, 0.045, 0.05, 1), 0.2, 0.7)
    m_alu = bmat('ForgeEngine', (0.42, 0.42, 0.44, 1), 0.85, 0.35)
    m_blk = bmat('ForgePlasticBlack', (0.025, 0.025, 0.028, 1), 0.0, 0.55)
    m_gry = bmat('ForgePlasticGrey', (0.12, 0.12, 0.13, 1), 0.0, 0.6)
    m_yel = bmat('ForgeCapYellow', (0.85, 0.62, 0.05, 1), 0.0, 0.4)
    m_red = bmat('ForgeTermRed', (0.6, 0.03, 0.03, 1), 0.0, 0.4)
    m_wht = bmat('ForgeTank', (0.75, 0.74, 0.68, 1), 0.0, 0.35)
    m_blu = bmat('ForgeCapBlue', (0.05, 0.2, 0.6, 1), 0.0, 0.4)
    m_rad = bmat('ForgeRadiator', (0.07, 0.07, 0.08, 1), 0.6, 0.55)
    box((0, yc, zb), (W_ * 0.95, L_, 0.02), m_bay)                                         # bay floor
    box((0, y_br - 0.02, zb + hmax * 0.5), (W_ * 0.95, 0.03, hmax), m_bay)                  # firewall
    box((0, y_bf + 0.07, zb + hmax * 0.45), (W_ * 0.8, 0.04, hmax * 0.85), m_rad)            # radiator
    cyl((0, y_bf + 0.12, zb + hmax * 0.45), 'y', hmax * 0.36, 0.05, m_blk, 24)               # fan shroud
    # engine (transverse): block, head, cam cover, coil packs, oil cap
    ex = W_ * 0.5; ey = L_ * 0.38; ey0 = yc + L_ * 0.04
    box((0, ey0, zb + hmax * 0.32), (ex, ey, hmax * 0.6), m_alu)
    box((0, ey0, zb + hmax * 0.68), (ex * 0.92, ey * 0.7, hmax * 0.14), m_alu)
    box((0, ey0, zb + hmax * 0.81), (ex * 0.86, ey * 0.55, hmax * 0.1), m_blk)
    for k in range(4):
        cx = -ex * 0.33 + k * ex * 0.22
        box((cx, ey0, zb + hmax * 0.89), (0.045, 0.06, 0.05), m_gry)
    cyl((ex * 0.36, ey0 - ey * 0.18, zb + hmax * 0.88), 'z', 0.022, 0.03, m_yel)
    # intake plenum along the front of the engine, runners into the head
    cyl((0, ey0 - ey * 0.62, zb + hmax * 0.62), 'x', 0.045, ex * 0.8, m_gry)
    for k in range(4):
        cx = -ex * 0.33 + k * ex * 0.22
        h_bar(BAY, (cx, ey0 - ey * 0.6, zb + hmax * 0.62), (cx, ey0 - ey * 0.38, zb + hmax * 0.7), 0.035, 0.03)
    # air box (front left), pipe to the plenum
    ab = (-W_ * 0.3, y_bf + L_ * 0.25, zb + hmax * 0.6)
    box(ab, (0.26, 0.2, 0.14), m_blk)
    h_bar(BAY, (ab[0] + 0.1, ab[1] + 0.06, ab[2]), (-ex * 0.42, ey0 - ey * 0.62, zb + hmax * 0.62), 0.07, 0.06)
    # battery (front right) with terminals
    bp = (W_ * 0.3, y_bf + L_ * 0.3, zb + 0.11)
    box(bp, (0.24, 0.17, 0.19), m_blk)
    cyl((bp[0] - 0.07, bp[1], bp[2] + 0.105), 'z', 0.012, 0.02, m_red)
    cyl((bp[0] + 0.07, bp[1], bp[2] + 0.105), 'z', 0.012, 0.02, m_blk)
    # coolant (left rear) and washer (right rear) tanks with caps
    box((-W_ * 0.34, y_br - 0.2, zb + hmax * 0.55), (0.13, 0.12, 0.14), m_wht)
    cyl((-W_ * 0.34, y_br - 0.2, zb + hmax * 0.55 + 0.08), 'z', 0.025, 0.02, m_blk)
    box((W_ * 0.36, y_br - 0.24, zb + hmax * 0.45), (0.11, 0.1, 0.14), m_wht)
    cyl((W_ * 0.36, y_br - 0.24, zb + hmax * 0.45 + 0.08), 'z', 0.02, 0.02, m_blu)
    # strut towers and caps
    for sx in (-1, 1):
        cyl((sx * W_ * 0.42, y_br - 0.12, zb + hmax * 0.5), 'z', 0.07, hmax, m_bay, 18)
        cyl((sx * W_ * 0.42, y_br - 0.12, zb + hmax + 0.005), 'z', 0.035, 0.015, m_alu)

wb = float(sk.get('windscreen_base', belt))
def slope_along(pr_, k=4):
    """Rise per metre along the walk (sample i to i+k), the walk being 1 cm steps."""
    z = pr_[:, 1].copy(); n = len(z); out = np.full(n, np.nan)
    for i in range(n - k):
        if not (np.isnan(z[i]) or np.isnan(z[i + k])):
            out[i] = (z[i + k] - z[i]) / (0.01 * k)
    return out
# -- bonnet: walking back from the nose: the front edge is where the steep nose turns into a near-level top; the
# rear edge is where the top dips (wiper cowl) or turns steep again (windscreen)
pf = centre_profile(ymin + 0.02, y0c + 0.6)      # past the cabin box: the cowl can sit inside it
bon = None
if len(pf):
    ok_ = ~np.isnan(pf[:, 1]); sl = slope_along(pf)
    lvl = lambda a, i, lim: ok_[i] and (np.abs(np.nan_to_num(a[i:i + 10], nan=9.0)) < lim).all()   # level for 10 cm
    front_i = next((i for i in range(len(pf)) if pf[i, 2] > 0.6 and lvl(sl, i, 0.4)), None)
    rear_i = None
    if front_i is not None:
        top_ = pf[front_i, 1]
        for i in range(front_i + 5, len(pf)):
            if not ok_[i]: continue
            top_ = max(top_, pf[i, 1])
            if pf[i, 1] < top_ - 0.02 or (not np.isnan(sl[i]) and sl[i] > 0.45):
                rear_i = i; break
    log('bonnet search: front', None if front_i is None else round(float(pf[front_i, 0]), 2),
        'rear', None if rear_i is None else round(float(pf[rear_i, 0]), 2))
    if front_i is not None and rear_i is not None and pf[rear_i, 0] - pf[front_i, 0] > 0.4:
        y_bf, y_br = float(pf[front_i, 0]) + 0.01, float(pf[rear_i, 0]) - 0.03
        ys_, xs_, P = lid_grid(y_bf, y_br, 0.12)
        if P is not None and (~np.isnan(P[:, :, 0])).sum() > 200:
            do, dm = build_lid('bonnet', ys_, xs_, P)
            # pivot: the rear (windscreen) edge, on the panel's top surface
            rear_pts = P[-3:][~np.isnan(P[-3:, :, 0])]
            zr_ = float(np.nanmax(rear_pts[:, 2])) if len(rear_pts) else wb
            halfw = float(np.nanmax(np.abs(P[:, :, 0])))
            hinge = [0.0, round(y_br, 3), round(zr_, 3)]
            lb = bmesh.new(); lb.from_mesh(dm)
            for sx in (-1, 1):
                xh = sx * halfw * 0.78
                h_cyl(HB, (xh, y_br + 0.01, zr_ - 0.025), 'x', 0.012, 0.05)                        # knuckle (body)
                h_bar(HB, (xh, y_br + 0.01, zr_ - 0.025), (xh, y_br + 0.03, zr_ - 0.09), 0.04, 0.008)  # bracket down the cowl
                g0 = len(lb.faces)
                # gooseneck arm: down from the knuckle, then forward under the bonnet skin
                h_bar(lb, (xh, y_br + 0.01, zr_ - 0.025), (xh, y_br - 0.03, zr_ - 0.085), 0.03, 0.01)
                h_bar(lb, (xh, y_br - 0.03, zr_ - 0.085), (xh, y_br - 0.17, zr_ - 0.045), 0.03, 0.01)
                lb.faces.ensure_lookup_table()
                for f in lb.faces[g0:]: f.material_index = 2
            dm.materials.append(hmat); lb.to_mesh(dm); lb.free()
            dm.transform(Matrix.Translation(-Vector(hinge)))
            # the bonnet's front lifts: about +x, a negative angle raises -y (json frame)
            parts['bonnet'] = {'hinge': hinge, 'axis': [1, 0, 0], 'open_deg': -52, 'node': 'Part_bonnet'}
            door_objs.append(do)
            lost = lid_cut(P, y_bf, y_br)
            gone_ = clear_under(y_bf, y_br, halfw, R * 0.6, zr_ - 0.03)
            engine_bay(y_bf, y_br, halfw, zr_)
            log('bonnet', len(dm.polygons), 'faces, y', round(y_bf, 2), '..', round(y_br, 2), 'hinge', hinge,
                '; body lost', lost, '; under-bonnet clutter', gone_)
            bon = True
if not bon:
    log('bonnet: not found on this vehicle (no near-level top in front of the windscreen)')

# -- boot lid: walking forward from the tail: the rear lip is where the steep tail turns near-level; the front edge
# is where it starts climbing into the rear window
pr = centre_profile(ymax - 0.02, y1c - 0.6)
bt = None
if len(pr):
    ok_ = ~np.isnan(pr[:, 1]); sl = slope_along(pr)
    lvl = lambda a, i, lim: ok_[i] and (np.abs(np.nan_to_num(a[i:i + 8], nan=9.0)) < lim).all()
    rear_i = next((i for i in range(len(pr)) if pr[i, 2] > 0.6 and pr[i, 1] > belt - 0.3 and lvl(sl, i, 0.4)), None)
    front_i = None
    if rear_i is not None:
        for i in range(rear_i + 12, len(pr)):
            if ok_[i] and not np.isnan(sl[i]) and sl[i] > 0.33 and (np.nan_to_num(sl[i:i + 6]) > 0.3).all():
                front_i = i; break
    log('boot search: rear', None if rear_i is None else round(float(pr[rear_i, 0]), 2),
        'front', None if front_i is None else round(float(pr[front_i, 0]), 2))
    if rear_i is not None and front_i is not None and pr[rear_i, 0] - pr[front_i, 0] > 0.2:
        y_tr, y_tf = float(pr[rear_i, 0]) - 0.01, float(pr[front_i, 0]) + 0.02
        ys_, xs_, P = lid_grid(y_tf, y_tr, 0.1)
        if P is not None and (~np.isnan(P[:, :, 0])).sum() > 150:
            do, dm = build_lid('boot', ys_, xs_, P)
            fr_pts = P[:3][~np.isnan(P[:3, :, 0])]
            zf_ = float(np.nanmax(fr_pts[:, 2])) if len(fr_pts) else belt
            halfw = float(np.nanmax(np.abs(P[:, :, 0])))
            hinge = [0.0, round(y_tf, 3), round(zf_, 3)]
            lb = bmesh.new(); lb.from_mesh(dm)
            for sx in (-1, 1):
                xh = sx * halfw * 0.72
                h_cyl(HB, (xh, y_tf - 0.01, zf_ - 0.03), 'x', 0.012, 0.05)
                h_bar(HB, (xh, y_tf - 0.01, zf_ - 0.03), (xh, y_tf - 0.03, zf_ - 0.1), 0.04, 0.008)
                g0 = len(lb.faces)
                h_bar(lb, (xh, y_tf - 0.01, zf_ - 0.03), (xh, y_tf + 0.05, zf_ - 0.12), 0.03, 0.01)       # gooseneck
                h_bar(lb, (xh, y_tf + 0.05, zf_ - 0.12), (xh, y_tf + 0.2, zf_ - 0.04), 0.03, 0.01)
                lb.faces.ensure_lookup_table()
                for f in lb.faces[g0:]: f.material_index = 2
            dm.materials.append(hmat); lb.to_mesh(dm); lb.free()
            dm.transform(Matrix.Translation(-Vector(hinge)))
            # the lid's tail lifts: about +x, a positive angle raises +y (json frame)
            parts['boot'] = {'hinge': hinge, 'axis': [1, 0, 0], 'open_deg': 62, 'node': 'Part_boot'}
            door_objs.append(do)
            lost = lid_cut(P, y_tf, y_tr)
            zfl = max(floor, R * 1.2)
            gone_ = clear_under(y_tf, y_tr, halfw, zfl - 0.05, zf_ - 0.03)
            L_ = y_tr - y_tf; yc = (y_tf + y_tr) / 2
            box((0, yc, zfl), (halfw * 1.9, L_, 0.02), bmat('ForgeBootCarpet', (0.07, 0.07, 0.075, 1), 0.0, 0.95))
            box((0, y_tf + 0.01, (zfl + zf_) / 2 - 0.03), (halfw * 1.9, 0.02, zf_ - zfl - 0.06), bmat('ForgeBootCarpet', (0, 0, 0, 1)))
            log('boot', len(dm.polygons), 'faces, y', round(y_tf, 2), '..', round(y_tr, 2), 'hinge', hinge,
                '; body lost', lost, '; under-lid clutter', gone_)
            bt = True
if not bt:
    log('boot lid: not found on this vehicle (hatchback, van or truck: no near-level tail top)')

# ---- lamps as their own glowing parts: the generator paints headlights and tail lights into the skin; Forge finds them
# by colour where lamps sit (white/clear at the front corners, red at the rear corners, amber for indicators) and lays
# a lens over each, named ForgeLight_* so the game switches them on (dipped beam, brake, indicators).
def body_texture():
    for m in me.materials:
        if not (m and m.use_nodes):
            continue
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b is None or not b.inputs['Base Color'].is_linked:
            continue
        n = b.inputs['Base Color'].links[0].from_node
        while n is not None and n.type != 'TEX_IMAGE':
            ins = [i for i in n.inputs if i.is_linked]
            n = ins[0].links[0].from_node if ins else None
        if n is not None and n.image is not None:
            im = n.image; w, h = im.size
            px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
            return px.reshape(h, w, 4)
    return None

lights_found = {}
TX = body_texture()
uvl_b = bm.loops.layers.uv.active
if TX is not None and uvl_b is not None:
    th_, tw_ = TX.shape[:2]
    C = centres(); N = np.array([f.normal[:] for f in bm.faces])
    hwmax = float(np.max(hwt))
    def face_rgb(i):
        f = bm.faces[i]
        u = np.mean([l[uvl_b].uv[0] for l in f.loops]); v = np.mean([l[uvl_b].uv[1] for l in f.loops])
        return TX[int(np.clip(v, 0, 0.9999) * th_), int(np.clip(u, 0, 0.9999) * tw_), :3]
    groups = {'Head': [], 'Brake': [], 'IndL': [], 'IndR': []}
    zlo, zhi = R * 1.1, belt + 0.12
    front = np.nonzero((C[:, 1] < ymin + 0.5) & (N[:, 1] < -0.2) & (C[:, 2] > zlo) & (C[:, 2] < zhi) & (np.abs(C[:, 0]) > 0.3 * hwmax))[0]
    rear = np.nonzero((C[:, 1] > ymax - 0.5) & (N[:, 1] > 0.2) & (C[:, 2] > zlo) & (C[:, 2] < zhi) & (np.abs(C[:, 0]) > 0.3 * hwmax))[0]
    cand = {'Head': [], 'Brake': [], 'Amber': []}
    for i in front:
        r, g, b = face_rgb(i); lum = (r + g + b) / 3; sat = (max(r, g, b) - min(r, g, b)) / (max(r, g, b) + 1e-4)
        if lum > 0.5 and sat < 0.25: cand['Head'].append(i)
        elif r > 0.5 and 0.25 * r < g < 0.75 * r and b < 0.35 * r: cand['Amber'].append(i)
    for i in rear:
        r, g, b = face_rgb(i)
        if r > 0.28 and r > 1.7 * g and r > 1.7 * b: cand['Brake'].append(i)
        elif r > 0.5 and 0.25 * r < g < 0.75 * r and b < 0.35 * r: cand['Amber'].append(i)
    def per_side(idx, radius):
        """One lamp per side: the cluster around the outermost candidate (lamps sit at the corners)."""
        out = []
        for sd in (-1, 1):
            ii = [i for i in idx if C[i, 0] * sd > 0]
            if len(ii) < 6:
                continue
            seed = max(ii, key=lambda i: abs(C[i, 0]) + 0.3 * C[i, 2])
            out += [i for i in ii if np.linalg.norm(C[i] - C[seed]) < radius]
        return out
    groups['Head'] = per_side(cand['Head'], 0.3)
    groups['Brake'] = per_side(cand['Brake'], 0.35)
    amb = per_side(cand['Amber'], 0.15)
    groups['IndL'] = [i for i in amb if C[i, 0] < 0]; groups['IndR'] = [i for i in amb if C[i, 0] > 0]
    lens = {'Head': ((0.95, 0.95, 0.92, 1), 0.04), 'Brake': ((0.55, 0.02, 0.02, 1), 0.08),
            'IndL': ((0.95, 0.5, 0.05, 1), 0.08), 'IndR': ((0.95, 0.5, 0.05, 1), 0.08)}
    LB = bmesh.new(); lmats = []
    for kind, idx in groups.items():
        if not idx:
            continue
        m = bpy.data.materials.new('ForgeLight_' + kind); m.use_nodes = True
        bb = m.node_tree.nodes['Principled BSDF']; bb.inputs['Base Color'].default_value = lens[kind][0]
        bb.inputs['Roughness'].default_value = lens[kind][1]
        mi = len(lmats); lmats.append(m)
        for i in idx:
            f = bm.faces[i]; nrm = f.normal
            vs = [LB.verts.new(v.co + nrm * 0.0015) for v in f.verts]
            try:
                nf = LB.faces.new(vs); nf.material_index = mi
            except ValueError:
                pass
        cs_ = C[idx]
        lights_found[kind.lower()] = [[round(float(c[0]), 3), round(float(c[1]), 3), round(float(c[2]), 3)]
                                      for c in (cs_[cs_[:, 0] < 0].mean(0) if (cs_[:, 0] < 0).any() else None,
                                                cs_[cs_[:, 0] > 0].mean(0) if (cs_[:, 0] > 0).any() else None) if c is not None]
    if lmats:
        LM = bpy.data.meshes.new('Lights'); LB.to_mesh(LM)
        for m in lmats: LM.materials.append(m)
        LO = bpy.data.objects.new('Lights', LM); bpy.context.scene.collection.objects.link(LO)
    LB.free()
    log('lamps:', ', '.join(f'{k} {len(v)} faces' for k, v in groups.items() if v) or 'none found by colour')
else:
    log('lamps: no body texture to read')
bm.to_mesh(me); bm.free(); me.update()

# ---- cabin tub: floor, front wall, back wall (the doors open onto it)
cm = bpy.data.materials.new('ForgeCabin'); cm.use_nodes = True
cm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.09, 0.1, 1)
cm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.85
tub = bmesh.new()
def quad(p):
    tub.faces.new([tub.verts.new(q) for q in p])
def inner(y, z):
    return max(0.2, float(hw(y, z)) - 0.1)
xf = inner(y0c, floor + 0.1); xr = inner(y1c, floor + 0.1); xb = inner(y0c, belt - 0.05); xb2 = inner(y1c, belt - 0.05)
quad([(-xf, y0c, floor), (xf, y0c, floor), (xr, y1c, floor), (-xr, y1c, floor)])
quad([(-xf, y0c, floor), (-xb, y0c, belt), (xb, y0c, belt), (xf, y0c, floor)])
quad([(-xr, y1c, floor), (xr, y1c, floor), (xb2, y1c, belt), (-xb2, y1c, belt)])
tm = bpy.data.meshes.new('Interior'); tub.to_mesh(tm); tub.free(); tm.materials.append(cm)
T = bpy.data.objects.new('Interior', tm); bpy.context.scene.collection.objects.link(T)
bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = T; T.select_set(True)
so = T.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.02; bpy.ops.object.modifier_apply(modifier='t')

# ---- the fixed halves of the hinges, and the bay fittings, as objects on the body
HM = mesh_from(HB, 'Hinges', [hmat]); HB.free()
HO = bpy.data.objects.new('Hinges', HM); bpy.context.scene.collection.objects.link(HO)
extra = [HO]
if bpy.data.objects.get('Lights'):
    extra.append(bpy.data.objects['Lights'])
if lights_found:
    info['lights'] = {k: v for k, v in lights_found.items()}
if len(BAY.verts):
    mats_ = [m for _, m in sorted(bay_mats.values(), key=lambda t: t[0])]
    BM_ = mesh_from(BAY, 'Bay', mats_); BO = bpy.data.objects.new('Bay', BM_); bpy.context.scene.collection.objects.link(BO)
    extra.append(BO)
BAY.free()

# ---- 4 the far copy: the closed car (body + doors), light
bpy.ops.object.select_all(action='DESELECT')
for o in [body] + door_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.duplicate()
dup = list(bpy.context.selected_objects)
for o in dup:
    nm = o.name.split('.')[0][5:] if o.name.startswith('Part_') else None
    if nm and nm in parts:
        hp = parts[parts[nm]['parent']]['hinge'] if parts[nm].get('parent') else parts[nm]['hinge']
        o.data.transform(Matrix.Translation(Vector(hp)))
bpy.context.view_layer.objects.active = dup[0]; bpy.ops.object.join(); far = bpy.context.view_layer.objects.active
far.name = 'BodyFar'
n_ = len(far.data.polygons)
if n_ > 20000:
    md = far.modifiers.new('far', 'DECIMATE'); md.ratio = 20000 / n_; bpy.ops.object.modifier_apply(modifier='far')
bpy.ops.object.select_all(action='DESELECT'); far.select_set(True); bpy.context.view_layer.objects.active = far
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_lod.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
bpy.data.objects.remove(far, do_unlink=True)
log('body', len(me.polygons), 'faces up close; far copy', min(n_, 20000))

stage(3, 'Shell', [body, T] + extra)
for o in door_objs:
    k = o.name[5:]; pk = parts[k]
    if pk.get('parent'):           # a window: with its door (shown closed on the door, lowered)
        par = parts[pk['parent']]; a_ = math.radians(par['open_deg'])
        o.location = Vector(par['hinge']); o.rotation_euler = (0, 0, a_)
        o.data.transform(Matrix.Translation(Vector(pk['slide']))); o['_slid'] = True
        continue
    o.location = pk['hinge']; a_ = math.radians(pk['open_deg'])
    o.rotation_euler = (a_, 0, 0) if pk['axis'][0] else (0, 0, a_)
stage(4, 'Moving parts', [body, T] + extra + door_objs)
for o in door_objs:
    o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0)
    if o.get('_slid'):
        o.data.transform(Matrix.Translation(-Vector(parts[o.name[5:]]['slide']))); del o['_slid']

bpy.ops.object.select_all(action='DESELECT')
for o in [body, T] + extra + door_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
info['parts'] = parts
info['interior_node'] = 'Interior'
info['forge'] = 'cleanshell1'
json.dump(info, open(f'{GDIR}/{NAME}.json', 'w'), indent=1)
print('CLEANSHELL OK', json.dumps({'doors': list(parts)}))
