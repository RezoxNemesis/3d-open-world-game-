; fall safety: whatever the player controls (on foot, car or bike) is put back on the last safe ground if it ever drops
; far below the city or the sea floor (a vehicle driven off a pier, a glitch through the ground). The safe spot is
; refreshed every second while the player is on solid ground in the city.
(fn FallSafe ()
  (bind pc (Game|GetPlayerController 0))
  (bind pw (Pawn|GetControlledPawn pc))
  (Utilities|IsValid pw
    (:"Is Valid"
      (bind loc (Transformation|GetActorLocation pw))
      (bind now (Utilities|Time|GetGameTimeinSeconds))
      (if (and (> (.z loc) 800.0) (> now (Variables|Default|GetNextSafe)))
        (Variables|Default|SetNextSafe (+ now 1.0))
        (bind vz (.z (Transformation|GetVelocity pw)))
        (if (and (< vz 150.0) (> vz -150.0))
          (Variables|Default|SetSafeX (.x loc))
          (Variables|Default|SetSafeY (.y loc))
          (Variables|Default|SetSafeZ (.z loc))))
      (if (and (< (.z loc) -2500.0) (> (Variables|Default|GetSafeZ) 800.0))
        (Transformation|SetActorLocationAndRotation :self pw :NewLocation (Math|Vector|MakeVector (Variables|Default|GetSafeX) (Variables|Default|GetSafeY) (+ (Variables|Default|GetSafeZ) 120.0)) :NewRotation (Math|Rotator|MakeRotator 0.0 0.0 (.yaw (Transformation|GetActorRotation pw))) :bSweep false :bTeleport true)
        (bind prim (Actor|GetComponentbyClass :self pw :ComponentClass "/Script/Engine.PrimitiveComponent"))
        (Physics|SetAllPhysicsLinearVelocity :self prim :NewVel (Math|Vector|MakeVector 0.0 0.0 0.0) :bAddToCurrent false)
        (Physics|SetAllPhysicsAngularVelocityinDegrees :self prim :NewAngVel (Math|Vector|MakeVector 0.0 0.0 0.0) :bAddToCurrent false)
        (bind mv (Actor|GetComponentbyClass :self pw :ComponentClass "/Script/Engine.CharacterMovementComponent"))
        (Utilities|IsValid mv
          (:"Is Valid" (Components|Movement|StopMovementImmediately :self mv))
          (:"Is Not Valid"))))
    (:"Is Not Valid")))
