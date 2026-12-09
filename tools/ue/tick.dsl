(event EventTick (DeltaSeconds)
  (if (Variables|Default|GetAutoT)
    (CallFunction|AutoStep))
  (bind pc (Game|GetPlayerController 0))
  (bind veh (Pawn|GetControlledPawn pc))
  (if (Variables|Default|GetPerf)
    (Pawn|Input|AddControllerYawInput veh 0.35))
  (if (Game|Player|WasInputKeyJustPressed pc "F")
    (CallFunction|ToggleDrive))
  (bind ch (Utilities|Casting|CastToCharacter :Object veh)
    (:then
      (Class|CharacterMovementComponent|SetMaxWalkSpeed :self (Class|Character|GetCharacterMovement ch) :MaxWalkSpeed (Math|Float|SelectFloat 760.0 400.0 (Game|Player|IsInputKeyDown pc "LeftShift"))))
    (:CastFailed
      (bind mv (Actor|GetComponentbyClass :self veh :ComponentClass "/Script/ChaosVehicles.ChaosWheeledVehicleMovementComponent"))
      (Utilities|IsValid mv
        (:"Is Valid"
          (bind ang (* (Game|Components|ChaosVehicleMovement|GetSteeringInput :self mv) 130.0))
          (bind ax (Math|Vector|MakeVector -0.922 0.0 0.387))
          (bind rot (Math|Rotator|MakeRotfromXZ (Math|Vector|RotateVectorAroundAxis (Math|Vector|MakeVector 1.0 0.0 0.0) ang ax) (Math|Vector|RotateVectorAroundAxis (Math|Vector|MakeVector 0.0 0.0 1.0) ang ax)))
          (for c (Actor|GetComponentsbyTag :self veh :ComponentClass "/Script/Engine.SceneComponent" :Tag "SteerWheel")
            (Transformation|SetRelativeRotation :self c :NewRotation rot)))
        (:"Is Not Valid")))))
