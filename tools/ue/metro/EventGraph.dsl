; BP_MetroTrain (tools/ue/metro_ue.py): the Lumen Metro's three-coach train on the elevated line. Not physics: it glides
; along Route (a rail-top point every 5 m, ground height and the +Y track baked in by metro_ue) shuttling end to end,
; Speed cm/s, waiting Dwell s at each station distance in Stops and at both ends. People inside ride along (the coaches
; are movable bases). Mid / Fwd: the middle coach's floor centre and heading (BP_Mission spawns a fight along it).
; Run false holds the train where it is (Mission 12's emergency brake).
(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind n (Utilities|Array|Length (Variables|Default|GetRoute)))
  (if (> n 10)
    (bind len (* (Math|Conversions|ToFloat(Integer) (- n 1)) 500.0))
    (if (and (Variables|Default|GetRun) (> now (Variables|Default|GetWait)))
      (bind d0 (Variables|Default|GetDist))
      (bind d1 (+ d0 (* (* (Variables|Default|GetDir) (Variables|Default|GetSpeed)) DeltaSeconds)))
      (Variables|Default|SetDist d1)
      ; a station passed this tick: stop on it
      (for s (Variables|Default|GetStops)
        (if (> (* (- s d0) (- s d1)) -0.0001)
          (else
            (Variables|Default|SetDist s)
            (Variables|Default|SetWait (+ now (Variables|Default|GetDwell))))))
      ; the ends: wait and turn back
      (if (> (Variables|Default|GetDist) (- len 2500.0))
        (Variables|Default|SetDist (- len 2500.0))
        (Variables|Default|SetDir -1.0)
        (Variables|Default|SetWait (+ now (Variables|Default|GetDwell))))
      (if (< (Variables|Default|GetDist) 2500.0)
        (Variables|Default|SetDist 2500.0)
        (Variables|Default|SetDir 1.0)
        (Variables|Default|SetWait (+ now (Variables|Default|GetDwell)))))
    ; place the coaches: centres at Dist - 2180, Dist, Dist + 2180
    (for k (range 3)
      (bind cd (+ (Variables|Default|GetDist) (* (Math|Conversions|ToFloat(Integer) (- k 1)) 2180.0)))
      (bind fa (/ (Math|Float|Clamp(Float) (+ cd 800.0) 0.0 (- len 1.0)) 500.0))
      (bind ia (Math|Integer|Min(Integer) (Math|Float|Floor fa) (- n 2)))
      (bind pa (+ (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) ia)
                  (* (- (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) (+ ia 1)) (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) ia))
                     (- fa (Math|Conversions|ToFloat(Integer) ia)))))
      (bind fb (/ (Math|Float|Clamp(Float) (- cd 800.0) 0.0 (- len 1.0)) 500.0))
      (bind ib (Math|Integer|Min(Integer) (Math|Float|Floor fb) (- n 2)))
      (bind pb (+ (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) ib)
                  (* (- (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) (+ ib 1)) (Utilities|Array|Get(acopy) (Variables|Default|GetRoute) ib))
                     (- fb (Math|Conversions|ToFloat(Integer) ib)))))
      (bind dv (- pa pb))
      (bind yaw (Math|Trig|Atan2(Degrees) (.y dv) (.x dv)))
      (bind pit (Math|Trig|Atan2(Degrees) (.z dv) (Math|Vector|VectorLength (Math|Vector|MakeVector (.x dv) (.y dv) 0.0))))
      (bind mid (* (+ pa pb) 0.5))
      (bind coach (Utilities|Array|Get(acopy) (Actor|GetComponentsbyTag :ComponentClass "/Script/Engine.StaticMeshComponent" :Tag (select (== k 0) "Coach0" (select (== k 1) "Coach1" "Coach2"))) 0))
      (Transformation|SetWorldLocationAndRotation :self coach :NewLocation mid
        :NewRotation (Math|Rotator|MakeRotator 0.0 pit yaw) :bSweep false :bTeleport false)
      (if (== k 1)
        (Variables|Default|SetMid (+ mid (Math|Vector|MakeVector 0.0 0.0 120.0)))
        (Variables|Default|SetFwd (Math|Vector|Normalize (Math|Vector|MakeVector (.x dv) (.y dv) 0.0)))))))
