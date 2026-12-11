"""BP_Speedboat (Mission 15 Sea Route): the smugglers' speedboats, from tools/blender/speedboat_build.py
(~/Games/LumenCity/speedboat). A copy of BP_Chaser (same glide-on-a-route graph, rubber-banded) with the speedboat
hull as the body and no wheels; two placed ("Speedboat_0/1"), Route on the CDO: out of the bay north past the
lighthouse at sea level (z 0), a point every 10 m. The crate drop (map 1320, 1250) and its seabed spot go to
speedboat_spots.json.  import speedboat_ue; speedboat_ue.run()"""
import importlib
import json
import math
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PATH = "/Game/Lumen/Boats/BP_Speedboat"
SRC = os.path.expanduser("~/Games/LumenCity/speedboat/SM_Speedboat.fbx")
SPOTS = os.path.expanduser("~/Games/LumenCity/speedboat_spots.json")
WAY = [(1330.0, 150.0), (1330.0, 900.0), (1335.0, 1300.0), (1360.0, 1700.0), (1390.0, 1950.0)]
DROP = (1335.0, 1300.0)
SLOTS = {
    "SB_Hull": ("T_LH_Paint", (0.85, 0.86, 0.88), 1.0, 0.3, 0.1),
    "SB_Bottom": ("T_LH_Paint", (0.10, 0.12, 0.16), 1.0, 0.5, 0.0),
    "SB_Stripe": ("T_LH_Paint", (0.60, 0.05, 0.05), 1.0, 0.4, 0.0),
    "SB_Deck": ("T_LH_Concrete", (0.75, 0.74, 0.70), 1.0, 0.7, 0.0),
    "SB_Dark": ("T_LH_Paint", (0.05, 0.05, 0.06), 1.0, 0.4, 0.3),
    "SB_Glass": ("T_LH_Paint", (0.08, 0.10, 0.12), 1.0, 0.05, 0.3),
    "SB_Steel": ("T_LH_Paint", (0.80, 0.80, 0.82), 1.0, 0.2, 1.0),
}


def mesh():
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC)
    t.set_editor_property("destination_path", "/Game/Lumen/Boats")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    t.set_editor_property("options", o)
    AT.import_asset_tasks([t])
    import house_mats
    importlib.reload(house_mats)
    master = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    house_mats.assign(house_mats.instances(master, SLOTS), ["/Game/Lumen/Boats/SM_Speedboat"])
    return unreal.load_asset("/Game/Lumen/Boats/SM_Speedboat")


def blueprint(sm):
    if not EAL.does_asset_exist(PATH):
        EAL.duplicate_asset("/Game/Lumen/BP_Chaser", PATH)
    bp = unreal.load_asset(PATH)
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    L = unreal.SubobjectDataBlueprintFunctionLibrary
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = L.get_object(L.get_data(h))
        n = o.get_name()
        if n.startswith("Body") and isinstance(o, unreal.StaticMeshComponent):
            o.set_editor_property("static_mesh", sm)
        elif n.startswith(("WheelF", "WheelR", "Front")) and isinstance(o, unreal.StaticMeshComponent):
            o.set_editor_property("static_mesh", None)
        elif n.startswith("Lean"):
            o.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return bp


def route():
    pts = []
    for (ax, ay), (bx, by) in zip(WAY, WAY[1:]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 10.0))
        for k in range(n):
            pts.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
    pts.append(WAY[-1])
    return [unreal.Vector(x * 100.0, -y * 100.0, 0.0) for x, y in pts]


def run():
    sm = mesh()
    bp = blueprint(sm)
    r = route()
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("Route", r)
    cdo.set_editor_property("Base", 1700.0)
    cdo.set_editor_property("Run", False)
    EAL.save_loaded_asset(bp)
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("Speedboat_"):
            EAS.destroy_actor(a)
    for k in range(2):
        a = EAS.spawn_actor_from_class(bp.generated_class(), r[k * 5] + unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, -90))
        a.set_actor_label("Speedboat_%d" % k); a.set_folder_path("Missions")
    world = unreal.EditorLevelLibrary.get_editor_world()
    X, Y = DROP[0] * 100.0, -DROP[1] * 100.0
    hs = unreal.SystemLibrary.line_trace_multi(world, unreal.Vector(X, Y, 2000), unreal.Vector(X, Y, -8000),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                               unreal.DrawDebugTrace.NONE, True) or []
    floor = min([h.to_tuple()[4].z for h in hs] or [-1400.0])
    out = {"drop": (X, Y, 0.0), "crate": (X, Y, floor + 40.0), "boat": (129600.0, 41000.0, 0.0),
           "jetty": (128800.0, 40000.0, 80.0), "points": len(r)}
    json.dump(out, open(SPOTS, "w"), indent=1)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out


def spots():
    return json.load(open(SPOTS)) if os.path.exists(SPOTS) else None
