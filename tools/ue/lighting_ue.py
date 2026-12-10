"""Daylight look pass: brighter shade (sky light, exposure, bounce), warmer living skin on the hero, morning start.
lighting_ue.apply()  - editor open, NYC_Midtown loaded; saves what it changes."""
import unreal

HERO_SKIN = [
    "/Game/MetaHumans/Vikas/Unpacked/MH_Vikas/Face/Materials/MI_Face_Skin_Baked_LOD3_VT",
    "/Game/MetaHumans/Vikas/Unpacked/MH_Vikas/Face/Materials/MI_Face_Skin_Baked_LOD5to7_VT",
    "/Game/MetaHumans/Vikas/Unpacked/MH_Vikas/Body/Materials/MI_Body_Baked_VT",
]
SKIN_VALUE = 1.22       # Basecolor Global Value Post-Bake (1 = as baked)
SKIN_SSS = 1.0          # Fake SSS Strength (0.8 baked) - softer, less "plastic" shading
START_HOUR = 10.5


def skin():
    M = unreal.MaterialEditingLibrary
    for p in HERO_SKIN:
        mi = unreal.load_asset(p)
        if not mi:
            continue
        M.set_material_instance_scalar_parameter_value(mi, "Basecolor Global Value Post-Bake", SKIN_VALUE)
        M.set_material_instance_scalar_parameter_value(mi, "Fake SSS Strength", SKIN_SSS)
        M.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)


def level():
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = {}
    for a in es.get_all_level_actors():
        lab = a.get_actor_label()
        if lab == "PPV_City":
            st = a.settings
            st.set_editor_property("override_auto_exposure_bias", True)
            st.set_editor_property("auto_exposure_bias", 0.55)
            st.set_editor_property("override_indirect_lighting_intensity", True)
            st.set_editor_property("indirect_lighting_intensity", 1.3)
            a.settings = st
            out[lab] = "ok"
        elif lab == "TimeOfDay":
            try:
                a.set_editor_property("Hours", START_HOUR)
                out[lab] = "hours"
            except Exception as e:
                out[lab] = str(e)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return out


def tod_default():
    bp = unreal.load_asset("/Game/Lumen/BP_TimeOfDay")
    cdo = unreal.get_default_object(bp.generated_class())
    try:
        cdo.set_editor_property("Hours", START_HOUR)
    except Exception as e:
        return str(e)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return "ok"


def apply():
    import install_dsl
    r = {"dsl": install_dsl.put("/Game/Lumen/BP_TimeOfDay", "EventGraph", "time_of_day.dsl")}
    skin()
    r["cdo"] = tod_default()
    r["level"] = level()
    return r
