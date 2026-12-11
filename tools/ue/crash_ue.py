"""Real crashes with traffic: box collision on every fleet body (they had none, so the player's car drove through
them), the crash sound, and BP_Traffic's WreckCar function + pre-pass (traffic/WreckCar.dsl, traffic/traffic.dsl).
crash_ue.run() -> report"""
import os
import importlib
import unreal

EAL = unreal.EditorAssetLibrary
SL = unreal.EditorStaticMeshLibrary
BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
SFX = os.path.expanduser("~/Games/LumenCity/audio/S_Crash.wav")


def collisions():
    out = []
    for p in EAL.list_assets("/Game/Lumen/Traffic/Fleet", False, False):
        sm = unreal.load_asset(p.split(".")[0])
        if isinstance(sm, unreal.StaticMesh) and SL.get_simple_collision_count(sm) == 0:
            SL.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.BOX)
            EAL.save_loaded_asset(sm)
            out.append(sm.get_name())
    return out


def sound():
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.replace_existing, t.save = SFX, "/Game/Lumen/Audio", True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return EAL.does_asset_exist("/Game/Lumen/Audio/S_Crash")


def graphs():
    import traffic_ue
    importlib.reload(traffic_ue)
    bp = unreal.load_asset("/Game/Lumen/Traffic/BP_Traffic")
    if traffic_ue._graph(bp, "WreckCar") is None:
        g = BT.add_function_graph(bp, "WreckCar")
        BT.add_function_param(g, "I", "int", True)
        BT.compile_blueprint(bp)
    return {"WreckCar": traffic_ue._put(bp, "WreckCar", "traffic/WreckCar.dsl"),
            "EventGraph": traffic_ue._put(bp, "EventGraph", "traffic/traffic.dsl")}


def run():
    return {"collision": collisions(), "sound": sound(), "graphs": graphs()}
