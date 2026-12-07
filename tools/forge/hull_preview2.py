# blender -b --factory-startup -P hull_preview.py -- in.glb out_prefix
import bpy, sys, math
a = sys.argv[sys.argv.index('--') + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=a[0])
for m in bpy.data.materials:
    if m.use_nodes:
        b = m.node_tree.nodes.get('Principled BSDF')
        if b: b.inputs['Roughness'].default_value = 0.35
bpy.ops.mesh.primitive_plane_add(size=60); fl = bpy.context.object
m = bpy.data.materials.new('floor'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1); fl.data.materials.append(m)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
sky = w.node_tree.nodes.new('ShaderNodeTexSky')
try: sky.sun_disc = False
except Exception: pass
try: sky.sun_intensity = 0.0
except Exception: pass
w.node_tree.links.new(sky.outputs['Color'], w.node_tree.nodes['Background'].inputs['Color']); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = 3.0; sun = bpy.data.objects.new('sun', sd); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(45), 0, math.radians(30))
cd = bpy.data.cameras.new('c'); cd.lens = 50; cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x = 1200; sc.render.resolution_y = 675
prefs = bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX', 'CUDA'):
    try: prefs.compute_device_type = t; break
    except Exception: pass
prefs.get_devices()
for d_ in prefs.devices: d_.use = d_.type != 'CPU'
import subprocess as _sp
try:
    _free = int(_sp.run(['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10).stdout.split()[0])
except Exception:
    _free = 9999
sc.cycles.device = 'GPU' if _free > 2500 else 'CPU'      # never fight the 3-D generator for the 6 GB card
if _free <= 2500: sc.cycles.samples = 24; sc.view_settings.view_transform = 'AgX'
sc.view_settings.exposure = 0.0
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
# glTF Y-up -Z forward -> Blender: car front toward +Y? body x(front=0) maps to glTF z = x - L/2 -> Blender y = -(z)= L/2 - x : front at +y
from mathutils import Vector
pts=[o.matrix_world @ Vector(b) for o in bpy.data.objects if o.type=='MESH' and o.name!='Plane' for b in o.bound_box]
mn=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))); mx=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
ctr=(mn+mx)/2; D=max((mx-mn).length,0.3)
def look(dirv, h):
    loc=ctr+Vector(dirv).normalized()*D*3.0+Vector((0,0,h*D)); d=ctr-loc
    return tuple(loc), d.to_track_quat('-Z','Y').to_euler()
shots = {k: look(v, h) for k, (v, h) in {'34': ((0.75, 0.75, 0), 0.35), 'side': ((-1, 0, 0), 0.05), 'rear34': ((-0.7, -0.75, 0), 0.4)}.items()}
for k,(loc,rot) in shots.items():
    cam.location = loc; cam.rotation_euler = rot
    sc.render.filepath = a[1] + k + '.png'
    bpy.ops.render.render(write_still=True)
print('PREVIEW OK')
raise SystemExit
shots0 = {'34': ((7.0, 6.5, 2.2), (78, 0, 133)), 'side': ((-9.5, 0, 0.9), (88, 0, -90)), 'rear34': ((-6.5, -7, 2.4), (76, 0, -43))}
for k, (loc, rot) in shots.items():
    cam.location = loc; cam.rotation_euler = tuple(math.radians(r) for r in rot)
    sc.render.filepath = a[1] + k + '.png'
    bpy.ops.render.render(write_still=True)
print('PREVIEW OK')
