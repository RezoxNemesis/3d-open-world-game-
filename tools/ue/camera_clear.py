"""The chase camera's spring arm collides on the Camera channel. Small things (furniture, drying cloth and nets,
- the *_Props meshes of the Koliwada houses and the registry) must not
shove the camera into the hero's head: they ignore the Camera channel but still block walking and bullets.
import camera_clear; camera_clear.run()"""
import unreal


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = {"props": 0}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        if lab.endswith("_Props") and isinstance(a, unreal.StaticMeshActor):
            c = a.static_mesh_component
            c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
            n["props"] += 1
        # NOT the India HISM props: changing collision on an instanced set rebuilds every instance's physics body;
        # on 11 Dec 2026 that took the editor past 23 GB (killed). Set it at placement in india_ue if ever needed.
    unreal.EditorLevelLibrary.save_current_level()
    return n
