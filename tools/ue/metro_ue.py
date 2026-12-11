"""Lumen Metro in Unreal (Act 2, mission 12 Kadam's File), from tools/blender/metro_build.py (~/Games/LumenCity/metro)
-> /Game/Lumen/Metro.
The line: Tower Avenue (map y 750) from Central Avenue (x 450) west to Rampart Road (x -1200), round a 25 m curve and
south down Rampart Road to Old Fort (y -600), over the road's middle. Rail top 15 m above the smoothed street (never
less than 13 m). Stations (80 m): Sky Central (x 0), Tower West (x -800), Old Fort (y -400).
  - viaduct: deck pieces every 15 m, pier caps and columns every 30 m (HISM actors, folder Metro)
  - stations: SM_Metro_Station + its name boards (T_MS_<name>, tools/tex/metro_art.py)
  - BP_MetroTrain: three SM_Metro_Coach components (tags Coach0..2, complex collision: walk inside) each with a
    ceiling light, Route (rail-top points every 5 m on the +Y track) and Stops on the CDO; graph metro/EventGraph.dsl
The world spots (route length, stations, a seat in the middle coach at the first stop) go to metro_spots.json.
import metro_ue; metro_ue.run()"""
import importlib
import json
import math
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SRC = os.path.expanduser("~/Games/LumenCity/metro")
DIR = "/Game/Lumen/Metro"
BP = DIR + "/BP_MetroTrain"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SPOTS = os.path.expanduser("~/Games/LumenCity/metro_spots.json")
FOLDER = "Metro"
STATIONS = [("SkyCentral", "x", 0.0), ("TowerWest", "x", -800.0), ("OldFort", "y", -400.0)]
SLOTS = {
    "MS_Steel": ("T_LH_Paint", (0.70, 0.71, 0.73), 1.0, 0.3, 0.9),
    "MS_Teal": ("T_LH_Paint", (0.02, 0.40, 0.42), 1.0, 0.4, 0.2),
    "MS_Orange": ("T_LH_Paint", (0.80, 0.35, 0.05), 1.0, 0.4, 0.2),
    "MS_Dark": ("T_LH_Paint", (0.05, 0.05, 0.06), 1.0, 0.6, 0.3),
    "MS_Floor": ("T_LH_Concrete", (0.25, 0.26, 0.28), 1.0, 0.7, 0.0),
    "MS_Seat": ("T_LH_Paint", (0.62, 0.64, 0.66), 1.0, 0.3, 0.9),
    "MS_Inner": ("T_LH_Plaster", (0.86, 0.87, 0.85), 1.0, 0.5, 0.0),
    "MS_Concrete": ("T_LH_Concrete", (0.55, 0.55, 0.53), 0.25, 0.92, 0.0),
    "MS_Ballast": ("T_LH_Concrete", (0.30, 0.29, 0.27), 1.0, 0.95, 0.0),
    "MS_Line": ("T_LH_Paint", (0.90, 0.72, 0.10), 1.0, 0.7, 0.0),
    "MS_Roof": ("T_LH_Paint", (0.78, 0.80, 0.82), 1.0, 0.4, 0.6),
}


# ------------------------------------------------------------------------------------------------ the route
def route_map(step=5.0):
    """the line's centre in map metres, a point every `step` m: Tower Avenue west, a 25 m curve, Rampart Road south"""
    R = 25.0
    pts = []
    x = 450.0
    while x > -1200.0 + R:
        pts.append((x, 750.0)); x -= step
    cx, cy = -1200.0 + R, 750.0 - R                    # curve centre
    arc = math.pi / 2 * R
    n = max(2, int(arc / step))
    for k in range(n):
        t = math.pi / 2 + (math.pi / 2) * k / n        # from north of the centre round to its west
        pts.append((cx + R * math.cos(t), cy + R * math.sin(t)))
    y = 750.0 - R
    while y > -600.0:
        pts.append((-1200.0, y)); y -= step
    # resample to an even step
    out = [pts[0]]
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if seg < 1e-6:
            continue
        pos = step - acc
        while pos <= seg:
            t = pos / seg
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            pos += step
        acc = seg - (pos - step)
    return out


def ground(world, x, y):
    """street height (cm) at map (x, y): the lowest of five traces (props and trees on the road don't count)"""
    best = None
    for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):
        X, Y = (x + dx) * 100.0, -(y + dy) * 100.0
        h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(X, Y, 30000), unreal.Vector(X, Y, -5000),
                                                   unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                   unreal.DrawDebugTrace.NONE, True)
        if h:
            z = h.to_tuple()[4].z
            best = z if best is None else min(best, z)
    return best if best is not None else 1000.0


