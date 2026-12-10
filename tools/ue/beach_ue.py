"""Marine Drive beach (tools/blender/beach_build.py -> ~/Games/LumenCity/beach): imports the beach, shoreline foam,
umbrella, palm and chai stall, makes M_Sand (sand texture, darker wet sand below 0.6 m) and M_ShoreFoam, and places
everything at the city's sea edge (origin 120905, 45000, 0 cm). import beach_ue as b; b.run()"""
import os
import random
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.expanduser("~/Games/LumenCity/beach")
DIR = "/Game/Lumen/Beach"
EAL = unreal.EditorAssetLibrary
M = unreal.MaterialEditingLibrary
ORIGIN = unreal.Vector(120905.0, 45000.0, 0.0)


def _import(name, collision=True):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", "%s/%s.fbx" % (SRC, name))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", collision)
    t.set_editor_property("options", o)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(DIR + "/" + name)


def _mat(name):
    path = DIR + "/" + name
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        M.delete_all_material_expressions(m)
        return m
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())


def sand():
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", "T_Sand.png"))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset(DIR + "/T_Sand")
    mat = _mat("M_Sand")
    E = lambda c, x, y: M.create_material_expression(mat, c, x, y)
    wp = E(unreal.MaterialExpressionWorldPosition, -1200, 0)
    xy = E(unreal.MaterialExpressionComponentMask, -1000, 0); xy.set_editor_property("r", True); xy.set_editor_property("g", True)
    M.connect_material_expressions(wp, "", xy, "")
    sc = E(unreal.MaterialExpressionDivide, -850, 0); sc.set_editor_property("const_b", 300.0)
    M.connect_material_expressions(xy, "", sc, "A")
    ts = E(unreal.MaterialExpressionTextureSample, -650, 0); ts.set_editor_property("texture", tex)
    M.connect_material_expressions(sc, "", ts, "UVs")
    # wet sand: darker and glossier below 0.6 m above the sea
    z = E(unreal.MaterialExpressionComponentMask, -1000, 300); z.set_editor_property("b", True)
    M.connect_material_expressions(wp, "", z, "")
    zs = E(unreal.MaterialExpressionDivide, -850, 300); zs.set_editor_property("const_b", 60.0)
    M.connect_material_expressions(z, "", zs, "A")
    wet = E(unreal.MaterialExpressionSaturate, -700, 300)
    M.connect_material_expressions(zs, "", wet, "")           # 0 = wet at the sea, 1 = dry from 0.6 m up
    dark = E(unreal.MaterialExpressionMultiply, -450, 120); dark.set_editor_property("const_b", 0.55)
    M.connect_material_expressions(ts, "RGB", dark, "A")
    lc = E(unreal.MaterialExpressionLinearInterpolate, -250, 50)
    M.connect_material_expressions(dark, "", lc, "A"); M.connect_material_expressions(ts, "RGB", lc, "B")
    M.connect_material_expressions(wet, "", lc, "Alpha")
    M.connect_material_property(lc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    lr = E(unreal.MaterialExpressionLinearInterpolate, -250, 300)
    lr.set_editor_property("const_a", 0.35); lr.set_editor_property("const_b", 0.95)
    M.connect_material_expressions(wet, "", lr, "Alpha")
    M.connect_material_property(lr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def shore_foam():
    mat = _mat("M_ShoreFoam")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    E = lambda c, x, y: M.create_material_expression(mat, c, x, y)
    tc = E(unreal.MaterialExpressionTextureCoordinate, -1200, 0)
    u = E(unreal.MaterialExpressionComponentMask, -1000, 0); u.set_editor_property("r", True)
    M.connect_material_expressions(tc, "", u, "")
    om = E(unreal.MaterialExpressionOneMinus, -850, 80)
    M.connect_material_expressions(u, "", om, "")
    e = E(unreal.MaterialExpressionMultiply, -700, 0)
    M.connect_material_expressions(u, "", e, "A"); M.connect_material_expressions(om, "", e, "B")
    e4 = E(unreal.MaterialExpressionMultiply, -550, 0); e4.set_editor_property("const_b", 3.2)
    M.connect_material_expressions(e, "", e4, "A")
    nz = E(unreal.MaterialExpressionNoise, -700, 250)
    nz.set_editor_property("scale", 0.02); nz.set_editor_property("levels", 3)
    nz.set_editor_property("output_min", 0.0); nz.set_editor_property("output_max", 1.0)
    op = E(unreal.MaterialExpressionMultiply, -350, 100)
    M.connect_material_expressions(e4, "", op, "A"); M.connect_material_expressions(nz, "", op, "B")
    col = E(unreal.MaterialExpressionConstant3Vector, -350, -150); col.set_editor_property("constant", unreal.LinearColor(0.85, 0.9, 0.92, 1))
    M.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    M.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def _ground(world, x, y):
    """beach height (cm) from the same profile beach_build.py used (traces miss right after the mesh is placed)"""
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location("bprof", os.path.join(REPO, "tools", "blender", "beach_profile.py"))
    bp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bp)
    d = (x - ORIGIN.x) / 100.0
    yy = (y - ORIGIN.y) / 100.0
    if d < 0 or yy < 0 or yy > bp.LENGTH:
        return None
    return bp.ground(d, yy) * 100.0


def run(seed=11):
    sm = {n: _import(n, n != "SM_ShoreFoam") for n in ("SM_Beach", "SM_ShoreFoam", "SM_Umbrella", "SM_Palm", "SM_ChaiStall")}
    sm["SM_Beach"].set_material(0, sand())
    # walk on the real sand surface (one convex hull of a long sloped strip is a wedge you fall through or float on)
    bs = sm["SM_Beach"].get_editor_property("body_setup")
    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    sm["SM_ShoreFoam"].set_material(0, shore_foam())
    for s in sm.values():
        EAL.save_loaded_asset(s)
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("Beach_"):
            es.destroy_actor(a)
    b = sm["SM_Beach"].get_bounding_box()
    flip = b.min.y < -100.0          # must be False: beach_build pre-mirrors Y for the FBX import
    sy = 1.0
    n = [0]

    def put(mesh, loc, yaw=0.0, scale=1.0):
        a = es.spawn_actor_from_object(mesh, loc, unreal.Rotator(0, 0, yaw))
        a.set_actor_scale3d(unreal.Vector(scale, scale * sy, scale))
        a.set_actor_label("Beach_%d" % n[0])
        n[0] += 1
        return a
    beach = put(sm["SM_Beach"], ORIGIN)
    foam = put(sm["SM_ShoreFoam"], ORIGIN)
    foam.static_mesh_component.set_collision_profile_name("NoCollision")
    foam.static_mesh_component.set_editor_property("cast_shadow", False)
    world = unreal.EditorLevelLibrary.get_editor_world()
    rnd = random.Random(seed)
    placed = {"palm": 0, "umbrella": 0, "stall": 0}
    for k in range(9):                                   # palms along the top of the beach
        x, y = ORIGIN.x + rnd.uniform(400, 1400), ORIGIN.y + 1000 + k * 1950 + rnd.uniform(-300, 300)
        z = _ground(world, x, y)
        if z is not None:
            put(sm["SM_Palm"], unreal.Vector(x, y, z - 20), rnd.uniform(0, 360), rnd.uniform(0.85, 1.15)); placed["palm"] += 1
    for k in range(14):                                  # umbrellas on the open sand
        x, y = ORIGIN.x + rnd.uniform(2600, 5200), ORIGIN.y + 600 + k * 1250 + rnd.uniform(-250, 250)
        z = _ground(world, x, y)
        if z is not None and z > 40:
            put(sm["SM_Umbrella"], unreal.Vector(x, y, z - 10), rnd.uniform(0, 360)); placed["umbrella"] += 1
    for y in (ORIGIN.y + 4500, ORIGIN.y + 12500):        # two chai stalls just below the promenade
        x = ORIGIN.x + 1800
        z = _ground(world, x, y)
        if z is not None:
            put(sm["SM_ChaiStall"], unreal.Vector(x, y, z - 5), 90.0); placed["stall"] += 1
    unreal.EditorLevelLibrary.save_current_level()
    return {"flip": flip, "bbox_y": [round(b.min.y), round(b.max.y)], "placed": placed}
