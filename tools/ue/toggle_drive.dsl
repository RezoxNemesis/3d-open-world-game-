(fn ToggleDrive ()
  (bind pc (Game|GetPlayerController 0))
  (bind pawn (Pawn|GetControlledPawn pc))
  (bind sub (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc))
  (bind drv (Variables|Default|GetDriver))
  (Utilities|IsValid drv
    (:"Is Valid"
      (Transformation|DetachFromActor :self drv :LocationRule "KeepWorld" :RotationRule "KeepWorld" :ScaleRule "KeepWorld")
      (Transformation|SetActorLocation drv (+ (Transformation|GetActorLocation pawn) (+ (* (Transformation|GetActorRightVector pawn) -160.0) (Math|Vector|MakeVector 0.0 0.0 60.0))))
      (Transformation|SetActorRotation :self drv :NewRotation (Math|Rotator|MakeRotfromX (* (Transformation|GetActorForwardVector pawn) (Math|Vector|MakeVector 1.0 1.0 0.0))))
      (Rendering|SetActorHiddenInGame :self drv :bNewHidden false)
      (Collision|SetActorEnableCollision drv true)
      (Input|RemoveMappingContext sub "/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default" "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=False,bNotifyUserSettings=False)")
      (Input|RemoveMappingContext sub "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook" "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=False,bNotifyUserSettings=False)")
      (Pawn|Possess pc drv)
      (Variables|Default|SetDriver 0)
      (bind ch (Utilities|Casting|CastToCharacter :Object drv)
        (:then
          (Pawn|Components|CharacterMovement|SetMovementMode :self (Class|Character|GetCharacterMovement ch) :NewMovementMode "MOVE_Walking")
          ; the ride pose was a single-node animation: switch the mesh back to its animation blueprint
          (Components|Animation|SetAnimationMode :self (Class|Character|GetMesh ch) :InAnimationMode "AnimationBlueprint")
          (Components|SkeletalMesh|SetAnimInstanceClass :self (Class|Character|GetMesh ch) :NewClass "/Game/Variant_Combat/Anims/ABP_Manny_Combat.ABP_Manny_Combat_C"))
        (:CastFailed)))
    (:"Is Not Valid"
      (Variables|Default|SetTarget 0)
      (Variables|Default|SetBest 600.0)
      (bind cars (Actor|GetAllActorsOfClass "/Game/VehicleTemplate/Blueprints/BP_VehicleAdvPawnBase.BP_VehicleAdvPawnBase_C"))
      (for car cars
        (if (< (Transformation|GetDistanceTo pawn car) (Variables|Default|GetBest))
          (Variables|Default|SetBest (Transformation|GetDistanceTo pawn car))
          (bind vp (Utilities|Casting|CastToPawn car))
          (Variables|Default|SetTarget vp)))
      (Utilities|IsValid (Variables|Default|GetTarget)
        (:"Is Valid"
          (Variables|Default|SetDriver pawn)
          (Collision|SetActorEnableCollision (Variables|Default|GetDriver) false)
          (Pawn|Possess pc (Variables|Default|GetTarget))
          (Input|AddMappingContext sub "/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default" 1 "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=False,bNotifyUserSettings=False)")
          (Input|AddMappingContext sub "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook" 1 "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=False,bNotifyUserSettings=False)")
          (bind bike (Utilities|Casting|CastToBP_Motorbike :Object (Variables|Default|GetTarget))
            (:then
              (Transformation|AttachActorToComponent :self (Variables|Default|GetDriver) :Parent (Class|BPMotorbike|GetLean bike) :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
              (Transformation|SetActorRelativeLocation :self (Variables|Default|GetDriver) :NewRelativeLocation (Math|Vector|MakeVector -31.3 0.0 94.3))
              (Transformation|SetActorRelativeRotation :self (Variables|Default|GetDriver) :NewRelativeRotation (Math|Rotator|MakeRotator 0.0 0.0 0.0))
              (bind hc (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
                (:then
                  (Pawn|Components|CharacterMovement|DisableMovement :self (Class|Character|GetCharacterMovement hc))
                  (Components|Animation|PlayAnimation :self (Class|Character|GetMesh hc) :NewAnimToPlay "/Game/Lumen/Anims/A_Ride.A_Ride" :bLooping true))
                (:CastFailed)))
            (:CastFailed
              (Rendering|SetActorHiddenInGame :self (Variables|Default|GetDriver) :bNewHidden true))))
        (:"Is Not Valid")))))
