"""Physics props + pedestrian knock-downs (prop_physics.dsl).  prop_physics.run(): creates BP_PropPhysics, tags the
prop instance actors, places one manager in the level, lets the hero nudge light objects."""
import importlib
import unreal

LIGHT = ("P_trash_bags_", "P_litter_bin", "P_news_box_")
HEAVY = ("P_meter", "P_bench", "P_bike_rack")


def run():
    import traffic_ue, audio_ue, install_dsl
    for m in (traffic_ue, install_dsl):
        importlib.reload(m)
    bp = traffic_ue.make_bp("BP_PropPhysics")
    audio_ue._vars(bp, (), (("NextTidy", "float"),))
    st = str(install_dsl.put(bp.get_path_name().split(".")[0], "EventGraph", "prop_physics.dsl"))
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = {"light": 0, "heavy": 0}
    have = False
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        tags = [str(t) for t in a.tags]
        if lab.startswith(LIGHT) or lab.startswith(HEAVY):
            tg = "PhysLight" if lab.startswith(LIGHT) else "PhysHeavy"
            if tg not in tags:
                a.tags = list(a.tags) + [tg, "PhysProp"]
            n["light" if tg == "PhysLight" else "heavy"] += 1
        if a.get_class().get_name() == "BP_PropPhysics_C":
            have = True
    if not have:
        es.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 0))
    # hero: walks into light objects and moves them (car-sized masses barely react)
    hero = unreal.load_asset("/Game/Lumen/BP_LumenHero")
    cmc = unreal.get_default_object(hero.generated_class()).get_editor_property("character_movement")
    for k, v in (("enable_physics_interaction", True), ("push_force_factor", 20000.0), ("initial_push_force_factor", 400.0),
                 ("push_force_scaled_to_mass", False), ("touch_force_scaled_to_mass", True)):
        try:
            cmc.set_editor_property(k, v)
        except Exception:
            pass
    unreal.EditorAssetLibrary.save_loaded_asset(hero)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return {"bp": st, "tagged": n}
