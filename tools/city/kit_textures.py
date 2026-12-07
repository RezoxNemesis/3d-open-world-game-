# Game textures for the facade kit from the Poly Haven (CC0) downloads: 1K albedo + normal, named k_<what>_d/_n.jpg.
#   blender -b --python tools/city/kit_textures.py -- <polyhaven dir> <game tex dir>
import bpy, sys, os
argv = sys.argv[sys.argv.index('--') + 1:]
PH, TEX = os.path.expanduser(argv[0]), os.path.expanduser(argv[1])
MAP = {'k_stone': 'large_sandstone_blocks', 'k_brown': 'red_sandstone_wall', 'k_brick': 'red_brick_03', 'k_metal': 'painted_metal_shutter',
       'k_precast': 'concrete_wall_008', 'k_walk': 'concrete_pavement_02', 'k_asphalt': 'asphalt_02', 'k_granite': 'granite_tile',
       'k_rust': 'rusty_metal_02', 'k_wood': 'wood_planks', 'k_plywood': 'plywood', 'k_brick2': 'brown_brick_02', 'k_ybrick': 'yellow_bricks'}
sc = bpy.context.scene; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
for dst, src in MAP.items():
    for a, b in (('diff', 'd'), ('nor', 'n')):
        p = f'{PH}/{src}/{a}.jpg'
        if not os.path.exists(p): print('MISSING', p); continue
        im = bpy.data.images.load(p)
        if b == 'n': im.colorspace_settings.name = 'Non-Color'
        im.scale(1024, 1024)
        im.filepath_raw = f'{TEX}/{dst}_{b}.jpg'; im.file_format = 'JPEG'; 
        try: im.save(quality=90)
        except TypeError: im.save()
        bpy.data.images.remove(im)
        print('TEX', dst, b, flush=True)

import subprocess
subprocess.run([sys.executable if False else 'python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'jpg_strip_icc.py')] + [f'{TEX}/{d}_{b}.jpg' for d in MAP for b in 'dn' if os.path.exists(f'{TEX}/{d}_{b}.jpg')])
