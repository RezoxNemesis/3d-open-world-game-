"""blender -b -P port_build.py -- <out_dir>
Bandar Port kit for Act 2 (missions 10 Container 47 and 11 Crane Ghosts). Metres, +X along the part's length.
  SM_Port_Container  a 40 ft ISO box container (12.19 x 2.44 x 2.59 m): corrugated side and roof panels, corner posts
                     and castings, rails, double doors with four locking bars at +X (the door end); origin at the
                     bottom centre. One slot PC_Paint (tinted per stack row in Unreal), PC_Steel for the bars, PC_Door
                     for the door end's stencil texture (the BANDAR LINES mark and the row/number plate).
  SM_Port_Crane      a ship-to-shore gantry crane, ~62 m to the apex: four legs on rail bogies (gauge 30 m along X,
                     the quay side at x 0, the sea at +X), sill and portal beams, the machinery house, an A-frame
                     with forestays to the boom that reaches 55 m out over the water, a trolley and spreader on
                     cables. PC_Crane red/white paint, PC_Steel, PC_Glass for the cab, PC_Lamp warning lights.
  SM_Port_Mast       a 30 m floodlight mast with a ring of six lamp heads (PC_Lamp emissive faces), origin at the base.
  SM_Port_Pier       the container terminal: a 170 x 700 m concrete deck (top at z 0, 16 m deep into the sea) along
                     +Y, crane rails at x 140 and 170 (the sea edge), a kerb, rubber fenders and bollards on the sea
                     edge, yellow lane lines between the stack blocks (port_ue.BLOCKS). PC_Concrete, PC_Steel, PC_Line.
Every part faces outward after kw_lib's Y pre-mirror (beams wound like Builder.box)."""
import bpy, math, os, sys
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/port")
os.makedirs(OUT, exist_ok=True)
reset()
PAINT = mat("PC_Paint", (0.6, 0.15, 0.1), 0.6, 0.3)
STEEL = mat("PC_Steel", (0.25, 0.25, 0.26), 0.5, 0.8)
DOOR = mat("PC_Door", (1, 1, 1), 0.6, 0.3)
CRANE = mat("PC_Crane", (0.75, 0.12, 0.08), 0.5, 0.3)
WHITE = mat("PC_White", (0.85, 0.85, 0.82), 0.5, 0.2)
GLASS = mat("PC_Glass", (0.05, 0.07, 0.08), 0.05)
LAMP = mat("PC_Lamp", (1.0, 0.92, 0.75), 0.2)
NUM = mat("PC_Num", (1, 1, 1), 0.6)          # the crane's painted number (texture per crane in Unreal)
CONC = mat("PC_Concrete", (0.6, 0.6, 0.58), 0.9)
LINE = mat("PC_Line", (0.85, 0.65, 0.1), 0.7)
PW, PL = 170.0, 700.0               # pier width (x, to the sea) and length (y)
BX = [22.0, 50.0, 78.0, 106.0]      # stack block x starts (6 containers across at 2.6 m)
BY = [40.0 + 90.0 * k for k in range(7)]   # stack block y starts (6 containers along at 12.6 m)


def beam(b, p0, p1, w, m, h=None):
    """a square (w x h) member from p0 to p1, faces wound inward pre-mirror like Builder.box"""
    h = h or w
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    s = d.cross(up).normalized()
    u = s.cross(d).normalized()
    i = b.mi(m)
    c = []
    for p in (p0, p1):
        for a, bb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            c.append(b.bm.verts.new(p + s * (a * w / 2) + u * (bb * h / 2)))
    cen = (p0 + p1) / 2
    quads = [(0, 1, 2, 3), (4, 5, 6, 7)] + [(k, (k + 1) % 4, (k + 1) % 4 + 4, k + 4) for k in range(4)]
    for q in quads:
        vs = [c[k] for k in q]
        f = b.bm.faces.new(vs)
        f.normal_update()
        fc = sum((v.co for v in vs), Vector()) / 4
        if f.normal.dot(fc - cen) > 0:          # pointing out pre-mirror -> flip to in
            f.normal_flip()
        f.material_index = i
        for lo in f.loops:
            p = lo.vert.co
            lo[b.uv].uv = ((p - p0).dot(d), (p - p0).dot(s) + (p - p0).dot(u))


