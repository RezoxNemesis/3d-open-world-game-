"""Indian street life in LumenCity: imports tools/blender/india_props_build.py's meshes (~/Games/LumenCity/india) into
/Game/Lumen/India, gives their slots textured materials (house_mats master; hoarding ads T_IN_Ad0..5) and places
tools/city/india_props.py's placements (json path LUMEN_INDIA_JSON or ~/Games/LumenCity/india/india_props.json)
as one HISM actor per mesh under City/India. Parked autos reuse the traffic fleet's SM_TC_Auto.
Collision only on solid things a car or the hero meets (poles, carts, stalls, shrines, autos, hoarding legs);
wires none (the 7.8 s Chaos hitch came from hundreds of thousands of colliding instances).
import india_ue as i; i.run()"""
import json
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.expanduser("~/Games/LumenCity/india")
JS = os.environ.get("LUMEN_INDIA_JSON", SRC + "/india_props.json")
DIR = "/Game/Lumen/India"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MESHES = ["SM_IN_Pole0", "SM_IN_Pole1", "SM_IN_Wire", "SM_IN_Handcart0", "SM_IN_Handcart1", "SM_IN_Handcart2",
          "SM_IN_Chai", "SM_IN_Shrine"] + ["SM_IN_Hoarding%d" % k for k in range(6)]
SLOTS = {
    "IN_TarpBlue": ("T_LH_Paint", (0.10, 0.30, 0.70), 1.0, 0.55, 0.0),
    "IN_Cable": ("T_LH_Paint", (0.03, 0.03, 0.03), 1.0, 0.6, 0.0),
    "IN_Whitewash": ("T_LH_Plaster", (0.95, 0.93, 0.86), 0.5, 0.9, 0.0),
    "IN_Saffron": ("T_LH_Paint", (0.95, 0.42, 0.04), 1.0, 0.55, 0.0),
    "IN_ProduceOrange": ("T_LH_Paint", (0.95, 0.48, 0.05), 1.0, 0.45, 0.0),
    "IN_ProduceYellow": ("T_LH_Paint", (0.95, 0.78, 0.15), 1.0, 0.45, 0.0),
    "IN_ProduceRed": ("T_LH_Paint", (0.72, 0.07, 0.05), 1.0, 0.35, 0.0),
    "IN_ProduceGreen": ("T_LH_Paint", (0.22, 0.52, 0.10), 1.0, 0.55, 0.0),
    "IN_Ceramic": ("T_LH_Paint", (0.92, 0.92, 0.90), 1.0, 0.25, 0.0),
    "LH_Fabric": ("T_LH_Paint", (0.55, 0.12, 0.10), 1.0, 0.9, 0.0),
    "LH_Brass": ("T_LH_Paint", (0.75, 0.55, 0.20), 1.0, 0.35, 1.0),
}
SLOTS["IN_AutoGreen"] = ("T_LH_Paint", (0.04, 0.32, 0.10), 1.0, 0.35, 0.2)
SLOTS["IN_AutoYellow"] = ("T_LH_Paint", (0.95, 0.70, 0.05), 1.0, 0.35, 0.2)
SLOTS.update({"IN_Ad%d" % k: ("T_IN_Ad%d" % k, (1.0, 1.0, 1.0), 1.0, 0.7, 0.0) for k in range(6)})
SOLID = ("pole", "handcart", "chai", "shrine", "auto", "hoarding")


def _import(name, collide):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", "%s/%s.fbx" % (SRC, name))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", collide)
    t.set_editor_property("options", o)
    AT.import_asset_tasks([t])
    return unreal.load_asset(DIR + "/" + name)


def import_all():
    out = {}
    for n in MESHES:
        out[n] = _import(n, n != "SM_IN_Wire")
    return out


def materials():
    import house_mats
    for k in range(6):
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", "T_IN_Ad%d.png" % k))
        t.set_editor_property("destination_path", house_mats.MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])
    mat = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    # HISMs need the instanced usage compiled in; a cooked / -game run can't add it and falls back to the grid checker
    for u in ("used_with_instanced_static_meshes", "used_with_nanite"):
        mat.set_editor_property(u, True)
    unreal.MaterialEditingLibrary.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    mis = house_mats.instances(mat, dict(house_mats.SLOTS, **SLOTS))
    out = house_mats.assign(mis, [DIR + "/" + n for n in MESHES])
    autos(mis)
    return out


def autos(mis):
    """parked copies of the traffic fleet's auto: TC_Paint (grey, coloured at runtime in traffic) -> green / yellow"""
    for n, slot in (("SM_IN_AutoG", "IN_AutoGreen"), ("SM_IN_AutoY", "IN_AutoYellow")):
        path = DIR + "/" + n
        if not EAL.does_asset_exist(path):
            EAL.duplicate_asset("/Game/Lumen/Traffic/Fleet/SM_TC_Auto", path)
        sm = unreal.load_asset(path)
        for i, sl in enumerate(sm.get_editor_property("static_materials")):
            if str(sl.get_editor_property("material_slot_name")) == "TC_Paint":
                sm.set_material(i, mis[slot])
        EAL.save_loaded_asset(sm)


def _mesh_for(kind, it):
    a = int(it[4]) if len(it) > 4 else 0
    if kind == "pole":
        return DIR + "/SM_IN_Pole%d" % (1 if a == 1 else 0)
    if kind == "wire":
        return DIR + "/SM_IN_Wire"
    if kind == "handcart":
        return DIR + "/SM_IN_Handcart%d" % (a % 3)
    if kind == "chai":
        return DIR + "/SM_IN_Chai"
    if kind == "shrine":
        return DIR + "/SM_IN_Shrine"
    if kind == "auto":
        return DIR + ("/SM_IN_AutoY" if a % 3 == 0 else "/SM_IN_AutoG")
    return DIR + "/SM_IN_Hoarding%d" % (a % 6)


def place():
    import ue_props
    data = json.load(open(JS))
    groups = {}
    for kind, items in data.items():
        for it in items:
            groups.setdefault((kind, _mesh_for(kind, it)), []).append(it)
    done = {}
    for (kind, path), its in groups.items():
        sm = unreal.load_asset(path)
        if sm is None:
            done[path] = "missing"
            continue
        xs = []
        for it in its:
            sc = unreal.Vector(float(it[4]), 1, 1) if kind == "wire" else unreal.Vector(1, 1, 1)
            xs.append(unreal.Transform(unreal.Vector(float(it[0]) * 100, -float(it[1]) * 100, float(it[2]) * 100),
                                       unreal.Rotator(0, 0, -float(it[3])), sc))
        label = "IN_%s_%s" % (kind, path.rsplit("/", 1)[1])
        act = ue_props.hism_actor(label, "City/India", sm, xs,
                                  cull=60000 if kind == "hoarding" else (20000 if kind == "wire" else 30000),
                                  shadow=kind in ("pole", "hoarding", "chai"))
        for c in act.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            if kind in SOLID:
                c.set_collision_profile_name("BlockAllDynamic")
            else:
                c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("can_ever_affect_navigation", False)
        done[label] = len(xs)
    unreal.EditorLevelLibrary.save_current_level()
    return done


def run(meshes=True):
    if meshes:
        import_all()
        materials()
    return place()
