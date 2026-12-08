# OREZ Forge · inside-out vehicle build (Blender, background)
#   blender -b --factory-startup -P forge_insideout.py -- <game dir> <name>
# Order: 1 skeleton (layout measured from the model + sheet), 2 cabin tub on the skeleton, 3 the generated shell
# hollowed out where the cabin is, 4 moving parts cut along the skeleton (doors with thickness and an inner panel).
# Interior parts (seats, dashboard, steering wheel) are put in afterwards by forge_assemble.py, inside info['cabin'].
# Frame = the game json frame: x right, -y front, z up.
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index('--') + 1:]
GDIR, NAME = a[0], a[1]
PDIR = a[2] if len(a) > 2 else ''
info = json.load(open(f'{GDIR}/{NAME}.json'))
log = lambda *x: print('IO', *x, flush=True)
STAGES = os.environ.get('FORGE_STAGES') or os.path.join(os.path.dirname(os.path.abspath(GDIR)), 'stages')
os.makedirs(STAGES, exist_ok=True)


def stage(n, label, objs):
    """Export what is built so far as a preview the app shows (rotate it in the viewer)."""
    path = os.path.join(STAGES, f'{n:02d}_{label.lower().replace(" ", "_")}.glb')
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
    print('STAGE', n, label, path, flush=True)


def colour_mat(name, rgba, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = rgba
    if emit:
        b.inputs['Emission Color'].default_value = rgba; b.inputs['Emission Strength'].default_value = emit
    return m
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb')
objs = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
body = objs.get('Body') or max(objs.values(), key=lambda o: len(o.data.polygons))
# ---- 0 the whole shell again: body + the door pieces put back on their hinges, without the old cabin boxes
old_int = [o for n, o in objs.items() if n.startswith(info.get('interior_node', 'Interior'))]
for o in old_int:
    bpy.data.objects.remove(o, do_unlink=True)
for k, p in (info.get('parts') or {}).items():
    o = objs.get(p.get('node', ''))
    if o is None:
        continue
    o.data.transform(Matrix.Translation(Vector(p['hinge'])))
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); body.select_set(True)
    bpy.context.view_layer.objects.active = body; bpy.ops.object.join()
body.name = 'Body'
for o in list(bpy.data.objects):
    if o.type != 'MESH':
        bpy.data.objects.remove(o, do_unlink=True)
# ---- far copy (LOD): the closed car, light enough for dozens in a street; the game swaps to it past ~30 m
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); bpy.context.view_layer.objects.active = body
bpy.ops.object.duplicate(); far = bpy.context.active_object; far.name = 'BodyFar'
if len(far.data.polygons) > 20000:
    md = far.modifiers.new('far', 'DECIMATE'); md.ratio = 20000 / len(far.data.polygons); bpy.ops.object.modifier_apply(modifier='far')
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_lod.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
log('far copy', len(far.data.polygons), 'faces')
bpy.data.objects.remove(far, do_unlink=True)
bpy.ops.object.select_all(action='DESELECT')
me = body.data
bpy.context.view_layer.objects.active = body
mats = [m.name if m else '' for m in me.materials]
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
V = np.array([v.co[:] for v in bm.verts])
C = np.array([f.calc_center_median()[:] for f in bm.faces])
N = np.array([f.normal[:] for f in bm.faces])
M = np.array([f.material_index for f in bm.faces])
glass = np.isin(M, [i for i, n in enumerate(mats) if 'Glass' in n])
xmin, ymin, zmin = V.min(0); xmax, ymax, zmax = V.max(0)
L = ymax - ymin; hw = max(-xmin, xmax); ztop = zmax
R = float(info['radius']); W = info['wheels']
yf = (W['FL'][1] + W['FR'][1]) / 2; yr = (W['RL'][1] + W['RR'][1]) / 2
LONG = L > 5.8

