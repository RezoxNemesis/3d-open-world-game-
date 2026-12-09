"""Import the clean Blender taxi (work/taxi2/parts) into Unreal, build its materials and swap the BP_Taxi meshes.
Run in the editor's Python:  import import_taxi2; import_taxi2.run()"""
import json, os
import unreal

SRC = os.path.expanduser("~/Games/LumenNYC/work/taxi2/parts")
DST = "/Game/NYC/Vehicles/Taxi2"
MATDIR = DST + "/Materials"
BP = "/Game/NYC/Vehicles/Taxi/BP_Taxi"
M = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()

# slot: (rgb, metallic, roughness, emissive rgb*strength or None, opacity or None, clearcoat)
LOOK = {
    "Paint": ((0.86, 0.48, 0.0), 0.0, 0.32, None, None, True),
    "Glass": ((0.02, 0.025, 0.03), 0.0, 0.04, None, 0.22, False),
    "Partition": ((0.6, 0.65, 0.7), 0.0, 0.05, None, 0.12, False),
    "Trim": ((0.02, 0.02, 0.022), 0.0, 0.5, None, None, False),
    "Chrome": ((0.92, 0.92, 0.94), 1.0, 0.06, None, None, False),
    "Rubber": ((0.018, 0.018, 0.018), 0.0, 0.88, None, None, False),
    "Rim": ((0.62, 0.63, 0.65), 1.0, 0.28, None, None, False),
    "Headliner": ((0.45, 0.43, 0.40), 0.0, 0.92, None, None, False),
    "Dash": ((0.035, 0.035, 0.038), 0.0, 0.62, None, None, False),
    "Seat": ((0.06, 0.055, 0.05), 0.0, 0.45, None, None, False),
    "Carpet": ((0.03, 0.03, 0.03), 0.0, 0.96, None, None, False),
    "DoorCard": ((0.08, 0.075, 0.07), 0.0, 0.7, None, None, False),
    "Well": ((0.01, 0.01, 0.01), 0.0, 0.92, None, None, False),
    "HeadLight": ((0.9, 0.9, 0.88), 0.0, 0.05, (1.0, 0.97, 0.9, 3.0), None, False),
    "TailLight": ((0.5, 0.01, 0.01), 0.0, 0.12, (1.0, 0.04, 0.02, 2.0), None, False),
    "Indicator": ((1.0, 0.42, 0.02), 0.0, 0.12, (1.0, 0.4, 0.02, 0.6), None, False),
    "Mirror": ((0.97, 0.97, 0.97), 1.0, 0.0, None, None, False),
    "SignLight": ((0.95, 0.92, 0.8), 0.0, 0.2, (1.0, 0.92, 0.7, 4.0), None, False),
    "Plate": ((0.85, 0.8, 0.5), 0.0, 0.5, None, None, False),
    "Gauge": ((0.01, 0.01, 0.015), 0.0, 0.2, (0.25, 0.55, 1.0, 2.5), None, False),
}


def material(name):
    path = "%s/M_Taxi_%s" % (MATDIR, name)
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    rgb, met, rough, emit, opac, coat = LOOK[name]
    m = AT.create_asset("M_Taxi_" + name, MATDIR, unreal.Material, unreal.MaterialFactoryNew())

    def const3(v, y):
        c = M.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, y)
        c.set_editor_property("constant", unreal.LinearColor(v[0], v[1], v[2], 1))
        return c

    def const(v, y):
        c = M.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        c.set_editor_property("r", v)
        return c

    M.connect_material_property(const3(rgb, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    M.connect_material_property(const(met, 100), "", unreal.MaterialProperty.MP_METALLIC)
    M.connect_material_property(const(rough, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emit:
        M.connect_material_property(const3([emit[i] * emit[3] for i in range(3)], 300), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if opac is not None:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        m.set_editor_property("two_sided", True)
        M.connect_material_property(const(opac, 400), "", unreal.MaterialProperty.MP_OPACITY)
        M.connect_material_property(const(1.0, 500), "", unreal.MaterialProperty.MP_SPECULAR)
    if coat:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
        M.connect_material_property(const(1.0, 600), "", unreal.MaterialProperty.MP_CUSTOM_DATA0)
        M.connect_material_property(const(0.03, 700), "", unreal.MaterialProperty.MP_CUSTOM_DATA1)
    if name in ("Headliner", "Carpet", "DoorCard", "Seat", "Dash", "Well", "Trim"):
        m.set_editor_property("two_sided", True)
    M.recompile_material(m)
    unreal.EditorAssetLibrary.save_asset(path)
    return m


def import_part(name):
    dest = "%s/%s" % (DST, name)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", os.path.join(SRC, name + ".glb"))
    t.set_editor_property("destination_path", dest)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    meshes = [a for a in unreal.EditorAssetLibrary.list_assets(dest, True, False)
              if unreal.EditorAssetLibrary.find_asset_data(a).asset_class_path.asset_name == "StaticMesh"]
    return unreal.load_asset(meshes[0]) if meshes else None


def fix_mesh(sm, mats):
    sms = sm.get_editor_property("static_materials")
    out = []
    for s in sms:
        n = str(s.get_editor_property("material_slot_name"))
        base = n.split(".")[0]
        if base in mats:
            s.set_editor_property("material_interface", mats[base])
        out.append(s)
    sm.set_editor_property("static_materials", out)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    return [str(s.get_editor_property("material_slot_name")) for s in out]


def ue(v):
    return unreal.Vector(v[0] * 100, -v[1] * 100, v[2] * 100)


def run():
    mats = {n: material(n) for n in LOOK}
    meshes = {}
    report = {}
    for n in ("body", "door_FL", "door_FR", "door_RL", "door_RR", "wheel_FL", "steering"):
        sm = import_part(n)
        meshes[n] = sm
        report[n] = fix_mesh(sm, mats) if sm else "IMPORT FAILED"
    piv = json.load(open(os.path.join(SRC, "pivots.json")))
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    bp = unreal.load_asset(BP)
    swap = {"Chassis": "body", "Door_FL": "door_FL", "Door_FR": "door_FR", "Door_RL": "door_RL", "Door_RR": "door_RR",
            "Tire FL": "wheel_FL", "Tire FR": "wheel_FL", "Tire BL": "wheel_FL", "Tire BR": "wheel_FL", "Steering": "steering"}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
        if not isinstance(o, unreal.StaticMeshComponent):
            continue
        cn = o.get_name().replace("_GEN_VARIABLE", "")
        if cn in swap and meshes.get(swap[cn]):
            o.set_editor_property("static_mesh", meshes[swap[cn]])
            if cn == "Steering":
                o.set_editor_property("relative_location", ue(piv["steering"]["pivot"]))
            report.setdefault("bp", []).append(cn)
        elif cn in ("Bonnet", "Boot"):
            o.set_editor_property("static_mesh", None)
            report.setdefault("bp", []).append(cn + "=none")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_asset(BP)
    return report
