(fn ToggleDrive ()
  (bind pc (Game|GetPlayerController 0))
  (bind pawn (Pawn|GetControlledPawn :self pc))
  (bind sub (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem pc))
  (bind ph (Variables|Default|GetPhase))
  (if (== ph 2)
    (CallFunction|ExitCar)
    (elif (== ph 0)
      (bind drv (Variables|Default|GetDriver))
      (Utilities|IsValid drv
        (:"Is Valid"
          ; getting off the motorbike
          (Transformation|DetachFromActor :self drv :LocationRule "KeepWorld" :RotationRule "KeepWorld" :ScaleRule "KeepWorld")
          (Transformation|SetActorLocation :self drv :NewLocation (+ (Transformation|GetActorLocation pawn) (+ (* (Transformation|GetActorRightVector pawn) -160.0) (Math|Vector|MakeVector 0.0 0.0 60.0))))
          (Transformation|SetActorRotation :self drv :NewRotation (Math|Rotator|MakeRotfromX (* (Transformation|GetActorForwardVector pawn) (Math|Vector|MakeVector 1.0 1.0 0.0))))
          (Rendering|SetActorHiddenInGame :self drv :bNewHidden false)
          (Collision|SetActorEnableCollision :self drv :bNewActorEnableCollision true)
          (Input|RemoveMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default")
          (Input|RemoveMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook")
          (Pawn|Possess :self pc :InPawn drv)
          ; (Driver is cleared at the end: drv is a getter read where it is used, so clearing it here made the cast
          ; below fail - he kept the riding pose and no walking movement after every bike ride, Dec 2026)
          (bind ch (Utilities|Casting|CastToCharacter :Object drv)
            (:then
              (Pawn|Components|CharacterMovement|SetMovementMode :self (Class|Character|GetCharacterMovement :self ch) :NewMovementMode "MOVE_Walking")
              ; the riding pose is a slot montage: stop it (setting the same anim class again does not reset the
              ; instance, so without this he stood in the riding pose after getting off the bike)
              (Animation|Montage|StopSlotAnimation :self (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self ch)) :InBlendOutTime 0.15 :SlotNodeName "DefaultSlot")
              ; and a fresh anim instance: single-node mode and back re-creates it (the pose still stuck in tests)
              (Components|Animation|SetAnimationMode :self (Class|Character|GetMesh :self ch) :InAnimationMode "AnimationSingleNode")
              (Components|Animation|SetAnimationMode :self (Class|Character|GetMesh :self ch) :InAnimationMode "AnimationBlueprint")
              (Components|SkeletalMesh|SetAnimInstanceClass :self (Class|Character|GetMesh :self ch) :NewClass "/Game/Lumen/Hero/MH/ABP_Hero_Combat_MH.ABP_Hero_Combat_MH_C")
              (Variables|Default|SetDriver))
            (:CastFailed
              (Variables|Default|SetDriver))))
        (:"Is Not Valid"
          (Variables|Default|SetTarget)
          (Variables|Default|SetBest 600.0)
          ; standing at a door: F is the door's (BP_Door toggles itself), so no car or boat is picked
          (for dr (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/House/BP_Door.BP_Door_C")
            (if (< (Transformation|GetDistanceTo :self pawn :OtherActor dr) 230.0)
              (Variables|Default|SetBest 0.0)))
          (for sh (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/Koliwada/BP_Shutter.BP_Shutter_C")
            (if (< (Transformation|GetDistanceTo :self pawn :OtherActor sh) 330.0)
              (Variables|Default|SetBest 0.0)))
          (bind cars (Actor|GetAllActorsOfClass :ActorClass "/Game/VehicleTemplate/Blueprints/BP_VehicleAdvPawnBase.BP_VehicleAdvPawnBase_C"))
          (for car cars
            (if (< (Transformation|GetDistanceTo :self pawn :OtherActor car) (Variables|Default|GetBest))
              (Variables|Default|SetBest (Transformation|GetDistanceTo :self pawn :OtherActor car))
              (bind vp (Utilities|Casting|CastToPawn :Object car)
                (:then (Variables|Default|SetTarget vp))
                (:CastFailed))))
          ; boats too: the nearest moored boat within 6 m (stepping aboard from the quay or swimming up to it)
          (for boat (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/Boats/BP_Boat.BP_Boat_C")
            (if (< (Transformation|GetDistanceTo :self pawn :OtherActor boat) (Variables|Default|GetBest))
              (Variables|Default|SetBest (Transformation|GetDistanceTo :self pawn :OtherActor boat))
              (bind bp2 (Utilities|Casting|CastToPawn :Object boat)
                (:then (Variables|Default|SetTarget bp2))
                (:CastFailed))))
          (Utilities|IsValid (Variables|Default|GetTarget)
            (:"Is Valid"
              (bind gt (Utilities|Casting|CastToBP_LumenGT :Object (Variables|Default|GetTarget))
                (:then
                  (Variables|Default|SetDriver pawn)
                  (Variables|Default|SetPhaseT 0.0)
                  (Variables|Default|SetPhase 4))
                (:CastFailed
                  (Variables|Default|SetDriver pawn)
                  (Collision|SetActorEnableCollision :self pawn :bNewActorEnableCollision false)
                  (Pawn|Possess :self pc :InPawn (Variables|Default|GetTarget))
                  (Input|AddMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_Default.IMC_Vehicle_Default" :Priority 1)
                  (Input|AddMappingContext :self sub :MappingContext "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook" :Priority 1)
                  (bind bike (Utilities|Casting|CastToBP_Motorbike :Object (Variables|Default|GetTarget))
                    (:then
                      (Transformation|AttachActorToComponent :self (Variables|Default|GetDriver) :Parent (Class|BPMotorbike|GetLean :self bike) :SocketName "None" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
                      (Transformation|SetActorRelativeLocation :self (Variables|Default|GetDriver) :NewRelativeLocation (Math|Vector|MakeVector -31.3 0.0 94.3))
                      (Transformation|SetActorRelativeRotation :self (Variables|Default|GetDriver) :NewRelativeRotation (Math|Rotator|MakeRotator 0.0 0.0 0.0))
                      (bind hc (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
                        (:then
                          (Pawn|Components|CharacterMovement|DisableMovement :self (Class|Character|GetCharacterMovement :self hc))
                          ; the riding pose plays in the anim graph's slot, so the hand IK at the end of the graph puts the
                          ; hands on the grips (set every tick in EventTick)
                          (Animation|Montage|PlaySlotAnimationasDynamicMontage :self (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self hc)) :Asset "/Game/Lumen/Anims/A_Ride.A_Ride" :SlotNodeName "DefaultSlot" :BlendInTime 0.2 :BlendOutTime 0.0 :LoopCount 100000))
                        (:CastFailed)))
                    (:CastFailed
                      (bind boat2 (Utilities|Casting|CastToBP_Boat :Object (Variables|Default|GetTarget))
                        (:then
                          ; on a boat the skipper stands on deck just ahead of the wheelhouse
                          (Transformation|AttachActorToComponent :self (Variables|Default|GetDriver) :Parent (Class|BPBoat|GetBody :self boat2) :SocketName "None" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
                          (Transformation|SetActorRelativeLocation :self (Variables|Default|GetDriver) :NewRelativeLocation (Math|Vector|MakeVector -170.0 0.0 168.0))
                          (Transformation|SetActorRelativeRotation :self (Variables|Default|GetDriver) :NewRelativeRotation (Math|Rotator|MakeRotator 0.0 0.0 0.0))
                          (bind hc2 (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
                            (:then (Pawn|Components|CharacterMovement|DisableMovement :self (Class|Character|GetCharacterMovement :self hc2)))
                            (:CastFailed)))
                        (:CastFailed
                          (Rendering|SetActorHiddenInGame :self (Variables|Default|GetDriver) :bNewHidden true))))))))
            (:"Is Not Valid")))))))
