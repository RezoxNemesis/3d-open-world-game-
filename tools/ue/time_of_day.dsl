; BP_TimeOfDay: drives the sun/moon, sky light and the city's Night amount (MPC_City.Night) from a 24 h clock.
; Hours: 6 sunrise, 12 noon, 18 sunset. DaySpeed is game hours per real second (1/60 -> one day in 24 minutes).
(event EventBeginPlay
  (bind sun (Actor|GetActorOfClass "/Script/Engine.DirectionalLight"))
  (bind sky (Actor|GetActorOfClass "/Script/Engine.SkyLight"))
  (Variables|Default|SetSunComp (Class|Light|GetLightComponent sun))
  (Variables|Default|SetSkyComp (Class|SkyLight|GetLightComponent sky))
  (Variables|Default|SetSun sun))

(event EventTick (DeltaSeconds)
  (bind h0 (+ (Variables|Default|GetHours) (* DeltaSeconds (Variables|Default|GetDaySpeed))))
  (bind h (select (>= h0 24.0) (- h0 24.0) h0))
  (Variables|Default|SetHours h)
  (bind el (* (Math|Trig|Sin(Degrees) (* (- h 6.0) 15.0)) 70.0))
  (bind day (Math|Float|Clamp(Float) (/ (+ el 4.0) 14.0) 0.0 1.0))
  (bind low (Math|Float|Clamp(Float) (/ el 35.0) 0.0 1.0))
  (bind isday (> el -4.0))
  (Transformation|SetActorRotation :self (Variables|Default|GetSun)
    :NewRotation (Math|Rotator|MakeRotator 0.0
      (select isday (- (Math|Float|Max(Float) el 2.0)) -42.0)
      (select isday (+ 100.0 (* (- h 6.0) 15.0)) 300.0)))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetSunComp)
    :NewIntensity (select isday (+ 0.3 (* 9.7 day)) 0.35))
  (Rendering|Components|Light|SetTemperature :self (Variables|Default|GetSunComp)
    :NewTemperature (select isday (+ 3000.0 (* 2800.0 low)) 9500.0))
  (Rendering|Components|SkyLight|SetIntensity :self (Variables|Default|GetSkyComp)
    :NewIntensity (+ 0.15 (* 0.95 day)))
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City"
    :ParameterName "Night" :ParameterValue (- 1.0 day))
  (Variables|Default|SetNightNow (- 1.0 day)))
