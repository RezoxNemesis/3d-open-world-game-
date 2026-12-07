# Far-away versions of the New Yorkers: each npc_i.glb decimated to about a quarter of its triangles (bones and weights kept),
# saved as npc_i_lo.glb next to it. The game shows these beyond 18 m and the full people up close.
# blender -b -P npc_lod.py -- <npcs dir>
import bpy, sys, os, glob
d = sys.argv[sys.argv.index('--') + 1]
for f in sorted(glob.glob(os.path.join(d, 'npc_*.glb'))):
    if f.endswith('_lo.glb'): continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    t0 = t1 = 0
    for o in list(bpy.data.objects):
        if o.type != 'MESH': continue
        n = sum(len(p.vertices) - 2 for p in o.data.polygons); t0 += n
        if n > 1500:
            m = o.modifiers.new('lod', 'DECIMATE'); m.ratio = 0.25 if n > 6000 else 0.5; m.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = o
            for x in bpy.context.view_layer.objects: x.select_set(False)
            o.select_set(True)
            # the armature modifier must stay last and unapplied: put decimate first and apply only it
            while o.modifiers.find('lod') > 0: bpy.ops.object.modifier_move_up(modifier='lod')
            bpy.ops.object.modifier_apply(modifier='lod')
        t1 += sum(len(p.vertices) - 2 for p in o.data.polygons)
    out = f.replace('.glb', '_lo.glb')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True, export_apply=False, export_animations=True, export_animation_mode='ACTIONS', export_skins=True,
                              export_morph=False, export_yup=True, export_image_format='AUTO', export_def_bones=False)
    print('LOD', os.path.basename(f), t0, '->', t1, flush=True)
print('LOD DONE')
