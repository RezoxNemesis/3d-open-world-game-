"""Import the Forge NPC bodies (already on the Manny skeleton, from forge_to_manny.py) as skeletal meshes on
SK_Mannequin, so every Manny animation and ABP plays on them. Run inside the editor."""
import os
import unreal

SRC = os.path.expanduser('~/Games/LumenNYC/work/npcs_manny')
DST = '/Game/NYC/People'
SKEL = '/Game/Characters/Mannequins/Meshes/SK_Mannequin'
NAMES = ['businessman', 'construction_worker', 'delivery_worker', 'elderly_woman', 'jogger_woman', 'officer',
         'tourist', 'vendor', 'woman_pedestrian']


def import_one(n, src=SRC, dst=DST):
    ui = unreal.FbxImportUI()
    ui.set_editor_property('import_mesh', True)
    ui.set_editor_property('import_as_skeletal', True)
    ui.set_editor_property('import_animations', False)
    ui.set_editor_property('import_materials', True)
    ui.set_editor_property('import_textures', True)
    ui.set_editor_property('create_physics_asset', False)
    ui.set_editor_property('skeleton', unreal.load_asset(SKEL))
    ui.set_editor_property('mesh_type_to_import', unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    sk = ui.get_editor_property('skeletal_mesh_import_data')
    sk.set_editor_property('import_morph_targets', False)
    sk.set_editor_property('update_skeleton_reference_pose', False)
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', f'{src}/SKM_{n}.fbx')
    t.set_editor_property('destination_path', f'{dst}/{n}')
    t.set_editor_property('destination_name', f'SKM_{n}')
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', True)
    t.set_editor_property('options', ui)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return list(t.get_editor_property('imported_object_paths'))


def import_all():
    return {n: import_one(n) for n in NAMES}


def textures(n):
    """The FBX path loses the Forge textures: import the original glb (Interchange keeps them) into <n>/src and
    put its material on the skeletal mesh."""
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', os.path.expanduser(f'~/Games/LumenNYC/game_data/npcs/forge_{n}.glb'))
    t.set_editor_property('destination_path', f'{DST}/{n}/src')
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    paths = list(t.get_editor_property('imported_object_paths'))
    mats = [unreal.load_asset(p) for p in paths]
    mats = [m for m in mats if isinstance(m, unreal.MaterialInterface)]
    sk = unreal.load_asset(f'{DST}/{n}/SKM_{n}')
    if mats:
        ms = sk.get_editor_property('materials')
        for m in ms:
            m.set_editor_property('material_interface', mats[0])
        sk.set_editor_property('materials', ms)
        unreal.EditorAssetLibrary.save_loaded_asset(sk, False)
    return [p for p in paths]


MPFB_SRC = os.path.expanduser('~/Games/LumenNYC/work/mpfb_manny')
MPFB_GLB = os.path.expanduser('~/Games/LumenNYC/work/mpfb')
MPFB_DST = '/Game/NYC/People/City'


def mpfb_one(n):
    """MPFB person: skeletal mesh from the Manny fbx, materials (with textures) from the original glb, matched by name."""
    paths = import_one(n, MPFB_SRC, MPFB_DST)
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', f'{MPFB_GLB}/{n}.glb')
    t.set_editor_property('destination_path', f'{MPFB_DST}/{n}/src')
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    mats = {}
    for p in t.get_editor_property('imported_object_paths'):
        a = unreal.load_asset(p)
        if isinstance(a, unreal.MaterialInterface):
            mats[a.get_name().lower()] = a
    sk = unreal.load_asset(f'{MPFB_DST}/{n}/SKM_{n}')
    ms = sk.get_editor_property('materials')
    hit = 0
    for m in ms:
        slot = str(m.get_editor_property('material_slot_name')).lower()
        best = next((v for k, v in mats.items() if k == slot or k.replace('.', '_') == slot.replace('.', '_')), None)
        if best is None:
            best = next((v for k, v in mats.items() if slot.split('_')[-1] in k), None)
        if best:
            m.set_editor_property('material_interface', best); hit += 1
    sk.set_editor_property('materials', ms)
    unreal.EditorAssetLibrary.save_loaded_asset(sk, False)
    return hit, len(ms), sorted(mats)
