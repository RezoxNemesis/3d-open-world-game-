# Lumen City NYC: street and roof props modelled in Blender for the game (exported one .glb each into <out>/props/).
#   blender -b --python tools/props/props.py -- <out dir> <texture dir>
# Each prop is one object (several materials) so the game can instance it. Blender units = metres, Z up, front = +Y.
import bpy, bmesh, math, os, sys, random
import numpy as np
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.expanduser(argv[0]) + '/props'; TEX = os.path.expanduser(argv[1]); os.makedirs(OUT, exist_ok=True)
random.seed(4)

def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
def mat(name, col, rough=0.6, metal=0.0, img=None, alpha=False, emit=None):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if img:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(img, check_existing=True) if isinstance(img, str) else img
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        if alpha: nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.0
    return m
def obj_from_bm(bm, name, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.data.materials.append(m); return o
def cyl(name, m, r1, r2, h, seg=16, loc=(0, 0, 0), rot=None, cap=True):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h / 2))
    if rot: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=rot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc); return obj_from_bm(bm, name, m)
def boxo(name, m, size, loc=(0, 0, 0), rot=None, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=2, affect='EDGES')
    if rot: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=rot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc); o = obj_from_bm(bm, name, m)
    for p in o.data.polygons: p.use_smooth = False
    return o