# local half-width of the skin: max |x| in (y, z) bins
YB = np.arange(ymin, ymax + 0.1, 0.1); ZB = np.arange(0, ztop + 0.1, 0.1)
hwt = np.zeros((len(YB), len(ZB)))
iy = np.clip(((V[:, 1] - ymin) / 0.1).astype(int), 0, len(YB) - 1); iz = np.clip((V[:, 2] / 0.1).astype(int), 0, len(ZB) - 1)
np.maximum.at(hwt, (iy, iz), np.abs(V[:, 0]))
_p = np.pad(hwt, 1, mode='edge')
hwt = np.max([_p[1 + dy:_p.shape[0] - 1 + dy, 1 + dx:_p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
def hwloc(y, z):
    return hwt[np.clip(((np.asarray(y) - ymin) / 0.1).astype(int), 0, len(YB) - 1), np.clip((np.asarray(z) / 0.1).astype(int), 0, len(ZB) - 1)]

# ---- 1 skeleton
side_g = glass & (np.abs(N[:, 0]) > 0.5)
front_g = glass & (N[:, 1] < -0.35) & (np.abs(N[:, 0]) < 0.6)
front_g &= C[:, 1] < ymin + L * 0.45
if front_g.sum() > 10:
    # the windscreen's base is its most forward part (it leans back); inner glass faces further back don't count
    cab_front = float(np.percentile(C[front_g, 1], 8)) + 0.05
    near = front_g & (C[:, 1] < cab_front + 0.25)
    ws_base = float(np.percentile(C[near, 2], 5)) if near.sum() > 5 else float(np.percentile(C[front_g, 2], 5))
else:
    cab_front = yf + R * 1.1; ws_base = ztop * 0.55
sg = C[side_g & (C[:, 2] > R * 1.5)]
log('debug front glass', int(front_g.sum()), np.round(np.percentile(C[front_g, 1], [5, 50, 95]), 2).tolist() if front_g.sum() else None,
    'side glass y', np.round(np.percentile(sg[:, 1], [2, 25, 50, 75, 98]), 2).tolist() if len(sg) else None, 'ymin', round(float(ymin), 2))
belt = float(np.percentile(sg[:, 2], 4)) if len(sg) > 20 else ztop * 0.55
gtop = float(np.percentile(sg[:, 2], 97)) if len(sg) > 20 else ztop * 0.85
roof = min(ztop - 0.06, gtop + 0.06)
# side windows along the length: front door glass, (rear door glass), and the gap between = the B pillar
ys = np.sort(sg[:, 1]) if len(sg) else np.array([cab_front + 0.4, cab_front + 1.0])
if LONG:
    cabg = ys[ys < ymin + L * 0.45]
    cab_rear = float((np.percentile(cabg, 97) if len(cabg) > 5 else cab_front + 1.3) + 0.35)
    doors_y = [(cab_front + 0.12, min(cab_front + 1.0, cab_rear - 0.25))]
else:
    last = float(np.percentile(ys, 98))
    # the B pillar: a break in the side glass near the middle of the cabin (not the small quarter-window break)
    mid = cab_front + 0.48 * (last - cab_front)
    gaps = np.diff(ys)
    cand = [i for i in range(len(gaps)) if gaps[i] > 0.05 and abs((ys[i] + ys[i + 1]) / 2 - mid) < 0.35 * (last - cab_front)]
    if cand:
        gi = min(cand, key=lambda i: abs((ys[i] + ys[i + 1]) / 2 - mid) - gaps[i] * 2)
        bpil = float((ys[gi] + ys[gi + 1]) / 2)
    else:
        bpil = mid
    # a front door is about 55 % of the side opening; a break far from that is a window seam, not the B pillar
    d0_, d1_ = cab_front + 0.05, min(last + 0.02, yr - R * 1.05)
    frac = (bpil - d0_) / max(d1_ - d0_, 1e-3)
    if not 0.45 <= frac <= 0.63:
        bpil = d0_ + 0.55 * (d1_ - d0_)
    cab_rear = min(last + 0.15, yr - R * 0.2)
    doors_y = [(cab_front + 0.05, bpil - 0.03), (bpil + 0.03, min(last + 0.02, yr - R * 1.05))]
# floor: the body's lower edge along the door openings (away from the wheel arches)
dy0, dy1 = doors_y[0][0], doors_y[-1][1]
sill_pts = V[(np.abs(V[:, 0]) > hw * 0.8) & (V[:, 1] > dy0) & (V[:, 1] < dy1) & (V[:, 2] > R * 0.5)
             & (np.abs(V[:, 1] - yf) > R * 1.15) & (np.abs(V[:, 1] - yr) > R * 1.15)]
sill = float(np.percentile(sill_pts[:, 2], 5)) if len(sill_pts) > 30 else R * 0.9
floor = max(sill + 0.04, R * 0.85)
cab_hw = float(np.median(hwloc(np.linspace(cab_front, cab_rear, 12), np.full(12, (floor + belt) / 2)))) - 0.07
skel = {'front': float(ymin), 'rear': float(ymax), 'axle_front': float(yf), 'axle_rear': float(yr), 'radius': R,
        'floor': round(floor, 3), 'belt': round(belt, 3), 'roof_inner': round(roof, 3), 'windscreen_base': round(ws_base, 3),
        'cabin': {'x0': round(-cab_hw, 3), 'x1': round(cab_hw, 3), 'y0': round(cab_front, 3), 'y1': round(cab_rear, 3),
                  'z0': round(floor, 3), 'z1': round(roof, 3)},
        'doors': [[round(a_, 3), round(b_, 3)] for a_, b_ in doors_y]}
log('skeleton', json.dumps(skel))
# ---- stage 1 preview: the skeleton (wheels, floor, cabin frame, door outlines)
sk = []
def bar(p0, p1, r, mat):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(p0 + p1) / 2, vertices=8)
    o = bpy.context.object; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); o.data.materials.append(mat); sk.append(o)
mw = colour_mat('SkWheel', (0.15, 0.6, 1.0, 1), 1.0); mc = colour_mat('SkCabin', (1.0, 0.75, 0.1, 1), 1.0)
md = colour_mat('SkDoor', (1.0, 0.2, 0.2, 1), 1.0); mf = colour_mat('SkFloor', (0.3, 0.3, 0.32, 1))
for k, p in W.items():
    bpy.ops.mesh.primitive_cylinder_add(radius=R, depth=0.25, location=p, rotation=(0, math.pi / 2, 0), vertices=24)
    o = bpy.context.object; o.data.materials.append(mw); sk.append(o)
bar((W['FL'][0], yf, R), (W['FR'][0], yf, R), 0.04, mw); bar((W['RL'][0], yr, R), (W['RR'][0], yr, R), 0.04, mw)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, (ymin + ymax) / 2, floor)); o = bpy.context.object
o.scale = (hw * 2, L, 1); o.data.materials.append(mf); sk.append(o)
cx_, cy0, cy1 = cab_hw, cab_front, cab_rear
for (x_a, y_a, z_a), (x_b, y_b, z_b) in [((-cx_, cy0, floor), (-cx_, cy0, roof)), ((cx_, cy0, floor), (cx_, cy0, roof)),
                                         ((-cx_, cy1, floor), (-cx_, cy1, roof)), ((cx_, cy1, floor), (cx_, cy1, roof)),
                                         ((-cx_, cy0, roof), (cx_, cy0, roof)), ((-cx_, cy1, roof), (cx_, cy1, roof)),
                                         ((-cx_, cy0, roof), (-cx_, cy1, roof)), ((cx_, cy0, roof), (cx_, cy1, roof)),
                                         ((-cx_, cy0, belt), (-cx_, cy1, belt)), ((cx_, cy0, belt), (cx_, cy1, belt))]:
    bar((x_a, y_a, z_a), (x_b, y_b, z_b), 0.025, mc)
