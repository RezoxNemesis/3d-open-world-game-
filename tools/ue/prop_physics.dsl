; BP_PropPhysics: street props become real physics objects near the player (proxy swap, as open-world games do).
; Instanced props tagged PhysLight (trash bags, litter bins, newspaper boxes) or PhysHeavy (parking meters, benches,
; bike racks) within reach of the player or the player's vehicle are taken out of their instance set and replaced by
; simulated copies, so cars knock them over and scatter bags.  Copies more than 120 m away are removed.
; Pedestrians struck by the player's vehicle above 18 km/h go limp (ragdoll) and are thrown with the impact.
(event EventTick (DeltaSeconds)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pp (Transformation|GetActorLocation pawn))
  (bind vel (Transformation|GetVelocity pawn))
  (bind spd (Math|Vector|VectorLength vel))
  (bind reach (+ 450.0 (* spd 0.35)))
  (if true
    (for pa (Actor|GetAllActorswithTag :Tag "PhysProp")
      (bind light (Actor|ActorHasTag :self pa :Tag "PhysLight"))
      (bind ism (Actor|GetComponentbyClass :self pa :ComponentClass "/Script/Engine.InstancedStaticMeshComponent"))
      (bind ids (Components|InstancedStaticMesh|GetInstancesOverlappingSphere :self ism :Center (+ pp (* vel 0.25)) :Radius reach :bSphereInWorldSpace true))
      (if (> (Utilities|Array|Length ids) 0)
        (for id ids
          (bind xf (Components|InstancedStaticMesh|GetInstanceTransform :self ism :InstanceIndex id :bWorldSpace true))
          (bind sa (Game|SpawnActorfromClass :Class "/Script/Engine.StaticMeshActor" :SpawnTransform xf :CollisionHandlingOverride "AlwaysSpawn"))
          (bind smc (Class|StaticMeshActor|GetStaticMeshComponent sa))
          (Transformation|SetMobility :self smc :NewMobility "Movable")
          (Components|StaticMesh|SetStaticMesh :self smc :NewMesh (Class|StaticMeshComponent|GetStaticMesh ism))
          (Collision|SetCollisionProfileName :self smc :InCollisionProfileName "PhysicsActor" :bUpdateOverlaps false)
          (Physics|SetMassOverrideinKg :self smc :BoneName "None" :MassInKg (select light 14.0 70.0) :bOverrideMass true)
          (Physics|SetSimulatePhysics :self smc :bSimulate true))
        (Components|InstancedStaticMesh|RemoveInstances :self ism :InstancesToRemove ids))))
  ; tidy: live copies far behind the player are removed
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (if (> now (Variables|Default|GetNextTidy))
    (Variables|Default|SetNextTidy (+ now 2.0))
    (for la (Actor|GetAllActorsOfClass "/Script/Engine.StaticMeshActor")
      (if (and (Physics|IsSimulatingPhysics :self (Class|StaticMeshActor|GetStaticMeshComponent la))
               (> (Math|Vector|VectorLength (- (Transformation|GetActorLocation la) pp)) 12000.0))
        (Actor|DestroyActor :self la))))
  ; pedestrians hit by the player's vehicle (never by the hero on foot: a sprint is ~6 m/s); each person is knocked
  ; down once (a limp body under the car no longer gets a new impulse and a new wanted star every frame).  The throw
  ; is a velocity change: ~60 % of the car's speed plus a lift, so a light tap stumbles and a fast hit throws.
  (if (> spd 500.0)
    (bind hero (Utilities|Casting|CastToCharacter :Object pawn)
      (:then)
      (:CastFailed
        (for cv (Actor|GetAllActorsOfClass "/Game/Lumen/BP_Civilian.BP_Civilian_C")
          (bind d (- (Transformation|GetActorLocation cv) (+ pp (* vel 0.08))))
          (if (< (Math|Vector|VectorLength d) 260.0)
            (bind ch (Utilities|Casting|CastToCharacter :Object cv)
              (:then
                (bind m (Class|Character|GetMesh :self ch))
                (if (not (Physics|IsSimulatingPhysics :self m))
                  (Collision|SetCollisionEnabled :self (Class|Character|GetCapsuleComponent :self ch) :NewType "NoCollision")
                  (Collision|SetCollisionProfileName :self m :InCollisionProfileName "Ragdoll" :bUpdateOverlaps false)
                  (Physics|SetSimulatePhysics :self m :bSimulate true)
                  (Physics|SetAllPhysicsLinearVelocity :self m :NewVel (+ (* vel 0.6) (Math|Vector|MakeVector 0.0 0.0 (+ 150.0 (* spd 0.15)))) :bAddToCurrent false)
                  (Actor|SetLifeSpan :self ch :InLifespan 25.0)
                  ; running someone down is a crime: one more wanted star (max 5), the 40 s clock restarts
                  (bind sl (Actor|GetActorOfClass "/Game/Lumen/BP_StreetLife.BP_StreetLife_C"))
                  (bind w0 (Class|BPStreetLife|GetWanted :self sl))
                  (Class|BPStreetLife|SetWanted :self sl :Wanted (select (< w0 5) (+ w0 1) 5))
                  (Class|BPStreetLife|SetWantedTime :self sl :WantedTime (Utilities|Time|GetGameTimeinSeconds))))
              (:CastFailed))))))))
