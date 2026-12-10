"""Textured materials for the Koliwada houses: imports the tileable textures (tools/tex/house_textures.py ->
assets/textures/T_LH_*.png), builds M_LH_Surface (texture x tint, UV in metres x Scale, roughness, metallic) and one
instance per house material slot, then puts the instances on SM_LabHouse_Shell / _Props / SM_LabDoor by slot name.
import house_mats as m; m.run()"""
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DIR = "/Game/Lumen/House"
MDIR = DIR + "/Materials"
EAL = unreal.EditorAssetLibrary
M = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
TEX = ["T_LH_Plaster", "T_LH_Tile", "T_LH_Wood", "T_LH_Concrete", "T_LH_Paint", "T_LH_Blueprint1", "T_LH_Blueprint2", "T_LH_Poster",
       "T_LH_RoofTile", "T_LH_Shutter", "T_KW_SignKirana", "T_KW_SignFish"]
PC_TEX = [os.path.expanduser("~/Games/LumenCity/house/T_LH_BabaPhoto.png")]   # ChatGPT portrait, kept on the PC
# slot -> texture, tint, uv scale (1 / metres covered), roughness, metallic
SLOTS = {
    "LH_ExtPlaster": ("T_LH_Plaster", (0.20, 0.56, 0.58), 0.5, 0.9, 0.0),
    "LH_ExtTrim": ("T_LH_Plaster", (0.95, 0.76, 0.36), 0.5, 0.85, 0.0),
    "LH_IntPlaster": ("T_LH_Plaster", (0.92, 0.88, 0.76), 0.5, 0.9, 0.0),
    "LH_FloorTile": ("T_LH_Tile", (1.0, 1.0, 1.0), 1.0 / 1.2, 0.42, 0.0),
    "LH_Concrete": ("T_LH_Concrete", (0.85, 0.84, 0.82), 0.5, 0.92, 0.0),
    "LH_Wood": ("T_LH_Wood", (0.78, 0.66, 0.58), 1.0, 0.62, 0.0),
    "LH_DoorPaint": ("T_LH_Paint", (0.12, 0.27, 0.58), 1.0, 0.5, 0.0),
    "LH_Steel": ("T_LH_Paint", (0.60, 0.62, 0.66), 1.0, 0.4, 0.7),
    "LH_Iron": ("T_LH_Paint", (0.10, 0.11, 0.12), 1.0, 0.55, 0.3),
    "LH_RedPaint": ("T_LH_Paint", (0.62, 0.07, 0.05), 1.0, 0.45, 0.0),
    "LH_Photo": ("T_LH_BabaPhoto", (1.0, 1.0, 1.0), 1.0, 0.35, 0.0),
    "LH_Blueprint1": ("T_LH_Blueprint1", (1.0, 1.0, 1.0), 1.0, 0.85, 0.0),
    "LH_Blueprint2": ("T_LH_Blueprint2", (1.0, 1.0, 1.0), 1.0, 0.85, 0.0),
    "LH_Poster": ("T_LH_Poster", (1.0, 1.0, 1.0), 1.0, 0.8, 0.0),
    "KW_RoofTile": ("T_LH_RoofTile", (1.0, 1.0, 1.0), 1.0, 0.75, 0.0),
    "KW_Shutter": ("T_LH_Shutter", (0.70, 0.72, 0.75), 1.0, 0.45, 0.6),
    "KW_ShutterBox": ("T_LH_Paint", (0.40, 0.41, 0.43), 1.0, 0.5, 0.5),
    "KW_BluePlastic": ("T_LH_Paint", (0.08, 0.26, 0.70), 1.0, 0.4, 0.0),
    "KW_IceBox": ("T_LH_Paint", (0.88, 0.90, 0.92), 1.0, 0.4, 0.0),
    "KW_SignKirana": ("T_KW_SignKirana", (1.0, 1.0, 1.0), 1.0, 0.6, 0.0),
    "KW_SignFish": ("T_KW_SignFish", (1.0, 1.0, 1.0), 1.0, 0.6, 0.0),
}


