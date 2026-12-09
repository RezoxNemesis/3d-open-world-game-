"""blender -b work/lumen_gt/lumen_gt_rig.blend -P gt_reexport.py : re-export LumenGT (+LODs) with FBX unit scaling so the
bones come into Unreal at scale 1 (FBX_SCALE_ALL gave every bone scale 100 -> giant physics boxes)."""
import bpy, os, sys, json
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_finish
out = os.path.expanduser("~/Games/LumenNYC/work/lumen_gt")
arm = bpy.data.objects["TaxiSkeleton"]
info = {"objects": [o.name for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]}
mesh = bpy.data.objects["LumenGT"]
lods = sorted([o for o in bpy.data.objects if o.name.startswith("LumenGT_LOD")], key=lambda o: o.name)
if not lods:
    lods = car_finish.make_lods(mesh)
# mirror glass gets its own slots (live SceneCapture images in Unreal) and a 0..1 planar UV each
import bmesh


def mirror_slots(o):
    me = o.data
    tip = me.materials.find("GTTip")
    if tip < 0:
        return 0
    idx = {}
    for nm in ("GTMirrorL", "GTMirrorR", "GTMirrorIn"):
        m = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
        m.diffuse_color = (0.75, 0.8, 0.85, 1)
        if me.materials.find(nm) < 0:
            me.materials.append(m)
        idx[nm] = me.materials.find(nm)
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.active
    groups = {"GTMirrorL": [], "GTMirrorR": [], "GTMirrorIn": []}
    for f in bm.faces:
        if f.material_index != tip or f.normal.x > -0.6:
            continue
        c = f.calc_center_median()
        if c.z > 0.45 and abs(c.y) > 0.85 and 0.5 < c.x < 1.4:
            groups["GTMirrorL" if c.y > 0 else "GTMirrorR"].append(f)
        elif c.z > 0.7 and abs(c.y) < 0.2 and 0.3 < c.x < 1.2:
            groups["GTMirrorIn"].append(f)
    n = 0
    for nm, fs in groups.items():
        if not fs:
            continue
        vs = [l.vert.co for f in fs for l in f.loops]
        y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
        z0, z1 = min(v.z for v in vs), max(v.z for v in vs)
        for f in fs:
            f.material_index = idx[nm]
            for l in f.loops:
                # seen from behind the glass (looking +X) the car's +Y is on the left: u grows towards -Y = mirror image
                l[uv].uv = ((y1 - l.vert.co.y) / max(y1 - y0, 1e-4), (l.vert.co.z - z0) / max(z1 - z0, 1e-4))
        n += len(fs)
        info.setdefault("mirror_faces", {})[o.name + ":" + nm] = len(fs)
    bm.to_mesh(me)
    bm.free()
    return n


def move_handles(o):
    """the flush door handles were built next to the hinges; slide them to the doors' free (rear) edges"""
    me = o.data
    tip = me.materials.find("GTTip")
    moved = 0
    tipv = {i for pl in me.polygons if pl.material_index == tip for i in pl.vertices}
    for vi in tipv:
        v = me.vertices[vi]
        c = v.co
        if 0.58 < c.z < 0.65 and 0.90 < abs(c.y) < 1.03:
            for hx, dx in ((0.82, -0.54), (-0.07, -0.75)):
                if abs(c.x - hx) < 0.095:
                    c.x += dx
                    moved += 1
                    break
    info.setdefault("handles", {})[o.name] = moved


for o in [mesh] + lods:
    move_handles(o)
    mirror_slots(o)

# the physics/vehicle bone must have an identity frame in Unreal: point 'body' along +Y like 'root'
bpy.context.view_layer.objects.active = arm
arm.hide_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones["body"]
eb.tail = eb.head + Vector((0, 0.3, 0))
eb.roll = 0.0
bpy.ops.object.mode_set(mode="OBJECT")
# centimetre scene: unit scale 0.01, everything x100 and applied, so the FBX carries cm and every bone is scale 1
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 0.01
for o in bpy.context.view_layer.objects:
    o.select_set(False)
kids = [o for o in bpy.data.objects if o.parent == arm]
for o in [arm] + kids:
    o.hide_set(False)
    o.select_set(True)
arm.scale = (100, 100, 100)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True, properties=True)
info["arm_scale"] = list(arm.scale)
info["mesh_dim"] = list(mesh.dimensions)
car_finish.export(arm, mesh, os.path.join(out, "LumenGT.fbx"))
for k, o in enumerate(lods, 1):
    car_finish.export(arm, o, os.path.join(out, "LumenGT_LOD%d.fbx" % k))
info["lods"] = [(o.name, [round(v, 1) for v in o.dimensions], o.parent.name if o.parent else None) for o in lods]
print("REEXPORT", json.dumps(info))
