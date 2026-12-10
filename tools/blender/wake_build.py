"""blender -b -P wake_build.py -- <out_dir>
Boat wake: a flat foam mesh trailing the stern - two Kelvin arms spreading at about 19 degrees plus the churned centre
trail - with vertex alpha 1 at the boat fading to 0 at the far end (the game scales it with speed).
Origin at the stern on the water, trailing along -X, metres. Writes SM_Wake.fbx."""
import bpy, bmesh, math, os, sys

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()
col = bm.loops.layers.color.new("Col")
uvl = bm.loops.layers.uv.new("UV")
LEN, N = 26.0, 26


def strip(path, w0, w1, a0=1.0):
    """path(t) -> (x, y) centre, t 0..1; width grows w0 -> w1; alpha a0 -> 0"""
    rows = []
    for i in range(N + 1):
        t = i / N
        x, y = path(t)
        x2, y2 = path(min(1.0, t + 1.0 / N)) if t < 1 else path(t)
        dx, dy = (x2 - x, y2 - y) if t < 1 else (rows[-1][2], rows[-1][3])
        l = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / l, dx / l
        w = w0 + (w1 - w0) * t
        v0 = bm.verts.new((x + nx * w / 2, y + ny * w / 2, 0.0))
        v1 = bm.verts.new((x - nx * w / 2, y - ny * w / 2, 0.0))
        rows.append((v0, v1, dx, dy, t))
    for r0, r1 in zip(rows, rows[1:]):
        f = bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        for lo, (t, side) in zip(f.loops, ((r0[4], 0), (r0[4], 1), (r1[4], 1), (r1[4], 0))):
            a = a0 * (1.0 - t) ** 1.6
            lo[col] = (1.0, 1.0, 1.0, a)
            lo[uvl].uv = (side, t * 6.0)


ang = math.radians(19.5)
for s in (1, -1):
    strip(lambda t, s=s: (-LEN * t * math.cos(ang), s * (1.1 + LEN * t * math.sin(ang))), 0.9, 4.5, 0.85)
strip(lambda t: (-LEN * 0.8 * t, 0.0), 1.8, 6.0, 1.0)
me = bpy.data.meshes.new("SM_Wake")
bm.to_mesh(me)
o = bpy.data.objects.new("SM_Wake", me)
bpy.context.scene.collection.objects.link(o)
m = bpy.data.materials.new("Wake"); o.data.materials.append(m)
o.select_set(True)
bpy.context.view_layer.objects.active = o
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_Wake.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_space_transform=True, colors_type="LINEAR")
print("WAKE OK", len(me.polygons))
