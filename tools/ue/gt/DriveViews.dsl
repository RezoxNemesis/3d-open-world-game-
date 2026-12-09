; while driving the GT: V cycles chase / cockpit / hood, holding C looks behind (cockpit: head over the right
; shoulder with the look-back pose; chase and hood: the rear camera).  Cockpit hides the driver's head.
(fn DriveViews ()
  (bind pc (Game|GetPlayerController 0))
  (bind car (Variables|Default|GetTarget))
  (if (Game|Player|WasInputKeyJustPressed :self pc :Key "V")
    (Variables|Default|SetCamMode (select (>= (Variables|Default|GetCamMode) 2) 0 (+ (Variables|Default|GetCamMode) 1))))
  (bind back (or (Game|Player|IsInputKeyDown :self pc :Key "C") (Variables|Default|GetAutoBack)))
  (bind mode (Variables|Default|GetCamMode))
  (bind want (select back (select (== mode 1) "CockpitCam" "RearCam") (select (== mode 0) "ChaseCam" (select (== mode 1) "CockpitCam" "HoodCam"))))
  (for cam (Actor|GetComponentsByClass car "/Script/Engine.CameraComponent")
    (Components|Activation|SetActive :self cam :bNewActive (Components|ComponentHasTag :self cam :Tag want) :bReset false))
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
          (Components|Animation|PlayAnimation :self (Class|Character|GetMesh :self ch) :NewAnimToPlay "/Game/Lumen/Anims/A_GT_LookBack.A_GT_LookBack" :bLooping true)
          (else
            (Components|Animation|PlayAnimation :self (Class|Character|GetMesh :self ch) :NewAnimToPlay "/Game/Lumen/Anims/A_GT_Sit.A_GT_Sit" :bLooping true))))
      (:CastFailed)))
  (bind dc (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
    (:then
      (if (== mode 1)
        (Components|SkinnedMesh|HideBoneByName :self (Class|Character|GetMesh :self dc) :BoneName "neck_01" :PhysBodyOption "PBO_None")
        ; the eyes follow the driver's real neck (the hidden head bone collapses onto it) (the MetaHuman sits taller than the mannequin the seat was built for)
        (if (not back)
          (bind hp (Transformation|GetSocketLocation :self (Class|Character|GetMesh :self dc) :InSocketName "neck_01"))
          (for cam2 (Actor|GetComponentsByTag car "/Script/Engine.CameraComponent" "CockpitCam")
            (Transformation|SetWorldLocationAndRotation :self cam2
              :NewLocation (+ hp (+ (* (Transformation|GetActorForwardVector :self car) 9.0) (* (Transformation|GetActorUpVector :self car) 21.0)))
              :NewRotation (Math|Rotator|CombineRotators (Math|Rotator|MakeRotator 0.0 -8.0 0.0) (Transformation|GetActorRotation :self car))
              :bSweep false :bTeleport true)))
        (else
          (Components|SkinnedMesh|UnHideBoneByName :self (Class|Character|GetMesh :self dc) :BoneName "neck_01"))))
    (:CastFailed)))
