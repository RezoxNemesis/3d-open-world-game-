# Vikas's lab: the basement workshop where he built the web shooter. A brick-walled room (12 x 9 m, 3.4 m high) with a
# polished concrete floor, steel beams, two workbenches covered in parts, a computer desk with three glowing screens, shelves,
# a whiteboard of web-fluid formulas, a test dummy, pendant lamps and the stairs up to the street door.
# Output: <out>/lab.glb (+ lab.json with the door, spawn and light positions). Origin = floor centre, +Y = into the room.
import bpy, bmesh, math, json, os, sys, random
from mathutils import Vector, Matrix
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.expanduser(args[0]) if args else os.path.expanduser('~/Games/LumenNYC/game_data/interiors')
TEX = os.path.expanduser(args[1]) if len(args) > 1 else os.path.expanduser('~/Games/LumenNYC/game_data/tex')
os.makedirs(OUT, exist_ok=True)
rng = random.Random(7)
sc = bpy.data.scenes.get('Lab') or bpy.data.scenes.new('Lab')
if bpy.context.window: bpy.context.window.scene = sc
for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)

def img(n):
    p = f'{TEX}/{n}'
    return bpy.data.images.load(p, check_existing=True) if os.path.exists(p) else None
def mat(name, col, rough=0.6, metal=0.0, tex=None, emit=None, scale=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if tex:
        im = img(tex)
        if im:
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 4.0
    return m
BRICK = mat('Lab_Brick', (0.5, 0.28, 0.2), 0.9, tex='brick_d.jpg')
CONC = mat('Lab_Floor', (0.42, 0.42, 0.42), 0.35, tex='plaster_d.jpg')
CEIL = mat('Lab_Ceiling', (0.25, 0.25, 0.26), 0.9)
STEEL = mat('Lab_Steel', (0.18, 0.19, 0.2), 0.45, 0.85)
WOOD = mat('Lab_Wood', (0.45, 0.3, 0.17), 0.7, tex='wood_d.jpg')
DARK = mat('Lab_Dark', (0.03, 0.03, 0.035), 0.5)
SCREEN = mat('Lab_Screen', (0.05, 0.2, 0.3), 0.2, emit=(0.15, 0.55, 0.9))
CODE = mat('Lab_Code', (0.05, 0.25, 0.1), 0.2, emit=(0.2, 0.9, 0.35))
WHITE = mat('Lab_Board', (0.92, 0.92, 0.9), 0.3)
INK = mat('Lab_Ink', (0.05, 0.1, 0.4), 0.4)
RED = mat('Lab_Red', (0.6, 0.06, 0.05), 0.4, 0.3)
LAMP = mat('Lab_LampLight', (1.0, 0.9, 0.7), 0.2, emit=(1.0, 0.85, 0.6))
WEB = mat('Lab_Web', (0.85, 0.87, 0.9), 0.3, 0.2)
BRASS = mat('Lab_Brass', (0.7, 0.55, 0.25), 0.3, 1.0)
parts = []
def box(size, loc, m, bev=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.scale = size
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    if bev:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 2; bpy.ops.object.modifier_apply(modifier='b')
    o.data.materials.append(m); parts.append(o); return o
def cyl(r, h, loc, m, rot=(0, 0, 0), v=24):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=v); o = bpy.context.object
    o.data.materials.append(m); parts.append(o); return o
def uv_box(o, s=0.5):
    # world-space box projection so the brick/concrete pictures have the right size
    me = o.data; uvl = me.uv_layers.active or me.uv_layers.new()
    for poly in me.polygons:
        n = poly.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = o.matrix_world @ me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = ((co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y))
            uvl.data[li].uv = (uvl.data[li].uv[0] * s, uvl.data[li].uv[1] * s)
W, D, H = 12.0, 9.0, 3.4
# shell: floor, ceiling, four walls (inward), thickness 0.3
for o in [box((W, D, 0.2), (0, D / 2, -0.1), CONC), box((W, D, 0.2), (0, D / 2, H + 0.1), CEIL),
          box((0.3, D, H), (-W / 2 - 0.15, D / 2, H / 2), BRICK), box((0.3, D, H), (W / 2 + 0.15, D / 2, H / 2), BRICK),
          box((W, 0.3, H), (0, D + 0.15, H / 2), BRICK), box((W, 0.3, H), (0, -0.15, H / 2), BRICK)]:
    uv_box(o, 0.4)
# steel beams and a column
for y in (2.5, 6.0): box((W, 0.2, 0.3), (0, y, H - 0.15), STEEL)
box((0.25, 0.25, H), (1.5, 4.5, H / 2), STEEL)
# stairs up to the street door (back-left corner)
for i in range(12): box((1.2, 0.28, 0.2 + i * 0.27), (-W / 2 + 0.75, 0.5 + i * 0.28, (0.2 + i * 0.27) / 2), mat('Lab_Step', (0.3, 0.3, 0.3), 0.7))
box((0.05, 3.4, 0.05), (-W / 2 + 1.38, 2.1, 1.9), STEEL, rot=(math.atan2(3.2, 3.4), 0, 0))
# workbench 1 (right wall): top, legs, vice, parts, the web shooter prototype
def bench(x, y, rot=0):
    box((2.6, 0.9, 0.06), (x, y, 0.92), WOOD, 0.005)
    for dx in (-1.2, 1.2):
        for dy in (-0.38, 0.38): box((0.06, 0.06, 0.9), (x + dx, y + dy, 0.45), STEEL)
    box((2.5, 0.85, 0.03), (x, y, 0.25), WOOD)
    for k in range(10):
        box((rng.uniform(0.05, 0.25), rng.uniform(0.05, 0.2), rng.uniform(0.02, 0.12)), (x + rng.uniform(-1.1, 1.1), y + rng.uniform(-0.3, 0.3), 0.97), rng.choice([STEEL, DARK, BRASS, RED]))
bench(W / 2 - 1.2, 6.5); bench(W / 2 - 1.2, 3.0)
# the web shooter on bench 1: wrist band, cartridge, nozzle
cyl(0.045, 0.09, (W / 2 - 1.4, 6.4, 1.0), STEEL, rot=(0, math.pi / 2, 0)); cyl(0.018, 0.06, (W / 2 - 1.33, 6.4, 1.05), BRASS, rot=(0, math.pi / 2, 0))
cyl(0.02, 0.12, (W / 2 - 1.6, 6.55, 0.99), mat('Lab_Fluid', (0.7, 0.8, 0.95), 0.05, emit=(0.3, 0.45, 0.7)), rot=(0, math.pi / 2, 0))
# computer desk with three screens against the back wall
box((2.8, 0.8, 0.05), (-1.5, D - 0.6, 0.76), DARK, 0.005)
for dx in (-1.3, 1.3): box((0.05, 0.7, 0.75), (-1.5 + dx, D - 0.6, 0.375), STEEL)
for i, dx in enumerate((-0.95, 0.0, 0.95)):
    box((0.9, 0.04, 0.52), (-1.5 + dx, D - 0.85, 1.12), DARK, 0.005, rot=(0, 0, (i - 1) * -0.25))
    box((0.84, 0.01, 0.46), (-1.5 + dx * 0.99, D - 0.875, 1.12), CODE if i == 1 else SCREEN, rot=(0, 0, (i - 1) * -0.25))
box((0.45, 0.15, 0.02), (-1.5, D - 0.4, 0.79), DARK)
# office chair
cyl(0.25, 0.08, (-1.5, D - 1.5, 0.48), DARK); box((0.45, 0.06, 0.55), (-1.5, D - 1.25, 0.85), DARK, 0.02); cyl(0.03, 0.45, (-1.5, D - 1.5, 0.22), STEEL)
# whiteboard on the left wall with formulas (ink strokes)
box((0.03, 2.4, 1.2), (-W / 2 + 0.02, 6.0, 1.7), WHITE)
for k in range(14):
    box((0.01, rng.uniform(0.3, 1.0), 0.02), (-W / 2 + 0.04, 6.0 + rng.uniform(-0.8, 0.6), 1.25 + k * 0.06), INK)
# shelves with boxes and jars along the back wall right side
for z in (0.5, 1.1, 1.7, 2.3):
    box((2.4, 0.45, 0.04), (3.2, D - 0.3, z), WOOD)
    for k in range(6): box((rng.uniform(0.2, 0.4), 0.35, rng.uniform(0.15, 0.4)), (3.2 + rng.uniform(-1.0, 1.0), D - 0.3, z + 0.12), rng.choice([WOOD, DARK, RED, STEEL]))
for dx in (-1.15, 1.15): box((0.05, 0.45, 2.5), (3.2 + dx, D - 0.3, 1.25), STEEL)
# training dummy with web strands
cyl(0.2, 1.1, (0.5, 3.0, 1.15), DARK); bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(0.5, 3.0, 1.85)); o = bpy.context.object; o.data.materials.append(DARK); parts.append(o)
cyl(0.25, 0.08, (0.5, 3.0, 0.04), STEEL)
for k in range(9):
    a = rng.uniform(0, math.tau); b = (0.5 + math.cos(a) * 1.6, 3.0 + math.sin(a) * 1.6, rng.uniform(0.2, 3.3))
    p0 = Vector((0.5, 3.0, rng.uniform(1.0, 1.8))); p1 = Vector(b); d = p1 - p0
    o = cyl(0.006, d.length, (p0 + p1) / 2, WEB, v=5); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
