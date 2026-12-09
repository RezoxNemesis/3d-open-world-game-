"""blender -b -P traffic_car.py : a cheap static traffic car from the Lumen GT LOD2.
The full GT has ~50 material slots (one draw call each); traffic cars only need 7: paint (tinted per car in
Unreal), glass, black trim, bright metal, tyres, head lights, tail lights. Origin at the ground under the
car's centre, +X forward, centimetres.  Output: work/traffic/SM_TrafficCar.fbx + preview."""
import bpy, os, math
from mathutils import Vector

W = os.path.expanduser("~/Games/LumenNYC/work")
OUT = W + "/traffic/"
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=W + "/lumen_gt/LumenGT_LOD2.fbx")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    for m in list(o.modifiers):
        if m.type == "ARMATURE":
            o.modifiers.remove(m)
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
car = bpy.context.view_layer.objects.active
car.parent = None
for o in [o for o in bpy.data.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
car.vertex_groups.clear()

GROUPS = {
    "TC_Paint": ["GTPaint"],
    "TC_Glass": ["GTGlass"],
    "TC_Head": ["GTDRL", "GTLens", "LumenCyanLit", "LumenStarLit"],
    "TC_Tail": ["GTTail", "BuckleRed"],
    "TC_Tyre": ["TyreRubber", "MatRubber", "Hose"],
    "TC_Metal": ["Chrome", "LumenChrome", "SatinSilver", "RimMachined", "CastAlu", "RimGunmetal", "BrakeDisc", "Caliper",
                 "LumenSillPlate", "GTTip", "ZincGold", "RawSteel", "Exhaust", "GTMirrorL", "GTMirrorR", "GTMirrorIn"],
}
new_mats = {n: bpy.data.materials.new(n) for n in list(GROUPS) + ["TC_Black"]}
old = [s.material.name if s.material else "" for s in car.material_slots]


def target(name):
    for g, keys in GROUPS.items():
        if any(name.startswith(k) or k in name for k in keys):
            return g
    return "TC_Black"


order = list(new_mats)
remap = [order.index(target(n)) for n in old]
polys = car.data.polygons
idx = [remap[p.material_index] for p in polys]
car.data.materials.clear()
for n in order:
    car.data.materials.append(new_mats[n])
for p, i in zip(polys, idx):
    p.material_index = i
print("SLOTS", {n: idx.count(i) for i, n in enumerate(order)})

# metres or cm?  find size, put origin on the ground under the centre, +X forward (longest axis)
bb = [car.matrix_world @ Vector(c) for c in car.bound_box]
mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
size = mx - mn
print("SIZE", tuple(round(s, 3) for s in size))
if size.y > size.x:   # long axis on Y: turn so the car points +X (front = where the head lights are)
    car.rotation_euler.z = math.radians(-90)
    bpy.ops.object.transform_apply(rotation=True)
heads = [car.matrix_world @ car.data.vertices[v].co for p in polys if p.material_index == order.index("TC_Head") for v in p.vertices]
bb = [car.matrix_world @ Vector(c) for c in car.bound_box]
cx = (min(v.x for v in bb) + max(v.x for v in bb)) / 2
if heads and sum(h.x for h in heads) / len(heads) < cx:
    car.rotation_euler.z = math.radians(180)
    bpy.ops.object.transform_apply(rotation=True)
bb = [car.matrix_world @ Vector(c) for c in car.bound_box]
c = Vector(((min(v.x for v in bb) + max(v.x for v in bb)) / 2, (min(v.y for v in bb) + max(v.y for v in bb)) / 2, min(v.z for v in bb)))
car.location -= c
bpy.ops.object.transform_apply(location=True)
size = Vector((max(v.x for v in bb) - min(v.x for v in bb), max(v.y for v in bb) - min(v.y for v in bb), max(v.z for v in bb) - min(v.z for v in bb)))
scale = 1.0 if size.x > 100 else 100.0          # export in centimetres
if scale != 1.0:
    car.scale = (scale,) * 3
    bpy.ops.object.transform_apply(scale=True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.01)
bpy.ops.object.mode_set(mode="OBJECT")
# traffic cars are seen from outside and mostly far away: a third of the triangles is plenty
dec = car.modifiers.new("dec", "DECIMATE")
dec.ratio, dec.use_collapse_triangulate = 0.3, True
bpy.context.view_layer.objects.active = car
bpy.ops.object.modifier_apply(modifier="dec")
car.name = "SM_TrafficCar"
print("VERTS", len(car.data.vertices), "TRIS~", sum(len(p.vertices) - 2 for p in car.data.polygons))
sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
bpy.ops.export_scene.fbx(filepath=OUT + "SM_TrafficCar.fbx", use_selection=False, object_types={"MESH"},
                         apply_scale_options="FBX_SCALE_NONE", global_scale=1.0, axis_forward="X", axis_up="Z")
print("DONE")
