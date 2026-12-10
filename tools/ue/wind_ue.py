"""Wind atmosphere: MPC_City.Wind (breeze with slow gusts, strong in rain) drives the street-tree sway and a looping
wind sound.  wind_ue.run()"""
import importlib
import os
import unreal


def run():
    import weather_ue, tree_wind, audio_ue, install_dsl
    for m in (weather_ue, tree_wind, audio_ue, install_dsl):
        importlib.reload(m)
    weather_ue.mpc_params()
    snd = weather_ue._import(os.path.expanduser("~/Games/LumenCity/audio/S_Wind_Loop.wav"), "/Game/Lumen/Weather")
    snd.set_editor_property("looping", True)
    unreal.EditorAssetLibrary.save_loaded_asset(snd)
    rep = {"trees": tree_wind.run(rebuild=True)}
    bp = unreal.load_asset("/Game/Lumen/BP_TimeOfDay")
    audio_ue._vars(bp, ("WindAC",))
    rep["tod"] = str(install_dsl.put("/Game/Lumen/BP_TimeOfDay", "EventGraph", "time_of_day.dsl"))
    return rep
