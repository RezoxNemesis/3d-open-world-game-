; diving: while swimming, Space rises and C (or Left Ctrl) dives; holding dive makes the hero neutrally buoyant so he
; can go down (he floats up again when let go). Under the surface the camera sees through a blue underwater
; post-process (PPV_Underwater, weight 0/1 from the camera height) and a breath meter runs down: 30 s of air, then
; 8 damage a second until he surfaces. Breath refills at the surface. (BreathLeft is read by the HUD.)
(fn Dive ()
  (bind pc (Game|GetPlayerController 0))
  (bind hc (Game|GetPlayerCharacter 0))
  (Utilities|IsValid hc
    (:"Is Valid"
      (bind cm (Class|Character|GetCharacterMovement hc))
      (bind sw (Movement|IsSwimming cm))
      (bind down (or (or (Game|Player|IsInputKeyDown pc "C") (Game|Player|IsInputKeyDown pc "LeftControl")) (Utilities|HasLaunchOption "clipdive")))
      (bind up (Game|Player|IsInputKeyDown pc "SpaceBar"))
      (Class|CharacterMovementComponent|SetBuoyancy :self cm :Buoyancy (select (and sw down) 0.98 1.25))
      (if (and sw down)
        (Pawn|Input|AddMovementInput :self hc :WorldDirection (Math|Vector|MakeVector 0.0 0.0 -1.0) :ScaleValue 1.0))
      (if (and sw up)
        (Pawn|Input|AddMovementInput :self hc :WorldDirection (Math|Vector|MakeVector 0.0 0.0 1.0) :ScaleValue 1.0))
      ; under water: camera below the surface -> blue view; head below the surface -> breath runs down
      (bind camz (.z (Camera|GetCameraLocation (Game|GetPlayerCameraManager 0))))
      (Class|PostProcessVolume|SetBlendWeight :self (Utilities|Array|Get(acopy) (Actor|GetAllActorsOfClassWithTag :ActorClass "/Script/Engine.PostProcessVolume" :Tag "Underwater") 0) :BlendWeight (select (< camz -15.0) 1.0 0.0))
      (bind under (and sw (< (.z (Transformation|GetActorLocation hc)) -110.0)))
      (bind dt (Utilities|Time|GetWorldDeltaSeconds))
      (Variables|Default|SetBreathLeft (Math|Float|Clamp(Float) (+ (Variables|Default|GetBreathLeft) (select under (* dt -1.0) (* dt 6.0))) 0.0 30.0))
      (if (and under (<= (Variables|Default|GetBreathLeft) 0.0))
        (if (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetNextGasp))
          (Variables|Default|SetNextGasp (+ (Utilities|Time|GetGameTimeinSeconds) 1.0))
          (Game|Damage|ApplyDamage :DamagedActor hc :BaseDamage 8.0 :EventInstigator pc :DamageCauser hc))))
    (:"Is Not Valid")))
