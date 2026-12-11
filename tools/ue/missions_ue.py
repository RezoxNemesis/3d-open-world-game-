"""Lumen City story missions in Unreal. import missions_ue as m; m.run()
Builds /Game/Lumen/BP_Mission (graphs tools/ue/mission/EventGraph.dsl + NextStep.dsl), fills its class defaults from
ACT1 below (line ids resolved through Content/Lumen/Dialogue/dialogue_ids.json) and places one 'Missions' actor.
Coordinates are Unreal cm (map metres x, y -> X = x*100, Y = -y*100)."""
import importlib
import json
import os
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
BTm = importlib.import_module("editor_toolset.toolsets.blueprint")
BT = BTm.BlueprintTools
ARR = BTm.ContainerType.ARRAY
PATH = "/Game/Lumen/BP_Mission"
SAY, GOTO, RIDE, MOUNT, FIGHT, WAIT, RESCUE, ESCAPE, TIME, RAIN, GUIDE, SNEAK, FIRE, CHECK, VEHICLE, CLIMB, TRAIN, WARP, PARTY, CHASE, SEA, DIVE = range(22)

LAB = (122300.0, 37100.0, 1215.0)          # PlayerStart, inside the lab-home
QUAY_SALIM = (120400.0, 34600.0, 1130.0)   # on the quay by the boats
BIKE = (116650.0, 36600.0, 1150.0)
JETTY = (128800.0, 40000.0, 80.0)            # the floating jetty (deck z 70) where the fishing boats are moored
STALL = (1580.0, 13840.0, 1091.0)          # Gully Bazaar, corner of the junction at map (6.8, -147.4)
JUNCTION = (682.0, 14739.0, 1091.0)
BALCONY = None                             # found by find_wall() at install time (a bazaar facade near the stall, 7 m up)

ACT1 = [
    {"name": "MORNING TIDE", "start": LAB, "steps": [
        (SAY, "m01_morning_tide_01", "m01_morning_tide_05", None, 0, ""),
        (GOTO, 0, 0, QUAY_SALIM, 700, "Walk down to the quay"),
        (SAY, "m01_morning_tide_06", "m01_morning_tide_11", None, 0, ""),
        (MOUNT, 0, 0, BIKE, 0, "Get on your bike"),
        (SAY, "m01_morning_tide_12", "m01_morning_tide_13", None, 0, ""),
        (RIDE, 0, 0, STALL, 1500, "Ride to Aai's stall in Gully Bazaar"),
        (SAY, "m01_morning_tide_14", "m01_morning_tide_17", None, 0, ""),
    ]},
    {"name": "THE STALL", "start": STALL, "steps": [
        (SAY, "m02_the_stall_01", "m02_the_stall_07", None, 0, ""),
        (FIGHT, 3, 0, JUNCTION, 0, "Beat the Syndicate men"),
        (SAY, "m02_the_stall_13", "m02_the_stall_16", None, 0, ""),
    ]},
    {"name": "BALCONY", "start": JUNCTION, "steps": [
        (RAIN, 100, 0, None, 0, ""),
        (SAY, "m03_balcony_01", "m03_balcony_08", None, 0, ""),
        (RESCUE, 40, 0, "BALCONY", 0, "Pull the girl off the balcony with your web (hold E on her)"),
        (SAY, "m03_balcony_09", "m03_balcony_12", None, 0, ""),
    ]},
    {"name": "VIRAL", "start": JUNCTION, "steps": [
        (SAY, "m04_viral_01", "m04_viral_03", None, 0, ""),
        (ESCAPE, 2, 0, None, 0, "Lose the police - swing over the rooftops (hold E)"),
        (SAY, "m04_viral_04", "m04_viral_08", None, 0, ""),
    ]},
    {"name": "BABLU'S SHORTCUTS", "start": JUNCTION, "steps": [
        (SAY, "m05_bablus_shortcuts_01", "m05_bablus_shortcuts_03", None, 0, ""),
        (GUIDE, 0, 0, "ROOF0", 500, "Follow Bablu over the roofs"),
        (GUIDE, 0, 0, "ROOF1", 500, "Follow Bablu over the roofs"),
        (SAY, "m05_bablus_shortcuts_04", "m05_bablus_shortcuts_06", None, 0, ""),
        (GUIDE, 0, 0, "ROOF2", 500, "Follow Bablu over the roofs"),
        (GUIDE, 0, 0, "ROOF3", 500, "Follow Bablu over the roofs"),
        (GUIDE, 0, 0, "ROOF4", 500, "Reach Bablu's water-tank room"),
        (SAY, "m05_bablus_shortcuts_07", "m05_bablus_shortcuts_10", None, 0, ""),
    ]},
    {"name": "NIGHT SHIFT", "start": QUAY_SALIM, "steps": [
        (TIME, 23, 0, None, 0, ""),
        (FIRE, 1, 0, JETTY, 0, ""),
        (SAY, "m06_night_shift_01", "m06_night_shift_03", None, 0, ""),
        (GOTO, 0, 0, JETTY, 600, "Get to the boats on the jetty"),
        (SAY, "m06_night_shift_04", "m06_night_shift_06", None, 0, ""),
        (FIGHT, 4, 0, JETTY, 0, "Stop Tide's men before they burn the boats"),
        (FIRE, 0, 0, JETTY, 0, ""),
        (SAY, "m06_night_shift_07", "m06_night_shift_09", None, 0, ""),
    ]},
    {"name": "PAPER TRAIL", "start": QUAY_SALIM, "steps": [
        (TIME, 2, 0, None, 0, ""),
        (GOTO, 0, 0, "FORT", 600, "Get to the land registry in Old Fort"),
        (SAY, "m07_paper_trail_01", "m07_paper_trail_02", None, 0, ""),
        (SNEAK, "m07_paper_trail_03", "m07_paper_trail_05", "FILE", 160,
         "Find the eviction files in the third-floor records room - stay out of the guards' sight"),
        (SAY, "m07_paper_trail_06", "m07_paper_trail_10", None, 0, ""),
        (ESCAPE, 0, 0, None, 0, "Get away from the registry"),
    ]},
]



