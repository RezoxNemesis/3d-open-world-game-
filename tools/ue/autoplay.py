"""5-minute scripted play test inside a running PIE session.
Run from the editor's Python after Play starts:  import autoplay; autoplay.start()
Logs one line per second to /tmp/autoplay.log, screenshots via HighResShot."""
import math, subprocess, time
import unreal

LOG = "/tmp/autoplay.log"
DUR = 305.0
S = {}


def log(msg):
    with open(LOG, "a") as f:
        f.write(msg + "\n")


def world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def pc():
    return unreal.GameplayStatics.get_player_controller(world(), 0)


def find(label=None, cls=None):
    out = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(world(), unreal.Actor):
        if label and a.get_actor_label() == label:
            return a
        if cls and cls in a.get_class().get_name():
            out.append(a)
    return out if cls else None


def call(a, name, *args):
    try:
        a.call_method(name, args)
        return True
    except Exception as e:
        log("  call %s failed: %s" % (name, str(e)[:120]))
        return False


def vram():
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return "?"


def shot(tag):
    unreal.SystemLibrary.execute_console_command(world(), "HighResShot 1280x720")
    log("  SHOT %s" % tag)


def drive_mgr():
    return find(cls="BP_DriveManager")[0]


def teleport_hero(loc, yaw):
    h = S["hero"]
    h.set_actor_location(loc, False, True)
    pc().set_control_rotation(unreal.Rotator(0, -10, yaw))


def phase(t):
    for name, start in [("walk", 0), ("to_taxi", 40), ("drive", 45), ("to_bike", 115), ("ride", 120),
                        ("to_sea", 175), ("swim", 180), ("to_fight", 215), ("fight", 220), ("roam", 265)]:
        if t >= start:
            cur = name
    return cur


def tick(dt):
    try:
        _tick(dt)
    except Exception as e:
        log("ERR %s" % str(e)[:200])


