"""blender -b taxi_car_rig.blend -P rig_test_render.py -- out_dir : pose test of the car rig.
rest pose and an 'everything moving' pose (steer, bump, roll, doors open, seats slid/reclined, wheel turned)
rendered from the same cameras so any part that drifts or separates shows up."""
import bpy, sys, os, math
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.dirname(__file__))
sc = bpy.context.scene
names = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.7
if not sc.world: sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
wn = sc.world.node_tree; bg = wn.nodes["Background"]; bg.inputs[0].default_value = (0.35, 0.35, 0.36, 1)
lp = wn.nodes.new("ShaderNodeLightPath"); wb = wn.nodes.new("ShaderNodeBackground"); wb.inputs[1].default_value = 1.7
mx = wn.nodes.new("ShaderNodeMixShader")
wn.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); wn.links.new(bg.outputs[0], mx.inputs[1])
wn.links.new(wb.outputs[0], mx.inputs[2]); wn.links.new(mx.outputs[0], wn.nodes["World Output"].inputs["Surface"])
for loc, en in (((3, 3, 4), 600), ((-3, -3, 3.5), 350), ((0, 0, 5), 500)):
    l = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); l.data.energy = en; l.data.size = 3; l.location = loc
    l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
ao = bpy.data.objects["TaxiSkeleton"]


def pose(v):
    for pb in ao.pose.bones:
        pb.rotation_mode = "XYZ"; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)
    for n, (kind, val) in v.items():
        pb = ao.pose.bones.get(n)
        if pb is None:
            continue
        if kind == "rot":
            pb.rotation_euler = [math.radians(a) for a in val]
        else:
            pb.location = val
    bpy.context.view_layer.update()


def shots(tag):
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    for nm, loc, tgt, lens in (("front34", (5.2, 4.2, 1.6), (0.1, 0, 0.1), 32), ("rear34", (-5.0, -4.2, 1.5), (0, 0, 0.1), 32),
                               ("top", (0, 0, 8.0), (0, 0, 0), 32), ("wheel", (2.6, 2.2, 0.35), (WX, 0.875, -0.07), 40),
                               ("side", (0.0, 7.5, 0.3), (0.0, 0.0, 0.3), 40)):
        cam.location = loc; cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        if nm == "top":
            cam.rotation_euler = (0, 0, -math.pi / 2)
        sc.render.filepath = os.path.join(out, "%s_%s.png" % (tag, nm)); bpy.ops.render.render(write_still=True)


WX = 1.423
pose({})
shots("rest")
pose({"steer_FL": ("rot", (0, 25, 0)), "steer_FR": ("rot", (0, 25, 0)),
      "susp_FL": ("loc", (0, 0.06, 0)), "susp_RR": ("loc", (0, -0.05, 0)),
      "wheel_FL": ("rot", (0, 40, 0)), "wheel_FR": ("rot", (0, 40, 0)), "wheel_RL": ("rot", (0, 40, 0)), "wheel_RR": ("rot", (0, 40, 0)),
      "door_front_l": ("rot", (0, -65, 0)), "door_rear_l": ("rot", (0, -60, 0)),
      "door_front_r": ("rot", (0, 65, 0)), "door_rear_r": ("rot", (0, 60, 0)),
      "seat_driver": ("loc", (0, -0.12, 0)), "seat_pass_back": ("rot", (0, 20, 0)),
      "steering_wheel": ("rot", (0, 90, 0)), "hood": ("rot", (0, -50, 0)), "trunk": ("rot", (0, 55, 0)), "gear_lever": ("rot", (15, 0, 0)), "pedal_brake": ("rot", (20, 0, 0))})
shots("moved")
print("RIGTEST_OK")
