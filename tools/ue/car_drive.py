"""Lumen GT driving flow in Unreal: driver animations (from tools/blender/car_anims.py) and helpers.
Run in the editor:  import car_drive as d; d.import_anims(); d.door_axis_test()"""
import os
import unreal

ANIMS = "/Game/Lumen/Anims"
SKEL = "/Game/Characters/Mannequins/Meshes/SK_Mannequin"
SRC = os.path.expanduser("~/Games/LumenNYC/work/car_anim/")
GT = "/Game/Lumen/Vehicles/LumenGT"


def import_anims(names=("A_GT_Enter", "A_GT_Sit", "A_GT_LookBack"), src=None, skel_path=None):
    skel = unreal.load_asset(skel_path or SKEL)
    tasks = []
    for n in names:
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", False)
        ui.set_editor_property("import_animations", True)
        ui.set_editor_property("import_as_skeletal", True)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
        ui.set_editor_property("skeleton", skel)
        ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False)
        ad = ui.get_editor_property("anim_sequence_import_data")
        ad.set_editor_property("import_bone_tracks", True)
        ad.set_editor_property("remove_redundant_keys", False)
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", (src or SRC) + n + ".fbx")
        t.set_editor_property("destination_path", ANIMS)
        t.set_editor_property("destination_name", n)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        t.set_editor_property("options", ui)
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    out = {}
    for n in names:
        a = unreal.load_asset(ANIMS + "/" + n)
        out[n] = round(a.get_play_length(), 2) if a else None
    return out


def _spawn_gt():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cls = unreal.load_asset(GT + "/BP_LumenGT").generated_class()
    a = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 30000), unreal.Rotator(0, 0, 0))
    return eas, a


def door_axis_test(var="RDoorFrontL", bone="door_front_l"):
    """Which rotator component swings the driver door out (towards -Y in UE = car left)?"""
    eas, a = _spawn_gt()
    c = a.get_component_by_class(unreal.SkeletalMeshComponent)
    c.set_update_animation_in_editor(True)
    res = {}
    c.tick_animation(0.05, False); c.refresh_bone_transforms()
    q0 = c.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT).rotation
    for name, rot in (("roll", unreal.Rotator(30, 0, 0)), ("pitch", unreal.Rotator(0, 30, 0)), ("yaw", unreal.Rotator(0, 0, 30))):
        ai = c.get_anim_instance()
        ai.set_editor_property(var, rot)
        c.tick_animation(0.05, False)
        c.refresh_bone_transforms()
        q1 = c.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT).rotation
        v = q1.rotate_vector(q0.unrotate_vector(unreal.Vector(-86, 0, 0)))
        res[name] = [round(v.x, 1), round(v.y, 1), round(v.z, 1)]
    eas.destroy_actor(a)
    return res