# ------------------------------------------------------------------------------------------- Act 2 (missions 8-16)
import math as _m


def _coast_x(y):
    """tools/city/citygen.py coast_x: the sea starts east of this map x (m)"""
    if y < -760:
        return 1400.0
    if y < -700:
        return 1209.0 + (1400.0 - 1209.0) * (-700 - y) / 60.0
    if y < -200:
        return 1209.0
    t = min(1.0, (y + 200) / 2200.0)
    return 1209.0 - 140.0 * _m.sin(_m.pi * t)


def _drive(y):
    """a point on Neel Marine Drive (the road runs 45 m inside the coast), map y in m -> world cm (z found later)"""
    return ("DRIVE", (_coast_x(y) - 45.0) * 100.0, -y * 100.0)


MD_START = _drive(-130.0)
RACE = [300.0, 750.0, 1200.0, 1650.0, 1880.0, 1400.0, 900.0, 400.0, -100.0]
RACE_SAY = {1: "m08_zoya_05", 3: "m08_zoya_06", 4: "m08_zoya_08", 6: "m08_zoya_07"}
KOLI_ROAD = (116900.0, 36300.0, 1150.0)       # the road into Koliwada, by the bike spot
AAI_SPOT = (122300.0, 37100.0, 1215.0)        # inside the burning lab (= LAB)
CHAWL_UP = (121500.0, 38300.0, 1450.0)        # the chawl's upper gallery
FIRES16 = [(122300.0, 36700.0, 1215.0), (122650.0, 37350.0, 1215.0), (121500.0, 38200.0, 1450.0)]