def tube_path(name, m, pts, r, seg=8):
    # a tube along points (list of Vector)
    bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0)); a = d.cross(up).normalized(); b = d.cross(a).normalized()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([bm.verts.new(p + (a * math.cos(t) + b * math.sin(t)) * rr) for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
    for k in range(len(rings) - 1):
        for s in range(seg): bm.faces.new((rings[k][s], rings[k][(s + 1) % seg], rings[k + 1][(s + 1) % seg], rings[k + 1][s]))
    return obj_from_bm(bm, name, m)
def join(objs, name):
    for o in bpy.data.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); o = bpy.context.active_object; o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o
def export(o, file):
    for x in bpy.data.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{file}', export_format='GLB', use_selection=True, export_yup=True, export_apply=True, export_materials='EXPORT', export_image_format='AUTO', export_jpeg_quality=85)
    print('PROP', file, len(o.data.polygons))
def T(n): p = f'{TEX}/{n}'; return p if os.path.exists(p) else None

steel = lambda: mat('Steel_Grey', (0.32, 0.33, 0.34), 0.45, 0.7)
dark = lambda: mat('Steel_Dark', (0.06, 0.065, 0.07), 0.5, 0.6)

# ---------------------------------------------------------------- NYC rooftop water tower
reset()
wood = mat('Cedar', (0.42, 0.3, 0.2), 0.85, 0.0, T('wood_d.jpg'))
parts = []
R, Ht, base = 2.3, 5.2, 3.6
# legs on a steel frame
for a in range(6):
    ang = a / 6 * 2 * math.pi; x, y = math.cos(ang) * R * 0.8, math.sin(ang) * R * 0.8
    parts.append(cyl(f'leg{a}', steel(), 0.11, 0.11, base, 8, (x, y, 0)))
for z in (0.9, 2.4):
    for a in range(6):
        a0 = a / 6 * 2 * math.pi; a1 = (a + 1) / 6 * 2 * math.pi
        p0 = Vector((math.cos(a0) * R * 0.8, math.sin(a0) * R * 0.8, z)); p1 = Vector((math.cos(a1) * R * 0.8, math.sin(a1) * R * 0.8, z + 1.2))
        parts.append(tube_path(f'br{a}{z}', steel(), [p0, p1], 0.035, 6))
parts.append(cyl('deck', steel(), R * 1.02, R * 1.02, 0.25, 24, (0, 0, base)))
# the tank: staves (slightly tapered), steel hoops, a conical roof with a finial
tank = cyl('tank', wood, R, R * 0.93, Ht, 40, (0, 0, base + 0.25), cap=False)
# stave seams in the UVs: cylinder UV is fine for the wood picture
parts.append(tank)
for k in range(9):
    z = base + 0.45 + k * (Ht - 0.6) / 8; rr = R - (R - R * 0.93) * (z - base) / Ht + 0.03
    parts.append(cyl(f'h{k}', dark(), rr, rr, 0.06, 40, (0, 0, z), cap=False))     # steel hoop (open band: 80 triangles)
roof = cyl('roof', mat('Roof_Tar', (0.12, 0.12, 0.12), 0.9), R * 1.05, 0.15, 1.9, 40, (0, 0, base + 0.25 + Ht))
parts.append(roof); parts.append(cyl('fin', dark(), 0.12, 0.02, 0.7, 8, (0, 0, base + Ht + 2.1)))
# ladder
for s in (-0.22, 0.22): parts.append(cyl(f'lr{s}', steel(), 0.025, 0.025, base + Ht, 6, (R + 0.25, s, 0)))
for k in range(int((base + Ht) / 0.35)): parts.append(cyl(f'rung{k}', steel(), 0.015, 0.015, 0.44, 5, (R + 0.25, -0.22, k * 0.35 + 0.3), Matrix.Rotation(math.pi / 2, 4, 'X')))
export(join(parts, 'WaterTower'), 'water_tower.glb')

# ---------------------------------------------------------------- rooftop units (3 kinds)
for k in range(3):
    reset(); body = mat('HVAC_Metal', (0.7, 0.7, 0.68), 0.55, 0.6)
    if k == 0:
        parts = [boxo('b', body, (3.2, 1.6, 1.4), (0, 0, 0.75), bevel=0.04), boxo('base', dark(), (3.4, 1.8, 0.1), (0, 0, 0.05))]
        for x in (-0.8, 0.8): parts.append(cyl('fan', dark(), 0.6, 0.6, 0.06, 24, (x, 0, 1.45))); parts.append(cyl('hub', steel(), 0.12, 0.12, 0.1, 12, (x, 0, 1.47)))
    elif k == 1:
        parts = [cyl('stack', body, 0.35, 0.35, 2.6, 16, (0, 0, 0)), cyl('cap', body, 0.55, 0.1, 0.4, 16, (0, 0, 2.7)), boxo('box', body, (1.2, 1.2, 1.0), (1.2, 0, 0.5), bevel=0.03)]
    else:
        parts = [boxo('hut', mat('Brick_Hut', (0.5, 0.3, 0.24), 0.9, 0, T('brick_d.jpg')), (3.0, 2.6, 2.8), (0, 0, 1.4)), boxo('door', dark(), (0.9, 0.05, 2.1), (0.6, -1.31, 1.05)),
                 boxo('slab', mat('Roof_Tar', (0.12, 0.12, 0.12), 0.9), (3.3, 2.9, 0.15), (0, 0, 2.85))]
    export(join(parts, f'HVAC{k}'), f'hvac_{k}.glb')

# ---------------------------------------------------------------- street lamp (NYC davit pole with a cobra-head luminaire)
reset()
pole = mat('Lamp_Pole', (0.22, 0.23, 0.24), 0.5, 0.7)
parts = [cyl('base', pole, 0.22, 0.17, 1.0, 8, (0, 0, 0)), cyl('shaft', pole, 0.11, 0.075, 8.2, 12, (0, 0, 1.0))]
arm_pts = [Vector((0, 0, 9.0)), Vector((0, 0.3, 9.45)), Vector((0, 0.9, 9.7)), Vector((0, 1.8, 9.75))]
parts.append(tube_path('arm', pole, arm_pts, 0.055, 10))
head = boxo('head', pole, (0.38, 0.85, 0.16), (0, 2.05, 9.72), bevel=0.06)
parts.append(head)
lens = boxo('lens', mat('Lamp_Light', (1.0, 0.92, 0.75), 0.2, 0, emit=(1.0, 0.82, 0.55)), (0.3, 0.68, 0.03), (0, 2.08, 9.63))
parts.append(lens)
parts.append(boxo('sign', mat('Sign_Green', (0.05, 0.3, 0.12), 0.4, 0.2), (0.05, 0.9, 0.18), (0, 0.45, 3.3)))
export(join(parts, 'Lamp'), 'lamp.glb')

# ---------------------------------------------------------------- traffic signal: pole on the corner, mast arm over the road, three heads
reset()
parts = [cyl('base', pole, 0.25, 0.2, 0.8, 8), cyl('shaft', pole, 0.14, 0.12, 6.0, 12, (0, 0, 0.8))]
parts.append(tube_path('mast', pole, [Vector((0, 0, 6.2)), Vector((4.0, 0, 6.3)), Vector((8.0, 0, 6.35))], 0.08, 10))
yellow = mat('Signal_Yellow', (0.78, 0.6, 0.08), 0.45, 0.2)
for x in (3.6, 7.2):
    parts.append(boxo(f'h{x}', yellow, (0.36, 0.3, 1.05), (x, 0, 5.6), bevel=0.03))
    for k, c in enumerate([(0.9, 0.1, 0.05), (0.9, 0.6, 0.05), (0.1, 0.8, 0.3)]):
        parts.append(cyl(f'l{x}{k}', mat(f'Signal_{k}', tuple(v * 0.3 for v in c), 0.2, 0, emit=tuple(v * (1.0 if k == 0 else 0.15) for v in c)), 0.12, 0.12, 0.04, 16, (x, -0.16, 5.95 - k * 0.32), Matrix.Rotation(math.pi / 2, 4, 'X')))
        parts.append(cyl(f'v{x}{k}', dark(), 0.15, 0.15, 0.16, 12, (x, -0.16, 6.04 - k * 0.32), Matrix.Rotation(math.pi / 2, 4, 'X'), cap=False))
# pedestrian signal and a street name sign
parts.append(boxo('ped', dark(), (0.35, 0.3, 0.45), (0.25, 0, 3.1), bevel=0.02))
parts.append(boxo('name', mat('Sign_Green', (0.05, 0.3, 0.12), 0.4, 0.2), (2.2, 0.04, 0.32), (1.4, 0, 6.85)))
export(join(parts, 'TrafficLight'), 'traffic_light.glb')

# ---------------------------------------------------------------- fire hydrant
reset()
red = mat('Hydrant', (0.55, 0.06, 0.04), 0.45, 0.3)
parts = [cyl('b', red, 0.16, 0.14, 0.62, 16), cyl('top', red, 0.15, 0.05, 0.14, 16, (0, 0, 0.62)), cyl('flange', red, 0.2, 0.2, 0.06, 16, (0, 0, 0.0))]
for a in (0, math.pi):
    parts.append(cyl(f'n{a}', red, 0.06, 0.06, 0.12, 12, (math.cos(a) * 0.14, 0, 0.42), Matrix.Rotation(math.pi / 2, 4, 'Y')))
parts.append(cyl('front', red, 0.08, 0.08, 0.1, 12, (0, -0.14, 0.42), Matrix.Rotation(math.pi / 2, 4, 'X')))
export(join(parts, 'Hydrant'), 'hydrant.glb')

# ---------------------------------------------------------------- street trees (London plane, honey locust, pin oak) with leaf cards
def leaf_tex(name, col, seed):
    S = 512; rng = np.random.default_rng(seed); img = np.zeros((S, S, 4), np.float32)
    yy, xx = np.mgrid[0:S, 0:S] / S
    for _ in range(420):
        cx, cy = rng.uniform(0.08, 0.92, 2); r = rng.uniform(0.018, 0.04); ang = rng.uniform(0, math.pi)
        dx, dy = xx - cx, yy - cy; u = dx * math.cos(ang) + dy * math.sin(ang); v = -dx * math.sin(ang) + dy * math.cos(ang)
        m = (u / (r * 1.7)) ** 2 + (v / r) ** 2 < 1.0
        if ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) > 0.2: continue
        shade = rng.uniform(0.6, 1.15); img[m, :3] = np.array(col) * shade; img[m, 3] = 1.0
    im = bpy.data.images.new(name, S, S, alpha=True); im.pixels.foreach_set(img[::-1].ravel()); im.filepath_raw = f'{OUT}/{name}.png'; im.file_format = 'PNG'; im.save(); return im
REFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'refs', 'trees')
def ref_tex(name):
    # leaf / crown pictures cut out of the street-tree reference sheet (tools/refs/ref_trees.jpg) when present
    src = os.path.join(REFT, name + '.png')
    if not os.path.exists(src): return None
    import shutil; shutil.copy(src, f'{OUT}/{name}.png')
    return bpy.data.images.load(f'{OUT}/{name}.png')
bark = mat('Bark', (0.35, 0.3, 0.25), 0.95, 0, T('bark_d.jpg'))
for k, (col, H, crown) in enumerate([((0.16, 0.3, 0.06), 11.0, 4.6), ((0.24, 0.38, 0.08), 9.0, 3.8), ((0.12, 0.26, 0.07), 12.5, 4.2)]):
    reset(); rng = random.Random(10 + k)
    leaves = mat(f'Leaves{k}_ALPHA', (1, 1, 1), 0.7, 0, ref_tex(f'leaves{k}') or leaf_tex(f'leaves{k}', col, k), alpha=True)
    crown_m = mat(f'Crown{k}_ALPHA', (1, 1, 1), 0.7, 0, ref_tex(f'crown{k}'), alpha=True) if os.path.exists(os.path.join(REFT, f'crown{k}.png')) else leaves
    parts = []
    trunk_top = H * 0.42
    parts.append(tube_path('trunk', bark, [Vector((0, 0, 0)), Vector((0.05, 0.02, trunk_top * 0.5)), Vector((0.0, 0.08, trunk_top))], [0.22, 0.17, 0.13], 10))
    tips = []
    for b in range(7):
        ang = b / 7 * 2 * math.pi + rng.uniform(-0.3, 0.3); el = rng.uniform(0.6, 1.1)
        p0 = Vector((0, 0.08, trunk_top - rng.uniform(0, 1.2))); L = crown * rng.uniform(0.75, 1.05)
        d = Vector((math.cos(ang) * math.cos(el), math.sin(ang) * math.cos(el), math.sin(el)))
        p1 = p0 + d * L * 0.5 + Vector((0, 0, 0.4)); p2 = p0 + d * L
        parts.append(tube_path(f'br{b}', bark, [p0, p1, p2], [0.09, 0.06, 0.025], 7)); tips += [p1, p2]
        for s in range(3):
            q = p1.lerp(p2, rng.uniform(0.2, 0.9)); dd = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.2, 1))).normalized()
            parts.append(tube_path(f't{b}{s}', bark, [q, q + dd * crown * 0.35], [0.03, 0.01], 5)); tips.append(q + dd * crown * 0.35)
    # leaf clusters: crossed cards around every twig end, facing all ways
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap')
    centre = Vector((0, 0, trunk_top + crown * 0.55))
    for p in tips:
        for _ in range(4):
            c = p + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 0.8))) * crown * 0.25
            s = rng.uniform(1.4, 2.2); rot = Matrix.Rotation(rng.uniform(0, math.pi), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, 'X')
            vs = [bm.verts.new(c + rot @ Vector((x * s, 0, z * s))) for x, z in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))]
            f = bm.faces.new(vs)
            for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = (u, v)
    lo = obj_from_bm(bm, 'leaves', leaves)
    # leaves shade like a round crown: normals point out from the crown's centre
    me = lo.data; me.normals_split_custom_set_from_vertices([(v.co - centre).normalized() for v in me.vertices])
    parts.append(lo)
    export(join(parts, f'Tree{k}'), f'tree_{k}.glb')
    # the same tree for beyond 260 m: a bare trunk and three big crossed crown cards (about 20 triangles)
    reset(); far = [tube_path('trunk', bark, [Vector((0, 0, 0)), Vector((0.0, 0.05, trunk_top))], [0.2, 0.13], 5)]
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); c = Vector((0, 0, trunk_top + crown * 0.45)); s2 = crown * 2.3
    for a in range(3):
        rot = Matrix.Rotation(a * math.pi / 3, 3, 'Z')
        vs = [bm.verts.new(c + rot @ Vector((x * s2, 0, z * s2 * 0.8))) for x, z in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))]
        f = bm.faces.new(vs)
        for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = (u, v)
    lo = obj_from_bm(bm, 'crown', crown_m); me = lo.data
    me.normals_split_custom_set_from_vertices([((v.co - c) + Vector((0, 0, 1.5))).normalized() for v in me.vertices]); far.append(lo)
    export(join(far, f'TreeFar{k}'), f'tree_far_{k}.glb')
