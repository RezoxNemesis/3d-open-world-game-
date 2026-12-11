"""Bandar Port container terminal (Act 2: missions 10 Container 47 and 11 Crane Ghosts), from tools/blender/port_build.py
(~/Games/LumenCity/port) -> /Game/Lumen/Port.
The terminal is a new pier out into the sea east of Bandar Port Road: deck top at z 1100 cm (the port lots' level),
from map x 1380 to 1550, map y -1250 to -1950 (entrances from the road at gate nine, map y -1300, and at y -1900).
  - stacks: 28 blocks of 6 x 6 container slots, 1-4 high (seeded), one HISM per paint colour (paint + door stencil
    material instances of house_mats' M_LH_Surface); container 47 is its own actor (Port_Container47) at the foot of
    a stack facing a lane, its door with the chalked 47 (T_PC_Door47); its world spot goes to port_spots.json
  - 4 ship-to-shore cranes on the sea edge, booms over the water (complex collision: climbable later)
  - 8 floodlight masts along the lanes, each with one warm shadowless spot light pointing down (few lights for fps)
import port_ue; port_ue.run()"""
import json
import os
import random
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SRC = os.path.expanduser("~/Games/LumenCity/port")
DIR = "/Game/Lumen/Port"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SPOTS = os.path.expanduser("~/Games/LumenCity/port_spots.json")
FOLDER = "Port"
ORIGIN = (138000.0, 125000.0, 1100.0)      # pier local (0, 0, 0) in UE cm: map (1380, -1250); local +Y = UE +Y = map south
PW, PL = 170.0, 700.0
BX = [22.0, 50.0, 78.0, 106.0]
BY = [40.0 + 90.0 * k for k in range(7)]
COLOURS = [(0.32, 0.07, 0.05), (0.05, 0.12, 0.26), (0.07, 0.20, 0.11), (0.50, 0.20, 0.05), (0.30, 0.30, 0.30),
           (0.55, 0.53, 0.48), (0.22, 0.05, 0.08)]   # rust red, navy, green, orange, grey, off-white, maroon
SLOTS = {
    "PC_Steel": ("T_LH_Paint", (0.22, 0.22, 0.23), 1.0, 0.5, 0.8),
    "PC_Crane": ("T_LH_Paint", (0.72, 0.12, 0.07), 1.0, 0.5, 0.3),
    "PC_White": ("T_LH_Paint", (0.82, 0.82, 0.78), 1.0, 0.5, 0.2),
    "PC_Concrete": ("T_LH_Concrete", (0.40, 0.40, 0.40), 0.25, 0.92, 0.0),
    "PC_Line": ("T_LH_Paint", (0.85, 0.62, 0.08), 1.0, 0.7, 0.0),
    "PC_Fender": ("T_LH_Concrete", (0.03, 0.03, 0.03), 1.0, 0.9, 0.0),
}
C47 = (1, 3, 0)      # block (column 1, row 3), slot x 0 (on the lane), ground level


def spots():
    """the terminal's world spots written by run(): c47_door, gate, guards [(x, y, z, yaw)] (None before run())"""
    return json.load(open(SPOTS)) if os.path.exists(SPOTS) else None


def W(x, y, z=0.0):
    """pier local metres -> UE world cm"""
    return unreal.Vector(ORIGIN[0] + x * 100.0, ORIGIN[1] + y * 100.0, ORIGIN[2] + z * 100.0)


def _import(name, collision):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", "%s/%s.fbx" % (SRC, name))
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("import_materials", True)
    o.set_editor_property("import_textures", False)
    o.static_mesh_import_data.set_editor_property("combine_meshes", True)
    o.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    t.set_editor_property("options", o)
    AT.import_asset_tasks([t])
    sm = unreal.load_asset(DIR + "/" + name)
    bs = sm.get_editor_property("body_setup")
    if collision == "complex":
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    elif collision == "box":
        unreal.EditorStaticMeshLibrary.add_simple_collisions(sm, unreal.ScriptingCollisionShapeType.BOX)
    EAL.save_loaded_asset(sm)
    return sm


