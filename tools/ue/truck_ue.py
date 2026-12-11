"""The Bandar Syndicate truck (tools/blender/truck_build.py -> ~/Games/LumenCity/truck): /Game/Lumen/Vehicles/Truck.
BP_SyndicateTruck is a copy of BP_Taxi (same skeleton, physics, Chaos wheels: the truck is modelled on the taxi's wheel
layout), with the truck body on the Chassis slot, the taxi's doors/bonnet/boot/steering wheel emptied, the truck wheel
on the four tyre slots (centred on the PhysWheel bones), 3200 kg and a longer chase camera.
Materials: house_mats master (texture x tint) - painted steel for the cab and bed, canvas for the tarpaulin, the
tailgate art and cab band textures (tools/tex/truck_art.py); all two-sided (the kit's sloped panels face both ways).
import truck_ue; truck_ue.run()"""
import importlib
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SRC = os.path.expanduser("~/Games/LumenCity/truck")
DIR = "/Game/Lumen/Vehicles/Truck"
BP = DIR + "/BP_SyndicateTruck"
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SDS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
LIB = unreal.SubobjectDataBlueprintFunctionLibrary
SLOTS = {   # slot -> texture, tint, uv scale, roughness, metallic
    "TR_Cab": ("T_LH_Paint", (0.12, 0.30, 0.62), 1.0, 0.45, 0.2),
    "TR_Bed": ("T_LH_Paint", (0.78, 0.56, 0.12), 1.0, 0.55, 0.2),
    "TR_Tarp": ("T_LH_Plaster", (0.10, 0.30, 0.17), 0.7, 0.95, 0.0),
    "TR_Black": ("T_LH_Paint", (0.05, 0.05, 0.05), 1.0, 0.6, 0.3),
    "TR_Chrome": ("T_LH_Paint", (0.85, 0.85, 0.88), 1.0, 0.18, 1.0),
    "TR_Rim": ("T_LH_Paint", (0.55, 0.12, 0.10), 1.0, 0.4, 0.3),
    "TR_Tyre": ("T_LH_Concrete", (0.06, 0.06, 0.06), 1.0, 0.9, 0.0),
    "TR_Art": ("T_TR_Tailgate", (1.0, 1.0, 1.0), 1.0, 0.6, 0.0),
    "TR_Band": ("T_TR_Cab", (1.0, 1.0, 1.0), 1.0, 0.6, 0.0),
}


def _import(name):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", "%s/%s.fbx" % (SRC, name))
    t.set_editor_property("destination_path", DIR)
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
    return unreal.load_asset(DIR + "/" + name)


def materials(meshes):
    import house_mats
    importlib.reload(house_mats)
    for n in ("T_TR_Tailgate", "T_TR_Cab"):
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", n + ".png"))
        t.set_editor_property("destination_path", house_mats.MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])
    master = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    if not master.get_editor_property("two_sided"):
        master.set_editor_property("two_sided", True)
        unreal.MaterialEditingLibrary.recompile_material(master)
        EAL.save_loaded_asset(master)
    mis = house_mats.instances(master, SLOTS)
    done = house_mats.assign(mis, [m.get_path_name().split(".")[0] for m in meshes])
    # the plain imported slots (glass, lamps): two-sided too
    for m in meshes:
        for sl in m.get_editor_property("static_materials"):
            mi = sl.get_editor_property("material_interface")
            if isinstance(mi, unreal.Material) and not mi.get_editor_property("two_sided"):
                mi.set_editor_property("two_sided", True)
                unreal.MaterialEditingLibrary.recompile_material(mi)
                EAL.save_loaded_asset(mi)
    return done


def blueprint(body, wheel):
    if EAL.does_asset_exist(BP):
        EAL.delete_asset(BP)
    bp = EAL.duplicate_asset("/Game/NYC/Vehicles/Taxi/BP_Taxi", BP)
    n = {"body": 0, "emptied": 0, "tyres": 0}
    for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
        o = LIB.get_object(LIB.get_data(h))
        if not isinstance(o, unreal.StaticMeshComponent):
            if isinstance(o, unreal.SpringArmComponent):
                o.set_editor_property("target_arm_length", o.get_editor_property("target_arm_length") * 1.45)
            continue
        nm = o.get_name()
        if nm.startswith("Chassis"):
            o.set_editor_property("static_mesh", body)
            o.set_collision_profile_name("NoCollision")
            n["body"] += 1
        elif nm.startswith(("Door_", "Bonnet", "Boot", "Steering")):
            o.set_editor_property("static_mesh", None)
            n["emptied"] += 1
        elif nm.startswith("Tire"):
            o.set_editor_property("static_mesh", wheel)
            o.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
            o.set_editor_property("relative_rotation", unreal.Rotator(0, 0, 0))
            o.set_collision_profile_name("NoCollision")
            n["tyres"] += 1
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo = unreal.get_default_object(bp.generated_class())
    vm = cdo.get_component_by_class(unreal.ChaosWheeledVehicleMovementComponent)
    if vm:
        vm.set_editor_property("mass", 3200.0)
    EAL.save_loaded_asset(bp)
    return n


def run():
    body, wheel = _import("SM_Truck_Body"), _import("SM_Truck_Wheel")
    m = materials([body, wheel])
    return {"materials": m, "bp": blueprint(body, wheel)}
