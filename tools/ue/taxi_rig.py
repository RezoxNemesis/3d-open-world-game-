"""Blender CLI: rig an OREZ Forge car for an Unreal Chaos vehicle.

blender -b -P taxi_rig.py -- <forge game dir> <name> <out.fbx> [bones.json]

Input (Forge "game" folder): <name>_body.glb with Part_door_FL/FR/RL/RR, Part_bonnet,
Part_boot and Interior nodes, <name>_wheel.glb, <name>_steer.glb, <name>.json with
wheel centres, hinge points and the steering-wheel position (x right, -y front, z up, metres).

Output: one skinned mesh + armature. The car faces Blender +X so it imports facing
Unreal +X. Bones: root > body > wheel_FL/FR/RL/RR, door_FL/FR/RL/RR, bonnet, boot,
steering. Every part is skinned rigidly (weight 1) to its bone, so doors and lids
rotate about their real hinges. bones.json may rename bones, e.g. {"wheel_FL": "FL"}.
"""
import bpy, json, math, os, sys
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
src, name, out = argv[0], argv[1], argv[2]
rename = json.load(open(argv[3])) if len(argv) > 3 else {}
J = json.load(open(os.path.join(src, name + ".json")))
ROT = Matrix.Rotation(math.radians(90), 4, "Z")      # Forge front (-y) -> +X


def bn(n):
    return rename.get(n, n)


def P(v):
    return ROT @ Vector(v)


bpy.ops.wm.read_factory_settings(use_empty=True)


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


body = imp(os.path.join(src, name + "_body.glb"))
meshes = [o for o in body if o.type == "MESH"]


def group_of(o):
    """Which bone a body mesh belongs to: walk up to the first Part_* node."""
    p = o
    while p is not None:
        if p.name.startswith("Part_"):
            return p.name[5:]
        p = p.parent
    return "body"


parts = []
for o in meshes:
    parts.append((o, group_of(o)))

# wheels and steering wheel: one copy per axle position
wheel_src = [o for o in imp(os.path.join(src, name + "_wheel.glb")) if o.type == "MESH"]
r = J["radius"]
for key, c in J["wheels"].items():
    for w in wheel_src:
        d = w.copy(); d.data = w.data.copy(); bpy.context.scene.collection.objects.link(d)
        d.parent = None
        # wheel template is centred on its hub with the axle along x; mirror for the right side
        d.matrix_world = Matrix.Translation(Vector(c)) @ (Matrix.Scale(-1, 4, (1, 0, 0)) if c[0] > 0 else Matrix())
        parts.append((d, "wheel_" + key))
for w in wheel_src:
    bpy.data.objects.remove(w)

st = J.get("steer")
if st and os.path.isfile(os.path.join(src, name + "_steer.glb")):
    for s in [o for o in imp(os.path.join(src, name + "_steer.glb")) if o.type == "MESH"]:
        parts.append((s, "steering"))

# bake every transform into vertices, then turn the whole car to face +X
bpy.context.view_layer.update()
mws = [o.matrix_world.copy() for o, _ in parts]          # record all first: parts parent each other
for o, _ in parts:
    o.parent = None
def pivot(g):
    """Forge stores hinged parts and the steering wheel around their own pivot; the json says where it goes."""
    P_ = J.get("parts", {})
    if g in P_:
        h = Vector(P_[g].get("hinge", (0, 0, 0)))
        if P_[g].get("parent") in P_:                  # window glass: relative to its door's hinge
            h = h + Vector(P_[P_[g]["parent"]]["hinge"])
        return Matrix.Translation(h)
    if g == "steering" and st:
        return Matrix.Translation(Vector(st))
    return Matrix()


for (o, g), mw in zip(parts, mws):
    o.data = o.data.copy()
    M = ROT @ pivot(g) @ mw
    o.data.transform(M); o.matrix_world = Matrix()
    if M.determinant() < 0:                         # mirrored wheel: turn its faces back out
        import bmesh
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(o.data); bm.free()

# armature
arm_data = bpy.data.armatures.new("taxi_rig")
arm = bpy.data.objects.new(name + "_rig", arm_data)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones


def bone(n, head, tail, parent=None):
    b = eb.new(bn(n)); b.head = head; b.tail = tail
    if parent:
        b.parent = eb[bn(parent)]
    return b


bone("root", Vector((0, 0, 0)), Vector((0, 0, 0.3)))
bone("body", Vector((0, 0, r)), Vector((0, 0, r + 0.3)), "root")
for key, c in J["wheels"].items():
    h = P(c)
    bone("wheel_" + key, h, h + Vector((0, 0.25 if h.y > 0 else -0.25, 0)), "body")
