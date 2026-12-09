"""Editor viewport snapshots of a placed Lumen GT, car-space camera positions (UE cm).
import gt_view as v; v.shot('top34', (-450,-420,330))  -> ~/Games/LumenCity/shots/gt_ue_top34.png (one per call)"""
import math
import unreal

OUT = "/home/vikas/Games/LumenCity/shots/"


def shot(name, eye, look=(0, 0, 40), car="LumenGT_2", res=(1280, 720)):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = [x for x in eas.get_all_level_actors() if x.get_actor_label() == car][0]
    T = a.get_actor_transform()
    e, c = T.transform_location(unreal.Vector(*eye)), T.transform_location(unreal.Vector(*look))
    d = c - e
    rot = unreal.Rotator(0, math.degrees(math.atan2(d.z, (d.x ** 2 + d.y ** 2) ** 0.5)), math.degrees(math.atan2(d.y, d.x)))
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(e, rot)
    unreal.AutomationLibrary.take_high_res_screenshot(res[0], res[1], OUT + "gt_ue_%s.png" % name)
    return OUT + "gt_ue_%s.png" % name
