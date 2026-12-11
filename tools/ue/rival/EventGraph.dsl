; BP_Rival (tools/ue/rival_ue.py): Zoya's red car in the Marine Drive race. Not a physics car: it glides along Route (a
; point every 25 m, its own lane each way, ground height baked in) while BP_Mission's race clock runs (RaceEnd > 0).
; Pace: Base cm/s, rubber-banded against the player (up to +35 % when he is ahead, down to -30 % when he is far
; behind) so the race stays close. Done when it reaches the last point: BP_Mission then fails the race.
; BP_Mission resets it (I 0, Frac 0, Done false, at Route[0]) when the race starts or restarts.
; -racetest: the view rides with Zoya (camera "Cam" on a spring arm behind the car), a screenshot and a log line every 3 s.
(event EventBeginPlay
  (if (Utilities|HasLaunchOption "racetest")
    (Utilities|FlowControl|Delay 9.0)
    (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget self :BlendTime 0.0)))
(event EventTick (DeltaSeconds)
  (bind ms (Actor|GetActorOfClass "/Game/Lumen/BP_Mission.BP_Mission_C"))
  (bind n (Utilities|Array|Length (Variables|Default|GetRoute)))
  (if (and (> (Class|BPMission|GetRaceEnd :self ms) 0.0) (and (not (Variables|Default|GetDone)) (> n 1)))
    (bind i (Variables|Default|GetI))
    (bind p0 (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) (Math|Integer|Min(Integer) i (- n 1))))
    (bind p1 (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) (Math|Integer|Min(Integer) (+ i 1) (- n 1))))
    (bind seg (- p1 p0))
    (bind sl (Math|Float|Max(Float) (Math|Vector|VectorLength seg) 1.0))
    (bind dir (Math|Vector|Normalize seg))
    (bind me (Transformation|GetActorLocation))
    (bind tp (- (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) me))
    (bind dist (Math|Vector|VectorLength tp))
    (bind ahead (> (Math|Vector|DotProduct tp dir) 0.0))
    (bind band (select ahead (Math|Float|Clamp(Float) (+ 1.0 (/ dist 30000.0)) 1.0 1.35)
                             (Math|Float|Clamp(Float) (- 1.0 (/ dist 40000.0)) 0.7 1.0)))
    (bind fr (+ (Variables|Default|GetFrac) (/ (* (* (Variables|Default|GetBase) band) DeltaSeconds) sl)))
    (if (>= fr 1.0)
      (Variables|Default|SetI (+ i 1))
      (Variables|Default|SetFrac (- fr 1.0))
      (if (>= (+ i 2) n)
        (Variables|Default|SetDone true))
      (else
        (Variables|Default|SetFrac fr)))
    (Transformation|SetActorLocation :NewLocation (+ p0 (* seg (Variables|Default|GetFrac))) :bSweep false :bTeleport true)
    (if (and (Utilities|HasLaunchOption "racetest") (> (Utilities|Time|GetGameTimeinSeconds) (+ (Variables|Default|GetShotT) 3.0)))
      (Variables|Default|SetShotT (Utilities|Time|GetGameTimeinSeconds))
      (Development|PrintString :InString (Utilities|String|Append "RIVAL i=" (Utilities|String|Append (Utilities|String|ToString(Integer) i) (Utilities|String|Append " band=" (Utilities|String|ToString(Float) band)))) :bPrintToScreen false :bPrintToLog true)
      (Development|ExecuteConsoleCommand :Command "HighResShot 1280x720"))
    (Transformation|SetActorRotation :NewRotation (Math|Interpolation|RInterpTo :Current (Transformation|GetActorRotation)
      :Target (Math|Rotator|MakeRotator 0.0 0.0 (Math|Trig|Atan2(Degrees) (.y dir) (.x dir))) :DeltaTime DeltaSeconds :InterpSpeed 5.0))))
