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
    (if (< (Utilities|Array|Length peds) (Variables|Default|GetMaxPeds))
      (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin ploc :Radius 4500.0))
      (if (and ok (> (Math|Vector|VectorLength (- pt ploc)) 1800.0))
        (Game|SpawnActorfromClass :Class "/Game/Lumen/BP_Civilian.BP_Civilian_C"
          :SpawnTransform (Math|Transform|MakeTransform :Location (+ pt (Math|Vector|MakeVector :X 0.0 :Y 0.0 :Z 95.0)))
          :CollisionHandlingOverride "AdjustIfPossibleButAlwaysSpawn")))))
