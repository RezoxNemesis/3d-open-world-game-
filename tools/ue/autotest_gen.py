"""Generate the AutoStep function DSL for BP_DriveManager: a 3-minute scripted play test that drives the game through the
real Enhanced Input actions (walk, look, jump, ride, drive, camera toggles, punches), logs once per second and takes
screenshots, then writes the FPS chart and quits.  Runs only when the game is launched with -autotest.
Usage (editor Python):  import autotest_gen; autotest_gen.install()"""
import unreal

IA = "/Game/Input/Actions/%s.%s"
VIA = "/Game/VehicleTemplate/Input/Actions/%s.%s"
CIA = "/Game/Variant_Combat/Input/Actions/%s.%s"
MOVE, LOOK, JUMP = IA % ("IA_Move", "IA_Move"), IA % ("IA_MouseLook", "IA_MouseLook"), IA % ("IA_Jump", "IA_Jump")
THR, STEER, CAM = VIA % ("IA_Throttle", "IA_Throttle"), VIA % ("IA_Steering", "IA_Steering"), VIA % ("IA_ToggleCamera", "IA_ToggleCamera")
ATK = CIA % ("IA_ComboAttack", "IA_ComboAttack")
BIKE = "/Game/NYC/Vehicles/Bike/BP_Motorbike.BP_Motorbike_C"
TAXI = "/Game/Lumen/Vehicles/LumenGT/BP_LumenGT.BP_LumenGT_C"
CIV = "/Game/Lumen/BP_Civilian.BP_Civilian_C"
TCAR = "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C"
END = 186.0
MVC = '(Actor|GetComponentByClass pawn "/Script/ChaosVehicles.ChaosWheeledVehicleMovementComponent")'


def inj(action, x, y=0.0):
    return '(Input|InjectInputVectorforAction :self sub :Action "%s" :Value (Math|Vector|MakeVector %s %s 0.0))' % (action, x, y)


def at(T, *body):
    """run body once, on the first tick at or after game time T"""
    return "(if (and (>= t %s) (< prev %s))\n      %s)" % (T, T, "\n      ".join(body))


def between(a, b, *body):
    return "(if (and (>= t %s) (< t %s))\n      %s)" % (a, b, "\n      ".join(body))


def shot(cmd="HighResShot 1280x720"):
    """a screenshot for the visual checks; skipped with -noshots (perf runs: each shot renders an extra full frame,
    a 150-300 ms hitch that is the test's own, not the game's)"""
    return '(if (not (Utilities|HasLaunchOption "noshots")) (Development|ExecuteConsoleCommand :Command "%s"))' % cmd


def log(tag):
    def ap(x, y):
        return "(Utilities|String|Append %s %s)" % (x, y)
    parts = ['"AUTOTEST %s t="' % tag, "(Utilities|String|ToString(Float) t)",
             '" pos="', "(Utilities|String|ToString(Vector) (Transformation|GetActorLocation pawn))",
             '" pawn="', "(Utilities|GetDisplayName pawn)",
             '" traffic="', '(Utilities|String|ToString(Integer) (Utilities|Array|Length (Actor|GetAllActorsOfClass "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C")))']
    msg = parts[-1]
    for x in reversed(parts[:-1]):
        msg = ap(x, msg)
    return "(Development|PrintString :InString %s :bPrintToScreen false :bPrintToLog true)" % msg


def teleport_near(cls, dx=110.0):
    return ('(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation '
            '(Actor|GetActorOfClass "%s")) (Math|Vector|MakeVector %s %s 120.0)))' % (cls, dx, dx))


