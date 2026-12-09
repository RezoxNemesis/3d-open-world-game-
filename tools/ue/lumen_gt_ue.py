"""Lumen GT in Unreal: materials for SKM_LumenGT (one real Material per slot, built from the Blender look),
physics asset (one box on the root), anim BP (Chaos WheelController + door/hood/trunk/steering/seat bone drivers).
Run in the editor:  import lumen_gt_ue as g; g.materials(); ..."""
import os
import unreal

DST = "/Game/Lumen/Vehicles/LumenGT"
MATDIR = DST + "/Materials"
MESH = DST + "/SKM_LumenGT"
ML = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary

# slot: (rgb linear, metallic, roughness, emissive (r,g,b,strength) or None, opacity or None, clearcoat, textured)
LOOK = {
    "GTPaint": ((0.012, 0.045, 0.16), 0.85, 0.22, None, None, True, False),
    "GTGlass": ((0.02, 0.025, 0.03), 0.0, 0.03, None, 0.28, False, False),
    "GTBlackGloss": ((0.006, 0.006, 0.007), 0.0, 0.12, None, None, True, False),
    "GTTrimBlack": ((0.015, 0.015, 0.016), 0.0, 0.5, None, None, False, True),
    "GTDRL": ((0.9, 0.95, 1.0), 0.0, 0.3, (0.85, 0.92, 1.0, 25.0), None, False, False),
    "GTTail": ((0.5, 0.0, 0.0), 0.0, 0.3, (1.0, 0.02, 0.01, 18.0), None, False, False),
    "GTLens": ((0.05, 0.05, 0.06), 0.6, 0.05, None, None, True, False),
    "GTTip": ((0.6, 0.6, 0.62), 1.0, 0.25, None, None, False, False),
    "GTInner": ((0.01, 0.01, 0.011), 0.0, 0.8, None, None, False, False),
    "GTMesh": ((0.01, 0.01, 0.011), 0.0, 0.6, None, None, False, True),
    "GTMirror": ((0.95, 0.95, 0.95), 1.0, 0.02, None, None, False, False),
    "LumenChrome": ((0.92, 0.93, 0.95), 1.0, 0.08, None, None, False, False),
    "LumenStarLit": ((0.6, 0.9, 1.0), 0.0, 0.2, (0.55, 0.92, 1.0, 30.0), None, False, False),
    "LumenCyanLit": ((0.0, 0.62, 0.85), 0.0, 0.3, (0.0, 0.62, 0.85, 15.0), None, False, False),
    "LumenSillPlate": ((0.02, 0.02, 0.022), 0.8, 0.25, None, None, False, False),
    "LumenCyanPaint": ((0.0, 0.62, 0.85), 0.3, 0.25, None, None, True, False),
    "SeatFabric": ((0.04, 0.04, 0.043), 0.0, 0.92, None, None, False, True),
    "SeatInsert": ((0.055, 0.055, 0.058), 0.0, 0.95, None, None, False, True),
    "DashPlastic": ((0.03, 0.03, 0.032), 0.0, 0.55, None, None, False, True),
    "SoftTouch": ((0.045, 0.045, 0.048), 0.0, 0.7, None, None, False, True),
    "PianoBlack": ((0.008, 0.008, 0.009), 0.0, 0.15, None, None, True, False),
    "Carpet": ((0.018, 0.018, 0.019), 0.0, 0.98, None, None, False, True),
    "MatRubber": ((0.012, 0.012, 0.012), 0.0, 0.8, None, None, False, True),
    "Chrome": ((0.85, 0.85, 0.87), 1.0, 0.12, None, None, False, False),
    "SatinSilver": ((0.55, 0.56, 0.58), 1.0, 0.35, None, None, False, False),
    "Belt": ((0.025, 0.025, 0.027), 0.0, 0.75, None, None, False, True),
    "BuckleRed": ((0.7, 0.02, 0.02), 0.0, 0.35, None, None, False, False),
    "Screen": ((0.01, 0.01, 0.012), 0.0, 0.15, (0.06, 0.16, 0.30, 4.0), None, False, False),
    "Dial": ((0.006, 0.006, 0.007), 0.0, 0.3, None, None, False, False),
    "DialMarks": ((0.9, 0.9, 0.9), 0.0, 0.4, (0.95, 0.95, 1.0, 3.0), None, False, False),
    "DialNeedle": ((1.0, 0.25, 0.05), 0.0, 0.4, (1.0, 0.2, 0.02, 6.0), None, False, False),
    "MeterRed": ((0.6, 0.02, 0.01), 0.0, 0.3, (1.0, 0.05, 0.02, 10.0), None, False, False),
    "ButtonAmber": ((0.9, 0.55, 0.05), 0.0, 0.4, (1.0, 0.5, 0.0, 4.0), None, False, False),
    "VentDark": ((0.004, 0.004, 0.004), 0.0, 0.6, None, None, False, False),
    "FrameEcoat": ((0.018, 0.018, 0.02), 0.3, 0.45, None, None, False, True),
    "RawSteel": ((0.35, 0.35, 0.36), 1.0, 0.4, None, None, False, False),
    "CastAlu": ((0.55, 0.56, 0.58), 1.0, 0.35, None, None, False, False),
    "RimGunmetal": ((0.26, 0.27, 0.285), 1.0, 0.25, None, None, True, False),
    "RimMachined": ((0.45, 0.46, 0.48), 1.0, 0.2, None, None, False, False),
    "TyreRubber": ((0.02, 0.02, 0.021), 0.0, 0.85, None, None, False, True),
    "BrakeDisc": ((0.32, 0.31, 0.30), 1.0, 0.45, None, None, False, False),
    "Caliper": ((0.0, 0.62, 0.85), 0.2, 0.3, None, None, False, True),
    "SpringYellow": ((0.85, 0.58, 0.04), 0.1, 0.35, None, None, True, False),
    "ZincGold": ((0.75, 0.55, 0.15), 1.0, 0.3, None, None, False, False),
    "Hose": ((0.012, 0.012, 0.012), 0.0, 0.6, None, None, False, True),
    "RadiatorCore": ((0.03, 0.03, 0.032), 0.6, 0.5, None, None, False, False),
    "Exhaust": ((0.30, 0.27, 0.24), 1.0, 0.5, None, None, False, False),
    "Battery": ((0.02, 0.02, 0.022), 0.0, 0.5, None, None, False, True),
    "DoorVinyl": ((0.035, 0.035, 0.037), 0.0, 0.6, None, None, False, True),
}
TWO_SIDED = {"GTGlass", "GTInner", "Carpet", "SeatFabric", "SeatInsert", "DoorVinyl", "SoftTouch", "DashPlastic", "GTTrimBlack"}