def _tex(names):
    import house_mats
    for n in names:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(REPO, "assets", "textures", n + ".png"))
        t.set_editor_property("destination_path", house_mats.MDIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        AT.import_asset_tasks([t])


def materials(meshes):
    import importlib
    import house_mats
    importlib.reload(house_mats)
    _tex(["T_PC_Door", "T_PC_Door47", "T_PC_Num5", "T_PC_Num6", "T_PC_Num7", "T_PC_Num8"])
    master = unreal.load_asset(house_mats.MDIR + "/M_LH_Surface")
    mis = house_mats.instances(master, SLOTS)
    house_mats.assign(mis, [m.get_path_name().split(".")[0] for m in meshes])
    paint = {}
    for k, c in enumerate(COLOURS):
        paint[k] = house_mats.instances(master, {
            "PC_Paint_%d" % k: ("T_LH_Paint", c, 1.0, 0.72, 0.25),
            "PC_Door_%d" % k: ("T_PC_Door", tuple(min(1.0, v * 1.25) for v in c), 1.0, 0.72, 0.25)})
    special = house_mats.instances(master, {"PC_Door_47": ("T_PC_Door47", (0.40, 0.09, 0.06), 1.0, 0.72, 0.25)})
    nums = house_mats.instances(master, {"PC_Num%d" % n: ("T_PC_Num%d" % n, (1.0, 1.0, 1.0), 1.0, 0.6, 0.2) for n in (5, 6, 7, 8)})
    return paint, special["PC_Door_47"], nums


def _clear():
    for a in EAS.get_all_level_actors():
        if a.get_folder_path() == FOLDER or str(a.get_actor_label()).startswith("Port_"):
            EAS.destroy_actor(a)


def _slots_of(sm, name):
    return [i for i, s in enumerate(sm.get_editor_property("static_materials"))
            if str(s.get_editor_property("material_slot_name")) == name]


def run():
    import importlib
    import ue_props
    importlib.reload(ue_props)
    cont = _import("SM_Port_Container", "box")
    crane = _import("SM_Port_Crane", "complex")
    mast = _import("SM_Port_Mast", "complex")
    pier = _import("SM_Port_Pier", "complex")
    for sm in (cont, crane, pier):
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = True
        sm.set_editor_property("nanite_settings", ns)
        EAL.save_loaded_asset(sm)
    paint, door47, nums = materials([cont, crane, mast, pier])
    _clear()
    out = {}
    # the pier
    a = EAS.spawn_actor_from_object(pier, W(0, 0))
    a.set_actor_label("Port_Pier"); a.set_folder_path(FOLDER)
    # stacks
    rnd = random.Random(9)
    per = {k: [] for k in range(len(COLOURS))}
    c47 = None
    for bi, x0 in enumerate(BX):
        for bj, y0 in enumerate(BY):
            for sx in range(6):
                for sy in range(6):
                    cx, cy = x0 + 1.3 + sx * 2.6, y0 + 6.3 + sy * 12.6
                    high = rnd.choice((1, 2, 2, 3, 3, 3, 4)) if rnd.random() > 0.08 else 0
                    for lv in range(high):
                        if (bi, bj, sx) == C47 and sy == 0 and lv == 0:
                            c47 = (cx, cy)
                            continue
                        # doors face -Y (north, along the blocks' lanes): rotate the +X door end to -Y
                        tr = unreal.Transform(W(cx, cy, lv * 2.6), unreal.Rotator(0, 0, -90), unreal.Vector(1, 1, 1))
                        per[rnd.randrange(len(COLOURS))].append(tr)
    pslot, dslot = _slots_of(cont, "PC_Paint"), _slots_of(cont, "PC_Door")
    n = 0
    for k, trs in per.items():
        act = ue_props.hism_actor("Port_Stack_%d" % k, FOLDER, cont, trs, cull=60000.0)
        comp = act.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        for i in pslot:
            comp.set_material(i, paint[k]["PC_Paint_%d" % k])
        for i in dslot:
            comp.set_material(i, paint[k]["PC_Door_%d" % k])
        n += len(trs)
    out["containers"] = n
    if c47 is None:
        c47 = (BX[C47[0]] + 1.3, BY[C47[1]] + 6.3)
    a = EAS.spawn_actor_from_object(cont, W(c47[0], c47[1]), unreal.Rotator(0, 0, -90))
    a.set_actor_label("Port_Container47"); a.set_folder_path(FOLDER)
    sm_comp = a.get_component_by_class(unreal.StaticMeshComponent)
    for i in pslot:
        sm_comp.set_material(i, paint[0]["PC_Paint_0"])
    for i in dslot:
        sm_comp.set_material(i, door47)
    # the door end sits at local +X -> after yaw -90 it faces world -Y; the player stands 3 m in front of it
    door = W(c47[0], c47[1] - 6.1 - 3.0, 0.1)
    out["c47_door"] = (door.x, door.y, door.z)
    # cranes on the sea edge (land leg at x PW-30), spread along the quay
    for k, cy in enumerate((110.0, 260.0, 430.0, 590.0)):
        a = EAS.spawn_actor_from_object(crane, W(PW - 30.0, cy))
        a.set_actor_label("Port_Crane%d" % k); a.set_folder_path(FOLDER)
        cc = a.get_component_by_class(unreal.StaticMeshComponent)
        for i in _slots_of(crane, "PC_Num"):
            cc.set_material(i, nums["PC_Num%d" % (5 + k)])          # cranes 5-8 north to south: Port_Crane1 is six
    # floodlight masts on the lanes between the blocks, a spot light under each head
    k = 0
    for mx in (BX[1] - 6.2, BX[3] - 6.2):
        for my in (BY[0] - 7.0, BY[2] - 7.0, BY[4] - 7.0, BY[6] - 7.0):
            a = EAS.spawn_actor_from_object(mast, W(mx, my))
            a.set_actor_label("Port_Mast%d" % k); a.set_folder_path(FOLDER)
            sl = EAS.spawn_actor_from_class(unreal.SpotLight, W(mx, my, 29.0), unreal.Rotator(0, -90, 0))
            sl.set_actor_label("Port_MastLight%d" % k); sl.set_folder_path(FOLDER)
            lc = sl.get_component_by_class(unreal.SpotLightComponent)
            lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
            lc.set_editor_property("intensity", 0.0)           # BP_LampPool lights it at night (tag NightLamp)
            sl.tags = [unreal.Name("NightLamp")]
            lc.set_editor_property("attenuation_radius", 8000.0)
            lc.set_editor_property("outer_cone_angle", 62.0)
            lc.set_editor_property("inner_cone_angle", 30.0)
            lc.set_editor_property("light_color", unreal.Color(255, 214, 160, 255))
            lc.set_editor_property("cast_shadows", False)
            k += 1
    out["masts"] = k
    # crane six (the story's number: Port_Crane1, painted 6): its foot on the apron, the boom top and the A-frame top
    c6y = 260.0
    out["crane6_foot"] = tuple(W(PW - 36.0, c6y - 14.0, 0.1).to_tuple())
    out["crane6_beam"] = tuple(W(PW - 18.0, c6y + 3.2, 42.0 + 1.0 + 1.4).to_tuple())
    out["crane6_top"] = tuple(W(PW - 30.0 + 30.0 * 0.45, c6y, 42.0 + 20.0 + 1.3).to_tuple())
    out["gate"] = tuple(W(5.0, 50.0, 0.1).to_tuple())
    # Tide's men around 47 (SNEAK posts): two on the lane in front of its door, one at each end of the block,
    # one on the crane lane behind it; yaw = the way each one faces (UE degrees)
    bx0, by0 = BX[C47[0]], BY[C47[1]]
    posts = [(bx0 + 12.0, by0 - 6.0, 0.0), (bx0 - 8.0, by0 - 8.0, 180.0), (bx0 + 18.5, by0 + 30.0, 90.0),
             (bx0 - 3.5, by0 + 45.0, -90.0), (bx0 + 7.8, by0 + 82.0, -90.0)]
    out["guards"] = [(W(x, y, 0.1).x, W(x, y, 0.1).y, W(x, y, 0.1).z, yaw) for x, y, yaw in posts]
    json.dump(out, open(SPOTS, "w"), indent=1)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    return out
