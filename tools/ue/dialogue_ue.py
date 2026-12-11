"""Lumen City voiced dialogue in Unreal (clips + manifest from tools/audio/dialogue_build.py, copied to
~/Games/LumenCity/dialogue/game). import dialogue_ue as d; d.run()
- imports every <id>.wav as a SoundWave into /Game/Lumen/Dialogue/Lines
- BP_Dialogue (Actor, tools/ue/dialogue/Say.dsl, Bark.dsl, EventGraph.dsl): parallel arrays per line, filled on its class defaults:
    DSnd (SoundBase), DDur (float s), DSub (string "Speaker: English"), DGrp (int bark group, -1 for story lines),
    DMS (int start of the line's mouth track in DMouth), DMouth (float 0..1 at 30/s)
- Content/Lumen/Dialogue/dialogue_ids.json: line id -> index, bark group name -> id (for mission scripts)
- one BP_Dialogue actor in the level ("Dialogue"); the HUD (hud/hud.dsl) draws its subtitle"""
import importlib
import json
import os
import unreal

SRC = os.path.expanduser("~/Games/LumenCity/dialogue/game")
DIR = "/Game/Lumen/Dialogue"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
BTm = importlib.import_module("editor_toolset.toolsets.blueprint")
BT = BTm.BlueprintTools
ARR = BTm.ContainerType.ARRAY
PROJ = unreal.Paths.project_content_dir()


def manifest():
    return json.load(open(os.path.join(SRC, "manifest.json"), encoding="utf-8"))


def import_sounds(man, limit=10000):
    done = 0
    for L in man:
        dest = f"{DIR}/Lines/{L['id']}"
        if EAL.does_asset_exist(dest):
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(SRC, L["wav"]))
        t.set_editor_property("destination_path", f"{DIR}/Lines")
        t.set_editor_property("destination_name", L["id"])
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])
        done += 1
        if done >= limit:
            break
    return done


def blueprint():
    path = f"{DIR}/BP_Dialogue"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_Dialogue", DIR, unreal.Blueprint, f)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("DDur", "float"), ("DSub", "string"), ("DGrp", "int"), ("DMS", "int"), ("DMouth", "float")):
        if n not in have:
            BT.add_variable(bp, n, t, None, ARR)
    if "DSnd" not in have:
        BT.add_object_variable(bp, "DSnd", unreal.SoundBase.static_class(), None, ARR)
    if "Speaker" not in have:
        BT.add_object_variable(bp, "Speaker", unreal.Actor.static_class())
    for n, t in (("Cur", "int"), ("CurT", "float"), ("Sub", "string"), ("SubUntil", "float"), ("MouthOpen", "float"),
                 ("NextBark", "float"), ("LastBark", "int"), ("NPick", "int"), ("Pick", "int"), ("TestStep", "int")):
        if n not in have:
            BT.add_variable(bp, n, t)
    for fn, pn, pt in (("Say", "I", "int"), ("Bark", "G", "int")):
        if not [x for x in BT.list_graphs(bp) if x.get_name() == fn]:
            g = BT.add_function_graph(bp, fn)
            BT.add_function_param(g, pn, pt, True)
    BT.compile_blueprint(bp)
    return bp


def fill(bp, man):
    groups = sorted({L["group"] for L in man if L["group"]})
    gid = {g: k for k, g in enumerate(groups)}
    snd, dur, sub, grp, ms, mouth = [], [], [], [], [], []
    for L in man:
        snd.append(unreal.load_asset(f"{DIR}/Lines/{L['id']}"))
        dur.append(float(L["dur"]))
        sub.append(("%s: %s" % (L["speaker"], L["en"])) if L["en"] else "")
        grp.append(gid.get(L["group"], -1))
        ms.append(len(mouth))
        mouth.extend(float(v) for v in (L["mouth"] or [0.0]))
    cdo = unreal.get_default_object(bp.generated_class())
    for n, v in (("DSnd", snd), ("DDur", dur), ("DSub", sub), ("DGrp", grp), ("DMS", ms), ("DMouth", mouth),
                 ("Cur", -1), ("LastBark", -1)):
        cdo.set_editor_property(n, v)
    EAL.save_loaded_asset(bp)
    ids = {"lines": {L["id"]: k for k, L in enumerate(man)}, "groups": gid}
    os.makedirs(os.path.join(PROJ, "Lumen", "Dialogue"), exist_ok=True)
    json.dump(ids, open(os.path.join(PROJ, "Lumen", "Dialogue", "dialogue_ids.json"), "w"), indent=1)
    return {"lines": len(man), "groups": gid, "mouth_frames": len(mouth), "missing_sounds": sum(1 for s in snd if s is None)}


def graph(bp):
    import install_dsl
    return [str(install_dsl.put(f"{DIR}/BP_Dialogue", g, f"dialogue/{g}.dsl")) for g in ("Say", "Bark", "EventGraph")]


def place(bp):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not [a for a in eas.get_all_level_actors() if a.get_class() == bp.generated_class()]:
        a = eas.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 5000))
        a.set_actor_label("Dialogue")
    unreal.EditorLevelLibrary.save_current_level()


def run(step="all"):
    man = manifest()
    out = {}
    if step in ("all", "sounds"):
        out["imported"] = import_sounds(man)
    if step in ("all", "bp"):
        bp = blueprint()
        out["fill"] = fill(bp, man)
        out["graph"] = graph(bp)
        place(bp)
    return out
