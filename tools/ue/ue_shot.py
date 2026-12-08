"""Render a still from the editor world without the viewport (SceneCapture2D -> PNG).
Use from the editor's Python:  import ue_shot; ue_shot.shot(cam_loc, look_at, path, w, h, fov)"""
import os
import unreal


def shot(cam, target, path, w=960, h=540, fov=60.0):
    world = unreal.EditorLevelLibrary.get_editor_world()
    rt = unreal.RenderingLibrary.create_render_target2d(world, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    rot = unreal.MathLibrary.find_look_at_rotation(cam, target)
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SceneCapture2D, cam, rot)
    c = a.get_component_by_class(unreal.SceneCaptureComponent2D)
    c.set_editor_property("texture_target", rt)
    c.set_editor_property("fov_angle", fov)
    c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
    c.capture_scene()
    d, f = os.path.split(path)
    unreal.RenderingLibrary.export_render_target(world, rt, d, f)
    a.destroy_actor()
    return path
