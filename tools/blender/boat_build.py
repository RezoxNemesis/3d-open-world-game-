"""blender -b -P boat_build.py -- <out_dir>
Salim Chacha's fishing boat (Konkan coast style), 9.2 m: wooden hull lofted from ribs with a raised, pointed bow
post, painted in bands (blue hull, white sheer stripe, red bottom), plank deck, a small wheelhouse aft with a tin roof,
a mast with a rolled sail and three flags, net bundle and crates. Origin at the waterline under the centre, +X forward,
metres. Writes SM_Boat_Salim.fbx and boat.png."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, rough=0.7, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


M = {"Hull": mat("Boat_HullBlue", (0.03, 0.18, 0.42), 0.55), "Stripe": mat("Boat_White", (0.85, 0.85, 0.8), 0.6),
     "Bottom": mat("Boat_Red", (0.45, 0.04, 0.03), 0.7), "Deck": mat("Boat_Wood", (0.33, 0.2, 0.1), 0.85),
     "Tin": mat("Boat_Tin", (0.5, 0.52, 0.55), 0.45, 0.6), "Cabin": mat("Boat_Cabin", (0.85, 0.7, 0.2), 0.6),
     "Black": mat("Boat_Black", (0.03, 0.03, 0.03), 0.8), "Flag1": mat("Boat_FlagSaffron", (0.95, 0.45, 0.05), 0.8),
     "Flag2": mat("Boat_FlagGreen", (0.05, 0.45, 0.12), 0.8), "Net": mat("Boat_Net", (0.1, 0.35, 0.3), 0.9),
     "Glass": mat("Boat_Glass", (0.05, 0.07, 0.08), 0.1)}
L = 9.2


def add(o, m):
    o.data.materials.append(M[m])
    return o


def hull():
    """rib sections from stern (x=0) to bow (x=L): half beam w, keel depth d (below waterline), sheer height h"""
    ribs = [(0.0, 1.05, -0.55, 0.95), (0.6, 1.25, -0.75, 0.9), (2.0, 1.4, -0.85, 0.85), (4.2, 1.42, -0.88, 0.85),
            (6.2, 1.25, -0.82, 0.92), (7.6, 0.85, -0.7, 1.1), (8.6, 0.38, -0.5, 1.35), (9.2, 0.04, -0.2, 1.65)]
    # interpolate the ribs (smooth catmull-like blend of neighbours) so the paint bands follow clean lines
    fine = []
    for (a, b) in zip(ribs, ribs[1:]):
        for k in range(6):
            t = k / 6
            fine.append(tuple(a[j] + (b[j] - a[j]) * t for j in range(4)))
    fine.append(ribs[-1])
    ribs = fine
    n = 28
    bm = bmesh.new()
    rings = []
    for x, w, d, h in ribs:
        ring = []
        for i in range(n + 1):
            t = i / n                     # 0 = port sheer, 0.5 = keel, 1 = starboard sheer
            a = math.pi * t
            y = -w * math.cos(a)
            # rounded V: deep at the keel, flaring up to the sheer
            z = h - (h - d) * math.sin(a) ** 0.85
            ring.append(bm.verts.new((x - L / 2, y, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))
    bm.faces.new(list(reversed(rings[0])))           # transom
    me = bpy.data.meshes.new("hull")
    bm.to_mesh(me)
    o = bpy.data.objects.new("hull", me)
    bpy.context.scene.collection.objects.link(o)
    mod = o.modifiers.new("s", "SOLIDIFY"); mod.thickness = 0.05; mod.offset = -1
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="s")
    for m in ("Hull", "Stripe", "Bottom"):
        o.data.materials.append(M[m])
    for p in o.data.polygons:
        z = sum((o.data.vertices[v].co.z for v in p.vertices)) / len(p.vertices)
        p.material_index = 1 if z > 0.62 else (2 if z < -0.05 else 0)
        p.use_smooth = True
    o["ribs"] = [list(r) for r in ribs]
    return o


def deck(ribs):
    """deck plank surface following the inside of the sheer, from the transom to just short of the bow"""
    bm = bmesh.new()
    rows = []
    for x, w, d, h in ribs:
        if x > L - 0.35:
            break
        rows.append((bm.verts.new((x - L / 2, -w * 0.93, 0.74)), bm.verts.new((x - L / 2, w * 0.93, 0.74))))
    for (a0, b0), (a1, b1) in zip(rows, rows[1:]):
        bm.faces.new((a0, b0, b1, a1))
    me = bpy.data.meshes.new("deck")
    bm.to_mesh(me)
    o = bpy.data.objects.new("deck", me)
    bpy.context.scene.collection.objects.link(o)
    mod = o.modifiers.new("s", "SOLIDIFY"); mod.thickness = 0.06
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="s")
    return add(o, "Deck")


def box(c, s, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot)
    o = bpy.context.object
    o.scale = s
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return add(o, m)


def cyl(c, r, d, m, rot=(0, 0, 0), v=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=c, rotation=rot)
    return add(bpy.context.object, m)


objs = [hull()]
objs.append(deck(objs[0]["ribs"]))
objs.append(box((L / 2 - 0.45, 0, 1.55), (0.12, 0.1, 0.8), "Deck", rot=(0, -0.35, 0)))  # bow post
# wheelhouse aft: yellow walls, windows, tin roof
objs.append(box((-3.0, 0, 1.45), (1.6, 1.9, 1.45), "Cabin"))
objs.append(box((-2.19, 0, 1.75), (0.02, 1.5, 0.45), "Glass"))
for s in (1, -1):
    objs.append(box((-3.0, s * 0.96, 1.75), (1.0, 0.02, 0.4), "Glass"))
objs.append(box((-3.0, 0, 2.22), (1.9, 2.2, 0.06), "Tin", rot=(0, 0.06, 0)))
# mast, rolled sail on its boom, flags
objs.append(cyl((0.9, 0, 3.2), 0.07, 5.0, "Deck"))
objs.append(cyl((0.4, 0, 1.9), 0.13, 2.4, "Stripe", rot=(0, math.pi / 2, 0)))
for k, (z, m) in enumerate(((5.55, "Flag1"), (5.25, "Flag2"), (4.95, "Flag1"))):
    objs.append(box((0.9 - 0.32, 0, z), (0.6, 0.02, 0.24), m))
# nets and crates on deck, gunwale rail
objs.append(cyl((1.9, 0.5, 0.95), 0.42, 0.5, "Net", v=16))
objs.append(box((2.6, -0.55, 0.95), (0.6, 0.45, 0.4), "Deck"))
objs.append(box((3.2, -0.5, 0.92), (0.5, 0.4, 0.35), "Bottom"))
for s in (1, -1):
    objs.append(box((-1.0, s * 1.36, 1.0), (5.6, 0.07, 0.07), "Black"))
# outboard motor at the transom
objs.append(box((-L / 2 - 0.15, 0, 0.55), (0.35, 0.35, 0.6), "Black"))
objs.append(cyl((-L / 2 - 0.2, 0, 0.0), 0.06, 0.8, "Tin"))

bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
boat = bpy.context.object
boat.name = "SM_Boat_Salim"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_Boat_Salim.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_space_transform=True)
print("BOAT", [round(v, 2) for v in boat.dimensions])

# preview on a flat sea
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
add(bpy.context.object, "Net")
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 1400, 800
w = bpy.data.worlds.new("w"); w.use_nodes = True; scn.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.68, 0.78, 1)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45), 0, math.radians(40)))
bpy.context.object.data.energy = 3.5
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
cam.location = (9, -9, 4.5)
cam.data.lens = 35
cam.rotation_euler = (Vector((0, 0, 1.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scn.camera = cam
scn.render.filepath = os.path.join(OUT, "boat.png")
bpy.ops.render.render(write_still=True)
print("BOAT OK")
