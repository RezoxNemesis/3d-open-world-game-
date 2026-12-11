"""City traffic: import the cheap traffic car, build BP_TrafficCar and BP_Traffic, and fill BP_Traffic's lane data from
the city road graph (game_data/city.json, metres; UE cm = x100, X east, Y south, right of travel = (-dy, dx)).
Run: import traffic_ue as t; t.run()"""
import os, json, math, importlib
import unreal

BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
EAL = unreal.EditorAssetLibrary
DIR = "/Game/Lumen/Traffic"
HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.path.expanduser(os.path.join(os.environ.get("LUMEN_CITY_DATA", "~/Games/LumenNYC/game_data"), "city.json"))
FBX = os.path.expanduser("~/Games/LumenNYC/work/traffic/SM_TrafficCar.fbx")
KINDS = {"primary": 1300.0, "secondary": 1150.0, "tertiary": 1050.0, "unclassified": 900.0, "residential": 850.0,
         "primary_link": 1000.0, "secondary_link": 950.0, "tertiary_link": 900.0, "trunk": 1400.0, "trunk_link": 1000.0}
MATS = {"TC_Paint": ((0.3, 0.3, 0.3), 0.25, 0.6, None), "TC_Glass": ((0.01, 0.012, 0.014), 0.05, 0.0, None),
        "TC_Head": ((0.9, 0.9, 0.85), 0.2, 0.0, (2.0, 2.0, 1.9)), "TC_Tail": ((0.3, 0.0, 0.0), 0.3, 0.0, (1.5, 0.02, 0.02)),
        "TC_Tyre": ((0.02, 0.02, 0.02), 0.9, 0.0, None), "TC_Metal": ((0.6, 0.6, 0.62), 0.3, 1.0, None),
        "TC_Black": ((0.012, 0.012, 0.014), 0.5, 0.0, None)}


# ------------------------------------------------------------------ lanes
def rdp(P, eps):
    """Douglas-Peucker in plan: keep only the points that bend the line more than eps (m)"""
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1e-6
    i, dm = 0, -1.0
    for k in range(1, len(P) - 1):
        d = abs((P[k][0] - a[0]) * dy - (P[k][1] - a[1]) * dx) / L
        if d > dm:
            i, dm = k, d
    if dm <= eps:
        return [a, b]
    return rdp(P[:i + 1], eps)[:-1] + rdp(P[i:], eps)


def lanes(radius=900.0, trim=5.0, step=8.0, kinds=None, simplify=0.0):
    """kinds: road classes that get traffic (default all in KINDS); step: lane point spacing in m (the lane arrays live on
    BP_Traffic's defaults: ~60k points ran the editor out of memory, so the own city uses main roads at 25 m)"""
    m = json.load(open(CITY))
    out = []          # (start_node, end_node, pts_cm, speed, road_id)
    for ri, r in enumerate(m["roads"]):
        if r["k"] not in KINDS or r["w"] < 5.5 or (kinds and r["k"] not in kinds):
            continue
        pts = r["pts"]
        if not all(math.hypot(p[0], p[1]) < radius for p in pts):
            continue
        dirs = [(r["a"], r["b"], pts)] + ([] if r.get("oneway") else [(r["b"], r["a"], pts[::-1])])
        if r.get("oneway"):
            off = 0.0 if r.get("lanes", 1) <= 1 else r["w"] / 2 - 1.8
        else:
            off = min(r["w"] / 4, 3.2)
        for a, b, P in dirs:
            # offset to the right of travel
            Q = []
            for i, p in enumerate(P):
                p0, p1 = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                L = math.hypot(dx, dy) or 1.0
                rx, ry = -dy / L, dx / L
                Q.append([p[0] + rx * off, p[1] + ry * off, p[2] if len(p) > 2 else 0.0])
            # trim both ends back from the junction so turning cars use a connector across it
            def cut(Q):
                d, i = 0.0, 0
                while i < len(Q) - 1:
                    seg = math.hypot(Q[i + 1][0] - Q[i][0], Q[i + 1][1] - Q[i][1])
                    if d + seg >= trim:
                        u = (trim - d) / seg
                        q = [Q[i][j] + (Q[i + 1][j] - Q[i][j]) * u for j in range(3)]
                        return [q] + Q[i + 1:]
                    d += seg
                    i += 1
                return Q[-1:]
            total = sum(math.hypot(Q[i + 1][0] - Q[i][0], Q[i + 1][1] - Q[i][1]) for i in range(len(Q) - 1))
            if total < 3 * trim:
                continue
            Q = cut(Q)
            Q = cut(Q[::-1])[::-1]
            Q = rdp(Q, simplify) if simplify else Q
            # resample long segments so the cars turn smoothly along curves (max 8 m)
            R = [Q[0]]
            for q in Q[1:]:
                p = R[-1]
                seg = math.hypot(q[0] - p[0], q[1] - p[1])
                n = max(1, int(seg / step))
                for k in range(1, n + 1):
                    R.append([p[j] + (q[j] - p[j]) * k / n for j in range(3)])
            # map y is north, Unreal Y is south (like the tiles and props): flip. (Before 11 Dec 2026 the lanes were
            # mirrored: only 36 % of lane points lay on asphalt, flipped 100 %.) The offset above is to the left of
            # travel in the y-north frame, so traffic keeps left, as in India.
            out.append((a, b, [unreal.Vector(x * 100, -y * 100, z * 100 + 2) for x, y, z in R], KINDS[r["k"]], ri))
    # links: lanes leaving the end junction, no U-turn onto the same road unless it's a dead end
    starts = {}
    for i, l in enumerate(out):
        starts.setdefault(l[0], []).append(i)
    LP, LS, LC, LV, NS, NC, NL = [], [], [], [], [], [], []
    for i, (a, b, P, v, ri) in enumerate(out):
        LS.append(len(LP)); LC.append(len(P)); LP.extend(P); LV.append(v)
        nxt = [j for j in starts.get(b, []) if out[j][4] != ri] or [j for j in starts.get(b, []) if j != i]
        NS.append(len(NL)); NC.append(len(nxt)); NL.extend(nxt)
    # put every point on the real road surface (the road graph's heights don't match the built city exactly)
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    miss = 0
    for i, p in enumerate(LP):
        hit = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(p.x, p.y, p.z + 250), unreal.Vector(p.x, p.y, p.z - 1500),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        if hit is not None and hit.to_tuple()[0]:
            LP[i] = unreal.Vector(p.x, p.y, hit.to_tuple()[4].z + 2.0)
        else:
            miss += 1
    print("LANES", len(out), "POINTS", len(LP), "LINKS", len(NL), "deadends", NC.count(0), "no ground", miss)
    return LP, LS, LC, LV, NS, NC, NL


