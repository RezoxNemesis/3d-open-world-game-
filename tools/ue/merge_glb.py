"""Blender (headless): merge every mesh of each glb into one object (transforms applied, materials kept) so Unreal can
instance it as one static mesh.   blender -b --factory-startup --python merge_glb.py -- <out dir> <in.glb> [...]"""
import os
import sys

import bpy

args = sys.argv[sys.argv.index('--') + 1:]
out = args[0]
os.makedirs(out, exist_ok=True)
for src in args[1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not meshes:
        continue
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    # parents first, so the joined mesh keeps the world placement of every part
    for o in meshes:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    for o in list(bpy.context.scene.objects):
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    dst = os.path.join(out, os.path.basename(src))
    bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=False, export_apply=True)
    print('MERGED', dst, len(meshes))
print('MERGE DONE')
