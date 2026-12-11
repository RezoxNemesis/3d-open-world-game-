"""blender -b -P lighthouse_build.py -- <out_dir>
The Neel Marine Drive lighthouse (the turn of Zoya's race, Mission 8): a 28 m tapered masonry tower in red and white
bands on a rock base at the north end of the bay, an iron gallery with a railing, a glass lantern room, a domed cap
with a vane, and a keeper's hut. Metres, origin at the foot of the tower (ground level), +X towards the sea.
Writes SM_Lighthouse.fbx (one mesh, slots LT_White, LT_Red, LT_Glass, LT_Iron, LT_Stone, LT_Roof)."""
import bpy, bmesh, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/lighthouse")
os.makedirs(OUT, exist_ok=True)
reset()
WHITE = mat("LT_White", (0.92, 0.91, 0.87), 0.7)
RED = mat("LT_Red", (0.62, 0.08, 0.06), 0.6)
GLASS = mat("LT_Glass", (0.75, 0.85, 0.9), 0.05)
IRON = mat("LT_Iron", (0.08, 0.09, 0.1), 0.45, 0.7)
STONE = mat("LT_Stone", (0.32, 0.30, 0.28), 0.95)
ROOF = mat("LT_Roof", (0.12, 0.28, 0.24), 0.5, 0.6)
B = Builder("SM_Lighthouse")


def frustum(z0, z1, r0, r1, m, seg=40, caps=True):
    """a tapered ring wall from z0 radius r0 to z1 radius r1 (caps: closed top and bottom). Faces are wound for the
    kit's Y pre-mirror (kw_lib.finish flips Y without reversing faces): outward in Unreal."""
    i = B.mi(m)
    bm, uv = B.bm, B.uv
    bot = [bm.verts.new((r0 * math.cos(2 * math.pi * s / seg), r0 * math.sin(2 * math.pi * s / seg), z0)) for s in range(seg)]
    top = [bm.verts.new((r1 * math.cos(2 * math.pi * s / seg), r1 * math.sin(2 * math.pi * s / seg), z1)) for s in range(seg)]
    for s in range(seg):
        f = bm.faces.new((bot[s], top[s], top[(s + 1) % seg], bot[(s + 1) % seg]))
        f.material_index = i
        for lo in f.loops:
            lo[uv].uv = (s / seg * 2 * math.pi * (r0 + r1) / 2, lo.vert.co.z)
    if not caps:
        return
    for ring, rev in ((bot, False), (top, True)):
        f = bm.faces.new(list(reversed(ring)) if rev else ring)
        f.material_index = i


# rock base and plinth
for k, (r, h) in enumerate(((7.5, 1.2), (6.0, 2.0), (4.6, 2.6))):
    frustum(-1.5 + 0.0, h, r + 0.8, r, STONE, 14 + k * 3)
# tower: 28 m, radius 3.4 -> 2.3, five bands (white / red)
H, R0, R1 = 28.0, 3.4, 2.3
bands = 7
for k in range(bands):
    z0, z1 = 2.6 + (H - 2.6) * k / bands, 2.6 + (H - 2.6) * (k + 1) / bands
    r = lambda z: R0 + (R1 - R0) * (z - 2.6) / (H - 2.6)
    frustum(z0, z1, r(z0), r(z1), RED if k % 2 else WHITE, caps=False)
# windows up the tower (dark slots)
for k in range(4):
    z = 6.0 + k * 5.2
    rr = R0 + (R1 - R0) * (z - 2.6) / (H - 2.6)
    a = math.radians(30 + 90 * k)
    B.box(rr * math.cos(a) - 0.05, rr * math.cos(a) + 0.05, rr * math.sin(a) - 0.35, rr * math.sin(a) + 0.35, z, z + 1.2, IRON)
# door and keeper's hut
B.box(R0 - 0.1, R0 + 0.15, -0.6, 0.6, 2.6, 4.8, IRON)
B.box(-9.0, -4.5, -3.0, 3.0, 2.6, 6.0, WHITE)
B.hexa([(-9.3, -3.3, 6.0), (-4.2, -3.3, 6.0), (-4.2, 3.3, 6.0), (-9.3, 3.3, 6.0)],
       [(-9.3, -3.3, 6.2), (-4.2, -3.3, 6.2), (-4.2, 3.3, 6.2), (-9.3, 3.3, 6.2)], RED)
B.box(-4.55, -4.45, -0.6, 0.6, 2.6, 4.8, IRON)
# gallery: a platform with an iron railing
frustum(H, H + 0.35, R1 + 1.3, R1 + 1.3, IRON, 36)
for s in range(36):
    a = 2 * math.pi * s / 36
    B.cyl((R1 + 1.2) * math.cos(a), (R1 + 1.2) * math.sin(a), H + 0.35, H + 1.4, 0.035, IRON, 6)
frustum(H + 1.35, H + 1.45, R1 + 1.25, R1 + 1.25, IRON, 36)
# lantern room: iron frame, glass, dome, vane
frustum(H + 0.35, H + 1.2, 1.9, 1.9, IRON, 16)
frustum(H + 1.2, H + 3.6, 1.75, 1.75, GLASS, 16)
for s in range(8):
    a = 2 * math.pi * s / 8
    B.cyl(1.78 * math.cos(a), 1.78 * math.sin(a), H + 1.2, H + 3.6, 0.06, IRON, 6)
frustum(H + 3.6, H + 4.4, 2.0, 1.2, ROOF, 24)
frustum(H + 4.4, H + 5.0, 1.2, 0.25, ROOF, 24)
B.cyl(0, 0, H + 5.0, H + 6.2, 0.05, IRON, 6)
B.box(0.0, 0.7, -0.02, 0.02, H + 5.8, H + 6.1, IRON)
o = B.finish()
export(o, OUT)
print("LIGHTHOUSE OK", OUT, "lamp height", H + 2.4)
