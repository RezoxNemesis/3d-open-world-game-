"""The Neel Marine Drive lighthouse (tools/blender/lighthouse_build.py -> ~/Games/LumenCity/lighthouse/SM_Lighthouse.fbx):
/Game/Lumen/Landmarks/BP_Lighthouse = the tower mesh + a lamp that turns (the "Lamp" scene component, two spot lights back to
back, 12 degrees a second, lighthouse/EventGraph.dsl) and a warm glow in the lantern room; placed on the shore at the north end
of the bay (map 1185, 1960), where Zoya's race turns. import lighthouse_ue; lighthouse_ue.run()"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
SRC = os.path.expanduser("~/Games/LumenCity/lighthouse/SM_Lighthouse.fbx")
DIR = "/Game/Lumen/Landmarks"
LAMP_Z = 3040.0                 # lamp height above the foot (cm)
SPOT = (119700.0, -197000.0)    # map (1197, 1970): the edge of the shore lot, its rock base in the sea


def mesh():
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC)
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    t.set_editor_property("options", o)
    AT.import_asset_tasks([t])
    sm = unreal.load_asset(DIR + "/SM_Lighthouse")
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(sm)
    return sm


def blueprint(sm):
    import boat_ue
    path = DIR + "/BP_Lighthouse"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_Lighthouse", DIR, unreal.Blueprint, f)
    tower = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Tower")
    tower.set_editor_property("static_mesh", sm)
    lamp = boat_ue._add(bp, "Tower", unreal.SceneComponent, "Lamp")
    lamp.set_editor_property("relative_location", unreal.Vector(0, 0, LAMP_Z))
    for k, yaw in enumerate((0.0, 180.0)):
        s = boat_ue._add(bp, "Lamp", unreal.SpotLightComponent, "Beam%d" % k)
        s.set_editor_property("relative_rotation", unreal.Rotator(-2.0, 0, yaw))
        s.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        s.set_editor_property("intensity", 60000.0)
        s.set_editor_property("light_color", unreal.Color(r=255, g=236, b=200, a=255))
        s.set_editor_property("attenuation_radius", 60000.0)
        s.set_editor_property("inner_cone_angle", 2.0)
        s.set_editor_property("outer_cone_angle", 5.0)
        s.set_editor_property("cast_shadows", False)
        s.set_editor_property("use_inverse_squared_falloff", False)
        s.set_editor_property("light_falloff_exponent", 0.5)
    glow = boat_ue._add(bp, "Lamp", unreal.PointLightComponent, "Glow")
    glow.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    glow.set_editor_property("intensity", 400.0)
    glow.set_editor_property("light_color", unreal.Color(r=255, g=220, b=160, a=255))
    glow.set_editor_property("attenuation_radius", 900.0)
    glow.set_editor_property("cast_shadows", False)
    import traffic_ue
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    traffic_ue._put(bp, "EventGraph", "lighthouse/EventGraph.dsl")      # turns the Lamp only
    EAL.save_loaded_asset(bp)
    return bp


def place(bp):
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label() == "Lighthouse":
            es.destroy_actor(a)
    w = unreal.EditorLevelLibrary.get_editor_world()
    h = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(SPOT[0], SPOT[1], 6000), unreal.Vector(SPOT[0], SPOT[1], -3000),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    t = h.to_tuple() if h else (False,)
    z = t[4].z if t[0] else 1000.0
    a = es.spawn_actor_from_class(bp.generated_class(), unreal.Vector(SPOT[0], SPOT[1], z), unreal.Rotator(0, 0, 0))
    a.set_actor_label("Lighthouse"); a.set_folder_path("Landmarks")
    unreal.EditorLevelLibrary.save_current_level()
    return z, (t[9].get_actor_label() if t[0] and t[9] else None)


def run():
    bp = blueprint(mesh())
    return place(bp)