GATE9 = ("DRIVE", 134000.0, 130000.0)       # Bandar Port Road at gate nine (map 1340, -1300)
GATE9_FOOT = ("DRIVE", 132600.0, 131500.0)  # by the container stacks, across from the gate
SHED9 = ("DRIVE", 116000.0, 30000.0)        # the old shed off the port road's north bend (map 1160, -300)
ACT2 = [
    {"name": "ZOYA", "start": MD_START, "steps": [
        (TIME, 0, 0, None, 0, ""),
        (SAY, "m08_zoya_01", "m08_zoya_04", None, 0, ""),
        (VEHICLE, 0, 0, MD_START, 0, ""),
        (MOUNT, 0, 0, MD_START, 0, "Get on the bike"),
    ] + [(CHECK, 200 if k == 0 else 0, RACE_SAY.get(k, -1), _drive(y), 1200,
          "Race Zoya to the lighthouse and back" if k < 5 else "Back to the start before Zoya")
         for k, y in enumerate(RACE)] + [
        (SAY, "m08_zoya_09", "m08_zoya_11", None, 0, ""),
    ]},
    {"name": "BORROWED WHEELS", "start": GATE9_FOOT, "steps": [
        (TIME, 4, 0, None, 0, ""),
        (SAY, "m09_borrowed_wheels_01", "m09_borrowed_wheels_03", None, 0, ""),
        (VEHICLE, 3, -90, GATE9, 0, ""),
        (MOUNT, 0, 0, GATE9, 0, "Get in the Syndicate truck"),
        (SAY, "m09_borrowed_wheels_04", "m09_borrowed_wheels_06", None, 0, ""),
        (ESCAPE, 3, 0, None, 0, "Lose the police in the truck"),
        (RIDE, 0, 0, SHED9, 1500, "Take the truck to the old shed"),
        (SAY, "m09_borrowed_wheels_07", "m09_borrowed_wheels_09", None, 0, ""),
    ]},
    {"name": "CONTAINER 47", "start": GATE9_FOOT, "steps": [
        (TIME, 1, 0, None, 0, ""),
        (SAY, "m10_container_47_01", "m10_container_47_03", None, 0, ""),
        (GOTO, 0, 0, "PORT_GATE", 800, "Get into the container terminal"),
        (SNEAK, "m10_container_47_04", "m10_container_47_06", "C47", 250,
         "Find Container 47 - Tide's men are armed tonight, stay out of their sight"),
        (SAY, "m10_container_47_07", "m10_container_47_09", None, 0, ""),
        (FIGHT, 5, 0, "C47", 0, "Tide's men are closing in - fight your way out"),
        (ESCAPE, 2, 0, None, 0, "Get out of the port"),
    ]},
    {"name": "CRANE GHOSTS", "start": "CRANE6_FOOT", "steps": [
        (TIME, 22, 0, None, 0, ""),
        (RAIN, 100, 0, None, 0, ""),
        (SAY, "m11_crane_ghosts_01", "m11_crane_ghosts_04", None, 0, ""),
        (CLIMB, "m11_crane_ghosts_05", "m11_crane_ghosts_06", "CRANE6_BEAM", 600,
         "Climb crane six - web up to the boom"),
        (CLIMB, -1, -1, "CRANE6_TOP", 350, "Up the A-frame to the top joint - hold on in the gusts"),
        (SAY, "m11_crane_ghosts_07", "m11_crane_ghosts_09", None, 0, ""),
    ]},
    {"name": "KADAM'S FILE", "start": "SKY_STATION_STREET", "steps": [
        (TIME, 23, 0, None, 0, ""),
        (TRAIN, 1, 0, "COACH_MID", 0, "Ride the last metro with Inspector Kadam"),
        (SAY, "m12_kadams_file_01", "m12_kadams_file_05", None, 0, ""),
        (TRAIN, 2, 0, None, 0, "Ride to the next station"),
        (SAY, "m12_kadams_file_06", "m12_kadams_file_08", None, 0, ""),
        (FIGHT, 4, 0, None, 0, "Protect Kadam from the hit team"),
        (TRAIN, 3, 0, None, 0, ""),
        (SAY, "m12_kadams_file_09", "m12_kadams_file_10", None, 0, ""),
        (TRAIN, 4, 0, None, 0, ""),
    ]},
    {"name": "GALA REHEARSAL", "start": "VARUNA_ENTRANCE", "steps": [
        (TIME, 20, 0, None, 0, ""),
        (SAY, "m13_gala_rehearsal_01", "m13_gala_rehearsal_03", None, 0, ""),
        (WARP, 0, 0, "VARUNA_LIFT", 0, "Take the service lift up to the sky lounge"),
        (PARTY, 30, 16, "VARUNA_KHANNA", 0, ""),
        (SAY, "m13_gala_rehearsal_04", "m13_gala_rehearsal_04", None, 0, ""),
        (GOTO, 0, 0, "VARUNA_KHANNA", 220, "Bring Khanna a glass of water"),
        (SAY, "m13_gala_rehearsal_05", "m13_gala_rehearsal_07", None, 0, ""),
        (SNEAK, -1, -1, "VARUNA_SERVER", 200,
         "Slip out and up to the server room on the roof - Varuna security is watching"),
        (SAY, "m13_gala_rehearsal_08", "m13_gala_rehearsal_09", None, 0, ""),
    ]},
    {"name": "KABIR", "start": "KABIR_BIKE", "steps": [
        (TIME, 22, 0, None, 0, ""),
        (PARTY, 31, 0, "KABIR_DEAL", 0, ""),
        (SAY, "m14_kabir_01", "m14_kabir_04", None, 0, ""),
        (VEHICLE, 0, -90, "KABIR_BIKE", 0, ""),
        (MOUNT, 0, 0, "KABIR_BIKE", 0, "Get on the bike - Kabir is running"),
        (CHASE, "m14_kabir_05", "m14_kabir_06", "KABIR_END", 0, "Catch Kabir before he reaches the slipway"),
        (SAY, "m14_kabir_07", "m14_kabir_10", None, 0, ""),
    ]},
    {"name": "SEA ROUTE", "start": "SEA_JETTY", "steps": [
        (TIME, 6, 0, None, 0, ""),
        (PARTY, 16, 0, "SEA_JETTY", 0, ""),
        (SAY, "m15_sea_route_01", "m15_sea_route_03", None, 0, ""),
        (VEHICLE, 2, -90, "SEA_BOAT", 0, ""),
        (MOUNT, 0, 0, "SEA_BOAT", 0, "Take the wheel of Salim's boat"),
        (SEA, "m15_sea_route_04", "m15_sea_route_05", "SEA_DROP", 0, "Follow the speedboats out past the lighthouse"),
        (SAY, "m15_sea_route_06", "m15_sea_route_06", None, 0, ""),
        (DIVE, 0, 0, "SEA_CRATE", 0, "Jump in and dive for the crate - twelve metres down"),
        (SAY, "m15_sea_route_07", "m15_sea_route_08", None, 0, ""),
    ]},
    {"name": "FIRE IN THE SHED", "start": KOLI_ROAD, "steps": [
        (TIME, 23, 0, None, 0, ""),
        (FIRE, 1, 0, AAI_SPOT, 0, ""),
        (SAY, "m16_fire_in_the_shed_01", "m16_fire_in_the_shed_02", None, 0, ""),
        (GOTO, 0, 0, AAI_SPOT, 600, "Get to the burning lab"),
        (SAY, "m16_fire_in_the_shed_03", "m16_fire_in_the_shed_03", None, 0, ""),
        (GUIDE, 19, 0, AAI_SPOT, 200, "Find Aai in the smoke"),
        (SAY, "m16_fire_in_the_shed_04", "m16_fire_in_the_shed_06", None, 0, ""),
        (GOTO, 0, 0, CHAWL_UP, 250, "Get the girl out of the chawl's upper room"),
        (FIRE, 0, 0, AAI_SPOT, 0, ""),
        (TIME, 6, 0, None, 0, ""),
        (SAY, "m16_fire_in_the_shed_07", "m16_fire_in_the_shed_10", None, 0, ""),
    ]},
]


