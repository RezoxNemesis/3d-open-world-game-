; BP_Dialogue: plays Lumen City's voiced lines (tools/ue/dialogue_ue.py fills the arrays from the VolTune manifest).
; Lines are integer indices (Content/Lumen/Dialogue/dialogue_ids.json maps "m02_the_stall_05" -> index, bark group -> id).
; Say(I): the line's sound at the actor in Speaker (set it first; 2D when none), its subtitle on the HUD for its length,
; and a mouth-open value (0..1, 30 per second, from VolTune's lip-sync) in MouthOpen for the speaker's face.
; Bark(G): a random line of bark group G, never the same line twice in a row, at most one bark per 1.2 s.
(fn Say (I)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (Variables|Default|SetCur I)
  (Variables|Default|SetCurT now)
  (Variables|Default|SetSub (Utilities|Array|Get(acopy) (Variables|Default|GetDSub) I))
  (Development|PrintString :InString (Utilities|String|Append "SAY " (Utilities|Array|Get(acopy) (Variables|Default|GetDSub) I)) :bPrintToScreen false :bPrintToLog true)
  (Variables|Default|SetSubUntil (+ now (+ (Utilities|Array|Get(acopy) (Variables|Default|GetDDur) I) 0.4)))
  ; the sound last: IsValid is a branching node (Is Valid / Is Not Valid) that ends the flow
  (Utilities|IsValid (Variables|Default|GetSpeaker)
    (:"Is Valid"
      (Audio|PlaySoundatLocation :Sound (Utilities|Array|Get(acopy) (Variables|Default|GetDSnd) I)
        :Location (Transformation|GetActorLocation :self (Variables|Default|GetSpeaker)) :VolumeMultiplier 1.0
        :AttenuationSettings "/Game/Lumen/Audio/SA_Traffic.SA_Traffic"))
    (:"Is Not Valid"
      (Audio|PlaySound2D :Sound (Utilities|Array|Get(acopy) (Variables|Default|GetDSnd) I) :VolumeMultiplier 1.0))))