# ---------------------------------------------------------------------------------------------- container
def container():
    b = Builder("SM_Port_Container")
    L, W, H = 12.19, 2.44, 2.59
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    t = 0.04
    # body shell slightly inset so ribs stand proud
    b.box(x0 + 0.15, x1 - 0.12, y0 + 0.03, y1 - 0.03, 0.12, H - 0.1, PAINT)
    # side corrugation: trapezoid ribs every 0.278 m, both sides
    x = x0 + 0.3
    while x < x1 - 0.3:
        for ys, ye in ((y0, y0 + 0.03), (y1 - 0.03, y1)):
            b.box(x, x + 0.13, ys, ye, 0.14, H - 0.12, PAINT)
        x += 0.278
    # roof ribs
    x = x0 + 0.3
    while x < x1 - 0.3:
        b.box(x, x + 0.1, y0 + 0.05, y1 - 0.05, H - 0.1, H - 0.075, PAINT)
        x += 0.42
    # front wall corrugation (x0 end, vertical ribs along y)
    y = y0 + 0.2
    while y < y1 - 0.2:
        b.box(x0 + 0.12, x0 + 0.15, y, y + 0.12, 0.14, H - 0.12, PAINT)
        y += 0.28
    # frame: corner posts, top/bottom rails, castings
    for xa, xb in ((x0, x0 + 0.15), (x1 - 0.15, x1)):
        for ya, yb in ((y0, y0 + 0.15), (y1 - 0.15, y1)):
            b.box(xa, xb, ya, yb, 0, H, PAINT)
            for za, zb in ((0, 0.12), (H - 0.12, H)):
                b.box(xa - 0.005, xb + 0.005, ya - 0.005, yb + 0.005, za, zb, STEEL)
    for ya, yb in ((y0, y0 + 0.06), (y1 - 0.06, y1)):
        b.box(x0, x1, ya, yb, 0, 0.16, PAINT)
        b.box(x0, x1, ya, yb, H - 0.1, H, PAINT)
    b.box(x0, x1, y0, y1, 0.0, 0.05, STEEL)                    # floor underside
    b.box(x0, x0 + 0.15, y0, y1, H - 0.1, H, PAINT)
    b.box(x0, x0 + 0.15, y0, y1, 0, 0.2, PAINT)
    # door end (+X): stencilled doors, header, sill, 4 locking bars with handles
    b.box(x1 - 0.1, x1 - 0.06, y0 + 0.12, y1 - 0.12, 0.2, H - 0.12, PAINT)
    b.picture((x1 - 0.055, y1 - 0.12, 0.2), (0, -1, 0), (0, 0, 1), W - 0.24, H - 0.42, DOOR)   # faces +X (viewer looks -X)
    b.box(x1 - 0.15, x1, y0, y1, H - 0.22, H, PAINT)
    b.box(x1 - 0.15, x1, y0, y1, 0, 0.2, PAINT)
    for yb in (-0.95, -0.4, 0.4, 0.95):
        b.cyl(x1 - 0.02, yb, 0.12, H - 0.1, 0.022, STEEL, seg=8)
        b.box(x1 - 0.04, x1 + 0.04, yb - 0.02, yb + 0.12, 1.05, 1.12, STEEL)    # handle
        for zc in (0.25, H - 0.25):
            b.box(x1 - 0.05, x1 + 0.01, yb - 0.04, yb + 0.04, zc - 0.06, zc + 0.06, STEEL)   # cam keeper
    o = b.finish()
    return o


