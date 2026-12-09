"""Build BP_LumenGT: the drivable Lumen GT (Chaos wheeled vehicle) from BP_Taxi's setup.

Our SKM_LumenGT is the vehicle mesh itself: physics body on 'body', wheels on wheel_FL/FR/RL/RR,
ABP_LumenGT drives wheels + doors/hood/trunk/seats/steering wheel from R*/T* variables.
"""
import unreal

DIR = "/Game/Lumen/Vehicles/LumenGT"
EAL = unreal.EditorAssetLibrary
SDS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
LIB = unreal.SubobjectDataBlueprintFunctionLibrary

WHEEL = dict(wheel_radius=39.3, wheel_width=23.5)


def _dup(src, dst):
    if EAL.does_asset_exist(dst):
        EAL.delete_asset(dst)
    return EAL.duplicate_asset(src, dst)


def wheels():
    out = {}
    for tag, src in (("Front", "/Game/NYC/Vehicles/Taxi/Taxi_WheelFront"), ("Rear", "/Game/NYC/Vehicles/Taxi/Taxi_WheelRear")):
        bp = _dup(src, f"{DIR}/BP_LumenGT_Wheel{tag}")
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        cdo = unreal.get_default_object(bp.generated_class())
        for k, v in WHEEL.items():
            cdo.set_editor_property(k, v)
        if tag == "Front":
            cdo.set_editor_property("max_steer_angle", 36.0)
        else:
            cdo.set_editor_property("affected_by_handbrake", True)
        cdo.set_editor_property("suspension_max_raise", 9.0)
        cdo.set_editor_property("suspension_max_drop", 2.5)
        cdo.set_editor_property("spring_rate", 320.0)
        cdo.set_editor_property("spring_preload", 30.0)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        out[tag] = bp
    return out


def _handles(bp):
    res = {}
    for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
        o = LIB.get_object(LIB.get_data(h))
        if o:
            res.setdefault(o.get_name().replace("_GEN_VARIABLE", ""), (h, o))
    return res


def build():
    w = wheels()
    bp = _dup("/Game/NYC/Vehicles/Taxi/BP_Taxi", f"{DIR}/BP_LumenGT")
    hs = _handles(bp)
    root = hs["Default__BP_LumenGT_C"][0] if "Default__BP_LumenGT_C" in hs else list(hs.values())[0][0]
    removed = []
    for name, (h, o) in list(hs.items()):
        if isinstance(o, unreal.StaticMeshComponent):
            SDS.delete_subobject(root, h, bp)
            removed.append(name)
    clear_construction(bp)
    cameras(bp)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)

    cdo = unreal.get_default_object(bp.generated_class())
    mesh = cdo.get_component_by_class(unreal.SkeletalMeshComponent)
    skm = unreal.load_asset(f"{DIR}/SKM_LumenGT")
    mesh.set_editor_property("skeletal_mesh_asset", skm)
    abp = unreal.load_asset(f"{DIR}/ABP_LumenGT")
    mesh.set_editor_property("anim_class", abp.generated_class())
    mesh.set_editor_property("visible", True)
    mesh.set_editor_property("hidden_in_game", False)

    mv = cdo.get_component_by_class(unreal.ChaosWheeledVehicleMovementComponent)
    setups = []
    for bone, tag in (("wheel_FL", "Front"), ("wheel_FR", "Front"), ("wheel_RL", "Rear"), ("wheel_RR", "Rear")):
        s = unreal.ChaosWheelSetup()
        s.set_editor_property("wheel_class", w[tag].generated_class())
        s.set_editor_property("bone_name", bone)
        setups.append(s)
    mv.set_editor_property("wheel_setups", setups)
    mv.set_editor_property("mass", 1450.0)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return {"removed": removed, "bp": bp.get_path_name()}


def clear_construction(bp):
    """BP_Taxi's construction script hid the mesh and parented static tyres to PhysWheel_* - not ours."""
    import importlib
    BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
    for g in BT.list_graphs(bp):
        if not g.get_name().endswith("ConstructionScript"):
            continue
        ns = BT.find_nodes(g, "", None, False)
        for n, i in zip(ns, BT.get_node_infos(ns)):
            if "FunctionEntry" not in str(i.get_editor_property("node")):
                BT.delete_node(n)