def profile(world, pts):
    g = [ground(world, x, y) for x, y in pts]
    k = 12                                              # 60 m moving average
    out = []
    for i in range(len(g)):
        a, b = max(0, i - k), min(len(g), i + k + 1)
        avg = sum(g[a:b]) / (b - a)
        out.append(max(avg + 1500.0, g[i] + 1300.0))
    # one more pass so the rail has no kinks
    sm = []
    for i in range(len(out)):
        a, b = max(0, i - 4), min(len(out), i + 5)
        sm.append(max(sum(out[a:b]) / (b - a), g[i] + 1300.0))
    return g, sm


def ue(p, z):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, z)


# ------------------------------------------------------------------------------------------------ assets
def _import(name, collision):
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
    if collision:
        sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_loaded_asset(sm)
    return sm


def materials(meshes):
    import house_mats
    importlib.reload(house_mats)
    names = ["T_MS_" + s[0] for s in STATIONS]
    for n in names:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", n + ".png"))
        t.set_editor_property("destination_path", house_mats.MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])
    master = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    house_mats.assign(house_mats.instances(master, SLOTS), [m.get_path_name().split(".")[0] for m in meshes])
    return house_mats.instances(master, {"MS_Name_" + s[0]: ("T_MS_" + s[0], (1.0, 1.0, 1.0), 1.0, 0.6, 0.0) for s in STATIONS})


def blueprint(coach, route, stops):
    import boat_ue
    importlib.reload(boat_ue)
    if not EAL.does_asset_exist(BP):
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        AT.create_asset("BP_MetroTrain", DIR, unreal.Blueprint, f)
    bp = unreal.load_asset(BP)
    BT = importlib.import_module("editor_toolset.toolsets.blueprint").BlueprintTools
    have = [str(v) for v in BT.list_variables(bp)]
    ARR = importlib.import_module("editor_toolset.toolsets.blueprint").ContainerType.ARRAY
    for n, t in (("Route", "Vector"), ("Stops", "float")):
        if n not in have:
            BT.add_variable(bp, n, t, None, ARR)
    for n, t in (("Dist", "float"), ("Dir", "float"), ("Speed", "float"), ("Wait", "float"), ("Dwell", "float"),
                 ("Run", "bool"), ("Mid", "Vector"), ("Fwd", "Vector")):
        if n not in have:
            BT.add_variable(bp, n, t)
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    names = [unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)).get_name()
             for h in sds.k2_gather_subobject_data_for_blueprint(bp)]
    for k in range(3):
        if not any(n.startswith("Coach%d" % k) for n in names):
            c = boat_ue._add(bp, None, unreal.StaticMeshComponent, "Coach%d" % k)
            l = boat_ue._add(bp, "Coach%d" % k, unreal.PointLightComponent, "Light%d" % k)
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        nm = o.get_name()
        if isinstance(o, unreal.StaticMeshComponent) and nm.startswith("Coach"):
            o.set_editor_property("static_mesh", coach)
            o.set_mobility(unreal.ComponentMobility.MOVABLE)
            o.set_editor_property("component_tags", [unreal.Name(nm[:6])])
            o.set_editor_property("absolute_location", True)
            o.set_editor_property("absolute_rotation", True)
            o.set_collision_profile_name("BlockAll")
        if isinstance(o, unreal.PointLightComponent):
            o.set_editor_property("relative_location", unreal.Vector(0, 0, 330))
            o.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
            o.set_editor_property("intensity", 60.0)
            o.set_editor_property("attenuation_radius", 1400.0)
            o.set_editor_property("light_color", unreal.Color(255, 246, 230, 255))
            o.set_editor_property("cast_shadows", False)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("Route", route)
    cdo.set_editor_property("Stops", stops)
    for n, v in (("Dist", stops[0]), ("Dir", 1.0), ("Speed", 1600.0), ("Dwell", 15.0), ("Run", True)):
        cdo.set_editor_property(n, v)
    EAL.save_loaded_asset(bp)
    import install_dsl
    importlib.reload(install_dsl)
    st = install_dsl.put(BP, "EventGraph", "metro/EventGraph.dsl")
    return bp, str(st)


def _clear():
    for a in EAS.get_all_level_actors():
        if a.get_folder_path() == FOLDER or str(a.get_actor_label()).startswith("Metro_"):
            EAS.destroy_actor(a)


