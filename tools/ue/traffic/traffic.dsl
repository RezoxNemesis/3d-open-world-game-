; BP_Traffic: light-weight city traffic. Cars are kinematic (no physics): they glide along lane polylines built from the
; city road graph (tools/ue/traffic_ue.py fills LP/LS/LC lane points and NS/NC/NL junction links), slow down and stop
; for anything ahead (people, the hero, other cars), turn at junctions over a short connector, and are spawned 50-140 m
; from the player and removed beyond 180 m, MaxCars at a time.
; Per car arrays: Cars, CL lane, CK segment (-1 = junction connector from lane CP), CS metres along it, CV speed, CB blocked time.
(event EventTick (DeltaSeconds)
  (bind dt (Math|Float|Min(Float) DeltaSeconds 0.05))
  (bind pl (Game|GetPlayerPawn 0))
  (bind ploc (Transformation|GetActorLocation :self pl))
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind nl (Utilities|Array|Length (Variables|Default|GetLS)))
  ; move every car (backwards, so removing one keeps the others' indices)
  (bind n (Utilities|Array|Length (Variables|Default|GetCars)))
  (for j (range n)
    (bind i (- (- n 1) j))
    (bind car (Utilities|Array|Get(acopy) (Variables|Default|GetCars) i))
    (bind pos (Transformation|GetActorLocation :self car))
    (if (> (Math|Vector|VectorLength (- pos ploc)) 18000.0)
      (CallFunction|DropCar :I i)
      (else
        (bind l (Utilities|Array|Get(acopy) (Variables|Default|GetCL) i))
        (bind k (Utilities|Array|Get(acopy) (Variables|Default|GetCK) i))
        (bind cp (Utilities|Array|Get(acopy) (Variables|Default|GetCP) i))
        (bind s (Utilities|Array|Get(acopy) (Variables|Default|GetCS) i))
        (bind v (Utilities|Array|Get(acopy) (Variables|Default|GetCV) i))
        (bind ls (Utilities|Array|Get(acopy) (Variables|Default|GetLS) l))
        (bind conn (< k 0))
        ; current segment a->b: a lane segment, or the junction connector from the end of lane cp to the start of lane l
        (bind a (select conn
          (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (- (+ (Utilities|Array|Get(acopy) (Variables|Default|GetLS) cp) (Utilities|Array|Get(acopy) (Variables|Default|GetLC) cp)) 1))
          (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (+ ls k))))
        (bind b (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (+ ls (select conn 0 (+ k 1)))))
        (bind seg (Math|Float|Max(Float) (Math|Vector|VectorLength (- b a)) 1.0))
        (bind dir (Math|Vector|Normalize (- b a)))
        ; look ahead: anything in front within ~10 m -> stop; stuck for 6 s -> creep through
        (bind fwd (Transformation|GetActorForwardVector :self car))
        ; only things that can move count (people, cars) - not buildings, kerbs or lamps the lane data runs into
        (bind (oh hit0) (Collision|SphereTraceByChannel
          :Start (+ pos (+ (* fwd 380.0) (Math|Vector|MakeVector 0.0 0.0 130.0)))
          :End (+ pos (+ (* fwd (+ 700.0 (* v 0.6))) (Math|Vector|MakeVector 0.0 0.0 130.0)))
          :Radius 85.0 :TraceChannel "TraceTypeQuery1"))
        (bind (hb hio htm hds hlo hip hnm hinm hpm hact hcomp) (Collision|BreakHitResult oh))
        (bind hit (and hit0 (or (Utilities|ClassIsChildOf (Utilities|GetClass hact) "/Script/Engine.Pawn") (Utilities|ClassIsChildOf (Utilities|GetClass hact) "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C"))))
        (bind cb (Utilities|Array|Get(acopy) (Variables|Default|GetCB) i))
        (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCB) :Index i :Item (select hit (select (> cb 8.0) 0.0 (+ cb dt)) 0.0))
        (bind tv (select (and hit (< cb 6.0)) 0.0 (select conn 650.0 (Utilities|Array|Get(acopy) (Variables|Default|GetLV) l))))
        (bind v2 (+ v (Math|Float|Clamp(Float) (- tv v) (* -1100.0 dt) (* 320.0 dt))))
        (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCV) :Index i :Item v2)
        (bind s2 (+ s (* v2 dt)))
        (bind np (+ a (* dir (Math|Float|Min(Float) s2 seg))))
        (Transformation|SetActorLocationAndRotation :self car :NewLocation np
          :NewRotation (Math|Interpolation|RInterpTo (Transformation|GetActorRotation :self car) (Math|Rotator|MakeRotfromX dir) dt 5.0)
          :bSweep false :bTeleport true)
        (if (> s2 seg)
          (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCS) :Index i :Item (- s2 seg))
          (if conn
            (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCK) :Index i :Item 0)
            (elif (< (+ k 2) (Utilities|Array|Get(acopy) (Variables|Default|GetLC) l))
              (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCK) :Index i :Item (+ k 1))
              (else
                ; end of the lane: pick one of the lanes leaving this junction
                (bind nc (Utilities|Array|Get(acopy) (Variables|Default|GetNC) l))
                (if (> nc 0)
                  (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCP) :Index i :Item l)
                  (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCL) :Index i
                    :Item (Utilities|Array|Get(acopy) (Variables|Default|GetNL) (+ (Utilities|Array|Get(acopy) (Variables|Default|GetNS) l) (Math|Random|RandomIntegerinRange 0 (- nc 1)))))
                  (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCK) :Index i :Item -1)
                  (else
                    (CallFunction|DropCar :I i))))))
          (else
            (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCS) :Index i :Item s2))))))
  ; spawn: one try every 0.2 s
  (if (and (> now (Variables|Default|GetNextSpawn)) (and (< (Utilities|Array|Length (Variables|Default|GetCars)) (Variables|Default|GetMaxCars)) (> nl 0)))
    (Variables|Default|SetNextSpawn (+ now 0.2))
    (for tryi (range 12)
      ; random picks are pure nodes (re-rolled on every use): freeze them in TL/TK first
      (Variables|Default|SetTL (Math|Random|RandomIntegerinRange 0 (- nl 1)))
      (bind l (Variables|Default|GetTL))
      (bind cnt (Utilities|Array|Get(acopy) (Variables|Default|GetLC) l))
      (if (> cnt 1)
        (Variables|Default|SetTK (Math|Random|RandomIntegerinRange 0 (- cnt 2)))
        (bind k (Variables|Default|GetTK))
        (bind i0 (+ (Utilities|Array|Get(acopy) (Variables|Default|GetLS) l) k))
        (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetLP) i0))
        (bind p2 (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (+ i0 1)))
        (bind d (Math|Vector|VectorLength (- p ploc)))
        (if (and (> d 5000.0) (< d 14000.0))
         (bind (oh2 busy) (Collision|SphereTraceByChannel :Start (+ p (Math|Vector|MakeVector 0.0 0.0 420.0)) :End (+ p (Math|Vector|MakeVector 0.0 0.0 320.0)) :Radius 260.0 :TraceChannel "TraceTypeQuery1"))
         (if (not busy)
          (bind car (Game|SpawnActorfromClass :Class "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C"
            :SpawnTransform (Math|Transform|MakeTransform :Location p :Rotation (Math|Rotator|MakeRotfromX (- p2 p)))
            :CollisionHandlingOverride "AlwaysSpawn"))
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCars) :NewItem car)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCL) :NewItem l)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCP) :NewItem l)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCK) :NewItem k)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCS) :NewItem 0.0)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCV) :NewItem 600.0)
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCB) :NewItem 0.0)))))))
