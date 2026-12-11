"""The Old Fort land registry (tools/blender/registry_build.py -> ~/Games/LumenCity/registry + registry.json) for
Act 1's PAPER TRAIL: imports the shell (complex collision: walk in, climb both stair flights) and the props into
/Game/Lumen/Registry, gives every slot its textured material (house_mats master; basalt, record shelves, the board and
the clock from tools/tex/registry_textures.py -> assets/textures/T_OF_*.png), clears park trees from the footprint,
and places the building on the east edge of the Old Fort maidan facing the road, with its doors (BP_Door, the lab-home
leaf, yaw per door) and lights (tube lights inside, bracket lamps in the arcades).
import registry_ue as r; r.run()            -> also returns the world spots (entrance, file, guards) for missions_ue"""
import importlib
import json
import math
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/Games/LumenCity/registry")
DIR = "/Game/Lumen/Registry"
EAL = unreal.EditorAssetLibrary
# back-left outside corner (cm) and yaw: inside the maidan's east compound wall (x -137500), the arcade faces +X
# (east) across a 25 m forecourt to the gap in the wall at y 35000 (the gate to the road at x -136000)
ORIGIN = (-142000.0, 33500.0)
YAW = 0.0
TEX = ["T_OF_Basalt", "T_OF_Files", "T_OF_Sign", "T_OF_Clock"]
SLOTS = {
    "OF_Basalt": ("T_OF_Basalt", (1.0, 0.97, 0.94), 0.5, 0.88, 0.0),
    "OF_Lime": ("T_LH_Plaster", (0.86, 0.82, 0.72), 0.5, 0.85, 0.0),
    "OF_IntPlaster": ("T_LH_Plaster", (0.80, 0.78, 0.66), 0.5, 0.9, 0.0),
    "OF_Dado": ("T_LH_Paint", (0.26, 0.40, 0.33), 1.0, 0.45, 0.0),
    "OF_Teak": ("T_LH_Wood", (0.45, 0.30, 0.20), 1.0, 0.5, 0.0),
    "OF_Files": ("T_OF_Files", (1.0, 1.0, 1.0), 1.0, 0.85, 0.0),
    "OF_Sign": ("T_OF_Sign", (1.0, 1.0, 1.0), 1.0, 0.55, 0.0),
    "OF_Clock": ("T_OF_Clock", (1.0, 1.0, 1.0), 1.0, 0.5, 0.0),
    "OF_LampGreen": ("T_LH_Paint", (0.05, 0.32, 0.12), 1.0, 0.35, 0.0),
    "OF_Flag": ("T_LH_Paint", (0.95, 0.55, 0.15), 1.0, 0.9, 0.0),
}


def info():
    return json.load(open(os.path.join(SRC, "registry.json")))


def _import(name, complex_collision=True):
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


def materials():
    import house_mats
    importlib.reload(house_mats)
    repo_tex = os.path.join(os.path.dirname(os.path.dirname(HERE)), "assets", "textures")
    for n in TEX:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(repo_tex, n + ".png"))
        t.set_editor_property("destination_path", house_mats.MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    slots = dict(house_mats.SLOTS)
    slots.update(SLOTS)
    mis = house_mats.instances(unreal.load_asset(house_mats.MDIR + "/M_LH_Surface"), slots)
    return house_mats.assign(mis, [DIR + "/OF_Registry_Shell", DIR + "/OF_Registry_Props"])


def _down(x, y, top=8000.0):
    """ground height: the first hit that is not this building or a tree"""
    w = unreal.EditorLevelLibrary.get_editor_world()
    ign = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
           if a.get_actor_label().startswith(("OF_", "P_tree"))]
    h = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x, y, top), unreal.Vector(x, y, -3000.0),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ign, unreal.DrawDebugTrace.NONE, True)
    t = h.to_tuple() if h is not None else (False,)
    return t[4].z if t[0] else None


def W(bx, by, bz, oz):
    """building metres -> world cm"""
    c, s = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
    return unreal.Vector(ORIGIN[0] + (bx * c - by * s) * 100.0, ORIGIN[1] + (bx * s + by * c) * 100.0, oz + bz * 100.0)


