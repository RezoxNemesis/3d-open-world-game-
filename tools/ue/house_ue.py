"""Vikas's lab-home (tools/blender/house_build.py -> ~/Games/LumenCity/house): imports the shell, the baked props and
the door leaf into /Game/Lumen/House, makes BP_Door (house/door.dsl), and places the house with its door and tube
lights. House metres -> world: origin + (x, y, z) * 100 (meshes are pre-mirrored, so house +Y = world +Y).
import house_ue as h; h.probe([...]) to test sites, then h.run(origin=(x, y, z))"""
import importlib
import os
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/Games/LumenCity/house")
DIR = "/Game/Lumen/House"
EAL = unreal.EditorAssetLibrary
DOOR_PIVOT = (7.86, 1.02, 0.0)
# tube lights: (x, y, z) house metres, intensity (cd), shadows
LIGHTS = [((3.6, 2.9, 2.85), 260.0, True), ((2.1, 2.05, 6.0), 200.0, False), ((6.6, 0.45, 6.0), 200.0, False)]


def _import(name, complex_collision):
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
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(sm)
    return sm


def import_all():
    return {n: _import(n, c) for n, c in (("SM_LabHouse_Shell", True), ("SM_LabHouse_Props", True), ("SM_LabDoor", False))}


def make_door_bp(sm):
    import boat_ue
    path = DIR + "/BP_Door"
    if EAL.does_asset_exist(path):
        bp = unreal.load_asset(path)
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Actor)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_Door", DIR, unreal.Blueprint, f)
    leaf = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Leaf")
    leaf.set_editor_property("static_mesh", sm)
    leaf.set_collision_profile_name("BlockAllDynamic")
    leaf.set_editor_property("can_ever_affect_navigation", False)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("Open", "bool"), ("FPrev", "bool"), ("Ang", "float"), ("BaseYaw", "float")):
        if n not in have:
            BT.add_variable(bp, n, t)
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["Door"])
    import traffic_ue
    return bp, traffic_ue._put(bp, "EventGraph", "house/door.dsl")


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _down(x, y, ztop=6000.0, zbot=-2000.0):
    h = unreal.SystemLibrary.line_trace_single(_world(), unreal.Vector(x, y, ztop), unreal.Vector(x, y, zbot),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                               unreal.DrawDebugTrace.NONE, True)
    if not h:
        return None, ""
    t = h.to_tuple()
    act = t[9] if len(t) > 9 else None
    return round(t[4].z), (act.get_actor_label() if act else "")


def probe(sites, margin=2.0):
    """for each site origin (x, y): ground heights and hit actors over the footprint (+ margin) on a 1 m grid"""
    out = {}
    for (x, y) in sites:
        zs, acts = [], {}
        for i in range(int(-margin), int(8 + margin) + 1):
            for j in range(int(-margin), int(6 + margin) + 1):
                z, a = _down(x + i * 100.0, y + j * 100.0)
                if z is not None:
                    zs.append(z)
                    acts[a] = acts.get(a, 0) + 1
        out["%d,%d" % (x, y)] = {"n": len(zs), "zmin": min(zs) if zs else None, "zmax": max(zs) if zs else None,
                                 "acts": sorted(acts.items(), key=lambda kv: -kv[1])[:5]}
    return out


QUAY = (120850.0, 122600.0, 33600.0, 39700.0, 1090.0)   # x0, x1, y0, y1, top z (cm): Koliwada quay south of the jetty
ORIGIN = (121150.0, 37000.0, 1120.0)                     # house on the quay, door facing the sea


