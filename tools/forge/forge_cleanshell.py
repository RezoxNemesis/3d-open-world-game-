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
        nb = bmesh.new(); uvs = nb.loops.layers.uv.new('UVMap'); vid = {}
        for i in range(len(ys)):
            for j in range(len(zs)):
                if ok[i, j]: vid[i, j] = nb.verts.new(Vector(P[i, j]))
        for i in range(len(ys) - 1):
            for j in range(len(zs) - 1):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if not all(ok[c] for c in q):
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
        dm = bpy.data.meshes.new(key); nb.to_mesh(dm); nb.free()
        do = bpy.data.objects.new('Part_' + key, dm); bpy.context.scene.collection.objects.link(do)
        for poly in dm.polygons: poly.use_smooth = True
        mat = bake_door(do, key)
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
        dm.transform(Matrix.Translation(-Vector(hinge)))
        parts[key] = {'hinge': hinge, 'axis': [0, 0, 1], 'open_deg': 62 if sd < 0 else -62, 'node': 'Part_' + key}
        door_objs.append(do)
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
        o.data.transform(Matrix.Translation(Vector(parts[nm]['hinge'])))
bpy.context.view_layer.objects.active = dup[0]; bpy.ops.object.join(); far = bpy.context.view_layer.objects.active
far.name = 'BodyFar'
n_ = len(far.data.polygons)
if n_ > 20000:
    md = far.modifiers.new('far', 'DECIMATE'); md.ratio = 20000 / n_; bpy.ops.object.modifier_apply(modifier='far')
bpy.ops.object.select_all(action='DESELECT'); far.select_set(True); bpy.context.view_layer.objects.active = far
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_lod.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
bpy.data.objects.remove(far, do_unlink=True)
log('body', len(me.polygons), 'faces up close; far copy', min(n_, 20000))

stage(3, 'Shell', [body, T])
for o in door_objs:
    k = o.name[5:]; o.location = parts[k]['hinge']; o.rotation_euler = (0, 0, math.radians(parts[k]['open_deg']))
stage(4, 'Moving parts', [body, T] + door_objs)
for o in door_objs:
    o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0)

bpy.ops.object.select_all(action='DESELECT')
for o in [body, T] + door_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
info['parts'] = parts
info['interior_node'] = 'Interior'
info['forge'] = 'cleanshell1'
json.dump(info, open(f'{GDIR}/{NAME}.json', 'w'), indent=1)
print('CLEANSHELL OK', json.dumps({'doors': list(parts)}))
