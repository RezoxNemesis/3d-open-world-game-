"""Import the procedural traffic fleet (tools/blender/traffic_fleet.py -> ~/Games/LumenCity/fleet) and let every
traffic car pick a body at spawn (traffic/car.dsl): GT sedan, taxi, SUV, van, pickup or box truck.
fleet_ue.run() -> report"""
import os
import unreal

SRC = os.path.expanduser("~/Games/LumenCity/fleet")
DST = "/Game/Lumen/Traffic/Fleet"
NAMES = ("Taxi", "SUV", "Van", "Pickup", "BoxTruck", "Auto", "KaaliPeeli", "Tempo", "Police", "Bus")


def run(import_meshes=True):
    at = unreal.AssetToolsHelpers.get_asset_tools()
    mats = {n: unreal.load_asset("/Game/Lumen/Traffic/M_%s" % n.replace("TC_", "TC_")) for n in
            ("TC_Paint", "TC_Glass", "TC_Head", "TC_Tail", "TC_Tyre", "TC_Metal", "TC_Black")}
    rep = {}
    for n in (NAMES if import_meshes else ()):
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", "%s/SM_TC_%s.fbx" % (SRC, n))
        t.set_editor_property("destination_path", DST)
        t.set_editor_property("destination_name", "SM_TC_" + n)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        o = unreal.FbxImportUI()
        o.set_editor_property("import_mesh", True)
        o.set_editor_property("import_as_skeletal", False)
        o.set_editor_property("import_materials", False)
        o.set_editor_property("import_textures", False)
        o.static_mesh_import_data.set_editor_property("combine_meshes", True)
        o.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
        t.set_editor_property("options", o)
        at.import_asset_tasks([t])
        sm = unreal.load_asset("%s/SM_TC_%s" % (DST, n))
        if not sm:
            rep[n] = "missing"
            continue
        sms = list(sm.static_materials)
        for i, s in enumerate(sms):
            key = str(s.material_slot_name)
            for k, m in mats.items():
                if key.startswith(k):
                    s.material_interface = m
                    sms[i] = s
        sm.set_editor_property("static_materials", sms)
        unreal.EditorAssetLibrary.save_loaded_asset(sm)
        b = sm.get_bounding_box()
        rep[n] = [round(b.max.x - b.min.x), round(b.max.z)]
    import importlib, install_dsl
    car = install_dsl.find_bp("BP_TrafficCar")
    BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
    cbp = unreal.load_asset(car)
    have = [str(v) for v in BT.list_variables(cbp)]
    for v in ("Kind", "ColR"):
        if v not in have:
            BT.add_variable(cbp, v, "int")
    BT.compile_blueprint(cbp)
    rep["dsl"] = str(install_dsl.put(car, "EventGraph", "traffic/car.dsl"))
    return rep
