"""The chase camera's spring arm collides on the Camera channel. Small things (furniture, drying cloth and nets,
carts, poles, signs - the *_Props meshes of the Koliwada houses and the registry, and the India street props) must not
shove the camera into the hero's head: they ignore the Camera channel but still block walking and bullets.
import camera_clear; camera_clear.run()"""
import unreal


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = {"props": 0, "hism": 0}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        if lab.endswith("_Props") and isinstance(a, unreal.StaticMeshActor):
            c = a.static_mesh_component
            c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
            n["props"] += 1
        if lab.startswith("IN_"):
            for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
                n["hism"] += 1
    unreal.EditorLevelLibrary.save_current_level()
    return n
