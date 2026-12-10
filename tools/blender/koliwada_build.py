"""blender -b -P koliwada_build.py -- <out_dir>
Koliwada buildings for the quay beside Vikas's lab-home, all fronts facing the sea (+X), building metres with the
origin at the back-left outside corner, ground floor at z 0 (kw_lib pre-mirrors Y, so building +Y = world +Y):
  KW_AaiHouse   Aai's house: one storey, 6 x 6 m, peach plaster, Mangalore-tile gable roof; front room (cot, TV,
                prayer niche, steel almirah) and a kitchen at the back (counter, gas stove, steel utensils, water drums)
  KW_Chawl      two-storey chawl, 7 x 16 m: four 4 m rooms per floor off a front gallery (columns below, parapet
                railing above), outside stair at the south end; each room a door + window and a little furniture
  KW_ShopA/B    one-room shops, 5 x 4 m, open front with a rolling shutter (SM_KW_Shutter, lifts with F), signboard;
                A = Rane Kirana Stores (shelves of goods, counter), B = Salim Fresh Fish (ice boxes, scale, slab)
Each building writes <name>_Shell.fbx, <name>_Props.fbx and is listed in koliwada.json with its doors (swing, BP_Door,
SM_LabDoor leaf), shutters, lights and material tints for tools/ue/koliwada_ue.py."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/koliwada")
os.makedirs(OUT, exist_ok=True)
reset()
T = 0.2
DOOR_W, DOOR_H = 1.05, 2.15
INFO = {"buildings": {}, "tints": {}}

# shared materials (same slot names as the lab-home, so they get the same textured instances in Unreal)
INT = mat("LH_IntPlaster", (0.80, 0.76, 0.64), 0.9)
TILE = mat("LH_FloorTile", (0.42, 0.16, 0.11), 0.55)
CON = mat("LH_Concrete", (0.46, 0.45, 0.43), 0.95)
WOOD = mat("LH_Wood", (0.32, 0.19, 0.10), 0.7)
IRON = mat("LH_Iron", (0.10, 0.11, 0.12), 0.5, 0.6)
STEEL = mat("LH_Steel", (0.55, 0.57, 0.60), 0.35, 0.9)
RED = mat("LH_RedPaint", (0.60, 0.06, 0.05), 0.5)
FAB = mat("LH_Fabric", (0.55, 0.12, 0.10), 0.95)
FAB2 = mat("LH_FabricGreen", (0.15, 0.35, 0.22), 0.95)
LIGHT = mat("LH_TubeLight", (1.0, 1.0, 0.95), 0.3)
SCREEN = mat("LH_Screen", (0.02, 0.03, 0.05), 0.2)
BRASS = mat("LH_Brass", (0.75, 0.55, 0.20), 0.35, 1.0)
TANK = mat("LH_TankBlack", (0.04, 0.04, 0.04), 0.6)
ROOF = mat("KW_RoofTile", (0.62, 0.28, 0.16), 0.8)
DRUM = mat("KW_BluePlastic", (0.08, 0.25, 0.65), 0.45)
ICE = mat("KW_IceBox", (0.85, 0.88, 0.90), 0.4)
SIGN_A = mat("KW_SignKirana", (0.9, 0.8, 0.2), 0.6)
SIGN_B = mat("KW_SignFish", (0.2, 0.5, 0.8), 0.6)


def plaster(name, rgb):
    """an exterior plaster slot with its own tint (Unreal: M_LH_Surface + T_LH_Plaster x tint)"""
    INFO["tints"][name] = rgb
    return mat(name, rgb, 0.9)


def walls(S, L, W, z0, z1, front, back, south, north, ext, inner=INT, skip_front=False):
    """four outer walls (outer plaster + inner plaster), holes per wall as (u0, u1, z0, z1)"""
    for holes, axis, cout, cin, a0, a1 in ((front, "x", L - 0.1, L - T, 0, W), (back, "x", 0.0, 0.1, 0, W),
                                             (south, "y", 0.0, 0.1, T, L - T), (north, "y", W - 0.1, W - T, T, L - T)):
        if skip_front and cout == L - 0.1:
            continue
        S.wall(axis, cout, a0, a1, z0, z1, holes, ext)
        S.wall(axis, cin, a0 + (0 if axis == "y" else T), a1 - (0 if axis == "y" else T), z0, z1, holes, inner)


WIN = []                                                   # windows of the building being built (for glass panes)


def grille(S, axis, c, u0, u1, z0, z1):
    WIN.append([c, (u0 + u1) / 2, (z0 + z1) / 2, u1 - u0, z1 - z0, "x"] if axis == "x" else [(u0 + u1) / 2, c, (z0 + z1) / 2, u1 - u0, z1 - z0, "y"])
    n = max(3, int((u1 - u0) / 0.12))
    for k in range(1, n):
        u = u0 + (u1 - u0) * k / n
        S.box(c - 0.01, c + 0.01, u - 0.01, u + 0.01, z0, z1, IRON) if axis == "x" else S.box(u - 0.01, u + 0.01, c - 0.01, c + 0.01, z0, z1, IRON)
    for z in (z0 + 0.25, z1 - 0.25):
        S.box(c - 0.012, c + 0.012, u0, u1, z - 0.015, z + 0.015, IRON) if axis == "x" else S.box(u0, u1, c - 0.012, c + 0.012, z - 0.015, z + 0.015, IRON)


def door_frame(S, xw, y0, z0=0.0):
    y1 = y0 + DOOR_W
    S.box(xw, xw + T, y0, y0 + 0.04, z0, z0 + DOOR_H, WOOD)
    S.box(xw, xw + T, y1 - 0.04, y1, z0, z0 + DOOR_H, WOOD)
    S.box(xw, xw + T, y0, y1, z0 + DOOR_H - 0.05, z0 + DOOR_H, WOOD)
    S.box(xw, xw + T, y0, y1, z0 - 0.12, z0, CON)


def gable(S, L, W, zb, rise, ov=0.5, t=0.07):
    """Mangalore-tile gable roof, ridge along Y at x = L/2, eaves overhang ov, plus the triangular gable walls"""
    zr = zb + rise
    zeave = zb - ov * rise / (L / 2)
    for xa, xb, za, zb2 in ((L / 2, L + ov, zr, zeave), (-ov, L / 2, zeave, zr)):
        bot = [(xa, -ov, za), (xb, -ov, zb2), (xb, W + ov, zb2), (xa, W + ov, za)]
        S.hexa(bot, [(x, y, z + t) for x, y, z in bot], ROOF, swap=True)   # tile rows run along the ridge
    S.box(L / 2 - 0.12, L / 2 + 0.12, -ov, W + ov, zr, zr + t + 0.08, ROOF)       # ridge cap
    xm = L / 2

    def zroof(x):
        return zr - abs(x - xm) * (zr - zeave) / (xm + ov)
    return zroof, xm


def gable_wall(S, x0, x1, y0, zb, zroof, xm, m):
    """end wall from x0 to x1 up to the underside of the roof (split at the ridge so both slopes are followed)"""
    for a, b in ((x0, min(xm, x1)), (max(xm, x0), x1)):
        if b - a < 0.01:
            continue
        bot = [(a, y0, zb), (b, y0, zb), (b, y0 + T, zb), (a, y0 + T, zb)]
        top = [(a, y0, zroof(a)), (b, y0, zroof(b)), (b, y0 + T, zroof(b)), (a, y0 + T, zroof(a))]
        S.hexa(bot, top, m)


def add(name, L, W, S, P, doors, shutters, lights):
    o = S.finish()
    export(o, OUT)
    o2 = P.finish()
    export(o2, OUT)
    INFO["buildings"][name] = {"size": [L, W], "doors": doors, "shutters": shutters, "lights": lights, "windows": list(WIN)}
    WIN.clear()


# ===================================================== Aai's house
def aai():
    L, W, H = 6.0, 6.0, 3.1
    EXT = plaster("KW_Ext_Aai", (0.86, 0.56, 0.46))
    TRIM = plaster("KW_Trim_Aai", (0.95, 0.92, 0.85))
    S, P = Builder("KW_AaiHouse_Shell"), Builder("KW_AaiHouse_Props")
    dy = 2.4
    front = [(dy, dy + DOOR_W, 0, DOOR_H), (0.8, 1.9, 1.0, 2.1), (4.2, 5.3, 1.0, 2.1)]
    back = [(2.5, 3.2, 1.6, 2.2)]
    south = [(1.0, 2.0, 1.0, 2.1)]
    north = [(3.6, 4.4, 1.2, 2.1)]
    walls(S, L, W, 0, H, front, back, south, north, EXT)
    for (u0, u1, z0, z1) in front[1:]:
        grille(S, "x", L - 0.1, u0, u1, z0, z1)
        S.box(L, L + 0.08, u0 - 0.05, u1 + 0.05, z0 - 0.06, z0, TRIM)
    for (u0, u1, z0, z1) in back:
        grille(S, "x", 0.1, u0, u1, z0, z1)
    for (u0, u1, z0, z1) in south:
        grille(S, "y", 0.1, u0, u1, z0, z1)
    for (u0, u1, z0, z1) in north:
        grille(S, "y", W - 0.1, u0, u1, z0, z1)
    S.box(L, L + 0.03, -0.03, dy, -0.3, 0.4, TRIM)
    S.box(L, L + 0.03, dy + DOOR_W, W + 0.03, -0.3, 0.4, TRIM)
    door_frame(S, L - T, dy)
    S.box(T, L - T, T, W - T, -0.12, 0.0, TILE)
    S.box(-0.3, L + 0.3, -0.3, W + 0.3, -0.6, -0.3, CON)
    S.box(L, L + 1.6, -0.3, W + 0.3, -0.3, -0.12, CON)                          # front otla (raised verandah)
    for y in (-0.2, W + 0.0):                                                   # verandah posts holding the eave
        S.box(L + 1.35, L + 1.5, y, y + 0.15, -0.12, H + 0.05, WOOD)
    # partition: front room / kitchen at x 2.6 with a doorway
    S.wall("x", 2.5, T, W - T, 0, H, [(3.6, 4.5, 0, 2.1)], INT, t=0.12)
    # ceiling (wooden rafters under the tiles) + gable roof
    S.box(T, L - T, T, W - T, H, H + 0.05, WOOD)
    for k in range(7):
        y = 0.4 + k * 0.88
        S.box(0, L, y, y + 0.08, H - 0.12, H, WOOD)
    zroof, xm = gable(S, L + 1.6, W, H, 1.3, ov=0.4)                           # roof also covers the verandah
    gable_wall(S, 0.0, L, 0.0, H, zroof, xm, EXT)
    gable_wall(S, 0.0, L, W - T, H, zroof, xm, EXT)
    # --- front room props (x 2.6..5.8)
    P.box(3.0, 4.9, 0.3, 1.2, 0.0, 0.42, WOOD)                                 # cot (khaat)
    P.box(3.05, 4.85, 0.35, 1.15, 0.42, 0.5, FAB)
    P.box(4.6, 4.9, 0.3, 1.2, 0.5, 0.62, FAB2)
    P.box(2.7, 3.15, 4.7, 5.7, 0.0, 0.55, WOOD)                                # TV table on the partition side
    P.box(2.75, 2.82, 4.85, 5.55, 0.6, 1.0, SCREEN)
    P.box(5.2, 5.75, 4.9, 5.75, 0.0, 1.85, STEEL)                              # steel almirah
    P.box(2.66, 2.85, 2.0, 2.6, 1.4, 1.43, WOOD)                               # prayer niche shelf
    P.cyl(2.76, 2.3, 1.43, 1.52, 0.04, BRASS, 10)                              # diya / lamp
    P.box(2.66, 2.70, 2.05, 2.55, 1.5, 1.95, SCREEN)
    P.box(4.0, 4.1, 2.9, 3.0, H - 0.08, H - 0.03, LIGHT)
    # --- kitchen props (x 0.2..2.5)
    P.box(0.22, 0.85, 1.0, 4.2, 0.0, 0.8, CON)                                 # kitchen platform
    P.box(0.22, 0.85, 1.0, 4.2, 0.8, 0.84, STEEL)
    P.box(0.35, 0.75, 1.3, 1.9, 0.84, 0.9, IRON)                               # 2-burner stove
    P.cyl(0.55, 1.45, 0.9, 1.0, 0.13, STEEL, 14)                               # pressure cooker
    P.cyl(0.55, 1.75, 0.9, 0.97, 0.15, STEEL, 14)                              # kadhai
    P.cyl(0.5, 0.55, 0.0, 0.85, 0.16, RED, 16)                                 # gas cylinder
    P.box(0.22, 0.32, 2.2, 4.0, 1.4, 1.43, STEEL)                              # utensil rack + plates
    for k in range(7):
        P.cyl(0.3, 2.35 + k * 0.24, 1.43, 1.65, 0.1, STEEL, 12)
    for k, y in enumerate((4.7, 5.25)):                                         # blue water drums
        P.cyl(0.6, y, 0.0, 0.9, 0.27, DRUM, 18)
    P.box(1.1, 1.2, 2.9, 3.0, H - 0.08, H - 0.03, LIGHT)
    add("KW_AaiHouse", L, W, S, P, [[L - T + 0.06, dy + 0.02, 0.0]], [], [[4.0, 2.95, H - 0.2, 180.0], [1.2, 2.95, H - 0.2, 140.0]])


# ===================================================== chawl
def chawl():
    L, W, H1, SL = 7.0, 16.0, 3.0, 0.2
    Z1 = H1 + SL
    H2 = 3.0
    ROOM = 4.0
    XF = 5.2                                     # room front wall x 5.2..5.4, gallery x 5.4..7.0
    EXT = plaster("KW_Ext_Chawl", (0.86, 0.80, 0.48))
    TRIM = plaster("KW_Trim_Chawl", (0.22, 0.48, 0.30))
    S, P = Builder("KW_Chawl_Shell"), Builder("KW_Chawl_Props")
    doors, lights = [], []
    top = Z1 + H2
    # back + side walls of the whole block (the front of the block is the open gallery)
    S.wall("x", 0.0, 0, W, 0, top, [(1.5 + ROOM * k, 2.5 + ROOM * k, z0, z0 + 1.0) for k in range(4) for z0 in (1.3, Z1 + 1.3)], EXT)
    S.wall("x", 0.1, T, W - T, 0, top, [(1.5 + ROOM * k, 2.5 + ROOM * k, z0, z0 + 1.0) for k in range(4) for z0 in (1.3, Z1 + 1.3)], INT)
    for k in range(4):
        for z0 in (1.3, Z1 + 1.3):
            grille(S, "x", 0.1, 1.5 + ROOM * k, 2.5 + ROOM * k, z0, z0 + 1.0)
    for yw in (0.0, W - 0.1):
        S.box(0, XF + 0.1, yw, yw + 0.1, 0, top, EXT)
        S.box(T, XF + T, yw + (0.1 if yw == 0 else -0.1), yw + (0.2 if yw == 0 else 0.0), 0, top, INT)
    for k in range(4):
        y0 = ROOM * k
        for zb in (0.0, Z1):
            dy = y0 + 0.4
            hole = [(dy, dy + DOOR_W, zb, zb + DOOR_H), (y0 + 2.2, y0 + 3.4, zb + 1.0, zb + 2.1)]
            S.wall("x", XF, y0 + (T if k == 0 else 0.06), y0 + ROOM - (T if k == 3 else 0.06), zb, zb + H1, hole, EXT, t=0.1)
            S.wall("x", XF - 0.1, y0 + (T if k == 0 else 0.06), y0 + ROOM - (T if k == 3 else 0.06), zb, zb + H1, hole, INT, t=0.1)
            grille(S, "x", XF, y0 + 2.2, y0 + 3.4, zb + 1.0, zb + 2.1)
            door_frame(S, XF - 0.1, dy, zb)
            doors.append([XF - 0.1 + 0.06, dy + 0.02, zb])
            lights.append([2.6, y0 + 2.0, zb + H1 - 0.2, 150.0])
            P.box(2.4, 2.5, y0 + 1.9, y0 + 2.1, zb + H1 - 0.08, zb + H1 - 0.03, LIGHT)
        if k < 3:                                                               # party walls
            S.box(T, XF, y0 + ROOM - 0.06, y0 + ROOM + 0.06, 0, top, INT)
    # floors, first-floor slab (rooms + gallery), roof slab
    S.box(T, L, T, W - T, -0.12, 0.0, TILE)
    S.box(-0.3, L + 0.3, -1.6, W + 0.3, -0.6, -0.3, CON)
    S.box(XF + 0.2, L + 0.3, -1.6, W + 0.3, -0.3, -0.12, CON)                   # gallery plinth
    S.box(T, L, T, W - T, H1, Z1 - 0.02, CON)
    S.box(T, XF, T, W - T, Z1 - 0.02, Z1, TILE)
    S.box(XF, L, T, W - T, Z1 - 0.02, Z1, CON)
    S.box(T, L, T, W - T, top, top + 0.2, CON)
    # gallery columns (ground) and the upper gallery parapet with an iron rail
    for k in range(5):
        y = min(max(ROOM * k, T), W - T - 0.25)
        S.box(L - 0.25, L, y, y + 0.25, 0, H1, EXT)
    S.box(L - 0.12, L, T, W - T, Z1, Z1 + 0.6, EXT)
    S.box(L - 0.14, L + 0.02, T, W - T, Z1 + 0.6, Z1 + 0.66, TRIM)
    for k in range(40):
        y = T + 0.2 + k * 0.39
        S.box(L - 0.07, L - 0.05, y, y + 0.02, Z1 + 0.66, Z1 + 1.05, IRON)
    S.box(L - 0.08, L - 0.04, T, W - T, Z1 + 1.03, Z1 + 1.07, IRON)
    S.box(L, L + 0.06, -0.06, W + 0.06, H1, Z1, TRIM)                            # floor band
    S.box(XF + 0.1, L, W - T, W, Z1, Z1 + 1.05, EXT)                              # north end of the upper gallery
    for yw in (0.0, W - T):
        S.box(0, L, yw, yw + T, top + 0.2, top + 1.0, EXT)
    S.box(0, T, 0, W, top + 0.2, top + 1.0, EXT)
    S.box(L - T, L, 0, W, top + 0.2, top + 1.0, EXT)
    for x, y in ((1.5, 3.0), (1.5, 9.0)):
        S.cyl(x, y, top + 0.2, top + 1.6, 0.55, TANK, 20)
    # outside stair on the south end: from the back (x 1.0) rising towards the front, landing x 5.2..7.0 at Z1
    N, RUN, Z0 = 16, 0.26, -0.3                  # starts at quay level (-0.3): a first step from 0 was 51 cm, unclimbable
    rise = (Z1 - Z0) / N
    for k in range(N):
        xa = 1.0 + k * RUN
        S.box(xa, xa + RUN, -1.2, -0.1, Z0, Z0 + (k + 1) * rise, CON)
    S.box(1.0 + N * RUN, L, -1.2, T, Z1 - 0.2, Z1, CON)                          # landing joins the gallery
    S.box(L - 0.12, L, -1.25, T, Z1, Z1 + 1.0, EXT)                               # parapet on the landing's front edge
    S.box(L - 0.14, L + 0.02, -1.25, T, Z1 + 1.0, Z1 + 1.06, TRIM)
    S.box(1.0, L, -1.25, -1.2, 0.0, Z1 + 1.0, IRON)                              # stair handrail (solid sheet)
    # room furniture: alternate layouts
    for k in range(4):
        y0 = ROOM * k
        for zb in (0.0, Z1):
            v = (k + (1 if zb else 0)) % 2
            if v == 0:
                P.box(0.3, 2.2, y0 + 0.3, y0 + 1.2, zb, zb + 0.45, WOOD)               # bed
                P.box(0.32, 2.18, y0 + 0.32, y0 + 1.18, zb + 0.45, zb + 0.6, FAB if k % 2 else FAB2)
                P.box(0.25, 0.8, y0 + 2.8, y0 + 3.8, zb, zb + 1.8, STEEL)              # almirah
            else:
                P.box(0.3, 1.0, y0 + 0.4, y0 + 1.6, zb, zb + 0.5, STEEL)               # tin trunk
                P.box(1.4, 2.4, y0 + 2.6, y0 + 3.6, zb, zb + 0.75, WOOD)               # table
                P.cyl(4.6, y0 + 3.5, zb, zb + 0.9, 0.25, DRUM, 16)                     # water drum
            P.box(0.22, 0.3, y0 + 1.6, y0 + 2.6, zb + 1.5, zb + 1.53, STEEL)           # shelf
            P.cyl(0.27, y0 + 1.9, zb + 1.53, zb + 1.7, 0.08, STEEL, 10)
    add("KW_Chawl", L, W, S, P, doors, [], lights)


# ===================================================== shops
def shop(name, sign, ext_rgb, kind):
    L, W, H = 5.0, 4.0, 3.2
    EXT = plaster("KW_Ext_" + name, ext_rgb)
    S, P = Builder("KW_" + name + "_Shell"), Builder("KW_" + name + "_Props")
    walls(S, L, W, 0, H, [], [(1.5, 2.5, 1.6, 2.2)], [], [], EXT, skip_front=True)
    grille(S, "x", 0.1, 1.5, 2.5, 1.6, 2.2)
    # front: two piers, the lintel and the shutter box; the opening is y 0.3..3.7, z 0..2.6
    for y0, y1 in ((0.0, 0.3), (W - 0.3, W)):
        S.box(L - T, L, y0, y1, 0, H, EXT)
    S.box(L - T, L, 0.3, W - 0.3, 2.6, H, EXT)
    S.box(L, L + 0.32, 0.25, W - 0.25, 2.6, 2.95, mat("KW_ShutterBox", (0.35, 0.36, 0.38), 0.5, 0.6))
    S.picture((L + 0.335, W - 0.1, 2.97), (0, -1, 0), (0, 0, 1), W - 0.2, 0.75, sign)   # signboard (viewer looks -X)
    S.box(L + 0.31, L + 0.33, 0.05, W - 0.05, 2.95, 3.76, WOOD)
    S.box(T, L, T, W - T, -0.12, 0.0, TILE)
    S.box(L - T, L + 0.6, 0.3, W - 0.3, -0.12, 0.0, CON)
    S.box(-0.3, L + 0.9, -0.3, W + 0.3, -0.6, -0.3, CON)
    S.box(L, L + 0.9, -0.3, W + 0.3, -0.3, -0.12, CON)
    S.box(T, L, T, W - T, H, H + 0.2, CON)
    for (a0, a1, b0, b1) in ((0, L, 0, 0.15), (0, L, W - 0.15, W), (0, 0.15, 0, W)):
        S.box(a0, a1, b0, b1, H + 0.2, H + 0.8, EXT)
    P.box(2.4, 2.5, 1.9, 2.1, H - 0.08, H - 0.03, LIGHT)
    if kind == "kirana":
        P.box(3.6, 4.2, 0.4, W - 0.4, 0.0, 0.95, WOOD)                          # counter across the shop
        P.box(3.55, 4.25, 0.35, W - 0.35, 0.95, 0.99, STEEL)
        for k, c in enumerate((RED, DRUM, BRASS, FAB2)):                        # glass jars of sweets on the counter
            P.cyl(3.9, 0.8 + k * 0.7, 0.99, 1.25, 0.09, c, 12)
        for side in ((T, 0.6), (W - 0.6, W - T)):                               # shelves on both side walls
            for z in (0.4, 0.9, 1.4, 1.9, 2.4):
                P.box(0.6, 3.3, side[0], side[1], z, z + 0.03, WOOD)
                for j in range(8):
                    x = 0.7 + j * 0.33
                    P.box(x, x + 0.24, side[0] + 0.05, side[1] - 0.05, z + 0.03, z + 0.25 + 0.08 * (j % 3), (RED, DRUM, FAB2, BRASS)[(j + int(z * 10)) % 4])
        P.box(T, 0.6, 0.6, W - 0.6, 0.0, 2.4, WOOD)                             # back rack
        for z in (0.5, 1.1, 1.7):
            for j in range(6):
                y = 0.7 + j * 0.45
                P.cyl(0.4, y, z, z + 0.4, 0.13, (DRUM, RED, STEEL)[j % 3], 12)  # sacks / tins of rice and oil
    else:
        P.box(2.6, 4.3, 0.5, W - 0.5, 0.0, 0.85, CON)                           # fish slab
        P.box(2.55, 4.35, 0.45, W - 0.45, 0.85, 0.9, STEEL)
        for k in range(3):                                                      # ice boxes
            P.box(0.4 + k * 0.75, 1.05 + k * 0.75, 0.3, 1.1, 0.0, 0.6, ICE)
        P.box(3.0, 3.4, 1.6, 2.0, 0.9, 1.05, STEEL)                             # weighing scale
        P.cyl(3.2, 1.8, 1.05, 1.08, 0.18, STEEL, 16)
        for j in range(9):                                                      # fish (pomfret / surmai) on the slab
            P.box(2.8 + (j % 3) * 0.45, 3.15 + (j % 3) * 0.45, 0.7 + (j // 3) * 0.9, 1.0 + (j // 3) * 0.9, 0.9, 0.95, ICE)
        P.cyl(1.0, W - 0.7, 0.0, 0.9, 0.27, DRUM, 16)
    add("KW_" + name, L, W, S, P, [], [[L + 0.02, 0.32, 2.6, W - 0.64]], [[2.4, 2.0, H - 0.2, 160.0]])


# ===================================================== quay dressing (origin = quay corner 121150, 33600; top at z -0.3)
def quay_props():
    NETM = mat("LH_Net", (0.18, 0.42, 0.30), 0.95)
    BAMBOO = mat("KW_Bamboo", (0.62, 0.52, 0.30), 0.7)
    PLAS = mat("KW_RedPlastic", (0.70, 0.08, 0.06), 0.45)
    S, P = Builder("KW_QuayProps_Shell"), Builder("KW_QuayProps_Props")
    Q = -0.3
    XE = 14.5                                                                  # sea edge of the quay
    S.box(XE - 0.25, XE, 0.0, 61.0, Q, Q + 0.18, CON)                            # edge kerb
    for k in range(13):                                                         # mooring bollards every 5 m
        y = 1.0 + k * 5.0
        S.cyl(XE - 0.45, y, Q, Q + 0.55, 0.16, IRON, 14)
        S.cyl(XE - 0.45, y, Q + 0.55, Q + 0.62, 0.22, IRON, 14)
    # handcart (thela) by the shops
    cx, cy = 7.6, 9.4
    S.box(cx - 0.6, cx + 0.6, cy - 1.0, cy + 1.0, Q + 0.55, Q + 0.62, WOOD)
    for dy in (-0.9, 0.9):
        S.cyl(cx, cy + dy, Q + 0.05, Q + 0.55, 0.03, IRON, 6)
    for dx in (-0.62, 0.62):
        S.box(cx + dx - 0.03, cx + dx + 0.03, cy - 0.35, cy + 0.35, Q, Q + 0.6, IRON)    # wheels (flat discs)
    S.box(cx - 0.05, cx + 0.05, cy + 1.0, cy + 1.7, Q + 0.55, Q + 0.6, WOOD)             # handles
    for k in range(6):
        P.cyl(cx - 0.3 + (k % 3) * 0.3, cy - 0.5 + (k // 3) * 0.6, Q + 0.62, Q + 0.8, 0.12, (RED, DRUM, BRASS)[k % 3], 12)
    # red plastic chairs outside the kirana
    for k, (x, y) in enumerate(((6.3, 13.6), (6.4, 14.6), (7.0, 15.4))):
        P.box(x - 0.22, x + 0.22, y - 0.22, y + 0.22, Q + 0.42, Q + 0.46, PLAS)
        P.box(x - 0.24, x - 0.2, y - 0.22, y + 0.22, Q + 0.46, Q + 0.88, PLAS)
        for dx in (-0.18, 0.18):
            for dy in (-0.18, 0.18):
                P.box(x + dx - 0.02, x + dx + 0.02, y + dy - 0.02, y + dy + 0.02, Q, Q + 0.42, PLAS)
    # fishing nets drying over bamboo frames between Aai's house and the lab-home
    for y0 in (29.0, 31.5):
        for y in (y0, y0 + 2.0):
            S.cyl(10.0, y, Q, Q + 1.8, 0.04, BAMBOO, 8)
            S.cyl(12.0, y, Q, Q + 1.8, 0.04, BAMBOO, 8)
        S.box(9.96, 12.04, y0 - 0.02, y0 + 2.02, Q + 1.78, Q + 1.82, BAMBOO)
        P.box(10.98, 11.02, y0 + 0.05, y0 + 1.95, Q + 0.45, Q + 1.8, NETM)          # net hung over the top bar
    add("KW_QuayProps", 14.5, 61.0, S, P, [], [], [])


aai()
chawl()
quay_props()
shop("ShopA", SIGN_A, (0.20, 0.42, 0.72), "kirana")
shop("ShopB", SIGN_B, (0.92, 0.90, 0.84), "fish")

# rolling shutter (shared): pivot at the TOP left, hangs down 2.6 m; Unreal shrinks Z to roll it up into the box
Sh = Builder("SM_KW_Shutter")
SHM = mat("KW_Shutter", (0.55, 0.56, 0.58), 0.45, 0.7)
Sh.box(-0.03, 0.03, 0.0, 3.36, -2.6, 0.0, SHM)
Sh.box(-0.05, 0.05, 1.55, 1.81, -2.6, -2.5, IRON)                               # bottom handle / lock
export(Sh.finish(), OUT)
# glass pane (1 x 1 m, 1 cm, centred; Unreal scales Y = width, Z = height) and a shard (thin triangle, ~12 cm)
G = Builder("SM_KW_Glass")
GM = mat("KW_Glass", (0.6, 0.75, 0.8), 0.05)
G.box(-0.005, 0.005, -0.5, 0.5, -0.5, 0.5, GM)
export(G.finish(), OUT)
Sd = Builder("SM_KW_Shard")
Sd.hexa([(-0.004, 0.0, 0.0), (0.004, 0.0, 0.0), (0.004, 0.1, 0.02), (-0.004, 0.1, 0.02)],
        [(-0.004, 0.0, 0.0), (0.004, 0.0, 0.0), (0.004, 0.04, 0.12), (-0.004, 0.04, 0.12)], GM)
export(Sd.finish(), OUT)
json.dump(INFO, open(os.path.join(OUT, "koliwada.json"), "w"), indent=1)
print("KOLIWADA OK", OUT, list(INFO["buildings"]))
