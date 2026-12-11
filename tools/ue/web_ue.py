"""Vikas's web shooter in Unreal (tools/ue/web/README.md, graph web/EventGraph.dsl). import web_ue as w; w.run()
Creates /Game/Lumen/BP_WebShooter (an Actor with a cylinder component "Line"), its variables, installs the graph,
and places one 'WebShooter' actor in the level."""
import importlib
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
BTm = importlib.import_module("editor_toolset.toolsets.blueprint")
BT = BTm.BlueprintTools
PATH = "/Game/Lumen/BP_WebShooter"


def material():
    """a pale, slightly glossy line (the nylon polymer)"""
    import house_mats
    mat = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    return house_mats.instances(mat, {"WEB_Line": ("T_LH_Paint", (0.86, 0.88, 0.9), 1.0, 0.35, 0.0)})["WEB_Line"]


def blueprint():
    import boat_ue
    if EAL.does_asset_exist(PATH):
        bp = unreal.load_asset(PATH)
    else:
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_WebShooter", "/Game/Lumen", unreal.Blueprint, f)
    line = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Line")
    line.set_editor_property("static_mesh", unreal.load_asset("/Engine/BasicShapes/Cylinder"))
    line.set_material(0, material())
    line.set_collision_profile_name("NoCollision")
    line.set_editor_property("can_ever_affect_navigation", False)
    line.set_editor_property("cast_shadow", False)
    line.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    line.set_editor_property("visible", False)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("Mode", "int"), ("Anchor", "Vector"), ("RopeLen", "float"), ("FireT", "float"), ("Range", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    if "PullTarget" not in have:
        BT.add_object_variable(bp, "PullTarget", unreal.Actor.static_class())
    BT.compile_blueprint(bp)
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("Range", 6000.0)
    EAL.save_loaded_asset(bp)
    return bp


def graph():
    import install_dsl
    st = install_dsl.put(PATH, "EventGraph", "web/EventGraph.dsl")
    bp = unreal.load_asset(PATH)
    d = str(BT.read_graph_dsl([g for g in BT.list_graphs(bp) if g.get_name() == "EventGraph"][0]))
    return {"status": st, "len": len(d), "launch": d.count("LaunchCharacter"), "trace": d.count("LineTrace"),
            "line": d.count("SetWorldScale3D")}


def place():
    bp = unreal.load_asset(PATH)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not [a for a in eas.get_all_level_actors() if a.get_class() == bp.generated_class()]:
        a = eas.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 5000))
        a.set_actor_label("WebShooter")
    unreal.EditorLevelLibrary.save_current_level()


def run():
    blueprint()
    out = graph()
    place()
    return out
