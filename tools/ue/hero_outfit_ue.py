"""Import the hero's street outfit (jeans + sneakers from tools/blender/hero_outfit.py) onto the MetaHuman body skeleton,
give it simple PBR materials and add it to BP_LumenHero leader-posed to the body.
Run: import hero_outfit_ue as h; h.run()"""
import os
import importlib
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
EAL = unreal.EditorAssetLibrary
DIR = "/Game/Lumen/Hero"
FBX = os.path.expanduser("~/Games/LumenNYC/work/hero_outfit/Hero_StreetOutfit.fbx")
SKEL = "/MetaHumanCharacter/Female/Medium/NormalWeight/Body/metahuman_base_skel"
HERO = "/Game/Lumen/BP_LumenHero"
COLORS = {"Hero_Jeans": ((0.035, 0.06, 0.13), 0.85), "Hero_SneakerUpper": ((0.80, 0.80, 0.78), 0.55),
          "Hero_SneakerSole": ((0.04, 0.04, 0.045), 0.7)}


def import_mesh():
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = FBX, DIR, "SKM_Hero_StreetOutfit"
    t.automated, t.replace_existing, t.save = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_materials, o.import_textures, o.import_animations = True, True, False, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.skeleton = unreal.load_asset(SKEL)
    o.skeletal_mesh_import_data.set_editor_property("import_morph_targets", False)
    o.skeletal_mesh_import_data.set_editor_property("convert_scene", True)
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    m = unreal.load_asset(DIR + "/SKM_Hero_StreetOutfit")
    print("imported", m)
    return m


def material(name, color, rough):
    path = DIR + "/M_" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_" + name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    MEL = unreal.MaterialEditingLibrary
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 0)
    c.set_editor_property("constant", unreal.LinearColor(*color, 1))
    r = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    r.set_editor_property("r", rough)
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


SHOE_TEX = os.path.expanduser("~/Games/LumenNYC/work/mpfb_manny/SKM_casual_guy.fbm")


def shoe_material():
    """the MPFB shoe's own diffuse + normal maps"""
    import glob
    tasks, names = [], []
    for key in ("diffuse", "normal"):
        f = [x for x in glob.glob(os.path.join(SHOE_TEX, "shoes01_" + key + "*"))]
        if not f:
            continue
        import shutil
        png = "/tmp/T_Shoes01_%s.png" % key          # the .fbm files have no extension
        shutil.copy(f[0], png)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = png, DIR + "/Shoes", "T_Shoes01_" + key
        t.automated, t.replace_existing, t.save = True, True, True
        tasks.append(t); names.append(key)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    path = DIR + "/Shoes/M_Hero_Shoes"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    MEL = unreal.MaterialEditingLibrary
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Hero_Shoes", DIR + "/Shoes", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    for i, key in enumerate(names):
        tex = unreal.load_asset(DIR + "/Shoes/T_Shoes01_" + key)
        if key == "normal":
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
            EAL.save_loaded_asset(tex)
        smp = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, i * 250)
        smp.set_editor_property("texture", tex)
        if key == "normal":
            smp.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            MEL.connect_material_property(smp, "RGB", unreal.MaterialProperty.MP_NORMAL)
        else:
            MEL.connect_material_property(smp, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 520)
    r.set_editor_property("r", 0.6)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


SHORT_MI = "/Game/MetaHumans/Vikas/Unpacked/MH_Vikas/Clothing/MI_WI_DefaultGarment_None_1_M_DG_bodyShapeA_Short"


def materials(m):
    """jeans share the MetaHuman shorts' denim material instance (same look where they meet); sneakers get plain PBR"""
    m.modify()
    new = []
    for sm in m.get_editor_property("materials"):
        n = str(sm.get_editor_property("material_slot_name"))
        if n == "Hero_Jeans":
            mi = unreal.load_asset("/Game/Lumen/Hero/Denim/M_Hero_Denim") or unreal.load_asset(SHORT_MI)
        elif n == "Hero_Shoes":
            mi = shoe_material()
        else:
            key = [k for k in COLORS if k in n]
            mi = material(key[0], *COLORS[key[0]]) if key else sm.get_editor_property("material_interface")
            mi.set_editor_property("used_with_skeletal_mesh", True)
            EAL.save_loaded_asset(mi)
        new.append(unreal.SkeletalMaterial(material_interface=mi, material_slot_name=sm.get_editor_property("material_slot_name"),
                                           uv_channel_data=sm.get_editor_property("uv_channel_data")))
    m.set_editor_property("materials", new)
    EAL.save_loaded_asset(m, False)
    print([s.get_editor_property("material_interface").get_name() for s in m.get_editor_property("materials")])


def add_to_hero(m):
    bp = unreal.load_asset(HERO)
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = subs.k2_gather_subobject_data_for_blueprint(bp)
    names = {}
    for h in handles:
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if o:
            names[o.get_name()] = (h, o)
    if "StreetOutfit_GEN_VARIABLE" not in names:
        parent = [h for n, (h, o) in names.items() if n == "MHOutfit_GEN_VARIABLE"][0]
        p = unreal.AddNewSubobjectParams(parent_handle=parent, new_class=unreal.SkeletalMeshComponent, blueprint_context=bp)
        h, fail = subs.add_new_subobject(p)
        subs.rename_subobject(h, "StreetOutfit")
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
    else:
        o = names["StreetOutfit_GEN_VARIABLE"][1]
    o.modify()
    o.set_skeletal_mesh_asset(m)
    o.set_editor_property("collision_enabled", unreal.CollisionEnabled.NO_COLLISION) if hasattr(o, "collision_enabled") else None
    BT.compile_blueprint(bp)
    g = BT.get_graph(bp, "UserConstructionScript")
    code = BT.read_graph_dsl(g)
    if "GetStreetOutfit" not in code:
        code = code.replace("  (Rendering|SetVisibility _mesh true))",
                            "  (Components|SkinnedMesh|SetLeaderPoseComponent (Variables|Default|GetStreetOutfit) _mesh)\n  (Rendering|SetVisibility _mesh true))")
        BT.write_graph_dsl(g, code)
    BT.compile_blueprint(bp)
    EAL.save_asset(HERO)
    print(BT.read_graph_dsl(g))


def run():
    m = import_mesh()
    materials(m)
    add_to_hero(m)
