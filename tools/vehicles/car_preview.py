# A studio 3/4 picture of exported cars (body + 4 wheels from the json), Cycles on the GPU.
#   blender -b --factory-startup -P car_preview.py -- <dir with car files> <out.png> name [name...]
import bpy, sys, os, json, math
a = sys.argv[sys.argv.index('--') + 1:]
D, OUTP, names = os.path.expanduser(a[0]), os.path.expanduser(a[1]), a[2:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
def imp(p, loc, rz=0.0):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p)
    for o in set(bpy.data.objects) - before:
        if o.parent is None: o.location = loc; o.rotation_euler = (0, 0, rz)
x = 0.0
for n in names:
    info = json.load(open(f'{D}/{n}.json'))
    imp(f'{D}/{n}_body.glb', (x, 0, 0))
    for k, w in info['wheels'].items():
        imp(f'{D}/{n}_wheel.glb', (x + w[0], w[1], w[2]), math.pi if w[0] > 0 else 0.0)
    x += 2.6
for o in bpy.data.objects:
    if o.name.startswith('Cube'): o.hide_render = True
bpy.ops.mesh.primitive_plane_add(size=60); fl = bpy.context.object
m = bpy.data.materials.new('floor'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1)
m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.35; fl.data.materials.append(m)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
sky = w.node_tree.nodes.new('ShaderNodeTexSky')
w.node_tree.links.new(sky.outputs['Color'], w.node_tree.nodes['Background'].inputs['Color']); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.4
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = 3.5; sun = bpy.data.objects.new('sun', sd); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(50), 0, math.radians(30))
cd = bpy.data.cameras.new('c'); cd.lens = 40; cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
cx = (x - 2.6) / 2
cam.location = (cx - 7.5, -8.5, 2.6); cam.rotation_euler = (math.radians(78), 0, math.radians(-40))
sc.render.engine = 'CYCLES'; sc.cycles.samples = 64; sc.cycles.use_denoising = True
sc.render.resolution_x = 1600; sc.render.resolution_y = 900
prefs = bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX', 'CUDA'):
    try: prefs.compute_device_type = t; break
    except Exception: pass
prefs.get_devices()
for d_ in prefs.devices: d_.use = d_.type != 'CPU'
sc.cycles.device = 'GPU'
sc.view_settings.view_transform = 'AgX'
sc.render.filepath = OUTP
bpy.ops.render.render(write_still=True)
print('PREVIEW OK')
