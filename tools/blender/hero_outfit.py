"""Hero street outfit fitted to Vikas' MetaHuman body: jeans, T-shirt, sneakers.
Each garment is a shell grown from the body's own faces (picked by which bones drive them), pushed out
along the normals and thickened, so it follows the body exactly and never shows skin through it.
Weights are copied from the body, so in Unreal it is leader-posed to the body like the MetaHuman outfit.
blender -b -P hero_outfit.py -- <body.fbx> <out.fbx> <preview.png>"""
import sys, math
import bpy, bmesh
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, PREV = argv[0], argv[1], argv[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("MESHES", [(o.name, len(o.data.vertices)) for o in meshes])
# the MetaHuman body comes in as several parts (torso, arms, legs...); keep LOD0 parts only and join them
meshes = [o for o in meshes if "LOD" not in o.name.upper() or "LOD0" in o.name.upper()]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.0001)
bpy.ops.object.mode_set(mode="OBJECT")
print("BODY", body.name, len(body.data.vertices), "dims", tuple(round(d, 3) for d in body.dimensions))

GROUPS = {g.index: g.name for g in body.vertex_groups}


def bone_weights(v):
    return {GROUPS[g.group]: g.weight for g in v.groups if g.weight > 0.001}


def has(names, keys):
    return any(any(k in n for k in keys) for n in names)


def pick(test):
    """Face indices whose vertices all pass test(weights dict, co)."""
    me = body.data
    ok = [test(bone_weights(v), v.co) for v in me.vertices]
    return [f.index for f in me.polygons if all(ok[i] for i in f.vertices)]


zs = [v.co.z for v in body.data.vertices]
H = max(zs) - min(zs)
Z0 = min(zs)
UNIT = 1.0 if H > 50 else 0.01  # body in cm (UE export) or m
print("height", H, "Z0", Z0, "world zmin", min((body.matrix_world @ v.co).z for v in body.data.vertices))


def w_sum(w, keys):
    return sum(x for n, x in w.items() if any(k in n.lower() for k in keys))


LEG = ("pelvis", "thigh", "calf")
FOOT = ("foot", "ball", "toe")
TORSO = ("spine", "clavicle", "upperarm")
ARMS_LOW = ("lowerarm", "hand", "neck", "head")

jeans = lambda w, co: w_sum(w, LEG + ("spine_01",)) > 0.55 and w_sum(w, FOOT) < 0.05 and co.z > Z0 + 0.06 * H and co.z < Z0 + 0.60 * H
tee = lambda w, co: w_sum(w, TORSO) > 0.5 and w_sum(w, ARMS_LOW) < 0.15 and w_sum(w, ("thigh",)) < 0.05 and co.z > Z0 + 0.50 * H and co.z < Z0 + 0.83 * H \
    and not (w_sum(w, ("upperarm",)) > 0.5 and abs(co.x) > 0.25 * H)
shoe = lambda w, co: co.z < Z0 + 0.075 * H


def shell(name, faces, offset, thick, color, rough=0.8):
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    keep = set(faces)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    m2 = bpy.data.meshes.new(name)
    bm.to_mesh(m2)
    bm.free()
    o = bpy.data.objects.new(name, m2)
    bpy.context.collection.objects.link(o)
    o.matrix_world = body.matrix_world
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    bpy.context.view_layer.objects.active = o
    # smooth the shell a little so it drapes instead of hugging every muscle
    sm = o.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
    sm.factor, sm.iterations, sm.use_only_smooth = 0.5, 6, True
    disp = o.modifiers.new("push", "DISPLACE")
    disp.strength, disp.mid_level, disp.direction = offset * UNIT * 100, 0.0, "NORMAL"
    sol = o.modifiers.new("thick", "SOLIDIFY")
    sol.thickness, sol.offset, sol.use_rim = thick * UNIT * 100, 1.0, True
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    dt = o.modifiers.new("w", "DATA_TRANSFER")
    dt.object, dt.use_vert_data, dt.data_types_verts, dt.vert_mapping = body, True, {"VGROUP_WEIGHTS"}, "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "ALL", "NAME"
    bpy.ops.object.modifier_apply(modifier="w")
    am = o.modifiers.new("arm", "ARMATURE")
    am.object = arm
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    bb = [o.matrix_world @ Vector(b) for b in o.bound_box]
    print(name, len(o.data.vertices), "verts", "zmin", round(min(b.z for b in bb), 3), "zmax", round(max(b.z for b in bb), 3))
    return o


j = shell("Hero_Jeans", pick(jeans), 0.010, 0.006, (0.05, 0.09, 0.18))
t = shell("Hero_Tee", pick(tee), 0.012, 0.004, (0.55, 0.06, 0.05))
s = shell("Hero_Sneakers", pick(shoe), 0.012, 0.012, (0.85, 0.85, 0.83), 0.5)

# flatten the sneaker soles to the ground plane so they stand like shoes, not socks
for v in s.data.vertices:
    co = s.matrix_world @ v.co
    floor = Z0 - 0.004 * H
    if co.z < Z0 + 0.012 * H:
        co.z = floor
        v.co = s.matrix_world.inverted() @ co

bpy.ops.object.select_all(action="DESELECT")
for o in (j, t, s):
    o.select_set(True)
bpy.context.view_layer.objects.active = j
bpy.ops.object.join()
j.name = "Hero_StreetOutfit"

# preview (body + outfit), front and back
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 900, 900
w = bpy.data.worlds.new("w"); w.color = (0.5, 0.5, 0.55); scn.world = w
c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(c); scn.camera = c
l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scn.collection.objects.link(l); l.rotation_euler = (0.8, 0.2, 0.6); l.data.energy = 4
cen = sum((body.matrix_world @ Vector(b) for b in body.bound_box), Vector()) / 8
D = (body.dimensions.z if body.dimensions.z > body.dimensions.y else body.dimensions.y) * 2.2
import os
for tag, yaw in (("front", 0), ("back", math.pi)):
    c.location = cen + Vector((math.sin(yaw) * 0, -math.cos(yaw) * D, 0)) if False else cen + Vector((0, -D if yaw == 0 else D, 0))
    d = cen - c.location
    c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = PREV.replace(".png", "_" + tag + ".png")
    bpy.ops.render.render(write_still=True)

# export just the outfit with the armature
bpy.ops.object.select_all(action="DESELECT")
j.select_set(True); arm.select_set(True)
bpy.data.objects.remove(body)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, add_leaf_bones=False, bake_anim=False,
                         apply_scale_options="FBX_SCALE_NONE", object_types={"ARMATURE", "MESH"})
print("DONE", OUT)