# ---------------------------------------------------------------------------------------------- crane
def crane():
    b = Builder("SM_Port_Crane")
    G, SP = 30.0, 18.0          # rail gauge (along X, quay x 0 -> sea x 30), leg spacing along Y
    hp = 42.0                   # portal beam height
    legs = [(0, -SP / 2), (0, SP / 2), (G, -SP / 2), (G, SP / 2)]
    for lx, ly in legs:
        b.box(lx - 1.6, lx + 1.6, ly - 0.8, ly + 0.8, 0, 1.4, STEEL)            # bogie
        for k in (-1.0, 1.0):
            b.cyl(lx + k, ly, 0.0, 0.7, 0.45, STEEL, seg=12)
        b.box(lx - 1.0, lx + 1.0, ly - 0.9, ly + 0.9, 1.4, 2.4, CRANE)          # equaliser
        beam(b, (lx, ly, 2.4), (lx, ly, hp), 1.6, CRANE)
    for ly in (-SP / 2, SP / 2):
        beam(b, (0, ly, 12.0), (G, ly, 12.0), 1.4, CRANE)                        # sill beams
        beam(b, (0, ly, 14.0), (G * 0.5, ly, hp - 2), 0.7, WHITE)               # diagonals
        beam(b, (G, ly, 14.0), (G * 0.5, ly, hp - 2), 0.7, WHITE)
    for lx in (0, G):
        beam(b, (lx, -SP / 2, hp - 1), (lx, SP / 2, hp - 1), 1.8, CRANE)        # portal cross beams
        beam(b, (lx, -SP / 2, 20), (lx, SP / 2, 30), 0.6, WHITE)
    # girder (back reach over the yard) and boom (out over the sea), two box girders each
    back, out = -22.0, G + 55.0
    for gy in (-3.2, 3.2):
        beam(b, (back, gy, hp + 1.0), (G + 4, gy, hp + 1.0), 1.4, CRANE, h=2.6)
        beam(b, (G + 4, gy, hp + 1.0), (out, gy, hp + 1.0), 1.2, CRANE, h=2.2)
        for lx, ly in legs:
            if (ly > 0) == (gy > 0):
                beam(b, (lx, ly, hp), (lx, gy, hp + 1.0), 1.0, CRANE)
    k = back + 2
    while k < out - 2:
        beam(b, (k, -3.2, hp), (k, 3.2, hp), 0.35, WHITE)                       # cross members under the girders
        k += 6.0
    # A-frame and stays
    apex = (G * 0.45, 0.0, hp + 20.0)
    for ly in (-SP / 2 + 1, SP / 2 - 1):
        beam(b, (2.0, ly, hp + 1.5), apex, 1.2, CRANE)
        beam(b, (G - 2.0, ly, hp + 1.5), apex, 1.2, CRANE)
    b.box(apex[0] - 1, apex[0] + 1, -1.5, 1.5, apex[2] - 1, apex[2] + 1.2, CRANE)
    for gy in (-3.2, 3.2):
        beam(b, apex, (out - 3, gy, hp + 2.2), 0.25, WHITE)                      # forestays
        beam(b, apex, (G + 20, gy, hp + 2.2), 0.25, WHITE)
        beam(b, apex, (back + 1, gy, hp + 2.4), 0.3, WHITE)                      # backstays
    # machinery house on the back reach, counterweight below it
    b.box(back + 1, back + 13, -4.5, 4.5, hp + 2.3, hp + 8.0, WHITE)
    b.box(back + 1, back + 13, -4.6, 4.6, hp + 8.0, hp + 8.4, CRANE)
    b.box(back + 2, back + 8, -3.0, 3.0, hp - 5.0, hp - 0.3, STEEL)
    for wx in range(4):
        b.box(back + 2 + wx * 2.8, back + 4 + wx * 2.8, -4.56, -4.5, hp + 5.0, hp + 6.5, GLASS)
    # the number boards on both long sides of the house (2:1 boards, read from outside)
    b.picture((back + 3.0, 4.52, hp + 2.6), (1, 0, 0), (0, 0, 1), 4.4, 2.2, NUM)       # faces +Y
    b.picture((back + 7.4, -4.52, hp + 2.6), (-1, 0, 0), (0, 0, 1), 4.4, 2.2, NUM)     # faces -Y
    # trolley with the operator's cab, cables and spreader, parked over the quay apron (x 36)
    tx = 36.0
    b.box(tx - 3, tx + 3, -4.0, 4.0, hp + 2.3, hp + 4.0, WHITE)
    b.box(tx - 1.2, tx + 1.8, 1.0, 3.6, hp - 3.8, hp - 0.2, WHITE)                # operator cab under the trolley
    b.box(tx + 1.79, tx + 1.83, 1.2, 3.4, hp - 3.4, hp - 0.8, GLASS)
    b.box(tx - 1.0, tx + 1.6, 1.2, 3.4, hp - 3.83, hp - 3.79, GLASS)              # floor window
    sz = 16.0
    for cx in (tx - 2.0, tx + 2.0):
        for cy in (-1.2, 1.2):
            b.cyl(cx, cy, sz + 1.0, hp + 2.3, 0.04, STEEL, seg=6)
    b.box(tx - 6.1, tx + 6.1, -1.25, 1.25, sz, sz + 1.0, CRANE)                  # spreader
    b.box(tx - 1.5, tx + 1.5, -1.0, 1.0, sz + 1.0, sz + 1.6, STEEL)
    # stairs/ladder spine up the land-side leg (visual; climbable volumes come in Unreal)
    for z in range(3, int(hp), 3):
        b.box(-1.9, -0.8, SP / 2 - 0.7, SP / 2 + 0.7, z - 0.08, z, STEEL)
    b.box(-1.95, -1.9, SP / 2 - 0.7, SP / 2 + 0.7, 2.4, hp, STEEL)
    # warning lamps: apex, boom tip, girder tail
    for p in (apex, (out - 1, 0, hp + 2.6), (back + 1, 0, hp + 8.6)):
        b.box(p[0] - 0.35, p[0] + 0.35, p[1] - 0.35, p[1] + 0.35, p[2] + 1.2, p[2] + 1.9, LAMP)
    # lights under the boom for the apron
    for lx in (8, 20, 40, 60):
        b.box(lx - 0.6, lx + 0.6, -0.6, 0.6, hp - 0.6, hp - 0.3, LAMP)
    return b.finish()


