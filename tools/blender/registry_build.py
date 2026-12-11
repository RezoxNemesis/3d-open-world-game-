"""blender -b -P registry_build.py -- <out_dir>
The Old Fort land registry (Collectorate - Land Records Office, Fort Division) for Act 1's PAPER TRAIL: a three-storey (G+2)
Bombay-colonial building of dark basalt ashlar with lime-washed trim, 30 m wide x 18 m deep, front facing +X.
Building metres, origin at the back-left outside corner, ground floor at z 0 (kw_lib pre-mirrors Y: building +Y =
world +Y).
  Front: a 3 m deep arcade on both floors (7 round arches each, a stone balustrade upstairs), steps up to the
         central arch, the bilingual board over it, a pediment with a clock above the roof parapet.
  Ground floor: entrance hall with the staircase (rises toward the back), PUBLIC COUNTER room (south: wooden counter
         with a grille, benches, a ceiling fan), RECORDS ROOM G (north: rows of shelves of red cloth bundles).
  First floor: copy section (south: racks, clerks' desks) and the TEHSILDAR'S OFFICE (north: desk, almirah, flag).
  Top floor ("third floor" to Meera): RECORDS ROOM (south + middle: the deep stacks where the eviction files are kept,
         a reading table under a green-shaded lamp) and a store of bundles (north). Two stair flights in the hall.
Writes OF_Registry_Shell.fbx (walls, floors, stairs, arcades: complex collision), OF_Registry_Props.fbx (furniture,
shelves) and registry.json (doors [x, y, z, yaw], lights [x, y, z, candela], the records-room spot, the guard posts,
the plaster tints) for tools/ue/registry_ue.py."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/registry")
os.makedirs(OUT, exist_ok=True)
reset()
L, W = 18.0, 30.0
H1, H2, HR = 5.0, 9.4, 13.8        # first-floor level, second (top) floor level, roof level
FLOORS = ((0.0, H1), (H1, H2), (H2, HR))
T = 0.45                           # outer stone walls are thick
TI = 0.2                           # partitions
XA = 15.0                          # inner front wall (the arcade is x 15.45 .. 18)
DOOR_W, DOOR_H = 1.05, 2.15

STONE = mat("OF_Basalt", (0.30, 0.28, 0.26), 0.9)
LIME = mat("OF_Lime", (0.86, 0.82, 0.72), 0.85)
INT = mat("OF_IntPlaster", (0.80, 0.78, 0.66), 0.9)
DADO = mat("OF_Dado", (0.30, 0.42, 0.36), 0.6)            # green oil-paint dado of government offices
FLOOR = mat("LH_FloorTile", (0.42, 0.16, 0.11), 0.55)
SLAB = mat("LH_Concrete", (0.46, 0.45, 0.43), 0.95)
WOOD = mat("LH_Wood", (0.32, 0.19, 0.10), 0.7)
TEAK = mat("OF_Teak", (0.25, 0.13, 0.06), 0.55)
IRON = mat("LH_Iron", (0.10, 0.11, 0.12), 0.5, 0.6)
STEEL = mat("LH_Steel", (0.55, 0.57, 0.60), 0.35, 0.9)
FILES = mat("OF_Files", (1, 1, 1), 0.85)
SIGN = mat("OF_Sign", (1, 1, 1), 0.6)
CLOCK = mat("OF_Clock", (1, 1, 1), 0.5)
LAMP = mat("LH_TubeLight", (1.0, 1.0, 0.95), 0.3)
GREEN = mat("OF_LampGreen", (0.05, 0.30, 0.12), 0.35)
BRASS = mat("LH_Brass", (0.75, 0.55, 0.20), 0.35, 1.0)
FLAGM = mat("OF_Flag", (0.95, 0.55, 0.15), 0.9)
INFO = {"size": [L, W], "doors": [], "lights": [], "tints": {"OF_Lime": (0.86, 0.82, 0.72), "OF_IntPlaster": (0.80, 0.78, 0.66),
                                                                "OF_Dado": (0.30, 0.42, 0.36)}}
S, P = Builder("OF_Registry_Shell"), Builder("OF_Registry_Props")


def arch_wall(axis, c, a0, a1, z0, z1, bays, open_w, spring, m, t, rail=None):
    """an arcade wall: `bays` equal bays between a0 and a1, each with a round arch opening open_w wide, springing at
    z0 + spring (semicircle on top). The spandrels are filled with stacked 8 cm slices following the circle.
    rail = (height, material): a balustrade across each opening (upper floor)."""
    bw = (a1 - a0) / bays
    r = open_w / 2.0
    box = (lambda u0, u1, h0, h1, mm: S.box(c, c + t, u0, u1, h0, h1, mm)) if axis == "x" else \
          (lambda u0, u1, h0, h1, mm: S.box(u0, u1, c, c + t, h0, h1, mm))
    for b in range(bays):
        u0 = a0 + b * bw
        mid = u0 + bw / 2
        o0, o1 = mid - r, mid + r
        box(u0, o0, z0, z1, m)                       # pier left
        if b == bays - 1:
            box(o1, a1, z0, z1, m)                   # last pier right
        else:
            box(o1, u0 + bw, z0, z1, m)
        zs = z0 + spring
        n = 24
        zc = lambda u: zs + math.sqrt(max(0.0, r * r - (u - mid) ** 2))
        for k in range(n):                           # spandrel wedges over the opening: sloped soffit follows the arch
            s0, s1 = o0 + open_w * k / n, o0 + open_w * (k + 1) / n
            if axis == "x":
                bot = [(c, s0, zc(s0)), (c + t, s0, zc(s0)), (c + t, s1, zc(s1)), (c, s1, zc(s1))]
                top = [(c, s0, z1), (c + t, s0, z1), (c + t, s1, z1), (c, s1, z1)]
            else:
                bot = [(s0, c, zc(s0)), (s1, c, zc(s1)), (s1, c + t, zc(s1)), (s0, c + t, zc(s0))]
                top = [(s0, c, z1), (s1, c, z1), (s1, c + t, z1), (s0, c + t, z1)]
            S.hexa(bot, top, m)
        # keystone and impost bands in lime
        box(mid - 0.18, mid + 0.18, zs + r - 0.05, zs + r + 0.35, LIME)
        if rail:
            rh, rm = rail
            box(o0, o1, z0, z0 + 0.12, rm)
            box(o0, o1, z0 + rh - 0.1, z0 + rh, rm)
            nb = int(open_w / 0.22)
            for k in range(nb):
                u = o0 + (k + 0.5) * open_w / nb
                if axis == "x":
                    S.cyl(c + t / 2, u, z0 + 0.12, z0 + rh - 0.1, 0.055, rm, 8)
                else:
                    S.cyl(u, c + t / 2, z0 + 0.12, z0 + rh - 0.1, 0.055, rm, 8)


def wall2(axis, c, a0, a1, z0, z1, holes, ext, inner, t=T):
    """outer wall: stone outside, plaster inside (a 2 cm skin) and a green dado up to 1.2 m"""
    S.wall(axis, c, a0, a1, z0, z1, holes, ext, t=t)


def skin(axis, c, a0, a1, z0, z1, holes, sign):
    """interior plaster skin 2 cm proud of a wall face (sign = +1: the room is on the + side of c)"""
    cc = c if sign > 0 else c - 0.02
    S.wall(axis, cc, a0, a1, z0 + 1.2, z1, [(h[0], h[1], max(h[2], z0 + 1.2), h[3]) for h in holes if h[3] > z0 + 1.2], INT, t=0.02)
    S.wall(axis, cc, a0, a1, z0, z0 + 1.2, [(h[0], h[1], h[2], min(h[3], z0 + 1.2)) for h in holes if h[2] < z0 + 1.2], DADO, t=0.02)


def grille(axis, c, u0, u1, z0, z1):
    n = max(3, int((u1 - u0) / 0.14))
    for k in range(1, n):
        u = u0 + (u1 - u0) * k / n
        if axis == "x":
            S.box(c - 0.012, c + 0.012, u - 0.012, u + 0.012, z0, z1, IRON)
        else:
            S.box(u - 0.012, u + 0.012, c - 0.012, c + 0.012, z0, z1, IRON)


def tall_windows(axis, c, a0, a1, z0, n, w=1.3, h=2.6, sill=1.0):
    holes = []
    for k in range(n):
        u = a0 + (a1 - a0) * (k + 0.5) / n
        holes.append((u - w / 2, u + w / 2, z0 + sill, z0 + sill + h))
    return holes


# ------------------------------------------------------------------ plinth, floors, roof
S.box(-0.3, L + 0.3, -0.3, W + 0.3, -0.7, 0.0, STONE)                        # plinth
S.box(0.0, L, 0.0, W, -0.12, 0.0, SLAB)
S.box(T, XA, T, W - T, 0.0, 0.03, FLOOR)                                    # ground-floor tiles
S.box(XA + 0.4, L, 0.0, W, 0.0, 0.03, FLOOR)                                # arcade floor
for k in range(4):                                                          # front steps (central bay), 4 x 15 cm
    S.box(L + 0.35 * k, L + 0.35 * (k + 1), 11.5 - 0.3 * k, 18.5 + 0.3 * k, -0.6, -0.15 * k, STONE)
S.box(L, L + 1.4, 11.5, 18.5, -0.6, 0.0, STONE)
# first floor slab with the stair hole of flight 1 (x 1.0 .. 9.0, y 11.2 .. 13.0); second floor slab with the hole
# of flight 2 (x 1.0 .. 9.0, y 13.2 .. 15.0); roof slab
for zf, (hx0, hx1, hy0, hy1) in ((H1, (1.5, 9.0, 11.2, 13.0)), (H2, (1.5, 9.5, 13.2, 15.0))):
    for (x0, x1, y0, y1) in ((T, L, T, hy0), (T, L, hy1, W - T), (hx1, L, hy0, hy1), (T, hx0, hy0, hy1)):
        S.box(x0, x1, y0, y1, zf - 0.3, zf, SLAB)
        S.box(x0, x1, y0, y1, zf, zf + 0.03, FLOOR)
S.box(0.0, L, 0.0, W, HR - 0.3, HR, SLAB)
S.box(0.0, L, 0.0, W, HR, HR + 0.02, SLAB)
# cornice bands in lime
for z in (H1 - 0.35, H2 - 0.35, HR - 0.35):
    S.box(-0.12, L + 0.12, -0.12, W + 0.12, z, z + 0.3, LIME)
# roof parapet: posts and rails (balustrade) all round
for axis, c, a0, a1 in (("x", L - 0.3, 0.0, W), ("x", 0.0, 0.0, W), ("y", 0.0, 0.3, L - 0.3), ("y", W - 0.3, 0.3, L - 0.3)):
    if axis == "x":
        S.box(c, c + 0.3, a0, a1, HR, HR + 0.25, STONE); S.box(c - 0.05, c + 0.35, a0, a1, HR + 0.95, HR + 1.1, LIME)
    else:
        S.box(a0, a1, c, c + 0.3, HR, HR + 0.25, STONE); S.box(a0, a1, c - 0.05, c + 0.35, HR + 0.95, HR + 1.1, LIME)
    n = int((a1 - a0) / 0.3)
    for k in range(n):
        u = a0 + (k + 0.5) * (a1 - a0) / n
        if axis == "x":
            S.cyl(c + 0.15, u, HR + 0.25, HR + 0.95, 0.07, LIME, 8)
        else:
            S.cyl(u, c + 0.15, HR + 0.25, HR + 0.95, 0.07, LIME, 8)
# pediment over the middle three bays with the clock
pw0, pw1 = W / 2 - 6.4, W / 2 + 6.4
zt = HR + 1.1
peak = zt + 3.4
S.box(L - 0.45, L, pw0, pw1, HR, zt, STONE)
zp = lambda y: zt + (peak - zt) * (1 - abs(y - W / 2) / ((pw1 - pw0) / 2))
for y0, y1 in ((pw0, W / 2), (W / 2, pw1)):                                 # the two halves of the triangle
    S.hexa([(L - 0.45, y0, zt), (L, y0, zt), (L, y1, zt), (L - 0.45, y1, zt)],
           [(L - 0.45, y0, zp(y0)), (L, y0, zp(y0)), (L, y1, zp(y1)), (L - 0.45, y1, zp(y1))], STONE)
    S.hexa([(L, y0, zp(y0) - 0.22), (L + 0.1, y0, zp(y0) - 0.22), (L + 0.1, y1, zp(y1) - 0.22), (L, y1, zp(y1) - 0.22)],
           [(L, y0, zp(y0)), (L + 0.1, y0, zp(y0)), (L + 0.1, y1, zp(y1)), (L, y1, zp(y1))], LIME)   # raking cornice
S.box(L, L + 0.08, pw0, pw1, zt - 0.1, zt + 0.1, LIME)
P.picture((L + 0.1, W / 2 - 0.9, zt + 0.35), (0, 1, 0), (0, 0, 1), 1.8, 1.8, CLOCK)
S.cyl(L + 0.06, W / 2, zt + 1.25, zt + 1.25 + 0.001, 1.0, LIME, 24)          # (thin ring behind the face)

# ------------------------------------------------------------------ outer walls (two floors)
for z0, z1 in FLOORS:
    back = tall_windows("x", 0, T, W - T, z0, 6)
    south = tall_windows("y", 0, T, XA, z0, 3)
    north = tall_windows("y", W - T, T, XA, z0, 3)
    wall2("x", 0.0, 0.0, W, z0, z1, back, STONE, INT)
    wall2("y", 0.0, T, L, z0, z1, south + [(XA + 0.6, L - 0.6, z0 + 0.0 if z0 > 0 else 0.0, z0 + 3.4)], STONE, INT)
    wall2("y", W - T, T, L, z0, z1, north + [(XA + 0.6, L - 0.6, z0, z0 + 3.4)], STONE, INT)
    skin("x", T, T, W - T, z0 + (0.03 if z0 == 0 else 0.03), z1 - 0.3, back, +1)
    skin("y", T, T, XA, z0 + 0.03, z1 - 0.3, south, +1)
    skin("y", W - T, T, XA, z0 + 0.03, z1 - 0.3, north, -1)
    for (u0, u1, h0, h1) in back:
        grille("x", T / 2, u0, u1, h0, h1)
        S.box(-0.08, 0.0, u0 - 0.15, u1 + 0.15, h1, h1 + 0.25, LIME)       # window hood
        S.box(-0.08, 0.0, u0 - 0.1, u1 + 0.1, h0 - 0.1, h0, LIME)           # sill
    for (u0, u1, h0, h1) in south:
        grille("y", T / 2, u0, u1, h0, h1)
        S.box(u0 - 0.15, u1 + 0.15, -0.08, 0.0, h1, h1 + 0.25, LIME)
    for (u0, u1, h0, h1) in north:
        grille("y", W - T / 2, u0, u1, h0, h1)
        S.box(u0 - 0.15, u1 + 0.15, W, W + 0.08, h1, h1 + 0.25, LIME)
    # front arcade (outer face at x = L - 0.6 .. L): 7 arches; balustrade upstairs
    arch_wall("x", L - 0.6, 0.0, W, z0, z1 - 0.3, 7, 2.9, 2.6 if z0 == 0 else 2.2, STONE, 0.6,
              rail=(1.0, LIME) if z0 > 0 else None)
    # inner front wall (x = XA): main door + tall windows on the ground floor, doors to the balcony arcade upstairs
    if z0 == 0:
        holes = [(13.95, 16.05, 0.0, 3.2)] + [h for h in tall_windows("x", XA, T, W - T, 0.0, 6, 1.3, 2.6, 1.0)
                                              if not (12.5 < (h[0] + h[1]) / 2 < 17.5)]
    else:
        holes = [(13.95, 16.05, z0, z0 + 2.6), (5.0, 6.05, z0, z0 + DOOR_H), (23.95, 25.0, z0, z0 + DOOR_H)] + \
                [h for h in tall_windows("x", XA, T, W - T, z0, 6, 1.3, 2.4, 1.0) if not (3 < (h[0] + h[1]) / 2 < 27) or
                 abs((h[0] + h[1]) / 2 - 10) < 1.5 or abs((h[0] + h[1]) / 2 - 20) < 1.5]
    S.wall("x", XA, T, W - T, z0 + 0.03, z1 - 0.3, holes, STONE, t=0.4)
    skin("x", XA, T, W - T, z0 + 0.03, z1 - 0.3, holes, -1)
    for (u0, u1, h0, h1) in holes:
        if h1 - h0 < 2.5 or h0 > z0 + 0.5:
            grille("x", XA + 0.2, u0, u1, h0, h1)

# main door: teak frame, fanlight over the two leaves, the board over the arcade's central arch
S.box(XA - 0.05, XA + 0.45, 13.85, 13.95, 0.0, 3.3, TEAK)
S.box(XA - 0.05, XA + 0.45, 16.05, 16.15, 0.0, 3.3, TEAK)
S.box(XA - 0.05, XA + 0.45, 13.95, 16.05, DOOR_H, DOOR_H + 0.12, TEAK)
for k in range(1, 7):
    y = 13.95 + 2.1 * k / 7
    S.box(XA + 0.18, XA + 0.24, y - 0.02, y + 0.02, DOOR_H + 0.12, 3.2, TEAK)
INFO["doors"] += [[XA + 0.3, 13.97, 0.0, 0.0], [XA + 0.3, 16.03, 0.0, 180.0]]
P.picture((L + 0.02, W / 2 - 2.6, 3.85), (0, 1, 0), (0, 0, 1), 5.2, 0.98, SIGN)

# ------------------------------------------------------------------ partitions (both floors): y = 11 and y = 19
for z0, z1 in ((0.03, H1 - 0.3), (H1 + 0.03, H2 - 0.3), (H2 + 0.03, HR - 0.3)):
    for yw in (11.0, 19.0):
        dx = 10.0 if z0 < 1 else 11.5
        holes = [(dx, dx + DOOR_W, z0, z0 + DOOR_H)]
        if yw == 11.0 and z0 > 1:
            holes = [(dx, dx + DOOR_W, z0, z0 + DOOR_H), (0.0, 9.2, z0, z0 + 3.0)]   # the stair hall opens upstairs
        S.wall("y", yw, T, XA, z0, z1, holes, INT, t=TI)
        skin("y", yw, T, XA, z0, z1, holes, -1)
        skin("y", yw + TI, T, XA, z0, z1, holes, +1)
        INFO["doors"].append([dx, yw + TI / 2, z0 - 0.03, 90.0])
        S.box(dx - 0.05, dx, yw - 0.02, yw + TI + 0.02, z0, z0 + DOOR_H + 0.05, TEAK)
        S.box(dx + DOOR_W, dx + DOOR_W + 0.05, yw - 0.02, yw + TI + 0.02, z0, z0 + DOOR_H + 0.05, TEAK)
        S.box(dx - 0.05, dx + DOOR_W + 0.05, yw - 0.02, yw + TI + 0.02, z0 + DOOR_H, z0 + DOOR_H + 0.08, TEAK)

# ------------------------------------------------------------------ staircase: hall, against y = 11.2, rising to -X
nst = 25
for k in range(nst):
    x1 = 9.0 - k * 0.30
    S.box(x1 - 0.30, x1, 11.2, 13.0, 0.0, 0.03 + (k + 1) * (H1 / nst), STONE if k % 2 else SLAB)
S.box(T, 1.5, 11.2, 13.0, 0.0, H1 - 0.3, SLAB)                                   # top landing support
for k in range(0, nst, 2):                                                   # handrail on the open side
    x = 9.0 - k * 0.30 - 0.15
    S.cyl(x, 12.95, 0.03 + (k + 1) * H1 / nst, 0.03 + (k + 1) * H1 / nst + 0.9, 0.025, IRON, 6)
S.hexa([(9.0, 12.9, 0.95), (9.0, 13.0, 0.95), (1.5, 13.0, H1 + 0.95), (1.5, 12.9, H1 + 0.95)],
       [(9.0, 12.9, 1.0), (9.0, 13.0, 1.0), (1.5, 13.0, H1 + 1.0), (1.5, 12.9, H1 + 1.0)], TEAK)
# flight 2 (first floor -> top floor): y 13.2 .. 15.0, starts at x 1.5 on the first floor and rises toward +X
nst2 = 22
rise2 = (H2 - H1) / nst2
for k in range(nst2):
    x0 = 1.5 + k * 0.364
    S.box(x0, x0 + 0.364, 13.2, 15.0, H1, H1 + 0.03 + (k + 1) * rise2, STONE if k % 2 else SLAB)
S.box(9.5, 10.0, 13.2, 15.0, H1, H2 - 0.3, SLAB)
S.box(1.6, 9.0, 13.05, 13.1, H1, H1 + 0.9, IRON)                             # rail between the flights
for k in range(0, nst2, 2):
    x = 1.5 + k * 0.364 + 0.18
    S.cyl(x, 15.0 - 0.05, H1 + 0.03 + (k + 1) * rise2, H1 + 0.03 + (k + 1) * rise2 + 0.9, 0.025, IRON, 6)
S.hexa([(1.5, 14.9, H1 + 0.95), (9.5, 14.9, H2 + 0.95), (9.5, 15.0, H2 + 0.95), (1.5, 15.0, H1 + 0.95)],
       [(1.5, 14.9, H1 + 1.0), (9.5, 14.9, H2 + 1.0), (9.5, 15.0, H2 + 1.0), (1.5, 15.0, H1 + 1.0)], TEAK)
# top floor: railing round the stair hole
S.box(1.5, 9.5, 15.0, 15.05, H2, H2 + 1.0, IRON)
S.box(1.45, 1.5, 13.2, 15.0, H2, H2 + 1.0, IRON)

# ------------------------------------------------------------------ props
def shelf_row(x0, x1, y, z0, levels=6, depth=0.45, face=+1):
    """a steel records rack along X at y (faces +Y if face = 1), levels of file bundles 0.4 m apart"""
    P.box(x0, x1, y, y + depth, z0, z0 + 0.05, STEEL)
    for k in range(levels):
        zz = z0 + 0.1 + k * 0.42
        P.box(x0, x1, y, y + depth, zz, zz + 0.025, STEEL)
        yf = y + depth - 0.005 if face > 0 else y + 0.005
        n = int(round(x1 - x0))
        for b in range(n):
            xa = x0 + (x1 - x0) * b / n
            if face > 0:
                P.picture((xa, yf, zz + 0.025), (1, 0, 0), (0, 0, 1), (x1 - x0) / n, 0.39, FILES)
            else:
                P.picture((xa + (x1 - x0) / n, yf, zz + 0.025), (-1, 0, 0), (0, 0, 1), (x1 - x0) / n, 0.39, FILES)
    for xx in (x0, x1 - 0.04):
        for yy in (y, y + depth - 0.04):
            P.box(xx, xx + 0.04, yy, yy + 0.04, z0, z0 + 0.1 + levels * 0.42, STEEL)


def fan(x, y, zc):
    P.cyl(x, y, zc - 0.6, zc, 0.02, IRON, 6)
    P.cyl(x, y, zc - 0.72, zc - 0.6, 0.12, STEEL, 12)
    for a in range(3):
        ang = math.radians(a * 120 + 15)
        P.hexa([(x, y, zc - 0.68), (x + 0.7 * math.cos(ang), y + 0.7 * math.sin(ang), zc - 0.68),
                (x + 0.7 * math.cos(ang) - 0.06 * math.sin(ang), y + 0.7 * math.sin(ang) + 0.06 * math.cos(ang), zc - 0.68),
                (x - 0.06 * math.sin(ang), y + 0.06 * math.cos(ang), zc - 0.68)],
               [(x, y, zc - 0.665), (x + 0.7 * math.cos(ang), y + 0.7 * math.sin(ang), zc - 0.665),
                (x + 0.7 * math.cos(ang) - 0.06 * math.sin(ang), y + 0.7 * math.sin(ang) + 0.06 * math.cos(ang), zc - 0.665),
                (x - 0.06 * math.sin(ang), y + 0.06 * math.cos(ang), zc - 0.665)], STEEL)


def tube(x, y, z, cd=170.0):
    P.box(x - 0.6, x + 0.6, y - 0.04, y + 0.04, z - 0.05, z, LAMP)
    INFO["lights"].append([x, y, z - 0.15, cd])


def table(x0, x1, y0, y1, z0, h=0.78, m=TEAK):
    P.box(x0, x1, y0, y1, z0 + h - 0.05, z0 + h, m)
    for xx in (x0 + 0.05, x1 - 0.1):
        for yy in (y0 + 0.05, y1 - 0.1):
            P.box(xx, xx + 0.05, yy, yy + 0.05, z0, z0 + h - 0.05, m)


def chair(x, y, z0, yaw_face_x=True):
    P.box(x - 0.22, x + 0.22, y - 0.22, y + 0.22, z0 + 0.44, z0 + 0.48, WOOD)
    for dx in (-0.2, 0.17):
        for dy in (-0.2, 0.17):
            P.box(x + dx, x + dx + 0.04, y + dy, y + dy + 0.04, z0, z0 + 0.44, WOOD)
    P.box(x - 0.24, x - 0.2, y - 0.22, y + 0.22, z0 + 0.48, z0 + 1.0, WOOD)


# ground floor - public counter room (south, y 0.45 .. 11): counter along Y at x 9, grille above, benches
P.box(8.6, 9.3, 1.0, 10.4, 0.03, 1.05, TEAK)
P.box(8.55, 9.35, 1.0, 10.4, 1.05, 1.1, TEAK)
for k in range(0, 31):
    P.box(8.92, 8.96, 1.0 + k * 0.31, 1.03 + k * 0.31, 1.1, 2.3, IRON)
P.box(8.9, 8.98, 1.0, 10.4, 2.28, 2.34, IRON)
for k, y in enumerate((2.0, 4.0, 6.0, 8.0)):
    P.box(8.94, 8.96, y, y + 0.5, 1.1, 1.45, LAMP)                          # gaps (windows) in the grille
for y0 in (1.6, 4.8, 8.0):
    P.box(11.0, 11.45, y0, y0 + 2.2, 0.03 + 0.42, 0.03 + 0.47, WOOD)        # benches
    for yy in (y0 + 0.1, y0 + 2.0):
        P.box(11.05, 11.4, yy, yy + 0.1, 0.03, 0.45, WOOD)
for y in (2.5, 6.0, 9.5):
    table(5.2, 7.0, y - 0.6, y + 0.6, 0.03)
    chair(7.4, y, 0.03)
    for k in range(6):                                                      # file stacks on the clerks' desks
        P.box(5.3 + 0.25 * k, 5.6 + 0.25 * k, y - 0.4, y - 0.05, 0.81, 0.81 + 0.06 * (1 + k % 3), FILES)
for y in (3.5, 8.0):
    fan(7.5, y, H1 - 0.3)
    tube(12.0, y, H1 - 0.35)
for k in range(3):
    shelf_row(1.0 + 4.3 * k, 4.6 + 4.3 * k, T + 0.05, 0.03)                  # racks along the south wall
# ground floor - hall (y 11.2 .. 19): a notice board, a bench, the stair
P.box(XA - 0.04, XA, 17.0, 18.6, 1.2, 2.2, WOOD)
for k in range(5):
    P.box(XA - 0.06, XA - 0.04, 17.1 + 0.3 * k, 17.35 + 0.3 * k, 1.35 + 0.12 * (k % 3), 1.75 + 0.1 * (k % 2), LIME)
P.box(10.5, 13.5, 18.4, 18.85, 0.45, 0.5, WOOD)
tube(12.0, 15.0, H1 - 0.35)
tube(5.0, 16.0, H1 - 0.35)
# ground floor - records room G (north, y 19.2 .. 29.55): 4 double racks
for k in range(4):
    y = 20.4 + k * 2.2
    shelf_row(1.0, 13.0, y, 0.03, face=-1)
    shelf_row(1.0, 13.0, y + 0.45, 0.03, face=+1)
tube(7.0, 21.5, H1 - 0.35)
tube(7.0, 25.9, H1 - 0.35)
# top floor - the records room (y 0.45 .. 19, minus the stair): deep stacks + the reading table
for k in range(4):
    y = 1.3 + k * 2.2
    shelf_row(1.0, 12.5, y, H2 + 0.03, face=-1)
    shelf_row(1.0, 12.5, y + 0.45, H2 + 0.03, face=+1)
for k in range(1):
    y = 16.6 + k * 2.2
    shelf_row(1.0, 12.5, y, H2 + 0.03, face=-1)
    shelf_row(1.0, 12.5, y + 0.45, H2 + 0.03, face=+1)
table(13.0, 14.6, 6.0, 8.4, H2 + 0.03)
chair(13.8, 5.6, H2 + 0.03)
P.cyl(13.8, 7.2, H2 + 0.81, H2 + 1.2, 0.015, BRASS, 6)
P.hexa([(13.6, 7.0, H2 + 1.15), (14.0, 7.0, H2 + 1.15), (14.0, 7.4, H2 + 1.15), (13.6, 7.4, H2 + 1.15)],
       [(13.72, 7.12, H2 + 1.3), (13.88, 7.12, H2 + 1.3), (13.88, 7.28, H2 + 1.3), (13.72, 7.28, H2 + 1.3)], GREEN)
INFO["lights"].append([13.8, 7.2, H2 + 1.05, 60.0])
P.box(13.3, 14.3, 6.6, 7.4, H2 + 0.81, H2 + 0.86, FILES)                     # Sood's survey file, open
for x in (4.0, 10.0):
    for y in (4.0, 15.5):
        tube(x, y, HR - 0.35, 140.0)
# first floor - copy section (south): racks along the wall, clerks' desks
for k in range(2):
    shelf_row(1.0 + 5.5 * k, 6.0 + 5.5 * k, T + 0.05, H1 + 0.03)
for y in (3.0, 7.5):
    table(6.0, 7.8, y - 0.6, y + 0.6, H1 + 0.03)
    chair(8.2, y, H1 + 0.03)
    fan(8.5, y, H2 - 0.3)
    tube(11.0, y, H2 - 0.35)
tube(12.0, 16.5, H2 - 0.35)
# top floor - north store of bundles
for k in range(4):
    y = 20.4 + k * 2.2
    shelf_row(1.0, 13.0, y, H2 + 0.03, face=-1)
    shelf_row(1.0, 13.0, y + 0.45, H2 + 0.03, face=+1)
tube(7.0, 23.5, HR - 0.35)
tube(12.0, 16.5, HR - 0.35)
# first floor - tehsildar's office (north)
table(9.0, 11.0, 22.0, 25.5, H1 + 0.03)
chair(8.5, 23.7, H1 + 0.03)
for y in (22.6, 24.8):
    chair(11.6, y, H1 + 0.03)
P.box(1.0, 1.6, 20.0, 21.6, H1 + 0.03, H1 + 2.0, STEEL)                    # almirah
P.picture((T + 0.03, 23.2, H1 + 2.2), (0, 1, 0), (0, 0, 1), 0.7, 0.9, WOOD)
P.cyl(13.5, 28.6, H1 + 0.03, H1 + 2.4, 0.02, BRASS, 6)
P.box(13.52, 13.54, 28.6, 29.5, H1 + 1.8, H1 + 2.35, FLAGM)
fan(10.0, 23.7, H2 - 0.3)
tube(6.0, 24.5, H2 - 0.35)
# arcade lamps (both floors): one wall bracket lamp per pier
for z in (3.3, H1 + 2.9, H2 + 2.9):
    for b in range(1, 7):
        y = b * W / 7
        P.box(XA + 0.4, XA + 0.55, y - 0.08, y + 0.08, z - 0.3, z, IRON)
        P.box(XA + 0.45, XA + 0.6, y - 0.1, y + 0.1, z - 0.55, z - 0.3, LAMP)
        INFO["lights"].append([XA + 0.9, y, z - 0.5, 90.0])

# mission spots (building metres): the file on the reading table; guard posts (gate x2, hall, upstairs landing)
INFO["file_spot"] = [13.8, 7.0, H2 + 0.03]
INFO["guards"] = [[L + 1.2, 11.0, 0.0, 180.0], [L + 1.2, 19.0, 0.0, 180.0], [12.5, 15.0, 0.03, 0.0], [11.0, 17.0, H1 + 0.03, 200.0], [12.0, 12.0, H2 + 0.03, 120.0]]
INFO["entrance"] = [L + 2.5, W / 2, 0.0]

o = S.finish(); export(o, OUT)
o2 = P.finish(); export(o2, OUT)
json.dump(INFO, open(os.path.join(OUT, "registry.json"), "w"), indent=1)
print("REGISTRY OK", OUT, len(INFO["doors"]), "doors", len(INFO["lights"]), "lights")
