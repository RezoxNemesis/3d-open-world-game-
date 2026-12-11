"""Zoya's rival car for Mission 8 (the Marine Drive race): /Game/Lumen/BP_Rival (graph tools/ue/rival/EventGraph.dsl)
with the traffic car body painted Zoya red, placed once in the level ("Zoya_Car") with its Route baked: a point every
25 m along Neel Marine Drive from the start to the north end of the bay and back, 3.5 m west of the centre line going
north and 3.5 m east coming back (so it never drives through the player's line), at ground height.
import rival_ue; rival_ue.run()"""
import importlib
import math
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
ARR = importlib.import_module("editor_toolset.toolsets.blueprint").ContainerType.ARRAY
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
PATH = "/Game/Lumen/BP_Rival"
BASE = 2700.0          # cm/s (97 km/h) before rubber-banding


def paint():
    path = "/Game/Lumen/Traffic/MI_TC_Paint_Zoya"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(
        "MI_TC_Paint_Zoya", "/Game/Lumen/Traffic", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    unreal.MaterialEditingLibrary.set_material_instance_parent(mi, unreal.load_asset("/Game/Lumen/Traffic/M_TC_Paint"))
    unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(0.55, 0.015, 0.02, 1))
    EAL.save_loaded_asset(mi)
    return mi


def blueprint():
    import boat_ue
    import traffic_ue
    if EAL.does_asset_exist(PATH):
        bp = unreal.load_asset(PATH)
    else:
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_Rival", "/Game/Lumen", unreal.Blueprint, f)
    body = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Body")
    sm = unreal.load_asset("/Game/Lumen/Traffic/SM_TrafficCar")
    body.set_editor_property("static_mesh", sm)
    mi = paint()
    for i, sl in enumerate(sm.get_editor_property("static_materials")):
        if str(sl.get_editor_property("material_slot_name")) == "TC_Paint":
            body.set_material(i, mi)
    body.set_collision_profile_name("BlockAllDynamic")
    arm = boat_ue._add(bp, "Body", unreal.SpringArmComponent, "Arm")        # -racetest / cutscenes: a chase view
    arm.set_editor_property("target_arm_length", 900.0)
    arm.set_editor_property("relative_location", unreal.Vector(0, 0, 180.0))
    arm.set_editor_property("relative_rotation", unreal.Rotator(-12.0, 0, 0))
    arm.set_editor_property("do_collision_test", False)
    boat_ue._add(bp, "Arm", unreal.CameraComponent, "Cam")
    have = [str(v) for v in BT.list_variables(bp)]
    if "Route" not in have:
        BT.add_variable(bp, "Route", "Vector", None, ARR)
    for n, t in (("I", "int"), ("Frac", "float"), ("Done", "bool"), ("Base", "float"), ("ShotT", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("Base", BASE)
    return bp, traffic_ue._put(bp, "EventGraph", "rival/EventGraph.dsl")


def route():
    """world points (cm) along Marine Drive, start (map y -130) -> north end (y 1880) -> back (y -100)"""
    import missions_ue as M
    pts = []
    legs = ((-130.0, 1880.0, -350.0), (1880.0, -100.0, 350.0))        # lane offset in cm (x): west going north
    for y0, y1, off in legs:
        n = int(abs(y1 - y0) / 25.0)
        for k in range(n + 1):
            y = y0 + (y1 - y0) * k / n
            x = (M._coast_x(y) - 45.0) * 100.0 + off
            g = M.find_roof(x, -y * 100.0, top=6000.0)
            pts.append(unreal.Vector(g[0], g[1], g[2] + 10.0))
    return pts


def place(bp):
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label() == "Zoya_Car":
            es.destroy_actor(a)
    pts = route()
    cdo = unreal.get_default_object(bp.generated_class())          # one Zoya: the route lives on the class defaults
    cdo.set_editor_property("Route", pts)
    cdo.set_editor_property("Base", BASE)
    EAL.save_loaded_asset(bp)
    a = es.spawn_actor_from_class(bp.generated_class(), pts[0], unreal.Rotator(0, 0, -90.0))
    a.set_actor_label("Zoya_Car"); a.set_folder_path("Missions")
    unreal.EditorLevelLibrary.save_current_level()
    return len(pts)


def run():
    bp, st = blueprint()
    return {"bp": st, "route_points": place(bp)}