for y0_, y1_ in doors_y:
    for sd in (-1, 1):
        x_ = sd * (cab_hw + 0.08); zb, zt = max(floor - 0.12, R * 0.7), roof - 0.01
        for pa, pb in [((x_, y0_, zb), (x_, y1_, zb)), ((x_, y0_, zt), (x_, y1_, zt)), ((x_, y0_, zb), (x_, y0_, zt)), ((x_, y1_, zb), (x_, y1_, zt))]:
            bar(pa, pb, 0.02, md)
body.hide_set(True)
stage(1, 'Skeleton', sk)
body.hide_set(False)
for o in sk:
    bpy.data.objects.remove(o, do_unlink=True)

# ---- 3 the skin = faces that can be seen from outside. Rays leave each face over its outer hemisphere; a face
# whose rays all hit the model again is the generator's inside clutter.
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromBMesh(bm)
rng = np.random.default_rng(3)
dirs = rng.normal(size=(24, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
visible = np.zeros(len(C), bool)
for i in range(len(C)):
    n = Vector(N[i]); o = Vector(C[i])
    # both sides are tried: generated skins sometimes have faces turned inside out
    for d in dirs:
        dv = Vector(d)
        if abs(dv.dot(n)) < 0.05:
            continue
        hit = bvh.ray_cast(o + dv * 0.004, dv, 30.0)
        if hit[0] is None:
            visible[i] = True; break
log('visible from outside', int(visible.sum()), 'of', len(C))
# hollow the cabin: every hidden face inside the cabin box goes; glass stays (it is seen from inside)
inside = ~visible & (C[:, 1] > cab_front - 0.25) & (C[:, 1] < cab_rear + 0.1) & (C[:, 2] > floor - 0.15) & (C[:, 2] < roof + 0.1)
bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(inside)[0]], context='FACES')
bm.faces.ensure_lookup_table()
log('hollowed', int(inside.sum()), 'inside faces')
visible = visible[~inside]
C = C[~inside]

