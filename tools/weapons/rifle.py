# A carbine (M4-style, 14.5" barrel): upper and lower receiver, free-float handguard with rails, barrel and flash hider,
# pistol grip, curved 30-round magazine, collapsible stock, flip-up sights, a red-dot optic. Origin = where the right hand
# grips it; barrel along Blender -Y (game +Z), up +Z. Output: <out>/rifle.glb + rifle.json (muzzle, support hand, sight).
import bpy, bmesh, math, json, os, sys
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else os.path.expanduser('~/Games/LumenNYC/game_data/weapons')
os.makedirs(out, exist_ok=True)
sc = bpy.data.scenes.get('Weapons') or bpy.data.scenes.new('Weapons')
if bpy.context.window: bpy.context.window.scene = sc
for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
mm = 0.001
def mat(name, base, metal, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    return m
ANOD = mat('Rifle_Anodized', (0.035, 0.036, 0.038), 0.6, 0.45)
POLY = mat('Rifle_Polymer', (0.03, 0.03, 0.03), 0.0, 0.65)
STEEL = mat('Rifle_Steel', (0.08, 0.08, 0.085), 0.9, 0.3)
GLASS = mat('Rifle_Lens', (0.25, 0.05, 0.03), 0.3, 0.05)
parts = []
def box(size, loc, m, bev=1.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[v * mm for v in loc], rotation=rot); o = bpy.context.object
    o.scale = [v * mm for v in size]; bpy.ops.object.transform_apply(scale=True, rotation=True)
    if bev:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev * mm; b.segments = 2; b.limit_method = 'ANGLE'; bpy.ops.object.modifier_apply(modifier='b')
    o.data.materials.append(m); parts.append(o); return o
def cyl(r, h, loc, m, v=20, rot=(math.pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r * mm, depth=h * mm, location=[x * mm for x in loc], rotation=rot, vertices=v)
    o = bpy.context.object; o.data.materials.append(m); parts.append(o); return o
# y: negative = forward. Grip point at origin.
box((24, 190, 28), (0, -40, 30), ANOD, 2.0)                    # upper receiver
box((22, 150, 26), (0, -10, 8), ANOD, 2.0)                     # lower receiver
box((26, 220, 30), (0, -245, 30), ANOD, 3.0)                   # handguard
for i in range(22): box((27, 4, 3), (0, -140 - i * 9.5, 46), ANOD, 0)        # top rail teeth
for s in (-1, 1):
    for i in range(10): box((3, 14, 8), (s * 13.5, -165 - i * 18, 30), POLY, 0.5)   # side slots
cyl(7.5, 140, (0, -425, 31), STEEL)                            # barrel past the handguard
cyl(11, 50, (0, -505, 31), STEEL, 6)                           # flash hider
box((20, 34, 50), (0, 8, -22), POLY, 3.0, rot=(math.radians(-18), 0, 0))       # pistol grip
box((8, 22, 26), (0, -40, -6), ANOD, 1.0)                     # trigger guard area
# curved magazine
mag = box((22, 60, 160), (0, -82, -70), POLY, 2.0, rot=(math.radians(-14), 0, 0))
bpy.context.view_layer.objects.active = mag
sb = mag.modifiers.new('bend', 'SIMPLE_DEFORM'); sb.deform_method = 'BEND'; sb.angle = math.radians(-22); sb.deform_axis = 'X'
bpy.ops.object.modifier_apply(modifier='bend')
# stock: buffer tube + collapsible stock body
cyl(15, 120, (0, 120, 24), ANOD)
box((34, 110, 72), (0, 190, 8), POLY, 4.0)
box((36, 18, 90), (0, 248, 0), POLY, 3.0)                     # butt pad
# charging handle, ejection port cover, forward assist
box((30, 14, 8), (0, 50, 46), ANOD, 1.0)
box((2, 50, 14), (12.5, -50, 32), STEEL, 0.5)
cyl(5, 14, (12, -5, 40), ANOD, 12, rot=(0, math.pi / 2, 0))
# optic: red dot on the top rail
cyl(16, 46, (0, -70, 72), ANOD, 24); box((24, 40, 14), (0, -70, 52), ANOD, 1.5)
cyl(13, 2, (0, -94, 72), GLASS, 24); cyl(13, 2, (0, -46, 72), GLASS, 24)
box((10, 8, 22), (0, -320, 58), ANOD, 1.0)                    # flip-up front sight
for o in bpy.context.view_layer.objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); R = bpy.context.object; R.name = 'Rifle'
tris = sum(len(p.vertices) - 2 for p in R.data.polygons)
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'rifle.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True)
# game frame: Blender (x, y, z) -> (x, z, -y)
json.dump({'muzzle': [0, 0.031, 0.53], 'support': [0, 0.012, 0.22], 'sight': [0, 0.072, 0.07], 'eject': [0.012, 0.032, 0.05],
           'stock': [0, 0.02, -0.25], 'tris': tris, 'mag': 30, 'rpm': 750, 'damage': 32, 'auto': True}, open(os.path.join(out, 'rifle.json'), 'w'))
if bpy.context.window:
    for a in bpy.context.window.screen.areas:
        if a.type == 'VIEW_3D':
            r = a.spaces[0].region_3d; r.view_location = (0, -0.12, 0.0); r.view_distance = 1.3
            r.view_rotation = __import__('mathutils').Euler((1.35, 0, -1.9)).to_quaternion()
print('RIFLE', tris)
