"""Unreal: bring the Blender (MPFB) people in with their own skeleton and drive them from the Manny skeleton through
an IK Retargeter, so all Manny animations (walk, run, combat) play on them without converting their rig.
Run inside the editor, one step per call (keeps the editor light)."""
import os
import unreal

GLB = os.path.expanduser('~/Games/LumenNYC/work/mpfb_native')
DST = '/Game/NYC/People/MPFB'
MANNY = '/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple'
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary


def import_person(n):
    t = unreal.AssetImportTask()
    t.set_editor_property('filename', f'{GLB}/{n}.glb')
    t.set_editor_property('destination_path', f'{DST}/{n}')
    t.set_editor_property('automated', True)
    t.set_editor_property('replace_existing', True)
    t.set_editor_property('save', True)
    at.import_asset_tasks([t])
    sk = [p for p in t.get_editor_property('imported_object_paths')
          if isinstance(unreal.load_asset(p), unreal.SkeletalMesh)]
    return sk


def find_mesh(n):
    r = unreal.AssetRegistryHelpers.get_asset_registry()
    for a in r.get_assets_by_path(f'{DST}/{n}', recursive=True):
        if str(a.asset_class_path.asset_name) == 'SkeletalMesh':
            return a.get_asset()
    return None


def ik_rig(mesh, path):
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    folder, name = path.rsplit('/', 1)
    rig = at.create_asset(name, folder, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    c.apply_auto_generated_retarget_definition()
    eal.save_loaded_asset(rig, False)
    return rig


def retargeter(n):
    mesh = find_mesh(n)
    src_rig = ik_rig(unreal.load_asset(MANNY), f'{DST}/IK_Manny')
    tgt_rig = ik_rig(mesh, f'{DST}/{n}/IK_{n}')
    path = f'{DST}/{n}/RTG_{n}'
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rtg = at.create_asset(f'RTG_{n}', f'{DST}/{n}', unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
    try:
        c.add_default_ops()
    except Exception:
        pass
    try:
        c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
        c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.TARGET, tgt_rig)
    except Exception:
        pass
    c.set_preview_mesh(unreal.RetargetSourceOrTarget.SOURCE, unreal.load_asset(MANNY))
    c.set_preview_mesh(unreal.RetargetSourceOrTarget.TARGET, mesh)
    c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    # target (MPFB, T-pose) is turned into the source's A-pose so FK chains copy rotations 1:1
    c.create_retarget_pose('APose', unreal.RetargetSourceOrTarget.TARGET)
    c.set_current_retarget_pose('APose', unreal.RetargetSourceOrTarget.TARGET)
    c.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
    eal.save_loaded_asset(rtg, False)
    return rtg
