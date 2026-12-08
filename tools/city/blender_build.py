# Lumen City NYC: assembles the city tiles made by process.py in Blender and exports one .glb per tile for the game.
# Run in Blender (the open window shows the city appear tile by tile, or with -b in the background):
#   blender --python tools/city/blender_build.py -- <tiles dir (npz + manifest.json)> <game assets dir> [--show]
# Materials are named (the game swaps in its own shaders by name): Asphalt, Sidewalk, Grass, Path, Curb, Paint, Riverbed, Roof,
# Trim, Facade_Glass, Facade_Stone, Facade_Brick, Facade_Concrete. UVs are in metres; vertex colour = tint (rgb) + seed (a).
import bpy, sys, os, json, time
import numpy as np
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, DST = os.path.expanduser(argv[0]), os.path.expanduser(argv[1]); SHOW = '--show' in argv
ONLY = None
if '--only' in argv: ONLY = set(argv[argv.index('--only') + 1].split(','))
os.makedirs(DST + '/tiles', exist_ok=True)
man = json.load(open(SRC + '/manifest.json'))
LOOK = {   # how each material looks in Blender (the game uses its own shaders)
    'Asphalt': (0.08, 0.08, 0.085, 0.85), 'Lot': (0.3, 0.29, 0.26, 0.95), 'Sidewalk': (0.55, 0.54, 0.52, 0.9), 'Grass': (0.12, 0.25, 0.07, 0.95), 'Path': (0.5, 0.46, 0.4, 0.95), 'Curb': (0.6, 0.6, 0.58, 0.9),
    'Paint': (0.85, 0.85, 0.8, 0.6), 'Riverbed': (0.15, 0.13, 0.1, 1.0), 'Roof': (0.3, 0.3, 0.3, 0.9), 'Trim': (0.7, 0.68, 0.62, 0.8),
    'Facade_Glass': (0.35, 0.45, 0.55, 0.15), 'Facade_Stone': (0.75, 0.72, 0.64, 0.85), 'Facade_Brick': (0.5, 0.27, 0.2, 0.9), 'Facade_Concrete': (0.65, 0.65, 0.63, 0.9),
    'Interior': (0.85, 0.82, 0.76, 0.9), 'IntFloor': (0.6, 0.55, 0.5, 0.5), 'Stairs': (0.55, 0.54, 0.52, 0.85), 'Landing': (0.55, 0.54, 0.52, 0.85), 'Ramp': (1, 0, 1, 1)}
def material(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    c = LOOK.get(name, (0.5, 0.5, 0.5, 0.8)); b.inputs['Base Color'].default_value = (*c[:3], 1); b.inputs['Roughness'].default_value = c[3]
    if name.startswith('Facade') or name in ('Trim', 'Roof'):     # tint by the building's colour in Blender too
        a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'; mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
        mix.inputs['A'].default_value = (1, 1, 1, 1); nt.links.new(a.outputs['Color'], mix.inputs['B']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    return m
col = bpy.data.collections.get('NYC') or bpy.data.collections.new('NYC')
if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
T0 = time.time(); total = 0
for t in man['tiles']:
    key = f"{t['i']}_{t['j']}"
    if ONLY and key not in ONLY: continue
    d = np.load(f"{SRC}/tile_{key}.npz"); mats = sorted({k.split('__')[0] for k in d.files})
    tc = bpy.data.collections.new('T' + key); col.children.link(tc); objs = []
    for mname in mats:
        P, N, UV, C, I = (d[f'{mname}__{x}'] for x in 'PNUCI')
        me = bpy.data.meshes.new(f'T{key}_{mname}')
        me.vertices.add(len(P)); me.vertices.foreach_set('co', P.ravel())
        nt = len(I) // 3 if I.ndim == 1 else len(I); I = I.reshape(-1, 3)
        me.loops.add(len(I) * 3); me.loops.foreach_set('vertex_index', I.ravel().astype(np.int32))
        me.polygons.add(len(I)); me.polygons.foreach_set('loop_start', np.arange(0, len(I) * 3, 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(len(I), 3, np.int32))
        me.update(calc_edges=True)
        uv = me.uv_layers.new(name='UVMap'); uv.data.foreach_set('uv', UV[I.ravel()].ravel())
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', C.ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(I), bool))
        me.normals_split_custom_set_from_vertices(N.tolist())
        me.materials.append(material(mname))
        o = bpy.data.objects.new(f'T{key}_{mname}', me); o.location = (t['x'], t['y'], 0); tc.objects.link(o); objs.append(o); total += len(I)
    # export this tile with its own origin (the game places it)
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.location = (0, 0, 0); o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=f"{DST}/tiles/tile_{key}.glb", export_format='GLB', use_selection=True, export_yup=True, export_apply=False, export_materials='EXPORT',
                              export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_normals=True, export_texcoords=True, export_attributes=False, export_animations=False, export_skins=False)
    for o in objs: o.location = (t['x'], t['y'], 0)
    ff = f"{SRC}/far_{key}.glb"
    if os.path.exists(ff):
        import shutil; shutil.copy(ff, f"{DST}/tiles/far_{key}.glb")
    fb = f"{SRC}/tile_{key}_fac.bin"
    if os.path.exists(fb):
        import shutil; shutil.copy(fb, f"{DST}/tiles/tile_{key}_fac.bin")
    if not SHOW:
        for o in objs: me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        bpy.data.collections.remove(tc)
    print(f'TILE {key} {sum(len(o.data.polygons) for o in objs) if SHOW else ""} {time.time() - T0:.0f}s', flush=True)
json.dump(man, open(DST + '/city.json', 'w'))
if os.path.exists(SRC + '/map.jpg'):
    import shutil; shutil.copy(SRC + '/map.jpg', DST + '/map.jpg')
print(f'BUILD OK {len(man["tiles"])} tiles, {total} triangles, {time.time() - T0:.0f}s')
