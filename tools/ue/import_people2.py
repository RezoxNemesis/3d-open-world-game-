"""Import the second set of MPFB people (fitted clothes, refitted rigs) next to MPFB4 and add them to BP_Civilian.
import import_people2 as p; p.run()"""
import json
import os
import unreal

SRC = os.path.expanduser("~/Games/LumenNYC/work/mpfb_people2")
DST = "/Game/NYC/People/MPFB4"
HERE = os.path.dirname(os.path.abspath(__file__))


def run(names=None):
    names = names or [p["name"] for p in json.load(open(os.path.join(HERE, "mpfb_people2.json")))]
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
        m = unreal.load_asset(f"{DST}/{n}/{n}/SkeletalMeshes/{n}")
        out[n] = bool(m)
    return out
