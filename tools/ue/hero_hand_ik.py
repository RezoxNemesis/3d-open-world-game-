"""Hands on the steering wheel: two Two-Bone IK nodes at the end of the hero's anim graph (ABP_Hero_Combat_MH).
Root <- ComponentToLocal <- TwoBoneIK(hand_r) <- TwoBoneIK(hand_l) <- LocalToComponent <- (what fed Root before)
Effectors are world-space member variables WheelL / WheelR; HandIK (0..1) is the alpha.  BP_DriveManager.DriveViews
sets them every tick while driving (rim points at 10 and 2 o'clock); LeaveCar sets HandIK back to 0.
The car pose itself plays through the DefaultSlot as a looping dynamic montage so the graph (and the IK) runs.
Run: import hero_hand_ik as h; h.build()"""
import importlib
import unreal

ABP = "/Game/Lumen/Hero/MH/ABP_Hero_Combat_MH"
BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools


def _pins(node):
    info = BT.get_node_infos([node])[0]
    return {p.name: p for p in info.input_pins}, {p.name: p for p in info.output_pins}


def build():
    bp = unreal.load_asset(ABP)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("WheelL", "Vector"), ("WheelR", "Vector"), ("HandIK", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    g = [x for x in BT.list_graphs(bp) if x.get_name() == "AnimGraph"][0]
    ns = BT.find_nodes(g, "", None, False)
    root = [n for n in ns if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    if [n for n in ns if n.get_class().get_name() == "AnimGraphNode_TwoBoneIK"]:
        print("already built")
        return
    ri, _ = _pins(root)
    src = ri["Result"].connected_pins[0]
    BT.break_pins(src, ri["Result"].pin_id)
    x = 600
    l2c = BT.create_node(g, "Animation|ConvertSpaces|LocalToComponent", unreal.IntPoint(x, 300), None)
    BT.connect_pins(src, list(_pins(l2c)[0].values())[0].pin_id)
    prev = l2c
    for side, var in (("l", "WheelL"), ("r", "WheelR")):
        x += 350
        ik = BT.create_node(g, "Animation|SkeletalControls|TwoBoneIK", unreal.IntPoint(x, 300), None)
        gn = unreal.load_object(None, ik.get_path_name())
        node = gn.get_editor_property("node")
        br = unreal.BoneReference(); br.set_editor_property("bone_name", "hand_" + side)
        node.set_editor_property("ik_bone", br)
        node.set_editor_property("effector_location_space", unreal.BoneControlSpace.BCS_WORLD_SPACE)
        node.set_editor_property("allow_stretching", False)
        gn.set_editor_property("node", node)
        ii, io = _pins(ik)
        BT.connect_pins(list(_pins(prev)[1].values())[0].pin_id, ii["ComponentPose"].pin_id)
        get = BT.create_node(g, "Variables|Default|Get" + var, unreal.IntPoint(x - 200, 520), None)
        BT.connect_pins(list(_pins(get)[1].values())[0].pin_id, ii["EffectorLocation"].pin_id)
        ga = BT.create_node(g, "Variables|Default|GetHandIK", unreal.IntPoint(x - 200, 600), None)
        BT.connect_pins(list(_pins(ga)[1].values())[0].pin_id, ii["Alpha"].pin_id)
        prev = ik
    x += 350
    c2l = BT.create_node(g, "Animation|ConvertSpaces|ComponentToLocal", unreal.IntPoint(x, 300), None)
    BT.connect_pins(list(_pins(prev)[1].values())[0].pin_id, list(_pins(c2l)[0].values())[0].pin_id)
    BT.connect_pins(list(_pins(c2l)[1].values())[0].pin_id, ri["Result"].pin_id)
    BT.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    print("built", bp.get_editor_property("status") if hasattr(bp, "status") else "")
