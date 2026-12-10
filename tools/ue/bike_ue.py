"""Put the new Blender motorbike (tools/blender/bike_build.py, work/bike2) into BP_Motorbike.
 * imports body / front / wheel_F / wheel_R glbs to /Game/NYC/Vehicles/Bike/Parts2
 * Lean -> BikeBody (new body), WheelR (new wheel)
 * Lean -> SteerPivot (at the steering head, pitched by the rake) -> SteerYaw (turned by the steering) ->
           Front (fork, bars, light; pitched back) + WheelF (moved under the fork, spins about its own axle)
motorbike.dsl turns SteerYaw and spins the wheels; BP_DriveManager puts the rider's hands on GRIP_L / GRIP_R
(Front-mesh space, cm) every tick.
bike_ue.run() -> dict"""
import json
import math
import os
import unreal

WORK = os.path.expanduser("~/Games/LumenNYC/work/bike2")
DST = "/Game/NYC/Vehicles/Bike/Parts2"
BP = "/Game/NYC/Vehicles/Bike/BP_Motorbike"
EAL = unreal.EditorAssetLibrary
L = unreal.SubobjectDataBlueprintFunctionLibrary


def ue(v):
    return unreal.Vector(v[0] * 100.0, -v[1] * 100.0, v[2] * 100.0)


def import_parts():
    at = unreal.AssetToolsHelpers.get_asset_tools()
    out = {}
    for n in ("body", "front", "wheel_F", "wheel_R"):
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f"{WORK}/{n}.glb")
        t.set_editor_property("destination_path", f"{DST}/{n}")
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        at.import_asset_tasks([t])
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        sm = [a for a in ar.get_assets_by_path(f"{DST}/{n}", recursive=True) if str(a.asset_class_path.asset_name) == "StaticMesh"]
        out[n] = unreal.load_asset(str(sm[0].package_name)) if sm else None
    return out


def _handles(bp):
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = {}
    for h in subs.k2_gather_subobject_data_for_blueprint(bp):
        o = L.get_object(L.get_data(h))
        if o:
            hs[o.get_name().replace("_GEN_VARIABLE", "")] = h
    return subs, hs


def _obj(h):
    return L.get_object(L.get_data(h))


def _add(subs, bp, parent_h, cls, name):
    p = unreal.AddNewSubobjectParams(parent_handle=parent_h, new_class=cls, blueprint_context=bp)
    h, fail = subs.add_new_subobject(p)
    subs.rename_subobject(h, unreal.Text(name))
    return h


def run():
    js = json.load(open(f"{WORK}/bike.json"))
    parts = import_parts()
    bp = unreal.load_asset(BP)
    subs, hs = _handles(bp)
    rake = js["rake_deg"]
    head = ue(js["head"])
    lean = hs["Lean"]
    if "SteerPivot" not in hs:
        _add(subs, bp, lean, unreal.SceneComponent, "SteerPivot")
        subs, hs = _handles(bp)
        _add(subs, bp, hs["SteerPivot"], unreal.SceneComponent, "SteerYaw")
        subs, hs = _handles(bp)
        _add(subs, bp, hs["SteerYaw"], unreal.StaticMeshComponent, "Front")
        subs, hs = _handles(bp)
        subs.attach_subobject(hs["SteerYaw"], hs["WheelF"])
        subs, hs = _handles(bp)
    # parts keep the old bike's convention: bike-space heights directly under Lean
    piv = _obj(hs["SteerPivot"])
    piv.set_editor_property("relative_location", unreal.Vector(head.x, 0.0, head.z))
    piv.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=rake, yaw=0.0))
    _obj(hs["SteerYaw"]).set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    fr = _obj(hs["Front"])
    fr.set_editor_property("static_mesh", parts["front"])
    fr.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=-rake, yaw=0.0))
    fr.set_collision_profile_name("NoCollision")
    # front axle in the pitched SteerYaw frame: rotate (axle - head) by -rake about Y
    af = ue(js["F"]["axle"])
    dx, dz = af.x - head.x, af.z - head.z
    c, s = math.cos(math.radians(-rake)), math.sin(math.radians(-rake))
    wf = _obj(hs["WheelF"])
    wf.set_editor_property("static_mesh", parts["wheel_F"])
    wf.set_editor_property("relative_location", unreal.Vector(dx * c - dz * s, 0.0, dx * s + dz * c))
    wf.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=-rake, yaw=0.0))
    wr = _obj(hs["WheelR"])
    wr.set_editor_property("static_mesh", parts["wheel_R"])
    ar_ = ue(js["R"]["axle"])
    wr.set_editor_property("relative_location", unreal.Vector(ar_.x, 0.0, ar_.z))
    body = _obj(hs["BikeBody"])
    body.set_editor_property("static_mesh", parts["body"])
    body.set_editor_property("relative_location", unreal.Vector(0, 0, 0))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    import install_dsl
    dsl = install_dsl.put(BP, "EventGraph", "motorbike.dsl")
    g = {k: ue(v) - head for k, v in js["grips"].items()}
    return {"grips_front_cm": {k: (round(v.x, 1), round(v.y, 1), round(v.z, 1)) for k, v in g.items()},
            "wheelF": str(wf.get_editor_property("relative_location")), "parts": {k: bool(v) for k, v in parts.items()}, "dsl": str(dsl)}