def textures():
    for f in [os.path.join(REPO, "assets", "textures", n + ".png") for n in TEX] + [p for p in PC_TEX if os.path.exists(p)]:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f)
        t.set_editor_property("destination_path", MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])


def master():
    path = MDIR + "/M_LH_Surface"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        M.delete_all_material_expressions(mat)
    else:
        mat = AT.create_asset("M_LH_Surface", MDIR, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda c, x, y: M.create_material_expression(mat, c, x, y)
    uv = E(unreal.MaterialExpressionTextureCoordinate, -900, 0)
    sc = E(unreal.MaterialExpressionScalarParameter, -900, 120)
    sc.set_editor_property("parameter_name", "Scale"); sc.set_editor_property("default_value", 1.0)
    mul = E(unreal.MaterialExpressionMultiply, -700, 40)
    M.connect_material_expressions(uv, "", mul, "A"); M.connect_material_expressions(sc, "", mul, "B")
    tx = E(unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
    tx.set_editor_property("parameter_name", "Tex")
    tx.set_editor_property("texture", unreal.load_asset(MDIR + "/T_LH_Plaster"))
    M.connect_material_expressions(mul, "", tx, "UVs")
    tint = E(unreal.MaterialExpressionVectorParameter, -500, 250)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
    bc = E(unreal.MaterialExpressionMultiply, -250, 80)
    M.connect_material_expressions(tx, "RGB", bc, "A"); M.connect_material_expressions(tint, "", bc, "B")
    M.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    # roughness: a touch rougher where the texture is darker (stains, grout, chips)
    r = E(unreal.MaterialExpressionScalarParameter, -500, 420)
    r.set_editor_property("parameter_name", "Rough"); r.set_editor_property("default_value", 0.8)
    inv = E(unreal.MaterialExpressionOneMinus, -500, 520)
    M.connect_material_expressions(tx, "R", inv, "")
    k = E(unreal.MaterialExpressionMultiply, -350, 520); k.set_editor_property("const_b", 0.25)
    M.connect_material_expressions(inv, "", k, "A")
    add = E(unreal.MaterialExpressionAdd, -200, 460)
    M.connect_material_expressions(r, "", add, "A"); M.connect_material_expressions(k, "", add, "B")
    sat = E(unreal.MaterialExpressionSaturate, -80, 460)
    M.connect_material_expressions(add, "", sat, "")
    M.connect_material_property(sat, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mt = E(unreal.MaterialExpressionScalarParameter, -200, 620)
    mt.set_editor_property("parameter_name", "Metal"); mt.set_editor_property("default_value", 0.0)
    M.connect_material_property(mt, "", unreal.MaterialProperty.MP_METALLIC)
    M.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def instances(mat, slots=None):
    out = {}
    for slot, (tex, tint, scale, rough, metal) in (slots or SLOTS).items():
        name = "MI_" + slot
        path = MDIR + "/" + name
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(
            name, MDIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        M.set_material_instance_parent(mi, mat)
        M.set_material_instance_texture_parameter_value(mi, "Tex", unreal.load_asset(MDIR + "/" + tex))
        M.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
        M.set_material_instance_scalar_parameter_value(mi, "Scale", scale)
        M.set_material_instance_scalar_parameter_value(mi, "Rough", rough)
        M.set_material_instance_scalar_parameter_value(mi, "Metal", metal)
        EAL.save_loaded_asset(mi)
        out[slot] = mi
    return out


def assign(mis, paths=None):
    done = {}
    for n in (paths or [DIR + "/" + k for k in ("SM_LabHouse_Shell", "SM_LabHouse_Props", "SM_LabDoor")]):
        sm = unreal.load_asset(n)
        k = 0
        for i, sl in enumerate(sm.get_editor_property("static_materials")):
            nm = str(sl.get_editor_property("material_slot_name"))
            if nm in mis:
                sm.set_material(i, mis[nm])
                k += 1
        EAL.save_loaded_asset(sm)
        done[n] = k
    return done


def run(tex=True):
    if tex:
        textures()
    return assign(instances(master()))