def build():
    steer = "(* (Math|Trig|Sin(Radians) (* t 0.45)) 0.22)"
    look = "(* (Math|Trig|Sin(Radians) (* t 0.35)) 0.6)"
    lines = [
        "(fn AutoStep ()",
        "  (bind pc (Game|GetPlayerController 0))",
        "  (bind pawn (Pawn|GetControlledPawn pc))",
        "  (bind sub (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc))",
        "  (bind t (- (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetAutoStart)))",
        "  (bind prev (Variables|Default|GetAutoPrev))",
        # on foot: walk and look around, sprint half the time, jump every 7 s
        "  " + between(2, 3.0, inj(MOVE, 0.0, 1.0)), "  " + between(5.4, 20.5, inj(MOVE, 0.0, 1.0), inj(LOOK, look, 0.0)),
        "  " + at(9, inj(JUMP, 1.0)), "  " + at(16, inj(JUMP, 1.0)),
        # people: stand next to a civilian (they may wave), stay still until the hero's idle look-around starts
        "  " + at(20.5, teleport_near(CIV, 220.0)),
        "  " + between(20.5, 22, "(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (Transformation|GetActorLocation (Actor|GetActorOfClass \"%s\"))))" % CIV),
        "  " + at(22.6, shot()), "  " + at(25.5, shot()),
        # traffic: stand at the roadside next to a moving traffic car and watch it
        "  " + at(26, teleport_near(TCAR, 700.0)),
        "  " + between(26, 29.9, "(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (Transformation|GetActorLocation (Actor|GetActorOfClass \"%s\"))))" % TCAR),
        "  " + at(27.0, shot()), "  " + at(28.6, shot()), "  " + at(29.7, shot()),
        "  " + at(12, shot()), "  " + at(13.5, shot("Shot showui")), "  " + at(90.5, shot("Shot showui")), "  " + at(160.5, shot("Shot showui")),
        # walk cycle burst: 24 frames, 0.08 s apart, straight walk from behind (inspected as a clip)
        "  " + between(3.0, 5.4, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -8.0 0.0))', inj(MOVE, 1.0, 0.0)),
        ] + ["  " + at(round(3.2 + 0.05 * i, 2), '(Development|ExecuteConsoleCommand :Command "Shot")') for i in range(24)] + [
        "  " + at(20, '(Development|ExecuteConsoleCommand :Command "ProfileGPU")'),
        "  " + at(95, '(Development|ExecuteConsoleCommand :Command "ProfileGPU")'),
        # motorbike
        "  " + at(30, teleport_near(BIKE)),
        "  " + at(31.5, "(CallFunction|ToggleDrive)"),
        "  " + between(32, 74, inj(THR, 0.85), inj(STEER, steer)),
        "  " + at(36, shot()), "  " + at(45, inj(CAM, 1.0)), "  " + at(48, shot()),
        "  " + at(58, inj(CAM, 1.0)), "  " + at(62, shot()),
        "  " + at(75, "(CallFunction|ToggleDrive)"),
        # Lumen GT: park it on the open road, walk up, get in (3.9 s animation), drive, get out
        "  " + at(76.5, '(Transformation|SetActorLocationAndRotation :self (Actor|GetActorOfClass "%s") :NewLocation (Math|Vector|MakeVector 116300.0 38000.0 1150.0) :NewRotation (Math|Rotator|MakeRotator 0.0 0.0 -90.0) :bSweep false :bTeleport true)' % TAXI),
        "  " + at(77, '(Transformation|SetActorLocation :self (Game|GetPlayerCharacter 0) :NewLocation (Math|Transform|TransformLocation (Transformation|GetActorTransform (Actor|GetActorOfClass "%s")) (Math|Vector|MakeVector -280.0 -260.0 60.0)))' % TAXI),
        "  " + at(78.0, "(CallFunction|ToggleDrive)"),
        "  " + at(78.6, shot()), "  " + at(79.4, shot()), "  " + at(80.3, shot()), "  " + at(81.4, shot()),
        "  " + between(85.5, 122, '(Game|Components|ChaosVehicleMovement|SetThrottleInput :self %s :Throttle 0.75)' % MVC,
                       '(Game|Components|ChaosVehicleMovement|SetSteeringInput :self %s :Steering %s)' % (MVC, steer)),
        "  " + at(88, shot()),
        "  " + at(92, "(Variables|Default|SetCamMode 1)"), "  " + at(95, shot()),
        "  " + at(97, "(Variables|Default|SetAutoBack true)"), "  " + at(99, shot()), "  " + at(100, "(Variables|Default|SetAutoBack false)"),
        "  " + at(102, "(Variables|Default|SetCamMode 2)"), "  " + at(105, shot()),
        "  " + at(107, "(Variables|Default|SetAutoBack true)"), "  " + at(109, shot()), "  " + at(110, "(Variables|Default|SetAutoBack false)"),
        "  " + at(112, "(Variables|Default|SetCamMode 0)"), "  " + at(115, shot()),
        "  " + between(118, 122.5, '(Game|Components|ChaosVehicleMovement|SetThrottleInput :self %s :Throttle 0.0)' % MVC,
                       '(Game|Components|ChaosVehicleMovement|SetBrakeInput :self %s :Brake 1.0)' % MVC),
        "  " + at(123, "(CallFunction|ToggleDrive)"),
        "  " + at(123.7, shot()), "  " + at(124.5, shot()), "  " + at(125.3, shot()), "  " + at(126.1, shot()), "  " + at(127.0, shot()),
        # fight: walk at the nearest civilian and punch
        "  " + at(128, teleport_near(CIV, 300.0)),
        "  " + between(128, 168,
                       "(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (Transformation|GetActorLocation (Actor|GetActorOfClass \"%s\"))))" % CIV,
                       inj(MOVE, 0.0, 0.6), inj(ATK, 1.0)),
        "  " + at(135, shot()), "  " + at(150, shot()), "  " + at(165, shot()),
        # wander at the end
        "  " + between(168, 172, inj(MOVE, 0.3, 1.0), inj(LOOK, look, 0.0)),
        # night readability: jump the clock to 22:00 for the last shots
        "  " + at(169, '(Class|BPTimeOfDay|SetHours :self (Actor|GetActorOfClass "/Game/Lumen/BP_TimeOfDay.BP_TimeOfDay_C") :Hours 22.0)'),
        "  " + at(171, shot()),
        # death and respawn: who comes back, and do the police leave us alone?
        "  " + at(172, '(Game|Damage|ApplyDamage :DamagedActor (Game|GetPlayerCharacter 0) :BaseDamage 9999.0)'),
        "  " + at(178, shot()),
        "  " + between(179, END, inj(MOVE, 0.0, 1.0)),
        "  " + at(184, shot()),
    ]
    lines.append("  " + "(if (!= (Math|Float|Floor t) (Math|Float|Floor prev))\n      %s)" % log("tick"))
    # leg check while walking on foot: distance between the feet and the speed, every 0.1 s for 2-12 s
    feet = ('(bind hm (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))\n      '
            '(Development|PrintString :InString (Utilities|String|Append "AUTOTEST feet t=" (Utilities|String|Append (Utilities|String|ToString(Float) t) '
            '(Utilities|String|Append " gap=" (Utilities|String|Append (Utilities|String|ToString(Float) (Math|Vector|VectorLength (- (Transformation|GetSocketLocation :self hm :InSocketName "foot_l") (Transformation|GetSocketLocation :self hm :InSocketName "foot_r")))) '
            '(Utilities|String|Append " speed=" (Utilities|String|ToString(Float) (Math|Vector|VectorLength (Transformation|GetVelocity (Game|GetPlayerCharacter 0))))))))) :bPrintToScreen false :bPrintToLog true)')
    lines.append("  " + "(if (and (and (> t 2.0) (< t 12.0)) (!= (Math|Float|Floor (* t 10.0)) (Math|Float|Floor (* prev 10.0))))\n      %s)" % feet)
    lines.append("  " + at(END, '(Development|ExecuteConsoleCommand :Command "StopFPSChart")',
                            '(Development|ExecuteConsoleCommand :Command "CsvProfile Stop")',
                            '(Development|ExecuteConsoleCommand :Command "quit")'))
    lines.append("  (Variables|Default|SetAutoPrev t))")
    return "\n".join(lines)


