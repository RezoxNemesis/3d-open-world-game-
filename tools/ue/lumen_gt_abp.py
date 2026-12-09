"""Anim BP for the Lumen GT platform skeleton (one skeleton for every car on the platform).

AnimGraph:  MeshSpaceRefPose -> WheelController (Chaos: wheel spin, steer, suspension on the wheel_* bones)
            -> Transform(Modify)Bone x N (additive, bone space: doors, hood, trunk, steering wheel, seats, gear, pedals)
            -> ComponentToLocal -> Output Pose
Every driven bone reads a Rotator / Vector member variable (R_<bone> / T_<bone>) that the vehicle Blueprint sets.
Bones are rotated about their own local axes, so the hinges are exactly where they were built in Blender.
Run in the editor:  import lumen_gt_abp as a; a.build()"""
import importlib
import unreal

ABP = "/Game/Lumen/Vehicles/LumenGT/ABP_LumenGT"
SKEL = "/Game/Lumen/Vehicles/LumenGT/SKM_LumenGT_Skeleton"
BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
EAL = unreal.EditorAssetLibrary

ROT_BONES = ["door_front_l", "door_front_r", "door_rear_l", "door_rear_r", "hood", "trunk", "steering_wheel",
             "seat_driver_back", "seat_pass_back", "gear_lever", "pedal_brake", "pedal_accel"]
LOC_BONES = ["seat_driver", "seat_pass"]


def _pins(node):
    info = BT.get_node_infos([node])[0]
    return {p.name: p.pin_id for p in info.input_pins}, {p.name: p.pin_id for p in info.output_pins}


def _var_name(bone, kind):
    """RDoorFrontL / TSeatDriver - CamelCase so the Blueprint node ids match (Variables|Default|GetRDoorFrontL)."""
    return ("R" if kind == "rot" else "T") + "".join(p.capitalize() for p in bone.split("_"))


def build():
    if EAL.does_asset_exist(ABP):
        EAL.delete_asset(ABP)
    f = unreal.AnimBlueprintFactory()
    f.set_editor_property("target_skeleton", unreal.load_asset(SKEL))
    f.set_editor_property("parent_class", unreal.VehicleAnimationInstance)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("ABP_LumenGT", ABP.rsplit("/", 1)[0], unreal.AnimBlueprint, f)
    for kind, bones in (("rot", ROT_BONES), ("loc", LOC_BONES)):
        for b in bones:
            BT.add_variable(bp, _var_name(b, kind), "Rotator" if kind == "rot" else "Vector")
    BT.compile_blueprint(bp)
    g = BT.get_graph(bp, "AnimGraph")
    root = [n for n in BT.find_nodes(g, "", None, False) if "Root" in n.get_name()][0]
    x = -400 * (len(ROT_BONES) + len(LOC_BONES) + 3)
    ref = BT.create_node(g, "Animation|Poses|MeshSpaceRefPose", unreal.IntPoint(int(x), 0), None)
    x += 400
    wheel = BT.create_node(g, "Animation|SkeletalControls|WheelControllerforWheeledVehicle", unreal.IntPoint(int(x), 0), None)
    _, o = _pins(ref); i, _ = _pins(wheel)
    BT.connect_pins(list(o.values())[0], i["ComponentPose"])
    prev = wheel
    for kind, bones in (("rot", ROT_BONES), ("loc", LOC_BONES)):
        for b in bones:
            x += 400
            mb = BT.create_node(g, "Animation|SkeletalControls|Transform(Modify)Bone", unreal.IntPoint(int(x), 0), None)
            gn = unreal.load_object(None, mb.get_path_name())
            node = gn.get_editor_property("node")
            br = unreal.BoneReference(); br.set_editor_property("bone_name", b)
            node.set_editor_property("bone_to_modify", br)
            ign, add = unreal.BoneModificationMode.BMM_IGNORE, unreal.BoneModificationMode.BMM_ADDITIVE
            node.set_editor_property("rotation_mode", add if kind == "rot" else ign)
            node.set_editor_property("translation_mode", add if kind == "loc" else ign)
            node.set_editor_property("scale_mode", ign)
            node.set_editor_property("rotation_space", unreal.BoneControlSpace.BCS_BONE_SPACE)
            node.set_editor_property("translation_space", unreal.BoneControlSpace.BCS_BONE_SPACE)
            gn.set_editor_property("node", node)
            get = BT.create_node(g, "Variables|Default|Get" + _var_name(b, kind), unreal.IntPoint(int(x) - 200, 200), None)
            mi, mo = _pins(mb); _, go = _pins(get)
            BT.connect_pins(list(_pins(prev)[1].values())[0], mi["ComponentPose"])
            BT.connect_pins(list(go.values())[0], mi["Rotation" if kind == "rot" else "Translation"])
            prev = mb
    x += 400
    c2l = BT.create_node(g, "Animation|ConvertSpaces|ComponentToLocal", unreal.IntPoint(int(x), 0), None)
    ci, co = _pins(c2l)
    BT.connect_pins(list(_pins(prev)[1].values())[0], list(ci.values())[0])
    ri, _ = _pins(root)
    BT.connect_pins(list(co.values())[0], ri["Result"])
    BT.compile_blueprint(bp)
    EAL.save_asset(ABP)
    return bp
