"""Realism pass on the city's light (11 Dec 2026). The grade was punchy (saturation 1.12, contrast 1.08, bloom 0.55),
which reads as a game. Now: neutral saturation and contrast, local exposure (keeps bright skies and dark alleys both
readable, as a camera would), softer bloom, a touch of film grain, stronger ambient occlusion in corners; the sun gets a
real angular size (soft shadow edges) and contact shadows (feet and hands meet the ground), the moon a little too.
Costs measured with perf_packaged after the change.  import lighting_ue; lighting_ue.run()"""
import unreal


def _pp(s, **kw):
    for k, v in kw.items():
        try:
            s.set_editor_property("override_" + k, True)
        except Exception:
            pass
        s.set_editor_property(k, v)


def run():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = {}
    for a in eas.get_all_level_actors():
        lab = a.get_actor_label()
        if isinstance(a, unreal.PostProcessVolume) and lab == "PPV_City":
            s = a.get_editor_property("settings")
            _pp(s, color_saturation=unreal.Vector4(1.02, 1.02, 1.02, 1.0), color_contrast=unreal.Vector4(1.03, 1.03, 1.03, 1.0),
                bloom_intensity=0.35, film_grain_intensity=0.06, ambient_occlusion_intensity=0.8,
                ambient_occlusion_radius=120.0, local_exposure_highlight_contrast_scale=0.75,
                local_exposure_shadow_contrast_scale=0.85, white_temp=6300.0, vignette_intensity=0.25)
            a.set_editor_property("settings", s)
            out[lab] = "graded"
        if isinstance(a, unreal.DirectionalLight):
            c = a.get_component_by_class(unreal.DirectionalLightComponent)
            sun = lab != "Moon"
            c.set_editor_property("light_source_angle", 0.9 if sun else 0.6)
            c.set_editor_property("contact_shadow_length", 0.03)
            c.set_editor_property("contact_shadow_length_in_ws", False)
            out[lab] = "soft+contact"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out
