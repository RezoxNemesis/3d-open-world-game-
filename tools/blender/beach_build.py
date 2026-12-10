"""blender -b -P beach_build.py -- <out_dir>
Marine Drive beach for Lumen City, built against the city's sea edge (x 120905 cm, y 45000..63000 cm, the promenade
11-16 m above the sea). Everything in metres with the origin at (120905, 45000, 0) cm in the level.
  SM_Beach      sand slope from 3 m under the promenade edge down to the waterline (~70 m out) and on to -4 m
  SM_ShoreFoam  a 7 m foam band along the waterline
  SM_Umbrella   striped beach umbrella (pole + 8-panel canopy)
  SM_Palm       coconut palm, 9 m, curved trunk + 10 fronds
  SM_ChaiStall  wooden chai stall with a tin roof and a counter
Writes the FBX files and beach.png."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
EDGE_Z = [(0.0, 10.95), (25.0, 11.0), (50.0, 11.38), (75.0, 11.88), (100.0, 12.67), (125.0, 13.6), (150.0, 14.83),
          (175.0, 15.73), (180.0, 15.9)]          # promenade height (m) along the beach (m from y 45000)
LENGTH, OUT_D, STEP = 180.0, 120.0, 2.0


def edge_z(y):
    for (a, za), (b, zb) in zip(EDGE_Z, EDGE_Z[1:]):
        if a <= y <= b:
            return za + (zb - za) * (y - a) / (b - a)
    return EDGE_Z[-1][1]


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ground(d, y):
    """height (m) at d metres out from the edge: a soft dune shoulder, the beach slope, then the sea bed"""
    ze = edge_z(y)
    return ze * (1.0 - smooth(0.0, 72.0, d)) - 4.0 * smooth(62.0, OUT_D, d) + 0.25 * math.sin(y * 0.21) * smooth(5, 40, d) * (1 - smooth(40, 70, d))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, rough=0.8, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def mirror_y(o):
    """FBX import into Unreal mirrors Y; pre-mirror level-placed meshes so they land the right way round, keeping
    their faces pointing up (a negative actor scale in Unreal turned the beach inside out)"""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for v in bm.verts:
        v.co.y = -v.co.y
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def export(o, name):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_space_transform=True)


def grid_mesh(name, xs, ys, zf, uvscale):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UV")
    rows = []
    for y in ys:
        rows.append([bm.verts.new((x, y, zf(x, y))) for x in xs])
    for r0, r1, y0, y1 in zip(rows, rows[1:], ys, ys[1:]):
        for i in range(len(xs) - 1):
            f = bm.faces.new((r0[i], r1[i], r1[i + 1], r0[i + 1]))
            for lo in f.loops:
                lo[uvl].uv = (lo.vert.co.x / uvscale, lo.vert.co.y / uvscale)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def beach():
    reset()
    xs = [-3.0] + [i * STEP for i in range(int(OUT_D / STEP) + 1)]
    ys = [i * STEP for i in range(int(LENGTH / STEP) + 1)]
    o = grid_mesh("SM_Beach", xs, ys, lambda x, y: ground(max(x, 0.0), y) + (0.02 if x < 0 else 0.0), 4.0)
    o.data.materials.append(mat("Beach_Sand", (0.76, 0.66, 0.48), 0.95))
    mirror_y(o)
    export(o, "SM_Beach")
    mirror_y(o)
    return o


def foam():
    """band along the waterline (where the ground crosses z 0), 7 m wide, just above the water; UV u across 0..1"""
    reset()
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UV")
    rows = []
    for i in range(int(LENGTH / STEP) + 1):
        y = i * STEP
        d = 0.0
        while ground(d, y) > 0.0 and d < OUT_D:
            d += 0.25
        rows.append((bm.verts.new((d - 4.5, y, 0.06)), bm.verts.new((d + 2.5, y, 0.06)), y))
    for (a0, b0, y0), (a1, b1, y1) in zip(rows, rows[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        for lo in f.loops:
            lo[uvl].uv = (0.0 if lo.vert in (a0, a1) else 1.0, lo.vert.co.y / 6.0)
    me = bpy.data.meshes.new("SM_ShoreFoam")
    bm.to_mesh(me)
    o = bpy.data.objects.new("SM_ShoreFoam", me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat("ShoreFoam", (1, 1, 1)))
    mirror_y(o)
    export(o, "SM_ShoreFoam")


def umbrella():
    reset()
    a = mat("Umb_A", (0.85, 0.15, 0.1), 0.7)
    b = mat("Umb_B", (0.95, 0.92, 0.85), 0.7)
    pole = mat("Umb_Pole", (0.55, 0.55, 0.58), 0.4, 0.6)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.025, depth=2.4, location=(0, 0, 1.2))
    p = bpy.context.object
    p.data.materials.append(pole)
    bm = bmesh.new()
    top = bm.verts.new((0, 0, 2.45))
    n, r = 16, 1.15
    ring = [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), 1.98)) for i in range(n)]
    for i in range(n):
        f = bm.faces.new((top, ring[i], ring[(i + 1) % n]))
        f.material_index = (i // 2) % 2
    me = bpy.data.meshes.new("canopy")
    bm.to_mesh(me)
    c = bpy.data.objects.new("canopy", me)
    bpy.context.scene.collection.objects.link(c)
    c.data.materials.append(a)
    c.data.materials.append(b)
    mod = c.modifiers.new("s", "SOLIDIFY"); mod.thickness = 0.01
    bpy.context.view_layer.objects.active = c
    bpy.ops.object.modifier_apply(modifier="s")
    p.select_set(True); c.select_set(True)
    bpy.context.view_layer.objects.active = c
    bpy.ops.object.join()
    export(bpy.context.object, "SM_Umbrella")


def palm():
    reset()
    bark = mat("Palm_Bark", (0.36, 0.28, 0.2), 0.95)
    leaf = mat("Palm_Leaf", (0.16, 0.36, 0.08), 0.7)
    nut = mat("Palm_Nut", (0.35, 0.42, 0.1), 0.6)
    parts = []
    # trunk: a gently curved chain of tapered cylinders
    pts = [Vector((0.25 * math.sin(t * 1.4) + 0.6 * t * t, 0, 9.0 * t)) for t in [i / 10 for i in range(11)]]
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        d = b - a
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.24 - 0.012 * k, radius2=0.23 - 0.012 * (k + 1), depth=d.length,
                                        location=(a + b) / 2)
        o = bpy.context.object
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        o.data.materials.append(bark)
        parts.append(o)
    crown = pts[-1]
    # fronds: arched strips hanging out from the crown
    for i in range(10):
        ang = 2 * math.pi * i / 10 + (0.2 if i % 2 else 0.0)
        bm = bmesh.new()
        L = 4.2 if i % 2 else 3.6
        prev = None
        for s in range(9):
            t = s / 8
            c = crown + Vector((math.cos(ang) * L * t, math.sin(ang) * L * t, 0.6 * math.sin(t * math.pi * 0.7) - 2.2 * t * t))
            w = 0.55 * math.sin(math.pi * min(1.0, t * 1.1 + 0.05))
            side = Vector((-math.sin(ang), math.cos(ang), 0)) * w
            row = (bm.verts.new(c - side + Vector((0, 0, -0.12 * w))), bm.verts.new(c), bm.verts.new(c + side + Vector((0, 0, -0.12 * w))))
            if prev:
                bm.faces.new((prev[0], row[0], row[1], prev[1]))
                bm.faces.new((prev[1], row[1], row[2], prev[2]))
            prev = row
        me = bpy.data.meshes.new("frond")
        bm.to_mesh(me)
        f = bpy.data.objects.new("frond", me)
        bpy.context.scene.collection.objects.link(f)
        f.data.materials.append(leaf)
        parts.append(f)
    for i in range(4):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=0.13,
                                             location=crown + Vector((0.25 * math.cos(i * 1.6), 0.25 * math.sin(i * 1.6), -0.25)))
        bpy.context.object.data.materials.append(nut)
        parts.append(bpy.context.object)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    export(bpy.context.object, "SM_Palm")


def chai_stall():
    reset()
    wood = mat("Stall_Wood", (0.42, 0.26, 0.14), 0.85)
    paint = mat("Stall_Paint", (0.1, 0.45, 0.35), 0.7)
    tin = mat("Stall_Tin", (0.55, 0.56, 0.58), 0.45, 0.6)
    steel = mat("Stall_Steel", (0.75, 0.75, 0.78), 0.3, 0.9)
    parts = []

    def box(c, s, m):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c)
        o = bpy.context.object
        o.scale = s
        bpy.ops.object.transform_apply(scale=True)
        o.data.materials.append(m)
        parts.append(o)
    box((0, 0, 0.5), (2.4, 1.3, 1.0), paint)                 # counter
    box((0, 0, 1.03), (2.5, 1.4, 0.06), wood)                # counter top
    for x in (-1.15, 1.15):
        for y in (-0.6, 0.6):
            box((x, y, 1.6), (0.08, 0.08, 2.2), wood)        # posts
    box((0, 0, 2.75), (2.9, 1.9, 0.05), tin)                 # roof
    box((0, -0.62, 2.45), (2.5, 0.04, 0.5), paint)           # sign board
    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.2, depth=0.35, location=(0.6, 0.1, 1.24))
    bpy.context.object.data.materials.append(steel); parts.append(bpy.context.object)   # chai kettle
    for i in range(6):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.035, depth=0.08, location=(-0.6 + i * 0.12, -0.3, 1.1))
        bpy.context.object.data.materials.append(steel); parts.append(bpy.context.object)  # cutting-chai glasses
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    export(bpy.context.object, "SM_ChaiStall")


b = beach()
foam()
umbrella()
palm()
chai_stall()
print("BEACH OK")

# preview: the beach with a few props, seen from the sea
reset()
objs = {}
for f in ("SM_Beach", "SM_ShoreFoam", "SM_Palm", "SM_Umbrella", "SM_ChaiStall"):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, f + ".fbx"))
    objs[f] = next(iter(set(bpy.data.objects) - before))
bpy.ops.mesh.primitive_plane_add(size=600, location=(150, 90, 0))
bpy.context.object.data.materials.append(mat("sea", (0.03, 0.15, 0.25), 0.1))
for n, loc in (("SM_Palm", (6, 40)), ("SM_Umbrella", (40, 60)), ("SM_ChaiStall", (22, 80))):
    o = objs[n]
    o.location = (loc[0], loc[1], ground(loc[0], loc[1]))
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 1400, 800
w = bpy.data.worlds.new("w"); w.use_nodes = True; scn.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.7, 0.82, 1)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(200)))
bpy.context.object.data.energy = 3.5
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
cam.location = (110, 20, 14)
cam.data.lens = 28
cam.rotation_euler = (Vector((30, 70, 4)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scn.camera = cam
scn.render.filepath = os.path.join(OUT, "beach.png")
bpy.ops.render.render(write_still=True)
print("BEACH PREVIEW OK")