def find_wall(origin, up=700.0, reach=2500.0):
    """the nearest facade around origin (cm) at origin.z+up: (hit point, outward normal) by horizontal traces"""
    import math
    world = unreal.EditorLevelLibrary.get_editor_world()
    best = None
    for k in range(16):
        a = math.radians(k * 22.5)
        st = unreal.Vector(origin[0], origin[1], origin[2] + up)
        en = unreal.Vector(origin[0] + math.cos(a) * reach, origin[1] + math.sin(a) * reach, origin[2] + up)
        h = unreal.SystemLibrary.line_trace_single(world, st, en, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                   unreal.DrawDebugTrace.NONE, True)
        if h is None:
            continue
        t = h.to_tuple()
        if not t[0]:
            continue
        d = t[3]
        if best is None or d < best[0]:
            best = (d, t[4], t[7])        # distance, location, impact normal
    if best is None:
        return None
    return (best[1].x, best[1].y, best[1].z), (best[2].x, best[2].y, best[2].z)


def _down(x, y, top):
    world = unreal.EditorLevelLibrary.get_editor_world()
    h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, top), unreal.Vector(x, y, -2000.0),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    t = h.to_tuple() if h is not None else (False,)
    return (t[4].z, t[7].z) if t[0] else None          # hit height, normal z


