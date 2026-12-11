"""Lumen City in Unreal: textures and materials (run inside the editor).
Imports the game's ground and wall textures, builds M_Surface (textured, tinted, optional vertex colour) and M_Facade
(the Godot facade shader ported to a Custom HLSL node), and one instance per surface kind the city tiles use."""
import os
import unreal

G = os.path.expanduser('~/Games/LumenNYC/game_data')
REPO = os.path.expanduser('~/Games/LumenNYC/repo')
TEX = '/Game/NYC/Tex'
MAT = '/Game/NYC/Materials'
at = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def tex(name):
    """the texture asset for game_data/tex/<name>.jpg, imported on first use"""
    if not os.path.isfile(f'{G}/tex/{name}.jpg'):
        name = 'plaster_n' if name.endswith('_n') else 'plaster_d'
    p = f'{TEX}/{name}'
    if eal.does_asset_exist(p):
        return unreal.load_asset(p)
    t = unreal.AssetImportTask()
    t.filename = f'{G}/tex/{name}.jpg'; t.destination_path = TEX; t.automated = True; t.save = True; t.replace_existing = True
    at.import_asset_tasks([t])
    a = unreal.load_asset(p)
    if name.endswith('_n'):
        a.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        a.set_editor_property('srgb', False)
        a.set_editor_property('flip_green_channel', True)        # Godot normal maps are OpenGL style
    eal.save_asset(p)
    return a


def fresh_material(name):
    p = f'{MAT}/{name}'
    if eal.does_asset_exist(p):
        eal.delete_asset(p)
    return at.create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(m, cls, x, y):
    return mel.create_material_expression(m, cls, x, y)


def scalar(m, name, val, x, y):
    e = expr(m, unreal.MaterialExpressionScalarParameter, x, y); e.set_editor_property('parameter_name', name); e.set_editor_property('default_value', val); return e


