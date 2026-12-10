"""Reimport every city person (/Game/NYC/People/MPFB4/<name>) from work/npc_final/<name>.glb (skin under clothes
removed, fixed garments), then redo the look pass (npc_skin). Editor open.
import npc_reimport as r; r.run()"""
import os
import unreal

SRC = os.path.expanduser("~/Games/LumenNYC/work/npc_final")
DST = "/Game/NYC/People/MPFB4"


def run(names=None):
    names = names or sorted(f[:-4] for f in os.listdir(SRC) if f.endswith(".glb"))
    at = unreal.AssetToolsHelpers.get_asset_tools()
    out = {}
    for n in names:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f"{SRC}/{n}.glb")
        t.set_editor_property("destination_path", f"{DST}/{n}")
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        at.import_asset_tasks([t])
        out[n] = bool(unreal.load_asset(f"{DST}/{n}/{n}/SkeletalMeshes/{n}"))
    import importlib
    import npc_skin
    importlib.reload(npc_skin)
    out["skin"] = npc_skin.run()
    return out
