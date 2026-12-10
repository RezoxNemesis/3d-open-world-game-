"""blender -b -P traffic_fleet.py -- <out_dir>
Procedural traffic vehicles for Lumen City, same 7 material slots as SM_TrafficCar (TC_Paint tinted per car in
Unreal, TC_Glass, TC_Head, TC_Tail, TC_Tyre, TC_Metal, TC_Black).  Origin on the ground under the centre, +X forward,
exported in centimetres.  Writes SM_TC_<Name>.fbx for: Taxi (sedan + roof sign), SUV, Van, Pickup, BoxTruck, and
fleet.png (a line-up render)."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
SLOTS = ["TC_Paint", "TC_Glass", "TC_Head", "TC_Tail", "TC_Tyre", "TC_Metal", "TC_Black"]
COL = {"TC_Paint": (0.6, 0.6, 0.62), "TC_Glass": (0.05, 0.07, 0.09), "TC_Head": (0.95, 0.95, 0.9),
       "TC_Tail": (0.7, 0.02, 0.02), "TC_Tyre": (0.02, 0.02, 0.02), "TC_Metal": (0.7, 0.7, 0.72), "TC_Black": (0.03, 0.03, 0.03)}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    for n in SLOTS:
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*COL[n], 1)
        mats[n] = m
    return mats


def obj_from_bm(bm, name, mat, mats, smooth=True, subsurf=0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if subsurf:
        mod = o.modifiers.new("s", "SUBSURF")
        mod.levels = subsurf
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="s")
    o.data.materials.append(mats[mat])
    for p in o.data.polygons:
        p.use_smooth = smooth
    return o


def loft(sections, name, mat, mats, n=16, sq=0.45, subsurf=1):
    """sections: (x, half_width, z_bottom, z_top) - rounded-box rings lofted along X, capped"""
    bm = bmesh.new()
    rings = []
    for x, hw, zb, zt in sections:
        cz, hz = (zb + zt) / 2, (zt - zb) / 2
        ring = []
        for i in range(n):
            t = 2 * math.pi * i / n
            c, s = math.cos(t), math.sin(t)
            ring.append(bm.verts.new((x, hw * math.copysign(abs(c) ** sq, c), cz + hz * math.copysign(abs(s) ** sq, s))))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return obj_from_bm(bm, name, mat, mats, subsurf=subsurf)


def box(c, size, mat, mats, rot_y=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object
    o.scale = size
    o.rotation_euler = (0, rot_y, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mats[mat])
    return o


def wheel(x, y, r, w, mats):
    out = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r, depth=w, location=(x, y, r), rotation=(math.pi / 2, 0, 0))
    t = bpy.context.object
    t.data.materials.append(mats["TC_Tyre"])
    for p in t.data.polygons:
        p.use_smooth = True
    out.append(t)
    s = 1 if y > 0 else -1
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r * 0.62, depth=0.02, location=(x, y + s * w / 2, r), rotation=(math.pi / 2, 0, 0))
    h = bpy.context.object
    h.data.materials.append(mats["TC_Metal"])
    out.append(h)
    return out


def vehicle(name, L, W, body, cabin, wheels, extras, mats):
    """body/cabin: section lists in metres (x from rear 0..L shifted to centre)"""
    objs = []
    sh = lambda secs: [(x - L / 2, hw, zb, zt) for x, hw, zb, zt in secs]
    objs.append(loft(sh(body), name + "_body", "TC_Paint", mats))
    if cabin:
        objs.append(loft(sh(cabin), name + "_cabin", "TC_Glass", mats, sq=0.3))
        top = max(zt for _, _, _, zt in cabin)
        inner = [(x, hw * 0.97, zt - 0.06, zt + 0.015) for x, hw, zb, zt in cabin[1:-1]]
        objs.append(loft(sh(inner), name + "_roof", "TC_Paint", mats, sq=0.35))
        # door pillars (B pillar) as paint strips on both sides
        xm = (cabin[1][0] + cabin[-2][0]) / 2 - L / 2
        for sgn in (1, -1):
            objs.append(box((xm, sgn * (cabin[1][1] + 0.005), (cabin[1][2] + top) / 2), (0.09, 0.03, top - cabin[1][2]), "TC_Paint", mats))
    for x, r, w in wheels:
        for y in (W / 2 - w / 2 + 0.01, -(W / 2 - w / 2 + 0.01)):
            objs += wheel(x - L / 2, y, r, w, mats)
    # bumpers, lights
    objs.append(box((L / 2 - 0.02, 0, 0.42), (0.12, W * 0.96, 0.18), "TC_Black", mats))
    objs.append(box((-L / 2 + 0.02, 0, 0.45), (0.12, W * 0.96, 0.18), "TC_Black", mats))
    for s in (1, -1):
        objs.append(box((L / 2 + 0.03, s * W * 0.36, 0.72), (0.04, 0.26, 0.1), "TC_Head", mats))
        objs.append(box((-L / 2 - 0.03, s * W * 0.38, 0.8), (0.04, 0.2, 0.12), "TC_Tail", mats))
        objs.append(box((L * 0.18, s * (W / 2 + 0.06), 1.0 if L < 5.2 else 1.15), (0.12, 0.1, 0.08), "TC_Black", mats))  # mirrors
    for e in extras:
        objs.append(e())
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = "SM_TC_" + name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def export(o, path):
    """metres in Blender; Unreal's FBX import converts to centimetres"""
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", bake_space_transform=True)


# ---- definitions (x from the rear bumper, metres): (x, half width, z bottom, z top)
def sedan_body(L, W):
    return [(0.0, W * 0.44, 0.32, 0.86), (0.25, W * 0.49, 0.28, 0.95), (1.2, W * 0.5, 0.26, 0.98),
            (L - 1.3, W * 0.5, 0.26, 0.95), (L - 0.3, W * 0.49, 0.28, 0.82), (L, W * 0.44, 0.34, 0.7)]


