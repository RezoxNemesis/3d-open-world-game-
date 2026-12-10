"""Real denim for the hero's jeans (and the MetaHuman shorts under them, so waist to ankle is one garment):
tileable twill albedo / normal / roughness (tools/tex/denim.py) in M_Hero_Denim.
import denim_ue as d; d.apply()"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
TEX = os.path.expanduser("~/Games/LumenCity/tex")
DST = "/Game/Lumen/Hero/Denim"
OUTFIT = "/Game/Lumen/Hero/SKM_Hero_StreetOutfit"
HERO = "/Game/Lumen/BP_LumenHero"


def textures():
    tasks = []
    for n in ("T_Denim_D", "T_Denim_N", "T_Denim_R"):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(TEX, n + ".png")
        t.destination_path = DST
        t.automated = True
        t.replace_existing = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    d, n, r = (unreal.load_asset("%s/%s" % (DST, x)) for x in ("T_Denim_D", "T_Denim_N", "T_Denim_R"))
    n.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    n.set_editor_property("srgb", False)
    r.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    r.set_editor_property("srgb", False)
    for t in (d, n, r):
        EAL.save_loaded_asset(t)
    return d, n, r


def material(d, n, r):
    path = DST + "/M_Hero_Denim"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Hero_Denim", DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    uv = MEL.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    til = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -900, 120)
    til.set_editor_property("parameter_name", "Tiling")
    til.set_editor_property("default_value", 9.0)
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -700, 40)
    MEL.connect_material_expressions(uv, "", mul, "A")
    MEL.connect_material_expressions(til, "", mul, "B")
    tint = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -500, -200)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(0.85, 0.9, 1.0, 1.0))
    outs = {}
    for i, (tex, key, st) in enumerate(((d, "d", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                                        (n, "n", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                                        (r, "r", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE))):
        s = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, i * 260)
        s.set_editor_property("texture", tex)
        s.set_editor_property("sampler_type", st)
        MEL.connect_material_expressions(mul, "", s, "UVs")
        outs[key] = s
    col = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, -100)
    MEL.connect_material_expressions(outs["d"], "RGB", col, "A")
    MEL.connect_material_expressions(tint, "", col, "B")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(outs["n"], "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(outs["r"], "R", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def apply():
    m = material(*textures())
    # the jeans slot on the street outfit
    sk = unreal.load_asset(OUTFIT)
    sk.modify()
    new = []
    for s in sk.get_editor_property("materials"):
        mi = m if str(s.get_editor_property("material_slot_name")) == "Hero_Jeans" else s.get_editor_property("material_interface")
        new.append(unreal.SkeletalMaterial(material_interface=mi, material_slot_name=s.get_editor_property("material_slot_name"),
                                           uv_channel_data=s.get_editor_property("uv_channel_data")))
    sk.set_editor_property("materials", new)
    EAL.save_loaded_asset(sk, False)
    # the MetaHuman shorts (under the jeans, visible at the waist) get the same denim on the hero's outfit component
    bp = unreal.load_asset(HERO)
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    done = []
    for h in subs.k2_gather_subobject_data_for_blueprint(bp):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if o is None or o.get_class().get_name() != "SkeletalMeshComponent" or o.get_skeletal_mesh_asset() is None:
            continue
        mats = o.get_skeletal_mesh_asset().get_editor_property("materials")
        for i, s in enumerate(mats):
            mi = s.get_editor_property("material_interface")
            if mi and "Short" in mi.get_name() and "Outfit" in o.get_name():
                o.modify()
                o.set_material(i, m)
                done.append((o.get_name(), i))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return done
