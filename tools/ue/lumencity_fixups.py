"""Fix-ups after moving to our own city map (/Game/Lumen/Maps/LumenCity): what the NYC level had set on actors that the
new city's actors must carry too.  import lumencity_fixups as f; f.run()
  - the street lamp HISM carries the "LampHISM" tag (BP_LampPool finds the lamps by it; without it: Accessed None
    every tick and no lamp light at night)
  - light/heavy prop HISMs carry PhysLight/PhysHeavy + PhysProp (prop_physics.dsl knocks them over)
  - one drivable BP_LumenGT parked on Bandar Port Road by Koliwada (the clip/autotest car spot), the motorbike next to it
  - the PlayerStart on the quay faces north along the shop fronts
  - the hero carries a NavigationInvoker: the navmesh is generated only around him (the whole 4.4 x 4 km city at once
    stalled the game for seconds); DefaultEngine.ini must have bGenerateNavigationOnlyAroundNavigationInvokers=True"""
import unreal

TAXI = "/Game/Lumen/Vehicles/LumenGT/BP_LumenGT"
BIKE = "/Game/NYC/Vehicles/Bike/BP_Motorbike"
LIGHT = ("P_trash_bags_", "P_litter_bin")
HEAVY = ("P_bench", "P_bike_rack")
CAR_AT = (unreal.Vector(116300.0, 38000.0, 1150.0), -90.0)
BIKE_AT = (unreal.Vector(116650.0, 36600.0, 1150.0), -90.0)


def tags():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = {"lamp": 0, "light": 0, "heavy": 0}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        t = [str(x) for x in a.tags]
        if lab.startswith("P_lamp") and "LampHISM" not in t:
            a.tags = list(a.tags) + ["LampHISM"]
            n["lamp"] += 1
        if lab.startswith(LIGHT) and "PhysProp" not in t:
            a.tags = list(a.tags) + ["PhysLight", "PhysProp"]
            n["light"] += 1
        if lab.startswith(HEAVY) and "PhysProp" not in t:
            a.tags = list(a.tags) + ["PhysHeavy", "PhysProp"]
            n["heavy"] += 1
    return n


def vehicles():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    taxi = unreal.load_asset(TAXI).generated_class()
    bike = unreal.load_asset(BIKE).generated_class()
    have_t = [a for a in es.get_all_level_actors() if a.get_class() == taxi]
    if not have_t:
        a = es.spawn_actor_from_class(taxi, CAR_AT[0], unreal.Rotator(0, 0, CAR_AT[1]))
        a.set_actor_label("ParkedLumenGT")
    else:
        have_t[0].set_actor_location_and_rotation(CAR_AT[0], unreal.Rotator(0, 0, CAR_AT[1]), False, True)
    for a in es.get_all_level_actors():
        if a.get_class() == bike:
            a.set_actor_location_and_rotation(BIKE_AT[0], unreal.Rotator(0, 0, BIKE_AT[1]), False, True)
        if a.get_class().get_name() == "PlayerStart":
            a.set_actor_rotation(unreal.Rotator(0, 0, -90.0), False)
    return True


def invoker():
    """NavigationInvoker on the hero blueprint: navmesh tiles within 70 m are built, dropped beyond 95 m"""
    import boat_ue
    bp = unreal.load_asset("/Game/Lumen/BP_LumenHero")
    c = boat_ue._add(bp, None, unreal.NavigationInvokerComponent, "NavInvoker")
    for k, v in (("tile_generation_radius", 7000.0), ("tile_removal_radius", 9500.0)):
        try:
            c.set_editor_property(k, v)
        except Exception as e:
            print("invoker prop", k, e)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return str(bp.get_editor_property("status"))


def run(add_invoker=False):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert w.get_path_name().startswith("/Game/Lumen/Maps/LumenCity")
    out = {"tags": tags(), "vehicles": vehicles()}
    if add_invoker:                      # BP_LumenHero already has one (NavigationInvokerComponent from the NYC work)
        out["invoker"] = invoker()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return out
