"""Lumen City trees: replace the three blobby image-to-3D park/street trees (P_tree_0/1/2, ~31k instances, solid leaf
masses that read as cubes) with five Indian species built from branches and alpha leaf cards
(tools/blender/street_trees.py ... india, tools/tex/leaves.py ... india): neem, gulmohar (red blossom), ashoka (tall
columnar), peepal, rain tree.  Leaves and twigs move in the wind (vertex colour R weighted SimpleGrassWind, driven by
the WindIntensity/WindSpeed parameters, which the weather can raise through the MPC_Wind collection).
import trees_in_ue as t; t.materials(); t.meshes(); t.replace()"""
import os
import random
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
FBX = os.path.expanduser("~/Games/LumenCity/work/treesIN")
TEX = os.path.expanduser("~/Games/LumenCity/tex/treesIN")
DST = "/Game/Lumen/TreesIN"
SPECIES = ["Neem", "Gulmohar", "Ashoka", "Peepal", "RainTree"]
WEIGHT = {"Neem": 0.30, "Gulmohar": 0.18, "Ashoka": 0.17, "Peepal": 0.15, "RainTree": 0.20}
# baked trees are 5-10 m; real Indian street trees are 8-15 m
SCALE = {"Neem": (1.35, 1.8), "Gulmohar": (1.3, 1.7), "Ashoka": (0.9, 1.2), "Peepal": (1.5, 2.0), "RainTree": (1.5, 2.1)}
OLD = ("tree_0", "tree_1", "tree_2")


def _tex(name, srgb=True):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.replace_existing = os.path.join(TEX, name + ".png"), DST, True, True
    AT.import_asset_tasks([t])
    a = unreal.load_asset(DST + "/" + name)
    a.set_editor_property("srgb", srgb)
    EAL.save_loaded_asset(a)
    return a


def _mpc():
    """MPC_City.Wind: the city's wind (0.18 calm breeze .. 1.0 storm), written every tick by BP_TimeOfDay"""
    return unreal.load_asset("/Game/NYC/MPC_City")


def _wind(m, x, y, strength, speed):
    """world position offset = SimpleGrassWind(intensity = strength * MPC_Wind.Wind, weight = vertex colour R)"""
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, x - 700, y)
    g = MEL.create_material_expression(m, unreal.MaterialExpressionMaterialFunctionCall, x - 300, y)
    g.set_editor_property("material_function", unreal.load_asset(
        "/Engine/Functions/Engine_MaterialFunctions01/WorldPositionOffset/SimpleGrassWind"))
    ints = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x - 900, y + 260)
    ints.set_editor_property("parameter_name", "WindIntensity"); ints.set_editor_property("default_value", strength)
    cp = MEL.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x - 900, y + 340)
    cp.set_editor_property("collection", _mpc()); cp.set_editor_property("parameter_name", "Wind")
    # gust factor 0.3 + 2 * wind: calm breeze ~0.66, storm ~2.3
    k2 = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, x - 750, y + 340)
    MEL.connect_material_expressions(cp, "", k2, "A"); k2.set_editor_property("const_b", 2.0)
    k3 = MEL.create_material_expression(m, unreal.MaterialExpressionAdd, x - 680, y + 340)
    MEL.connect_material_expressions(k2, "", k3, "A"); k3.set_editor_property("const_b", 0.3)
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, x - 600, y + 300)
    MEL.connect_material_expressions(ints, "", mul, "A"); MEL.connect_material_expressions(k3, "", mul, "B")
    spd = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x - 900, y + 420)
    spd.set_editor_property("parameter_name", "WindSpeed"); spd.set_editor_property("default_value", speed)
    MEL.connect_material_expressions(mul, "", g, "WindIntensity")
    MEL.connect_material_expressions(vc, "R", g, "WindWeight")
    MEL.connect_material_expressions(spd, "", g, "WindSpeed")
    z = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, x - 600, y + 500)
    MEL.connect_material_expressions(z, "", g, "AdditionalWPO")      # required input: without it nothing compiles
    MEL.connect_material_property(g, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)


def _usage(m):
    for u in (unreal.MaterialUsage.MATUSAGE_NANITE, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES):
        try:
            MEL.set_material_usage(m, u)
        except Exception:
            pass


def _new(name):
    """create the material, or clear an existing one in place (meshes keep pointing at it)"""
    p = DST + "/" + name
    if EAL.does_asset_exist(p):
        m = unreal.load_asset(p)
        MEL.delete_all_material_expressions(m)
        return m
    return AT.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())


