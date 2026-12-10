; BP_Shutter: a shop's rolling shutter (actor origin = top-left of the shutter, the panel hangs 2.6 m below).
; F within 2.5 m of the shop front rolls it up into the box (Z scale shrinks to 4 %) or pulls it down again;
; the collision follows, so a closed shop is shut. -cliphouse opens every shutter 2.2 s in, for test clips.
(event EventBeginPlay
  (Variables|Default|SetLift 0.0))

(event EventTick (DeltaSeconds)
  (bind pc (Game|GetPlayerController 0))
  (bind f (Game|Player|IsInputKeyDown pc "F"))
  (bind hc (Game|GetPlayerCharacter 0))
  (bind mid (+ (Transformation|GetActorLocation) (+ (* (Transformation|GetActorRightVector) 168.0) (Math|Vector|MakeVector 0.0 0.0 -150.0))))
  (if (and f (select (Variables|Default|GetFPrev) false true))
    (if (< (Math|Vector|VectorLength (- (Transformation|GetActorLocation hc) mid)) 250.0)
      (Variables|Default|SetOpen (select (Variables|Default|GetOpen) false true))))
  (Variables|Default|SetFPrev f)
  (if (and (Utilities|HasLaunchOption "cliphouse") (> (Utilities|Time|GetGameTimeinSeconds) 2.2))
    (Variables|Default|SetOpen true))
  (Variables|Default|SetLift (Math|Interpolation|FInterpTo :Current (Variables|Default|GetLift)
    :Target (select (Variables|Default|GetOpen) 1.0 0.0) :DeltaTime DeltaSeconds :InterpSpeed 2.2))
  (Transformation|SetActorScale3D :NewScale3D (Math|Vector|MakeVector 1.0 1.0 (- 1.0 (* (Variables|Default|GetLift) 0.96)))))
