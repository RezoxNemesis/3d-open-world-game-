"""Fix the hero's locomotion: the MetaHuman-retargeted walk/jog clips carry their forward travel in the PELVIS
(root stays at 0), so the body ran up to 4 m (walk) / 10 m (jog) ahead of the capsule and snapped back every loop.
This removes the linear travel from the pelvis track (keeping the natural bob and sway), then matches the
blend space sample speeds to the clips' real travel speed so the feet plant without sliding.
import anim_inplace as a; a.fix()"""
import unreal

L = unreal.AnimationLibrary
BS = "/Game/Lumen/Hero/MH/BS_Idle_Walk_Run_MH"


def travel(anim, bone="pelvis"):
    n = L.get_num_frames(anim)
    p0 = L.get_bone_pose_for_frame(anim, bone, 0, False).translation
    p1 = L.get_bone_pose_for_frame(anim, bone, n, False).translation
    return n, unreal.Vector(p1.x - p0.x, p1.y - p0.y, 0.0)


def make_in_place(anim, bone="pelvis", min_travel=20.0):
    n, d = travel(anim, bone)
    dist = (d.x ** 2 + d.y ** 2) ** 0.5
    if dist < min_travel:
        return 0.0
    pos, rot, scl = [], [], []
    for f in range(n + 1):
        t = L.get_bone_pose_for_frame(anim, bone, f, False)
        k = f / float(n)
        p = t.translation
        pos.append(unreal.Vector(p.x - d.x * k, p.y - d.y * k, p.z))
        q = t.rotation
        rot.append(unreal.Quat(q.x, q.y, q.z, q.w))
        s = t.scale3d
        scl.append(unreal.Vector(s.x, s.y, s.z))
    ctl = anim.get_editor_property("controller")
    ctl.open_bracket(unreal.Text("in place"), False)
    ctl.set_bone_track_keys(bone, pos, rot, scl, False)
    ctl.close_bracket(False)
    unreal.EditorAssetLibrary.save_loaded_asset(anim)
    return dist / anim.get_play_length()     # cm/s the clip used to travel


def fix():
    bs = unreal.load_asset(BS)
    samples = list(bs.get_editor_property("sample_data"))
    speeds, done = {}, {}
    for s in samples:
        a = s.get_editor_property("animation")
        if a is None or a.get_path_name() in done:
            continue
        before = travel(a)[1]
        v = make_in_place(a)
        done[a.get_path_name()] = v
        after = travel(a)[1]
        speeds[a.get_name()] = (round(v), round((before.x ** 2 + before.y ** 2) ** 0.5), round((after.x ** 2 + after.y ** 2) ** 0.5))
    # sample speeds = the real travel speed of each row (walk row, jog row)
    walk = done.get("/Game/Lumen/Hero/MH/MF_Unarmed_Walk_Fwd_MH.MF_Unarmed_Walk_Fwd_MH") or 280.0
    jog = done.get("/Game/Lumen/Hero/MH/MF_Unarmed_Jog_Fwd_MH.MF_Unarmed_Jog_Fwd_MH") or 556.0
    new = []
    for s in samples:
        v = s.get_editor_property("sample_value")
        y = v.y
        if 200 < y < 400:
            y = walk
        elif y > 400:
            y = jog
        s.set_editor_property("sample_value", unreal.Vector(v.x, y, v.z))
        new.append(s)
    bs.set_editor_property("sample_data", new)
    unreal.EditorAssetLibrary.save_loaded_asset(bs)
    return {"walk": round(walk), "jog": round(jog), "clips": speeds}
