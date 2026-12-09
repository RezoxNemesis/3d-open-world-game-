; F while driving the GT: stop, give control back to the driver and play the getting-in animation backwards
(fn ExitCar ()
  (bind pc (Game|GetPlayerController 0))
  (bind sub (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc))
  (bind car (Variables|Default|GetTarget))
  (bind mv (Actor|GetComponentByClass car "/Script/ChaosVehicles.ChaosWheeledVehicleMovementComponent"))
  (Utilities|IsValid mv
    (:"Is Valid"
      (Game|Components|ChaosVehicleMovement|SetThrottleInput :self mv :Throttle 0.0)
      (Game|Components|ChaosVehicleMovement|SetHandbrakeInput :self mv :bNewHandbrake true))
    (:"Is Not Valid"))
  (Input|RemoveMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default")
  (Input|RemoveMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook")
  (Pawn|Possess :self pc :InPawn (Variables|Default|GetDriver))
  (bind ch (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
    (:then
      (bind mesh (Class|Character|GetMesh :self ch))
      (Components|Animation|PlayAnimation :self mesh :NewAnimToPlay "/Game/Lumen/Anims/A_GT_Enter.A_GT_Enter" :bLooping false)
      (Components|Animation|SetPosition :self mesh :InPos 3.9 :bFireNotifies false)
      (Components|Animation|SetPlayRate :self mesh :Rate -1.0))
    (:CastFailed))
  (Variables|Default|SetPhaseT 0.0)
  (Variables|Default|SetPhase 3))