for k, p in J.get("parts", {}).items():
    if p.get("parent") or "hinge" not in p:
        continue                                        # rides on its parent's bone
    h = P(p["hinge"]); ax = ROT.to_3x3() @ Vector(p["axis"])
    bone(k, h, h + ax.normalized() * 0.25 if ax.length else h + Vector((0, 0, 0.25)), "body")
if st:
    # the steering bone sits on the wheel rim's centre and points along its axle (smallest spread)
    import numpy as np
    sv = np.array([list(v.co) for o, g in parts if g == "steering" for v in o.data.vertices])
    if len(sv):
        c = sv.mean(0); w, V = np.linalg.eigh(np.cov((sv - c).T)); ax = Vector(V[:, 0])
        if ax.x > 0:
            ax = -ax                                     # towards the driver (car faces +X)
        h = Vector(c)
    else:
        h, ax = P(st), Vector((-1, 0, 0))
    bone("steering", h, h + ax * 0.2, "body")
bpy.ops.object.mode_set(mode="OBJECT")
names = {b.name for b in arm_data.bones}

# --- separate parts for Unreal: one glb per moving part, vertices relative to its pivot -------------
# pivots.json gives each pivot (Blender metres, car facing +X, +Y = left) and hinge axis.
pdir = os.path.splitext(out)[0] + "_parts"
os.makedirs(pdir, exist_ok=True)
piv = {}
groups = {}
def owner(g):
    p = J.get("parts", {}).get(g, {})
    return p["parent"] if p.get("parent") in names else (g if g in names else "body")


for o, g in parts:
    groups.setdefault(owner(g), []).append(o)
for g, objs in groups.items():
    if g.startswith("wheel_") and g not in ("wheel_FL", "wheel_FR"):
        continue                                    # one left and one right wheel are enough
    b = arm_data.bones.get(g)
    h = b.head_local.copy() if (b and g != "body") else Vector((0, 0, 0))
    ax = (b.tail_local - b.head_local).normalized() if (b and g != "body") else Vector((0, 0, 1))
    copies = []
    for o in objs:
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); copies.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = g
    j.data.transform(Matrix.Translation(-h))
    bpy.ops.object.select_all(action="DESELECT"); j.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(pdir, g + ".glb"), use_selection=True,
                              export_format="GLB", export_apply=True)
    piv[g] = {"pivot": list(h), "axis": list(ax)}
    bpy.data.objects.remove(j)
piv["_wheels"] = {k: list(arm_data.bones["wheel_" + k].head_local) for k in J["wheels"]}
piv["_radius"] = r
piv["_open_deg"] = {k: -p.get("open_deg", 0) for k, p in J.get("parts", {}).items() if "open_deg" in p}
json.dump(piv, open(os.path.join(pdir, "pivots.json"), "w"), indent=1)
print("PARTS_OK", pdir, sorted(piv))

# join into one mesh with one vertex group per part
for o, g in parts:
    g = bn(owner(g))
    vg = o.vertex_groups.new(name=g)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
bpy.ops.object.select_all(action="DESELECT")
for o, _ in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0][0]
bpy.ops.object.join()
car = bpy.context.view_layer.objects.active
car.name = name
car.parent = arm
m = car.modifiers.new("Armature", "ARMATURE"); m.object = arm

# drop leftover empties from the imports
for o in list(bpy.data.objects):
    if o.type == "EMPTY":
        bpy.data.objects.remove(o)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, add_leaf_bones=False,
                         bake_anim=False, mesh_smooth_type="FACE", apply_unit_scale=True,
                         object_types={"ARMATURE", "MESH"}, primary_bone_axis="X",
                         secondary_bone_axis="Y", path_mode="COPY", embed_textures=True)
for gname in ("door_FL", "bonnet", "steering"):
    gi = car.vertex_groups[bn(gname)].index if bn(gname) in car.vertex_groups else None
    vs = [v.co for v in car.data.vertices if gi is not None and any(g.group == gi for g in v.groups)]
    if vs:
        print("PREEXPORT", gname, [round(min(v[i] for v in vs), 2) for i in range(3)], [round(max(v[i] for v in vs), 2) for i in range(3)])
bb = [car.matrix_world @ Vector(v) for v in car.bound_box]
print("RIG_OK", out, "bones", sorted(names), "x", min(v.x for v in bb), max(v.x for v in bb))
