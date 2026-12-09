; called every tick: advance getting in / out, move the driver door with the hands
(fn CarPhases (DeltaSeconds)
  (bind ph (Variables|Default|GetPhase))
  (if (or (== ph 1) (== ph 3))
    (Variables|Default|SetPhaseT (+ (Variables|Default|GetPhaseT) DeltaSeconds))
    (bind t (select (== ph 1) (Variables|Default|GetPhaseT) (- 3.9 (Variables|Default|GetPhaseT))))
    (bind u1 (Math|Float|Clamp(Float) (/ (- t 0.45) 0.55) 0.0 1.0))
    (bind u2 (Math|Float|Clamp(Float) (/ (- t 3.0) 0.4) 0.0 1.0))
    (bind ang (* (* 65.0 (* (* u1 u1) (- 3.0 (* 2.0 u1)))) (- 1.0 (* u2 u2))))
    (if (>= (Variables|Default|GetPhaseT) 3.9)
      (if (== ph 1)
        (CallFunction|SeatDriver)
        (else
          (CallFunction|LeaveCar))))
    (bind gt (Utilities|Casting|CastToBP_LumenGT :Object (Variables|Default|GetTarget))
      (:then
        (Class|BPLumenGT|SetDoorFL :self gt :DoorFL ang))
      (:CastFailed))))
