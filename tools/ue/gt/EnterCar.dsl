; BP_DriveManager: getting in and out of the Lumen GT with the driver animation (tools/blender/car_anims.py).
; Phase 0 on foot / bike, 1 getting in (A_GT_Enter 3.9 s, door follows the hands), 2 driving, 3 getting out
; (A_GT_Enter played backwards).  Door angle  = 65 * ease((t-0.45)/0.55) * (1 - clamp((t-3.0)/0.4)^2)
;
; ---- fn EnterCar
(fn EnterCar ()
  (bind pc (Game|GetPlayerController 0))
  (bind pawn (Variables|Default|GetDriver))
  (bind car (Variables|Default|GetTarget))
  ; the player's own third-person camera stays on the hero while he gets in (no cut to a fixed car camera,
  ; which could end up inside a building or a parked car)
  (bind ch (Utilities|Casting|CastToCharacter :Object pawn)
    (:then
      (Variables|Default|SetDriver pawn)
      ; the hero's camera boom must not collide with the car he is climbing into (it collapsed into the cabin)
      (Class|SpringArmComponent|SetDoCollisionTest :self (Actor|GetComponentByClass pawn "/Script/Engine.SpringArmComponent") :bDoCollisionTest false)
      (Pawn|Components|CharacterMovement|DisableMovement :self (Class|Character|GetCharacterMovement :self ch))
      (Collision|SetActorEnableCollision :self pawn :bNewActorEnableCollision false)
      (Transformation|AttachActorToComponent :self pawn :Parent (Actor|GetComponentByClass car "/Script/Engine.SkeletalMeshComponent") :SocketName "None" :LocationRule "KeepWorld" :RotationRule "KeepWorld" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
      (Transformation|SetActorRelativeLocation :self pawn :NewRelativeLocation (Math|Vector|MakeVector 17.0 -39.0 44.1))
      (Transformation|SetActorRelativeRotation :self pawn :NewRelativeRotation (Math|Rotator|MakeRotator 0.0 0.0 0.0))
      (Components|Animation|PlayAnimation :self (Class|Character|GetMesh :self ch) :NewAnimToPlay "/Game/Lumen/Anims/A_GT_Enter.A_GT_Enter" :bLooping false)
      (Variables|Default|SetPhaseT 0.0)
      (Variables|Default|SetPhase 1))
    (:CastFailed)))
