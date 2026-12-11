; BP_Lighthouse: the lamp (two back-to-back spot beams) turns 12 degrees a second; the tower stays still.
(event EventTick (DeltaSeconds)
  (Transformation|AddLocalRotation :self (Variables|Default|GetLamp) :DeltaRotation (Math|Rotator|MakeRotator 0.0 0.0 (* 12.0 DeltaSeconds))))
