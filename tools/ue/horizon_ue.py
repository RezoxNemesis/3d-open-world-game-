"""The land beyond the map (tools/city/horizon.py -> ~/Games/LumenCity/citybuild/horizon.glb) and the map's edge walls.
import horizon_ue as h; h.run()
- SM_Horizon: one backdrop mesh, Nanite, no collision, M_Horizon (vertex colour, rough), actor 'Horizon' at the origin
- EdgeWall_W / _N / _S: invisible blocking walls just outside the west, north and south map edges (reaching 2 km
  out to sea so nobody swims round them); the east is the open sea."""
import os
import unreal

SRC = os.path.expanduser("~/Games/LumenCity/citybuild/horizon.glb")
DIR = "/Game/Lumen/City/Horizon"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
M = unreal.MaterialEditingLibrary
X0, X1, Y0, Y1 = -2800.0, 1600.0, -2000.0, 2000.0


def material():
    path = DIR + "/M_Horizon"
    mat = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset("M_Horizon", DIR, unreal.Material, unreal.MaterialFactoryNew())
    M.delete_all_material_expressions(mat)
    vc = M.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -400, 0)
    M.connect_material_property(vc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = M.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
    r.set_editor_property("r", 0.95)
    M.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mat.set_editor_property("used_with_nanite", True)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def import_mesh(mat):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", SRC)
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    sm = None
    for p in EAL.list_assets(DIR, recursive=True):
        a = EAL.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            sm = a
        elif isinstance(a, (unreal.MaterialInstanceConstant,)) or (isinstance(a, unreal.Material) and a.get_name() != "M_Horizon"):
            EAL.delete_asset(p)
    for k in range(len(sm.static_materials)):
        sm.set_material(k, mat)
    ns = sm.get_editor_property("nanite_settings"); ns.enabled = True; sm.set_editor_property("nanite_settings", ns)
    # no collision at all: an import-generated box would enclose the whole city and jam the camera arm
    unreal.EditorStaticMeshLibrary.remove_collisions(sm) if hasattr(unreal, "EditorStaticMeshLibrary") else None
    try:
        unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    EAL.save_loaded_asset(sm)
    return sm


def place(sm):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        if a.get_actor_label() in ("Horizon", "EdgeWall_W", "EdgeWall_N", "EdgeWall_S"):
            eas.destroy_actor(a)
    h = eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    h.set_actor_label("Horizon"); h.set_folder_path("City/Horizon")
    c = h.static_mesh_component
    c.set_collision_profile_name("NoCollision")
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("can_ever_affect_navigation", False)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    walls = {  # name: centre (map m), size (m), z0..z1 m
        "EdgeWall_W": ((X0 - 15.0, 0.5 * (Y0 + Y1)), (10.0, (Y1 - Y0) + 60.0)),
        "EdgeWall_N": ((0.5 * (X0 + X1 + 2000.0), Y1 + 15.0), ((X1 + 2000.0 - X0) + 60.0, 10.0)),
        "EdgeWall_S": ((0.5 * (X0 + X1 + 2000.0), Y0 - 15.0), ((X1 + 2000.0 - X0) + 60.0, 10.0)),
    }
    for n, ((cx, cy), (sx, sy)) in walls.items():
        a = eas.spawn_actor_from_object(cube, unreal.Vector(cx * 100, -cy * 100, 15000.0), unreal.Rotator(0, 0, 0))
        a.set_actor_label(n); a.set_folder_path("City/Horizon")
        a.set_actor_scale3d(unreal.Vector(sx, sy, 400.0))            # cube is 1 m; 400 m tall, from -50 m
        a.set_actor_hidden_in_game(True)
        sc = a.static_mesh_component
        sc.set_collision_profile_name("BlockAll")
        sc.set_editor_property("can_ever_affect_navigation", False)
        sc.set_editor_property("cast_shadow", False)
    unreal.EditorLevelLibrary.save_current_level()
    return [a.get_actor_label() for a in eas.get_all_level_actors() if a.get_folder_path() and "Horizon" in str(a.get_folder_path())]


def run():
    mat = material()
    return place(import_mesh(mat))


def fix_collision():
    """remove the mesh's simple collision and make sure the placed actor collides with nothing"""
    sm = None
    for p in EAL.list_assets(DIR, recursive=True):
        a = EAL.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            sm = a
    before = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_simple_collision_count(sm)
    unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).remove_collisions(sm)
    EAL.save_loaded_asset(sm)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == "Horizon":
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            prof = str(a.static_mesh_component.get_collision_profile_name())
    unreal.EditorLevelLibrary.save_current_level()
    return {"simple_before": before, "simple_after": unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_simple_collision_count(sm), "profile": prof}
