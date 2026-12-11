"""Weather v1: rain that comes and goes (clear / light / heavy, 20 s transitions), wet shiny streets, dimmer sun,
denser haze, rain sound.  Cheap: two camera-centred rain cylinders with a scrolling streak texture (no particles),
road/sidewalk wetness through MPC_City.Wet in M_Surface.  F9 starts/stops rain (testing and fun).
weather_ue.run() -> report.   Assets: ~/Games/LumenCity/tex/T_RainStreaks.png, audio/S_Rain_Loop.wav"""
import os
import unreal

M = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
W = os.path.expanduser("~/Games/LumenCity")
DST = "/Game/Lumen/Weather"
MPC = "/Game/NYC/MPC_City"
TOD = "/Game/Lumen/BP_TimeOfDay"


def _import(src, dst_path):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", src)
    t.set_editor_property("destination_path", dst_path)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    return unreal.load_asset(dst_path + "/" + os.path.splitext(os.path.basename(src))[0])


def mpc_params():
    mpc = unreal.load_asset(MPC)
    ps = list(mpc.get_editor_property("scalar_parameters"))
    have = {str(p.get_editor_property("parameter_name")) for p in ps}
    for n in ("Wet", "Rain", "Wind"):
        if n not in have:
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", n)
            p.set_editor_property("default_value", 0.0)
            ps.append(p)
    mpc.set_editor_property("scalar_parameters", ps)
    EAL.save_loaded_asset(mpc)
    return mpc


def _e(mat, cls, x, y, **kw):
    e = M.create_material_expression(mat, cls, x, y)
    for k, v in kw.items():
        e.set_editor_property(k, v)
    return e


def _cp(mat, mpc, name, x, y):
    return _e(mat, unreal.MaterialExpressionCollectionParameter, x, y, collection=mpc, parameter_name=name)


