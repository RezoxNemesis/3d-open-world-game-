"""Game audio: import the synthesized WAVs (tools/audio/synth.py), attenuation presets, then the Blueprint hooks
(ambience in BP_TimeOfDay, footsteps + engine in BP_DriveManager, traffic engines in BP_TrafficCar).
import audio_ue as a; a.sounds(); a.hooks()"""
import importlib
import os
import subprocess
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.expanduser("~/Games/LumenCity/audio")   # synth.py output (needs numpy; made in the cloud workspace)
DST = "/Game/Lumen/Audio"
LOOPS = ("S_Engine", "S_Amb")
EAL = unreal.EditorAssetLibrary


def sounds(regen=False):
    if regen or not os.path.isdir(WORK):
        r = subprocess.run(["python3", os.path.join(REPO, "tools", "audio", "synth.py"), WORK], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr)
    tasks = []
    for f in sorted(os.listdir(WORK)):
        if not f.endswith(".wav"):
            continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(WORK, f)
        t.destination_path = DST
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    out = []
    for f in sorted(os.listdir(WORK)):
        n = f[:-4]
        w = unreal.load_asset("%s/%s" % (DST, n))
        if w is None:
            continue
        w.set_editor_property("looping", n.startswith(LOOPS))
        EAL.save_loaded_asset(w)
        out.append(n)
    for name, inner, fall in (("SA_Engine", 400.0, 4500.0), ("SA_Traffic", 250.0, 3500.0), ("SA_Step", 150.0, 1800.0)):
        path = "%s/%s" % (DST, name)
        a = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, DST, unreal.SoundAttenuation, None)
        s = a.get_editor_property("attenuation")
        s.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
        s.set_editor_property("attenuation_shape_extents", unreal.Vector(inner, 0, 0))
        s.set_editor_property("falloff_distance", fall)
        s.set_editor_property("spatialize", True)
        a.set_editor_property("attenuation", s)
        EAL.save_loaded_asset(a)
    return out


def _vars(bp, objs=(), plain=()):
    have = [str(v) for v in BT.list_variables(bp)]
    for n in objs:
        if n not in have:
            BT.add_object_variable(bp, n, unreal.AudioComponent.static_class())
    for n, t in plain:
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)


def hooks():
    import install_dsl
    importlib.reload(install_dsl)
    res = {}
    tod = unreal.load_asset("/Game/Lumen/BP_TimeOfDay")
    _vars(tod, ("AmbDay", "AmbNight"))
    res["tod"] = install_dsl.put("/Game/Lumen/BP_TimeOfDay", "EventGraph", "time_of_day.dsl")
    car = unreal.load_asset("/Game/Lumen/Traffic/BP_TrafficCar") or unreal.load_asset(install_dsl.find_bp("BP_TrafficCar"))
    res["car"] = install_dsl.put(car.get_path_name().split(".")[0], "EventGraph", "traffic/car.dsl")
    dm = unreal.load_asset("/Game/Lumen/BP_DriveManager")
    _vars(dm, ("EngineAC",), (("SPrev", "float"), ("DPrev", "float"), ("FD", "float"), ("StepR", "int")))
    import gt_install
    importlib.reload(gt_install)
    res["gt"] = gt_install.install()
    return res
