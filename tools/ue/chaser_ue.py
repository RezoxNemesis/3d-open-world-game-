"""BP_Chaser (Mission 14 Kabir): a motorbike someone rides away from Vikas (graph tools/ue/chaser/EventGraph.dsl).
Built from the motorbike's own parts (Parts2: body, front, wheels) in the same layout as BP_Motorbike, placed once
("Kabir_Bike"), Route baked on the CDO: a point every 10 m from behind the fish auction on Bandar Port Road, north
up the port road, round its bend and up to the Koliwada slipway on the coast, at ground height.
import chaser_ue; chaser_ue.run()"""
import importlib
import json
import math
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
ARR = importlib.import_module("editor_toolset.toolsets.blueprint").ContainerType.ARRAY
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PATH = "/Game/Lumen/BP_Chaser"
PARTS = "/Game/NYC/Vehicles/Bike/Parts2/%s/%s/StaticMeshes/%s.%s"
SPOTS = os.path.expanduser("~/Games/LumenCity/chaser_spots.json")
# map metres: behind the fish auction on the port road, north, the bend, up to the slipway (lane 2.5 m east of centre)
WAY = [(1342.5, -1520.0), (1342.5, -770.0), (1300.0, -745.0), (1162.5, -722.0), (1162.5, -430.0), (1185.0, -410.0),
       (1202.0, -405.0)]


def blueprint():
    import boat_ue
    importlib.reload(boat_ue)
    if not EAL.does_asset_exist(PATH):
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        AT.create_asset("BP_Chaser", "/Game/Lumen", unreal.Blueprint, f)
    bp = unreal.load_asset(PATH)
    lean = boat_ue._add(bp, None, unreal.SceneComponent, "Lean")
    lean.set_editor_property("relative_location", unreal.Vector(0, 0, 3))
    body = boat_ue._add(bp, "Lean", unreal.StaticMeshComponent, "Body")
    body.set_editor_property("static_mesh", unreal.load_asset(PARTS % ("body", "body", "body", "body")))
    wr = boat_ue._add(bp, "Lean", unreal.StaticMeshComponent, "WheelR")
    wr.set_editor_property("static_mesh", unreal.load_asset(PARTS % ("wheel_R", "wheel_R", "wheel_R", "wheel_R")))
    wr.set_editor_property("relative_location", unreal.Vector(-67.31, 0, 34.48))
    piv = boat_ue._add(bp, "Lean", unreal.SceneComponent, "SteerPivot")
    piv.set_editor_property("relative_location", unreal.Vector(43.27, 0, 90.0))
    piv.set_editor_property("relative_rotation", unreal.Rotator(0, 25, 0))
    fr = boat_ue._add(bp, "SteerPivot", unreal.StaticMeshComponent, "Front")
    fr.set_editor_property("static_mesh", unreal.load_asset(PARTS % ("front", "front", "front", "front")))
    fr.set_editor_property("relative_rotation", unreal.Rotator(0, -25, 0))
    wf = boat_ue._add(bp, "SteerPivot", unreal.StaticMeshComponent, "WheelF")
    wf.set_editor_property("static_mesh", unreal.load_asset(PARTS % ("wheel_F", "wheel_F", "wheel_F", "wheel_F")))
    wf.set_editor_property("relative_location", unreal.Vector(2.72, 0, -62.53))
    wf.set_editor_property("relative_rotation", unreal.Rotator(0, -25, 0))
    for c in (body, wr, fr, wf):
        c.set_collision_profile_name("NoCollision")
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
    have = [str(v) for v in BT.list_variables(bp)]
    if "Route" not in have:
        BT.add_variable(bp, "Route", "Vector", None, ARR)
    for n, t in (("I", "int"), ("Frac", "float"), ("Done", "bool"), ("Run", "bool"), ("Base", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return bp


def route():
    world = unreal.EditorLevelLibrary.get_editor_world()
    pts = []
    for (ax, ay), (bx, by) in zip(WAY, WAY[1:]):
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L / 10.0))
        for k in range(n):
            pts.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
    pts.append(WAY[-1])
    out = []
    for x, y in pts:
        X, Y = x * 100.0, -y * 100.0
        h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(X, Y, 4000), unreal.Vector(X, Y, -3000),
                                                   unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                   unreal.DrawDebugTrace.NONE, True)
        out.append(unreal.Vector(X, Y, h.to_tuple()[4].z if h else 1100.0))
    return out


def run():
    bp = blueprint()
    r = route()
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("Route", r)
    cdo.set_editor_property("Base", 1900.0)
    cdo.set_editor_property("Run", False)
    EAL.save_loaded_asset(bp)
    import install_dsl
    importlib.reload(install_dsl)
    st = install_dsl.put(PATH, "EventGraph", "chaser/EventGraph.dsl")
    for a in EAS.get_all_level_actors():
        if a.get_actor_label() == "Kabir_Bike":
            EAS.destroy_actor(a)
    a = EAS.spawn_actor_from_class(bp.generated_class(), r[0], unreal.Rotator(0, 0, 90))
    a.set_actor_label("Kabir_Bike"); a.set_folder_path("Missions")
    a.tags = [unreal.Name("NoPeds")]
    out = {"start": tuple(r[0].to_tuple()), "deal": (r[0].x - 400.0, r[0].y, r[0].z),
           "bike": (r[0].x - 600.0, r[0].y + 1200.0, r[0].z), "end": tuple(r[-1].to_tuple()), "points": len(r)}
    json.dump(out, open(SPOTS, "w"), indent=1)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out, str(st)


def spots():
    return json.load(open(SPOTS)) if os.path.exists(SPOTS) else None