def materials():
    bark_t = _tex("T_BarkIN")
    m = _new("M_Tree_BarkIN")
    s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
    s.set_editor_property("texture", bark_t)
    MEL.connect_material_property(s, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 200); r.set_editor_property("r", 0.92)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    _wind(m, -200, 400, 0.12, 0.35)
    _usage(m)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    for sp in SPECIES:
        lt = _tex("T_Leaves_" + sp)
        m = _new("M_Tree_Leaves_" + sp)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property("opacity_mask_clip_value", 0.4)
        s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
        s.set_editor_property("texture", lt)
        vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, -200)
        lerp = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, -150)
        a = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, -260); a.set_editor_property("r", 0.78)
        b = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, -200); b.set_editor_property("r", 1.15)
        MEL.connect_material_expressions(a, "", lerp, "A"); MEL.connect_material_expressions(b, "", lerp, "B")
        MEL.connect_material_expressions(vc, "G", lerp, "Alpha")
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, -50)
        MEL.connect_material_expressions(s, "RGB", mul, "A"); MEL.connect_material_expressions(lerp, "", mul, "B")
        MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        sss = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 120)
        k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 160); k.set_editor_property("r", 0.55)
        MEL.connect_material_expressions(s, "RGB", sss, "A"); MEL.connect_material_expressions(k, "", sss, "B")
        MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 260); r.set_editor_property("r", 0.65)
        MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        _wind(m, -200, 450, 1.0, 0.7)
        _usage(m)
        MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return True


def meshes(nanite=True):
    tasks = []
    fs = sorted(f for f in os.listdir(FBX) if f.endswith(".fbx"))
    for f in fs:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.automated, t.replace_existing = os.path.join(FBX, f), DST, True, True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_materials, o.import_textures = True, False, False, False
        o.static_mesh_import_data.set_editor_property("combine_meshes", True)
        o.static_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        o.static_mesh_import_data.set_editor_property("generate_lightmap_u_vs", False)
        t.options = o
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    out = []
    for f in fs:
        n = f[:-4]
        sm = unreal.load_asset(DST + "/" + n)
        if sm is None:
            continue
        sp = n.split("_")[2]
        for i, s in enumerate(sm.get_editor_property("static_materials")):
            slot = str(s.get_editor_property("material_slot_name"))
            sm.set_material(i, unreal.load_asset(DST + ("/M_Tree_BarkIN" if "Bark" in slot else "/M_Tree_Leaves_" + sp)))
        unreal.EditorStaticMeshLibrary.remove_collisions(sm)
        if nanite:
            ns = sm.get_editor_property("nanite_settings")
            ns.enabled = True
            sm.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(sm)
        out.append(n)
    return out


def _old():
    res = []
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            sm = c.get_editor_property("static_mesh")
            if sm is not None and sm.get_name() in OLD:
                res.append((a, c))
    return res


