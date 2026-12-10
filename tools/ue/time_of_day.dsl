; BP_TimeOfDay: drives the sun, the moon, the sky light and the city's Night amount (MPC_City.Night) from a 24 h clock.
; Hours: 6 sunrise, 12 noon, 18 sunset. DaySpeed is game hours per real second (1/60 -> one day in 24 minutes).
; The sun (tag "Sun") sets and switches off at night; the moon (tag "Moon", atmosphere light 1, cool white, own disc)
; rises and lights the city. A character-only fill light on the hero (tag "CharFill", lighting channel 1) keeps
; people readable against the street lamps at night.
(event EventBeginPlay
  (bind suns (Actor|GetAllActorswithTag :Tag "Sun"))
  (bind moons (Actor|GetAllActorswithTag :Tag "Moon"))
  (bind sky (Actor|GetActorOfClass "/Script/Engine.SkyLight"))
  (Variables|Default|SetSunComp (Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) suns 0) :ComponentClass "/Script/Engine.DirectionalLightComponent"))
  (Variables|Default|SetMoonComp (Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) moons 0) :ComponentClass "/Script/Engine.DirectionalLightComponent"))
  (Variables|Default|SetSkyComp (Class|SkyLight|GetLightComponent sky))
  ; city ambience beds (2D, looping): the day bed with horns, crows and the sea; the night bed with crickets
  (Variables|Default|SetAmbDay (Audio|SpawnSound2D :Sound "/Game/Lumen/Audio/S_Amb_City_Day.S_Amb_City_Day" :VolumeMultiplier 0.5 :bAutoDestroy false))
  (Variables|Default|SetAmbNight (Audio|SpawnSound2D :Sound "/Game/Lumen/Audio/S_Amb_City_Night.S_Amb_City_Night" :VolumeMultiplier 0.6 :bAutoDestroy false)))

(event EventTick (DeltaSeconds)
  (bind h0 (+ (Variables|Default|GetHours) (* DeltaSeconds (Variables|Default|GetDaySpeed))))
  (bind h (select (>= h0 24.0) (- h0 24.0) h0))
  (Variables|Default|SetHours h)
  ; the sun moves in 0.1-hour steps (6 game minutes, ~6 s real), not every frame: between steps the shadow and sky
  ; captures stay cached instead of being re-rendered every frame (the biggest per-frame GPU cost on a 3050)
  (bind hq (* (Math|Conversions|ToFloat(Integer) (Math|Float|Floor (* h 10.0))) 0.1))
  (bind el (* (Math|Trig|Sin(Degrees) (* (- hq 6.0) 15.0)) 70.0))
  (bind day (Math|Float|Clamp(Float) (/ (+ el 4.0) 14.0) 0.0 1.0))
  (bind low (Math|Float|Clamp(Float) (/ el 35.0) 0.0 1.0))
  (bind night (- 1.0 day))
  (bind isday (> el -4.0))
  ; sun: follows the clock, off below the horizon
  (Transformation|SetWorldRotation :self (Variables|Default|GetSunComp)
    :NewRotation (Math|Rotator|MakeRotator 0.0 (- (Math|Float|Max(Float) el -4.0)) (+ 100.0 (* (- hq 6.0) 15.0))))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetSunComp) :NewIntensity (+ 0.01 (* 9.99 day)))
  (Rendering|Components|Light|SetTemperature :self (Variables|Default|GetSunComp) :NewTemperature (+ 3000.0 (* 2800.0 low)))
  (Rendering|SetVisibility :self (Variables|Default|GetSunComp) :bNewVisibility isday)
  ; moon: rises from the east-south-east as the night deepens, cool moonlight
  (Transformation|SetWorldRotation :self (Variables|Default|GetMoonComp)
    :NewRotation (Math|Rotator|MakeRotator 0.0 (- 0.0 (+ 15.0 (* 35.0 night))) (+ 250.0 (* 40.0 night))))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetMoonComp) :NewIntensity (* 5.0 night))
  (Rendering|SetVisibility :self (Variables|Default|GetMoonComp) :bNewVisibility (> night 0.05))
  (Rendering|Components|SkyLight|SetIntensity :self (Variables|Default|GetSkyComp) :NewIntensity (+ 1.0 (* 0.8 day)))
  ; character fill light (only lights characters)
  (for f (Actor|GetComponentsbyTag :self (Game|GetPlayerPawn 0) :ComponentClass "/Script/Engine.PointLightComponent" :Tag "CharFill")
    (Rendering|Components|Light|SetIntensity :self f :NewIntensity (+ 3.0 (* 30.0 night))))
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City"
    :ParameterName "Night" :ParameterValue night)
  (Variables|Default|SetNightNow night)
  ; night bed (crickets) joins after dusk and leaves at dawn
  (if (and (> night 0.55) (not (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetAmbNight))))
    (Audio|Components|Audio|Play :self (Variables|Default|GetAmbNight) :StartTime 0.0))
  (if (and (< night 0.45) (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetAmbNight)))
    (Audio|Components|Audio|Stop :self (Variables|Default|GetAmbNight)))
  ; night exposure: PPV_Night (tag NightPP, higher priority) keeps the camera from brightening the night into day
  (for pp (Actor|GetAllActorswithTag :Tag "NightPP")
    (bind ppv (Utilities|Casting|CastToPostProcessVolume :Object pp)
      (:then (Class|PostProcessVolume|SetBlendWeight :self ppv :BlendWeight night))
      (:CastFailed))))