def find_roof(x, y, top=12000.0, flat_roof=False):
    """the first surface straight below (x, y) from top (cm). flat_roof: search outward (4 m rings) for a flat
    surface (normal z > 0.9) at least 6 m above the street, so a rooftop point never lands on a wall or a ledge"""
    if not flat_roof:
        d = _down(x, y, top)
        return (x, y, d[0] + 20.0) if d else (x, y, 1100.0)
    import math
    ground = _down(x, y, 1500.0)
    g = ground[0] if ground else 1100.0
    for ring in range(0, 8):
        for k in range(max(1, ring * 6)):
            a = 2.0 * math.pi * k / max(1, ring * 6)
            px, py = x + 400.0 * ring * math.cos(a), y + 400.0 * ring * math.sin(a)
            d = _down(px, py, top)
            if d and d[1] > 0.9 and d[0] > g + 600.0:
                # also flat 1 m around, so the hero does not stand on a parapet edge
                ok = True
                for ox, oy in ((100, 0), (-100, 0), (0, 100), (0, -100)):
                    e = _down(px + ox, py + oy, top)
                    if not e or abs(e[0] - d[0]) > 40.0:
                        ok = False; break
                if ok:
                    return (px, py, d[0] + 20.0)
    unreal.log_warning("find_roof: no flat roof near %.0f %.0f" % (x, y))
    d = _down(x, y, top)
    return (x, y, d[0] + 20.0) if d else (x, y, 1100.0)


def balcony():
    """a 2.4 x 1.4 m concrete slab with a railing on the wall found near the stall; returns the girl's spot (cm)"""
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():                 # the old slab first: the traces would hit its railing
        if a.get_actor_label().startswith("M3_Balcony"):
            eas.destroy_actor(a)
    found = find_wall(JUNCTION)
    if found is None:
        return None
    (hx, hy, hz), (nx, ny, nz) = found
    import math
    yaw = math.degrees(math.atan2(ny, nx))
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    parts = [("M3_Balcony_Slab", 70.0, 0.0, -10.0, (1.4, 2.4, 0.2)),
             ("M3_Balcony_RailF", 135.0, 0.0, 45.0, (0.06, 2.4, 0.9)),
             ("M3_Balcony_RailL", 70.0, -117.0, 45.0, (1.4, 0.06, 0.9)),
             ("M3_Balcony_RailR", 70.0, 117.0, 45.0, (1.4, 0.06, 0.9))]
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for lab, out, side, dz, sc in parts:
        x = hx + ca * out - sa * side
        y = hy + sa * out + ca * side
        a = eas.spawn_actor_from_object(cube, unreal.Vector(x, y, hz + dz), unreal.Rotator(0, 0, yaw))
        a.set_actor_label(lab); a.set_folder_path("Missions")
        a.set_actor_scale3d(unreal.Vector(*sc))
    return (hx + ca * 70.0, hy + sa * 70.0, hz)


def blueprint():
    if EAL.does_asset_exist(PATH):
        bp = unreal.load_asset(PATH)
    else:
        f = unreal.BlueprintFactory(); f.set_editor_property("parent_class", unreal.Actor)
        bp = AT.create_asset("BP_Mission", "/Game/Lumen", unreal.Blueprint, f)
    have = [str(v) for v in BT.list_variables(bp)]
    for n, t in (("MStart", "int"), ("MName", "string"), ("MLoc", "Vector"), ("SType", "int"), ("SA", "int"), ("SB", "int"),
                 ("SLoc", "Vector"), ("SRad", "float"), ("SText", "string"), ("GLoc", "Vector"), ("GYaw", "float"),
                 ("PartyLoc", "Vector")):
        if n not in have:
            BT.add_variable(bp, n, t, None, ARR)
    for n, t in (("Active", "int"), ("Step", "int"), ("StepT", "float"), ("SayI", "int"), ("Passed", "int"), ("Alive", "int"),
                 ("SpawnedFight", "bool"), ("Banner", "string"), ("BannerUntil", "float"), ("GuideOn", "bool"),
                 ("Alerted", "bool"), ("Heard", "bool"), ("HeardT", "float"), ("EnemyRole", "int"), ("RaceEnd", "float"),
                 ("GustT", "float"), ("GustN", "int"), ("CNow", "float"), ("CPLoc", "Vector")):
        if n not in have:
            BT.add_variable(bp, n, t)
    for n in ("Rescue", "Guide"):
        if n not in have:
            BT.add_object_variable(bp, n, unreal.load_asset("/Game/Lumen/BP_Civilian").generated_class())
    if "Guards" not in have:
        BT.add_object_variable(bp, "Guards", unreal.load_asset("/Game/Lumen/BP_Civilian").generated_class(), None, ARR)
    if "CPawn" not in have:
        BT.add_object_variable(bp, "CPawn", unreal.Pawn.static_class())
    if "CDlg" not in have:
        BT.add_object_variable(bp, "CDlg", unreal.load_asset("/Game/Lumen/Dialogue/BP_Dialogue").generated_class())
    for f in ["NextStep"] + STEP_GROUPS:
        if not [x for x in BT.list_graphs(bp) if x.get_name() == f]:
            BT.add_function_graph(bp, f)
    BT.compile_blueprint(bp)
    return bp


