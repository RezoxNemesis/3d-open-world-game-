; Construction script for BP_Taxi / BP_Motorbike: hang the tyres on the PhysWheel bones that the Chaos
; WheelController drives, not on the template's VisWheel bones (those follow the offroad suspension IK and fly off).
(fn ConstructionScript ()
  (bind m (Transformation|GetAttachParent :self (Variables|Default|GetTireFL)))
  ; the physics skeleton (template offroad wheels + suspension arms) must not draw: it is what showed as stray tyres
  (Rendering|SetVisibility :self m :bNewVisibility false :bPropagateToChildren false)
  (Transformation|AttachComponentToComponent :self (Variables|Default|GetTireFL) :Parent m :SocketName "PhysWheel_FL" :bWeldSimulatedBodies false)
  (Transformation|AttachComponentToComponent :self (Variables|Default|GetTireFR) :Parent m :SocketName "PhysWheel_FR" :bWeldSimulatedBodies false)
  (Transformation|AttachComponentToComponent :self (Variables|Default|GetTireBL) :Parent m :SocketName "PhysWheel_BL" :bWeldSimulatedBodies false)
  (Transformation|AttachComponentToComponent :self (Variables|Default|GetTireBR) :Parent m :SocketName "PhysWheel_BR" :bWeldSimulatedBodies false))
