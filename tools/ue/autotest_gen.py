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
END = 186.0


def inj(action, x, y=0.0):
    return '(Input|InjectInputVectorforAction :self sub :Action "%s" :Value (Math|Vector|MakeVector %s %s 0.0))' % (action, x, y)


def at(T, *body):
    """run body once, on the first tick at or after game time T"""
    return "(if (and (>= t %s) (< prev %s))\n      %s)" % (T, T, "\n      ".join(body))


def between(a, b, *body):
    return "(if (and (>= t %s) (< t %s))\n      %s)" % (a, b, "\n      ".join(body))


def shot():
    return '(Development|ExecuteConsoleCommand :Command "HighResShot 1280x720")'


def log(tag):
    def ap(x, y):
        return "(Utilities|String|Append %s %s)" % (x, y)
    msg = ap('"AUTOTEST %s t="' % tag,
             ap("(Utilities|String|ToString(Float) t)",
                ap('" pos="', ap("(Utilities|String|ToString(Vector) (Transformation|GetActorLocation pawn))",
                                 ap('" pawn="', "(Utilities|GetDisplayName pawn)")))))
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
        "  " + between(2, 30, inj(MOVE, 0.0, 1.0), inj(LOOK, look, 0.0)),
        "  " + at(9, inj(JUMP, 1.0)), "  " + at(16, inj(JUMP, 1.0)), "  " + at(23, inj(JUMP, 1.0)),
        "  " + at(12, shot()),
        "  " + at(20, '(Development|ExecuteConsoleCommand :Command "ProfileGPU")'),
        "  " + at(95, '(Development|ExecuteConsoleCommand :Command "ProfileGPU")'),
        # motorbike
        "  " + at(30, teleport_near(BIKE)),
        "  " + at(31.5, "(CallFunction|ToggleDrive)"),
        "  " + between(32, 74, inj(THR, 0.85), inj(STEER, steer)),
        "  " + at(36, shot()), "  " + at(45, inj(CAM, 1.0)), "  " + at(48, shot()),
        "  " + at(58, inj(CAM, 1.0)), "  " + at(62, shot()),
        "  " + at(75, "(CallFunction|ToggleDrive)"),
        # taxi
        "  " + at(77, teleport_near(TAXI, 150.0)),
        "  " + at(78.5, "(CallFunction|ToggleDrive)"),
        "  " + between(79, 124, inj(THR, 0.9), inj(STEER, steer)),
        "  " + at(84, shot()), "  " + at(92, inj(CAM, 1.0)), "  " + at(96, shot()),
        "  " + at(106, inj(CAM, 1.0)), "  " + at(110, shot()),
        "  " + at(125, "(CallFunction|ToggleDrive)"),
        # fight: walk at the nearest civilian and punch
        "  " + at(127, teleport_near(CIV, 300.0)),
        "  " + between(128, 168,
                       "(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (Transformation|GetActorLocation (Actor|GetActorOfClass \"%s\"))))" % CIV,
                       inj(MOVE, 0.0, 0.6), inj(ATK, 1.0)),
        "  " + at(135, shot()), "  " + at(150, shot()), "  " + at(165, shot()),
        # wander at the end
        "  " + between(168, 172, inj(MOVE, 0.3, 1.0), inj(LOOK, look, 0.0)),
        # death and respawn: who comes back, and do the police leave us alone?
        "  " + at(172, '(Game|Damage|ApplyDamage :DamagedActor (Game|GetPlayerCharacter 0) :BaseDamage 9999.0)'),
        "  " + at(178, shot()),
        "  " + between(179, END, inj(MOVE, 0.0, 1.0)),
        "  " + at(184, shot()),
    ]
    lines.append("  " + "(if (!= (Math|Float|Floor t) (Math|Float|Floor prev))\n      %s)" % log("tick"))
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
