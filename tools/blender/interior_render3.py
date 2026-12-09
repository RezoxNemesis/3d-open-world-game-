"""blender -b interior_v3.blend -P interior_render3.py -- out_dir
Renders the interior from the same three viewpoints as the owner's reference pictures (side / top / front)
plus a 3/4 view, framed with the same metres-per-pixel the measurements used."""
import bpy, sys, os, math
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
names = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
sc.render.film_transparent = False
if not sc.world: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
wn = sc.world.node_tree; bg = wn.nodes["Background"]
bg.inputs[0].default_value = (0.35, 0.35, 0.36, 1); bg.inputs[1].default_value = 1.0
# the camera sees a white backdrop like the references, the lighting comes from a grey sky + softboxes
lp = wn.nodes.new("ShaderNodeLightPath"); wb = wn.nodes.new("ShaderNodeBackground")
wb.inputs[0].default_value = (1, 1, 1, 1); wb.inputs[1].default_value = 1.7
mx = wn.nodes.new("ShaderNodeMixShader"); wo = wn.nodes["World Output"]
wn.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); wn.links.new(bg.outputs[0], mx.inputs[1])
wn.links.new(wb.outputs[0], mx.inputs[2]); wn.links.new(mx.outputs[0], wo.inputs["Surface"])
sc.view_settings.view_transform = "Standard"
sc.view_settings.exposure = -0.7
for o in list(sc.objects):
    if o.type == "LIGHT" or (o.type == "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
for loc, en, sz in (((2.5, 2.5, 3.5), 500, 3), ((-2.0, -2.5, 3.0), 250, 3), ((0, 0, 4), 400, 4), ((3.5, -1.5, 1.2), 150, 2)):
    l = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); l.data.energy = en; l.data.size = sz; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0.4)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 50


def render(name, rx, ry):
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.filepath = os.path.join(out, name); bpy.ops.render.render(write_still=True)


# side: reference crop 1104 x 440 px at 3.3 mm/px, centre X 0.020 Z 0.281, looking from the driver side
cam.data.type = "ORTHO"; cam.data.ortho_scale = 1104 * 0.0033
cam.location = (0.0204, 6.0, 0.281); cam.rotation_euler = (math.pi / 2, 0, math.pi)
render("side.png", 1104, 440)
# top: 580 px wide at 3.69 mm/px across; along the car 3.33 mm/px (picture is stretched, fixed in the sheet)
cam.data.ortho_scale = int(887 * 0.00333 / 0.00369) * 0.00369
cam.location = (0.028, 0.0074, 6.0); cam.rotation_euler = (0, 0, -math.pi / 2)
render("top.png", 580, int(887 * 0.00333 / 0.00369))
# front, elevated like the reference
cam.data.type = "PERSP"; cam.data.lens = 35
cam.data.lens = 38
cam.location = (3.4, 0.0, 1.25)
cam.rotation_euler = (Vector((0.0, 0, 0.58)) - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
render("front.png", 1536, 1024)
cam.location = (2.2, 2.3, 1.75)
cam.rotation_euler = (Vector((-0.2, 0, 0.35)) - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 26
render("three_quarter.png", 1536, 1024)
cam.location = (-0.05, 0.25, 0.98); cam.data.lens = 18
cam.rotation_euler = (Vector((1.0, 0.05, 0.55)) - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
render("driver_view.png", 1536, 1024)
cam.location = (0.25, -1.6, 1.05); cam.data.lens = 24
cam.rotation_euler = (Vector((0.9, 0.1, 0.55)) - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
render("dash_side.png", 1536, 1024)
print("RENDER_OK")
