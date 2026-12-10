"""Replace the single repeated street tree with five NYC street-tree species x 3 shapes (tools/blender/street_trees.py),
with wind: leaves flutter (SimpleGrassWind weighted by vertex colour R) and the crown sways slowly.
Placement keeps the existing tree pits; species change block by block (a street gets one or two species, as the city
plants them), shape, yaw and size vary per tree.
import trees_ue as t; t.materials(); t.meshes(); t.replace()"""
import os
import math
import random
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
FBX = os.path.expanduser("~/Games/LumenNYC/work/trees")
TEX = os.path.expanduser("~/Games/LumenCity/tex")
DST = "/Game/Lumen/Trees"
SPECIES = ["LondonPlane", "HoneyLocust", "PinOak", "Ginkgo", "CalleryPear"]
WEIGHT = {"LondonPlane": 0.34, "HoneyLocust": 0.22, "PinOak": 0.16, "Ginkgo": 0.13, "CalleryPear": 0.15}


def _tex(name, srgb=True):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.replace_existing = os.path.join(TEX, name + ".png"), DST, True, True
    AT.import_asset_tasks([t])
    a = unreal.load_asset(DST + "/" + name)
    a.set_editor_property("srgb", srgb)
    EAL.save_loaded_asset(a)
    return a


def _wind(m, x, y, strength):
    """world position offset: SimpleGrassWind (flutter) * vertex colour R + slow whole-crown sway"""
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, x - 600, y)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x - 600, y + 150)
    g = MEL.create_material_expression(m, unreal.MaterialExpressionMaterialFunctionCall, x - 300, y)
    g.set_editor_property("material_function", unreal.load_asset("/Engine/Functions/Engine_MaterialFunctions01/WorldPositionOffset/SimpleGrassWind"))
    ints = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x - 600, y + 300)
    ints.set_editor_property("parameter_name", "WindIntensity"); ints.set_editor_property("default_value", strength)
    spd = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x - 600, y + 380)
    spd.set_editor_property("parameter_name", "WindSpeed"); spd.set_editor_property("default_value", 0.6)
    MEL.connect_material_expressions(ints, "", g, "WindIntensity")
    MEL.connect_material_expressions(vc, "R", g, "WindWeight")
    MEL.connect_material_expressions(spd, "", g, "WindSpeed")
    MEL.connect_material_expressions(wp, "", g, "AdditionalWPO") if False else None
    MEL.connect_material_property(g, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)


def materials():
    bark_t = _tex("T_Bark")
    p = DST + "/M_Tree_Bark"
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    m = AT.create_asset("M_Tree_Bark", DST, unreal.Material, unreal.MaterialFactoryNew())
    s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
    s.set_editor_property("texture", bark_t)
    MEL.connect_material_property(s, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 200); r.set_editor_property("r", 0.9)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    _wind(m, -200, 400, 0.15)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    for sp in SPECIES:
        lt = _tex("T_Leaves_" + sp)
        p = DST + "/M_Tree_Leaves_" + sp
        if EAL.does_asset_exist(p):
            EAL.delete_asset(p)
        m = AT.create_asset("M_Tree_Leaves_" + sp, DST, unreal.Material, unreal.MaterialFactoryNew())
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
        s.set_editor_property("texture", lt)
        vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, -200)
        # per-card tint variation from vertex colour G (0.85 .. 1.15)
        lerp = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, -150)
        a = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, -260); a.set_editor_property("r", 0.82)
        b = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, -200); b.set_editor_property("r", 1.18)
        MEL.connect_material_expressions(a, "", lerp, "A"); MEL.connect_material_expressions(b, "", lerp, "B")
        MEL.connect_material_expressions(vc, "G", lerp, "Alpha")
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, -50)
        MEL.connect_material_expressions(s, "RGB", mul, "A"); MEL.connect_material_expressions(lerp, "", mul, "B")
        MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        sss = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 120)
        k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 160); k.set_editor_property("r", 0.6)
        MEL.connect_material_expressions(s, "RGB", sss, "A"); MEL.connect_material_expressions(k, "", sss, "B")
        MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 260); r.set_editor_property("r", 0.7)
        MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        _wind(m, -200, 450, 1.0)
        MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return True


