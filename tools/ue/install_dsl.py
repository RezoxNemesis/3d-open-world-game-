"""Write a DSL file into a Blueprint graph (clearing it first).  install_dsl.put('/Game/Lumen/BP_TimeOfDay', 'EventGraph', 'time_of_day.dsl')"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))


def find_bp(name):
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    for a in ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Blueprint")):
        if str(a.asset_name) == name:
            return str(a.package_name)


def rss():
    """the editor's resident memory in GB (Linux)"""
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"):
                return round(int(l.split()[1]) / 1e6, 2)
    except Exception:
        return -1


LOG = []


def put(bp_path, graph, dsl_file, fresh=False):
    """fresh: a function graph without parameters is removed and made again instead of emptied node by node -
    deleting the nodes of a function that other graphs call costs gigabytes (each delete re-validates the
    Blueprint: BP_Mission's StepsA took the editor from 7.7 to 11 GB, 11 Dec 2026)"""
    bp = unreal.load_asset(bp_path)
    if fresh and graph != "EventGraph":
        old = [x for x in BT.list_graphs(bp) if x.get_name() == graph]
        if old:
            # out of the way first: the removed graph keeps its name until garbage collection
            gone = graph + "_old%d" % len(LOG)
            unreal.BlueprintEditorLibrary.rename_graph(old[0], gone)
            unreal.BlueprintEditorLibrary.remove_function_graph(bp, gone)
        ng = BT.add_function_graph(bp, graph)
        if ng and ng.get_name() != graph:
            unreal.BlueprintEditorLibrary.rename_graph(ng, graph)
    g = [x for x in BT.list_graphs(bp) if x.get_name() == graph][0]
    ns = BT.find_nodes(g, "", None, False)
    for n, i in zip(ns, BT.get_node_infos(ns)):
        if "FunctionEntry" in str(i.get_editor_property("node")) or "FunctionResult" in str(i.get_editor_property("node")):
            continue
        BT.delete_node(n)
    LOG.append((graph, "deleted", rss()))
    BT.write_graph_dsl(g, open(os.path.join(HERE, dsl_file)).read())
    LOG.append((graph, "written", rss()))
    # the engine's own compile: the toolset's BT.compile_blueprint took the editor from 7.7 to over 19.5 GB on
    # BP_Mission (11 Dec 2026); BlueprintEditorLibrary compiles the same graph in 0.2 s with no growth
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    LOG.append((graph, "compiled", rss()))
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return str(bp.get_editor_property("status"))