# ---- 4 doors: first cut the skin along every door outline (straight panel gaps), then take the outer skin inside it
door_top = roof - 0.01; door_bot = max(floor - 0.12, R * 0.7)
geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
for yv in sorted(set(v for d_ in doors_y for v in d_)):
    r_ = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5, plane_co=(0, yv, 0), plane_no=(0, 1, 0))
for zv in (door_bot, door_top):
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-5, plane_co=(0, 0, zv), plane_no=(0, 0, 1))
bm.faces.ensure_lookup_table()
# the cut split faces: recompute what is visible (a split face keeps its parent's visibility by position)
Cn = np.array([f.calc_center_median()[:] for f in bm.faces])
from mathutils.kdtree import KDTree
kd = KDTree(len(C)); [kd.insert(Vector(c), i) for i, c in enumerate(C)]; kd.balance()
visible = np.array([visible[kd.find(Vector(c))[1]] for c in Cn])
C = np.array([f.calc_center_median()[:] for f in bm.faces]); N = np.array([f.normal[:] for f in bm.faces])
parts = {}; door_objs = []
names = ['F', 'R'] if len(doors_y) > 1 else ['F']
for di, (y0_, y1_) in enumerate(doors_y):
    for sd, side in ((-1, 'L'), (1, 'R')):
        sel = visible & (C[:, 0] * sd > 0) & (C[:, 1] > y0_) & (C[:, 1] < y1_) & \
              (C[:, 2] > door_bot) & (C[:, 2] < door_top) & (N[:, 0] * sd > 0.2)
        idx = np.nonzero(sel)[0]
        if len(idx) < 30:
            continue
        faces = [bm.faces[i] for i in idx]
        nb = bmesh.new(); uvs = nb.loops.layers.uv.new('UVMap'); uvl = bm.loops.layers.uv.active; vm = {}
        for f in faces:
            vs = []
            for v in f.verts:
                if v not in vm: vm[v] = nb.verts.new(v.co)
                vs.append(vm[v])
            try:
                nf = nb.faces.new(vs); nf.material_index = f.material_index
                for ls, ld in zip(f.loops, nf.loops): ld[uvs].uv = ls[uvl].uv
            except ValueError:
                pass
        key = 'door_' + names[di] + side
        dm = bpy.data.meshes.new(key); nb.to_mesh(dm); nb.free()
        for m in me.materials: dm.materials.append(m)
        do = bpy.data.objects.new('Part_' + key, dm); bpy.context.scene.collection.objects.link(do)
        # thickness inward, so the open door has an edge and an inside
        bpy.context.view_layer.objects.active = do; do.select_set(True)
        so = do.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.045; so.offset = -1.0
        so.material_offset = len(me.materials); so.use_rim = True
        trim = bpy.data.materials.get('ForgeDoorTrim') or bpy.data.materials.new('ForgeDoorTrim')
        trim.use_nodes = True; trim.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1)
        trim.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8
        dm.materials.append(trim)
        bpy.ops.object.modifier_apply(modifier='t')
        hx = float(np.percentile([v.co.x * sd for v in dm.vertices], 95)) * sd
        hinge = [round(hx, 3), round(y0_, 3), round((door_bot + door_top) / 2, 3)]
        dm.transform(Matrix.Translation(-Vector(hinge)))
        parts[key] = {'hinge': hinge, 'axis': [0, 0, 1], 'open_deg': 62 if sd < 0 else -62, 'node': 'Part_' + key}
        door_objs.append(do)
        bmesh.ops.delete(bm, geom=faces, context='FACES')
        bm.faces.ensure_lookup_table()
        visible = np.delete(visible, idx)
        C = np.array([f.calc_center_median()[:] for f in bm.faces]); N = np.array([f.normal[:] for f in bm.faces])
        log(key, len(idx), 'faces, hinge', hinge)