# ---------------------------------------------------------------- shop awnings (3 colours), 3 m wide (stretched in the game), out along +Y
for k, col in enumerate([(0.06, 0.22, 0.12), (0.42, 0.05, 0.06), (0.05, 0.07, 0.16)]):
    reset(); canvas = mat(f'Awning{k}', col, 0.85, 0.0); frame = dark()
    bm = bmesh.new()
    # sloped canvas from the wall (3.4 m up) to 1.3 m out (2.75 m up), plus the hanging valance at the front
    v = [bm.verts.new(p) for p in [(-1.5, 0.02, 3.4), (1.5, 0.02, 3.4), (1.5, 1.3, 2.75), (-1.5, 1.3, 2.75), (1.5, 1.3, 2.5), (-1.5, 1.3, 2.5)]]
    bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[4], v[5]))
    for sx in (-1.5, 1.5):
        a = bm.verts.new((sx, 0.02, 3.4)); b = bm.verts.new((sx, 1.3, 2.75)); c = bm.verts.new((sx, 1.3, 2.5)); d = bm.verts.new((sx, 0.02, 2.95))
        bm.faces.new((a, b, c, d))
    o = obj_from_bm(bm, 'canvas', canvas)
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.02
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='s')
    parts = [o]
    for sx in (-1.45, 1.45): parts.append(tube_path(f'arm{sx}', frame, [Vector((sx, 0.03, 2.6)), Vector((sx, 1.25, 2.72))], 0.012, 6))
    export(join(parts, f'Awning{k}'), f'awning_{k}.glb')