def _tick(dt):
    w = world()
    if w is None:
        stop("no PIE world")
        return
    t = time.time() - S["t0"]
    S["frames"] += 1
    S["dts"].append(dt)
    p = phase(t)
    ctrl = pc()
    pawn = ctrl.get_controlled_pawn() if ctrl else None
    hero = S["hero"]

    if p != S.get("phase"):
        S["phase"] = p
        log("== %5.1fs phase %s" % (t, p))
        if p == "to_taxi":
            taxi = find("Taxi_Sports")
            S["veh"] = taxi
            l = taxi.get_actor_location()
            teleport_hero(unreal.Vector(l.x + 150, l.y + 150, l.z + 120), 0)
        elif p == "drive":
            call(drive_mgr(), "ToggleDrive")
            S["camt"] = t
        elif p == "to_bike":
            call(drive_mgr(), "ToggleDrive")
        elif p == "ride":
            bike = find("Bike_0")
            S["veh"] = bike
            l = bike.get_actor_location()
            teleport_hero(unreal.Vector(l.x + 120, l.y + 120, l.z + 120), 0)
            call(drive_mgr(), "ToggleDrive")
            S["camt"] = t
        elif p == "to_sea":
            call(drive_mgr(), "ToggleDrive")
        elif p == "swim":
            teleport_hero(unreal.Vector(-158000, -100000, 400), 180)
        elif p == "to_fight":
            teleport_hero(unreal.Vector(0, 0, 1700), -75)
        elif p in ("walk", "roam", "fight"):
            pass
        if p in ("drive", "ride", "swim", "fight", "walk", "roam"):
            S["shot_at"] = t + 6

    if S.get("shot_at") and t >= S["shot_at"]:
        shot("%s_%d" % (p, int(t)))
        S["shot_at"] = None

    # ---- actions
    if p in ("walk", "roam", "swim"):
        ph = t * 0.35
        yaw = S["yaw0"] + 70 * math.sin(ph)
        ctrl.set_control_rotation(unreal.Rotator(0, -8, yaw))
        fwd = unreal.MathLibrary.get_forward_vector(unreal.Rotator(0, 0, yaw))
        hero.add_movement_input(fwd, 1.0, False)
        cm = hero.character_movement
        sprint = (int(t) // 6) % 2 == 1 and p != "swim"
        cm.set_editor_property("max_walk_speed", 760.0 if sprint else 400.0)
        if p != "swim" and int(t * 10) % 70 == 0:
            hero.jump()
    elif p in ("drive", "ride"):
        v = pawn
        mv = v.get_component_by_class(unreal.ChaosWheeledVehicleMovementComponent) if v else None
        if mv:
            mv.set_throttle_input(0.85 if (t % 20) < 16 else 0.0)
            mv.set_brake_input(0.0 if (t % 20) < 16 else 0.8)
            mv.set_steering_input(0.35 * math.sin(t * 0.5))
        if t - S.get("camt", 0) > 12:
            S["camt"] = t
            call(v, "Touch Toggle Camera")
            log("  camera toggled")
            S["shot_at"] = t + 2
    elif p == "fight":
        civs = find(cls="BP_Civilian")
        if civs:
            hl = hero.get_actor_location()
            near = min(civs, key=lambda c: (c.get_actor_location() - hl).length())
            d = near.get_actor_location() - hl
            yaw = math.degrees(math.atan2(d.y, d.x))
            ctrl.set_control_rotation(unreal.Rotator(0, -8, yaw))
            if d.length() > 160:
                hero.add_movement_input(unreal.MathLibrary.get_forward_vector(unreal.Rotator(0, 0, yaw)), 1.0, False)
            elif int(t * 4) % 3 == 0:
                call(hero, "Touch Combo Attack Start")

    # ---- metrics once per second
    if t - S["last"] >= 1.0:
        S["last"] = t
        dts = S["dts"]
        fps = len(dts) / max(sum(dts), 1e-3)
        worst = max(dts) * 1000
        S["dts"] = []
        S["fpss"].append(fps)
        loc = pawn.get_actor_location() if pawn else unreal.Vector()
        extra = ""
        if pawn and pawn != hero:
            r = pawn.get_actor_rotation()
            mv = pawn.get_component_by_class(unreal.ChaosWheeledVehicleMovementComponent)
            spd = mv.get_forward_speed() * 0.036 if mv else 0
            extra = "veh %s spd %.0fkm/h pitch %.0f roll %.0f" % (pawn.get_actor_label(), spd, r.pitch, r.roll)
            if abs(r.roll) > 60 or abs(r.pitch) > 60:
                log("  !! vehicle flipped")
        else:
            mode = hero.character_movement.movement_mode
            extra = "mode %s" % str(mode).split(".")[-1]
        if loc.z < -3000:
            log("  !! fell out of world")
        civs = len(find(cls="BP_Civilian"))
        pol = len(find(cls="BP_Police"))
        if int(t) % 10 == 0:
            extra += " vram %s" % vram()
        log("%5.1fs %-8s fps %4.1f worst %3.0fms pos (%d,%d,%d) civ %d pol %d %s" % (
            t, p, fps, worst, loc.x, loc.y, loc.z, civs, pol, extra))

    if t >= DUR:
        stop("done")


def start():
    open(LOG, "w").close()
    w = world()
    S.clear()
    S.update(t0=time.time(), frames=0, dts=[], fpss=[], last=0.0)
    S["hero"] = unreal.GameplayStatics.get_player_character(w, 0)
    S["yaw0"] = S["hero"].get_actor_rotation().yaw
    S["handle"] = unreal.register_slate_post_tick_callback(tick)
    log("start hero %s at %s vram %s" % (S["hero"].get_actor_label(), S["hero"].get_actor_location(), vram()))


def stop(why):
    if S.get("handle") is not None:
        unreal.unregister_slate_post_tick_callback(S["handle"])
        S["handle"] = None
        f = S["fpss"]
        log("STOP %s  avg fps %.1f  min %.1f  vram %s" % (why, sum(f) / max(len(f), 1), min(f) if f else 0, vram()))