def replace(seed=11):
    rnd = random.Random(seed)
    variants = {sp: [unreal.load_asset(DST + "/" + n) for n in
                     sorted(a.split("/")[-1].split(".")[0] for a in EAL.list_assets(DST, False, False))
                     if n.startswith("SM_Tree_" + sp + "_")] for sp in SPECIES}
    old = _old()
    xfs = []
    for a, c in old:
        for i in range(c.get_instance_count()):
            xfs.append(c.get_instance_transform(i, True))
    cell_sp, groups = {}, {}
    for t in xfs:
        p = t.translation
        key = (int(p.x // 5000), int(p.y // 5000))           # a 50 m block gets one or two species, as planted
        if key not in cell_sp:
            r, acc = rnd.random(), 0
            for sp in SPECIES:
                acc += WEIGHT[sp]
                if r <= acc:
                    break
            cell_sp[key] = (sp, rnd.choice(SPECIES) if rnd.random() < 0.3 else sp)
        sp = cell_sp[key][0] if rnd.random() < 0.7 else cell_sp[key][1]
        vs = [v for v in variants[sp] if v]
        if not vs:
            continue
        sm = rnd.choice(vs)
        sc = rnd.uniform(*SCALE[sp])
        groups.setdefault(sm.get_name(), (sm, []))[1].append(
            unreal.Transform(p, unreal.Rotator(0, 0, rnd.uniform(0, 360)), unreal.Vector(sc, sc, sc * rnd.uniform(0.92, 1.08))))
    import ue_props
    for n, (sm, ts) in groups.items():
        lab = "TreesIN_" + n
        for a in unreal.EditorLevelLibrary.get_all_level_actors():
            if a.get_actor_label() == lab:
                a.destroy_actor()
        act = ue_props.hism_actor(lab, "Trees", sm, ts, cull=30000.0, shadow=True)
        for c in act.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("world_position_offset_disable_distance", 4500)   # wind stops beyond 45 m
            try:
                c.set_editor_property("shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.RIGID)
            except Exception:
                pass
    # what blocks a car or a person is the trunk only (the old trees blocked with their whole crown)
    trunks = [unreal.Transform(t.translation + unreal.Vector(0, 0, 150), unreal.Rotator(0, 0, 0), unreal.Vector(0.5, 0.5, 3.0))
              for _, ts in groups.values() for t in ts]
    ta = ue_props.hism_actor("TreesIN_TrunkCollision", "Trees", unreal.load_asset("/Engine/BasicShapes/Cylinder"), trunks,
                             cull=0.0, shadow=False)
    for c in ta.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
        c.set_editor_property("hidden_in_game", True)
        c.set_visibility(False)
        c.set_collision_profile_name("BlockAll")
        c.set_editor_property("affect_distance_field_lighting", False)
    for a, c in old:
        c.set_editor_property("hidden_in_game", True)
        c.set_visibility(False)
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return {"trees": len(xfs), "meshes": {k: len(v[1]) for k, v in groups.items()}}


def palms():
    """beach coconut palms: fronds sway in the wind, weighted by height above the palm's base (no vertex colours)"""
    sm = unreal.load_asset("/Game/Lumen/Beach/SM_Palm")
    old = None
    for s in sm.get_editor_property("static_materials"):
        if str(s.get_editor_property("material_slot_name")) == "Palm_Leaf":
            old = s.get_editor_property("material_interface")
    col = unreal.LinearColor(0.13, 0.27, 0.06, 1)
    try:
        for v in old.get_editor_property("vector_parameter_values"):
            if "iffuse" in str(v.get_editor_property("parameter_info").name):
                col = v.get_editor_property("parameter_value")
    except Exception:
        pass
    m = _new("M_PalmFrond")
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 0)
    c.set_editor_property("constant", col)
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    sss = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 120)
    MEL.connect_material_expressions(c, "", sss, "A"); sss.set_editor_property("const_b", 0.6)
    MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 260); r.set_editor_property("r", 0.6)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # weight = clamp((world z - object z) / 900, 0, 1)^2 : the crown moves, the trunk base stays put
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -1300, 500)
    op = MEL.create_material_expression(m, unreal.MaterialExpressionObjectPositionWS, -1300, 600)
    sub = MEL.create_material_expression(m, unreal.MaterialExpressionSubtract, -1150, 540)
    MEL.connect_material_expressions(wp, "", sub, "A"); MEL.connect_material_expressions(op, "", sub, "B")
    msk = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1050, 540)
    msk.set_editor_property("r", False); msk.set_editor_property("g", False); msk.set_editor_property("b", True)
    MEL.connect_material_expressions(sub, "", msk, "")
    dv = MEL.create_material_expression(m, unreal.MaterialExpressionDivide, -950, 540)
    MEL.connect_material_expressions(msk, "", dv, "A"); dv.set_editor_property("const_b", 900.0)
    sat = MEL.create_material_expression(m, unreal.MaterialExpressionSaturate, -850, 540)
    MEL.connect_material_expressions(dv, "", sat, "")
    sq = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -760, 540)
    MEL.connect_material_expressions(sat, "", sq, "A"); MEL.connect_material_expressions(sat, "", sq, "B")
    g = MEL.create_material_expression(m, unreal.MaterialExpressionMaterialFunctionCall, -300, 450)
    g.set_editor_property("material_function", unreal.load_asset(
        "/Engine/Functions/Engine_MaterialFunctions01/WorldPositionOffset/SimpleGrassWind"))
    cp = MEL.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, 700)
    cp.set_editor_property("collection", _mpc()); cp.set_editor_property("parameter_name", "Wind")
    k = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -700, 700)
    MEL.connect_material_expressions(cp, "", k, "A"); k.set_editor_property("const_b", 1.6)
    k2 = MEL.create_material_expression(m, unreal.MaterialExpressionAdd, -600, 700)
    MEL.connect_material_expressions(k, "", k2, "A"); k2.set_editor_property("const_b", 0.25)
    spd = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -600, 780); spd.set_editor_property("r", 0.45)
    MEL.connect_material_expressions(k2, "", g, "WindIntensity")
    MEL.connect_material_expressions(sq, "", g, "WindWeight")
    MEL.connect_material_expressions(spd, "", g, "WindSpeed")
    z = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 860)
    MEL.connect_material_expressions(z, "", g, "AdditionalWPO")
    MEL.connect_material_property(g, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    for i, s in enumerate(sm.get_editor_property("static_materials")):
        if str(s.get_editor_property("material_slot_name")) == "Palm_Leaf":
            sm.set_material(i, m)
    EAL.save_loaded_asset(sm)
    return str(col)
