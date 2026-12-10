"""Stability + performance: the facade decoration kits (window frames, sills, AC units, cornices, belt courses, awnings,
roof HVAC) were ~800 000 instanced bodies with full physics collision.  Nothing ever touches them (the building walls
behind carry the collision), but every one sat in Chaos' acceleration structure: huge pending-update arrays that made
the packaged game abort inside Chaos::FPendingSpatialDataQueue::Remove (SIGABRT), plus CPU/RAM cost.
Street props people and cars do hit (lamps, meters, hydrants, bike racks, tree trunks) keep their collision.
facade_nocollide.run() -> report"""
import unreal

DECOR = ("K_win_", "K_ac_unit", "K_cornice_", "K_belt_", "P_awning_", "P_hvac_")


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    off, kept = 0, 0
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
                continue
            if lab.startswith(DECOR):
                c.set_collision_profile_name("NoCollision")
                c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                c.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
                off += c.get_instance_count()
            else:
                kept += c.get_instance_count()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {"collision_off_instances": off, "still_colliding_instances": kept}
