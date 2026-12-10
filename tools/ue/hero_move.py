"""Third-person feel like GTA: the camera orbits freely with the mouse, the hero turns smoothly to face where he
moves (never snaps to the camera), and the camera follows without swimming.
import hero_move; hero_move.apply()"""
import unreal

HERO = "/Game/Lumen/BP_LumenHero"


def _comps(bp):
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    out = {}
    for h in subs.k2_gather_subobject_data_for_blueprint(bp):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if o is not None:
            out.setdefault(o.get_class().get_name(), []).append(o)
    return out


def _find_hero():
    bp = unreal.load_asset(HERO)
    if bp is None:
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        for a in ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Blueprint")):
            if str(a.asset_name) == "BP_LumenHero":
                bp = unreal.load_asset(str(a.package_name))
    return bp


def apply(arm=330.0, lag=14.0, turn=600.0):
    bp = _find_hero()
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("bUseControllerRotationYaw", False)
    cdo.set_editor_property("bUseControllerRotationPitch", False)
    cdo.set_editor_property("bUseControllerRotationRoll", False)
    c = _comps(bp)
    for m in c.get("CharacterMovementComponent", []):
        m.set_editor_property("orient_rotation_to_movement", True)
        m.set_editor_property("use_controller_desired_rotation", False)
        m.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=turn, roll=0.0))
        # GTA-like weight: quick to start, a short stop
        m.set_editor_property("max_acceleration", 1400.0)
        m.set_editor_property("braking_deceleration_walking", 1400.0)
        m.set_editor_property("braking_friction_factor", 1.0)
    for s in c.get("SpringArmComponent", []):
        s.set_editor_property("target_arm_length", arm)
        s.set_editor_property("use_pawn_control_rotation", True)
        s.set_editor_property("enable_camera_lag", True)
        s.set_editor_property("camera_lag_speed", lag)
        s.set_editor_property("camera_lag_max_distance", 60.0)
        s.set_editor_property("enable_camera_rotation_lag", False)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return bp.get_path_name()