def run():
    import ue_props
    importlib.reload(ue_props)
    meshes = {n: _import(n, c) for n, c in (("SM_Metro_Coach", True), ("SM_Metro_Deck", True), ("SM_Metro_Cap", False),
                                            ("SM_Metro_Column", False), ("SM_Metro_Station", True))}
    names = materials(list(meshes.values()))
    world = unreal.EditorLevelLibrary.get_editor_world()
    _clear()
    pts = route_map(5.0)
    g, rail = profile(world, pts)
    n = len(pts)
    yaw = []
    for i in range(n):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        yaw.append(math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0])))     # UE yaw (UE Y = -map y)
    # viaduct: a deck every 15 m (3 points), cap + column every 30 m
    decks, caps, cols = [], [], []
    for i in range(0, n - 3, 3):
        p0, p1 = ue(pts[i], rail[i]), ue(pts[i + 3], rail[i + 3])
        d = p1 - p0
        y = math.degrees(math.atan2(d.y, d.x))
        pit = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
        decks.append(unreal.Transform(p0, unreal.Rotator(0, pit, y), unreal.Vector(1, 1, 1)))
    for i in range(0, n, 6):
        p = ue(pts[i], rail[i])
        caps.append(unreal.Transform(p, unreal.Rotator(0, 0, yaw[i]), unreal.Vector(1, 1, 1)))
        h = (rail[i] - 260.0 - g[i]) / 100.0
        if h > 0.5:
            cols.append(unreal.Transform(unreal.Vector(p.x, p.y, rail[i] - 260.0), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, h + 0.3)))
    ue_props.hism_actor("Metro_Deck", FOLDER, meshes["SM_Metro_Deck"], decks, cull=0.0)
    ue_props.hism_actor("Metro_Caps", FOLDER, meshes["SM_Metro_Cap"], caps, cull=40000.0)
    ue_props.hism_actor("Metro_Columns", FOLDER, meshes["SM_Metro_Column"], cols, cull=40000.0)
    # stations: centred on the point nearest their map coordinate
    stops, sinfo = [], {}
    for nm, axis, v in STATIONS:
        i = min(range(n), key=lambda k: abs((pts[k][0] if axis == "x" else pts[k][1]) - v) +
                (0 if (axis == "x" and abs(pts[k][1] - 750.0) < 1) or (axis == "y" and abs(pts[k][0] + 1200.0) < 1) else 1e6))
        ia, ib = max(0, i - 8), min(n - 1, i + 8)
        a = ue(pts[ia], rail[ia]); b = ue(pts[ib], rail[ib])
        fwd = (b - a); fwd.z = 0.0; fwd = fwd.normal()
        start = ue(pts[i], rail[i]) - fwd * 4000.0
        act = EAS.spawn_actor_from_object(meshes["SM_Metro_Station"], start, unreal.Rotator(0, 0, yaw[i]))
        act.set_actor_label("Metro_Station_" + nm); act.set_folder_path(FOLDER)
        sm = act.get_component_by_class(unreal.StaticMeshComponent)
        for k, sl in enumerate(meshes["SM_Metro_Station"].get_editor_property("static_materials")):
            if str(sl.get_editor_property("material_slot_name")) == "MS_Name":
                sm.set_material(k, names["MS_Name_" + nm])
        stops.append(i * 500.0)
        right = unreal.Vector(-fwd.y, fwd.x, 0.0)
        plat = ue(pts[i], rail[i]) + right * 600.0 + unreal.Vector(0, 0, 115.0)
        sinfo[nm] = {"dist": i * 500.0, "platform": (plat.x, plat.y, plat.z)}
    # the train's path: the +Y (right-hand) track, 2.2 m right of the centre line
    route = []
    for i in range(n):
        r = math.radians(yaw[i])
        p = ue(pts[i], rail[i])
        route.append(unreal.Vector(p.x - math.sin(r) * 220.0, p.y + math.cos(r) * 220.0, p.z))
    bp, st = blueprint(meshes["SM_Metro_Coach"], route, stops)
    tr = EAS.spawn_actor_from_class(bp.generated_class(), route[0])
    tr.set_actor_label("Metro_Train"); tr.set_folder_path(FOLDER)
    tag_metro()
    out = {"points": n, "length_m": (n - 1) * 5.0, "decks": len(decks), "columns": len(cols), "stations": sinfo,
           "graph": st, "rail_min": min(r - gg for r, gg in zip(rail, g)) / 100.0}
    # a spot in the middle coach when the train stands at Sky Central (the first stop): its floor, 3 m back
    i0 = int(stops[0] / 500.0)
    out["coach_mid"] = tuple((route[i0] + unreal.Vector(0, 0, 120.0)).to_tuple())
    json.dump(out, open(SPOTS, "w"), indent=1)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out


def tag_metro():
    """every metro actor carries the NoPeds tag: BP_StreetLife never puts pedestrians on the viaduct or in a coach"""
    n = 0
    for a in EAS.get_all_level_actors():
        if str(a.get_actor_label()).startswith("Metro_"):
            a.tags = [unreal.Name("NoPeds")]
            n += 1
    return n


def spots():
    return json.load(open(SPOTS)) if os.path.exists(SPOTS) else None
