# OREZ Forge Object Mode -> game car. Keeps the AI model's shape + texture; only: orient, cut the wheels out as their
# own part (+ pivots), decimate, export in vehicle.gd's format.
#   blender -b --factory-startup -P forge_car_game.py -- in.glb bp.json out_dir name [body_faces]
import bpy, bmesh, sys, json, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index('--') + 1:]
src, bpf, OUT, name = a[0], a[1], a[2], a[3]
faces_body = int(a[4]) if len(a) > 4 else 40000
bp = json.load(open(bpf))
L, R = bp['L'], bp['R']; wf, wr = bp['wheel_front'], bp['wheel_rear']; mid = (wf + wr) / 2
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=src)
ms = [o for o in bpy.data.objects if o.type == 'MESH']
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
B = bpy.context.view_layer.objects.active
B.parent = None; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# Forge frame in Blender: x = car right, y = (L/2 - x_car) (front at +y), z up.  Game: front at -y, origin between axles
B.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))                    # front -> -y
me = B.data
ys = [v.co.y for v in me.vertices]; ymin = min(ys)
# after the turn, the front bumper is at y = -L/2: x_car = y + L/2  -> wheel centres at y = wf - L/2, wr - L/2
B.data.transform(Matrix.Translation((0, -((wf + wr) / 2 - L / 2), 0)))
yf, yr = wf - mid, wr - mid
xs = [v.co.x for v in me.vertices]; hw = max(abs(min(xs)), abs(max(xs)))
# track: outermost geometry at wheel-centre height near the axles
def edge_x(yc, side):
    best = 0.0
    for v in me.vertices:
        if abs(v.co.y - yc) < R * 0.6 and abs(v.co.z - R) < R * 0.5 and v.co.x * side > best: best = v.co.x * side
    return best
tx = min(edge_x(yf, -1), edge_x(yf, 1), edge_x(yr, -1), edge_x(yr, 1))
print('track half', tx, 'half width', hw)
bm = bmesh.new(); bm.from_mesh(me)
def in_wheel(c, yc, side):
    return c.x * side > tx - 0.30 and math.hypot(c.y - yc, c.z - R) < R * 1.04
groups = {k: [] for k in ('FL', 'FR', 'RL', 'RR')}
for f in bm.faces:
    c = f.calc_center_median()
    for k, yc, sd in (('FL', yf, -1), ('FR', yf, 1), ('RL', yr, -1), ('RR', yr, 1)):
        if in_wheel(c, yc, sd): groups[k].append(f); break
# the FL wheel becomes the wheel template: copy it into its own mesh, centred, outer face at -x
wb = bmesh.new()
vmap = {}
uvl_src = bm.loops.layers.uv.active
uvl_dst = wb.loops.layers.uv.new('UVMap')
for f in groups['FL']:
    vs = []
    for v in f.verts:
        if v not in vmap:
            nv = wb.verts.new(v.co - Vector((-tx + 0.0, yf, R)) + Vector((0, 0, 0)))
            vmap[v] = nv
        vs.append(vmap[v])
    try:
        nf = wb.faces.new(vs)
        for l_src, l_dst in zip(f.loops, nf.loops): l_dst[uvl_dst].uv = l_src[uvl_src].uv
        nf.material_index = f.material_index
    except ValueError:
        pass
# recentre wheel on its own bounding box centre in x
xs_w = [v.co.x for v in wb.verts]
cx = (min(xs_w) + max(xs_w)) / 2
for v in wb.verts: v.co.x -= cx
wme = bpy.data.meshes.new(name + '_Wheel'); wb.to_mesh(wme)
for m in me.materials: wme.materials.append(m)
W = bpy.data.objects.new(name + '_Wheel', wme); bpy.context.scene.collection.objects.link(W)
# delete all four wheels from the body
dead = set(f for g in groups.values() for f in g)
bmesh.ops.delete(bm, geom=list(dead), context='FACES')
bm.to_mesh(me); bm.free(); wb.free()
# FL wheel centre x (before recentring the template)
fl_cx = cx + (-tx)
for obj, tgt in ((B, faces_body), (W, 3000)):
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    n = len(obj.data.polygons)
    if n > tgt:
        m = obj.modifiers.new('d', 'DECIMATE'); m.ratio = tgt / n; bpy.ops.object.modifier_apply(modifier='d')
    try: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    except Exception: bpy.ops.object.shade_smooth()
    print(obj.name, n, '->', len(obj.data.polygons))
for m in me.materials:
    if m: m.name = 'ForgeBody'
info = {'name': name, 'radius': round(R, 4), 'wheel_side': 'left', 'forge': 'objectmode', 'wheels': {}}
wx = abs(fl_cx)
for k, yc, sd in (('FL', yf, -1), ('FR', yf, 1), ('RL', yr, -1), ('RR', yr, 1)):
    info['wheels'][k] = [round(sd * wx, 4), round(yc, 4), round(R, 4)]
bb = [B.matrix_world @ Vector(c) for c in B.bound_box]
info['min'] = [round(min(p.x for p in bb), 3), round(min(p.y for p in bb), 3), 0.0]
info['max'] = [round(max(p.x for p in bb), 3), round(max(p.y for p in bb), 3), round(max(p.z for p in bb), 3)]
info['length'] = L; info['width'] = info['max'][0] - info['min'][0]; info['height'] = info['max'][2]
for obj, tag in ((B, 'body'), (W, 'wheel')):
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{name}_{tag}.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
json.dump(info, open(f'{OUT}/{name}.json', 'w'), indent=1)
print('CAR OK', json.dumps(info))
