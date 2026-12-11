"""Install the pedestrian brain (civilian.dsl) into BP_Civilian, adding the variables it needs.
import npc_install; npc_install.install()"""
import importlib
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
CIV = "/Game/Lumen/BP_Civilian"


def install():
    import install_dsl
    importlib.reload(install_dsl)
    bp = unreal.load_asset(CIV)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("Heading", "float"), ("Pace", "float"), ("NpcRole", "int")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    return install_dsl.put(CIV, "EventGraph", "civilian.dsl")
