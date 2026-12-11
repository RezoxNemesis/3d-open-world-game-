"""Gameplay clip recorder: with -cliptest -benchmark -fps=30 the game runs on a fixed 1/30 s step and screenshots every
frame of a few short scripted segments (walk, sprint, strafe/turn, get into the car, drive).  ue_clip.sh turns the
frames into an mp4 so motion problems are judged as video, not stills.
import clip_gen; clip_gen.install()"""
import unreal
from autotest_gen import inj, at, between, teleport_near, MOVE, LOOK, TAXI, MVC, CIV

END = 176.5
REC = ((2.6, 7.5), (7.6, 12.0), (12.1, 15.6), (16.6, 24.0), (24.6, 31.0), (31.0, 37.0), (37.3, 45.5), (47.0, 53.8), (55.4, 63.0), (68.0, 86.0), (88.6, 101.0), (103.5, 114.0), (116.0, 128.0), (129.0, 140.0), (141.0, 151.0), (152.2, 158.0), (159.2, 176.0))


DIAG = ('(Development|PrintString :InString (Utilities|String|Append "CLIPDRV t=" (Utilities|String|Append (Utilities|String|ToString(Float) t) '
        '(Utilities|String|Append " v=" (Utilities|String|Append (Utilities|String|ToString(Float) (Game|Components|ChaosVehicleMovement|GetForwardSpeed :self ' + MVC + ')) '
        '(Utilities|String|Append " gear=" (Utilities|String|Append (Utilities|String|ToString(Integer) (Game|Components|ChaosVehicleMovement|GetCurrentGear :self ' + MVC + ')) '
        '(Utilities|String|Append " thr=" (Utilities|String|Append (Utilities|String|ToString(Float) (Game|Components|ChaosVehicleMovement|GetThrottleInput :self ' + MVC + ')) '
        '(Utilities|String|Append " pawn=" (Utilities|GetDisplayName pawn)))))))))) :bPrintToScreen false :bPrintToLog true)')


HM = '(Actor|GetComponentByClass (Variables|Default|GetDriver) "/Script/Engine.SkeletalMeshComponent")'
CT = '(Transformation|GetActorTransform (Variables|Default|GetTarget))'
AI = '(Utilities|Casting|CastToABP_Hero_Combat_MH :Object (Components|SkeletalMesh|GetAnimInstance ' + HM + '))'
SWC = '(Transformation|GetWorldLocation :self (Utilities|Array|Get(acopy) (Actor|GetComponentsByTag (Variables|Default|GetTarget) "/Script/Engine.SceneComponent" "SteerWheel") 0))'
def _loc(x):
    return '(Utilities|String|ToString(Vector) (Math|Transform|InverseTransformLocation ' + CT + ' ' + x + '))'
HANDS = ('(bind hai ' + AI + '\n        (:then (Development|PrintString :InString (Utilities|String|Append "CLIPHAND handR=" (Utilities|String|Append ' + _loc('(Transformation|GetSocketLocation :self ' + HM + ' :InSocketName "hand_r")') +
         ' (Utilities|String|Append " targetR=" (Utilities|String|Append ' + _loc('(Class|ABPHeroCombatMH|GetWheelR :self hai)') +
         ' (Utilities|String|Append " wheel=" ' + _loc(SWC) + '))))) :bPrintToScreen false :bPrintToLog true))\n        (:CastFailed))')


