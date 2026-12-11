"""Vikas's on-foot movement feel (11 Dec 2026): the template values turned him on the spot (600 deg/s) and stopped him
softly; now he turns like a person (450 deg/s), picks up speed with weight (1150), stops firmly (1700), keeps some
control in the air but slows his drift (falling braking 450) and jumps a human height (480).
The walk/run speeds (284 / 568) are set every tick by BP_DriveManager (Shift / auto-run).  import hero_move_ue; hero_move_ue.run()"""
import unreal


def run():
    bp = unreal.load_asset("/Game/Lumen/BP_LumenHero")
    cm = unreal.get_default_object(bp.generated_class()).get_editor_property("character_movement")
    for k, v in (("rotation_rate", unreal.Rotator(0, 0, 450)), ("max_acceleration", 1150.0),
                 ("braking_deceleration_walking", 1700.0), ("braking_deceleration_falling", 450.0),
                 ("jump_z_velocity", 480.0)):
        cm.set_editor_property(k, v)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return unreal.EditorAssetLibrary.save_loaded_asset(bp)
