; swimming: in the sea (physics water volume) the hero plays the front crawl when moving and treads water when
; still (tools/blender/swim_anims.py, played in the anim graph's DefaultSlot); back on land the slot stops.
(fn SwimAnims ()
  (bind hc (Game|GetPlayerCharacter 0))
  (Utilities|IsValid hc
    (:"Is Valid"
      (bind ai (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self hc)))
      (bind sw (Movement|IsSwimming (Class|Character|GetCharacterMovement hc)))
      (bind spd (Math|Vector|VectorLength (Transformation|GetVelocity hc)))
      (bind diving (or (or (Game|Player|IsInputKeyDown (Game|GetPlayerController 0) "C") (Game|Player|IsInputKeyDown (Game|GetPlayerController 0) "LeftControl")) (Utilities|HasLaunchOption "clipdive")))
      (bind want (select sw (select diving 3.0 (select (> spd 60.0) 2.0 1.0)) 0.0))
      (if (!= want (Variables|Default|GetSwimState))
        (Variables|Default|SetSwimState want)
        (Development|PrintString :InString (Utilities|String|Append "SWIMSTATE " (Utilities|String|ToString(Float) want)) :bPrintToScreen false :bPrintToLog true)
        (if (== want 0.0)
          (Animation|Montage|StopSlotAnimation :self ai :InBlendOutTime 0.3 :SlotNodeName "DefaultSlot"))
        (if (== want 1.0)
          (Animation|Montage|PlaySlotAnimationasDynamicMontage :self ai :Asset "/Game/Lumen/Anims/A_SwimIdle.A_SwimIdle" :SlotNodeName "DefaultSlot" :BlendInTime 0.35 :BlendOutTime 0.3 :LoopCount 100000))
        (if (== want 2.0)
          (Animation|Montage|PlaySlotAnimationasDynamicMontage :self ai :Asset "/Game/Lumen/Anims/A_Swim.A_Swim" :SlotNodeName "DefaultSlot" :BlendInTime 0.35 :BlendOutTime 0.3 :LoopCount 100000))
        (if (== want 3.0)
          (Animation|Montage|PlaySlotAnimationasDynamicMontage :self ai :Asset "/Game/Lumen/Anims/A_SwimDive.A_SwimDive" :SlotNodeName "DefaultSlot" :BlendInTime 0.3 :BlendOutTime 0.3 :LoopCount 100000))))
    (:"Is Not Valid")))