def fill(bp, missions=None):
    missions = missions if missions is not None else ACT1 + ACT2
    ids = json.load(open(os.path.join(unreal.Paths.project_content_dir(), "Lumen", "Dialogue", "dialogue_ids.json")))["lines"]
    V = lambda p: unreal.Vector(*p) if p else unreal.Vector(0, 0, 0)
    MS, MN, ML, ST, SA, SB, SL, SR, SX = [], [], [], [], [], [], [], [], []
    spots = {"BALCONY": balcony()}
    # Bablu's rooftop route: east from the junction over the bazaar roofs, 25 m apart, ending at his water-tank room
    for k in range(5):
        spots["ROOF%d" % k] = find_roof(JUNCTION[0] + 2500.0 * (k + 1), JUNCTION[1] - 800.0 * k, flat_roof=True)
    import registry_ue                                 # the Old Fort land registry (placed by registry_ue.run())
    reg = registry_ue.spots()
    spots["FORT"] = tuple(reg["FORT"]) if reg else find_roof(-165000.0, 35000.0, top=4000.0)
    spots["FILE"] = tuple(reg["FILE"]) if reg else spots["FORT"]
    GL = [unreal.Vector(*g[:3]) for g in reg["GUARDS"]] if reg else []
    GY = [float(g[3]) for g in reg["GUARDS"]] if reg else []
    import port_ue                                     # Bandar Port terminal (placed by port_ue.run())
    port = port_ue.spots()
    if port:
        spots["C47"] = tuple(port["c47_door"])
        spots["PORT_GATE"] = tuple(port["gate"])
        spots["CRANE6_FOOT"] = tuple(port["crane6_foot"])
    PL = []
    import varuna_ue                                   # Varuna Tower sky lounge (placed by varuna_ue.run())
    va = varuna_ue.spots()
    if va:
        for k in ("entrance", "lift", "khanna", "server"):
            spots["VARUNA_" + k.upper()] = tuple(va[k])
        PL = [unreal.Vector(*g) for g in va["guests"]]
        GL += [unreal.Vector(*g[:3]) for g in va["guards"]]
        GY += [float(g[3]) for g in va["guards"]]
    import speedboat_ue                                # Mission 15's speedboats (placed by speedboat_ue.run())
    sb = speedboat_ue.spots()
    if sb:
        for k in ("drop", "crate", "boat", "jetty"):
            spots["SEA_" + k.upper()] = tuple(sb[k])
    import chaser_ue                                   # Kabir's bike (placed by chaser_ue.run())
    ch = chaser_ue.spots()
    if ch:
        for k in ("deal", "bike", "end"):
            spots["KABIR_" + k.upper()] = tuple(ch[k])
    import metro_ue                                    # Lumen Metro (placed by metro_ue.run())
    metro = metro_ue.spots()
    if metro:
        spots["COACH_MID"] = tuple(metro["coach_mid"])
        p = metro["stations"]["SkyCentral"]["platform"]
        spots["SKY_STATION_STREET"] = find_roof(p[0], p[1] + 1400.0, top=1800.0)
        spots["CRANE6_BEAM"] = tuple(port["crane6_beam"])
        spots["CRANE6_TOP"] = tuple(port["crane6_top"])
        GL += [unreal.Vector(*g[:3]) for g in port["guards"]]
        GY += [float(g[3]) for g in port["guards"]]
    for m in missions:
        st0 = m["start"]
        if isinstance(st0, str):
            st0 = spots[st0]
        if isinstance(st0, tuple) and st0 and st0[0] == "DRIVE":
            st0 = find_roof(st0[1], st0[2], top=6000.0)
        MS.append(len(ST)); MN.append(m["name"]); ML.append(V(st0))
        for (ty, a, b, loc, rad, text) in m["steps"]:
            ST.append(ty)
            SA.append(ids[a] if isinstance(a, str) else int(a))
            SB.append(ids[b] if isinstance(b, str) else int(b))
            if isinstance(loc, tuple) and loc and loc[0] == "DRIVE":
                loc = find_roof(loc[1], loc[2], top=6000.0)
            SL.append(V(spots.get(loc) if isinstance(loc, str) else loc)); SR.append(float(rad)); SX.append(text)
    cdo = unreal.get_default_object(bp.generated_class())
    for n, v in (("MStart", MS), ("MName", MN), ("MLoc", ML), ("SType", ST), ("SA", SA), ("SB", SB), ("SLoc", SL),
                 ("SRad", SR), ("SText", SX), ("GLoc", GL), ("GYaw", GY), ("PartyLoc", PL), ("Active", -1), ("SayI", -1), ("Passed", 0)):
        cdo.set_editor_property(n, v)
    EAL.save_loaded_asset(bp)
    return {"missions": len(MS), "steps": len(ST), "balcony": spots["BALCONY"], "say_ranges": [(a, b) for t, a, b in zip(ST, SA, SB) if t == SAY]}


