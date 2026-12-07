# A compact 9 mm service pistol (polymer frame, steel slide), modelled in Blender and exported for the game.
# Origin = where the hand grips it (web of the hand under the slide's back); barrel points along Blender -Y (game +Z), up +Z.
# Runs inside an open Blender (scene "Weapons") so the build can be watched, or with -b.  Output: <out>/pistol.glb + pistol.json
import bpy, bmesh, math, json, os, sys
from mathutils import Vector, Matrix
out = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else os.path.expanduser('~/Games/LumenNYC/game_data/weapons')
os.makedirs(out, exist_ok=True)
sc = bpy.data.scenes.get('Weapons') or bpy.data.scenes.new('Weapons')
if bpy.context.window: bpy.context.window.scene = sc
for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
col = sc.collection
mm = 0.001

def mat(name, base, metal, rough, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    return m
M_SLIDE = mat('Gun_Slide', (0.045, 0.047, 0.05), 0.85, 0.32)
M_FRAME = mat('Gun_Polymer', (0.03, 0.03, 0.032), 0.0, 0.62)
M_BARREL = mat('Gun_Barrel', (0.32, 0.3, 0.27), 0.95, 0.25)
M_SIGHT = mat('Gun_Sight', (0.9, 0.9, 0.85), 0.0, 0.4)

def box(name, size, loc, m, bev=0.8, segs=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    if bev > 0:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bev * mm; b.segments = segs; b.limit_method = 'ANGLE'
    o.data.materials.append(m); return o

def apply_all(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)

def cut(o, cutter):
    b = o.modifiers.new('cut', 'BOOLEAN'); b.object = cutter; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'
    apply_all(o); bpy.data.objects.remove(cutter, do_unlink=True)

# dimensions (mm): slide 187 x 25.5 x 30, grip angle 22 deg
L, W, H = 187, 25.5, 30
sy0 = -150                                  # front of slide (muzzle) at y = -150 mm from the grip point
slide = box('Slide', (W * mm, L * mm, H * mm), (0, (sy0 + L / 2) * mm, 28 * mm), M_SLIDE, 1.6, 3)
apply_all(slide)
# taper the top edges of the slide
bm = bmesh.new(); bm.from_mesh(slide.data)
for v in bm.verts:
    if v.co.z > 38 * mm: v.co.x *= 0.82
bm.to_mesh(slide.data); bm.free()
# ejection port
port = box('port', (14 * mm, 44 * mm, 10 * mm), (8 * mm, -38 * mm, 42 * mm), M_SLIDE, 0); cut(slide, port)
# rear and front cocking serrations
for i in range(8):
    for side in (-1, 1):
        s = box('ser', (2.4 * mm, 1.3 * mm, 22 * mm), (side * W / 2 * mm, (28 + i * 3.6) * mm, 30 * mm), M_SLIDE, 0); s.rotation_euler.x = math.radians(-8)
        bpy.ops.object.transform_apply(rotation=True); cut(slide, s)
# muzzle bore and barrel crown
bpy.ops.mesh.primitive_cylinder_add(radius=6.2 * mm, depth=10 * mm, location=(0, sy0 * mm + 2 * mm, 28 * mm), rotation=(math.pi / 2, 0, 0))
barrel = bpy.context.object; barrel.name = 'Barrel'; barrel.data.materials.append(M_BARREL)
bpy.ops.mesh.primitive_cylinder_add(radius=4.6 * mm, depth=16 * mm, location=(0, sy0 * mm, 28 * mm), rotation=(math.pi / 2, 0, 0))
cut(barrel, bpy.context.object)
# sights
box('SightF', (3.4 * mm, 5 * mm, 5.5 * mm), (0, (sy0 + 8) * mm, 45 * mm), M_SLIDE, 0.4)
box('SightFdot', (1.8 * mm, 0.6 * mm, 1.8 * mm), (0, (sy0 + 5.4) * mm, 46 * mm), M_SIGHT, 0)
rs = box('SightR', (21 * mm, 7 * mm, 6 * mm), (0, 30 * mm, 45 * mm), M_SLIDE, 0.6)
notch = box('notch', (3.6 * mm, 12 * mm, 6 * mm), (0, 30 * mm, 48 * mm), M_SLIDE, 0); cut(rs, notch)
for x in (-5.5, 5.5): box('SightRdot', (1.8 * mm, 0.6 * mm, 1.8 * mm), (x * mm, 26.4 * mm, 46 * mm), M_SIGHT, 0)

# frame: dust cover under the slide + accessory rail, then the grip raked back 22 degrees
frame = box('Frame', (24 * mm, 120 * mm, 16 * mm), (0, -72 * mm, 7 * mm), M_FRAME, 1.4, 3)
rail = box('Rail', (20 * mm, 40 * mm, 8 * mm), (0, -118 * mm, -2 * mm), M_FRAME, 0.8)
for i in range(3): cut(rail, box('rs', (22 * mm, 4 * mm, 3 * mm), (0, (-128 + i * 10) * mm, -5 * mm), M_FRAME, 0))
grip = box('Grip', (29 * mm, 52 * mm, 104 * mm), (0, 4 * mm, -46 * mm), M_FRAME, 3.0, 4)
apply_all(grip)
bm = bmesh.new(); bm.from_mesh(grip.data)
for v in bm.verts:
    t = (v.co.z + 98 * mm) / (104 * mm)       # 0 bottom .. 1 top
    v.co.x *= 0.86 + 0.14 * math.sin(t * math.pi)          # palm swell
    if v.co.y < -10 * mm and v.co.z < -10 * mm:            # finger grooves on the front strap
        v.co.y += 2.2 * mm * abs(math.sin((v.co.z / mm + 98) / 104 * 3 * math.pi))
bm.to_mesh(grip.data); bm.free()
grip.rotation_euler.x = math.radians(-22); grip.location.y += 14 * mm
bpy.ops.object.transform_apply(location=False, rotation=True)
# grip texture: a fine stipple via a noise displacement baked into the mesh
sub = grip.modifiers.new('sub', 'SUBSURF'); sub.levels = 1
tx = bpy.data.textures.get('stipple') or bpy.data.textures.new('stipple', 'CLOUDS'); tx.noise_scale = 0.0012
d = grip.modifiers.new('disp', 'DISPLACE'); d.texture = tx; d.strength = 0.00035; apply_all(grip)
# beavertail, trigger guard, trigger, mag well and baseplate, slide stop, takedown
box('Beaver', (22 * mm, 16 * mm, 10 * mm), (0, 30 * mm, 6 * mm), M_FRAME, 3)
bpy.ops.mesh.primitive_torus_add(major_radius=17 * mm, minor_radius=3.0 * mm, location=(0, -34 * mm, -8 * mm), rotation=(0, math.pi / 2, 0))
tg = bpy.context.object; tg.name = 'Guard'; tg.data.materials.append(M_FRAME); tg.scale = (1, 1.25, 1.0); bpy.ops.object.transform_apply(scale=True)
cut(tg, box('gcut', (40 * mm, 60 * mm, 30 * mm), (0, -30 * mm, 12 * mm), M_FRAME, 0))
trig = box('Trigger', (6 * mm, 5 * mm, 20 * mm), (0, -30 * mm, -10 * mm), M_FRAME, 1.5); trig.rotation_euler.x = math.radians(14)
box('MagBase', (30 * mm, 40 * mm, 7 * mm), (0, 28 * mm, -100 * mm), M_FRAME, 2.0).rotation_euler.x = math.radians(-22)
box('SlideStop', (2 * mm, 16 * mm, 4 * mm), (-13 * mm, -10 * mm, 14 * mm), M_SLIDE, 0.6)
box('Takedown', (2 * mm, 10 * mm, 3 * mm), (-12.5 * mm, -40 * mm, 12 * mm), M_SLIDE, 0.5)

for o in sc.objects:
    if o.type == 'MESH':
        for m in list(o.modifiers): 
            bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=m.name)
        o.data.shade_smooth_by_angle(angle=math.radians(35)) if hasattr(o.data, 'shade_smooth_by_angle') else None
# group: everything except the slide is the frame; the slide is its own object so the game can cycle it on each shot
meshes = [o for o in sc.objects if o.type == 'MESH']
frame_parts = [o for o in meshes if o.data.materials and o.data.materials[0].name in ('Gun_Polymer',)]
slide_parts = [o for o in meshes if o not in frame_parts]
def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); objs[0].name = name; return objs[0]
fr = join(frame_parts, 'PistolFrame'); sl = join(slide_parts, 'PistolSlide')
for o in (fr, sl):
    o.select_set(True)
bpy.ops.object.select_all(action='SELECT')
tris = sum(len(p.vertices) - 2 for o in (fr, sl) for p in o.data.polygons)
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'pistol.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
json.dump({'muzzle': [0, sy0 * mm - 0.006, 0.028], 'eject': [0.012, -0.038, 0.042], 'sight': [0, 0.026, 0.047], 'tris': tris,
           'mag': 17, 'rpm': 420, 'damage': 34}, open(os.path.join(out, 'pistol.json'), 'w'))
if bpy.context.window:
    for a in bpy.context.window.screen.areas:
        if a.type == 'VIEW_3D':
            with bpy.context.temp_override(area=a, region=[r for r in a.regions if r.type == 'WINDOW'][0]):
                bpy.ops.view3d.view_all()
print('PISTOL', tris)