def build():
    look = "(* (Math|Trig|Sin(Radians) (* t 0.9)) 0.5)"
    steer = "(* (Math|Trig|Sin(Radians) (* t 0.6)) 0.08)"
    rec = "(and (>= t %s) (< t %s))" % REC[0]
    for ab in REC[1:]:
        rec = "(or %s (and (>= t %s) (< t %s)))" % ((rec,) + ab)
    lines = [
        "(fn ClipStep ()",
        "  (bind pc (Game|GetPlayerController 0))",
        "  (bind pawn (Pawn|GetControlledPawn pc))",
        "  (bind sub (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc))",
        "  (bind t (- (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetAutoStart)))",
        "  (bind prev (Variables|Default|GetAutoPrev))",
        # A: walk forward while the camera swings left and right
        "  " + between(2.5, 7.5, inj(MOVE, 0.0, 1.0), inj(LOOK, look, 0.0)),
        # B: sprint with turns
        "  " + at(7.5, "(Variables|Default|SetAutoRun true)"),
        "  " + between(7.5, 12.0, inj(MOVE, 0.0, 1.0), inj(LOOK, look, 0.0)),
        "  " + at(12.0, "(Variables|Default|SetAutoRun false)"),
        # C: walk right, then back towards the camera, camera still
        "  " + between(12.0, 13.8, inj(MOVE, 1.0, 0.0)),
        "  " + between(13.8, 15.6, inj(MOVE, 0.0, -1.0)),
        # no traffic around the parked car (a passing car can knock it over and spoil the take)
        "  " + at(15.75, '(Class|BPTraffic|SetMaxCars :self (Actor|GetActorOfClass "/Game/Lumen/Traffic/BP_Traffic.BP_Traffic_C") :MaxCars 0)'),
        "  " + at(15.8, '(for tc (Actor|GetAllActorsOfClass "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C") (Actor|DestroyActor :self tc))'),
        # D: the car is parked on the road, the hero stands by the driver's side and gets in
        "  " + at(16.0, '(Transformation|SetActorLocationAndRotation :self (Actor|GetActorOfClass "%s") :NewLocation (Math|Vector|MakeVector 116300.0 38000.0 1150.0) :NewRotation (Math|Rotator|MakeRotator 0.0 0.0 -90.0) :bSweep false :bTeleport true)' % TAXI),
        "  " + at(16.05, '(Game|Components|ChaosVehicleMovement|SetHandbrakeInput :self (Actor|GetComponentByClass (Actor|GetActorOfClass "%s") "/Script/ChaosVehicles.ChaosWheeledVehicleMovementComponent") :bNewHandbrake true)' % TAXI),
        "  " + at(16.3, '(Transformation|SetActorLocation :self (Game|GetPlayerCharacter 0) :NewLocation (Math|Transform|TransformLocation (Transformation|GetActorTransform (Actor|GetActorOfClass "%s")) (Math|Vector|MakeVector -280.0 -260.0 60.0)))' % TAXI),
        "  " + between(16.3, 17.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (Transformation|GetActorLocation (Actor|GetActorOfClass "%s"))))' % TAXI),
        "  " + at(17.5, "(CallFunction|ToggleDrive)"),
        # seated: a look through the driver's eyes (hands on the wheel?)
        "  " + at(22.4, "(Variables|Default|SetCamMode 1)"), "  " + at(23.4, "(Variables|Default|SetCamMode 3)"), "  " + at(24.3, "(Variables|Default|SetCamMode 0)"),
        # E: drive in the chase camera
        "  " + between(24.5, 30.0, '(Game|Components|ChaosVehicleMovement|SetThrottleInput :self %s :Throttle 0.7)' % MVC,
                       '(Game|Components|ChaosVehicleMovement|SetSteeringInput :self %s :Steering %s)' % (MVC, steer)),
        "  " + at(28.0, '(if (Utilities|HasLaunchOption "clipcar") (Development|ExecuteConsoleCommand :Command "quit"))'),
        # F: stop and get out
        "  " + between(30.0, 31.0, '(Game|Components|ChaosVehicleMovement|SetThrottleInput :self %s :Throttle 0.0)' % MVC,
                       '(Game|Components|ChaosVehicleMovement|SetBrakeInput :self %s :Brake 1.0)' % MVC),
        "  " + at(31.0, "(CallFunction|ToggleDrive)"),
        # hands on the wheel? distance hand_r -> its rim point, and hand_l -> its rim point (cm)
        "  " + "(if (and (== (Variables|Default|GetPhase) 2) (!= (Math|Float|Floor (* t 2.0)) (Math|Float|Floor (* prev 2.0))))\n      " + HANDS + ")",
        # what does the car run into?  trace ahead of it while driving
        "  " + between(25.0, 27.0, '(bind (doh dhit) (Collision|SphereTraceByChannel :Start (+ (Transformation|GetActorLocation pawn) (+ (* (Transformation|GetActorForwardVector pawn) 260.0) (Math|Vector|MakeVector 0.0 0.0 40.0))) :End (+ (Transformation|GetActorLocation pawn) (+ (* (Transformation|GetActorForwardVector pawn) 600.0) (Math|Vector|MakeVector 0.0 0.0 40.0))) :Radius 60.0 :TraceChannel "TraceTypeQuery1"))\n      (bind (db dio dtm dds dlo dip dnm dinm dpm dact dcomp) (Collision|BreakHitResult doh))\n      (if dhit (Development|PrintString :InString (Utilities|String|Append "CLIPHIT " (Utilities|String|Append (Utilities|GetDisplayName dact) (Utilities|String|Append " / " (Utilities|String|Append (Utilities|GetDisplayName dcomp) (Utilities|String|Append " at " (Utilities|String|ToString(Vector) (Transformation|GetActorLocation pawn))))))) :bPrintToScreen false :bPrintToLog true))'),
        # where are the people? (one line each, just before the close looks)
        "  " + at(36.9, '(for cvp (Actor|GetAllActorsOfClass "%s") (Development|PrintString :InString (Utilities|String|Append "CLIPCIV " (Utilities|String|Append (Utilities|GetDisplayName cvp) (Utilities|String|Append " " (Utilities|String|ToString(Vector) (Transformation|GetActorLocation cvp))))) :bPrintToScreen false :bPrintToLog true))' % CIV),
        # G camera: short over-the-shoulder boom so the faces and shoulders fill the frame
        "  " + at(37.05, '(bind arm (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm :TargetArmLength 130.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm :SocketOffset (Math|Vector|MakeVector 0.0 60.0 15.0))'),
        # G: a close look at five different people (1.6 s each), camera at face height a step away
        "  " + at(37.1, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 0) 0 0))) (Math|Vector|MakeVector 75.0 60.0 110.0)))' % (CIV, CIV)),
        "  " + between(37.1, 38.7, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 0) 0 0))) (Math|Vector|MakeVector 0.0 0.0 40.0))))' % (CIV, CIV)),
        "  " + at(38.7, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 2) 2 0))) (Math|Vector|MakeVector 75.0 60.0 110.0)))' % (CIV, CIV)),
        "  " + between(38.7, 40.3, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 2) 2 0))) (Math|Vector|MakeVector 0.0 0.0 40.0))))' % (CIV, CIV)),
        "  " + at(40.3, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 4) 4 0))) (Math|Vector|MakeVector 75.0 60.0 110.0)))' % (CIV, CIV)),
        "  " + between(40.3, 41.9, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 4) 4 0))) (Math|Vector|MakeVector 0.0 0.0 40.0))))' % (CIV, CIV)),
        "  " + at(41.9, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 6) 6 0))) (Math|Vector|MakeVector 75.0 60.0 110.0)))' % (CIV, CIV)),
        "  " + between(41.9, 43.5, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 6) 6 0))) (Math|Vector|MakeVector 0.0 0.0 40.0))))' % (CIV, CIV)),
        "  " + at(43.5, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 8) 8 0))) (Math|Vector|MakeVector 75.0 60.0 110.0)))' % (CIV, CIV)),
        "  " + between(43.5, 45.1, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (+ (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "%s") (select (> (Utilities|Array|Length (Actor|GetAllActorsOfClass "%s")) 8) 8 0))) (Math|Vector|MakeVector 0.0 0.0 40.0))))' % (CIV, CIV)),
        # H: the motorbike - brought in front of the hero, he gets on, rides with slow weaving (hands on the grips?)
        "  " + at(45.55, '(bind arm2 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm2 :TargetArmLength 330.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm2 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 0.0))'),
        "  " + at(45.6, '(Class|BPTraffic|SetMaxCars :self (Actor|GetActorOfClass "/Game/Lumen/Traffic/BP_Traffic.BP_Traffic_C") :MaxCars 0)',
                  '(for tc (Actor|GetAllActorsOfClass "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C") (Actor|DestroyActor :self tc))'),
        "  " + at(45.8, '(Transformation|SetActorLocationAndRotation :self (Actor|GetActorOfClass "%s") :NewLocation (+ (Transformation|GetActorLocation pawn) (+ (* (Transformation|GetActorRightVector pawn) 180.0) (Math|Vector|MakeVector 0.0 0.0 -40.0))) :NewRotation (Math|Rotator|MakeRotator 0.0 0.0 (.yaw (Transformation|GetActorRotation pawn))) :bSweep false :bTeleport true)' % '/Game/NYC/Vehicles/Bike/BP_Motorbike.BP_Motorbike_C'),
        "  " + at(46.6, "(CallFunction|ToggleDrive)"),
        "  " + between(47.5, 53.5, '(Game|Components|ChaosVehicleMovement|SetThrottleInput :self %s :Throttle 0.55)' % MVC,
                       '(Game|Components|ChaosVehicleMovement|SetSteeringInput :self %s :Steering (* (Math|Trig|Sin(Radians) (* t 1.3)) 0.35))' % MVC),
        "  " + between(50.5, 53.5, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -12.0 (+ (.yaw (Transformation|GetActorRotation pawn)) 105.0)))'),
        # I: swimming - the hero is put in the open sea east of the city, treads water, then swims forward
        "  " + at(55.0, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 165000.0 8000.0 -80.0))'),
        "  " + between(55.0, 63.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -15.0 (* t 6.0)))'),
        "  " + between(58.0, 63.0, inj(MOVE, 0.0, 1.0)),
        "  (if (and (and (> t 55.0) (< t 63.0)) (!= (Math|Float|Floor (* t 1.0)) (Math|Float|Floor (* prev 1.0))))\n    (Development|PrintString :InString (Utilities|String|Append \"CLIPSWIM \" (Utilities|String|Append (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0))) (Utilities|String|ToString(Boolean) (Movement|IsSwimming (Class|Character|GetCharacterMovement (Game|GetPlayerCharacter 0))))))))",
        # J: street traffic - the hero stands at the roadside of the car spot, a high chase view looks down the road
        #    while traffic fills up (autos, kaali-peeli, tempos and the rest of the fleet)
        "  " + at(63.8, '(Class|BPTraffic|SetMaxCars :self (Actor|GetActorOfClass "/Game/Lumen/Traffic/BP_Traffic.BP_Traffic_C") :MaxCars 26)'),
        "  " + at(63.9, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 117300.0 37000.0 1250.0))'),
        "  " + at(64.0, '(bind arm3 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm3 :TargetArmLength 500.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm3 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 150.0))'),
        "  " + between(64.0, 70.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -18.0 (+ -90.0 (* (- t 64.0) 6.0))))'),
        # then stand 6 m from the nearest traffic car on the pavement side and watch it pass
        "  " + at(63.85, '(if (Utilities|HasLaunchOption "wanted")\n        (Class|BPStreetLife|SetWanted :self (Actor|GetActorOfClass "/Game/Lumen/BP_StreetLife.BP_StreetLife_C") :Wanted 3)\n        (Class|BPStreetLife|SetWantedTime :self (Actor|GetActorOfClass "/Game/Lumen/BP_StreetLife.BP_StreetLife_C") :WantedTime (Utilities|Time|GetGameTimeinSeconds))\n        (Class|BPStreetLife|SetLastHurt :self (Actor|GetActorOfClass "/Game/Lumen/BP_StreetLife.BP_StreetLife_C") :LastHurt 999))'),
        "  " + at(70.0, '(if (not (Utilities|HasLaunchOption "wanted"))\n      (bind tcs2 (Actor|GetAllActorsOfClass "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C"))\n      (bind tc0 (Utilities|Array|Get(acopy) tcs2 0))\n      (Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation tc0) (+ (* (Transformation|GetActorRightVector tc0) 700.0) (* (Transformation|GetActorForwardVector tc0) 1500.0)))))'),
        "  " + between(70.1, 86.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -12.0 (.yaw (Math|Rotator|FindLookatRotation (Transformation|GetActorLocation pawn) (select (Utilities|HasLaunchOption "wanted") (Transformation|GetActorLocation (Actor|GetActorOfClass "/Game/Lumen/BP_Police.BP_Police_C")) (Transformation|GetActorLocation (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClass "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C") 0)))))))'),
        "  (if (and (and (> t 64.0) (< t 86.0)) (!= (Math|Float|Floor (* t 0.5)) (Math|Float|Floor (* prev 0.5))))\n    (bind tcs (Actor|GetAllActorsOfClass \"/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C\"))\n    (bind npl (Utilities|String|ToString(Integer) (Class|BPTraffic|GetNPol :self (Actor|GetActorOfClass \"/Game/Lumen/Traffic/BP_Traffic.BP_Traffic_C\"))))\n    (bind wnt (Utilities|String|ToString(Integer) (Class|BPStreetLife|GetWanted :self (Actor|GetActorOfClass \"/Game/Lumen/BP_StreetLife.BP_StreetLife_C\"))))\n    (Development|PrintString :InString (Utilities|String|Append \"CLIPTRAFFIC n=\" (Utilities|String|Append (Utilities|String|ToString(Integer) (Utilities|Array|Length tcs)) (Utilities|String|Append \" npol=\" (Utilities|String|Append npl (Utilities|String|Append \" wanted=\" (Utilities|String|Append wnt (Utilities|String|Append \" hero=\" (Utilities|String|ToString(Vector) (Transformation|GetActorLocation pawn))))))))) :bPrintToScreen false :bPrintToLog true))",
        # K: the boat - the hero is put on the Koliwada pier beside a moored boat, boards it (F) and takes it out
        "  " + at(87.0, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation (Actor|GetActorOfClass "/Game/Lumen/Boats/BP_Boat.BP_Boat_C")) (Math|Vector|MakeVector 0.0 -380.0 170.0)))'),
        "  " + between(87.0, 88.4, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -15.0 60.0))'),
        "  " + at(88.5, "(CallFunction|ToggleDrive)"),
        # L: Marine Drive beach - the hero walks down the sand towards the sea, the camera sweeps along the beach
        "  " + at(102.0, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 122400.0 54000.0 1500.0))'),
        "  " + at(102.1, '(bind arm4 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm4 :TargetArmLength 650.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm4 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 120.0))'),
        "  " + between(102.0, 114.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -8.0 (+ -60.0 (* (- t 102.0) 10.0))))'),
        "  " + between(104.0, 112.0, inj(MOVE, 0.0, 1.0)),
        # M: Vikas's lab-home - the hero stands outside the front door, the door swings open, he walks into the lab
        #    and the camera turns round the room (the house faces +X: looking in = yaw 180, not the door's yaw, which swings;
        #    the door opens itself under -cliphouse, house/door.dsl)
        "  " + at(114.8, '(bind dr0 (Actor|GetActorOfClass "/Game/Lumen/House/BP_Door.BP_Door_C"))\n      (Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (+ (Transformation|GetActorLocation dr0) (+ (* (Transformation|GetActorForwardVector dr0) 320.0) (+ (* (Transformation|GetActorRightVector dr0) 55.0) (Math|Vector|MakeVector 0.0 0.0 110.0)))))'),
        "  " + at(114.9, '(bind arm5 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm5 :TargetArmLength 260.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm5 :SocketOffset (Math|Vector|MakeVector 0.0 40.0 60.0))'),
        "  " + between(114.8, 121.5, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -6.0 180.0))'),
        "  " + between(118.0, 121.3, inj(MOVE, 0.0, 1.0)),
        "  " + between(121.5, 123.4, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -10.0 (+ 180.0 (* (- t 121.5) 60.0))))'),
        # then up the stairs (foot of the stairs, house (5.7, 5.3) with the house origin at 121150, 37000, 1120)
        "  " + at(123.5, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 121720.0 37530.0 1215.0))'),
        "  " + between(123.5, 128.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -14.0 (select (< t 126.8) 180.0 (+ 180.0 (* (- t 126.8) -70.0)))))'),
        "  " + between(123.8, 126.8, inj(MOVE, 0.0, 1.0)),
        "  " + at(127.0, '(Development|PrintString :InString (Utilities|String|Append "CLIPHOUSE stairs=" (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        "  " + at(117.0, '(Development|PrintString :InString (Utilities|String|Append "CLIPHOUSE dooryaw=" (Utilities|String|ToString(Float) (.yaw (Transformation|GetActorRotation (Actor|GetActorOfClass "/Game/Lumen/House/BP_Door.BP_Door_C"))))) :bPrintToScreen false :bPrintToLog true)'),
        "  " + at(121.4, '(Development|PrintString :InString (Utilities|String|Append "CLIPHOUSE hero=" (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        # N: the Koliwada street front - the hero walks along the quay past the two shops (shutters up), Aai's house
        #    and towards the chawl, the camera looking at the facades (control yaw 180, strafing left = +Y here)
        "  " + at(128.6, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 122080.0 34200.0 1210.0))'),
        "  " + at(128.7, '(bind arm6 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm6 :TargetArmLength 520.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm6 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 140.0))'),
        "  " + between(128.6, 140.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -8.0 (+ 178.0 (* (Math|Trig|Sin(Radians) (* t 0.5)) 5.0))))'),
        "  " + between(129.5, 139.5, inj(MOVE, -1.0, 0.0)),
        # O: the chawl - from the foot of its outside stair (south end) up to the first-floor gallery and along it
        "  " + at(140.6, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 121200.0 37835.0 1210.0))'),
        "  " + at(140.7, '(bind arm7 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm7 :TargetArmLength 380.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm7 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 90.0))'),
        "  " + between(140.6, 151.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -10.0 (select (< t 145.8) 0.0 90.0)))'),
        "  " + between(141.4, 144.9, inj(MOVE, 0.0, 1.0)),
        "  " + between(146.0, 150.5, inj(MOVE, 0.0, 1.0)),
        "  " + at(150.6, '(Development|PrintString :InString (Utilities|String|Append "CLIPCHAWL hero=" (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        # P: glass - the hero stands on the quay facing the lab-home; a bullet is fired into its front ground-floor
        #    window (house x 8, y 4.25, z 1.6), then one into Aai's front window; the panes must shatter
        "  " + at(151.9, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 122500.0 37050.0 1210.0))'),
        "  " + at(152.0, '(bind arm8 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm8 :TargetArmLength 420.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm8 :SocketOffset (Math|Vector|MakeVector 0.0 60.0 80.0))'),
        "  " + between(151.9, 158.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -4.0 (select (< t 155.0) 165.0 205.0)))'),
        "  " + at(153.5, '(Game|SpawnActorfromClass :Class "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectileBase.BP_ShooterProjectileBase_C" :SpawnTransform (Math|Transform|MakeTransform (Math|Vector|MakeVector 125950.0 37425.0 1280.0) (Math|Rotator|MakeRotator 0.0 0.0 180.0) (Math|Vector|MakeVector 1.0 1.0 1.0)) :CollisionHandlingOverride "AlwaysSpawn")'),
        "  " + at(155.6, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 121790.0 36035.0 1222.0))'),
        '  (if (and (and (> t 153.4) (< t 154.2)) (!= (Math|Float|Floor (* t 20.0)) (Math|Float|Floor (* prev 20.0))))\n    (bind pjs (Actor|GetAllActorsOfClass "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectileBase.BP_ShooterProjectileBase_C"))\n    (Development|PrintString :InString (Utilities|String|Append "CLIPPROJ n=" (Utilities|String|Append (Utilities|String|ToString(Integer) (Utilities|Array|Length pjs)) (Utilities|String|Append " at=" (Utilities|String|ToString(Vector) (select (> (Utilities|Array|Length pjs) 0) (Transformation|GetActorLocation (Utilities|Array|Get(acopy) pjs 0)) (Math|Vector|MakeVector 0.0 0.0 0.0)))))) :bPrintToScreen false :bPrintToLog true))',
        # Q: our own city - three stops on the new roads with a high slow-turning camera
        "  " + at(158.7, '(bind arm9 (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent"))\n      (Class|SpringArmComponent|SetTargetArmLength :self arm9 :TargetArmLength 900.0)\n      (Class|SpringArmComponent|SetSocketOffset :self arm9 :SocketOffset (Math|Vector|MakeVector 0.0 0.0 380.0))'),
        "  " + at(158.8, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector -30000.0 -100000.0 1300.0))'),   # Sky Quarter
        "  " + at(160.8, '(Development|PrintString :InString (Utilities|String|Append "CLIPCITY Sky_Quarter " (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        "  " + at(165.0, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 10000.0 0.0 1300.0))'),   # Gully Bazaar
        "  " + at(167.0, '(Development|PrintString :InString (Utilities|String|Append "CLIPCITY Gully_Bazaar " (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        "  " + at(171.0, '(Transformation|SetActorLocation (Game|GetPlayerCharacter 0) (Math|Vector|MakeVector 102400.0 -90000.0 1300.0))'),   # Neel Marine Drive
        "  " + at(173.0, '(Development|PrintString :InString (Utilities|String|Append "CLIPCITY Neel_Marine_Drive " (Utilities|String|ToString(Vector) (Transformation|GetActorLocation (Game|GetPlayerCharacter 0)))) :bPrintToScreen false :bPrintToLog true)'),
        "  " + between(158.8, 176.0, '(Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotator 0.0 -12.0 (* t 22.0)))'),
        # driving diagnostics every 0.25 s
        "  " + "(if (and (and (> t 22.0) (< t 31.0)) (!= (Math|Float|Floor (* t 4.0)) (Math|Float|Floor (* prev 4.0))))\n      " + DIAG + ")",
        "  (if %s\n      (Development|ExecuteConsoleCommand :Command \"Shot\"))" % rec,
        "  " + at(END, '(Development|ExecuteConsoleCommand :Command "quit")'),
        "  (Variables|Default|SetAutoPrev t))",
    ]
    return "\n".join(lines)


def install():
    from editor_toolset.toolsets.blueprint import BlueprintTools as B
    bp = unreal.load_asset("/Game/Lumen/BP_DriveManager")
    have = [str(v) for v in B.list_variables(bp)]
    for name, typ in (("ClipT", "bool"), ("AutoRun", "bool")):
        if name not in have:
            B.add_variable(bp, name, typ)
    graphs = {g.get_name(): g for g in B.list_graphs(bp)}
    if "ClipStep" not in graphs:
        B.add_function_graph(bp, "ClipStep")
        graphs = {g.get_name(): g for g in B.list_graphs(bp)}
    g = graphs["ClipStep"]
    ns = B.find_nodes(g, "", None, False)
    for n, i in zip(ns, B.get_node_infos(ns)):
        if "FunctionEntry" in str(i.get_editor_property("node")) or "FunctionResult" in str(i.get_editor_property("node")):
            continue
        B.delete_node(n)
    B.write_graph_dsl(g, build())
    B.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    return str(bp.get_editor_property("status"))
