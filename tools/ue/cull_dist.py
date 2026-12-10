"""Distance culling for the ~830k Nanite facade/street instances: window frames, AC units, cornices, awnings and
small street props disappear beyond the distance where they are a few pixels (the building wall behind still shows).
Cuts Nanite instance culling, VSM shadow work and render-thread visibility cost.
cull_dist.run() -> {prefix: instances}"""
import unreal

CULL = {"K_win_": 22000, "K_ac_unit": 12000, "K_cornice_": 40000, "K_belt_": 30000, "P_awning_": 22000,
        "P_hvac_": 25000, "P_meter": 7000, "P_hydrant": 7000, "P_bike_rack": 7000, "P_lamp": 30000}


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rep = {}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        for pre, d in CULL.items():
            if lab.startswith(pre):
                for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                    c.set_editor_property("instance_start_cull_distance", int(d * 0.85))
                    c.set_editor_property("instance_end_cull_distance", d)
                    c.set_editor_property("cached_max_draw_distance", float(d))
                    rep[pre] = rep.get(pre, 0) + c.get_instance_count()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return rep
