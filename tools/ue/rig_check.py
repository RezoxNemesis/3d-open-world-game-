"""Blender CLI: pose a rigged car FBX (doors/bonnet/boot open, wheels steered) and render a check image.
blender -b -P rig_check.py -- <rig.fbx> <out.png>"""
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=a[0], primary_bone_axis="X", secondary_bone_axis="Y")
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
mesh = next(o for o in bpy.data.objects if o.type == "MESH")
cnt = {g.name: 0 for g in mesh.vertex_groups}
for v in mesh.data.vertices:
    for g in v.groups:
        cnt[mesh.vertex_groups[g.group].name] += 1
print("GROUPS", cnt)
ang = {"door_FL": 62, "door_FR": -62, "door_RL": 62, "door_RR": -62, "bonnet": -55, "boot": 60}
from mathutils import Matrix
for pb in arm.pose.bones:
    deg = ang.get(pb.name, 90 if pb.name == "steering" else None)
    if deg is None:
        continue
    h, t = pb.bone.head_local, pb.bone.tail_local
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, (t - h).normalized()) @ Matrix.Translation(-h)
    pb.matrix = R @ pb.bone.matrix_local
    bpy.context.view_layer.update()
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
cam.location = (6.5, -5.5, 3.6)
d = Vector((0, 0, 0.8)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
w = bpy.data.worlds.new("w"); sc.world = w
sc.render.filepath = a[1]
bpy.ops.render.render(write_still=True)
print("CHECK_OK")
