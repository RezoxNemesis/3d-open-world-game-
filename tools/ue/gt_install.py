"""Install the Lumen GT get-in / drive / get-out flow: BP_DriveManager functions (tools/ue/gt/*.dsl) and the
ABP_LumenGT event graph (abp_lumen_gt_event.dsl).   import gt_install as g; g.install()"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
DM = "/Game/Lumen/BP_DriveManager"
ABP = "/Game/Lumen/Vehicles/LumenGT/ABP_LumenGT"
FUNCS = ["EnterCar", "SeatDriver", "ExitCar", "LeaveCar", "DriveViews", "CarPhases", "BikeHands", "QualityKeys", "SwimAnims", "FallSafe", "Dive"]


def _clear(graph):
    ns = BT.find_nodes(graph, "", None, False)
    for n, i in zip(ns, BT.get_node_infos(ns)):
        cls = str(i.get_editor_property("node"))
        if "K2Node_FunctionEntry" in cls or "K2Node_FunctionResult" in cls:
            continue
        BT.delete_node(n)


def _graph(bp, name):
    for g in BT.list_graphs(bp):
        if g.get_name() == name:
            return g
    return None


def _write(bp, name, path, clear=True):
    g = _graph(bp, name)
    if clear:
        _clear(g)
    BT.write_graph_dsl(g, open(path).read())


def install():
    dm = unreal.load_asset(DM)
    have = " ".join(str(v) for v in BT.list_variables(dm))
    for v, t in (("Phase", "int"), ("PhaseT", "float"), ("CamMode", "int"), ("WasBack", "bool"), ("AutoBack", "bool"),
                 ("IdleT", "float"), ("HeroIdle", "bool"), ("SafeX", "float"), ("SafeY", "float"),
                 ("SafeZ", "float"), ("NextSafe", "float"), ("BreathLeft", "float"), ("NextGasp", "float")):
        if v not in have.split():
            try:
                BT.add_variable(dm, v, t)
            except Exception:
                pass
    for f in FUNCS:
        if _graph(dm, f) is None:
            g = BT.add_function_graph(dm, f)
            if f == "CarPhases":
                BT.add_function_param(g, "DeltaSeconds", "float", True)
    BT.compile_blueprint(dm)
    done = []
    for f in FUNCS + ["ToggleDrive"]:
        _write(dm, f, os.path.join(HERE, "gt", f + ".dsl"))
        done.append(f)
    _write(dm, "EventGraph", os.path.join(HERE, "gt", "EventGraph.dsl"))
    BT.compile_blueprint(dm)
    unreal.EditorAssetLibrary.save_loaded_asset(dm)
    abp = unreal.load_asset(ABP)
    _write(abp, "EventGraph", os.path.join(HERE, "abp_lumen_gt_event.dsl"))
    BT.compile_blueprint(abp)
    unreal.EditorAssetLibrary.save_loaded_asset(abp)
    return {"dm": str(dm.get_editor_property("status")), "abp": str(abp.get_editor_property("status")), "done": done}
