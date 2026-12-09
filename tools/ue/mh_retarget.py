"""Drive the hero's MetaHuman body by retargeting from the Manny mesh instead of leader pose.
Leader pose copied Manny's bone lengths onto the MetaHuman skin, which squeezed the shoulders
(most visible on the right side from behind). Retargeting keeps the MetaHuman's own proportions.
Run in the editor: import mh_retarget as m; m.build()"""
import importlib
import unreal

EAL = unreal.EditorAssetLibrary
BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
DIR = "/Game/Lumen/Hero"
RTG = DIR + "/RTG_Manny_to_MH"
ABP = DIR + "/ABP_MH_FromManny"
SRC_RIG = "/Game/NYC/People/MPFB4/IK_Manny"
TGT_RIG = "/MetaHumanCharacter/Animation/Retargeting/IK_MH_IKRig"
MH_SKEL = "/MetaHumanCharacter/Female/Medium/NormalWeight/Body/metahuman_base_skel"
HERO = "/Game/Lumen/BP_LumenHero"


def _pins(node):
    info = BT.get_node_infos([node])[0]
    return {p.name: p.pin_id for p in info.input_pins}, {p.name: p.pin_id for p in info.output_pins}


def chains():
    out = {}
    for p in (SRC_RIG, TGT_RIG):
        rig = unreal.load_asset(p)
        c = unreal.IKRigController.get_controller(rig)
        out[p] = [str(x.get_editor_property("chain_name")) for x in c.get_retarget_chains()]
        out[p + ":root"] = str(c.get_retarget_root())
    return out


def make_rtg():
    if EAL.does_asset_exist(RTG):
        EAL.delete_asset(RTG)
    f = unreal.IKRetargetFactory()
    rtg = unreal.AssetToolsHelpers.get_asset_tools().create_asset("RTG_Manny_to_MH", DIR, unreal.IKRetargeter, f)
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, unreal.load_asset(SRC_RIG))
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, unreal.load_asset(TGT_RIG))
    try:
        c.add_default_ops()
    except Exception as e:
        print("add_default_ops", e)
    try:
        c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    except Exception as e:
        print("auto_map", e)
    EAL.save_asset(RTG)
    return rtg


def make_abp():
    if EAL.does_asset_exist(ABP):
        EAL.delete_asset(ABP)
    f = unreal.AnimBlueprintFactory()
    f.set_editor_property("target_skeleton", unreal.load_asset(MH_SKEL))
    f.set_editor_property("parent_class", unreal.AnimInstance)
    bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("ABP_MH_FromManny", DIR, unreal.AnimBlueprint, f)
    BT.compile_blueprint(bp)
    g = BT.get_graph(bp, "AnimGraph")
    root = [n for n in BT.find_nodes(g, "", None, False) if "Root" in n.get_name()][0]
    types = [t for t in BT.find_node_types(g, "Retarget Pose From Mesh", []) ]
    print("types", types)
    rn = BT.create_node(g, types[0], unreal.IntPoint(-400, 0), None)
    gn = unreal.load_object(None, rn.get_path_name())
    node = gn.get_editor_property("node")
    node.set_editor_property("use_attached_parent", True)
    node.set_editor_property("ik_retargeter_asset", unreal.load_asset(RTG))
    gn.set_editor_property("node", node)
    _, ro = _pins(rn)
    ri, _ = _pins(root)
    BT.connect_pins(list(ro.values())[0], ri["Result"])
    BT.compile_blueprint(bp)
    EAL.save_asset(ABP)
    return bp


def retarget_hero_set():
    """IK-retarget the hero's whole animation set from Manny onto the MetaHuman skeleton (/Game/Lumen/Hero/MH, suffix _MH).
    Playing Manny anims on the MetaHuman through compatible skeletons gave stiff, short steps and the foot-IK control rig
    froze the legs (no ik_* bones on the MetaHuman).  Root chain unmapped and the Root Motion op off: copying Manny's root
    onto the MetaHuman root dropped the pelvis to the ground (shirt stretched into a 'tunic')."""
    r = unreal.load_asset(RTG)
    c = unreal.IKRetargeterController.get_controller(r)
    c.set_source_chain("None", "Root")
    c.set_retarget_op_enabled(c.get_index_of_op_by_name("Root Motion"), False)
    EAL.save_loaded_asset(r)
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    paths = ["/Game/Lumen/Hero/ABP_Hero_Combat", "/Game/Lumen/Anims/A_GT_Enter", "/Game/Lumen/Anims/A_GT_Sit",
             "/Game/Lumen/Anims/A_GT_LookBack", "/Game/Lumen/Anims/A_NPC_Idle"]
    ads = [ar.get_asset_by_object_path(p + "." + p.split("/")[-1]) for p in paths]
    return unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        ads, unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"),
        unreal.load_asset("/Game/MetaHumans/Vikas/Unpacked/MH_Vikas/Body/SKM_MH_Vikas_BodyMesh"), r,
        "", "", "", "_MH", "/Game/Lumen/Hero/MH", False, True, True)
