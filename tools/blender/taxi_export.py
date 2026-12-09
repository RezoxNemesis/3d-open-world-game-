"""Export the clean taxi (built by taxi_build.py) as per-part glb files around the Unreal rig's pivots.
Run in Blender after taxi_build.py.  Output: ~/Games/LumenNYC/work/taxi2/parts/<part>.glb + pivots.json"""
import bpy, json, os
from mathutils import Vector

OUT = os.path.expanduser("~/Games/LumenNYC/work/taxi2/parts")
OLD = json.load(open(os.path.expanduser("~/Games/LumenNYC/work/taxi/taxi_rig_parts/pivots.json")))
os.makedirs(OUT, exist_ok=True)
G = globals()
STEER_C = G.get("STEER_C", Vector((0.50, 0.40, 0.985)))
STEER_N = G.get("STEER_N", Vector((-1.0, 0.0, 0.42)).normalized())


def export(objs, name, pivot):
    for s in bpy.context.selected_objects:
        s.select_set(False)
    dups = []
    for o in objs:
        d = o.copy()
        d.data = o.data.copy()
        bpy.context.scene.collection.objects.link(d)
        dups.append(d)
    for d in dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    if len(dups) > 1:
        bpy.ops.object.join()
    d = bpy.context.view_layer.objects.active
    d.data.transform(d.matrix_world)
    d.matrix_world.identity()
    d.data.transform(__import__("mathutils").Matrix.Translation(-Vector(pivot)))
    d.name = name
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_apply=True,
                              export_yup=True, export_materials="EXPORT")
    bpy.data.objects.remove(d, do_unlink=True)
    return path


ob = bpy.data.objects
res = {}
res["body"] = export([ob["tx_body"], ob["tx_part_glass"]], "body", (0, 0, 0))
for dn in ("door_FL", "door_FR", "door_RL", "door_RR"):
    parts = [ob[dn]] + ([ob[dn + "_glass"]] if dn + "_glass" in ob else [])
    res[dn] = export(parts, dn, OLD[dn]["pivot"])
for pn in ("hood", "trunk"):
    if pn in ob:
        PV = tuple(ob[pn].get("pivot") or {"hood": (0.985, 0.0, 0.975), "trunk": (-1.665, 0.0, 1.035)}[pn])
        res[pn] = export([ob[pn]], pn, PV)
w = ob["tx_wheel_FL"]
loc = w.location.copy()
w.location = (0, 0, 0)
res["wheel_FL"] = export([w], "wheel_FL", (0, 0, 0))
w.location = loc
res["steering"] = export([ob["tx_steering"]], "steering", tuple(STEER_C))
piv = {k: OLD[k] for k in OLD}
piv["steering"] = {"pivot": list(STEER_C), "axis": list(-STEER_N)}
piv["hood"] = {"pivot": list(ob["hood"].get("pivot", [0.985, 0.0, 0.975])), "axis": [0, 1, 0], "open_deg": 55}
piv["trunk"] = {"pivot": list(ob["trunk"].get("pivot", [-1.665, 0.0, 1.035])), "axis": [0, -1, 0], "open_deg": 60}
json.dump(piv, open(os.path.join(OUT, "pivots.json"), "w"), indent=1)
print(res)