# ------------------------------------------------------------------ assets
def material(name, color, rough, metal, emis):
    path = DIR + "/M_" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_" + name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    MEL = unreal.MaterialEditingLibrary
    if name == "TC_Paint":
        c = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
        c.set_editor_property("parameter_name", "Color")
        c.set_editor_property("default_value", unreal.LinearColor(*color, 1))
        cc = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 300)
        cc.set_editor_property("r", 0.8)
        MEL.connect_material_property(cc, "", unreal.MaterialProperty.MP_CLEAR_COAT) if hasattr(unreal.MaterialProperty, "MP_CLEAR_COAT") else None
    else:
        c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 0)
        c.set_editor_property("constant", unreal.LinearColor(*color, 1))
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for val, prop, y in ((rough, unreal.MaterialProperty.MP_ROUGHNESS, 150), (metal, unreal.MaterialProperty.MP_METALLIC, 220)):
        k = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, y)
        k.set_editor_property("r", val)
        MEL.connect_material_property(k, "", prop)
    if emis:
        e = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 400)
        e.set_editor_property("constant", unreal.LinearColor(*emis, 1))
        MEL.connect_material_property(e, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_asset(path)
    return mat


def import_mesh():
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = FBX, DIR, "SM_TrafficCar"
    t.automated, t.replace_existing, t.save = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_materials, o.import_textures = True, False, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    sd = o.static_mesh_import_data
    sd.set_editor_property("combine_meshes", True)
    sd.set_editor_property("auto_generate_collision", False)
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    sm = unreal.load_asset(DIR + "/SM_TrafficCar")
    # materials by slot name
    for i, s in enumerate(sm.static_materials):
        n = str(s.material_slot_name)
        key = [k for k in MATS if n.startswith(k)]
        if key:
            sm.set_material(i, material(key[0], *MATS[key[0]]))
    # simple box collision + automatic LODs
    unreal.EditorStaticMeshLibrary.remove_collisions(sm)
    unreal.EditorStaticMeshLibrary.add_simple_collisions(sm, unreal.ScriptCollisionShapeType.BOX)
    opts = unreal.EditorScriptingMeshReductionOptions()
    opts.reduction_settings = [unreal.EditorScriptingMeshReductionSettings(1.0, 1.0), unreal.EditorScriptingMeshReductionSettings(0.4, 0.35),
                               unreal.EditorScriptingMeshReductionSettings(0.15, 0.15)]
    opts.auto_compute_lod_screen_size = False
    unreal.EditorStaticMeshLibrary.set_lods(sm, opts)
    EAL.save_loaded_asset(sm)
    b = sm.get_bounds()
    print("MESH", b.origin, b.box_extent, [str(s.material_slot_name) for s in sm.static_materials])
    return sm


def make_bp(name, parent=unreal.Actor):
    path = DIR + "/" + name
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.Blueprint, f)


