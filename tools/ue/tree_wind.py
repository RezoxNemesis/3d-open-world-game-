"""Wind for the street trees (SM_StreetTree_A, ~15k HISM instances): a project copy of the PVE foliage master with a
world-position-offset sway - the whole crown bends with height (squared), a slower gust wave rolls across the city,
leaves add a quick flutter; every tree has its own phase (per-instance random).  Cheap (a few ALU ops in the vertex
shader), no skeletal wind needed.
tree_wind.run() -> dict"""
import unreal

M = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
SRC = "/ProceduralVegetationEditor/SampleAssets/Materials/MasterMaterials/MA_Foliage_Trees"
DST = "/Game/NYC/Trees/Wind/M_Tree_Wind"
MESH = "/Game/NYC/Trees/SM_StreetTree_A"
TREE_H = 900.0    # cm, crown top (sway mask = (h / TREE_H)^2)


def _e(mat, cls, x, y, **props):
    e = M.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def _sp(mat, name, val, x, y):
    return _e(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=val)


def _bin(mat, cls, a, b, x, y, ao="", bo=""):
    n = _e(mat, cls, x, y)
    M.connect_material_expressions(a, ao, n, "A")
    M.connect_material_expressions(b, bo, n, "B")
    return n


def master(rebuild=False):
    if EAL.does_asset_exist(DST):
        if not rebuild:
            return unreal.load_asset(DST)
        EAL.delete_asset(DST)
    mat = EAL.duplicate_asset(SRC, DST)
    if M.get_material_property_input_node(mat, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("master already drives WPO")
    X, Y = -2400, 1600
    Mul, Add = unreal.MaterialExpressionMultiply, unreal.MaterialExpressionAdd
    wp = _e(mat, unreal.MaterialExpressionWorldPosition, X, Y)
    op = _e(mat, unreal.MaterialExpressionObjectPositionWS, X, Y + 120)
    rel = _bin(mat, unreal.MaterialExpressionSubtract, wp, op, X + 220, Y + 60)
    relz = _e(mat, unreal.MaterialExpressionComponentMask, X + 420, Y + 60, r=False, g=False, b=True, a=False)
    M.connect_material_expressions(rel, "", relz, "")
    hn = _bin(mat, unreal.MaterialExpressionDivide, relz, _e(mat, unreal.MaterialExpressionConstant, X + 420, Y + 160, r=TREE_H), X + 600, Y + 60)
    hs = _e(mat, unreal.MaterialExpressionSaturate, X + 780, Y + 60)
    M.connect_material_expressions(hn, "", hs, "")
    mask = _bin(mat, Mul, hs, hs, X + 940, Y + 60)                     # (h/H)^2
    # phase: time * speed + gust wave across the city + per-tree random
    tm = _e(mat, unreal.MaterialExpressionTime, X, Y + 300)
    spd = _sp(mat, "WindSpeed", 1.1, X, Y + 380)
    tsp = _bin(mat, Mul, tm, spd, X + 220, Y + 320)
    opx = _e(mat, unreal.MaterialExpressionComponentMask, X + 220, Y + 440, r=True, g=True, b=False, a=False)
    M.connect_material_expressions(op, "", opx, "")
    dot = _e(mat, unreal.MaterialExpressionDotProduct, X + 420, Y + 440)
    M.connect_material_expressions(opx, "", dot, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant2Vector, X + 220, Y + 540, r=0.0011, g=0.0007), "", dot, "B")
    pr = _e(mat, unreal.MaterialExpressionPerInstanceRandom, X + 420, Y + 560)
    pr6 = _bin(mat, Mul, pr, _e(mat, unreal.MaterialExpressionConstant, X + 420, Y + 640, r=6.283), X + 600, Y + 580)
    ph = _bin(mat, Add, _bin(mat, Add, tsp, dot, X + 620, Y + 360), pr6, X + 800, Y + 420)
    s1 = _e(mat, unreal.MaterialExpressionSine, X + 960, Y + 420, period=6.283)
    M.connect_material_expressions(ph, "", s1, "")
    # gust: slow wave (0.23x) that lifts the amplitude between 0.4 and 1
    ph2 = _bin(mat, Mul, ph, _e(mat, unreal.MaterialExpressionConstant, X + 800, Y + 520, r=0.23), X + 960, Y + 520)
    s2 = _e(mat, unreal.MaterialExpressionSine, X + 1120, Y + 520, period=6.283)
    M.connect_material_expressions(ph2, "", s2, "")
    g = _bin(mat, Add, _bin(mat, Mul, s2, _e(mat, unreal.MaterialExpressionConstant, X + 1120, Y + 620, r=0.3), X + 1280, Y + 540),
             _e(mat, unreal.MaterialExpressionConstant, X + 1280, Y + 640, r=0.7), X + 1440, Y + 560)
    amp0 = _sp(mat, "WindAmount", 22.0, X + 1080, Y + 300)              # cm at the crown top (calm day)
    # city wind (MPC_City.Wind 0..1, driven by BP_TimeOfDay with the weather): x0.4 calm .. x2 in a storm
    wnd = _e(mat, unreal.MaterialExpressionCollectionParameter, X + 900, Y + 200,
             collection=unreal.load_asset("/Game/NYC/MPC_City"), parameter_name="Wind")
    wsc = _bin(mat, Add, _bin(mat, Mul, wnd, _e(mat, unreal.MaterialExpressionConstant, X + 900, Y + 260, r=1.6), X + 1080, Y + 220),
               _e(mat, unreal.MaterialExpressionConstant, X + 1080, Y + 260, r=0.4), X + 1180, Y + 240)
    amp = _bin(mat, Mul, amp0, wsc, X + 1280, Y + 300)
    sway = _bin(mat, Mul, _bin(mat, Mul, s1, g, X + 1440, Y + 420), _bin(mat, Mul, amp, mask, X + 1440, Y + 300), X + 1620, Y + 380)
    # flutter: quick small jiggle from the vertex position (leaves move, trunks hardly do - mask again)
    wps = _bin(mat, Mul, wp, _e(mat, unreal.MaterialExpressionConstant, X + 220, Y + 760, r=0.05), X + 420, Y + 760)
    wsum = _e(mat, unreal.MaterialExpressionComponentMask, X + 600, Y + 760, r=True, g=False, b=False, a=False)
    M.connect_material_expressions(wps, "", wsum, "")
    fl = _bin(mat, Add, _bin(mat, Mul, tm, _e(mat, unreal.MaterialExpressionConstant, X + 600, Y + 860, r=7.0), X + 780, Y + 840), wsum, X + 940, Y + 780)
    s3 = _e(mat, unreal.MaterialExpressionSine, X + 1100, Y + 780, period=6.283)
    M.connect_material_expressions(fl, "", s3, "")
    flut = _bin(mat, Mul, s3, _bin(mat, Mul, mask, _sp(mat, "Flutter", 2.5, X + 1100, Y + 900), X + 1280, Y + 880), X + 1440, Y + 800)
    # offset: sway along wind (x, y), a little drop as it bends, flutter on z
    ax = _bin(mat, Mul, sway, _e(mat, unreal.MaterialExpressionConstant, X + 1620, Y + 500, r=0.8), X + 1800, Y + 380)
    ay = _bin(mat, Mul, sway, _e(mat, unreal.MaterialExpressionConstant, X + 1620, Y + 600, r=0.6), X + 1800, Y + 480)
    xy = _e(mat, unreal.MaterialExpressionAppendVector, X + 1980, Y + 420)
    M.connect_material_expressions(ax, "", xy, "A")
    M.connect_material_expressions(ay, "", xy, "B")
    xyz = _e(mat, unreal.MaterialExpressionAppendVector, X + 2160, Y + 500)
    M.connect_material_expressions(xy, "", xyz, "A")
    M.connect_material_expressions(flut, "", xyz, "B")
    M.connect_material_property(xyz, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def run(rebuild=False):
    base = master(rebuild)
    sm = unreal.load_asset(MESH)
    mats = list(sm.static_materials)
    out = []
    for i, s in enumerate(mats):
        src = s.material_interface
        name = src.get_name() + "_Wind"
        dst = "/Game/NYC/Trees/Wind/" + name
        mi = unreal.load_asset(dst) if EAL.does_asset_exist(dst) else EAL.duplicate_asset(src.get_path_name(), dst)
        M.set_material_instance_parent(mi, base)
        if "Bark" in name:
            M.set_material_instance_scalar_parameter_value(mi, "Flutter", 0.0)
        M.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        s.material_interface = mi
        mats[i] = s
        out.append(name)
    sm.set_editor_property("static_materials", mats)
    EAL.save_loaded_asset(sm)
    # far trees stand still (vertex work and shadow-cache invalidation only near the camera)
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = 0
    for a in es.get_all_level_actors():
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.get_editor_property("static_mesh") == sm:
                c.set_editor_property("world_position_offset_disable_distance", 3500)
                c.set_editor_property("shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.RIGID)
                n += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {"mis": out, "hism": n}