def install():
    from editor_toolset.toolsets.blueprint import BlueprintTools as B
    path = "/Game/Lumen/BP_DriveManager"
    bp = unreal.load_asset(path)
    have = [v for v in B.list_variables(bp)]
    for name, typ in (("AutoT", "bool"), ("AutoStart", "real"), ("AutoPrev", "real")):
        if name not in have:
            B.add_variable(bp, name, typ)
    graphs = {g.get_name(): g for g in B.list_graphs(bp)}
    if "AutoStep" not in graphs:
        B.add_function_graph(bp, "AutoStep")
        graphs = {g.get_name(): g for g in B.list_graphs(bp)}
    B.write_graph_dsl(graphs["AutoStep"], build())
    eg = graphs["EventGraph"]
    dsl = B.read_graph_dsl(eg)
    if "SetAutoT" not in dsl:
        hook = ('(event EventBeginPlay\n'
                '  (if (Utilities|HasLaunchOption "autotest")\n'
                '    (Variables|Default|SetAutoT true)\n'
                '    (Variables|Default|SetAutoStart (Utilities|Time|GetGameTimeinSeconds))\n'
                '    (Variables|Default|SetAutoPrev 0.0)\n'
                '    (Development|ExecuteConsoleCommand :Command "StartFPSChart")\n'
                '    (Development|ExecuteConsoleCommand :Command "CsvProfile Start"))\n')
        dsl = dsl.replace("(event EventBeginPlay\n", hook, 1)
        anchor = "(Utilities|IsValid _returnvalue_2"
        if anchor not in dsl:
            anchor = "(Utilities|IsValid"
            i = dsl.rfind(anchor)
        else:
            i = dsl.find(anchor)
        dsl = dsl[:i] + "(if (Variables|Default|GetAutoT)\n    (CallFunction|AutoStep))\n  " + dsl[i:]
        B.write_graph_dsl(eg, dsl)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_asset(path)
    return "ok"