def _tex(name):
    p = "%s/%s" % (DST, name)
    return unreal.load_asset(p) if EAL.does_asset_exist(p) else None


def material(name):
    path = "%s/M_%s" % (MATDIR, name)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    rgb, met, rough, emit, opac, coat, textured = LOOK[name]
    m = AT.create_asset("M_" + name, MATDIR, unreal.Material, unreal.MaterialFactoryNew())

    def c3(v, y):
        e = ML.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, y)
        e.set_editor_property("constant", unreal.LinearColor(v[0], v[1], v[2], 1)); return e

    def c1(v, y):
        e = ML.create_material_expression(m, unreal.MaterialExpressionConstant, -500, y)
        e.set_editor_property("r", v); return e
    bc, nm = (_tex(name + "_BC"), _tex(name + "_N")) if textured else (None, None)
    if bc:
        t = ML.create_material_expression(m, unreal.MaterialExpressionTextureSample, -700, 0)
        t.set_editor_property("texture", bc)
        ML.connect_material_property(t, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        ML.connect_material_property(c3(rgb, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    if nm:
        nm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        nm.set_editor_property("srgb", False)
        EAL.save_loaded_asset(nm)
        n = ML.create_material_expression(m, unreal.MaterialExpressionTextureSample, -700, 300)
        n.set_editor_property("texture", nm)
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        ML.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    ML.connect_material_property(c1(met, 100), "", unreal.MaterialProperty.MP_METALLIC)
    ML.connect_material_property(c1(rough, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emit:
        ML.connect_material_property(c3([emit[i] * emit[3] for i in range(3)], 400), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if opac is not None:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        ML.connect_material_property(c1(opac, 500), "", unreal.MaterialProperty.MP_OPACITY)
        ML.connect_material_property(c1(1.0, 600), "", unreal.MaterialProperty.MP_SPECULAR)
    if coat:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
        for prop, v, y in (("MP_CUSTOM_DATA0", 1.0, 700), ("MP_CUSTOM_DATA1", 0.03, 800), ("MP_CLEAR_COAT", 1.0, 700),
                           ("MP_CLEAR_COAT_ROUGHNESS", 0.03, 800)):
            if hasattr(unreal.MaterialProperty, prop):
                ML.connect_material_property(c1(v, y), "", getattr(unreal.MaterialProperty, prop))
    if name in TWO_SIDED:
        m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_skeletal_mesh", True)
    ML.recompile_material(m)
    EAL.save_asset(path)
    return m


def materials():
    mesh = unreal.load_asset(MESH)
    mats = mesh.get_editor_property("materials")
    out, made, missing = [], {}, []
    for s in mats:
        slot = str(s.get_editor_property("material_slot_name"))
        base = slot.split(".")[0]
        if base in LOOK:
            if base not in made:
                made[base] = material(base)
            s.set_editor_property("material_interface", made[base])
        else:
            missing.append(slot)
        out.append(s)
    mesh.set_editor_property("materials", out)
    EAL.save_loaded_asset(mesh)
    return {"made": len(made), "missing": missing}


WORK = os.path.expanduser("~/Games/LumenNYC/work/lumen_gt/")


def reimport_mesh():
    """Re-import SKM_LumenGT (+ LOD1-3) over the existing asset, keeping its skeleton and physics asset."""
    skel = unreal.load_asset(DST + "/SKM_LumenGT_Skeleton")
    pa = unreal.load_asset(DST + "/SKM_LumenGT_PhysicsAsset")
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("skeleton", skel)
    ui.set_editor_property("create_physics_asset", False)
    ui.set_editor_property("physics_asset", pa)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    sk = ui.get_editor_property("skeletal_mesh_import_data")
    sk.set_editor_property("import_morph_targets", False)
    sk.set_editor_property("update_skeleton_reference_pose", True)
    sk.set_editor_property("use_t0_as_ref_pose", False)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", WORK + "LumenGT.fbx")
    t.set_editor_property("destination_path", DST)
    t.set_editor_property("destination_name", "SKM_LumenGT")
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    t.set_editor_property("options", ui)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    skm = unreal.load_asset(DST + "/SKM_LumenGT")
    for k in (1, 2, 3):
        unreal.EditorSkeletalMeshLibrary.import_lod(skm, k, WORK + "LumenGT_LOD%d.fbx" % k)
    skm.set_editor_property("physics_asset", pa)
    res = materials()
    unreal.EditorAssetLibrary.save_directory(DST, only_if_is_dirty=True, recursive=True)
    return res


def phys_boxes():
    """Collision on the 'body' bone. Measured with get_closest_point_on_collision: in that bone's frame
    world X = local X, world Y = local Z, world Z = -local Y, so world (centre, size) are mapped here."""
    bs = [b for b in unreal.ObjectIterator(unreal.BodySetup) if "SKM_LumenGT_PhysicsAsset" in b.get_path_name()][0]

    def mk(c, s):
        b = unreal.KBoxElem()
        b.set_editor_property("center", unreal.Vector(c[0], -c[2], c[1]))
        b.set_editor_property("x", float(s[0])); b.set_editor_property("y", float(s[2])); b.set_editor_property("z", float(s[1]))
        return b
    ag = bs.get_editor_property("agg_geom")
    ag.set_editor_property("box_elems", [mk((2, 0, 15), (470, 182, 90)),       # lower body: 16 cm ground clearance
                                         mk((-15, 0, 82), (260, 130, 44))])     # glasshouse
    bs.set_editor_property("agg_geom", ag)
    EAL.save_loaded_asset(unreal.load_asset(DST + "/SKM_LumenGT_PhysicsAsset"), False)
