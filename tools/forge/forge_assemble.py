# OREZ Forge · assemble generated parts into an Object Mode vehicle (Blender, background).
#   blender -b --factory-startup -P forge_assemble.py -- <game dir> <name> <parts dir>
# Each part (made by TRELLIS from its own picture on the parts sheet) is turned, sized and put in place:
#   wheel.glb  -> <name>_wheel.glb  template: centred, axle along x, hub side out at -x, radius = json radius
#   steer.glb  -> <name>_steer.glb  rim facing the driver, column forward, 0.42 m across, origin at the hub
#   seat.glb + dash.glb -> the body's "Interior" node: dashboard across the front of the cabin, two seats behind it
# Blender frame here = the game json frame: x right, -y front, z up.
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index('--') + 1:]
GDIR, NAME, PDIR = a[0], a[1], a[2]
info = json.load(open(f'{GDIR}/{NAME}.json'))
log = lambda *x: print('ASM', *x, flush=True)


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    """Import a glb and join its meshes into one object with all transforms applied."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for o in new:
        if o != ob and o.name in bpy.data.objects and o.type != 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)
    return ob


def verts(ob):
    return np.array([v.co[:] for v in ob.data.vertices])


def xform(ob, M):
    ob.data.transform(M); ob.data.update()


def rot_to(src, dst):
    src = Vector(src).normalized(); dst = Vector(dst).normalized()
    return src.rotation_difference(dst).to_matrix().to_4x4()


def pca(V):
    c = V.mean(0); w, e = np.linalg.eigh(np.cov((V - c).T))
    return c, w, e        # ascending variance


def decimate(ob, target):
    n = len(ob.data.polygons)
    if n > target:
        bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = target / n; bpy.ops.object.modifier_apply(modifier='d')


def export(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True)


def matte(ob, rough=0.75):
    for m in ob.data.materials:
        if m and m.node_tree and 'Principled BSDF' in m.node_tree.nodes:
            b = m.node_tree.nodes['Principled BSDF']
            for l in list(b.inputs['Roughness'].links):
                m.node_tree.links.remove(l)
            b.inputs['Roughness'].default_value = rough
            for l in list(b.inputs['Metallic'].links):
                m.node_tree.links.remove(l)
            b.inputs['Metallic'].default_value = 0.0


done = []
R = float(info.get('radius', 0.4))

# ---------------------------------------------------------------- wheel template
if os.path.isfile(f'{PDIR}/wheel.glb'):
    clean(); W = load(f'{PDIR}/wheel.glb'); decimate(W, 5000)
    V = verts(W); c, w, e = pca(V)
    axle = e[:, 0]                                   # least spread = the axle
    xform(W, Matrix.Translation(-Vector(c)))
    xform(W, rot_to(axle, (1, 0, 0)))
    V = verts(W)
    lo, hi = V.min(0), V.max(0); mid = (lo + hi) / 2
    xform(W, Matrix.Translation(-Vector(mid)))
    V = verts(W)
    rr = np.sqrt(V[:, 1] ** 2 + V[:, 2] ** 2); rmax = rr.max()
    hub = V[rr < rmax * 0.35]
    # the hub / rim face sticks out on the outer side: put it at -x (left-wheel template)
    if len(hub) and abs(hub[:, 0].min()) < abs(hub[:, 0].max()):
        xform(W, Matrix.Rotation(math.pi, 4, 'Z'))
    s = R / rmax
    xform(W, Matrix.Scale(s, 4))
    matte(W, 0.85)
    W.name = NAME + '_wheel'
    export([W], f'{GDIR}/{NAME}_wheel.glb'); done.append('wheel')
    log('wheel: radius %.3f, width %.3f' % (R, np.ptp(verts(W)[:, 0])))

# ---------------------------------------------------------------- steering wheel
if os.path.isfile(f'{PDIR}/steer.glb'):
    clean(); S = load(f'{PDIR}/steer.glb'); decimate(S, 4000)
    V = verts(S)
    # the generator keeps the picture's up (the rim on top, the column hanging below and forward) and the rim's
    # tilt: only turn it about the vertical so the column points to the front (-y), the rim faces the driver
    top = V[V[:, 2] >= np.percentile(V[:, 2], 50)]
    col = V[V[:, 2] <= np.percentile(V[:, 2], 20)]
    hubc = top.mean(0)
    h = col[:, :2].mean(0) - hubc[:2]
    ang = math.atan2(h[1], h[0]) if np.linalg.norm(h) > 1e-4 else -math.pi / 2
    xform(S, Matrix.Translation(-Vector(hubc)))
    xform(S, Matrix.Rotation(-math.pi / 2 - ang, 4, 'Z'))
    V = verts(S); topv = V[V[:, 2] >= np.percentile(V[:, 2], 50)]
    dia = np.ptp(topv[:, 0])
    xform(S, Matrix.Scale(0.42 / max(dia, 1e-3), 4))
    matte(S, 0.7)
    S.name = NAME + '_steer'
    export([S], f'{GDIR}/{NAME}_steer.glb'); done.append('steer')
    log('steering wheel placed')

# ---------------------------------------------------------------- cabin: dashboard + seats into the body
if os.path.isfile(f'{PDIR}/seat.glb') or os.path.isfile(f'{PDIR}/dash.glb'):
    clean()
    bpy.ops.import_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb')
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    old = next((o for o in objs if o.name.startswith(info.get('interior_node', 'Interior'))), None)
    keep = [o for o in objs if o is not old]
    tub = None
    if info.get('cabin'):
        # inside-out build: the cabin box comes from the skeleton and its tub stays; parts go inside it
        cb = info['cabin']; x0, x1, y0, y1, z0, z1 = cb['x0'], cb['x1'], cb['y0'], cb['y1'], cb['z0'], cb['z1']
        tub = old
    elif old is not None:
        bb = np.array([old.matrix_world @ Vector(cn) for cn in old.bound_box])
        x0, y0, z0 = bb.min(0); x1, y1, z1 = bb.max(0)
        bpy.data.objects.remove(old, do_unlink=True)
    else:
        mn, mx = info['min'], info['max']
        x0, x1 = mn[0] * 0.7, mx[0] * 0.7; y0 = mn[1] + 0.4; y1 = y0 + 1.6; z0 = R * 0.95; z1 = z0 + 1.0
    cw = (x1 - x0); cx = (x0 + x1) / 2
    newp = []; dash_box = None
    if os.path.isfile(f'{PDIR}/dash.glb'):
        D = load(f'{PDIR}/dash.glb'); decimate(D, 10000)
        V = verts(D); c = V.mean(0)
        xy = V[:, :2] - c[:2]; w_, e_ = np.linalg.eigh(np.cov(xy.T)); long_ = e_[:, 1]
        ang = math.atan2(long_[1], long_[0])
        xform(D, Matrix.Translation(-Vector(c))); xform(D, Matrix.Rotation(-ang, 4, 'Z'))
        V = verts(D)
        # the instrument face (the side with the most surface facing sideways) looks at the driver (+y)
        nrm = np.array([p.normal[:] for p in D.data.polygons]); ar = np.array([p.area for p in D.data.polygons])
        face_pos = (ar * (nrm[:, 1] > 0.5)).sum(); face_neg = (ar * (nrm[:, 1] < -0.5)).sum()
        if face_neg > face_pos:
            xform(D, Matrix.Rotation(math.pi, 4, 'Z'))
        V = verts(D); s = min((cw * 0.96) / max(np.ptp(V[:, 0]), 1e-3), 0.72 / max(np.ptp(V[:, 2]), 1e-3))   # a dash is never taller than ~0.7 m
        xform(D, Matrix.Scale(s, 4)); V = verts(D)
        hgt = np.ptp(V[:, 2])
        xform(D, Matrix.Translation(Vector((cx - (V[:, 0].min() + V[:, 0].max()) / 2, y0 - V[:, 1].min(), z0 + 0.1 - V[:, 2].min()))))
        matte(D, 0.7); newp.append(D); dV = verts(D); log('dashboard %.2f m wide, %.2f m tall' % (np.ptp(dV[:, 0]), hgt))
        dash_box = (float(dV[:, 1].max()), float(dV[:, 2].max()))
    if os.path.isfile(f'{PDIR}/seat.glb'):
        S0 = load(f'{PDIR}/seat.glb'); decimate(S0, 7000)
        V = verts(S0); c = V.mean(0)
        top = V[V[:, 2] > np.percentile(V[:, 2], 85)]
        back = top[:, :2].mean(0) - c[:2]          # the backrest leans to the back of the seat
        ang = math.atan2(back[1], back[0])
        xform(S0, Matrix.Translation(-Vector(c)))
        xform(S0, Matrix.Rotation(math.pi / 2 - ang, 4, 'Z'))       # backrest towards +y (rear), seat faces -y (front)
        V = verts(S0); s = min(1.05, 0.88 * (z1 - z0)) / max(np.ptp(V[:, 2]), 1e-3)
        xform(S0, Matrix.Scale(s, 4)); V = verts(S0)
        sy = y0 + (y1 - y0) * 0.55
        xform(S0, Matrix.Translation(Vector((-(V[:, 0].min() + V[:, 0].max()) / 2, sy - (V[:, 1].min() + V[:, 1].max()) / 2, z0 - V[:, 2].min()))))
        matte(S0, 0.6)
        S1 = S0.copy(); S1.data = S0.data.copy(); bpy.context.scene.collection.objects.link(S1)
        sw_ = float(np.ptp(V[:, 0]))
        off = max(0.0, min(cw * 0.25, cw / 2 - sw_ / 2 - 0.04))       # never through the side of the cabin
        xform(S0, Matrix.Translation(Vector((cx - off, 0, 0)))); xform(S1, Matrix.Translation(Vector((cx + off, 0, 0))))
        newp += [S0, S1]; V = verts(S0); log('seats %.2f m tall at y %.2f' % (np.ptp(V[:, 2]), sy))
        # the steering wheel in front of the driver's seat, at a real driving height
        sx_ = float((V[:, 0].min() + V[:, 0].max()) / 2)
        if dash_box:     # just behind the dashboard, a little below its top
            info['steer'] = [round(sx_, 3), round(dash_box[0] + 0.14, 3), round(min(dash_box[1] - 0.04, float(z0) + 1.0), 3)]
        else:
            info['steer'] = [round(sx_, 3), round(float(V[:, 1].min()) - 0.28, 3), round(float(z0) + 0.82, 3)]
    # ---- clearance test: seats under the roof and inside the cabin, room between the steering wheel and the seat
    clr = {}
    seats = [o for o in newp if dash_box is None or o is not newp[0]]
    if seats:
        SV = np.concatenate([verts(o) for o in seats])
        top_room = float(z1 - 0.06 - SV[:, 2].max())
        side_room = float(min(SV[:, 0].min() - x0, x1 - SV[:, 0].max()))
        clr['seat_head_room_m'] = round(top_room, 3); clr['seat_side_room_m'] = round(side_room, 3)
        if top_room < 0:          # seat through the roof: lower its height to fit
            k = (SV[:, 2].max() - z0 + top_room) / max(1e-3, SV[:, 2].max() - z0)
            for o in seats:
                xform(o, Matrix.Translation(Vector((0, 0, z0))) @ Matrix.Scale(k, 4) @ Matrix.Translation(Vector((0, 0, -z0))))
            clr['seats_scaled_to_fit_roof'] = round(float(k), 3)
        if side_room < 0.02:      # seats through the doors: pull them toward the centre line
            for o in seats:
                V_ = verts(o); cxo = (V_[:, 0].min() + V_[:, 0].max()) / 2
                xform(o, Matrix.Translation(Vector((-np.sign(cxo) * (0.02 - side_room), 0, 0))))
            clr['seats_moved_in_m'] = round(0.02 - side_room, 3)
        if info.get('steer'):
            front_y = float(np.concatenate([verts(o) for o in seats])[:, 1].min())
            gap = front_y - float(info['steer'][1])
            clr['steering_to_seat_m'] = round(gap, 3)
            if gap < 0.25:        # no room for the driver's knees: seats back (inside the cabin)
                mv = min(0.25 - gap, max(0.0, y1 - float(np.concatenate([verts(o) for o in seats])[:, 1].max()) - 0.02))
                for o in seats:
                    xform(o, Matrix.Translation(Vector((0, mv, 0))))
                clr['seats_moved_back_m'] = round(mv, 3)
    info['clearance'] = clr
    log('clearance ' + json.dumps(clr))
    bpy.ops.object.select_all(action='DESELECT')
    for o in newp:
        o.select_set(True)
    bpy.context.view_layer.objects.active = newp[0]
    if tub is not None:
        tub.select_set(True)
    bpy.ops.object.join(); INT = bpy.context.view_layer.objects.active; INT.name = info.get('interior_node', 'Interior')
    INT.data.name = INT.name
    export(keep + [INT], f'{GDIR}/{NAME}_body.glb'); done.append('interior')

# ---- stage preview: the vehicle with its parts in (doors open, wheels and steering wheel placed)
try:
    STG = os.environ.get('FORGE_STAGES') or os.path.join(os.path.dirname(os.path.abspath(GDIR)), 'stages')
    os.makedirs(STG, exist_ok=True)
    clean(); bpy.ops.import_scene.gltf(filepath=f'{GDIR}/{NAME}_body.glb')
    for k, p in (info.get('parts') or {}).items():
        o = bpy.data.objects.get(p.get('node', ''))
        if o:
            if p.get('parent'):            # a window rides on its door, shown lowered
                par = info['parts'][p['parent']]
                o.location = par['hinge']; o.rotation_euler = (0, 0, math.radians(par['open_deg']))
                o.data.transform(Matrix.Translation(Vector(p.get('slide', [0, 0, 0]))))
                continue
            a_ = math.radians(p['open_deg']); o.location = p['hinge']
            o.rotation_euler = (a_, 0, 0) if p.get('axis', [0, 0, 1])[0] else (0, 0, a_)      # bonnet/boot turn about x
    for k, p in info.get('wheels', {}).items():
        b4 = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{GDIR}/{NAME}_wheel.glb')
        for o in set(bpy.data.objects) - b4:
            if o.parent is None:
                o.location = p
                if (info.get('wheel_side', 'left') == 'left') != (p[0] < 0):
                    o.rotation_euler = (0, 0, math.pi)
    if info.get('steer') and os.path.isfile(f'{GDIR}/{NAME}_steer.glb'):
        b4 = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{GDIR}/{NAME}_steer.glb')
        for o in set(bpy.data.objects) - b4:
            if o.parent is None:
                o.location = info['steer']
    path = os.path.join(STG, '05_interior_parts.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True)
    print('STAGE', 5, 'Interior + parts', path, flush=True)
except Exception as e:
    print('stage preview failed', e)

info.setdefault('forge_parts', {})
for k in done:
    info['forge_parts'][k] = 'generated'
json.dump(info, open(f'{GDIR}/{NAME}.json', 'w'), indent=1)
print('ASSEMBLE OK', done)