# Driver eye: seat_driver at (25.8,-39,2) cm, back hinge (10,-39,19.8); roof ~1.0 m above cabin floor.
CAMS = {
    "BackSpringArm": dict(relative_location=unreal.Vector(0, 0, 50), target_arm_length=600.0,
                          socket_offset=unreal.Vector(0, 0, 125), do_collision_test=True, enable_camera_lag=True,
                          camera_lag_speed=8.0, enable_camera_rotation_lag=True, camera_rotation_lag_speed=6.0),
    "FrontSpringArm": dict(relative_location=unreal.Vector(-3, -39, 90), relative_rotation=unreal.Rotator(0, -3, 0),
                           target_arm_length=0.0, do_collision_test=False),   # the driver's eyes
}


def cameras(bp):
    for name, (h, o) in _handles(bp).items():
        if name in CAMS:
            o.modify()          # without this the template change is not kept
            for k, v in CAMS[name].items():
                o.set_editor_property(k, v)


def entry_cam():
    """A fixed camera off the driver's front-left corner, looking at the door, for getting in and out.
    Tags: EntryCam (this one), ChaseCam (the template's BackCamera)."""
    import math
    bp = unreal.load_asset(f"{DIR}/BP_LumenGT")
    hs = _handles(bp)
    root = [h for n, (h, o) in hs.items() if n.startswith("Default__")][0]
    if "EntryCam" in hs:
        SDS.delete_subobject(root, hs["EntryCam"][0], bp)
    p = unreal.AddNewSubobjectParams()
    p.set_editor_property("parent_handle", hs["VehicleMesh"][0])
    p.set_editor_property("new_class", unreal.CameraComponent)
    p.set_editor_property("blueprint_context", bp)
    h, _ = SDS.add_new_subobject(p)
    SDS.rename_subobject(h, unreal.Text("EntryCam"))
    o = LIB.get_object(LIB.get_data(h))
    eye, look = unreal.Vector(270, -340, 150), unreal.Vector(10, -70, 55)
    d = look - eye
    yaw = math.degrees(math.atan2(d.y, d.x)); pitch = math.degrees(math.atan2(d.z, (d.x ** 2 + d.y ** 2) ** 0.5))
    o.set_editor_property("relative_location", eye)
    o.set_editor_property("relative_rotation", unreal.Rotator(0, pitch, yaw))
    o.set_editor_property("field_of_view", 70.0)
    o.set_editor_property("auto_activate", False)
    o.set_editor_property("component_tags", ["EntryCam"])
    hs = _handles(bp)
    if "BackCamera" in hs:
        hs["BackCamera"][1].set_editor_property("component_tags", ["ChaseCam"])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return {"yaw": yaw, "pitch": pitch}


CAMS_EXTRA = {
    # name: (eye, look, fov, tag)  car-space UE cm
    "HoodCam": ((95, 0, 92), (900, 0, 60), 80.0, "HoodCam"),
    "RearCam": ((-215, 0, 95), (-1200, 0, 40), 75.0, "RearCam"),
}


def view_cams():
    """hood camera and a look-behind camera; tag the template's FrontCamera as the cockpit camera."""
    import math
    bp = unreal.load_asset(f"{DIR}/BP_LumenGT")
    hs = _handles(bp)
    root = [h for n, (h, o) in hs.items() if n.startswith("Default__")][0]
    for name, (eye, look, fov, tag) in CAMS_EXTRA.items():
        if name in hs:
            SDS.delete_subobject(root, hs[name][0], bp)
        p = unreal.AddNewSubobjectParams()
        p.set_editor_property("parent_handle", hs["VehicleMesh"][0])
        p.set_editor_property("new_class", unreal.CameraComponent)
        p.set_editor_property("blueprint_context", bp)
        h, _ = SDS.add_new_subobject(p)
        SDS.rename_subobject(h, unreal.Text(name))
        o = LIB.get_object(LIB.get_data(h))
        e, l = unreal.Vector(*eye), unreal.Vector(*look)
        d = l - e
        o.set_editor_property("relative_location", e)
        o.set_editor_property("relative_rotation", unreal.Rotator(0, math.degrees(math.atan2(d.z, (d.x ** 2 + d.y ** 2) ** 0.5)), math.degrees(math.atan2(d.y, d.x))))
        o.set_editor_property("field_of_view", fov)
        o.set_editor_property("auto_activate", False)
        o.set_editor_property("component_tags", [tag])
        hs = _handles(bp)
    if "FrontCamera" in hs:
        hs["FrontCamera"][1].set_editor_property("component_tags", ["CockpitCam"])
        hs["FrontCamera"][1].set_editor_property("field_of_view", 78.0)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return sorted(hs.keys())
