; called every tick: advance getting in / out, move the driver door with the hands
(fn CarPhases (DeltaSeconds)
  (bind ph (Variables|Default|GetPhase))
  (if (== ph 2)
    (CallFunction|DriveViews))
  (if (== ph 4)
    ; walking up to the driver door before the get-in animation (max 4 s, then it starts wherever he is)
    (Variables|Default|SetPhaseT (+ (Variables|Default|GetPhaseT) DeltaSeconds))
    (bind hero (Variables|Default|GetDriver))
    (bind goal (Math|Transform|TransformLocation (Transformation|GetActorTransform (Variables|Default|GetTarget)) (Math|Vector|MakeVector -32.0 -140.0 0.0)))
    (bind d (- goal (Transformation|GetActorLocation hero)))
    (bind flat (Math|Vector|MakeVector (.x d) (.y d) 0.0))
    (if (or (< (Math|Vector|VectorLength flat) 35.0) (> (Variables|Default|GetPhaseT) 4.0))
      (CallFunction|EnterCar)
      (else
        (Pawn|Input|AddMovementInput :self hero :WorldDirection (Math|Vector|Normalize flat) :ScaleValue 1.0))))
  (if (or (== ph 1) (== ph 3))
    (Variables|Default|SetPhaseT (+ (Variables|Default|GetPhaseT) DeltaSeconds))
    (bind t (Variables|Default|GetPhaseT))
    ; door curves from tools/blender/car_anims.py: in = opened 0.45-1.05 s, pulled shut 2.9-3.3 s;
    ; out = pushed open 0.3-0.85 s, pushed shut 2.5-3.05 s (smoothstep both ways)
    (bind u1 (Math|Float|Clamp(Float) (/ (- t (select (== ph 1) 0.45 0.3)) (select (== ph 1) 0.6 0.55)) 0.0 1.0))
    (bind u2 (Math|Float|Clamp(Float) (/ (- t (select (== ph 1) 2.9 2.5)) (select (== ph 1) 0.4 0.55)) 0.0 1.0))
    (bind ang (* (* 65.0 (* (* u1 u1) (- 3.0 (* 2.0 u1)))) (select (== ph 1) (- 1.0 (* u2 u2)) (- 1.0 (* (* u2 u2) (- 3.0 (* 2.0 u2)))))))
    ; the MetaHuman is taller than the mannequin the seat was made for: he sinks 9 cm into the cushion and slides 8 cm
    ; forward (to reach the wheel) as he sits
    ; (getting in 1.9-2.6 s) and rises again as he stands up (getting out 0.9-1.6 s)
    (bind su (Math|Float|Clamp(Float) (select (== ph 1) (/ (- t 1.9) 0.7) (- 1.0 (/ (- t 0.9) 0.7))) 0.0 1.0))
    (Transformation|SetActorRelativeLocation :self (Variables|Default|GetDriver) :NewRelativeLocation (Math|Vector|MakeVector (+ 17.0 (* 8.0 (* (* su su) (- 3.0 (* 2.0 su))))) -39.0 (- 44.1 (* 9.1 (* (* su su) (- 3.0 (* 2.0 su)))))))
    (if (>= (Variables|Default|GetPhaseT) (select (== ph 1) 3.8 3.6))
      (if (== ph 1)
        (CallFunction|SeatDriver)
        (else
          (CallFunction|LeaveCar))))
    (bind gt (Utilities|Casting|CastToBP_LumenGT :Object (Variables|Default|GetTarget))
      (:then
        (Class|BPLumenGT|SetDoorFL :self gt :DoorFL ang))
      (:CastFailed))))
