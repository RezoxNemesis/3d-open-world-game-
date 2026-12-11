; BP_Fire (tools/ue/fire_ue.py): Level follows On over ~1.5 s; the whole fire grows from 30 % to full size with it,
; the orange glow flickers (two sines at odd rates plus a per-fire seed), the crackle plays while it burns.
(event EventBeginPlay
  (Variables|Default|SetSeed (Math|Random|RandomFloatinRange 0.0 100.0)))

(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind lv (Math|Interpolation|FInterpTo :Current (Variables|Default|GetLevel)
    :Target (select (Variables|Default|GetOn) 1.0 0.0) :DeltaTime DeltaSeconds :InterpSpeed 1.4))
  (Variables|Default|SetLevel lv)
  (bind vis (> lv 0.01))
  (Rendering|SetActorHiddenInGame :bNewHidden (not vis))
  (bind sz (+ 0.3 (* 0.7 lv)))
  (Transformation|SetActorScale3D :NewScale3D (Math|Vector|MakeVector sz sz sz))
  (bind sd (Variables|Default|GetSeed))
  (bind fl (+ 1.0 (+ (* 0.28 (Math|Trig|Sin(Radians) (+ (* now 13.0) sd))) (* 0.17 (Math|Trig|Sin(Radians) (+ (* now 29.7) (* sd 2.0)))))))
  (Rendering|Components|Light|SetIntensity :self (Variables|Default|GetGlow) :NewIntensity (* (* 650.0 lv) fl))
  (if (and (> lv 0.05) (not (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetCrackle))))
    (Audio|Components|Audio|Play :self (Variables|Default|GetCrackle) :StartTime 0.0))
  (if (and (< lv 0.02) (Audio|Components|Audio|IsPlaying :self (Variables|Default|GetCrackle)))
    (Audio|Components|Audio|Stop :self (Variables|Default|GetCrackle)))
  (Audio|Components|Audio|SetVolumeMultiplier :self (Variables|Default|GetCrackle) :NewVolumeMultiplier (Math|Float|Max(Float) lv 0.01)))
