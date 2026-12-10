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
        ; pure nodes re-run on every use, so each value is stored once in a member (TCL, TA, ...) and read back
        (Variables|Default|SetTCL (Utilities|Array|Get(acopy) (Variables|Default|GetCL) i))
        (Variables|Default|SetTCK (Utilities|Array|Get(acopy) (Variables|Default|GetCK) i))
        (Variables|Default|SetTCP (Utilities|Array|Get(acopy) (Variables|Default|GetCP) i))
        (Variables|Default|SetTS (Utilities|Array|Get(acopy) (Variables|Default|GetCS) i))
        (Variables|Default|SetTV (Utilities|Array|Get(acopy) (Variables|Default|GetCV) i))
        (Variables|Default|SetTCB (Utilities|Array|Get(acopy) (Variables|Default|GetCB) i))
        (bind l (Variables|Default|GetTCL))
        (bind k (Variables|Default|GetTCK))
        (bind cp (Variables|Default|GetTCP))
        (bind s (Variables|Default|GetTS))
        (bind v (Variables|Default|GetTV))
        (bind cb (Variables|Default|GetTCB))
        (Variables|Default|SetTConn (< k 0))
        (bind conn (Variables|Default|GetTConn))
        (Variables|Default|SetTLS (Utilities|Array|Get(acopy) (Variables|Default|GetLS) l))
        (bind ls (Variables|Default|GetTLS))
        ; current segment a->b: a lane segment, or the junction connector from the end of lane cp to the start of lane l
        (if conn
          (Variables|Default|SetTA (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (- (+ (Utilities|Array|Get(acopy) (Variables|Default|GetLS) cp) (Utilities|Array|Get(acopy) (Variables|Default|GetLC) cp)) 1)))
          (Variables|Default|SetTB (Utilities|Array|Get(acopy) (Variables|Default|GetLP) ls))
          (else
            (Variables|Default|SetTA (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (+ ls k)))
            (Variables|Default|SetTB (Utilities|Array|Get(acopy) (Variables|Default|GetLP) (+ (+ ls k) 1)))))
        (bind a (Variables|Default|GetTA))
        (bind b (Variables|Default|GetTB))
        (Variables|Default|SetTSeg (Math|Float|Max(Float) (Math|Vector|VectorLength (- b a)) 1.0))
        (bind seg (Variables|Default|GetTSeg))
        (Variables|Default|SetTDir (Math|Vector|Normalize (- b a)))
        (bind dir (Variables|Default|GetTDir))
        ; look ahead: anything that can move in front within ~10 m -> stop; stuck for 6 s -> creep through
        (bind fwd (Transformation|GetActorForwardVector :self car))
        (bind (oh hit0) (Collision|SphereTraceByChannel
          :Start (+ pos (+ (* fwd 380.0) (Math|Vector|MakeVector 0.0 0.0 130.0)))
          :End (+ pos (+ (* fwd (+ 700.0 (* v 0.6))) (Math|Vector|MakeVector 0.0 0.0 130.0)))
          :Radius 85.0 :TraceChannel "TraceTypeQuery1"))
        (bind (hb hio htm hds hlo hip hnm hinm hpm hact hcomp) (Collision|BreakHitResult oh))
        (bind blockr (and hit0 (or (Utilities|ClassIsChildOf (Utilities|GetClass hact) "/Script/Engine.Pawn") (Utilities|ClassIsChildOf (Utilities|GetClass hact) "/Game/Lumen/Traffic/BP_TrafficCar.BP_TrafficCar_C"))))
        ; blocked for 6 s: drive on for 2 s (creep past a parked or stuck obstacle) before obeying it again
        (Variables|Default|SetTHit (and blockr (< cb 6.0)))
        (bind hit (Variables|Default|GetTHit))
        (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCB) :Index i :Item (select blockr (select (> cb 8.0) 0.0 (+ cb dt)) 0.0))
        (Variables|Default|SetTV2 (+ v (Math|Float|Clamp(Float) (- (select hit 0.0 (select conn 650.0 (Utilities|Array|Get(acopy) (Variables|Default|GetLV) l))) v) (* -1100.0 dt) (* 320.0 dt))))
        (bind v2 (Variables|Default|GetTV2))
        (Utilities|Array|SetArrayElem :TargetArray (Variables|Default|GetCV) :Index i :Item v2)
        (Variables|Default|SetTS2 (+ s (* v2 dt)))
        (bind s2 (Variables|Default|GetTS2))
        (Transformation|SetActorLocationAndRotation :self car :NewLocation (+ a (* dir (Math|Float|Min(Float) s2 seg)))
          :NewRotation (Math|Interpolation|RInterpTo (Transformation|GetActorRotation :self car) (Math|Rotator|MakeRotfromX dir) dt 5.0)
          :bSweep false :bTeleport false)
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
      ; a random 40 m grid cell around the player (tools/ue/traffic_grid.py indexes every lane segment by cell), then a
      ; random lane segment inside it - cars appear on the streets near the player instead of anywhere in the city.
      ; Random picks are pure nodes (re-rolled on every use): freeze them in variables first.
      (Variables|Default|SetGXc (+ (Math|Float|Floor (/ (- (.x ploc) (Variables|Default|GetGX0)) 4000.0)) (Math|Random|RandomIntegerinRange -3 3)))
      (Variables|Default|SetGYc (+ (Math|Float|Floor (/ (- (.y ploc) (Variables|Default|GetGY0)) 4000.0)) (Math|Random|RandomIntegerinRange -3 3)))
      (bind cx (Variables|Default|GetGXc))
      (bind cy (Variables|Default|GetGYc))
      (if (and (and (>= cx 0) (< cx (Variables|Default|GetGW))) (and (>= cy 0) (< cy (Variables|Default|GetGH))))
       (bind cell (+ (* cy (Variables|Default|GetGW)) cx))
       (bind gcn (Utilities|Array|Get(acopy) (Variables|Default|GetGC) cell))
       (if (> gcn 0)
        (Variables|Default|SetGPick (+ (Utilities|Array|Get(acopy) (Variables|Default|GetGS) cell) (Math|Random|RandomIntegerinRange 0 (- gcn 1))))
        (bind l (Utilities|Array|Get(acopy) (Variables|Default|GetGL) (Variables|Default|GetGPick)))
        (bind k (Utilities|Array|Get(acopy) (Variables|Default|GetGK) (Variables|Default|GetGPick)))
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
          (Utilities|Array|Add :TargetArray (Variables|Default|GetCB) :NewItem 0.0))))))))
