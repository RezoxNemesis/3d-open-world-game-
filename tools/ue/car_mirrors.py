"""Live mirrors for the Lumen GT: three SceneCapture2D components on BP_LumenGT (left / right door mirrors, inside
rear-view mirror) render into render targets that the GTMirrorL/R/In material slots show.  Captures run only while
the player drives this car (SetCaptureEveryFrame in the drive manager), so parked cars cost nothing.
Run in the editor:  import car_mirrors as m; m.build()"""
import unreal

GT = "/Game/Lumen/Vehicles/LumenGT"
MAT = GT + "/Materials"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
ML = unreal.MaterialEditingLibrary
SDS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
LIB = unreal.SubobjectDataBlueprintFunctionLibrary

# car space, UE cm (x fwd, y right, z up from the cabin floor); glass centres from tools/blender/sport_body.py
MIRRORS = {
    "L": dict(loc=(86.0, -96.0, 76.0), yaw=191.0, fov=34.0, size=(384, 192)),
    "R": dict(loc=(86.0, 96.0, 76.0), yaw=169.0, fov=34.0, size=(384, 192)),
    "In": dict(loc=(30.0, 0.0, 88.0), yaw=180.0, fov=50.0, size=(512, 128)),
}


def _rt(tag, size):
    path = "%s/RT_GTMirror%s" % (GT, tag)
    if EAL.does_asset_exist(path):
        rt = unreal.load_asset(path)
    else:
        rt = AT.create_asset("RT_GTMirror" + tag, GT, unreal.TextureRenderTarget2D, unreal.TextureRenderTargetFactoryNew())
    rt.set_editor_property("size_x", size[0])
    rt.set_editor_property("size_y", size[1])
    rt.set_editor_property("render_target_format", unreal.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("clear_color", unreal.LinearColor(0.02, 0.02, 0.025, 1))
    EAL.save_loaded_asset(rt)
    return rt


def _material(tag, rt):
    path = "%s/M_GTMirror%s" % (MAT, tag)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset("M_GTMirror" + tag, MAT, unreal.Material, unreal.MaterialFactoryNew())
    tex = ML.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
    tex.set_editor_property("texture", rt)
    tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    k = ML.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 250)
    k.set_editor_property("r", 0.9)
    mul = ML.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 0)
    ML.connect_material_expressions(tex, "RGB", mul, "A")
    ML.connect_material_expressions(k, "", mul, "B")
    ML.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    black = ML.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -250, 200)
    black.set_editor_property("constant", unreal.LinearColor(0.01, 0.01, 0.01, 1))
    ML.connect_material_property(black, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = ML.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 300)
    rough.set_editor_property("r", 0.05)
    ML.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    ML.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def _slots(skm, mats):
    ms = list(skm.get_editor_property("materials"))
    hit = []
    for i, sm in enumerate(ms):
        name = str(sm.get_editor_property("material_slot_name"))
        for tag, m in mats.items():
            if name == "GTMirror" + tag:
                sm.set_editor_property("material_interface", m)
                ms[i] = sm
                hit.append(name)
    skm.set_editor_property("materials", ms)
    EAL.save_loaded_asset(skm)
    return hit


def _captures(rts):
    bp = unreal.load_asset(GT + "/BP_LumenGT")
    handles = {}
    for h in SDS.k2_gather_subobject_data_for_blueprint(bp):
        o = LIB.get_object(LIB.get_data(h))
        if o:
            handles[o.get_name().replace("_GEN_VARIABLE", "")] = (h, o)
    root = [h for n, (h, o) in handles.items() if n.startswith("Default__")][0]
    mesh_h = handles["VehicleMesh"][0]
    made = []
    for tag, spec in MIRRORS.items():
        name = "MirrorCap" + tag
        if name in handles:
            SDS.delete_subobject(root, handles[name][0], bp)
        p = unreal.AddNewSubobjectParams()
        p.set_editor_property("parent_handle", mesh_h)
        p.set_editor_property("new_class", unreal.SceneCaptureComponent2D)
        p.set_editor_property("blueprint_context", bp)
        h, fail = SDS.add_new_subobject(p)
        SDS.rename_subobject(h, unreal.Text(name))
        o = LIB.get_object(LIB.get_data(h))
        o.set_editor_property("relative_location", unreal.Vector(*spec["loc"]))
        o.set_editor_property("relative_rotation", unreal.Rotator(0, 0, spec["yaw"]))
        o.set_editor_property("fov_angle", spec["fov"])
        o.set_editor_property("texture_target", rts[tag])
        o.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        o.set_editor_property("capture_every_frame", False)
        o.set_editor_property("capture_on_movement", False)
        o.set_editor_property("component_tags", ["MirrorCap"])
        o.set_editor_property("max_view_distance_override", 9000.0)
        o.set_editor_property("lod_distance_factor", 3.0)
        sfs = []
        for f in ("DynamicShadows", "AmbientOcclusion", "VolumetricFog", "LumenGlobalIllumination", "LumenReflections",
                  "ScreenSpaceReflections", "MotionBlur", "Bloom", "ContactShadows", "DistanceFieldAO", "Grass",
                  "Particles", "Decals"):        # mirrors are small: skip the expensive passes
            sf = unreal.EngineShowFlagsSetting()
            sf.set_editor_property("show_flag_name", f)
            sf.set_editor_property("enabled", False)
            sfs.append(sf)
        o.set_editor_property("show_flag_settings", sfs)
        made.append(name)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return made


def build():
    rts = {t: _rt(t, s["size"]) for t, s in MIRRORS.items()}
    mats = {t: _material(t, rts[t]) for t in MIRRORS}
    skm = unreal.load_asset(GT + "/SKM_LumenGT")
    return {"slots": _slots(skm, mats), "captures": _captures(rts)}
