"""Boats: imports Salim's fishing boat (tools/blender/boat_build.py -> ~/Games/LumenCity/boats), makes BP_Boat (a Pawn
that drives itself on the sea surface, boat/boat.dsl) with a chase camera, and moors a few boats.
import boat_ue as b; b.run(spots=[(x, y, yaw), ...])"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
LIB = unreal.SubobjectDataBlueprintFunctionLibrary
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/Games/LumenCity/boats")
DIR = "/Game/Lumen/Boats"
EAL = unreal.EditorAssetLibrary


def import_mesh():
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC + "/SM_Boat_Salim.fbx")
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", "SM_Boat_Salim")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
    t.set_editor_property("options", o)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(DIR + "/SM_Boat_Salim")


def _comps(bp):
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = subs.k2_gather_subobject_data_for_blueprint(bp)
    return subs, hs, {LIB.get_object(LIB.get_data(h)).get_name().replace("_GEN_VARIABLE", ""): h for h in hs}


def _add(bp, parent, cls, name):
    subs, hs, names = _comps(bp)
    if name in names:
        return LIB.get_object(LIB.get_data(names[name]))
    h, _ = subs.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=names[parent] if parent else hs[0],
                                                               new_class=cls, blueprint_context=bp))
    subs.rename_subobject(h, name)
    return LIB.get_object(LIB.get_data(h))


def make_bp(sm):
    path = DIR + "/BP_Boat"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Pawn)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_Boat", DIR, unreal.Blueprint, f)
    body = _add(bp, None, unreal.StaticMeshComponent, "Body")
    body.set_editor_property("static_mesh", sm)
    body.set_collision_profile_name("BlockAllDynamic")
    body.set_editor_property("can_ever_affect_navigation", False)
    arm = _add(bp, "Body", unreal.SpringArmComponent, "Arm")
    arm.set_editor_property("target_arm_length", 1150.0)
    arm.set_editor_property("relative_location", unreal.Vector(0, 0, 260))
    arm.set_editor_property("relative_rotation", unreal.Rotator(0, -13, 0))
    arm.set_editor_property("use_pawn_control_rotation", False)
    arm.set_editor_property("enable_camera_lag", True)
    arm.set_editor_property("enable_camera_rotation_lag", True)
    arm.set_editor_property("camera_lag_speed", 4.0)
    arm.set_editor_property("camera_rotation_lag_speed", 3.0)
    arm.set_editor_property("inherit_pitch", False)
    arm.set_editor_property("inherit_roll", False)
    _add(bp, "Arm", unreal.CameraComponent, "Cam")
    have = [str(v) for v in BT.list_variables(bp)]
    for n in ("Yaw", "Spd"):
        if n not in have:
            BT.add_variable(bp, n, "float")
    if "Eng" not in have:
        BT.add_object_variable(bp, "Eng", unreal.AudioComponent.static_class())
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["Boat"])
    import traffic_ue
    traffic_ue._put(bp, "EventGraph", "boat/boat.dsl")
    EAL.save_loaded_asset(bp)
    return bp


def run(spots=None, mesh=True):
    sm = import_mesh() if mesh else unreal.load_asset(DIR + "/SM_Boat_Salim")
    bp = make_bp(sm)
    if spots is None:
        spots = jetty()
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in es.get_all_level_actors() if a.get_class() == bp.generated_class()]
    for a in old:
        es.destroy_actor(a)
    placed = []
    for x, y, yaw in spots:
        a = es.spawn_actor_from_class(bp.generated_class(), unreal.Vector(x, y, 0), unreal.Rotator(0, 0, yaw))
        a.set_actor_label("Boat_%d" % len(placed))
        placed.append(a.get_actor_label())
    unreal.EditorLevelLibrary.save_current_level()
    b = sm.get_bounding_box()
    return {"bp": str(bp.get_editor_property("status")), "size": [round(b.max.x - b.min.x), round(b.max.z - b.min.z)], "placed": placed}


def jetty(x0=121000.0, y=40000.0, ztop=1090.0, ramp_len=6000.0, pier_len=6000.0, width=420.0):
    """Koliwada jetty: a wooden ramp from the city edge (x0, ztop) down to a pier deck just above the sea, on pilings.
    Returns the mooring spots (x, y, yaw) on both sides of the pier."""
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("Jetty_"):
            es.destroy_actor(a)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    wood = unreal.load_asset(DIR + "/Boat_Wood") or unreal.load_asset(DIR + "/SM_Boat_Salim").get_material(0)
    deck_z = 70.0
    import math
    drop = ztop - deck_z
    pitch = math.degrees(math.atan2(drop, ramp_len))
    slope = math.hypot(drop, ramp_len)
    n = [0]

    def put(mesh, loc, rot, scale):
        a = es.spawn_actor_from_object(mesh, loc, rot)
        a.set_actor_scale3d(scale)
        a.set_actor_label("Jetty_%d" % n[0])
        n[0] += 1
        c = a.static_mesh_component
        c.set_material(0, wood)
        return a
    put(cube, unreal.Vector(x0 + ramp_len / 2, y, (ztop + deck_z) / 2 - 15), unreal.Rotator(0, -pitch, 0),
        unreal.Vector(slope / 100.0, width / 100.0, 0.3))
    put(cube, unreal.Vector(x0 + ramp_len + pier_len / 2, y, deck_z - 15), unreal.Rotator(0, 0, 0),
        unreal.Vector(pier_len / 100.0, width / 100.0, 0.3))
    # pilings every 4 m along both edges, from the sea floor to the deck
    x = x0 + 400.0
    while x < x0 + ramp_len + pier_len:
        top = (ztop - (x - x0) / ramp_len * drop) if x < x0 + ramp_len else deck_z
        for s in (1, -1):
            h = top + 600.0
            put(cyl, unreal.Vector(x, y + s * (width / 2 - 20), top - h / 2 - 30), unreal.Rotator(0, 0, 0),
                unreal.Vector(0.28, 0.28, h / 100.0))
        x += 400.0
    spots = []
    for k in range(3):
        bx = x0 + ramp_len + 900.0 + k * 1700.0
        spots.append((bx, y + width / 2 + 230.0, 0.0))
        spots.append((bx + 600.0, y - width / 2 - 230.0, 180.0))
    return spots


def wake():
    """SM_Wake (tools/blender/wake_build.py) + M_Wake: unlit translucent foam, opacity = vertex alpha x Amount (0..1,
    set from the boat's speed). Adds the Wake component to BP_Boat at the stern."""
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC + "/SM_Wake.fbx")
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", "SM_Wake")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_materials", False)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    o.static_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    t.set_editor_property("options", o)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    sm = unreal.load_asset(DIR + "/SM_Wake")
    M = unreal.MaterialEditingLibrary
    path = DIR + "/M_Wake"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Wake", DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    E = lambda cls, x, y: M.create_material_expression(mat, cls, x, y)
    # fade along the trail (UV V runs 0 at the stern to 6 at the far end) and towards both edges (UV U 0..1)
    tc = E(unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    mv = E(unreal.MaterialExpressionComponentMask, -1200, 0)
    mv.set_editor_property("g", True); mv.set_editor_property("r", False)
    M.connect_material_expressions(tc, "", mv, "")
    dv = E(unreal.MaterialExpressionDivide, -1000, 0); dv.set_editor_property("const_b", 6.0)
    M.connect_material_expressions(mv, "", dv, "A")
    om = E(unreal.MaterialExpressionOneMinus, -850, 0)
    M.connect_material_expressions(dv, "", om, "")
    pw = E(unreal.MaterialExpressionPower, -700, 0); pw.set_editor_property("const_exponent", 1.6)
    M.connect_material_expressions(om, "", pw, "Base")
    mu = E(unreal.MaterialExpressionComponentMask, -1200, 200)
    mu.set_editor_property("r", True); mu.set_editor_property("g", False)
    M.connect_material_expressions(tc, "", mu, "")
    om2 = E(unreal.MaterialExpressionOneMinus, -1000, 250)
    M.connect_material_expressions(mu, "", om2, "")
    edge = E(unreal.MaterialExpressionMultiply, -850, 200)
    M.connect_material_expressions(mu, "", edge, "A"); M.connect_material_expressions(om2, "", edge, "B")
    edge4 = E(unreal.MaterialExpressionMultiply, -700, 200); edge4.set_editor_property("const_b", 4.0)
    M.connect_material_expressions(edge, "", edge4, "A")
    # foam: world-space noise breaks the streaks into patches
    nz = E(unreal.MaterialExpressionNoise, -850, 420)
    nz.set_editor_property("scale", 0.012); nz.set_editor_property("levels", 3)
    nz.set_editor_property("output_min", 0.15); nz.set_editor_property("output_max", 1.0)
    a1 = E(unreal.MaterialExpressionMultiply, -500, 100)
    M.connect_material_expressions(pw, "", a1, "A"); M.connect_material_expressions(edge4, "", a1, "B")
    a2 = E(unreal.MaterialExpressionMultiply, -350, 200)
    M.connect_material_expressions(a1, "", a2, "A"); M.connect_material_expressions(nz, "", a2, "B")
    amt = E(unreal.MaterialExpressionScalarParameter, -500, 400)
    amt.set_editor_property("parameter_name", "Amount")
    amt.set_editor_property("default_value", 0.0)
    a3 = E(unreal.MaterialExpressionMultiply, -200, 250)
    M.connect_material_expressions(a2, "", a3, "A"); M.connect_material_expressions(amt, "", a3, "B")
    col = E(unreal.MaterialExpressionConstant3Vector, -300, -150)
    col.set_editor_property("constant", unreal.LinearColor(0.8, 0.86, 0.9, 1))
    M.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    M.connect_material_property(a3, "", unreal.MaterialProperty.MP_OPACITY)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    sm.set_material(0, mat)
    EAL.save_loaded_asset(sm)
    bp = unreal.load_asset(DIR + "/BP_Boat")
    c = _add(bp, "Body", unreal.StaticMeshComponent, "Wake")
    c.set_editor_property("static_mesh", sm)
    c.set_editor_property("relative_location", unreal.Vector(-470, 0, 4))
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("cast_shadow", False)
    c.set_editor_property("absolute_rotation", False)
    BT.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return str(bp.get_editor_property("status"))


def pier_wood():
    """M_PierWood: the plank texture (assets/textures/T_PierWood.png) mapped in world space so the planks run across
    the pier and keep their size on every piece; put on all Jetty_ actors."""
    repo = os.path.dirname(os.path.dirname(HERE))
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", os.path.join(repo, "assets", "textures", "T_PierWood.png"))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset(DIR + "/T_PierWood")
    M = unreal.MaterialEditingLibrary
    path = DIR + "/M_PierWood"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_PierWood", DIR, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda cls, x, y: M.create_material_expression(mat, cls, x, y)
    wp = E(unreal.MaterialExpressionWorldPosition, -1000, 0)
    gx = E(unreal.MaterialExpressionComponentMask, -800, -60); gx.set_editor_property("r", True); gx.set_editor_property("g", False)
    gy = E(unreal.MaterialExpressionComponentMask, -800, 60); gy.set_editor_property("g", True); gy.set_editor_property("r", False)
    M.connect_material_expressions(wp, "", gx, ""); M.connect_material_expressions(wp, "", gy, "")
    ap = E(unreal.MaterialExpressionAppendVector, -600, 0)
    M.connect_material_expressions(gy, "", ap, "A"); M.connect_material_expressions(gx, "", ap, "B")
    sc = E(unreal.MaterialExpressionDivide, -450, 0); sc.set_editor_property("const_b", 380.0)
    M.connect_material_expressions(ap, "", sc, "A")
    ts = E(unreal.MaterialExpressionTextureSample, -250, 0)
    ts.set_editor_property("texture", tex)
    M.connect_material_expressions(sc, "", ts, "UVs")
    M.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    r = E(unreal.MaterialExpressionConstant, -250, 250); r.set_editor_property("r", 0.82)
    M.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = 0
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("Jetty_"):
            a.static_mesh_component.set_material(0, mat)
            n += 1
    unreal.EditorLevelLibrary.save_current_level()
    return n