# the step handlers live in function graphs (mission/StepsA..D.dsl): one huge EventGraph took the editor past
# 19 GB while compiling (Dec 2026), small graphs compile in a fraction of that
STEP_GROUPS = ["StepsA", "StepsB", "StepsC", "StepsD"]


def graphs():
    import install_dsl
    return [str(install_dsl.put(PATH, g, f"mission/{g}.dsl", fresh=True)) for g in ["NextStep"] + STEP_GROUPS + ["EventGraph"]]


PROPS = [  # (label, mesh, location cm, yaw) - Aai's fish stall on the bazaar corner
    ("M_AaiStall_Cart", "/Game/Lumen/India/SM_IN_Handcart1", (1580.0, 13840.0, 1091.0), 45.0),
    ("M_AaiStall_Chai", "/Game/Lumen/India/SM_IN_Chai", (2150.0, 13250.0, 1091.0), 135.0),
]


def place(bp):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    labels = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    for lab, mesh, loc, yaw in PROPS:
        if lab in labels:
            eas.destroy_actor(labels[lab])
        sm = unreal.load_asset(mesh)
        if sm is None:
            continue
        a = eas.spawn_actor_from_object(sm, unreal.Vector(*loc), unreal.Rotator(0, 0, yaw))
        a.set_actor_label(lab); a.set_folder_path("Missions")
    # Night Shift fires: on the three boats nearest the jetty point (off until the mission lights them)
    fire = unreal.load_asset("/Game/Lumen/FX/BP_Fire")
    if fire:
        for a in eas.get_all_level_actors():
            if a.get_actor_label().startswith("M6_Fire"):
                eas.destroy_actor(a)
        jet = unreal.Vector(*JETTY)
        boats = sorted([a for a in eas.get_all_level_actors() if a.get_class().get_name().startswith("BP_Boat")],
                       key=lambda b: (b.get_actor_location() - jet).length())
        spots = [b.get_actor_location() + unreal.Vector(0, 0, 90) for b in boats[:3] if (b.get_actor_location() - jet).length() < 2500]
        for k, p in enumerate(spots):
            a = eas.spawn_actor_from_class(fire.generated_class(), p, unreal.Rotator(0, 0, 37.0 * k))
            a.set_actor_label("M6_Fire%d" % k); a.set_folder_path("Missions")
        for a in eas.get_all_level_actors():
            if a.get_actor_label().startswith("M16_Fire"):
                eas.destroy_actor(a)
        for k, p in enumerate(FIRES16):
            a = eas.spawn_actor_from_class(fire.generated_class(), unreal.Vector(*p), unreal.Rotator(0, 0, 50.0 * k))
            a.set_actor_label("M16_Fire%d" % k); a.set_folder_path("Missions")
    if not [a for a in eas.get_all_level_actors() if a.get_class() == bp.generated_class()]:
        a = eas.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 5000))
        a.set_actor_label("Missions")
    unreal.EditorLevelLibrary.save_current_level()


def run():
    bp = blueprint()
    out = fill(bp)
    out["graphs"] = graphs()
    place(bp)
    return out
