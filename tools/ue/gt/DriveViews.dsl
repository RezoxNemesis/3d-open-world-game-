; while driving the GT: V cycles chase / cockpit / hood, holding C looks behind (cockpit: head over the right
; shoulder with the look-back pose; chase and hood: the rear camera).  Cockpit hides the driver's head.
(fn DriveViews ()
  (bind pc (Game|GetPlayerController 0))
  (bind car (Variables|Default|GetTarget))
  (if (Game|Player|WasInputKeyJustPressed :self pc :Key "V")
    (Variables|Default|SetCamMode (select (>= (Variables|Default|GetCamMode) 2) 0 (+ (Variables|Default|GetCamMode) 1))))
  (bind back (or (Game|Player|IsInputKeyDown :self pc :Key "C") (Variables|Default|GetAutoBack)))
  (bind mode (Variables|Default|GetCamMode))
  (bind want (select back (select (== mode 1) "CockpitCam" "RearCam") (select (== mode 0) "ChaseCam" (select (== mode 1) "CockpitCam" (select (== mode 2) "HoodCam" "EntryCam")))))
  (for cam (Actor|GetComponentsByClass car "/Script/Engine.CameraComponent")
    (Components|Activation|SetActive :self cam :bNewActive (Components|ComponentHasTag :self cam :Tag want) :bReset false))
  ; chase camera: the field of view opens with speed (80 degrees in town, 94 flat out) for a real sense of speed
  (bind kmh0 (* (Math|Vector|VectorLength (Transformation|GetVelocity :self car)) 0.036))
  (for cam3 (Actor|GetComponentsByTag car "/Script/Engine.CameraComponent" "ChaseCam")
    (Camera|SetFieldOfView :self cam3 :InFieldOfView (+ 80.0 (* 14.0 (Math|Float|Clamp(Float) (/ (- kmh0 40.0) 160.0) 0.0 1.0)))))
  (for cam (Actor|GetComponentsByClass car "/Script/Engine.CameraComponent")
    (if (Components|ComponentHasTag :self cam :Tag "CockpitCam")
      (Transformation|SetRelativeLocationAndRotation :self cam
        :NewLocation (select (and back (== mode 1)) (Math|Vector|MakeVector 6.0 30.0 7.0) (Math|Vector|MakeVector 16.0 0.0 4.0))
        :NewRotation (Math|Rotator|MakeRotator 0.0 (select (and back (== mode 1)) -6.0 -9.0) (select (and back (== mode 1)) 160.0 0.0)) :bSweep false :bTeleport true)))
  (if (!= back (Variables|Default|GetWasBack))
    (Variables|Default|SetWasBack back)
    (bind ch (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
      (:then
        (if back
          (Components|Animation|SetAnimationMode :self (Class|Character|GetMesh :self ch) :InAnimationMode "AnimationBlueprint" :bForceInitAnimScriptInstance false)
      (Animation|Montage|PlaySlotAnimationasDynamicMontage :self (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self ch)) :Asset "/Game/Lumen/Anims/A_GT_LookBack.A_GT_LookBack" :SlotNodeName "DefaultSlot" :BlendInTime 0.0 :BlendOutTime 0.0 :LoopCount 100000)
          (else
            (Components|Animation|SetAnimationMode :self (Class|Character|GetMesh :self ch) :InAnimationMode "AnimationBlueprint" :bForceInitAnimScriptInstance false)
      (Animation|Montage|PlaySlotAnimationasDynamicMontage :self (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self ch)) :Asset "/Game/Lumen/Anims/A_GT_Sit.A_GT_Sit" :SlotNodeName "DefaultSlot" :BlendInTime 0.0 :BlendOutTime 0.0 :LoopCount 100000))))
      (:CastFailed)))
  (bind dc (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
    (:then
      (if (== mode 1)
        (Components|SkinnedMesh|HideBoneByName :self (Class|Character|GetMesh :self dc) :BoneName "neck_01" :PhysBodyOption "PBO_None")
        ; the eyes follow the driver's real neck (the hidden head bone collapses onto it) (the MetaHuman sits taller than the mannequin the seat was built for)
        ; eyes just in front of the driver's neck (the fixed car-space point put the camera above the roof), so the wheel,
        ; the hands and the A-pillars frame the road
        (if (not back)
          (for cam2 (Actor|GetComponentsByTag car "/Script/Engine.CameraComponent" "CockpitCam")
            (Transformation|SetWorldLocationAndRotation :self cam2
              :NewLocation (+ (Transformation|GetSocketLocation :self (Class|Character|GetMesh :self dc) :InSocketName "neck_01")
                              (+ (* (Transformation|GetActorForwardVector :self car) 7.0) (* (Transformation|GetActorUpVector :self car) 16.0)))
              :NewRotation (Math|Rotator|CombineRotators (Math|Rotator|MakeRotator 0.0 -11.0 0.0) (Transformation|GetActorRotation :self car))
              :bSweep false :bTeleport true)
            (Camera|SetFieldOfView :self cam2 :InFieldOfView 88.0)))
        (else
          (Components|SkinnedMesh|UnHideBoneByName :self (Class|Character|GetMesh :self dc) :BoneName "neck_01")))
      ; hands on the steering wheel rim at 10 and 2 (car-space points from tools/blender/car_anims.py wheel_point)
      (bind ai (Utilities|Casting|CastToABP_Hero_Combat_MH :Object (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self dc)))
        (:then
          (bind ct (Transformation|GetActorTransform :self car))
          ; rim points at 10 and 2 in car space (car_anims.py wheel_point; UE = Blender * 100 with Y flipped, no
          ; height offset - the +90 belongs to the capsule, not the car: that error held his hands up by the roof)
          (Class|ABPHeroCombatMH|SetWheelL :self ai :WheelL (Math|Transform|TransformLocation ct (Math|Vector|MakeVector 57.0 -54.0 66.0)))
          (Class|ABPHeroCombatMH|SetWheelR :self ai :WheelR (Math|Transform|TransformLocation ct (Math|Vector|MakeVector 57.0 -24.0 66.0)))
          (Class|ABPHeroCombatMH|SetHandIK :self ai :HandIK (select back 0.0 1.0))
          ; cockpit: the camera sits inside his head, so his face and hair are hidden from it
          (for gc (Actor|GetComponentsByClass dc "/Script/HairStrandsCore.GroomComponent")
            (Development|SetHiddeninGame :self gc :NewHidden (and (== mode 1) (not back))))
          (bind hero (Utilities|Casting|CastToBP_LumenHero :Object dc)
            (:then (Development|SetHiddeninGame :self (Class|BPLumenHero|GetMHFace :self hero) :NewHidden (and (== mode 1) (not back))))
            (:CastFailed)))
        (:CastFailed)))
    (:CastFailed)))
