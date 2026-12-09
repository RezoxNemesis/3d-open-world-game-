"""Park the Lumen GTs (and the bike) properly: along the right-hand kerb of real streets near the start (OSM roads
from game_data/city.json), heading with the traffic, away from junctions, on asphalt.
import park_cars as p; p.park()"""
import json
import math
import os
import unreal

CITY = os.path.expanduser("~/Games/LumenNYC/game_data/city.json")


def _ground(w, x, y, ignore):
    h = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x, y, 4000), unreal.Vector(x, y, -1000),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore,
                                               unreal.DrawDebugTrace.NONE, True)
    if not h:
        return None, ""
    t = h.to_tuple()
    return t[4].z, (t[9].get_actor_label() if t[9] else "")


def spots(max_r=420.0, min_r=25.0, spacing=6.0, kinds=("primary", "secondary", "tertiary", "residential", "unclassified")):
    m = json.load(open(CITY))
    junc = [tuple(v) for v in m["junctions"].values() if math.hypot(*v) < max_r + 40]
    out = []
    for r in m["roads"]:
        if r["k"] not in kinds or r["lanes"] < 2 or r["w"] < 9:
            continue
        pts = r["pts"]
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1e-3:
                continue
            fx, fy = dx / L, dy / L
            rx, ry = -fy, fx                      # right of travel (UE: X east, Y south, yaw from X towards Y)
            s = 0.0
            while s < L:
                x, y = a[0] + fx * s, a[1] + fy * s
                d0 = math.hypot(x, y)
                if min_r < d0 < max_r and all(math.hypot(x - j[0], y - j[1]) > 18 for j in junc):
                    off = r["w"] / 2 - 1.25
                    out.append((x + rx * off, y + ry * off, math.degrees(math.atan2(fy, fx)), r["a"]))
                s += spacing
    return out


def park(n=6):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cars = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "BP_LumenGT_C"]
    bikes = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "BP_Motorbike_C"]
    ign = cars + bikes
    cand = sorted(spots(), key=lambda s: math.hypot(s[0], s[1]))
    used_roads, placed = {}, []
    for x, y, yaw, road in cand:
        if len(placed) >= n + len(bikes):
            break
        if used_roads.get(road, 0) >= 2 or any(math.hypot(x - p[0], y - p[1]) < 14 for p in placed):
            continue
        X, Y = x * 100, y * 100
        z0, what = _ground(w, X, Y, ign)
        if z0 is None or "Asphalt" not in what:
            continue
        # the whole footprint must be on the road (no kerb / pole under the car)
        ok = True
        f = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
        for dx, dy in ((240, 95), (240, -95), (-240, 95), (-240, -95)):
            px, py = X + f[0] * dx - f[1] * dy, Y + f[1] * dx + f[0] * dy
            z, wh = _ground(w, px, py, ign)
            if z is None or "Asphalt" not in wh or abs(z - z0) > 6:
                ok = False
                break
        if not ok:
            continue
        placed.append((x, y, yaw, z0))
        used_roads[road] = used_roads.get(road, 0) + 1
    res = []
    for a, (x, y, yaw, z0) in zip(cars + bikes, placed):
        bike = a in bikes
        a.set_actor_location_and_rotation(unreal.Vector(x * 100, y * 100, z0 + (15 if bike else 49)),
                                          unreal.Rotator(0, 0, yaw), False, True)
        res.append((a.get_actor_label(), round(x, 1), round(y, 1), round(yaw)))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return res