# pendant lamps
lights = []
for (x, y) in ((-3.0, 3.0), (3.0, 3.0), (-3.0, 6.5), (3.0, 6.5), (0.0, 4.8)):
    cyl(0.008, 0.6, (x, y, H - 0.3), DARK, v=6)
    bpy.ops.mesh.primitive_cone_add(radius1=0.22, radius2=0.06, depth=0.2, location=(x, y, H - 0.65)); o = bpy.context.object; o.data.materials.append(DARK); parts.append(o)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(x, y, H - 0.73)); o = bpy.context.object; o.data.materials.append(LAMP); parts.append(o)
    lights.append([x, y, H - 0.8])
# one object for the game
for o in bpy.context.view_layer.objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); lab = bpy.context.object; lab.name = 'Lab'
bpy.ops.export_scene.gltf(filepath=f'{OUT}/lab.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
json.dump({'size': [W, D, H], 'spawn': [-3.9, 1.3, 0.05], 'exit': [-W / 2 + 0.75, 0.8, 0.0], 'desk': [-1.5, D - 1.5, 0],
           'lights': lights, 'screens': [[-1.5, D - 0.9, 1.12]]}, open(f'{OUT}/lab.json', 'w'), indent=1)
if bpy.context.window:
    for a in bpy.context.window.screen.areas:
        if a.type == 'VIEW_3D':
            s = a.spaces[0]; s.shading.type = 'MATERIAL'; r = s.region_3d
            r.view_location = (0, D / 2, 1.2); r.view_distance = 16; r.view_rotation = __import__('mathutils').Euler((1.1, 0, 2.6)).to_quaternion()
print('LAB OK', len(parts))
