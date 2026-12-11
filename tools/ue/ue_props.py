"""Lumen City in Unreal: street props, the facade kit and the landmarks (run inside the editor).
Meshes come from game_data/ue_merged (one mesh per glb, see merge_glb.py), become Nanite static meshes, and are placed as
hierarchical instances from city.json (props) and the tiles' facade files (kit), inside a box of the map."""
import json
import os
import struct

import unreal

G = os.path.expanduser(os.environ.get('LUMEN_CITY_DATA', '~/Games/LumenNYC/game_data'))   # city.json + tiles (our own city: citybuild)
MERGED = os.path.expanduser('~/Games/LumenNYC/game_data/ue_merged')                         # prop meshes (shared)
# props that only belong in New York: left out of our own city
INDIA_SKIP = ('subway_entrance', 'steam_stack', 'news_box', 'mailbox', 'meter', 'hydrant', 'bike_rack')
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
_meshes = {}


def mesh(name, folder='Props'):
    """the merged static mesh for <name>.glb, imported on first use, Nanite on"""
    if name in _meshes:
        return _meshes[name]
    dest = f'/Game/NYC/{folder}/{name}'
    src = f'{MERGED}/{name}.glb'
    if not os.path.isfile(src):
        _meshes[name] = None; return None
    if not eal.does_directory_exist(dest) or not eal.list_assets(dest, recursive=True):
        t = unreal.AssetImportTask(); t.filename = src; t.destination_path = dest; t.automated = True; t.save = True; t.replace_existing = True
        at.import_asset_tasks([t])
    sm = None
    for p in eal.list_assets(dest, recursive=True):
        a = eal.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            sm = a; break
    if sm:
        ns = sm.get_editor_property('nanite_settings')
        if not ns.enabled:
            ns.enabled = True; sm.set_editor_property('nanite_settings', ns)
            eal.save_loaded_asset(sm)
    _meshes[name] = sm
    return sm


def hism_actor(label, folder, sm, transforms, cull=0.0, shadow=True):
    """an actor holding one hierarchical instanced mesh with the given world transforms"""
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == label:
            eas.destroy_actor(a)
    act = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
    act.set_actor_label(label); act.set_folder_path(folder)
    root = sds.k2_gather_subobject_data_for_instance(act)[0]
    params = unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent)
    handle, fail = sds.add_new_subobject(params)
    comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
    comp.set_static_mesh(sm)
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    if cull > 0:
        comp.set_editor_property('instance_end_cull_distance', int(cull))
    comp.set_editor_property('cast_shadow', shadow)
    comp.add_instances(transforms, False, True)
    return act


def in_box(x, y, box):
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


PROP_FILES = {"tree": "tree_%d", "lamp": "lamp", "traffic_light": "traffic_light", "hydrant": "hydrant", "litter_bin": "litter_bin",
              "bench": "bench", "meter": "meter", "news_box": "news_box_%d", "mailbox": "mailbox", "bus_shelter": "bus_shelter",
              "subway_entrance": "subway_entrance", "water_tower": "water_tower", "hvac": "hvac_%d", "awning": "awning_%d",
              "trash_bags": "trash_bags_%d", "bike_rack": "bike_rack", "steam_stack": "steam_stack"}
VARIANT_FIELD = {"tree": 5, "hvac": 4, "awning": 5, "trash_bags": 4, "news_box": 4}


def place_props(box, kinds=None):
    """box = (x0, y0, x1, y1) in map metres (y north)"""
    m = json.load(open(f'{G}/city.json'))
    done = {}
    for kind, fname in PROP_FILES.items():
        if kinds and kind not in kinds:
            continue
        items = [it for it in m['props'].get(kind, []) if in_box(float(it[0]), float(it[1]), box)]
        groups = {}
        for it in items:
            v = int(it[VARIANT_FIELD[kind]]) if kind in VARIANT_FIELD and len(it) > VARIANT_FIELD[kind] else 0
            groups.setdefault(v, []).append(it)
        for v, its in groups.items():
            name = fname % v if '%d' in fname else fname
            sm = mesh(name)
            if sm is None:
                sm = mesh(fname % 0) if '%d' in fname else None
            if sm is None:
                continue
            xs = []
            for it in its:
                s = float(it[4]) if kind == 'tree' else 1.0
                sc = unreal.Vector(s, s, s)
                if kind == 'awning': sc = unreal.Vector(float(it[4]) / 3.0, 1, 1)
                xs.append(unreal.Transform(unreal.Vector(float(it[0]) * 100, -float(it[1]) * 100, float(it[2]) * 100),
                                           unreal.Rotator(0, 0, float(it[3]) if len(it) > 3 else 0.0), sc))
            hism_actor(f'P_{name}', 'City/Props', sm, xs, cull=30000 if kind not in ('tree', 'water_tower') else 60000,
                       shadow=kind in ('tree', 'lamp', 'traffic_light', 'bus_shelter', 'water_tower', 'subway_entrance', 'awning'))
            done[name] = len(xs)
    return done


def place_kit(box_tiles):
    """the facade kit (window units, cornices, belts, AC units) of the given tiles"""
    m = json.load(open(f'{G}/city.json'))
    per = {}
    for t in m['tiles']:
        if (t['i'], t['j']) not in box_tiles:
            continue
        p = f"{G}/tiles/tile_{t['i']}_{t['j']}_fac.bin"
        if not os.path.isfile(p):
            continue
        b = open(p, 'rb').read()
        if b[:4] != b'FAC1':
            continue
        o = 4; nk = struct.unpack_from('<I', b, o)[0]; o += 4
        for _ in range(nk):
            nl = struct.unpack_from('<I', b, o)[0]; o += 4
            nm = b[o:o + nl].decode(); o += nl
            cnt = struct.unpack_from('<I', b, o)[0]; o += 4
            arr = struct.unpack_from('<%df' % (cnt * 6), b, o); o += cnt * 24
            lst = per.setdefault(nm, [])
            for k in range(cnt):
                x, y, z, r, sx, cu = arr[k * 6:k * 6 + 6]
                lst.append(unreal.Transform(unreal.Vector(x * 100, z * 100, y * 100), unreal.Rotator(0, 0, -r * 57.29578), unreal.Vector(sx, 1, 1)))
    done = {}
    for nm, xs in per.items():
        sm = mesh(nm, 'Facade')
        if sm is None:
            continue
        hism_actor(f'K_{nm}', 'City/Kit', sm, xs, cull=40000 if nm.startswith(('win', 'ac')) else 120000, shadow=nm.startswith(('cornice', 'ac')))
        done[nm] = len(xs)
    return done


def place_landmarks(box):
    m = json.load(open(f'{G}/city.json'))
    done = []
    for k, l in enumerate(m.get('landmarks', [])):
        if not in_box(l['x'], l['y'], box):
            continue
        sm = mesh(l['name'], 'Landmarks')
        if sm is None:
            continue
        lab = f"L_{l['name']}_{k}"
        for a in eas.get_all_level_actors():
            if a.get_actor_label() == lab:
                eas.destroy_actor(a)
        a = eas.spawn_actor_from_object(sm, unreal.Vector(l['x'] * 100, -l['y'] * 100, l['z'] * 100), unreal.Rotator(0, 0, float(l['heading'])))
        a.set_actor_label(lab); a.set_folder_path('City/Landmarks')
        done.append(lab)
    return done
