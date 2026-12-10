; BP_StreetLife: keeps a living crowd of BP_Civilian around the player.
; One check per second: remove pedestrians beyond 70 m, spawn one on reachable ground 18-45 m away
; until MaxPeds are around.
(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (if (> now (Variables|Default|GetNextCheck))
    (Variables|Default|SetNextCheck (+ now 0.7))
    (bind pl (Game|GetPlayerPawn 0))
    (bind ploc (Transformation|GetActorLocation :self pl))
    (bind peds (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Civilian.BP_Civilian_C"))
    (for p peds
      (if (> (Transformation|GetDistanceTo :self p :OtherActor pl) 7000.0)
        (Actor|DestroyActor :self p)))
    ; crime: every newly hurt civilian raises the wanted level (max 5); 40 s without crime clears it
    (Variables|Default|SetHurt 0)
    (for c peds
      (if (< (Class|BPCombatEnemy|GetCurrentHP :self c) (Class|BPCombatEnemy|GetMaxHP :self c))
        (Variables|Default|SetHurt (+ (Variables|Default|GetHurt) 1))))
    (if (> (Variables|Default|GetHurt) (Variables|Default|GetLastHurt))
      (bind w (Variables|Default|GetWanted))
      (Variables|Default|SetWanted (select (< w 5) (+ w 1) 5))
      (Variables|Default|SetWantedTime now))
    (Variables|Default|SetLastHurt (Variables|Default|GetHurt))
    (bind cops (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Police.BP_Police_C"))
    (if (and (> (Variables|Default|GetWanted) 0) (> (- now (Variables|Default|GetWantedTime)) 40.0))
      (Variables|Default|SetWanted 0)
      (for cop cops
        (Actor|DestroyActor :self cop)))
    (if (< (Utilities|Array|Length cops) (* (Variables|Default|GetWanted) 2))
      (bind (cpt cok) (AI|Navigation|GetRandomReachablePointinRadius :Origin ploc :Radius 4500.0))
      (bind (cpx cpy cpz) (Math|Vector|BreakVector cpt))
      (if (and (and cok (> (Math|Vector|VectorLength (- cpt ploc)) 2500.0)) (> cpz 60.0))
        (Game|SpawnActorfromClass :Class "/Game/Lumen/BP_Police.BP_Police_C"
          :SpawnTransform (Math|Transform|MakeTransform :Location (+ cpt (Math|Vector|MakeVector :X 0.0 :Y 0.0 :Z 95.0)))
          :CollisionHandlingOverride "AdjustIfPossibleButAlwaysSpawn")))
    (if (< (Utilities|Array|Length peds) (Variables|Default|GetMaxPeds))
      (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin ploc :Radius 4500.0))
      ; never on the sea floor (the navmesh also covers it): only points above sea level (z 0)
      (bind (ptx pty ptz) (Math|Vector|BreakVector pt))
      (if (and (and ok (> (Math|Vector|VectorLength (- pt ploc)) 1800.0)) (> ptz 60.0))
        (Game|SpawnActorfromClass :Class "/Game/Lumen/BP_Civilian.BP_Civilian_C"
          :SpawnTransform (Math|Transform|MakeTransform :Location (+ pt (Math|Vector|MakeVector :X 0.0 :Y 0.0 :Z 95.0)))
          :CollisionHandlingOverride "AdjustIfPossibleButAlwaysSpawn")))
    ; respawn: a new hero means the old one died -> the city forgets: no wanted level, police leave
    (bind hc (Utilities|Casting|CastToBP_LumenHero :Object pl)
      (:then
        (if (and (== hc pl) (!= hc (Variables|Default|GetLastHero)))
          (Variables|Default|SetWanted 0)
          (Variables|Default|SetLastHurt 999)
          (for cop2 (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Police.BP_Police_C")
            (Actor|DestroyActor :self cop2))
          (Variables|Default|SetLastHero hc)))
      (:CastFailed))))
