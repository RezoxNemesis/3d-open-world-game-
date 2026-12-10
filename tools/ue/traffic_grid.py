"""Spatial index of the traffic lanes so BP_Traffic spawns cars on the streets near the player (traffic/traffic.dsl).
Every lane segment start point goes into a 40 m grid cell: GS/GC = start/count per cell into GL/GK (lane, segment),
GX0/GY0 = grid origin (cm), GW/GH = cells. Reads the lane data already stored on BP_Traffic.
import traffic_grid as t; t.run()"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
CELL = 4000.0


def run(max_cars=30):
    bp = unreal.load_asset("/Game/Lumen/Traffic/BP_Traffic")
    ARR = importlib.import_module("editor_toolset.toolsets.blueprint").ContainerType.ARRAY
    have = [str(v) for v in BT.list_variables(bp)]
    for n in ("GS", "GC", "GL", "GK", "CF"):
        if n not in have:
            BT.add_variable(bp, n, "int", None, ARR)
    for n, t in (("GX0", "float"), ("GY0", "float"), ("GW", "int"), ("GH", "int"), ("GXc", "int"), ("GYc", "int"), ("GPick", "int"),
                 ("RoadQ", "bool"), ("Wanted", "int"), ("NPol", "int"), ("TCF", "int"), ("BestL", "int"), ("BestD", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    if not [x for x in BT.list_graphs(bp) if x.get_name() == "OnRoad"]:
        g = BT.add_function_graph(bp, "OnRoad")
        BT.add_function_param(g, "P", "Vector", True)
    BT.compile_blueprint(bp)
    cdo = unreal.get_default_object(bp.generated_class())
    LP = list(cdo.get_editor_property("LP"))
    LS = list(cdo.get_editor_property("LS"))
    LC = list(cdo.get_editor_property("LC"))
    xs = [p.x for p in LP]
    ys = [p.y for p in LP]
    x0, y0 = min(xs) - 10.0, min(ys) - 10.0
    gw = int((max(xs) - x0) // CELL) + 1
    gh = int((max(ys) - y0) // CELL) + 1
    cells = {}
    for l, (s, c) in enumerate(zip(LS, LC)):
        for k in range(c - 1):
            p = LP[s + k]
            key = int((p.y - y0) // CELL) * gw + int((p.x - x0) // CELL)
            cells.setdefault(key, []).append((l, k))
    GS, GC, GL, GK = [], [], [], []
    for cell in range(gw * gh):
        items = cells.get(cell, [])
        GS.append(len(GL))
        GC.append(len(items))
        for l, k in items:
            GL.append(l)
            GK.append(k)
    for n, v in (("GS", GS), ("GC", GC), ("GL", GL), ("GK", GK), ("GX0", x0), ("GY0", y0), ("GW", gw), ("GH", gh),
                 ("MaxCars", max_cars)):
        cdo.set_editor_property(n, v)
    import traffic_ue
    traffic_ue._put(bp, "OnRoad", "traffic/OnRoad.dsl")
    traffic_ue._put(bp, "DropCar", "traffic/DropCar.dsl")
    traffic_ue._put(bp, "EventGraph", "traffic/traffic.dsl")
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return {"cells": gw * gh, "grid": [gw, gh], "segments": len(GL), "filled": sum(1 for c in GC if c),
            "status": str(bp.get_editor_property("status"))}
