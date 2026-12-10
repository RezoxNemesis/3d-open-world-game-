"""Every visible part of the hero (body, face, grooms, outfits) on the same lighting channels, so the character
fill light (channel 1) lights the face as much as the body.  import hero_light; hero_light.report() / apply()"""
import unreal

HERO = "/Game/Lumen/BP_LumenHero"


def _comps():
    bp = unreal.load_asset(HERO)
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    L = unreal.SubobjectDataBlueprintFunctionLibrary
    out = []
    for h in subs.k2_gather_subobject_data_for_blueprint(bp):
        o = L.get_object(L.get_data(h))
        if o and isinstance(o, unreal.PrimitiveComponent):
            out.append(o)
    return bp, out


def report():
    bp, cs = _comps()
    r = []
    for c in cs:
        lc = c.get_editor_property("lighting_channels")
        r.append((c.get_name(), lc.get_editor_property("channel0"), lc.get_editor_property("channel1"), c.get_editor_property("visible")))
    return r


def apply():
    bp, cs = _comps()
    for c in cs:
        if c.get_class().get_name() in ("SkeletalMeshComponent", "GroomComponent"):
            c.modify()
            lc = c.get_editor_property("lighting_channels")
            lc.set_editor_property("channel0", True)
            lc.set_editor_property("channel1", True)
            c.set_editor_property("lighting_channels", lc)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return report()
