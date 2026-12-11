"""blender -b -P truck_build.py -- <out_dir>
The Bandar Syndicate's goods truck (Mission 9, Borrowed Wheels): an Indian light truck in the Tata-407 mould. Cab-over
cab painted blue with the "Bandar Transport" band, a steel-sided cargo bed under a green tarpaulin on hoops, the painted
"HORN OK PLEASE" tailgate, chrome bumper, mud flaps, fuel tank, mirrors on arms.
Built on BP_Taxi's wheel layout so it reuses the taxi's skeleton, physics and Chaos setup: wheels at x +-1.423 m,
y +-0.875 m, centre 0.393 m up (radius 0.393). Metres, origin on the ground between the axles, +X forward.
Writes SM_Truck_Body.fbx (everything but the wheels) and SM_Truck_Wheel.fbx (one wheel, centred on its axle, axle
along Y, the outer face toward -Y is mirrored per side in Unreal by scale)."""
import bpy, bmesh, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/truck")
os.makedirs(OUT, exist_ok=True)
reset()
CAB = mat("TR_Cab", (0.12, 0.30, 0.62), 0.45)
BED = mat("TR_Bed", (0.75, 0.55, 0.12), 0.55)
TARP = mat("TR_Tarp", (0.10, 0.32, 0.18), 0.9)
CHROME = mat("TR_Chrome", (0.85, 0.85, 0.88), 0.15, 1.0)
BLACK = mat("TR_Black", (0.03, 0.03, 0.03), 0.6)
GLASS = mat("TR_Glass", (0.05, 0.07, 0.08), 0.05)
HEAD = mat("TR_Head", (0.95, 0.95, 0.9), 0.1)
TAIL = mat("TR_Tail", (0.6, 0.02, 0.02), 0.2)
ART = mat("TR_Art", (1, 1, 1), 0.6)          # tailgate texture
BAND = mat("TR_Band", (1, 1, 1), 0.6)        # cab name band texture
TYRE = mat("TR_Tyre", (0.025, 0.025, 0.025), 0.9)
RIM = mat("TR_Rim", (0.55, 0.12, 0.10), 0.4, 0.3)
WX, WY, WR = 1.423, 0.875, 0.393
B = Builder("SM_Truck_Body")


def ring_wall(bld, cx, cz, r0, r1, y0, y1, m, seg=24):
    """a disc/tube along Y (wheel parts): radius r0 at y0 to r1 at y1, capped, faces OUT after the Y pre-mirror"""
    i = bld.mi(m)
    bm = bld.bm
    a = [bm.verts.new((cx + r0 * math.cos(2 * math.pi * s / seg), y0, cz + r0 * math.sin(2 * math.pi * s / seg))) for s in range(seg)]
    b = [bm.verts.new((cx + r1 * math.cos(2 * math.pi * s / seg), y1, cz + r1 * math.sin(2 * math.pi * s / seg))) for s in range(seg)]
    for s in range(seg):
        f = bm.faces.new((a[s], a[(s + 1) % seg], b[(s + 1) % seg], b[s]))
        f.material_index = i
    f = bm.faces.new(a); f.material_index = i
    f = bm.faces.new(list(reversed(b))); f.material_index = i


# ---- chassis: rails, cross members, fuel tank, spare
for y in (-0.42, 0.38):
    B.box(-2.75, 2.25, y, y + 0.08, 0.50, 0.70, BLACK)
for x in (-2.5, -1.4, -0.2, 0.9, 2.0):
    B.box(x, x + 0.08, -0.42, 0.46, 0.52, 0.64, BLACK)
B.box(-0.6, 0.3, 0.55, 0.95, 0.42, 0.72, BLACK)                     # fuel tank (right side)
B.box(-2.4, -1.9, -0.35, 0.35, 0.36, 0.50, TYRE)                    # spare under the bed
# ---- cab (cab-over): x 1.28 .. 2.38
cx0, cx1, cw = 1.28, 2.38, 0.98
B.box(cx0, cx1, -cw, cw, 0.72, 1.55, CAB)                           # lower cab
B.hexa([(cx0, -cw, 1.55), (cx1, -cw, 1.55), (cx1, cw, 1.55), (cx0, cw, 1.55)],
       [(cx0, -cw + 0.03, 2.40), (cx1 - 0.18, -cw + 0.03, 2.40), (cx1 - 0.18, cw - 0.03, 2.40), (cx0, cw - 0.03, 2.40)], CAB)
B.box(cx0 - 0.02, cx1 - 0.14, -cw + 0.06, cw - 0.06, 2.40, 2.48, CAB)    # roof
# windscreen and side windows (dark glass panes just proud of the cab)
B.hexa([(cx1 + 0.005, -0.88, 1.62), (cx1 + 0.02, -0.88, 1.62), (cx1 + 0.02, 0.88, 1.62), (cx1 + 0.005, 0.88, 1.62)],
       [(cx1 - 0.15, -0.86, 2.30), (cx1 - 0.14, -0.86, 2.30), (cx1 - 0.14, 0.86, 2.30), (cx1 - 0.15, 0.86, 2.30)], GLASS)
for y in (-cw - 0.01, cw - 0.005):
    B.box(1.55, 2.10, y, y + 0.015, 1.62, 2.25, GLASS)
