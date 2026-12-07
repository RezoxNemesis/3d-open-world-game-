# Lumen City NYC: a car from the owner's films (the classic car of the beach drive: full interior, seats, dash, gauges,
# steering wheel, pedals) made game-ready: body + interior in one mesh, one wheel mesh, the steering wheel apart, and a json with
# the wheel positions, radius and seat, so the game's suspension puts the tyres exactly on the road.
#   blender -b <film .blend> --python tools/vehicles/car_forge.py -- <collection> <out dir> <name>
# Output orientation: front of the car = Blender -Y (= +Z in the game), ground at z = 0 under the tyres, origin at the axle midpoint.
import bpy, os, sys, json, math
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]
COLL, OUT, NAME = argv[0], os.path.expanduser(argv[1]), argv[2]
os.makedirs(OUT, exist_ok=True)
C = bpy.context; sc = C.scene
col = bpy.data.collections[COLL]
objs = [o for o in col.all_objects]
# make everything real geometry (curves, text, modifiers incl. the booleans that cut the wheel arches and door lines)
for o in bpy.data.objects: o.select_set(False)
conv = [o for o in objs if o.type in ('CURVE', 'FONT', 'MESH') and not o.hide_render]
for o in conv: o.hide_set(False); o.hide_viewport = False
for o in conv: o.select_set(True)
C.view_layer.objects.active = conv[0]
bpy.ops.object.convert(target='MESH')
meshes = [o for o in col.all_objects if o.type == 'MESH' and not o.hide_render]
mw = {o.name: o.matrix_world.copy() for o in meshes}
for o in meshes:
    if o.data.users > 1: o.data = o.data.copy()
for o in meshes:
    o.parent = None; o.matrix_world = mw[o.name]
wheels = sorted([o for o in meshes if o.name.startswith('Wheel_')], key=lambda o: o.name)
cut = [o for o in meshes if o.name.startswith('ArchCut')]
sw = [o for o in meshes if o.name.startswith('SW_')]
body = [o for o in meshes if o not in wheels and o not in cut and o not in sw]
# the car's frame: length axis, front, ground
wc = [o.matrix_world @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8) for o in wheels]
rad = max(o.dimensions.x, o.dimensions.z) / 2
centre = sum(wc, Vector()) / len(wc)
ground_z = min(p.z for p in wc) - rad
hl = [o for o in body if o.name.startswith('HL_Lens')]
front_dir = ((hl[0].matrix_world.translation if hl else Vector((1, 0, 0))) - centre); front_dir.z = 0
ax = 'X' if abs(front_dir.x) > abs(front_dir.y) else 'Y'
# rotation that turns the front to -Y
ang = math.atan2(front_dir.y, front_dir.x)                # current heading of the front
R = Matrix.Rotation(-math.pi / 2 - ang, 4, 'Z')
T = R @ Matrix.Translation(Vector((-centre.x, -centre.y, -ground_z)))
for o in meshes: o.matrix_world = T @ o.matrix_world
C.view_layer.update()
def join(lst, name):
    for o in bpy.data.objects: o.select_set(False)
    for o in lst: o.select_set(True)
    C.view_layer.objects.active = lst[0]; bpy.ops.object.join(); o = C.active_object; o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); return o
for o in cut: bpy.data.objects.remove(o, do_unlink=True)
B = join(body, NAME + '_Body')
info = {'name': NAME, 'radius': round(rad, 4), 'wheels': {}, 'width': 0, 'length': 0}
for w in wheels:
    p = (w.matrix_world @ (sum((Vector(b) for b in w.bound_box), Vector()) / 8))
    info['wheels'][w.name[-2:]] = [round(p.x, 4), round(p.y, 4), round(p.z, 4)]
# one wheel, centred at its own origin (the left ones are mirrored in the game)
w0 = [w for w in wheels if w.name.endswith('FL')][0]
p0 = (w0.matrix_world @ (sum((Vector(b) for b in w0.bound_box), Vector()) / 8))
for o in bpy.data.objects: o.select_set(False)
w0.data = w0.data.copy(); w0.select_set(True); C.view_layer.objects.active = w0; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
w0.data.transform(Matrix.Translation(-p0)); w0.name = NAME + '_Wheel'
info['wheel_side'] = 'left' if p0.x < 0 else 'right'
for w in wheels:
    if w is not w0: bpy.data.objects.remove(w, do_unlink=True)
if sw:
    S = join(sw, NAME + '_Steer'); pc = sum((S.matrix_world @ Vector(b) for b in S.bound_box), Vector()) / 8
    S.data.transform(Matrix.Translation(-pc)); info['steer'] = [round(pc.x, 4), round(pc.y, 4), round(pc.z, 4)]
bb = [B.matrix_world @ Vector(b) for b in B.bound_box]
info['length'] = round(max(p.y for p in bb) - min(p.y for p in bb), 3); info['width'] = round(max(p.x for p in bb) - min(p.x for p in bb), 3); info['height'] = round(max(p.z for p in bb), 3)
info['min'] = [round(min(p.x for p in bb), 3), round(min(p.y for p in bb), 3), round(min(p.z for p in bb), 3)]; info['max'] = [round(max(p.x for p in bb), 3), round(max(p.y for p in bb), 3), round(max(p.z for p in bb), 3)]
# driver's seat: the front seat cushion on the left
seats = [o for o in bpy.data.objects if o.name.startswith('SeatCushion')]
info['materials'] = sorted({s.material.name for o in [B, w0] for s in o.material_slots if s.material})
for part, file in [(B, 'body'), (w0, 'wheel')] + ([(bpy.data.objects[NAME + '_Steer'], 'steer')] if sw else []):
    for o in bpy.data.objects: o.select_set(False)
    part.select_set(True); C.view_layer.objects.active = part
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{NAME}_{file}.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True, export_materials='EXPORT')
json.dump(info, open(f'{OUT}/{NAME}.json', 'w'), indent=1)
print('CAR OK', json.dumps(info))