# ---------------------------------------------------------------- NYC litter basket (green wire) and a slatted park bench
reset(); green = mat('BinGreen', (0.08, 0.2, 0.12), 0.55, 0.5)
parts = [cyl('bin', green, 0.29, 0.24, 0.9, 16, (0, 0, 0), cap=False), cyl('rim', green, 0.31, 0.31, 0.05, 16, (0, 0, 0.88)), cyl('base', green, 0.25, 0.25, 0.04, 16, (0, 0, 0.0))]
for i in range(6): parts.append(cyl(f'ring{i}', green, 0.25 + i * 0.008, 0.25 + i * 0.008, 0.02, 16, (0, 0, 0.12 + i * 0.14), cap=False))
export(join(parts, 'LitterBin'), 'litter_bin.glb')
reset(); wood = mat('BenchWood', (0.36, 0.24, 0.14), 0.75, 0.0, T('wood_d.jpg')); iron = dark()
parts = []
for i in range(4): parts.append(boxo(f'slat{i}', wood, (1.8, 0.09, 0.035), (0, -0.2 + i * 0.12, 0.45), bevel=0.008))
for i in range(3): parts.append(boxo(f'back{i}', wood, (1.8, 0.035, 0.09), (0, 0.24, 0.62 + i * 0.13), bevel=0.008))
for sx in (-0.8, 0.8):
    parts.append(boxo(f'leg{sx}', iron, (0.05, 0.5, 0.06), (sx, 0, 0.42)))
    parts.append(boxo(f'legf{sx}', iron, (0.05, 0.05, 0.42), (sx, -0.22, 0.21))); parts.append(boxo(f'legb{sx}', iron, (0.05, 0.05, 0.9), (sx, 0.24, 0.45)))
export(join(parts, 'Bench'), 'bench.glb')
print('PROPS DONE')