def build_surface():
    m = fresh_material('M_Surface')
    tc = expr(m, unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    sc = scalar(m, 'Scale', 0.25, -1400, 120)
    uv = expr(m, unreal.MaterialExpressionMultiply, -1200, 40); mel.connect_material_expressions(tc, '', uv, 'A'); mel.connect_material_expressions(sc, '', uv, 'B')
    base = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -950, -150); base.set_editor_property('parameter_name', 'Base'); base.set_editor_property('texture', tex('plaster_d'))
    nrm = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -950, 250); nrm.set_editor_property('parameter_name', 'Normal'); nrm.set_editor_property('texture', tex('plaster_n'))
    nrm.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_expressions(uv, '', base, 'UVs'); mel.connect_material_expressions(uv, '', nrm, 'UVs')
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -950, -350); tint.set_editor_property('parameter_name', 'Tint'); tint.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
    vc = expr(m, unreal.MaterialExpressionVertexColor, -950, -500)
    use_vc = scalar(m, 'UseVertexColor', 0.0, -950, -600)
    one = expr(m, unreal.MaterialExpressionConstant3Vector, -800, -650); one.set_editor_property('constant', unreal.LinearColor(1, 1, 1, 1))
    vcl = expr(m, unreal.MaterialExpressionLinearInterpolate, -650, -550)
    mel.connect_material_expressions(one, '', vcl, 'A'); mel.connect_material_expressions(vc, '', vcl, 'B'); mel.connect_material_expressions(use_vc, '', vcl, 'Alpha')
    m1 = expr(m, unreal.MaterialExpressionMultiply, -500, -250); mel.connect_material_expressions(base, 'RGB', m1, 'A'); mel.connect_material_expressions(tint, '', m1, 'B')
    m2 = expr(m, unreal.MaterialExpressionMultiply, -300, -300); mel.connect_material_expressions(m1, '', m2, 'A'); mel.connect_material_expressions(vcl, '', m2, 'B')
    rough = scalar(m, 'Roughness', 0.85, -300, 100)
    mel.connect_material_property(m2, '', unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, '', unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(nrm, 'RGB', unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m); eal.save_asset(f'{MAT}/M_Surface')
    return m


def build_facade():
    m = fresh_material('M_Facade')
    code = open(f'{REPO}/tools/ue/facade.hlsl').read()
    code = '\n'.join(l for l in code.split('\n') if not l.startswith('//'))
    c = expr(m, unreal.MaterialExpressionCustom, -500, 0)
    c.set_editor_property('code', code)
    c.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property('description', 'LumenFacade')
    names = ['UV', 'VC', 'Seed', 'WP', 'N', 'Cam', 'WallT', 'Style', 'FloorH', 'BayW', 'Night']
    ins = []
    for n_ in names:
        ci = unreal.CustomInput(); ci.set_editor_property('input_name', n_); ins.append(ci)
    c.set_editor_property('inputs', ins)
    outs = []
    for n_, t_ in (('Rough', unreal.CustomMaterialOutputType.CMOT_FLOAT1), ('Metal', unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                   ('Emis', unreal.CustomMaterialOutputType.CMOT_FLOAT3), ('Spec', unreal.CustomMaterialOutputType.CMOT_FLOAT1)):
        co = unreal.CustomOutput(); co.set_editor_property('output_name', n_); co.set_editor_property('output_type', t_); outs.append(co)
    c.set_editor_property('additional_outputs', outs)
    tc = expr(m, unreal.MaterialExpressionTextureCoordinate, -1400, -300)
    vc = expr(m, unreal.MaterialExpressionVertexColor, -1400, -200)
    wp = expr(m, unreal.MaterialExpressionWorldPosition, -1400, -100)
    nn = expr(m, unreal.MaterialExpressionVertexNormalWS, -1400, 0)
    cam = expr(m, unreal.MaterialExpressionCameraPositionWS, -1400, 100)
    ws = scalar(m, 'WallScale', 0.5, -1400, 200)
    wuv = expr(m, unreal.MaterialExpressionMultiply, -1200, 200); mel.connect_material_expressions(tc, '', wuv, 'A'); mel.connect_material_expressions(ws, '', wuv, 'B')
    wt = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1000, 200); wt.set_editor_property('parameter_name', 'Wall'); wt.set_editor_property('texture', tex('brick_d'))
    mel.connect_material_expressions(wuv, '', wt, 'UVs')
    wn = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1000, 450); wn.set_editor_property('parameter_name', 'WallNormal'); wn.set_editor_property('texture', tex('brick_n'))
    wn.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_expressions(wuv, '', wn, 'UVs')
    st = scalar(m, 'Style', 2.0, -1400, 300); fh = scalar(m, 'FloorH', 3.2, -1400, 400); bw = scalar(m, 'BayW', 2.2, -1400, 500); ni = expr(m, unreal.MaterialExpressionCollectionParameter, -1400, 600); ni.set_editor_property('collection', unreal.load_asset('/Game/NYC/MPC_City')); ni.set_editor_property('parameter_name', 'Night')
    for src, pin in ((tc, 'UV'), (vc, 'VC'), (vc, 'Seed'), (wp, 'WP'), (nn, 'N'), (cam, 'Cam'), (wt, 'WallT'), (st, 'Style'), (fh, 'FloorH'), (bw, 'BayW'), (ni, 'Night')):
        ok = mel.connect_material_expressions(src, 'RGB' if src is wt else ('A' if pin == 'Seed' else ''), c, pin)
        if not ok: raise RuntimeError('could not connect ' + pin)
    mel.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c, 'Rough', unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(c, 'Metal', unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(c, 'Emis', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(c, 'Spec', unreal.MaterialProperty.MP_SPECULAR)
    # wall relief: the wall's normal map, flattened a little
    k = expr(m, unreal.MaterialExpressionMultiply, -700, 450); mel.connect_material_expressions(wn, 'RGB', k, 'A')
    kc = expr(m, unreal.MaterialExpressionConstant3Vector, -900, 600); kc.set_editor_property('constant', unreal.LinearColor(0.6, 0.6, 1.0, 1.0))
    mel.connect_material_expressions(kc, '', k, 'B')
    mel.connect_material_property(k, '', unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m); eal.save_asset(f'{MAT}/M_Facade')
    return m


def instance(name, parent, scalars=None, vectors=None, textures=None):
    p = f'{MAT}/{name}'
    if eal.does_asset_exist(p):
        eal.delete_asset(p)
    mi = at.create_asset(name, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items(): mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (vectors or {}).items(): mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
    for k, v in (textures or {}).items(): mel.set_material_instance_texture_parameter_value(mi, k, tex(v))
    mel.update_material_instance(mi); eal.save_asset(p)
    return mi


def build_all(only_facade=False):
    if only_facade:
        build_facade(); return 'facade ok'
    surf = build_surface()
    fac = build_facade()
    S = lambda name, b, n, sc, tint, rough, vc=0.0: instance('MI_' + name, surf, {'Scale': sc, 'Roughness': rough, 'UseVertexColor': vc}, {'Tint': tint}, {'Base': b, 'Normal': n})
    S('Asphalt', 'asphalt_d', 'asphalt_n', 0.22, (0.82, 0.82, 0.84), 0.92)
    S('Sidewalk', 'k_walk_d', 'k_walk_n', 0.5, (0.85, 0.85, 0.85), 0.85)
    S('Grass', 'grass_d', 'grass_n', 0.35, (0.6, 0.82, 0.5), 0.95)
    S('Path', 'ground_d', 'ground_n', 0.4, (0.74, 0.72, 0.68), 0.95)
    S('Curb', 'plaster_d', 'plaster_n', 1.0, (0.52, 0.51, 0.5), 0.85)
    S('Lot', 'cracked_d', 'cracked_n', 0.15, (0.6, 0.6, 0.6), 0.95)
    S('Riverbed', 'soil_d', 'soil_n', 0.1, (0.4, 0.36, 0.3), 1.0)
    S('Roof', 'cracked_d', 'cracked_n', 0.3, (0.55, 0.55, 0.56), 0.95, 1.0)
    S('Interior', 'plaster_d', 'plaster_n', 0.45, (0.93, 0.9, 0.84), 0.9, 1.0)
    S('IntFloor', 'pavers_d', 'pavers_n', 0.6, (0.8, 0.8, 0.78), 0.3)
    S('Stairs', 'stained_d', 'stained_n', 0.6, (0.7, 0.69, 0.66), 0.88)
    S('Landing', 'stained_d', 'stained_n', 0.6, (0.7, 0.69, 0.66), 0.88)
    S('Trim', 'plaster_d', 'plaster_n', 0.5, (1, 1, 1), 0.8, 1.0)
    S('Paint', 'plaster_d', 'plaster_n', 1.0, (0.86, 0.85, 0.8), 0.7)
    S('Ramp', 'plaster_d', 'plaster_n', 1.0, (0.5, 0.5, 0.5), 0.9)
    F = lambda name, style, fh, bw, w, wn, ws: instance('MI_' + name, fac, {'Style': style, 'FloorH': fh, 'BayW': bw, 'WallScale': ws}, None, {'Wall': w, 'WallNormal': wn})
    F('Facade_Glass', 0, 3.9, 1.5, 'plaster_d', 'plaster_n', 0.5)
    F('Facade_Stone', 1, 3.6, 1.9, 'k_stone_d', 'k_stone_n', 0.5)
    F('Facade_Brick', 2, 3.2, 2.2, 'brick_d', 'brick_n', 0.5)
    F('Facade_Concrete', 3, 3.5, 2.5, 'k_precast_d', 'k_precast_n', 0.5)
    return 'materials ok'


def update_facade_code():
    """swap the facade.hlsl code into the existing M_Facade's Custom node (keeps the MI_Facade_* instances' parent)"""
    m = unreal.load_asset(f'{MAT}/M_Facade')
    code = open(f'{REPO}/tools/ue/facade.hlsl').read()
    code = '\n'.join(l for l in code.split('\n') if not l.startswith('//'))
    n = 0
    for c in unreal.ObjectIterator(unreal.MaterialExpressionCustom):
        if c.get_outer() == m or (c.get_outer() and c.get_outer().get_outer() == m):
            c.set_editor_property('code', code); n += 1
    mel.recompile_material(m); eal.save_asset(f'{MAT}/M_Facade')
    return n