# name band across the front (texture), grille, headlights, bumper
B.picture((cx1 + 0.012, 0.95, 1.18), (0, -1, 0), (0, 0, 1), 1.9, 0.32, BAND)
for k in range(6):
    B.box(cx1, cx1 + 0.02, -0.5, 0.5, 0.80 + k * 0.055, 0.82 + k * 0.055, CHROME)
for y in (-0.72, 0.56):
    B.box(cx1, cx1 + 0.04, y, y + 0.16, 0.86, 1.02, HEAD)
B.box(cx1, cx1 + 0.14, -1.0, 1.0, 0.52, 0.68, CHROME)
# mirrors on arms
for y, s in ((-1.0, -1), (1.0, 1)):
    B.box(2.1, 2.14, y, y + s * 0.32, 1.95, 1.98, CHROME)
    B.box(2.05, 2.12, y + s * 0.30, y + s * 0.36, 1.70, 2.05, BLACK)
# door handles and steps
for y in (-cw - 0.02, cw):
    B.box(1.62, 1.78, y, y + 0.02, 1.42, 1.46, CHROME)
    B.box(1.5, 2.0, y - 0.06 if y < 0 else y, y if y < 0 else y + 0.06, 0.62, 0.66, BLACK)
# ---- cargo bed: x -2.95 .. 1.18, floor at 0.92, steel sides 0.85 high
bx0, bx1, bw = -2.95, 1.18, 1.0
B.box(bx0, bx1, -bw, bw, 0.84, 0.94, BLACK)
B.box(bx0, bx1, -bw, -bw + 0.04, 0.94, 1.78, BED)
B.box(bx0, bx1, bw - 0.04, bw, 0.94, 1.78, BED)
B.box(bx1 - 0.04, bx1, -bw, bw, 0.94, 1.78, BED)                   # headboard
B.box(bx0, bx0 + 0.04, -bw, bw, 0.94, 1.78, BED)                   # tailgate
B.picture((bx0 - 0.005, -0.96, 0.98), (0, 1, 0), (0, 0, 1), 1.92, 0.78, ART)   # faces -X (viewer looks +X)
for x in (bx0 + 0.6, bx0 + 1.4, bx0 + 2.2, bx0 + 3.0, bx1 - 0.25):     # side ribs
    for y in (-bw - 0.02, bw - 0.0):
        B.box(x, x + 0.06, y, y + 0.02, 0.94, 1.78, BLACK)
# tarpaulin over hoops: a ridged roof and sloped sides
for x in (bx0 + 0.1, bx0 + 1.3, bx0 + 2.5, bx1 - 0.15):
    B.box(x, x + 0.04, -bw + 0.02, bw - 0.02, 2.55, 2.60, BLACK)
B.hexa([(bx0, -bw, 1.78), (bx1, -bw, 1.78), (bx1, bw, 1.78), (bx0, bw, 1.78)],
       [(bx0, -bw + 0.1, 2.62), (bx1, -bw + 0.1, 2.62), (bx1, bw - 0.1, 2.62), (bx0, bw - 0.1, 2.62)], TARP)
B.box(bx0 - 0.02, bx0 + 0.02, -bw + 0.05, bw - 0.05, 1.78, 2.55, TARP)     # rear flap
for k in range(5):                                                   # tie ropes down the sides
    x = bx0 + 0.4 + k * 0.85
    for y in (-bw - 0.025, bw - 0.0):
        B.box(x, x + 0.02, y, y + 0.025, 1.6, 2.5, BED)
# rear lights, bumper, mud flaps, wheel arches
for y in (-0.92, 0.72):
    B.box(bx0 - 0.04, bx0, y, y + 0.2, 0.80, 0.90, TAIL)
B.box(bx0 - 0.08, bx0 + 0.05, -0.95, 0.95, 0.55, 0.68, BLACK)
for x in (WX + 0.45, -WX - 0.45):
    for y in (-0.98, 0.98):
        B.box(x, x + 0.03, y - 0.2 if y < 0 else y - 0.02, y + 0.02 if y < 0 else y + 0.2, 0.15, 0.62, BLACK)
for x in (-WX,):
    for y in (-bw, bw):
        B.box(x - 0.55, x + 0.55, y - 0.02 if y < 0 else y - 0.03, y + 0.03 if y < 0 else y + 0.02, 0.84, 0.88, BLACK)
export(B.finish(), OUT)

# ---- the wheel: tyre + red steel rim + hub, centred at its axle (origin), axle along Y, width 0.24
Wl = Builder("SM_Truck_Wheel")
ring_wall(Wl, 0, 0, WR, WR, -0.12, 0.12, TYRE, 32)
ring_wall(Wl, 0, 0, WR * 0.62, WR * 0.62, -0.125, 0.125, RIM, 24)
ring_wall(Wl, 0, 0, 0.09, 0.07, -0.16, -0.125, CHROME, 12)
ring_wall(Wl, 0, 0, 0.09, 0.07, 0.125, 0.16, CHROME, 12)
for k in range(6):                                                    # wheel nuts
    a = 2 * math.pi * k / 6
    Wl.box(0.13 * math.cos(a) - 0.012, 0.13 * math.cos(a) + 0.012, -0.135, 0.135, 0.13 * math.sin(a) - 0.012, 0.13 * math.sin(a) + 0.012, CHROME)
export(Wl.finish(), OUT)
print("TRUCK OK", OUT)
