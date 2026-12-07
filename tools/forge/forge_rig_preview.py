# blender -b --factory-startup -P forge_rig_preview.py -- dir name out_prefix [open 0..1]
import bpy, sys, json, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index('--') + 1:]
D, N, OUTP = a[0], a[1], a[2]; OPEN = float(a[3]) if len(a) > 3 else 1.0
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
info = json.load(open(f'{D}/{N}.json'))
def imp(p):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); return [o for o in set(bpy.data.objects) - before if o.parent is None]
for o in imp(f'{D}/{N}_body.glb'): pass
import os
if os.path.exists(f'{D}/{N}_interior.glb'): imp(f'{D}/{N}_interior.glb')
for k, w in info['wheels'].items():
    for o in imp(f'{D}/{N}_wheel.glb'):
        o.location = w; o.rotation_euler = (0, 0, math.pi if w[0] > 0 else 0)
for k, p in info.get('parts', {}).items():
    objs = imp(f"{D}/{p['file']}") if 'file' in p else [o for o in bpy.data.objects if o.name.startswith(p.get('node', '#'))]
    for o in objs:
        o.location = p['hinge']
        ax = p['axis']; ang = math.radians(p['open_deg'] * OPEN)
        o.rotation_mode = 'AXIS_ANGLE'; o.rotation_axis_angle = (ang, *ax)
for m in bpy.data.materials:
    if m.name.startswith('ForgeLight') and m.use_nodes:
        b = m.node_tree.nodes.get('Principled BSDF')
        if b: b.inputs['Emission Strength'].default_value = 6.0
bpy.ops.mesh.primitive_plane_add(size=60); fl = bpy.context.object
mt = bpy.data.materials.new('floor'); mt.use_nodes = True; mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.3, 0.3, 0.31, 1); fl.data.materials.append(mt)
sc = bpy.context.scene
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.62, 0.62, 0.63, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9     # neutral grey studio: true colours
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = 3.0; sun = bpy.data.objects.new('sun', sd); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(50), 0, math.radians(30))
cd = bpy.data.cameras.new('c'); cd.lens = 35; cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x = 1400; sc.render.resolution_y = 800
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
# frame by the vehicle's own size (a 4.8 m taxi and a 12 m bus both fill the picture)
_pts = [o.matrix_world @ Vector(b) for o in bpy.data.objects if o.type == 'MESH' and o is not fl for b in o.bound_box]
_ext = max(max(p.y for p in _pts) - min(p.y for p in _pts), 2.0); _hgt = max(max(p.z for p in _pts), 1.0)
_k = max(1.0, _ext / 4.8); _aim = Vector((0, (max(p.y for p in _pts) + min(p.y for p in _pts)) / 2, _hgt * 0.45))
def shot(loc, tag, aim=None):
    aim = aim or _aim
    cam.location = loc; d = aim - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = OUTP + tag + '.png'; bpy.ops.render.render(write_still=True)
shot(tuple(_aim + Vector((-5.2, -4.6, 1.6)) * _k), 'front34')
shot(tuple(_aim + Vector((-4.8, 4.6, 1.9)) * _k), 'rear34')
shot((-1.6, -0.4 + (_aim.y if _k > 1.2 else 0), 3.4 * max(1.0, _hgt / 1.5)), 'top_in', Vector((0, _aim.y if _k > 1.2 else 0, 0.7)))
print('RIG PREVIEW OK')