# ---------------------------------------------------------------------------------------------- floodlight mast
def mast():
    b = Builder("SM_Port_Mast")
    b.box(-0.8, 0.8, -0.8, 0.8, 0, 0.6, STEEL)
    segs = [(0.6, 10, 0.32), (10, 20, 0.26), (20, 29, 0.2)]
    for z0, z1, r in segs:
        b.cyl(0, 0, z0, z1, r, WHITE, seg=12)
    b.cyl(0, 0, 29, 29.3, 1.6, STEEL, seg=16)                                       # head ring
    for k in range(6):
        a = 2 * math.pi * k / 6
        cx, cy = 1.4 * math.cos(a), 1.4 * math.sin(a)
        b.box(cx - 0.45, cx + 0.45, cy - 0.45, cy + 0.45, 29.3, 30.1, STEEL)
        b.box(cx - 0.4, cx + 0.4, cy - 0.4, cy + 0.4, 29.25, 29.3, LAMP)            # downward lamp faces
    return b.finish()


def pier():
    b = Builder("SM_Port_Pier")
    b.box(0, PW, 0, PL, -16.0, 0.0, CONC)
    for rx in (PW - 30.0, PW - 0.9):                         # crane rails
        b.box(rx - 0.2, rx + 0.2, 0, PL, 0.0, 0.12, STEEL)
    b.box(PW - 0.6, PW, 0, PL, 0.0, 0.35, CONC)              # kerb on the sea edge
    y = 4.0
    while y < PL - 4:
        b.box(PW - 0.5, PW - 0.1, y - 0.25, y + 0.25, 0.35, 0.9, STEEL)   # bollard
        b.cyl(PW - 0.3, y, 0.35, 0.95, 0.28, STEEL, seg=10)
        b.box(PW, PW + 0.8, y + 6, y + 8, -3.0, 0.2, mat("PC_Fender", (0.03, 0.03, 0.03), 0.9))
        y += 25.0
    # lane lines: around every stack block, and the crane lane edge
    for x0 in BX:
        for y0 in BY:
            x1, y1 = x0 + 15.6, y0 + 75.6
            for xa, xb, ya, yb in ((x0 - 1.2, x1 + 1.2, y0 - 1.2, y0 - 1.0), (x0 - 1.2, x1 + 1.2, y1 + 1.0, y1 + 1.2),
                                   (x0 - 1.2, x0 - 1.0, y0 - 1.2, y1 + 1.2), (x1 + 1.0, x1 + 1.2, y0 - 1.2, y1 + 1.2)):
                b.box(xa, xb, ya, yb, 0.0, 0.02, LINE)
    b.box(PW - 34.0, PW - 33.8, 0, PL, 0.0, 0.02, LINE)
    return b.finish()


objs = [container(), crane(), mast(), pier()]
for o in objs:
    export(o, OUT)
print("PORT OK", [o.name for o in objs], [len(o.data.polygons) for o in objs])
