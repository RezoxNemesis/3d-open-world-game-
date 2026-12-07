# Game-sized textures for the New Yorkers: every image inside npc_*.glb (near and far versions) brought down to 1024 px
# (MakeHuman ships 2K-4K skins and clothes; 24 such people overflowed the RTX 3050's video memory). Bones, weights and
# materials are untouched.   blender -b -P npc_shrink.py -- <npcs dir> [max px]
import bpy, sys, os, glob
a = sys.argv[sys.argv.index('--') + 1:]
d = a[0]; MAX = int(a[1]) if len(a) > 1 else 1024
for f in sorted(glob.glob(os.path.join(d, 'npc_*.glb'))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    n = 0
    for im in bpy.data.images:
        w, h = im.size
        if max(w, h) > MAX:
            k = MAX / max(w, h); im.scale(max(1, int(w * k)), max(1, int(h * k))); n += 1
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_apply=False, export_animations=False, export_skins=True,
                              export_morph=False, export_yup=True, export_image_format='AUTO', export_def_bones=False)
    print('SHRINK', os.path.basename(f), n, 'images', flush=True)
print('SHRINK DONE')
