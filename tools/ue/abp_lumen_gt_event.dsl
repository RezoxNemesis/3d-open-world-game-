; ABP_LumenGT event graph: read the car's door/hood/trunk angles (degrees, set by gameplay) and its steering input,
; turn them into the bone rotators the AnimGraph's Transform(Modify)Bone nodes apply (all hinges rotate in pitch,
; measured in tools/ue/car_drive.py: + opens the left doors, the hood and reclines; - opens the right doors and the trunk).
(event EventBlueprintUpdateAnimation (DeltaTimeX)
  (bind car (Utilities|Casting|CastToBP_LumenGT :Object (Animation|TryGetPawnOwner))
    (:then
      (Variables|Default|SetRDoorFrontL (Math|Rotator|MakeRotator 0.0 (Class|BPLumenGT|GetDoorFL car) 0.0))
      (Variables|Default|SetRDoorFrontR (Math|Rotator|MakeRotator 0.0 (- (Class|BPLumenGT|GetDoorFR car)) 0.0))
      (Variables|Default|SetRDoorRearL (Math|Rotator|MakeRotator 0.0 (Class|BPLumenGT|GetDoorRL car) 0.0))
      (Variables|Default|SetRDoorRearR (Math|Rotator|MakeRotator 0.0 (- (Class|BPLumenGT|GetDoorRR car)) 0.0))
      (Variables|Default|SetRHood (Math|Rotator|MakeRotator 0.0 (Class|BPLumenGT|GetHood car) 0.0))
      (Variables|Default|SetRTrunk (Math|Rotator|MakeRotator 0.0 (- (Class|BPLumenGT|GetTrunk car)) 0.0))
      (bind mv (Actor|GetComponentByClass car "/Script/ChaosVehicles.ChaosWheeledVehicleMovementComponent"))
      (Utilities|IsValid mv
        (:"Is Valid"
          (Variables|Default|SetRSteeringWheel (Math|Rotator|MakeRotator 0.0 (* (Game|Components|ChaosVehicleMovement|GetSteeringInput mv) 240.0) 0.0)))
        (:"Is Not Valid")))
    (:CastFailed)))
