"""Blender CLI: split a Forge motorbike (one mesh) into body + front wheel + rear wheel for Unreal.

blender -b -P bike_split.py -- <bike.glb> <out_dir> [length_m]

The bike is scaled to length_m (default 2.05), turned to face +X with wheels on the ground at z=0.
Wheels are found as the lowest front and rear ends: everything within the measured tyre radius of
each axle (and inside the tyre width) becomes that wheel. Writes body.glb, wheel_F.glb, wheel_R.glb
(each wheel centred on its axle) and bike.json (axle positions, radius, width) in Blender metres.
"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

a = sys.argv[sys.argv.index("--") + 1:]
src, out = a[0], a[1]
L = float(a[2]) if len(a) > 2 else 2.05
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ms = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.context.view_layer.update()
for o in ms:
    mw = o.matrix_world.copy(); o.parent = None; o.data.transform(mw); o.matrix_world = Matrix()
bpy.ops.object.select_all(action="DESELECT")
for o in ms:
    o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1:
    bpy.ops.object.join()
bike = bpy.context.view_layer.objects.active
V = np.array([list(v.co) for v in bike.data.vertices])
ext = V.max(0) - V.min(0)
# long axis -> X
if ext[1] > ext[0]:
    bike.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
V = np.array([list(v.co) for v in bike.data.vertices])
s = L / (V[:, 0].max() - V[:, 0].min())
c = (V.max(0) + V.min(0)) / 2
bike.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-c[0], -c[1], -V[:, 2].min()))))
V = np.array([list(v.co) for v in bike.data.vertices])
# the front is the end with the mirrors / handlebar (the bike's highest points)
top = V[V[:, 2] > V[:, 2].max() - 0.08]
if top[:, 0].mean() < 0:
    bike.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    V = np.array([list(v.co) for v in bike.data.vertices])
xmin, xmax = V[:, 0].min(), V[:, 0].max()


def axle(end):
    """Tyre circle at one end: radius from the lowest band, centre at (x, 0, r)."""
    side = V[:, 0] > (xmax - 0.45 * L) if end > 0 else V[:, 0] < (xmin + 0.45 * L)
    low = V[side & (V[:, 2] < 0.06)]
    x0 = np.median(low[:, 0]) if len(low) else (xmax - 0.32 if end > 0 else xmin + 0.32)
    tip = xmax if end > 0 else xmin
    r = abs(tip - x0) * 0.98
    r = min(max(r, 0.25), 0.38)
    return np.array([x0, 0.0, r]), r


axles, info = {}, {}
for k, e in (("F", 1), ("R", -1)):
    ctr, r = axles[k] = axle(e)
    info[k] = {"axle": ctr.tolist(), "radius": float(r)}
# both wheels of a street bike are the same size: use the larger measured radius, centre height = radius
rr = max(axles["F"][1], axles["R"][1])
for k in axles:
    ctr = axles[k][0].copy(); ctr[2] = rr
    axles[k] = (ctr, rr); info[k] = {"axle": ctr.tolist(), "radius": float(rr)}
# the front of the bike: the end with the headlight is higher; the rear has the seat tail. Compare max z near ends.
fz = V[V[:, 0] > xmax - 0.3][:, 2].max(); rz = V[V[:, 0] < xmin + 0.3][:, 2].max()
print("ENDS front z", fz, "rear z", rz)

bm = bmesh.new(); bm.from_mesh(bike.data); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
width = {}
groups = {}
for k, (ctr, r) in axles.items():
    d = np.hypot(V[:, 0] - ctr[0], V[:, 2] - ctr[2])
    inr = (d < r * 1.02)
    w = np.percentile(np.abs(V[inr & (d > r * 0.8)][:, 1]), 95) if (inr & (d > r * 0.8)).any() else 0.09
    w = min(max(w, 0.05), 0.14)
    sel = inr & (np.abs(V[:, 1]) < w * 1.05)
    groups[k] = set(np.nonzero(sel)[0].tolist())
    info[k]["width"] = float(2 * w)
bm.free()


def export_part(name, keep_fn, shift):
    o = bike.copy(); o.data = bike.data.copy(); bpy.context.scene.collection.objects.link(o)
    b = bmesh.new(); b.from_mesh(o.data); b.faces.ensure_lookup_table()
    kill = [f for f in b.faces if not keep_fn(f)]
    bmesh.ops.delete(b, geom=kill, context="FACES")
    b.to_mesh(o.data); b.free()
    o.data.transform(Matrix.Translation(-Vector(shift)))
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, name + ".glb"), use_selection=True, export_format="GLB")
    n = len(o.data.polygons); bpy.data.objects.remove(o); return n


def in_group(f, g):
    return sum(1 for v in f.verts if v.index in g) * 2 > len(f.verts)


counts = {}
counts["body"] = export_part("body", lambda f: not (in_group(f, groups["F"]) or in_group(f, groups["R"])), (0, 0, 0))
for k in ("F", "R"):
    counts["wheel_" + k] = export_part("wheel_" + k, lambda f, k=k: in_group(f, groups[k]), axles[k][0])
info["length"] = L
json.dump(info, open(os.path.join(out, "bike.json"), "w"), indent=1)
print("BIKE_OK", counts, info)
