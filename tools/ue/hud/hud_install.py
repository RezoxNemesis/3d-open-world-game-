"""Install the canvas HUD: minimap texture, BP_LumenHUD graph, set it on BP_LumenGameMode.
Run: import hud_install as h; h.run()   (the minimap png comes from hud/minimap_gen.py)"""
import os, importlib
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
EAL = unreal.EditorAssetLibrary
HERE = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.expanduser("~/Games/LumenCity/dialogue/T_Minimap.png")   # Lumen City map (hud/minimap_gen.py)


def texture():
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = PNG, "/Game/Lumen/UI", "T_Minimap"
    t.automated, t.replace_existing, t.save = True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset("/Game/Lumen/UI/T_Minimap")
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)   # 4096 px: compressed
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("srgb", True)
    EAL.save_loaded_asset(tex)
    return tex


def hud():
    if not EAL.does_asset_exist("/Game/Lumen/UI/BP_LumenHUD"):
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.HUD)
        unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_LumenHUD", "/Game/Lumen/UI", unreal.Blueprint, f)
    bp = unreal.load_asset("/Game/Lumen/UI/BP_LumenHUD")
    if "VSpd" not in [str(v) for v in BT.list_variables(bp)]:
        BT.add_variable(bp, "VSpd", "float")
        BT.compile_blueprint(bp)
    g = [x for x in BT.list_graphs(bp) if x.get_name() == "EventGraph"][0]
    for n in BT.find_nodes(g, "", None, False):
        BT.delete_node(n)
    BT.write_graph_dsl(g, open(os.path.join(HERE, "hud.dsl")).read())
    BT.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    gm = unreal.load_asset("/Game/Lumen/BP_LumenGameMode")
    cdo = unreal.get_default_object(gm.generated_class())
    cdo.set_editor_property("hud_class", bp.generated_class())
    unreal.BlueprintEditorLibrary.compile_blueprint(gm)
    EAL.save_loaded_asset(gm, False)
    return str(bp.get_editor_property("status")), cdo.get_editor_property("hud_class")


def run():
    texture()
    return hud()