def car_bp(sm):
    bp = make_bp("BP_TrafficCar")
    subs = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = subs.k2_gather_subobject_data_for_blueprint(bp)
    names = {unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)).get_name(): h for h in hs}
    if "Body_GEN_VARIABLE" not in names:
        p = unreal.AddNewSubobjectParams(parent_handle=hs[0], new_class=unreal.StaticMeshComponent, blueprint_context=bp)
        h, _ = subs.add_new_subobject(p)
        subs.rename_subobject(h, "Body")
        hs = subs.k2_gather_subobject_data_for_blueprint(bp)
        names = {unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)).get_name(): h for h in hs}
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(names["Body_GEN_VARIABLE"]))
    c.modify()
    c.set_editor_property("static_mesh", sm)
    c.set_collision_profile_name("BlockAllDynamic")
    c.set_editor_property("cast_shadow", True)
    c.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
    # moving cars must not touch the dynamic navmesh (every move rebuilt nav tiles: 8 fps) or fire overlaps
    c.set_editor_property("can_ever_affect_navigation", False)
    c.set_editor_property("generate_overlap_events", False)
    BT.compile_blueprint(bp)
    unreal.get_default_object(bp.generated_class()).set_editor_property("tags", ["TrafficCar"])
    _put(bp, "EventGraph", "traffic/car.dsl")
    return bp


def _graph(bp, name):
    gs = [g for g in BT.list_graphs(bp) if g.get_name() == name]
    return gs[0] if gs else None


def _put(bp, graph, dsl):
    g = _graph(bp, graph)
    for n, i in zip(BT.find_nodes(g, "", None, False), BT.get_node_infos(BT.find_nodes(g, "", None, False))):
        s = str(i.get_editor_property("node"))
        if "FunctionEntry" in s or "FunctionResult" in s:
            continue
        BT.delete_node(n)
    BT.write_graph_dsl(g, open(os.path.join(HERE, dsl)).read())
    BT.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return str(bp.get_editor_property("status"))


def traffic_bp(data):
    bp = make_bp("BP_Traffic")
    have = [str(v) for v in BT.list_variables(bp)]
    ARR = importlib.import_module("editor_toolset.toolsets.blueprint").ContainerType.ARRAY
    for n, t in (("LP", "Vector"), ("LS", "int"), ("LC", "int"), ("LV", "float"), ("NS", "int"), ("NC", "int"), ("NL", "int"),
                 ("CL", "int"), ("CP", "int"), ("CK", "int"), ("CS", "float"), ("CV", "float"), ("CB", "float")):
        if n not in have:
            BT.add_variable(bp, n, t, None, ARR)
    if "Cars" not in have:
        BT.add_object_variable(bp, "Cars", unreal.Actor.static_class(), None, ARR)
    for n, t in (("MaxCars", "int"), ("NextSpawn", "float"), ("TL", "int"), ("TK", "int"), ("TCL", "int"), ("TCK", "int"),
                 ("TCP", "int"), ("TLS", "int"), ("TS", "float"), ("TV", "float"), ("TCB", "float"), ("TSeg", "float"),
                 ("TV2", "float"), ("TS2", "float"), ("TA", "Vector"), ("TB", "Vector"), ("TDir", "Vector"),
                 ("TConn", "bool"), ("THit", "bool")):
        if n not in have:
            BT.add_variable(bp, n, t)
    for fn in ("DropCar", "WreckCar"):
        if _graph(bp, fn) is None:
            g = BT.add_function_graph(bp, fn)
            BT.add_function_param(g, "I", "int", True)
    BT.compile_blueprint(bp)
    cdo = unreal.get_default_object(bp.generated_class())
    LP, LS, LC, LV, NS, NC, NL = data
    for n, v in (("LP", LP), ("LS", LS), ("LC", LC), ("LV", LV), ("NS", NS), ("NC", NC), ("NL", NL), ("MaxCars", 14)):
        cdo.set_editor_property(n, v)
    print("DropCar", _put(bp, "DropCar", "traffic/DropCar.dsl"))
    print("WreckCar", _put(bp, "WreckCar", "traffic/WreckCar.dsl"))
    print("Tick", _put(bp, "EventGraph", "traffic/traffic.dsl"))
    EAL.save_loaded_asset(bp)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not [a for a in eas.get_all_level_actors() if a.get_class() == bp.generated_class()]:
        a = eas.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 3000))
        a.set_actor_label("Traffic")
    return bp


def run(step="all", radius=900.0):
    sm = import_mesh() if step in ("all", "mesh") else unreal.load_asset(DIR + "/SM_TrafficCar")
    if step in ("all", "car"):
        print("car", car_bp(sm))
    if step in ("all", "traffic"):
        traffic_bp(lanes(radius=radius))
