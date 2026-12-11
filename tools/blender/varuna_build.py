"""blender -b -P varuna_build.py -- <out_dir>
Varuna Tower's sky lounge (Act 2, mission 13 Gala Rehearsal): a glass pavilion on the roof of the 210 m tower in Sky
Quarter, the party floor of Varuna Infra's launch rehearsal, with the server room on its roof. Metres; origin at the
lounge's floor centre; +X along the tower's long side.
  SM_Varuna_Lounge  34 x 20 m glass hall (floor z 0, ceiling 4.8, roof slab to 5.4): carpet, a long bar at -X, a
                    podium and LED wall at +X (VA_Screen: the "LUMEN 2030" launch slide), eight round tables with
                    chairs, chandelier rings, plants; the service-lift door in the -Y wall at -X (the lift core
                    outside it), an outside stair on the +Y side up to the roof, a parapet round the roof.
  SM_Varuna_Server  the server room on the lounge roof at +X: 10 x 7 m, door facing -X, two rows of racks with
                    status lights, a desk with a terminal; origin = the lounge's (sits at z 5.4).
Collision: complex (walk in, climb the stair)."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/varuna")
os.makedirs(OUT, exist_ok=True)
reset()
GLASS = mat("VA_Glass", (0.12, 0.16, 0.18), 0.05, 0.3)
FRAME = mat("VA_Frame", (0.08, 0.08, 0.09), 0.4, 0.8)
STONE = mat("VA_Stone", (0.82, 0.80, 0.76), 0.25)
CARPET = mat("VA_Carpet", (0.35, 0.06, 0.08), 0.9)
GOLD = mat("VA_Gold", (0.85, 0.66, 0.30), 0.25, 1.0)
CLOTH = mat("VA_Cloth", (0.92, 0.92, 0.90), 0.8)
WOOD = mat("VA_Wood", (0.28, 0.16, 0.08), 0.5)
DARK = mat("VA_Dark", (0.04, 0.04, 0.05), 0.5, 0.4)
LIGHT = mat("VA_Light", (1.0, 0.92, 0.75), 0.2)
SCREEN = mat("VA_Screen", (1, 1, 1), 0.3)
LEAF = mat("VA_Leaf", (0.08, 0.30, 0.10), 0.8)
LED = mat("VA_LED", (0.1, 0.9, 0.4), 0.2)
CONC = mat("VA_Concrete", (0.55, 0.55, 0.53), 0.9)
LX, LY, H, R = 17.0, 10.0, 4.8, 5.4


def lounge():
    b = Builder("SM_Varuna_Lounge")
    b.box(-LX, LX, -LY, LY, -0.3, 0.0, STONE)
    b.box(-LX + 6, LX - 6, -LY + 2, LY - 2, 0.0, 0.02, CARPET)
    b.box(-LX, LX, -LY, LY, H, R, CONC)                                   # roof slab
    b.box(-LX + 0.2, LX - 0.2, -LY + 0.2, LY - 0.2, H - 0.06, H, STONE)   # ceiling
    # glass walls with mullions every 2.5 m; the lift door in the -Y wall at x -13 (2 m wide)
    for side in (-1, 1):
        y = side * LY
        ya, yb = (y, y + 0.05) if side < 0 else (y - 0.05, y)
        holes = [(-14.0, -12.0, 0.0, 2.6)] if side < 0 else []
        b.wall("y", ya, -LX, LX, 0.0, H, holes, GLASS, 0.05)
        x = -LX
        while x <= LX + 0.01:
            b.box(x - 0.06, x + 0.06, ya - 0.04, yb + 0.04, 0.0, H, FRAME)
            x += 2.5
    for side in (-1, 1):
        x = side * LX
        xa, xb = (x, x + 0.05) if side < 0 else (x - 0.05, x)
        b.wall("x", xa, -LY, LY, 0.0, H, [], GLASS, 0.05)
        y = -LY
        while y <= LY + 0.01:
            b.box(xa - 0.04, xb + 0.04, y - 0.06, y + 0.06, 0.0, H, FRAME)
            y += 2.5
    b.box(-14.05, -11.95, -LY - 0.06, -LY + 0.06, 2.6, 2.75, FRAME)       # door head
    # lift core outside the door
    b.box(-14.6, -11.4, -LY - 3.2, -LY - 3.0, 0.0, 3.2, STONE)
    for xa in (-14.6, -11.6):
        b.box(xa, xa + 0.2, -LY - 3.2, -LY, 0.0, 3.2, STONE)
    b.box(-14.6, -11.4, -LY - 3.2, -LY, 3.2, 3.5, CONC)
    b.box(-14.4, -11.6, -LY - 3.0, -LY, -0.3, 0.0, STONE)
    b.box(-13.6, -12.4, -LY - 2.98, -LY - 2.94, 0.0, 2.4, GOLD)           # lift doors
    # bar at -X
    b.box(-LX + 1.0, -LX + 2.0, -6.0, 6.0, 0.0, 1.1, WOOD)
    b.box(-LX + 0.9, -LX + 2.1, -6.1, 6.1, 1.1, 1.16, STONE)
    b.box(-LX + 0.1, -LX + 0.5, -6.0, 6.0, 0.0, 2.6, DARK)                # back shelves
    for k in range(-5, 6):
        b.cyl(-LX + 0.3, k * 1.0, 1.2, 1.55, 0.05, GOLD, seg=8)           # bottles
    # podium and LED wall at +X
    b.box(LX - 5.0, LX - 0.3, -4.0, 4.0, 0.0, 0.45, WOOD)
    b.box(LX - 5.4, LX - 5.0, -4.0, 4.0, 0.0, 0.15, WOOD)                  # step
    b.box(LX - 3.4, LX - 2.8, -0.4, 0.4, 0.45, 1.6, GOLD)                  # lectern
    b.box(LX - 0.3, LX - 0.15, -4.5, 4.5, 0.6, 4.2, DARK)
    b.picture((LX - 0.32, -4.2, 0.8), (0, 1, 0), (0, 0, 1), 8.4, 3.2, SCREEN)   # faces -X (viewer looks +X)
    # round tables with chairs
    for tx in (-8.0, -2.5, 3.0):
        for ty in (-5.0, 0.0, 5.0):
            if tx == 3.0 and ty == 0.0:
                continue
            b.cyl(tx, ty, 0.0, 0.74, 0.06, FRAME, seg=8)
            b.cyl(tx, ty, 0.72, 0.76, 0.85, CLOTH, seg=20)
            b.cyl(tx, ty, 0.40, 0.72, 0.87, CLOTH, seg=20)
            for k in range(6):
                a = k * math.pi / 3
                cx, cy = tx + 1.25 * math.cos(a), ty + 1.25 * math.sin(a)
                b.box(cx - 0.22, cx + 0.22, cy - 0.22, cy + 0.22, 0.42, 0.47, GOLD)
                b.box(cx - 0.2, cx + 0.2, cy - 0.2, cy + 0.2, 0.0, 0.42, DARK)
            b.cyl(tx, ty, 0.76, 1.1, 0.04, GOLD, seg=6)                     # centrepiece
            b.cyl(tx, ty, 1.1, 1.25, 0.16, LEAF, seg=8)
    # chandelier rings and downlights
    for cx in (-8.0, -2.5, 3.0, 8.5):
        b.cyl(cx, 0.0, H - 1.0, H - 0.9, 1.6, GOLD, seg=24)
        b.cyl(cx, 0.0, H - 1.06, H - 1.0, 1.3, LIGHT, seg=24)
        b.cyl(cx, 0.0, H - 0.9, H - 0.06, 0.02, GOLD, seg=6)
    for cx in range(-14, 16, 4):
        for cy in (-7.5, 7.5):
            b.box(cx - 0.2, cx + 0.2, cy - 0.2, cy + 0.2, H - 0.08, H - 0.06, LIGHT)
    # plants in the corners
    for px, py in ((-LX + 1, LY - 1), (LX - 1, LY - 1), (LX - 1, -LY + 1), (-LX + 4, -LY + 1)):
        b.cyl(px, py, 0.0, 0.7, 0.4, DARK, seg=12)
        b.cyl(px, py, 0.7, 2.2, 0.55, LEAF, seg=10)
    # outside stair on the +Y side, rising toward +X from the tower roof (z 0) to the lounge roof (z 5.4)
    rise, run, n = 0.3, 0.32, 18
    x0 = 2.0
    for k in range(n):
        b.box(x0 + k * run, x0 + (k + 1) * run, LY + 0.1, LY + 1.4, 0.0, (k + 1) * rise, CONC)
    b.box(x0 + n * run, x0 + n * run + 1.6, LY + 0.1, LY + 1.4, R - 0.3, R, CONC)   # landing
    b.box(x0, x0 + n * run + 1.6, LY + 1.35, LY + 1.45, 0.0, R + 1.0, FRAME)        # stair rail
    # roof parapet, open at the stair landing
    for xa, xb, ya, yb in ((-LX, LX, -LY, -LY + 0.2), (-LX, x0 + n * run, LY - 0.2, LY),
                           (x0 + n * run + 1.6, LX, LY - 0.2, LY), (-LX, -LX + 0.2, -LY, LY), (LX - 0.2, LX, -LY, LY)):
        b.box(xa, xb, ya, yb, R, R + 1.0, CONC)
    return b.finish()


def server():
    b = Builder("SM_Varuna_Server")
    x0, x1, y0, y1, z0, h = LX - 11.0, LX - 1.0, -3.5, 3.5, R, 3.0
    b.box(x0, x1, y0, y1, z0, z0 + 0.05, DARK)
    b.wall("x", x0, y0, y1, z0, z0 + h, [(-0.6, 0.6, 0.0, 2.2)], CONC, 0.2)
    b.wall("x", x1 - 0.2, y0, y1, z0, z0 + h, [], CONC, 0.2)
    for ya in (y0, y1 - 0.2):
        b.wall("y", ya, x0, x1, z0, z0 + h, [], CONC, 0.2)
    b.box(x0, x1, y0, y1, z0 + h, z0 + h + 0.25, CONC)
    b.box(x0 + 0.05, x0 + 0.15, -0.6, 0.6, z0, z0 + 2.2, FRAME)            # the steel door, ajar
    for ry in (-2.2, 2.2):
        for k in range(6):
            rx = x0 + 2.0 + k * 1.1
            b.box(rx, rx + 0.9, ry - 0.5, ry + 0.5, z0, z0 + 2.1, DARK)
            for lz in range(8):
                b.box(rx + 0.1, rx + 0.16, ry - 0.52 if ry > 0 else ry + 0.5, ry - 0.5 if ry > 0 else ry + 0.52,
                      z0 + 0.3 + lz * 0.22, z0 + 0.34 + lz * 0.22, LED)
    b.box(x1 - 1.4, x1 - 0.4, -1.2, 1.2, z0, z0 + 0.75, WOOD)                # desk
    b.box(x1 - 1.0, x1 - 0.95, -0.4, 0.4, z0 + 0.8, z0 + 1.3, LED)           # the terminal's screen
    b.box(x0 + 1, x1 - 1, -0.15, 0.15, z0 + h - 0.08, z0 + h, LIGHT)
    return b.finish()


objs = [lounge(), server()]
for o in objs:
    export(o, OUT)
print("VARUNA OK", [len(o.data.polygons) for o in objs])