def sedan_cabin(L, W):
    return [(0.95, W * 0.36, 0.9, 0.95), (1.35, W * 0.44, 0.9, 1.42), (L - 2.05, W * 0.44, 0.9, 1.44),
            (L - 1.45, W * 0.42, 0.9, 0.98)]


FLEET = {
    "Taxi": dict(L=4.95, W=1.86, body=lambda L, W: sedan_body(L, W), cabin=lambda L, W: sedan_cabin(L, W),
                 wheels=[(1.0, 0.33, 0.23), (3.85, 0.33, 0.23)],
                 extras=[lambda: box((-0.15, 0, 1.52), (0.32, 0.7, 0.16), "TC_Head", MATS)]),
    "SUV": dict(L=4.9, W=1.95, body=lambda L, W: [(0.0, W * 0.46, 0.4, 1.05), (0.2, W * 0.5, 0.36, 1.12), (L - 1.1, W * 0.5, 0.36, 1.12),
                                                   (L - 0.25, W * 0.49, 0.38, 1.0), (L, W * 0.45, 0.42, 0.85)],
                cabin=lambda L, W: [(0.15, W * 0.44, 1.08, 1.12), (0.35, W * 0.46, 1.08, 1.75), (L - 1.75, W * 0.46, 1.08, 1.78),
                                    (L - 1.15, W * 0.44, 1.08, 1.15)],
                wheels=[(0.95, 0.38, 0.26), (3.85, 0.38, 0.26)], extras=[]),
    "Van": dict(L=5.4, W=2.0, body=lambda L, W: [(0.0, W * 0.48, 0.36, 2.05), (0.1, W * 0.5, 0.34, 2.12), (L - 1.2, W * 0.5, 0.34, 2.12),
                                                  (L - 0.6, W * 0.5, 0.34, 1.35), (L, W * 0.46, 0.38, 1.0)],
                cabin=lambda L, W: [(L - 1.25, W * 0.47, 1.25, 1.3), (L - 1.15, W * 0.48, 1.25, 1.95), (L - 0.75, W * 0.47, 1.25, 1.5),
                                    (L - 0.62, W * 0.46, 1.25, 1.32)],
                wheels=[(0.95, 0.36, 0.24), (4.35, 0.36, 0.24)], extras=[]),
    "Pickup": dict(L=5.6, W=2.0, body=lambda L, W: [(0.0, W * 0.48, 0.5, 1.12), (0.1, W * 0.5, 0.46, 1.16), (L - 1.0, W * 0.5, 0.44, 1.18),
                                                     (L - 0.25, W * 0.49, 0.46, 1.08), (L, W * 0.45, 0.5, 0.92)],
                   cabin=lambda L, W: [(L - 3.0, W * 0.46, 1.12, 1.2), (L - 2.95, W * 0.47, 1.12, 1.86), (L - 1.75, W * 0.47, 1.12, 1.88),
                                       (L - 1.2, W * 0.45, 1.12, 1.2)],
                   wheels=[(1.05, 0.4, 0.28), (4.4, 0.4, 0.28)],
                   extras=[lambda: box((-2.8 + 1.35, 0, 1.0), (2.4, 1.86, 0.25), "TC_Black", MATS)]),   # open bed floor
    "BoxTruck": dict(L=6.6, W=2.25, body=lambda L, W: [(L - 2.0, W * 0.46, 0.45, 2.1), (L - 1.9, W * 0.47, 0.42, 2.15),
                                                        (L - 0.4, W * 0.47, 0.42, 1.95), (L, W * 0.44, 0.45, 1.2)],
                     cabin=lambda L, W: [(L - 1.05, W * 0.45, 1.35, 1.4), (L - 0.85, W * 0.46, 1.35, 2.0), (L - 0.45, W * 0.45, 1.35, 1.75),
                                         (L - 0.35, W * 0.44, 1.35, 1.4)],
                     wheels=[(1.25, 0.45, 0.3), (5.6, 0.45, 0.3)],
                     extras=[lambda: box((-0.95, 0, 1.75), (4.4, 2.3, 2.5), "TC_Metal", MATS)]),            # cargo box
}

if __name__ == "__main__" and os.path.basename(sys.argv[sys.argv.index("-P") + 1] if "-P" in sys.argv else "") == "traffic_fleet.py":
    rendered = []
    for name, d in FLEET.items():
        MATS = reset()
        L, W = d["L"], d["W"]
        o = vehicle(name, L, W, d["body"](L, W), d["cabin"](L, W), d["wheels"], d["extras"], MATS)
        export(o, os.path.join(OUT, "SM_TC_%s.fbx" % name))
        rendered.append(name)

    # line-up preview of the last-built scene is not enough; rebuild all side by side for a picture
    MATS = reset()
    for k, (name, d) in enumerate(FLEET.items()):
        L, W = d["L"], d["W"]
        o = vehicle(name, L, W, d["body"](L, W), d["cabin"](L, W), d["wheels"], d["extras"], MATS)
        o.location.y = k * 3.0
        o.location.x = -k * 1.5
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    scn.render.resolution_x, scn.render.resolution_y = 1600, 800
    w = bpy.data.worlds.new("w"); w.use_nodes = True; scn.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.65, 0.7, 1)
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(30)))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
    cam.location = (14, -9, 5.5)
    cam.data.lens = 32
    cam.rotation_euler = (Vector((0, 6, 1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scn.camera = cam
    scn.render.filepath = os.path.join(OUT, "fleet.png")
    bpy.ops.render.render(write_still=True)
    print("FLEET OK", rendered)
