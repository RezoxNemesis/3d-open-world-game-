"""Police SUV siren: imports assets/audio/S_Siren_Loop.wav (looping) and SA_Siren (heard ~120 m away).
The lights and sound are attached to police cars in traffic/traffic.dsl. import police_fx as p; p.run()"""
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DST = "/Game/Lumen/Audio"
EAL = unreal.EditorAssetLibrary


def run():
    t = unreal.AssetImportTask()
    t.filename = os.path.join(REPO, "assets", "audio", "S_Siren_Loop.wav")
    t.destination_path = DST
    t.automated = True
    t.replace_existing = True
    t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    w = unreal.load_asset(DST + "/S_Siren_Loop")
    w.set_editor_property("looping", True)
    EAL.save_loaded_asset(w)
    path = DST + "/SA_Siren"
    a = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "SA_Siren", DST, unreal.SoundAttenuation, None)
    s = a.get_editor_property("attenuation")
    s.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(800, 0, 0))
    s.set_editor_property("falloff_distance", 12000.0)
    s.set_editor_property("spatialize", True)
    a.set_editor_property("attenuation", s)
    EAL.save_loaded_asset(a)
    return {"siren": bool(w), "att": bool(a)}
