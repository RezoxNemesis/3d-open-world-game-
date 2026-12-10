"""Underwater look: an unbound PostProcessVolume tagged Underwater, blend weight 0 (gt/Dive.dsl turns it to 1 when the
camera is below the sea surface): blue-green tint, lower saturation and contrast, heavy vignette, soft bloom.
Also gives BP_DriveManager a full breath (30 s). import underwater_ue as u; u.run()"""
import unreal


def run():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    v = next((a for a in es.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume) and "Underwater" in [str(t) for t in a.tags]), None)
    if v is None:
        v = es.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
        v.set_actor_label("PPV_Underwater")
        v.tags = ["Underwater"]
    v.set_editor_property("unbound", True)
    v.set_editor_property("blend_weight", 0.0)
    v.set_editor_property("priority", 50.0)
    s = v.get_editor_property("settings")
    for k, val in (("color_gain", unreal.Vector4(0.42, 0.72, 0.85, 1.0)), ("color_saturation", unreal.Vector4(0.75, 0.75, 0.75, 1.0)),
                   ("color_contrast", unreal.Vector4(0.85, 0.85, 0.85, 1.0)), ("vignette_intensity", 0.75),
                   ("bloom_intensity", 1.2), ("scene_color_tint", unreal.LinearColor(0.55, 0.85, 0.95, 1.0))):
        try:
            s.set_editor_property("override_" + k, True)
        except Exception:
            pass
        s.set_editor_property(k, val)
    v.set_editor_property("settings", s)
    dm = unreal.load_asset("/Game/Lumen/BP_DriveManager")
    unreal.get_default_object(dm.generated_class()).set_editor_property("BreathLeft", 30.0)
    unreal.EditorAssetLibrary.save_loaded_asset(dm)
    unreal.EditorLevelLibrary.save_current_level()
    return v.get_actor_label()