def quay_material():
    """world-aligned concrete for the quay slab (the cube's 0..1 UVs would stretch one tile over 60 m) with 2 m
    expansion joints and darker damp near the sea edge"""
    M = unreal.MaterialEditingLibrary
    path = DIR + "/Materials/M_KW_Quay"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_KW_Quay", DIR + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    E = lambda c, x, y: M.create_material_expression(mat, c, x, y)
    wp = E(unreal.MaterialExpressionWorldPosition, -1200, 0)
    xy = E(unreal.MaterialExpressionComponentMask, -1000, 0); xy.set_editor_property("r", True); xy.set_editor_property("g", True)
    M.connect_material_expressions(wp, "", xy, "")
    sc = E(unreal.MaterialExpressionDivide, -850, 0); sc.set_editor_property("const_b", 200.0)
    M.connect_material_expressions(xy, "", sc, "A")
    tx = E(unreal.MaterialExpressionTextureSample, -650, 0)
    tx.set_editor_property("texture", unreal.load_asset(DIR + "/Materials/T_LH_Concrete"))
    M.connect_material_expressions(sc, "", tx, "UVs")
    # joints: frac(xy / 2 m) close to 0 -> dark line
    fr = E(unreal.MaterialExpressionFrac, -650, 250)
    M.connect_material_expressions(sc, "", fr, "")
    jx = E(unreal.MaterialExpressionComponentMask, -500, 220); jx.set_editor_property("r", True)
    jy = E(unreal.MaterialExpressionComponentMask, -500, 300); jy.set_editor_property("g", True)
    M.connect_material_expressions(fr, "", jx, ""); M.connect_material_expressions(fr, "", jy, "")
    mn = E(unreal.MaterialExpressionMin, -380, 260)
    M.connect_material_expressions(jx, "", mn, "A"); M.connect_material_expressions(jy, "", mn, "B")
    st = E(unreal.MaterialExpressionSmoothStep, -250, 260)
    st.set_editor_property("const_min", 0.0); st.set_editor_property("const_max", 0.012)
    M.connect_material_expressions(mn, "", st, "Value")
    lr = E(unreal.MaterialExpressionLinearInterpolate, -100, 100)
    dk = E(unreal.MaterialExpressionMultiply, -380, 80); dk.set_editor_property("const_b", 0.45)
    M.connect_material_expressions(tx, "RGB", dk, "A")
    M.connect_material_expressions(dk, "", lr, "A"); M.connect_material_expressions(tx, "RGB", lr, "B")
    M.connect_material_expressions(st, "", lr, "Alpha")
    tint = E(unreal.MaterialExpressionMultiply, 60, 100); tint.set_editor_property("const_b", 0.82)
    M.connect_material_expressions(lr, "", tint, "A")
    M.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = E(unreal.MaterialExpressionConstant, 60, 250); r.set_editor_property("r", 0.88)
    M.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def quay():
    """concrete quay slab (3 m thick) from the city edge out over the shore, with pilings under its sea edge"""
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("Koliwada_Quay"):
            es.destroy_actor(a)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    con = unreal.load_asset(DIR + "/Materials/MI_LH_Concrete") if EAL.does_asset_exist(DIR + "/Materials/MI_LH_Concrete") else unreal.load_asset(DIR + "/LH_Concrete")
    x0, x1, y0, y1, zt = QUAY
    a = es.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, zt - 150.0), unreal.Rotator(0, 0, 0))
    a.static_mesh_component.set_static_mesh(cube)
    a.set_actor_scale3d(unreal.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, 3.0))
    a.static_mesh_component.set_material(0, quay_material())
    a.set_actor_label("Koliwada_Quay")
    k = 0
    y = y0 + 150.0
    while y < y1:
        for x in (x1 - 120.0, x1 - 700.0):
            p = es.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, (zt - 300.0) / 2 - 100.0), unreal.Rotator(0, 0, 0))
            p.static_mesh_component.set_static_mesh(cyl)
            p.set_actor_scale3d(unreal.Vector(0.9, 0.9, (zt - 300.0 + 200.0) / 100.0))
            p.static_mesh_component.set_material(0, con)
            p.set_actor_label("Koliwada_Quay_Pile%d" % k)
            k += 1
        y += 600.0
    return k


def run(origin=ORIGIN, yaw=0.0, meshes=True):
    """origin = world cm of the house's back-left outside corner at ground-floor tile level (z 0 in house space)"""
    sms = import_all() if meshes else {n: unreal.load_asset(DIR + "/" + n) for n in ("SM_LabHouse_Shell", "SM_LabHouse_Props", "SM_LabDoor")}
    bp, st = make_door_bp(sms["SM_LabDoor"])
    es = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.get_actor_label().startswith("LabHouse_") or a.get_class() == bp.generated_class():
            es.destroy_actor(a)
    piles = quay()
    ox, oy, oz = origin
    rot = unreal.Rotator(0, 0, yaw)
    import math
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def W(x, y, z):
        return unreal.Vector(ox + (x * c - y * s) * 100.0, oy + (x * s + y * c) * 100.0, oz + z * 100.0)

    for n in ("SM_LabHouse_Shell", "SM_LabHouse_Props"):
        a = es.spawn_actor_from_class(unreal.StaticMeshActor, W(0, 0, 0), rot)
        a.static_mesh_component.set_static_mesh(sms[n])
        a.set_actor_label("LabHouse_" + n[13:])
    d = es.spawn_actor_from_class(bp.generated_class(), W(*DOOR_PIVOT), rot)
    d.set_actor_label("LabHouse_Door")
    for k, ((x, y, z), cd, sh) in enumerate(LIGHTS):
        l = es.spawn_actor_from_class(unreal.PointLight, W(x, y, z), rot)
        l.set_actor_label("LabHouse_Light%d" % k)
        lc = l.point_light_component
        lc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        lc.set_editor_property("intensity", cd)
        lc.set_editor_property("light_color", unreal.Color(r=255, g=244, b=226, a=255))
        lc.set_editor_property("attenuation_radius", 700.0)
        lc.set_editor_property("source_length", 110.0)
        lc.set_editor_property("cast_shadows", sh)
    unreal.EditorLevelLibrary.save_current_level()
    return {"piles": piles, "door_bp": st, "door": [round(v) for v in (d.get_actor_location().x, d.get_actor_location().y, d.get_actor_location().z)]}
