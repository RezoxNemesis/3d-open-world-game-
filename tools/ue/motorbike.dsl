; BP_Motorbike: the visible bike leans into turns and its two wheels spin and steer.
; Physics is a narrow four-wheel Chaos vehicle underneath (hidden skeleton); everything visible hangs on "Lean".
(event EventTick (DeltaSeconds)
  (bind mv (Variables|Vehicle|GetVehicleMovementComponent))
  (bind spd (Game|Components|ChaosVehicleMovement|GetForwardSpeed :self mv))
  (bind st (Game|Components|ChaosVehicleMovement|GetSteeringInput :self mv))
  (bind aspd (select (< spd 0.0) (- spd) spd))
  (bind fac (select (> aspd 1400.0) 1.0 (/ aspd 1400.0)))
  (Variables|Default|SetLeanAngle (Math|Interpolation|FInterpTo :Current (Variables|Default|GetLeanAngle) :Target (* (* st -34.0) fac) :DeltaTime DeltaSeconds :InterpSpeed 3.5))
  (bind sp (+ (Variables|Default|GetSpin) (* (/ spd 34.5) (* DeltaSeconds 57.2958))))
  (Variables|Default|SetSpin (select (> sp 360.0) (- sp 360.0) (select (< sp -360.0) (+ sp 360.0) sp)))
  (bind spin (Variables|Default|GetSpin))
  (Transformation|SetRelativeRotation :self (Variables|Default|GetLean) :NewRotation (Math|Rotator|MakeRotator :Roll (Variables|Default|GetLeanAngle) :Pitch 0.0 :Yaw 0.0))
  (Transformation|SetRelativeRotation :self (Variables|Default|GetWheelR) :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch (- spin) :Yaw 0.0))
  ; steering turns the whole front (fork, bars, light, wheel) about the raked steering axis (SteerPivot is pitched
  ; 25 degrees, SteerYaw turns about its own up = the head tube); the front wheel spins about its axle in that frame
  (Transformation|SetRelativeRotation :self (Variables|Default|GetSteerYaw) :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (* st 26.0)))
  (Transformation|SetRelativeRotation :self (Variables|Default|GetWheelF) :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch (- -25.0 spin) :Yaw 0.0)))