bm.to_mesh(me); bm.free(); me.update()

# ---- 2 cabin tub on the skeleton: floor, front wall, back wall, roof lining (doors open onto it)
cab = bpy.data.materials.new('ForgeCabin'); cab.use_nodes = True
cab.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.09, 0.1, 1)
cab.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.85
tub = bmesh.new()
x0, x1 = -cab_hw, cab_hw
def quad(p):
    vs = [tub.verts.new(q) for q in p]; tub.faces.new(vs)
def inner(y, z):
    return max(0.2, float(hwloc(y, z)) - 0.1)
xf = min(cab_hw, inner(cab_front, floor + 0.1)); xr = min(cab_hw, inner(cab_rear, floor + 0.1))
quad([(-xf, cab_front, floor), (xf, cab_front, floor), (xr, cab_rear, floor), (-xr, cab_rear, floor)])            # floor
xb = min(cab_hw, inner(cab_front, belt - 0.05))
quad([(-xf, cab_front, floor), (-xb, cab_front, belt), (xb, cab_front, belt), (xf, cab_front, floor)])           # front wall (behind the dash)
xb2 = min(cab_hw, inner(cab_rear, belt - 0.05))
quad([(-xr, cab_rear, floor), (xr, cab_rear, floor), (xb2, cab_rear, belt), (-xb2, cab_rear, belt)])             # back wall up to the belt
tm = bpy.data.meshes.new('Interior'); tub.to_mesh(tm); tub.free(); tm.materials.append(cab)
T = bpy.data.objects.new('Interior', tm); bpy.context.scene.collection.objects.link(T)
bpy.context.view_layer.objects.active = T; T.select_set(True)
so = T.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.02; bpy.ops.object.modifier_apply(modifier='t')

# ---- game budget: a city has dozens of cars; the body never needs more than this many triangles
BUDGET = 180000 if LONG else 150000      # up close: the generator's surface, barely reduced (far copy above)
n_ = len(body.data.polygons)
if n_ > BUDGET:
    bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); bpy.context.view_layer.objects.active = body
    md = body.modifiers.new('budget', 'DECIMATE'); md.ratio = BUDGET / n_; md.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='budget')
    log('body', n_, '->', len(body.data.polygons), 'faces (game budget)')
# ---- stage previews 2-4
stage(2, 'Cabin', [T])
stage(3, 'Shell', [body, T])
for o in door_objs:      # doors shown open on their hinges
    k = o.name[5:]; hg = parts[k]['hinge']
    o.location = hg; o.rotation_euler = (0, 0, math.radians(parts[k]['open_deg']))
stage(4, 'Moving parts', [body, T] + door_objs)
for o in door_objs:
    o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0)
# ---- export: body (hollowed, doors out), cabin tub, doors
bpy.ops.object.select_all(action='DESELECT')
for o in [body, T] + door_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.export_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
info['parts'] = parts
info['skeleton'] = skel
info['cabin'] = skel['cabin']
info['interior_node'] = 'Interior'
info['forge'] = 'insideout1'
json.dump(info, open(f'{GDIR}/{NAME}.json', 'w'), indent=1)
print('INSIDEOUT OK', json.dumps({'doors': list(parts), 'cabin': skel['cabin']}))
