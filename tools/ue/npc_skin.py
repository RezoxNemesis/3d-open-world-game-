"""NPC look pass for the MPFB city people (/Game/NYC/People/MPFB4):
 * skin: the glTF default material (flat, no subsurface, chalky) is replaced by M_NPC_Skin - subsurface-profile skin
   (MetaHuman's SSP_skin_unified), micro-pore normal, skin specular/roughness and a slight warmth/saturation lift;
 * clothes: garments imported as Masked (alpha cutoff) lose pixels where the MakeHuman texture alpha is soft
   (shoulder seams) - they are made opaque.  Hair, brows and lashes stay masked.
npc_skin.run() -> report dict.  Editor open."""
import unreal

M = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
ROOT = "/Game/NYC/People/MPFB4"
MAT = "/Game/Lumen/NPC/M_NPC_Skin"
KEEP_MASKED = ("eyelash", "eyebrow", "hair", "bob", "ponytail", "braid", "long0", "short0", "afro", "bun", "fade")


def _expr(mat, cls, x, y):
    return M.create_material_expression(mat, cls, x, y)


def skin_material(rebuild=False):
    if EAL.does_asset_exist(MAT) and not rebuild:
        return unreal.load_asset(MAT)
    if EAL.does_asset_exist(MAT):
        EAL.delete_asset(MAT)
    pkg, name = MAT.rsplit("/", 1)
    mat = AT.create_asset(name, pkg, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
    mat.set_editor_property("subsurface_profile", unreal.load_asset("/MetaHumanCharacter/Lookdev_UHM/Skin/Materials/SSP_skin_unified"))
    mat.set_editor_property("used_with_skeletal_mesh", True)
    # base colour: texture * tint, saturation lift via negative desaturation, value lift
    tex = _expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -900, -200)
    tex.set_editor_property("parameter_name", "BaseTex")
    tint = _expr(mat, unreal.MaterialExpressionVectorParameter, -900, 50)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1.06, 1.0, 0.96, 1))
    mul = _expr(mat, unreal.MaterialExpressionMultiply, -600, -150)
    M.connect_material_expressions(tex, "RGB", mul, "A")
    M.connect_material_expressions(tint, "", mul, "B")
    sat = _expr(mat, unreal.MaterialExpressionDesaturation, -400, -150)
    satp = _expr(mat, unreal.MaterialExpressionScalarParameter, -600, 0)
    satp.set_editor_property("parameter_name", "SatBoost")
    satp.set_editor_property("default_value", -0.18)
    M.connect_material_expressions(mul, "", sat, "")
    M.connect_material_expressions(satp, "", sat, "Fraction")
    M.connect_material_property(sat, "", unreal.MaterialProperty.MP_BASE_COLOR)
    # micro pores: tiled MetaHuman micro normal, flattened
    uv = _expr(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 300)
    uv.set_editor_property("u_tiling", 38.0)
    uv.set_editor_property("v_tiling", 38.0)
    mn = _expr(mat, unreal.MaterialExpressionTextureSample, -900, 300)
    mn.set_editor_property("texture", unreal.load_asset("/MetaHumanCharacter/Lookdev_UHM/Skin/Textures/T_SkinMicro3_N"))
    mn.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    M.connect_material_expressions(uv, "", mn, "UVs")
    up = _expr(mat, unreal.MaterialExpressionConstant3Vector, -800, 450)
    up.set_editor_property("constant", unreal.LinearColor(0, 0, 1, 1))
    flat = _expr(mat, unreal.MaterialExpressionLinearInterpolate, -600, 300)
    fl = _expr(mat, unreal.MaterialExpressionConstant, -800, 550)
    fl.set_editor_property("r", 0.45)
    M.connect_material_expressions(up, "", flat, "A")
    M.connect_material_expressions(mn, "RGB", flat, "B")
    M.connect_material_expressions(fl, "", flat, "Alpha")
    M.connect_material_property(flat, "", unreal.MaterialProperty.MP_NORMAL)
    rough = _expr(mat, unreal.MaterialExpressionScalarParameter, -400, 150)
    rough.set_editor_property("parameter_name", "Roughness")
    rough.set_editor_property("default_value", 0.52)
    M.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = _expr(mat, unreal.MaterialExpressionConstant, -400, 230)
    spec.set_editor_property("r", 0.38)
    M.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    op = _expr(mat, unreal.MaterialExpressionConstant, -400, 520)  # subsurface profile: opacity = scatter amount
    op.set_editor_property("r", 1.0)
    M.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def _people():
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    return [str(a.package_name) for a in ar.get_assets_by_path(ROOT, recursive=True)
            if str(a.asset_class_path.asset_name) == "SkeletalMesh"]


def run(rebuild=False):
    base = skin_material(rebuild)
    rep = {"skin": 0, "opaque": [], "people": 0}
    for p in _people():
        sk = unreal.load_asset(p)
        name = p.rsplit("/", 1)[1]
        mats = list(sk.materials)
        changed = False
        for i, s in enumerate(mats):
            mi = s.material_interface
            if not mi:
                continue
            slot = str(s.material_slot_name)
            if slot.endswith("_body"):
                t = M.get_material_instance_texture_parameter_value(mi, "BaseColorTexture") if isinstance(mi, unreal.MaterialInstance) else None
                folder = p.rsplit("/", 2)[0] + "/Materials"
                dst = f"{folder}/MI_{name}_Skin"
                ni = unreal.load_asset(dst) if EAL.does_asset_exist(dst) else \
                    AT.create_asset(f"MI_{name}_Skin", folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
                M.set_material_instance_parent(ni, base)
                if t:
                    M.set_material_instance_texture_parameter_value(ni, "BaseTex", t)
                M.update_material_instance(ni)
                EAL.save_loaded_asset(ni)
                s.material_interface = ni
                mats[i] = s
                rep["skin"] += 1
                changed = True
            elif isinstance(mi, unreal.MaterialInstanceConstant) and not any(k in slot.lower() for k in KEEP_MASKED) \
                    and "low-poly" not in slot and "teeth" not in slot and "tongue" not in slot:
                bo = mi.get_editor_property("base_property_overrides")
                if mi.get_blend_mode() == unreal.BlendMode.BLEND_MASKED:
                    bo.set_editor_property("override_blend_mode", True)
                    bo.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
                    mi.set_editor_property("base_property_overrides", bo)
                    M.update_material_instance(mi)
                    EAL.save_loaded_asset(mi)
                    rep["opaque"].append(slot)
        if changed:
            sk.set_editor_property("materials", mats)
            EAL.save_loaded_asset(sk)
        rep["people"] += 1
    return rep