def wet_surface(mpc):
    """M_Surface (asphalt, sidewalk): wet = darker and glossy"""
    mat = unreal.load_asset("/Game/NYC/Materials/M_Surface")
    if not EAL.does_asset_exist("/Game/NYC/Materials/Backup/M_Surface_dry"):
        EAL.duplicate_asset("/Game/NYC/Materials/M_Surface", "/Game/NYC/Materials/Backup/M_Surface_dry")
    for e in M.get_material_selected_nodes(mat) or []:
        pass
    rough = M.get_material_property_input_node(mat, unreal.MaterialProperty.MP_ROUGHNESS)
    base = M.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    if rough and rough.get_class().get_name() == "MaterialExpressionLinearInterpolate":
        return "already wet-aware"
    wet = _cp(mat, mpc, "Wet", -700, 700)
    lr = _e(mat, unreal.MaterialExpressionLinearInterpolate, -300, 500)
    M.connect_material_expressions(rough, "", lr, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -500, 600, r=0.1), "", lr, "B")
    M.connect_material_expressions(wet, "", lr, "Alpha")
    M.connect_material_property(lr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    lb = _e(mat, unreal.MaterialExpressionLinearInterpolate, -300, 300)
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -500, 300, r=1.0), "", lb, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -500, 400, r=0.6), "", lb, "B")
    M.connect_material_expressions(wet, "", lb, "Alpha")
    mb = _e(mat, unreal.MaterialExpressionMultiply, -150, 250)
    M.connect_material_expressions(base, "", mb, "A")
    M.connect_material_expressions(lb, "", mb, "B")
    M.connect_material_property(mb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return "ok"


def rain_material(mpc, tex):
    path = DST + "/M_RainStreaks"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset("M_RainStreaks", DST, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    layers = []
    for k, (tu, tv, sx, sy) in enumerate(((22.0, 6.0, 0.05, -3.2), (36.0, 9.0, 0.03, -4.4))):
        uv = _e(mat, unreal.MaterialExpressionTextureCoordinate, -1200, k * 300, u_tiling=tu, v_tiling=tv)
        pn = _e(mat, unreal.MaterialExpressionPanner, -1000, k * 300, speed_x=sx, speed_y=sy)
        M.connect_material_expressions(uv, "", pn, "Coordinate")
        ts = _e(mat, unreal.MaterialExpressionTextureSample, -800, k * 300, texture=tex)
        M.connect_material_expressions(pn, "", ts, "UVs")
        layers.append(ts)
    mx = _e(mat, unreal.MaterialExpressionMax, -600, 150)
    M.connect_material_expressions(layers[0], "R", mx, "A")
    M.connect_material_expressions(layers[1], "R", mx, "B")
    rain = _cp(mat, mpc, "Rain", -600, 400)
    night = _cp(mat, mpc, "Night", -600, 500)
    s = _e(mat, unreal.MaterialExpressionMultiply, -400, 200)
    M.connect_material_expressions(mx, "", s, "A")
    M.connect_material_expressions(rain, "", s, "B")
    df = _e(mat, unreal.MaterialExpressionDepthFade, -400, 350)
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -600, 650, r=200.0), "", df, "FadeDistance")
    op = _e(mat, unreal.MaterialExpressionMultiply, -200, 300)
    o1 = _e(mat, unreal.MaterialExpressionMultiply, -300, 260)
    M.connect_material_expressions(s, "", o1, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -500, 280, r=0.13), "", o1, "B")
    M.connect_material_expressions(o1, "", op, "A")
    M.connect_material_expressions(df, "", op, "B")
    M.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    # colour: cool grey streaks, dimmer at night
    nd = _e(mat, unreal.MaterialExpressionOneMinus, -400, 520)
    n7 = _e(mat, unreal.MaterialExpressionMultiply, -500, 560)
    M.connect_material_expressions(night, "", n7, "A")
    M.connect_material_expressions(_e(mat, unreal.MaterialExpressionConstant, -700, 600, r=0.75), "", n7, "B")
    M.connect_material_expressions(n7, "", nd, "")
    col = _e(mat, unreal.MaterialExpressionConstant3Vector, -400, 50, constant=unreal.LinearColor(0.42, 0.45, 0.5, 1))
    em = _e(mat, unreal.MaterialExpressionMultiply, -200, 80)
    M.connect_material_expressions(col, "", em, "A")
    M.connect_material_expressions(nd, "", em, "B")
    M.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def tod_components(rain_mat):
    bp = unreal.load_asset(TOD)
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    L = unreal.SubobjectDataBlueprintFunctionLibrary
    hs = {L.get_object(L.get_data(h)).get_name().replace("_GEN_VARIABLE", ""): h
          for h in subs.k2_gather_subobject_data_for_blueprint(bp) if L.get_object(L.get_data(h))}
    root = subs.k2_gather_subobject_data_for_blueprint(bp)[0]
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    for name, r in (("RainNear", 4.5), ("RainFar", 11.0)):
        if name not in hs:
            p = unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.StaticMeshComponent, blueprint_context=bp)
            h, _ = subs.add_new_subobject(p)
            subs.rename_subobject(h, unreal.Text(name))
            hs[name] = h
        c = L.get_object(L.get_data(hs[name]))
        c.set_editor_property("static_mesh", cyl)
        c.set_editor_property("override_materials", [rain_mat])
        c.set_editor_property("relative_scale3d", unreal.Vector(r * 2, r * 2, 26.0))
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("absolute_location", True)
        c.set_editor_property("absolute_rotation", True)
        c.set_editor_property("visible", False)
        c.set_editor_property("component_tags", ["Rain"])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)


def variables():
    import audio_ue
    bp = unreal.load_asset(TOD)
    if "CloudMID" not in [str(v) for v in audio_ue.BT.list_variables(bp)]:
        audio_ue.BT.add_object_variable(bp, "CloudMID", unreal.MaterialInstanceDynamic.static_class())
    audio_ue._vars(bp, ("RainAC",), (("RainNow", "float"), ("RainTarget", "float"), ("WetNow", "float"), ("NextWeather", "float"), ("SkyNow", "float")))
    EAL.save_loaded_asset(bp)
    return "ok"


def run():
    mpc = mpc_params()
    tex = _import(W + "/tex/T_RainStreaks.png", DST)
    snd = _import(W + "/audio/S_Rain_Loop.wav", DST)
    if snd:
        snd.set_editor_property("looping", True)
        EAL.save_loaded_asset(snd)
    rep = {"wet": wet_surface(mpc)}
    rm = rain_material(mpc, tex)
    tod_components(rm)
    rep["vars"] = variables()
    import install_dsl
    rep["dsl"] = str(install_dsl.put(TOD, "EventGraph", "time_of_day.dsl"))
    return rep
