; BP_Door: a hinged door leaf (actor origin = hinge). F within 2.3 m of the hinge opens / closes it; the leaf swings
; 100 degrees inward with an eased motion. (BP_DriveManager's ToggleDrive skips cars/boats while a door is that close.)
; -cliphouse opens it by itself 2.2 s into the game (clip take M, clip clock 116.8 s).
(event EventBeginPlay
  (Variables|Default|SetBaseYaw (.yaw (Transformation|GetActorRotation))))

(event EventTick (DeltaSeconds)
  (bind pc (Game|GetPlayerController 0))
  (bind f (Game|Player|IsInputKeyDown pc "F"))
  (bind hc (Game|GetPlayerCharacter 0))
  (if (and f (select (Variables|Default|GetFPrev) false true))
    (if (< (Transformation|GetDistanceTo :OtherActor hc) 230.0)
      (Variables|Default|SetOpen (select (Variables|Default|GetOpen) false true))))
  (Variables|Default|SetFPrev f)
  (if (and (Utilities|HasLaunchOption "cliphouse") (> (Utilities|Time|GetGameTimeinSeconds) 2.2))
    (Variables|Default|SetOpen true))
  (Variables|Default|SetAng (Math|Interpolation|FInterpTo :Current (Variables|Default|GetAng)
    :Target (select (Variables|Default|GetOpen) 100.0 0.0) :DeltaTime DeltaSeconds :InterpSpeed 4.0))
  (Transformation|SetActorRotation :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (+ (Variables|Default|GetBaseYaw) (Variables|Default|GetAng)))))