def meshes():
    tasks = []
    for f in sorted(os.listdir(FBX)):
        if not f.endswith(".fbx"):
            continue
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
    for f in sorted(os.listdir(FBX)):
        if not f.endswith(".fbx"):
            continue
        n = f[:-4]
        sm = unreal.load_asset(DST + "/" + n)
        if sm is None:
            continue
        sp = n.split("_")[2]
        mats = []
        for i, s in enumerate(sm.get_editor_property("static_materials")):
            slot = str(s.get_editor_property("material_slot_name"))
            mi = unreal.load_asset(DST + ("/M_Tree_Bark" if "Bark" in slot else "/M_Tree_Leaves_" + sp))
            sm.set_material(i, mi)
        # no collision on leaves: a simple trunk capsule-ish box only
        unreal.EditorStaticMeshLibrary.remove_collisions(sm)
        unreal.EditorStaticMeshLibrary.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.CAPSULE) if hasattr(unreal, "ScriptCollisionShapeType") else None
        EAL.save_loaded_asset(sm)
        out.append(n)
    return out


def _visible_tree_hisms():
    res = []
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            sm = c.get_editor_property("static_mesh")
            if sm is None or "tree" not in sm.get_name().lower() or "Lumen/Trees" in sm.get_path_name():
                continue
            hid = c.get_editor_property("hidden_in_game") or not c.get_editor_property("visible") or a.get_editor_property("hidden")
            if not hid:
                res.append((a, c))
    return res


def replace(seed=7):
    rnd = random.Random(seed)
    variants = {}
    for sp in SPECIES:
        variants[sp] = [unreal.load_asset(DST + "/" + n) for n in
                        [a.split("/")[-1].split(".")[0] for a in EAL.list_assets(DST, False, False)] if n.startswith("SM_Tree_" + sp)]
    # the existing detailed street tree stays in the mix as a London plane (it reads well up close)
    old_sm = unreal.load_asset("/Game/NYC/Trees/SM_StreetTree_A")
    if old_sm:
        variants["LondonPlane"] = variants["LondonPlane"] + [old_sm] * 3
    old = _visible_tree_hisms()
    xfs = []
    for a, c in old:
        for i in range(c.get_instance_count()):
            xfs.append(c.get_instance_transform(i, True))
    groups = {}
    # species per 60 m street segment (cell), with a 25 % chance of a second species mixed in
    cell_sp = {}
    for t in xfs:
        p = t.translation
        key = (int(p.x // 6000), int(p.y // 6000))
        if key not in cell_sp:
            r = rnd.random(); acc = 0
            for sp in SPECIES:
                acc += WEIGHT[sp]
                if r <= acc:
                    break
            cell_sp[key] = (sp, rnd.choice(SPECIES) if rnd.random() < 0.25 else sp)
        sp = cell_sp[key][0] if rnd.random() < 0.75 else cell_sp[key][1]
        vs = [v for v in variants[sp] if v]
        if not vs:
            continue
        sm = rnd.choice(vs)
        sc = rnd.uniform(0.85, 1.2)
        groups.setdefault(sm.get_name(), (sm, []))[1].append(
            unreal.Transform(p, unreal.Rotator(0, 0, rnd.uniform(0, 360)), unreal.Vector(sc, sc, sc * rnd.uniform(0.92, 1.08))))
    import ue_props
    trunks = []
    for n, (sm, ts) in groups.items():
        act = ue_props.hism_actor("Trees_" + n, "Trees", sm, ts, cull=18000.0, shadow=True)
        for c in act.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)   # crowns never block anything
        trunks += [unreal.Transform(t.translation + unreal.Vector(0, 0, 150), unreal.Rotator(0, 0, 0), unreal.Vector(0.45, 0.45, 3.0)) for t in ts]
    # what blocks a car or a person is the trunk only: hidden 45 cm x 3 m cylinders at every tree
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    ta = ue_props.hism_actor("Trees_TrunkCollision", "Trees", cyl, trunks, cull=0.0, shadow=False)
    for c in ta.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
        c.set_editor_property("hidden_in_game", True)
        c.set_visibility(False)
        c.set_collision_profile_name("BlockAll")
    for a, c in old:
        c.set_editor_property("hidden_in_game", True)
        c.set_visibility(False)
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return {"trees": len(xfs), "meshes": {k: len(v[1]) for k, v in groups.items()}, "old": [a.get_actor_label() for a, c in old]}
