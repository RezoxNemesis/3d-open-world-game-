; BP_LampPool: 12 shadowless spot lights (Pool0..11) that hop onto the street lamps nearest the player
; twice a second, so the whole lamp HISM (7k lamps) reads as lit at night for the cost of 12 lights.
(event EventBeginPlay
  (bind tagged (Actor|GetAllActorswithTag :Tag "LampHISM"))
  (Variables|Default|SetLamps (Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) :TargetArray tagged :Index 0)
    :ComponentClass "/Script/Engine.HierarchicalInstancedStaticMeshComponent")))

(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (if (> now (Variables|Default|GetNext))
    (Variables|Default|SetNext (+ now 0.5))
    (bind night (Rendering|Material|GetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City" :ParameterName "Night"))
    (bind ploc (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
    (bind idx (Components|InstancedStaticMesh|GetInstancesOverlappingSphere :self (Variables|Default|GetLamps)
      :Center ploc :Radius 4000.0 :bSphereInWorldSpace true))
    (Variables|Default|SetK 0)
    (for l (Actor|GetComponentsbyTag :ComponentClass "/Script/Engine.SpotLightComponent" :Tag "Pool")
      (bind k (Variables|Default|GetK))
      (Rendering|Components|Light|SetIntensity :self l :NewIntensity 0.0)
      (if (and (> night 0.05) (< k (Utilities|Array|Length idx)))
        (bind (t ok) (Components|InstancedStaticMesh|GetInstanceTransform :self (Variables|Default|GetLamps)
          :InstanceIndex (Utilities|Array|Get(acopy) :TargetArray idx :Index k) :bWorldSpace true))
        (Transformation|SetWorldLocation :self l
          :NewLocation (Math|Transform|TransformLocation :T t :Location (Math|Vector|MakeVector :X 0.0 :Y -235.0 :Z 935.0)))
        (Rendering|Components|Light|SetIntensity :self l :NewIntensity (* night 1800.0)))
      (Variables|Default|SetK (+ k 1)))))
