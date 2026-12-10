"""Koliwada buildings on the quay (tools/blender/koliwada_build.py -> ~/Games/LumenCity/koliwada + koliwada.json):
imports each building's shell + props into /Game/Lumen/Koliwada, makes BP_Shutter (house/shutter.dsl), places the
buildings along the quay with their doors (BP_Door, lab-home leaf), shutters and tube lights, and gives every slot its
textured material (house_mats instances; the exterior plaster tints come from koliwada.json).
import koliwada_ue as k; k.run()   (house_ue.quay() must already cover the layout; QUAY there reaches y 33600)"""
import importlib
import json
import math
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/Games/LumenCity/koliwada")
DIR = "/Game/Lumen/Koliwada"
EAL = unreal.EditorAssetLibrary
# building -> world cm of its back-left outside corner (ground floor at z 0 -> 1120, like the lab-home), yaw
LAYOUT = {"KW_ShopB": (121150.0, 34400.0, 1120.0), "KW_ShopA": (121150.0, 34900.0, 1120.0),
          "KW_AaiHouse": (121150.0, 35900.0, 1120.0), "KW_Chawl": (121150.0, 37900.0, 1120.0),
          "KW_QuayProps": (121150.0, 33600.0, 1120.0)}


def _import(name, complex_collision=True):
    import house_ue
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", "%s/%s.fbx" % (SRC, name))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", not complex_collision)
    t.set_editor_property("options", o)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    sm = unreal.load_asset(DIR + "/" + name)
    if complex_collision:
        sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(sm)
    return sm


def info():
    return json.load(open(os.path.join(SRC, "koliwada.json")))


def import_all(names=None):
    inf = info()
    out = []
    for b in (names or inf["buildings"]):
        for part in ("_Shell", "_Props"):
            _import(b + part)
            out.append(b + part)
    _import("SM_KW_Shutter", complex_collision=False)
    return out


def make_shutter_bp():
    import boat_ue
    import traffic_ue
    path = DIR + "/BP_Shutter"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Actor)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_Shutter", DIR, unreal.Blueprint, f)
    leaf = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Panel")
    leaf.set_editor_property("static_mesh", unreal.load_asset(DIR + "/SM_KW_Shutter"))
    leaf.set_collision_profile_name("BlockAllDynamic")
    leaf.set_editor_property("can_ever_affect_navigation", False)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("Open", "bool"), ("FPrev", "bool"), ("Lift", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["Shutter"])
    return traffic_ue._put(bp, "EventGraph", "house/shutter.dsl")


def materials():
    import house_mats
    importlib.reload(house_mats)
    inf = info()
    slots = dict(house_mats.SLOTS)
    for name, rgb in inf["tints"].items():
        slots[name] = ("T_LH_Plaster", tuple(rgb), 0.5, 0.9, 0.0)
    house_mats.textures()
    mis = house_mats.instances(house_mats.master(), slots)
    paths = [DIR + "/" + b + p for b in inf["buildings"] for p in ("_Shell", "_Props")] + [DIR + "/SM_KW_Shutter"]
    return house_mats.assign(mis, paths)


def place():
    inf = info()
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    door_bp = unreal.load_asset("/Game/Lumen/House/BP_Door").generated_class()
    sh_bp = unreal.load_asset(DIR + "/BP_Shutter").generated_class()
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("KW_"):
            es.destroy_actor(a)
    n = {"doors": 0, "shutters": 0, "lights": 0}
    for b, (ox, oy, oz) in LAYOUT.items():
        rot = unreal.Rotator(0, 0, 0)
        W = lambda x, y, z: unreal.Vector(ox + x * 100.0, oy + y * 100.0, oz + z * 100.0)
        for part in ("_Shell", "_Props"):
            a = es.spawn_actor_from_class(unreal.StaticMeshActor, W(0, 0, 0), rot)
            a.static_mesh_component.set_static_mesh(unreal.load_asset(DIR + "/" + b + part))
            a.set_actor_label(b + part)
        bi = inf["buildings"][b]
        for k, (x, y, z) in enumerate(bi["doors"]):
            d = es.spawn_actor_from_class(door_bp, W(x, y, z), rot)
            d.set_actor_label("%s_Door%d" % (b, k))
            n["doors"] += 1
        for k, (x, y, z, w) in enumerate(bi["shutters"]):
            s = es.spawn_actor_from_class(sh_bp, W(x, y, z), rot)
            s.set_actor_label("%s_Shutter%d" % (b, k))
            n["shutters"] += 1
        for k, (x, y, z, cd) in enumerate(bi["lights"]):
            l = es.spawn_actor_from_class(unreal.PointLight, W(x, y, z), rot)
            l.set_actor_label("%s_Light%d" % (b, k))
            lc = l.point_light_component
            lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
            lc.set_editor_property("intensity", cd)
            lc.set_editor_property("light_color", unreal.Color(r=255, g=244, b=226, a=255))
            lc.set_editor_property("attenuation_radius", 600.0)
            lc.set_editor_property("source_length", 110.0)
            lc.set_editor_property("cast_shadows", False)
            n["lights"] += 1
    unreal.EditorLevelLibrary.save_current_level()
    return n
