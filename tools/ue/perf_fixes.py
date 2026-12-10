"""Per-frame GPU cost fixes found by the 1080p profile (Dec 2026, RTX 3050):
 * street trees: wind stops beyond 35 m, and wind no longer invalidates the cached virtual shadow pages (Rigid)
 * facade decoration + small street props + traffic cars: out of the global distance field (no per-frame SDF updates
   from moving cars, ~800k tiny instances no longer in Lumen's distance-field scene)
perf_fixes.run() -> report"""
import unreal

DECOR = ("K_win_", "K_ac_unit", "K_cornice_", "K_belt_", "P_awning_", "P_hvac_", "P_meter", "P_hydrant", "P_bike_rack",
         "P_lamp", "Trees_TrunkCollision")


def _set(c, prop, val):
    try:
        c.set_editor_property(prop, val)
        return True
    except Exception:
        return False


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tree_sm = unreal.load_asset("/Game/NYC/Trees/SM_StreetTree_A")
    rep = {"trees": 0, "df_off": 0, "rigid": False}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.get_editor_property("static_mesh") == tree_sm:
                c.set_editor_property("world_position_offset_disable_distance", 3500)
                rep["rigid"] = _set(c, "shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.RIGID)
                rep["trees"] += 1
            elif lab.startswith(DECOR):
                if _set(c, "affect_distance_field_lighting", False):
                    rep["df_off"] += c.get_instance_count()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    # traffic cars move every frame: keep them out of the distance field
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    L = unreal.SubobjectDataBlueprintFunctionLibrary
    bp = unreal.load_asset("/Game/Lumen/Traffic/BP_TrafficCar")
    for h in subs.k2_gather_subobject_data_for_blueprint(bp):
        o = L.get_object(L.get_data(h))
        if isinstance(o, unreal.StaticMeshComponent):
            _set(o, "affect_distance_field_lighting", False)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    import install_dsl
    rep["tod"] = str(install_dsl.put("/Game/Lumen/BP_TimeOfDay", "EventGraph", "time_of_day.dsl"))
    return rep
