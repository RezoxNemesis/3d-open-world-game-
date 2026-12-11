; BP_StreetLife: keeps a living crowd of BP_Civilian around the player.
; One check per second: remove pedestrians beyond 70 m, spawn one on reachable ground 18-45 m away
; until MaxPeds are around. Crimes raise the wanted level; cops and the crowd shout about it (BP_Dialogue barks).
(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (if (> now (Variables|Default|GetNextCheck))
    (Variables|Default|SetNextCheck (+ now 0.7))
    (bind pl (Game|GetPlayerPawn 0))
    (bind ploc (Transformation|GetActorLocation :self pl))
    (bind far (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Civilian.BP_Civilian_C"))
    ; mission people (NpcRole > 0: goons, guards, guides) are the mission's to remove
    (for p far
      (if (and (> (Transformation|GetDistanceTo :self p :OtherActor pl) 7000.0) (== (Class|BPCivilian|GetNpcRole :self p) 0))
        (Actor|DestroyActor :self p)))
    ; the crowd that is left (looked up again: the removed ones are gone)
    (bind peds (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Civilian.BP_Civilian_C"))
    ; crime: every newly hurt civilian raises the wanted level (max 5); 20 s without crime and out of every cop's reach clears it
    (Variables|Default|SetHurt 0)
    (for c peds
      (if (< (Class|BPCombatEnemy|GetCurrentHP :self c) (Class|BPCombatEnemy|GetMaxHP :self c))
        (Variables|Default|SetHurt (+ (Variables|Default|GetHurt) 1))))
    (if (> (Variables|Default|GetHurt) (Variables|Default|GetLastHurt))
      (bind w (Variables|Default|GetWanted))
      (Variables|Default|SetWanted (select (< w 5) (+ w 1) 5))
      (Variables|Default|SetWantedTime now)
      ; voices (BP_Dialogue barks): a cop shouts (heat 1, chase lines from 2 stars); with no police around yet the
      ; crowd reacts to the fight instead
      (bind dlg (Actor|GetActorOfClass "/Game/Lumen/Dialogue/BP_Dialogue.BP_Dialogue_C"))
      (if true
        (bind cps (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Police.BP_Police_C"))
        (if (> (Utilities|Array|Length cps) 0)
          (Class|BPDialogue|SetSpeaker :self dlg :Speaker (Utilities|Array|Get(acopy) cps 0))
          (Class|BPDialogue|Bark :self dlg :G (select (>= w 1) 8 7)))
        (if (and (== (Utilities|Array|Length cps) 0) (> (Utilities|Array|Length peds) 0))
          (Class|BPDialogue|SetSpeaker :self dlg :Speaker (Utilities|Array|Get(acopy) peds 0))
          (Class|BPDialogue|Bark :self dlg :G 2))))
    (Variables|Default|SetLastHurt (Variables|Default|GetHurt))
    (bind cops (Actor|GetAllActorsOfClass :ActorClass "/Game/Lumen/BP_Police.BP_Police_C"))
    ; a cop within 40 m keeps the heat on: you lose them only by getting away (20 s out of their reach)
    (if (> (Variables|Default|GetWanted) 0)
      (for cp cops
        (if (< (Transformation|GetDistanceTo :self cp :OtherActor pl) 4000.0)
          (Variables|Default|SetWantedTime now))))
    (if (and (> (Variables|Default|GetWanted) 0) (> (- now (Variables|Default|GetWantedTime)) 20.0))
      (Variables|Default|SetWanted 0)
      ; the police give up: one of them says so on the radio before they leave
      (bind dlg2 (Actor|GetActorOfClass "/Game/Lumen/Dialogue/BP_Dialogue.BP_Dialogue_C"))
      (if (> (Utilities|Array|Length cops) 0)
        (Class|BPDialogue|SetSpeaker :self dlg2 :Speaker (Utilities|Array|Get(acopy) cops 0))
        (Class|BPDialogue|Bark :self dlg2 :G 9))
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
      ; and not on the metro (viaduct, stations, coaches: actors tagged NoPeds), which the navmesh covers too
      (bind (gh ghit) (Collision|LineTraceByChannel :Start (+ pt (Math|Vector|MakeVector 0.0 0.0 100.0))
        :End (- pt (Math|Vector|MakeVector 0.0 0.0 300.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false))
      (bind (gh0 gh1 gh2 gh3 gh4 gh5 gh6 gh7 gh8 ghact gh10) (Collision|BreakHitResult gh))
      (if (and (and ok (> (Math|Vector|VectorLength (- pt ploc)) 1800.0)) (> ptz 60.0))
        (Utilities|IsValid ghact
          (:"Is Valid"
            (if (not (Actor|ActorHasTag :self ghact :Tag "NoPeds"))
              (Game|SpawnActorfromClass :Class "/Game/Lumen/BP_Civilian.BP_Civilian_C"
                :SpawnTransform (Math|Transform|MakeTransform :Location (+ pt (Math|Vector|MakeVector :X 0.0 :Y 0.0 :Z 95.0)))
                :CollisionHandlingOverride "AdjustIfPossibleButAlwaysSpawn")))
          (:"Is Not Valid"
            (Game|SpawnActorfromClass :Class "/Game/Lumen/BP_Civilian.BP_Civilian_C"
              :SpawnTransform (Math|Transform|MakeTransform :Location (+ pt (Math|Vector|MakeVector :X 0.0 :Y 0.0 :Z 95.0)))
              :CollisionHandlingOverride "AdjustIfPossibleButAlwaysSpawn")))))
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