def clear_trees(margin=600.0):
    """remove park-tree instances (HISM P_tree_*) inside the footprint + forecourt"""
    L, Wd = info()["size"]
    x0, x1 = ORIGIN[0] - margin, ORIGIN[0] + (L + 14.0) * 100.0
    y0, y1 = ORIGIN[1] - margin, ORIGIN[1] + Wd * 100.0 + margin
    gone = 0
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        for comp in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            if not comp.get_name().startswith("P_tree") and not a.get_actor_label().startswith("P_tree"):
                continue
            kill = []
            for i in range(comp.get_instance_count()):
                l = comp.get_instance_transform(i, True).translation
                if x0 < l.x < x1 and y0 < l.y < y1:
                    kill.append(i)
            if kill:
                comp.remove_instances(kill)
                gone += len(kill)
    return gone


def place():
    inf = info()
    L, Wd = inf["size"]
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("OF_"):
            es.destroy_actor(a)
    # floor level: just above the highest ground under the footprint (the 70 cm plinth hides the slope)
    zs = [_down(W(x, y, 0, 0).x, W(x, y, 0, 0).y) for x in (0, L / 2, L, L + 3) for y in (0, Wd / 2, Wd)]
    unreal.log("registry ground samples %s" % [round(z) for z in zs if z is not None])
    oz = max(z for z in zs if z is not None) + 15.0
    rot = unreal.Rotator(0, 0, YAW)
    for part in ("_Shell", "_Props"):
        a = es.spawn_actor_from_class(unreal.StaticMeshActor, W(0, 0, 0, oz), rot)
        a.static_mesh_component.set_static_mesh(unreal.load_asset(DIR + "/OF_Registry" + part))
        a.set_actor_label("OF_Registry" + part)
        a.set_folder_path("Registry")
    door_bp = unreal.load_asset("/Game/Lumen/House/BP_Door").generated_class()
    for k, (x, y, z, yaw) in enumerate(inf["doors"]):
        d = es.spawn_actor_from_class(door_bp, W(x, y, z, oz), unreal.Rotator(0, 0, YAW + yaw))
        d.set_actor_label("OF_Door%d" % k)
        d.set_folder_path("Registry")
        # the lab-home leaf is painted blue: here it is old teak
        teak = unreal.load_asset("/Game/Lumen/House/Materials/MI_OF_Teak")
        for c in d.get_components_by_class(unreal.StaticMeshComponent):
            for i in range(c.get_num_materials()):
                c.set_material(i, teak)
    for k, (x, y, z, cd) in enumerate(inf["lights"]):
        l = es.spawn_actor_from_class(unreal.PointLight, W(x, y, z, oz), rot)
        l.set_actor_label("OF_Light%d" % k)
        l.set_folder_path("Registry")
        lc = l.point_light_component
        lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        lc.set_editor_property("intensity", cd)
        warm = cd < 100.0                                  # bracket lamps and the reading lamp: warm; tube lights: cool
        lc.set_editor_property("light_color", unreal.Color(r=255, g=214, b=160, a=255) if warm else unreal.Color(r=235, g=246, b=255, a=255))
        lc.set_editor_property("attenuation_radius", 900.0 if not warm else 700.0)
        lc.set_editor_property("source_length", 0.0 if warm else 110.0)
        lc.set_editor_property("cast_shadows", False)
    unreal.EditorLevelLibrary.save_current_level()
    vt = lambda v: [v.x, v.y, v.z]
    spots = {"FORT": vt(W(*inf["entrance"], oz)), "FILE": vt(W(*inf["file_spot"], oz)),
             "GUARDS": [vt(W(x, y, z, oz)) + [YAW + yaw] for x, y, z, yaw in inf["guards"]], "oz": oz}
    json.dump(spots, open(os.path.join(SRC, "registry_spots.json"), "w"), indent=1)
    return spots


def spots():
    """world spots saved by the last place() (for missions_ue)"""
    p = os.path.join(SRC, "registry_spots.json")
    return json.load(open(p)) if os.path.exists(p) else None


def run(meshes=True):
    if meshes:
        _import("OF_Registry_Shell")
        _import("OF_Registry_Props")
    m = materials()
    t = clear_trees()
    s = place()
    return {"materials": m, "trees_removed": t, "oz": s["oz"], "FORT": s["FORT"], "FILE": s["FILE"]}
