; motorbike: the rider's hands on the grips (Front-mesh space, cm, from tools/blender/bike_build.py via bike_ue.py)
(fn BikeHands ()
  (bind _returnvalue_1 (Pawn|GetControlledPawn (Game|GetPlayerController 0)))
  (bind bike (Utilities|Casting|CastToBP_Motorbike :Object _returnvalue_1)
    (:then
      (bind rider (Utilities|Casting|CastToCharacter :Object (Variables|Default|GetDriver))
        (:then
          (bind rai (Utilities|Casting|CastToABP_Hero_Combat_MH :Object (Components|SkeletalMesh|GetAnimInstance (Class|Character|GetMesh :self rider)))
            (:then
              (bind ftx (Transformation|GetWorldTransform :self (Class|BPMotorbike|GetFront :self bike)))
              (Class|ABPHeroCombatMH|SetWheelL :self rai :WheelL (Math|Transform|TransformLocation ftx (Math|Vector|MakeVector -15.1 -30.0 13.7)))
              (Class|ABPHeroCombatMH|SetWheelR :self rai :WheelR (Math|Transform|TransformLocation ftx (Math|Vector|MakeVector -15.1 30.0 13.7)))
              (Class|ABPHeroCombatMH|SetHandIK :self rai :HandIK 1.0))
            (:CastFailed)))
        (:CastFailed)))
    (:CastFailed)))
