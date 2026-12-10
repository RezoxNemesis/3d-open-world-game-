"""Boats: imports Salim's fishing boat (tools/blender/boat_build.py -> ~/Games/LumenCity/boats), makes BP_Boat (a Pawn
that drives itself on the sea surface, boat/boat.dsl) with a chase camera, and moors a few boats.
import boat_ue as b; b.run(spots=[(x, y, yaw), ...])"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
LIB = unreal.SubobjectDataBlueprintFunctionLibrary
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/Games/LumenCity/boats")
DIR = "/Game/Lumen/Boats"
EAL = unreal.EditorAssetLibrary


def import_mesh():
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC + "/SM_Boat_Salim.fbx")
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", "SM_Boat_Salim")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
    t.set_editor_property("options", o)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(DIR + "/SM_Boat_Salim")


def _comps(bp):
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = subs.k2_gather_subobject_data_for_blueprint(bp)
    return subs, hs, {LIB.get_object(LIB.get_data(h)).get_name().replace("_GEN_VARIABLE", ""): h for h in hs}


def _add(bp, parent, cls, name):
    subs, hs, names = _comps(bp)
    if name in names:
        return LIB.get_object(LIB.get_data(names[name]))
    h, _ = subs.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=names[parent] if parent else hs[0],
                                                               new_class=cls, blueprint_context=bp))
    subs.rename_subobject(h, name)
    return LIB.get_object(LIB.get_data(h))


def make_bp(sm):
    path = DIR + "/BP_Boat"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Pawn)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_Boat", DIR, unreal.Blueprint, f)
    body = _add(bp, None, unreal.StaticMeshComponent, "Body")
    body.set_editor_property("static_mesh", sm)
    body.set_collision_profile_name("BlockAllDynamic")
    body.set_editor_property("can_ever_affect_navigation", False)
    arm = _add(bp, "Body", unreal.SpringArmComponent, "Arm")
    arm.set_editor_property("target_arm_length", 1150.0)
    arm.set_editor_property("relative_location", unreal.Vector(0, 0, 260))
    arm.set_editor_property("relative_rotation", unreal.Rotator(0, -13, 0))
    arm.set_editor_property("use_pawn_control_rotation", False)
    arm.set_editor_property("enable_camera_lag", True)
    arm.set_editor_property("enable_camera_rotation_lag", True)
    arm.set_editor_property("camera_lag_speed", 4.0)
    arm.set_editor_property("camera_rotation_lag_speed", 3.0)
    arm.set_editor_property("inherit_pitch", False)
    arm.set_editor_property("inherit_roll", False)
    _add(bp, "Arm", unreal.CameraComponent, "Cam")
    have = [str(v) for v in BT.list_variables(bp)]
    for n in ("Yaw", "Spd"):
        if n not in have:
            BT.add_variable(bp, n, "float")
    if "Eng" not in have:
        BT.add_object_variable(bp, "Eng", unreal.AudioComponent.static_class())
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["Boat"])
    import traffic_ue
    traffic_ue._put(bp, "EventGraph", "boat/boat.dsl")
    EAL.save_loaded_asset(bp)
    return bp


def run(spots=(), mesh=True):
    sm = import_mesh() if mesh else unreal.load_asset(DIR + "/SM_Boat_Salim")
    bp = make_bp(sm)
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in es.get_all_level_actors() if a.get_class() == bp.generated_class()]
    for a in old:
        es.destroy_actor(a)
    placed = []
    for x, y, yaw in spots:
        a = es.spawn_actor_from_class(bp.generated_class(), unreal.Vector(x, y, 0), unreal.Rotator(0, 0, yaw))
        a.set_actor_label("Boat_%d" % len(placed))
        placed.append(a.get_actor_label())
    unreal.EditorLevelLibrary.save_current_level()
    b = sm.get_bounding_box()
    return {"bp": str(bp.get_editor_property("status")), "size": [round(b.max.x - b.min.x), round(b.max.z - b.min.z)], "placed": placed}
