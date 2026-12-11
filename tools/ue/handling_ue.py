"""Driving feel pass (11 Dec 2026): the cars still had the vehicle template's numbers - centre of mass 75 cm ABOVE the
chassis origin (body roll, tipping, floaty turn-in), downforce 0.1, cornering stiffness 750, damping 0.5.
Now: a low centre of mass, more downforce for grip at speed, stiffer cornering at the rear than the front (stable,
slight understeer at the limit like a road car), firmer damping, a little less lock on the sports car, a speed-scaled
steering curve. The motorbike keeps its own setup (its lean code is tuned to it).
import handling_ue; handling_ue.run()"""
import unreal

CARS = {   # path: (centre of mass z cm, downforce, max steer front, front/rear cornering stiffness, damping, mass)
    "/Game/Lumen/Vehicles/LumenGT/BP_LumenGT": (-15.0, 0.35, 34.0, (1050.0, 1250.0), 0.65, 1450.0),
    "/Game/NYC/Vehicles/Taxi/BP_Taxi": (-5.0, 0.25, 38.0, (950.0, 1100.0), 0.6, 1250.0),
    "/Game/Lumen/Vehicles/Truck/BP_SyndicateTruck": (25.0, 0.15, 36.0, (900.0, 1050.0), 0.6, 3200.0),
}


def _wheel(wc, steer, corner, damp):
    wd = unreal.get_default_object(wc)
    wd.set_editor_property("cornering_stiffness", corner)
    wd.set_editor_property("suspension_damping_ratio", damp)
    if steer is not None:
        wd.set_editor_property("max_steer_angle", steer)
    return wd


def run():
    out = {}
    done_wheels = set()
    for path, (comz, down, steer, (cf, cr), damp, mass) in CARS.items():
        bp = unreal.load_asset(path)
        cdo = unreal.get_default_object(bp.generated_class())
        vm = cdo.get_component_by_class(unreal.ChaosWheeledVehicleMovementComponent)
        vm.set_editor_property("enable_center_of_mass_override", True)
        vm.set_editor_property("center_of_mass_override", unreal.Vector(0, 0, comz))
        vm.set_editor_property("downforce_coefficient", down)
        vm.set_editor_property("mass", mass)
        st = vm.get_editor_property("steering_setup")
        # less lock at speed: full lock to 40 km/h, 55 % at 120 km/h
        curve = st.get_editor_property("steering_curve")
        try:
            rc = curve.get_editor_property("editor_curve_data")
            keys = [unreal.RichCurveKey(time=t, value=v) for t, v in ((0.0, 1.0), (40.0, 1.0), (80.0, 0.75), (120.0, 0.55))]
            rc.set_editor_property("keys", keys)
            curve.set_editor_property("editor_curve_data", rc)
            st.set_editor_property("steering_curve", curve)
        except Exception as e:
            out[path + " curve"] = str(e)[:80]
        vm.set_editor_property("steering_setup", st)
        for w in vm.get_editor_property("wheel_setups"):
            wc = w.get_editor_property("wheel_class")
            if wc.get_path_name() in done_wheels:
                continue
            done_wheels.add(wc.get_path_name())
            front = "Front" in wc.get_name()
            _wheel(wc, steer if front else None, cf if front else cr, damp)
            asset = unreal.load_asset(wc.get_path_name().rsplit(".", 1)[0])
            if asset:
                unreal.EditorAssetLibrary.save_loaded_asset(asset)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        unreal.EditorAssetLibrary.save_loaded_asset(bp)
        out[path] = "ok"
    return out
