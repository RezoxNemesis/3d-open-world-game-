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
  (Variables|Default|SetAmbNight (Audio|SpawnSound2D :Sound "/Game/Lumen/Audio/S_Amb_City_Night.S_Amb_City_Night" :VolumeMultiplier 0.6 :bAutoDestroy false))
  ; weather: rain loop (2D), first change of weather 1-3 minutes in
  (Variables|Default|SetRainAC (Audio|SpawnSound2D :Sound "/Game/Lumen/Weather/S_Rain_Loop.S_Rain_Loop" :VolumeMultiplier 0.9 :bAutoDestroy false))
  (Audio|Components|Audio|Stop :self (Variables|Default|GetRainAC))
  (Variables|Default|SetNextWeather (+ (Utilities|Time|GetGameTimeInSeconds) (Math|Random|RandomFloatinRange 60.0 180.0)))
  ; wind bed (2D loop), always on; loudness follows the wind through pitch/volume steps in Tick
  (Variables|Default|SetWindAC (Audio|SpawnSound2D :Sound "/Game/Lumen/Weather/S_Wind_Loop.S_Wind_Loop" :VolumeMultiplier 0.35 :bAutoDestroy false))
  ; -rain on the command line: start in heavy rain on wet streets (tests)
  (if (Utilities|HasLaunchOption "rain")
    (Variables|Default|SetRainTarget 1.0)
    (Variables|Default|SetRainNow 1.0)
    (Variables|Default|SetWetNow 1.0)
    (Variables|Default|SetNextWeather 100000.0)))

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
  ; weather: every 2-5 min pick clear (55%), light rain or heavy rain; rain fades in/out over ~20 s; streets get wet
  ; quickly in rain and dry slowly after.  F9 starts/stops rain.
  (bind now (Utilities|Time|GetGameTimeInSeconds))
  (if (> now (Variables|Default|GetNextWeather))
    (Variables|Default|SetNextWeather (+ now (Math|Random|RandomFloatinRange 120.0 300.0)))
    (bind roll (Math|Random|RandomFloatinRange 0.0 1.0))
    (Variables|Default|SetRainTarget (select (< roll 0.55) 0.0 (select (< roll 0.82) 0.45 1.0))))
  (if (Game|Player|WasInputKeyJustPressed (Game|GetPlayerController 0) "F9")
    (Variables|Default|SetRainTarget (select (> (Variables|Default|GetRainTarget) 0.1) 0.0 1.0))
    (Variables|Default|SetNextWeather (+ now 240.0)))
  (bind rc0 (Variables|Default|GetRainNow))
  (bind rn (+ rc0 (Math|Float|Clamp(Float) (- (Variables|Default|GetRainTarget) rc0) (* DeltaSeconds -0.05) (* DeltaSeconds 0.05))))
  (Variables|Default|SetRainNow rn)
  (bind wn (Variables|Default|GetWetNow))
  (Variables|Default|SetWetNow (Math|Float|Clamp(Float) (select (> rn 0.15) (+ wn (* DeltaSeconds 0.04)) (- wn (* DeltaSeconds 0.004))) 0.0 1.0))
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City" :ParameterName "Rain" :ParameterValue rn)
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City" :ParameterName "Wet" :ParameterValue (Variables|Default|GetWetNow))
  ; rain curtains follow the player (on foot or in a vehicle); hidden when dry
  (bind pp (Transformation|GetActorLocation (Game|GetPlayerPawn 0)))
  (for rc (Actor|GetComponentsbyTag :self self :ComponentClass "/Script/Engine.StaticMeshComponent" :Tag "Rain")
    (Transformation|SetWorldLocation :self rc :NewLocation (+ pp (Math|Vector|MakeVector 0.0 0.0 600.0)))
    (Rendering|SetVisibility :self rc :bNewVisibility (> rn 0.02)))
  (if (and (> rn 0.05) (not (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetRainAC))))
    (Audio|Components|Audio|Play :self (Variables|Default|GetRainAC) :StartTime 0.0))
  (if (and (< rn 0.03) (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetRainAC)))
    (Audio|Components|Audio|Stop :self (Variables|Default|GetRainAC)))
  (Audio|Components|Audio|SetPitchMultiplier :self (Variables|Default|GetRainAC) :NewPitchMultiplier (+ 0.85 (* 0.25 rn)))
  (bind overcast (- 1.0 (* 0.9 rn)))
  ; wind: a light breeze that swells in slow gusts, strong in rain; trees (MPC Wind) and the wind sound follow it
  (bind gust (* 0.5 (+ 1.0 (* (Math|Trig|Sin(Radians) (* now 0.21)) (Math|Trig|Sin(Radians) (* now 0.057))))))
  (bind wind (Math|Float|Clamp(Float) (+ (+ 0.18 (* 0.3 gust)) (* 0.6 rn)) 0.0 1.0))
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/NYC/MPC_City.MPC_City" :ParameterName "Wind" :ParameterValue wind)
  (Audio|Components|Audio|SetPitchMultiplier :self (Variables|Default|GetWindAC) :NewPitchMultiplier (+ 0.8 (* 0.45 wind)))
  (bind fogc (Actor|GetComponentbyClass :self (Actor|GetActorOfClass "/Script/Engine.ExponentialHeightFog") :ComponentClass "/Script/Engine.ExponentialHeightFogComponent"))
  (Rendering|Components|ExponentialHeightFog|SetFogDensity :self fogc :Value (+ 0.012 (* 0.06 rn)))
  ; the fog's own glow follows the daylight: at night it is a faint dark blue haze, not the day's blue-grey wall
  (bind fk (+ 0.03 (* 0.97 day)))
  (Rendering|Components|ExponentialHeightFog|SetFogInscatteringColor :self fogc
    :Value (Utilities|Struct|MakeLinearColor :R (* 0.55 fk) :G (* 0.62 fk) :B (* 0.75 fk) :A 1.0))
  ; sun: follows the clock, off below the horizon
  (Transformation|SetWorldRotation :self (Variables|Default|GetSunComp)
    :NewRotation (Math|Rotator|MakeRotator 0.0 (- (Math|Float|Max(Float) el -4.0)) (+ 100.0 (* (- hq 6.0) 15.0))))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetSunComp) :NewIntensity (* overcast (+ 0.01 (* 9.99 day))))
  (Rendering|Components|Light|SetTemperature :self (Variables|Default|GetSunComp) :NewTemperature (+ 3000.0 (* 2800.0 low)))
  (Rendering|SetVisibility :self (Variables|Default|GetSunComp) :bNewVisibility isday)
  ; moon: rises from the east-south-east as the night deepens, cool moonlight (2 lux clear, 0.9 lux under rain clouds: unlit places stay dark but playable)
  (Transformation|SetWorldRotation :self (Variables|Default|GetMoonComp)
    :NewRotation (Math|Rotator|MakeRotator 0.0 (- 0.0 (+ 15.0 (* 35.0 night))) (+ 250.0 (* 40.0 night))))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetMoonComp) :NewIntensity (* night (+ 0.9 (* 1.1 overcast))))
  (Rendering|SetVisibility :self (Variables|Default|GetMoonComp) :bNewVisibility (> night 0.05))
  ; sky light: changing its intensity rebuilds its render proxy and forces a full, non-time-sliced recapture of the
  ; sky (~1900 render passes, a 150-300 ms render-thread hitch on the 3050). So only touch it when the wanted value
  ; has moved by 0.2 or more (a few times per dusk/dawn or weather change); the real-time capture already follows
  ; the sky's own darkening between those steps.
  (bind skt (* (- 1.0 (* 0.25 rn)) (+ 1.0 (* 0.8 day))))
  (if (> (Math|Float|Absolute(Float) (- skt (Variables|Default|GetSkyNow))) 0.2)
    (Variables|Default|SetSkyNow skt)
    (Rendering|Components|SkyLight|SetIntensity :self (Variables|Default|GetSkyComp) :NewIntensity skt))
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
