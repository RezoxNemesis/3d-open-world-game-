"""Varuna Tower's sky lounge (Act 2, mission 13 Gala Rehearsal) from tools/blender/varuna_build.py
(~/Games/LumenCity/varuna) -> /Game/Lumen/Varuna, set on the roof of the 210 m tower at map (-980, 1093) in Sky
Quarter (footprint about x -1000..-960, y 1080..1105; its long side along map x = UE X, so the lounge sits at yaw 0).
Materials: house_mats' M_LH_Surface instances; the LED wall shows T_VA_Screen (tools/tex/varuna_art.py).
Lights: four warm shadowless points under the chandeliers, a cool one in the server room (always on: indoors).
The mission spots go to varuna_spots.json: the service entrance on the street, the lift door inside the lounge,
Khanna at the lectern, guest places around the tables, the server desk and the guard posts on the roof.
import varuna_ue; varuna_ue.run()"""
import importlib
import json
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SRC = os.path.expanduser("~/Games/LumenCity/varuna")
DIR = "/Game/Lumen/Varuna"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SPOTS = os.path.expanduser("~/Games/LumenCity/varuna_spots.json")
FOLDER = "Varuna"
MAP = (-980.0, 1093.0)
SLOTS = {
    "VA_Glass": ("T_LH_Paint", (0.10, 0.14, 0.16), 1.0, 0.05, 0.4),
    "VA_Frame": ("T_LH_Paint", (0.07, 0.07, 0.08), 1.0, 0.4, 0.8),
    "VA_Stone": ("T_LH_Tile", (0.85, 0.83, 0.78), 0.5, 0.25, 0.0),
    "VA_Carpet": ("T_LH_Plaster", (0.36, 0.05, 0.07), 1.0, 0.9, 0.0),
    "VA_Gold": ("T_LH_Paint", (0.85, 0.64, 0.28), 1.0, 0.25, 1.0),
    "VA_Cloth": ("T_LH_Plaster", (0.92, 0.92, 0.90), 1.0, 0.8, 0.0),
    "VA_Wood": ("T_LH_Wood", (0.40, 0.25, 0.14), 1.0, 0.5, 0.0),
    "VA_Dark": ("T_LH_Paint", (0.04, 0.04, 0.05), 1.0, 0.5, 0.4),
    "VA_Leaf": ("T_LH_Plaster", (0.08, 0.30, 0.10), 1.0, 0.8, 0.0),
    "VA_Concrete": ("T_LH_Concrete", (0.55, 0.55, 0.53), 0.5, 0.9, 0.0),
    "VA_Screen": ("T_VA_Screen", (1.0, 1.0, 1.0), 1.0, 0.3, 0.0),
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
    sm = unreal.load_asset(DIR + "/" + name)
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(sm)
    return sm


def roof_z():
    """the tower roof under the lounge's centre (cm), ignoring the lounge itself"""
    world = unreal.EditorLevelLibrary.get_editor_world()
    ign = [a for a in EAS.get_all_level_actors() if a.get_folder_path() == FOLDER]
    X, Y = MAP[0] * 100.0, -MAP[1] * 100.0
    h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(X, Y, 40000), unreal.Vector(X, Y, -5000),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ign,
                                               unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z


def street_z(x, y):
    world = unreal.EditorLevelLibrary.get_editor_world()
    h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 3000), unreal.Vector(x, y, -5000),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                               unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else 1100.0


def run():
    for a in EAS.get_all_level_actors():
        if a.get_folder_path() == FOLDER:
            EAS.destroy_actor(a)
    lounge, server = _import("SM_Varuna_Lounge"), _import("SM_Varuna_Server")
    import house_mats
    importlib.reload(house_mats)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", "T_VA_Screen.png"))
    t.set_editor_property("destination_path", house_mats.MDIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    master = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    house_mats.assign(house_mats.instances(master, SLOTS), [DIR + "/SM_Varuna_Lounge", DIR + "/SM_Varuna_Server"])
    z = roof_z() + 30.0
    O = unreal.Vector(MAP[0] * 100.0, -MAP[1] * 100.0, z)

    def L(x, y, zz=0.0):                    # lounge local metres -> world cm (yaw 0; local +Y = UE +Y)
        return O + unreal.Vector(x * 100.0, y * 100.0, zz * 100.0)

    for sm, lab in ((lounge, "Varuna_Lounge"), (server, "Varuna_Server")):
        a = EAS.spawn_actor_from_object(sm, O)
        a.set_actor_label(lab); a.set_folder_path(FOLDER)
    for k, cx in enumerate((-8.0, -2.5, 3.0, 8.5)):
        pl = EAS.spawn_actor_from_class(unreal.PointLight, L(cx, 0.0, 3.4))
        pl.set_actor_label("Varuna_Light%d" % k); pl.set_folder_path(FOLDER)
        c = pl.get_component_by_class(unreal.PointLightComponent)
        c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        c.set_editor_property("intensity", 900.0)
        c.set_editor_property("attenuation_radius", 1900.0)
        c.set_editor_property("light_color", unreal.Color(255, 214, 160, 255))
        c.set_editor_property("cast_shadows", k == 3)
    pl = EAS.spawn_actor_from_class(unreal.PointLight, L(11.0, 0.0, 7.9))
    pl.set_actor_label("Varuna_ServerLight"); pl.set_folder_path(FOLDER)
    c = pl.get_component_by_class(unreal.PointLightComponent)
    c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    c.set_editor_property("intensity", 80.0)
    c.set_editor_property("attenuation_radius", 800.0)
    c.set_editor_property("light_color", unreal.Color(200, 230, 255, 255))
    c.set_editor_property("cast_shadows", False)
    # spots
    sx, sy = MAP[0] * 100.0, -(MAP[1] + 19.0) * 100.0        # the street on the tower's north side
    guests = []
    for tx in (-8.0, -2.5, 3.0):
        for ty in (-5.0, 0.0, 5.0):
            if tx == 3.0 and ty == 0.0:
                continue
            for dx, dy in ((1.9, 0.6), (-1.2, -1.7)):
                p = L(tx + dx, ty + dy, 0.1)
                guests.append((p.x, p.y, p.z))
    out = {
        "entrance": (sx, sy, street_z(sx, sy)),
        "lift": tuple(L(-13.0, -8.4, 0.1).to_tuple()),
        "khanna": tuple(L(13.6, 0.0, 0.55).to_tuple()),
        "guests": guests,
        "server": tuple(L(14.0, 0.0, 5.5).to_tuple()),
        # Varuna security on the roof: by the stair head, and at the server room door
        "guards": [tuple(L(9.6, 7.5, 5.5).to_tuple()) + (-90.0,), tuple(L(4.0, -6.0, 5.5).to_tuple()) + (180.0,)],
        "roof_z": z,
    }
    json.dump(out, open(SPOTS, "w"), indent=1)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out


def spots():
    return json.load(open(SPOTS)) if os.path.exists(SPOTS) else None
