; BP_Boat: a drivable boat on the open sea (the sea surface is at z 0). Not a physics vehicle: it glides on the water
; with its own handling - throttle builds speed slowly and the hull coasts when you let go, the rudder only bites when
; the boat moves (reversed when going astern), the bow lifts with speed and leans into turns, and it rocks on the
; swell even at rest. A sphere sweep ahead stops it against quay walls and other boats (bounces back a little).
; Driven when possessed (F next to it, through BP_DriveManager's ToggleDrive): W/S throttle, A/D rudder.
(event EventBeginPlay
  (Variables|Default|SetYaw (.yaw (Transformation|GetActorRotation)))
  (Variables|Default|SetEng (Audio|SpawnSoundAttached :Sound "/Game/Lumen/Audio/S_Engine_Traffic.S_Engine_Traffic" :AttachToComponent (Variables|Default|GetBody)
    :VolumeMultiplier 0.5 :PitchMultiplier 0.6 :AttenuationSettings "/Game/Lumen/Audio/SA_Engine.SA_Engine" :bAutoDestroy false)))

(event EventTick (DeltaSeconds)
  (bind dt (Math|Float|Min(Float) DeltaSeconds 0.05))
  (bind pc (Game|GetPlayerController 0))
  (bind drive (Pawn|IsPlayerControlled))
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  ; (-clipboat test shots: full throttle with slow weaving)
  (bind auto (Utilities|HasLaunchOption "clipboat"))
  (bind thr (select drive (select auto 1.0 (- (select (Game|Player|IsInputKeyDown pc "W") 1.0 0.0) (select (Game|Player|IsInputKeyDown pc "S") 1.0 0.0))) 0.0))
  (bind st (select drive (select auto (* (Math|Trig|Sin(Radians) (* now 0.6)) 0.7) (- (select (Game|Player|IsInputKeyDown pc "D") 1.0 0.0) (select (Game|Player|IsInputKeyDown pc "A") 1.0 0.0))) 0.0))
  ; speed: up to 15 m/s (54 km/h) ahead, 7 m/s astern; water drag when coasting
  (bind spd (Variables|Default|GetSpd))
  (bind want (select (> thr 0.0) (* thr 1500.0) (* thr 600.0)))
  (Variables|Default|SetSpd (+ spd (Math|Float|Clamp(Float) (- want spd) (* -900.0 dt) (* (select (> thr 0.0) 520.0 380.0) dt))))
  (bind v (Variables|Default|GetSpd))
  (bind grip (Math|Float|Clamp(Float) (/ (Math|Float|Absolute(Float) v) 500.0) 0.2 1.0))
  (Variables|Default|SetYaw (+ (Variables|Default|GetYaw) (* (* (* st 36.0) dt) (* grip (select (< v -20.0) -1.0 1.0)))))
  (bind yaw (Variables|Default|GetYaw))
  (bind pos (Transformation|GetActorLocation))
  (bind fwd (Math|Vector|MakeVector (Math|Trig|Cos(Degrees) yaw) (Math|Trig|Sin(Degrees) yaw) 0.0))
  (bind np (+ (Math|Vector|MakeVector (.x pos) (.y pos) (* (Math|Trig|Sin(Radians) (* now 1.1)) 9.0)) (* fwd (* v dt))))
  (bind (oh blocked) (Collision|SphereTraceByChannel
    :Start (+ pos (Math|Vector|MakeVector 0.0 0.0 120.0))
    :End (+ np (+ (* fwd (select (< v 0.0) -480.0 480.0)) (Math|Vector|MakeVector 0.0 0.0 120.0)))
    :Radius 130.0 :TraceChannel "TraceTypeQuery1"))
  (if (and blocked (> (Math|Float|Absolute(Float) v) 30.0))
    (Variables|Default|SetSpd (* v -0.25))
    (else
      (Transformation|SetActorLocationAndRotation :NewLocation np
        :NewRotation (Math|Rotator|MakeRotator
          (+ (* (* st (/ v 1500.0)) -7.0) (* (Math|Trig|Sin(Radians) (+ (* now 0.9) 1.0)) 1.8))
          (+ (* (/ v 1500.0) 4.5) (* (Math|Trig|Sin(Radians) (* now 1.3)) 1.1))
          yaw)
        :bSweep false :bTeleport false)))
  ; the wake lies flat on the sea (not tilted with the hull, whose bow lift would sink its far end), just behind the stern
  (Transformation|SetWorldLocationAndRotation :self (Variables|Default|GetWake)
    :NewLocation (Math|Vector|MakeVector (- (.x np) (* (.x fwd) 470.0)) (- (.y np) (* (.y fwd) 470.0)) 14.0)
    :NewRotation (Math|Rotator|MakeRotator 0.0 0.0 yaw) :bSweep false :bTeleport true)
  ; wake foam grows with speed
  (Rendering|Material|SetScalarParameterValueonMaterials :self (Variables|Default|GetWake) :ParameterName "Amount"
    :ParameterValue (Math|Float|Clamp(Float) (/ (Math|Float|Absolute(Float) (Variables|Default|GetSpd)) 1100.0) 0.0 0.85))
  ; engine note follows the speed
  (Utilities|IsValid (Variables|Default|GetEng)
    (:"Is Valid" (Audio|Components|Audio|SetPitchMultiplier :self (Variables|Default|GetEng) :NewPitchMultiplier (+ 0.55 (* (/ (Math|Float|Absolute(Float) v) 1500.0) 0.9))))
    (:"Is Not Valid")))
