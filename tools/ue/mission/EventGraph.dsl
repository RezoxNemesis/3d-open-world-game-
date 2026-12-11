; BP_Mission: Lumen City's story missions as data (tools/ue/missions_ue.py fills the arrays from missions_act1.py).
; Missions m: MStart[m] = first step, MLoc[m] = start marker (yellow on the minimap, a ring on the ground); a mission
; becomes available when the one before it is passed. Walk into the marker (4 m) to start. Steps, by SType:
;   0 SAY    lines SA..SB of BP_Dialogue, one after another (each waits for the line's subtitle time)
;   1 GOTO   reach SLoc within SRad (on foot or in a vehicle)
;   2 RIDE   reach SLoc within SRad in a vehicle
;   3 MOUNT  get on / in any vehicle
;   4 FIGHT  SA Syndicate men spawn around SLoc; beat them all (they count when their HP is 0 or they are gone)
;   5 WAIT   SA seconds
;   6 RESCUE a person (BP_Civilian, told to stay put) appears at SLoc (a balcony); pull them down to Vikas with the web
;            (they count when within 4.5 m of him and 3 m below SLoc); SA seconds to do it, else they reset and he retries
;  13 CHECK  a race checkpoint: reach SLoc within SRad; SA > 0 on the first one starts the clock (SA seconds for the
;            whole run) and Zoya's car (BP_Rival); out of time or Zoya home first -> MISSION FAILED and the mission restarts; SB >= 0: a line said on passing
;  15 CLIMB  reach SLoc within SRad in 3D (up a crane, a tower) while storm gusts shove Vikas sideways every 4-7 s;
;           the first gust: bark SA, the third: bark SB
;  16 TRAIN  the metro (BP_MetroTrain): SA 1 board - the train stands at its first stop, Vikas is put in the middle
;           coach at SLoc and Inspector Kadam (NpcRole 14) beside him; SA 2 ride until the train stands at another
;           station; SA 3 emergency brake (the train holds); SA 4 release it.  A FIGHT with no SLoc spawns its men
;           in single file along the middle coach (the hit team boarding)
;  17 WARP   a lift ride / a cut: fade to black, put Vikas at SLoc, fade in
;  18 PARTY  a gathering at SLoc: the host (cast NpcRole SA: 10 + look) stands at SLoc facing back into the room, SB
;           guests (people of the city, standing still) at the PartyLoc places; the host is the step's Guide
;  19 CHASE  the rider (Kabir, NpcRole 31) flees on BP_Chaser along its route; catch him within 7 m (SA, SB barks)
;  20 SEA    the speedboats (BP_Speedboat) run out past the lighthouse; reach the drop point SLoc within 60 m (SA, SB barks)
;  21 DIVE   a crate on the seabed at SLoc: reach it (3 m), then back aboard the nearest fishing boat
;  14 VEHICLE spawn a vehicle at SLoc for the mission (SA 0 bike, 1 car, 2 boat, 3 Syndicate truck; SB = yaw), then on at once
;  10 GUIDE  (SA > 0: the guide is cast as look SA-1, e.g. 19 = Aai in her kurti)
;  12 FIRE   SA 1 lights / 0 puts out the fires (BP_Fire) within 30 m of SLoc
;  11 SNEAK guards at GLoc/GYaw hold their posts; heard (9 m): bark SA then SA+1; seen (14 m, front cone, line of
;            sight): bark SB, 2 stars; passed at SLoc (within SRad, same floor)
;   7 ESCAPE the police come for him at SA stars; passed when the wanted level is back to 0 (BP_StreetLife: heat clears
;            20 s after the last cop was within 40 m)
;   8 TIME (fades through black)   the clock jumps to SA o'clock (BP_TimeOfDay), e.g. 23 for a night mission
;   9 RAIN   rain to SA percent at once (BP_TimeOfDay RainTarget/RainNow; the weather cycle takes over later)
;  10 GUIDE  like GOTO, but a guide (Bablu) waits at SLoc: spawned once, then moved ahead to each next GUIDE point
; SText is the objective line the HUD shows. Passing the last step: "MISSION PASSED" for 4 s, the next one unlocks.
(event EventBeginPlay
  (Variables|Default|SetActive -1)
  (Variables|Default|SetSayI -1)
  ; the first ~6 s after the city loads stutter while it streams in: start black and fade in once it has settled
  ; (-nofade: test runs that record from the first frame)
  (if (not (Utilities|HasLaunchOption "nofade"))
    (CameraFades|StartCameraFade :self (Game|GetPlayerCameraManager 0) :FromAlpha 1.0 :ToAlpha 1.0 :Duration 0.0 :bHoldWhenFinished true)
    (Utilities|FlowControl|Delay 6.0)
    (CameraFades|StartCameraFade :self (Game|GetPlayerCameraManager 0) :FromAlpha 1.0 :ToAlpha 0.0 :Duration 1.5 :bHoldWhenFinished false)))

(event EventTick (DeltaSeconds)
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind pawn (Game|GetPlayerPawn 0))
  (bind ploc (Transformation|GetActorLocation :self pawn))
  (bind act (Variables|Default|GetActive))
  (if (< act 0)
    ; free roam: the next mission's start marker (-racetest: straight to Mission 8, the Marine Drive race)
    (if (and (Utilities|HasLaunchOption "racetest") (< (Variables|Default|GetPassed) 7))
      (Variables|Default|SetPassed 7))
    ; -act2test: straight to Mission 9 (the missions after the race)
    (if (and (Utilities|HasLaunchOption "act2test") (< (Variables|Default|GetPassed) 8))
      (Variables|Default|SetPassed 8))
    ; -act2ftest: straight to Mission 15 (Sea Route)
    (if (and (Utilities|HasLaunchOption "act2ftest") (< (Variables|Default|GetPassed) 14))
      (Variables|Default|SetPassed 14))
    ; -act2etest: straight to Mission 14 (Kabir)
    (if (and (Utilities|HasLaunchOption "act2etest") (< (Variables|Default|GetPassed) 13))
      (Variables|Default|SetPassed 13))
    ; -act2dtest: straight to Mission 13 (Gala Rehearsal)
    (if (and (Utilities|HasLaunchOption "act2dtest") (< (Variables|Default|GetPassed) 12))
      (Variables|Default|SetPassed 12))
    ; -act2ctest: straight to Mission 12 (Kadam's File)
    (if (and (Utilities|HasLaunchOption "act2ctest") (< (Variables|Default|GetPassed) 11))
      (Variables|Default|SetPassed 11))
    ; -act2btest: straight to Mission 11 (Crane Ghosts)
    (if (and (Utilities|HasLaunchOption "act2btest") (< (Variables|Default|GetPassed) 10))
      (Variables|Default|SetPassed 10))
    (bind nm (Variables|Default|GetPassed))
    (if (< nm (Utilities|Array|Length (Variables|Default|GetMStart)))
      (if (Utilities|HasLaunchOption "misstest")
        (Transformation|SetActorLocation :self pawn :NewLocation (+ (Utilities|Array|Get(acopy) (Variables|Default|GetMLoc) nm) (Math|Vector|MakeVector 0.0 0.0 120.0)) :bSweep false :bTeleport true))
      (bind dm (- ploc (Utilities|Array|Get(acopy) (Variables|Default|GetMLoc) nm)))
      (if (< (Math|Vector|VectorLength (Math|Vector|MakeVector (.x dm) (.y dm) 0.0)) 400.0)
        (Variables|Default|SetActive nm)
        (Variables|Default|SetRaceEnd 0.0)
        ; a mission starts on foot: step off the bike or out of the car first (a RIDE/MOUNT step mounts again)
        (if (not (Utilities|ClassIsChildOf (Utilities|GetClass pawn) "/Script/Engine.Character"))
          (Class|BPDriveManager|ToggleDrive :self (Actor|GetActorOfClass "/Game/Lumen/BP_DriveManager.BP_DriveManager_C")))
        (Variables|Default|SetStep (Utilities|Array|Get(acopy) (Variables|Default|GetMStart) nm))
        (Variables|Default|SetStepT now)
        (Variables|Default|SetSayI -1)
        (Variables|Default|SetBanner (Utilities|Array|Get(acopy) (Variables|Default|GetMName) nm))
        (Variables|Default|SetBannerUntil (+ now 3.5))))
    (else
      (bind st (Variables|Default|GetStep))
      (bind ty (Utilities|Array|Get(acopy) (Variables|Default|GetSType) st))
      (bind sa (Utilities|Array|Get(acopy) (Variables|Default|GetSA) st))
      (bind sloc (Utilities|Array|Get(acopy) (Variables|Default|GetSLoc) st))
      (bind dv (- ploc sloc))
      (bind d2 (Math|Vector|VectorLength (Math|Vector|MakeVector (.x dv) (.y dv) 0.0)))
      (bind onfoot (Utilities|ClassIsChildOf (Utilities|GetClass pawn) "/Script/Engine.Character"))
      (bind dlg (Actor|GetActorOfClass "/Game/Lumen/Dialogue/BP_Dialogue.BP_Dialogue_C"))
      ; launch option -misstest: the missions play themselves (test runs): targets are reached by teleport, the bike
      ; is mounted, a fight's men are removed after 2 s, and each line waits 0.3 s instead of its full length
      (if (Utilities|HasLaunchOption "misstest")
        (if (or (or (or (or (== ty 1) (== ty 2)) (== ty 15)) (and (== ty 13) (not (Utilities|HasLaunchOption "racetest")))) (and (== ty 11) (> (- now (Variables|Default|GetStepT)) 1.0)))
          (Transformation|SetActorLocation :self pawn :NewLocation (+ sloc (Math|Vector|MakeVector 0.0 0.0 120.0)) :bSweep false :bTeleport true))
        (if (and (and (== ty 3) onfoot) (> (- now (Variables|Default|GetStepT)) 0.5))
          (Transformation|SetActorLocation :self pawn :NewLocation (+ sloc (Math|Vector|MakeVector 160.0 0.0 120.0)) :bSweep false :bTeleport true)
          (Variables|Default|SetStepT now)
          (Class|BPDriveManager|ToggleDrive :self (Actor|GetActorOfClass "/Game/Lumen/BP_DriveManager.BP_DriveManager_C")))
        (if (and (== ty 4) (> (- now (Variables|Default|GetStepT)) 2.0))
          (for ge (Actor|GetAllActorsOfClass :ActorClass "/Game/Variant_Combat/Blueprints/AI/BP_CombatEnemy.BP_CombatEnemy_C")
            (bind gciv (Utilities|Casting|CastToBP_Civilian :Object ge)
              (:then (if (== (Class|BPCivilian|GetNpcRole :self gciv) 1) (Actor|DestroyActor :self ge)))
              (:CastFailed (Actor|DestroyActor :self ge)))))
        (if (and (== ty 0) (> (Class|BPDialogue|GetSubUntil :self dlg) (+ now 0.3)))
          (Class|BPDialogue|SetSubUntil :self dlg :SubUntil (+ now 0.3))))
      ; the step's handler (function graphs keep each graph small enough to compile)
      (Variables|Default|SetCNow now)
      (Variables|Default|SetCPawn pawn)
      (Variables|Default|SetCPLoc ploc)
      (Variables|Default|SetCDlg dlg)
      (if (or (or (or (or (== ty 0) (== ty 1)) (or (== ty 2) (== ty 3))) (or (or (== ty 5) (== ty 7)) (or (== ty 8) (== ty 9)))) (or (or (== ty 12) (== ty 14)) (== ty 17)))
        (CallFunction|StepsA))
      (if (or (or (== ty 4) (== ty 6)) (or (== ty 10) (== ty 18)))
        (CallFunction|StepsB))
      (if (or (== ty 11) (== ty 13))
        (CallFunction|StepsC))
      (if (or (or (or (== ty 15) (== ty 16)) (== ty 19)) (or (== ty 20) (== ty 21)))
        (CallFunction|StepsD)))))
