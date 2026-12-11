"""Lumen City in Unreal: the city tiles (run inside the editor, a few tiles per call).
Tile glbs from the Godot game are imported as static meshes (one per surface kind), given the NYC materials and
complex-as-simple collision, and placed at their map position. Unreal axes: X east, Y south, Z up, centimetres;
origin Times Square, like the Godot game."""
import json
import os
import unreal

G = os.path.expanduser(os.environ.get('LUMEN_CITY_DATA', '~/Games/LumenNYC/game_data'))   # our own city: ~/Games/LumenCity/citybuild/game_data
TILES = os.environ.get('LUMEN_CITY_TILES', '/Game/NYC/Tiles')                                     # our own city: /Game/Lumen/City/Tiles
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
_man = None


def man():
    global _man
    if _man is None:
        _man = json.load(open(f'{G}/city.json'))
    return _man


def tile(i, j):
    for t in man()['tiles']:
        if t['i'] == i and t['j'] == j:
            return t
    return None


def new_level(path='/Game/NYC/Maps/NYC_Midtown'):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(path):
        les.load_level(path); return 'loaded'
    les.new_level_from_template(path, '/Engine/Maps/Templates/Template_Default')
    les.save_current_level()
    return 'created'


def import_tile(i, j):
    t = tile(i, j)
    if t is None:
        return None
    key = f'{i}_{j}'
    dest = f'{TILES}/T{key}'
    src = f'{G}/tiles/tile_{key}.glb'
    if not os.path.isfile(src):
        return None
    if not eal.does_directory_exist(dest) or not eal.list_assets(dest):
        task = unreal.AssetImportTask(); task.filename = src; task.destination_path = dest
        task.automated = True; task.save = False; task.replace_existing = True
        at.import_asset_tasks([task])
    meshes = []
    for p in eal.list_assets(dest, recursive=True):
        a = eal.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            meshes.append(a)
        elif isinstance(a, (unreal.MaterialInstanceConstant, unreal.Material)):
            eal.delete_asset(p)                    # the glb's own flat materials: the NYC ones replace them
    for m in meshes:
        kind = m.get_name().split('_', 2)[-1]
        mi = unreal.load_asset(f'/Game/NYC/Materials/MI_{kind}')
        for k in range(len(m.static_materials)):
            if mi: m.set_material(k, mi)
        bs = m.get_editor_property('body_setup')
        if bs:
            bs.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        eal.save_loaded_asset(m)
    # actors
    label0 = f'T{key}_'
    have = {a.get_actor_label() for a in eas.get_all_level_actors() if a.get_actor_label().startswith(label0)}
    loc = unreal.Vector(t['x'] * 100.0, -t['y'] * 100.0, 0.0)
    for m in meshes:
        kind = m.get_name().split('_', 2)[-1]
        lab = f'T{key}_{kind}'
        if lab in have:
            continue
        a = eas.spawn_actor_from_object(m, loc, unreal.Rotator(0, 0, 0))
        a.set_actor_label(lab); a.set_folder_path(f'City/Tiles/T{key}')
        if kind == 'Ramp':
            a.set_actor_hidden_in_game(True); a.set_is_temporarily_hidden_in_editor(True)
        smc = a.static_mesh_component
        if kind in ('Paint', 'Asphalt', 'Sidewalk', 'Grass', 'Lot', 'Path', 'Riverbed', 'IntFloor'):
            smc.set_editor_property('cast_shadow', False)
    return len(meshes)


def import_block(i0, i1, j0, j1, limit=6):
    """imports up to `limit` not-yet-placed tiles in the block; returns what was done"""
    done = []
    placed = {a.get_folder_path() for a in eas.get_all_level_actors()}
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            if f'City/Tiles/T{i}_{j}' in {str(p) for p in placed}:
                continue
            n = import_tile(i, j)
            done.append((i, j, n))
            if len([d for d in done if d[2]]) >= limit:
                return done
    return done


def swap_paint(keys=None, limit=12):
    """only the road markings changed (process.py India flag: zebras at main-road junctions only): import each tile's
    glb into a scratch folder, give the existing T<key>_Paint actor the new Paint mesh (renamed into the tile folder as
    <name>_v2, MI_Paint) and delete the rest of the scratch import and the old Paint mesh. Returns the keys done."""
    tmp = '/Game/Lumen/City/_Swap'
    done = []
    acts = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().endswith('_Paint')}
    m = man()
    for t in m['tiles']:
        key = f"{t['i']}_{t['j']}" if 'i' in t else t.get('key')
        if keys and key not in keys:
            continue
        a = acts.get(f'T{key}_Paint')
        dest = f'{TILES}/T{key}'
        new_path = f'{dest}/T{key}_Paint_v2'
        if a is None or eal.does_asset_exist(new_path):
            continue
        task = unreal.AssetImportTask(); task.filename = f'{G}/tiles/tile_{key}.glb'; task.destination_path = f'{tmp}/T{key}'
        task.automated = True; task.save = False; task.replace_existing = True
        at.import_asset_tasks([task])
        newm = None
        for p in eal.list_assets(f'{tmp}/T{key}', recursive=True):
            o = eal.load_asset(p)
            if isinstance(o, unreal.StaticMesh) and o.get_name().endswith('_Paint'):
                newm = p
        if newm is None:
            eal.delete_directory(f'{tmp}/T{key}')
            continue
        eal.rename_asset(newm, new_path)
        sm = unreal.load_asset(new_path)
        mi = unreal.load_asset('/Game/NYC/Materials/MI_Paint')
        for k in range(len(sm.static_materials)):
            if mi: sm.set_material(k, mi)
        eal.save_loaded_asset(sm)
        old = a.static_mesh_component.static_mesh
        a.static_mesh_component.set_static_mesh(sm)
        eal.delete_directory(f'{tmp}/T{key}')
        if old is not None:
            eal.delete_asset(old.get_path_name().split('.')[0])
        done.append(key)
        if len(done) >= limit:
            break
    return done
