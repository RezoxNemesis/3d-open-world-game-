"""blender -b -P metro_build.py -- <out_dir>
Lumen Metro (Act 2, mission 12 Kadam's File): the elevated line over Tower Avenue (Sky Quarter) and Rampart Road
(Old Fort). Metres, +X along the track, origin on the rail top (z 0) unless said.
  SM_Metro_Coach   a 21.5 x 3.0 m stainless coach with the teal/orange Lumen Metro band, walkable inside: floor at
                   z 1.1, longitudinal benches, grab poles and overhead rails, ceiling light strips, four closed
                   sliding doors and windows a side, open gangway ends (walk from coach to coach), bogies below.
                   Origin: bottom centre at rail level, so it sits on the rails of the deck's +Y track (y +2.2).
  SM_Metro_Deck    15 m of viaduct: a 9.6 m wide concrete U deck (rail top z 0, slab to z -1.2), parapets, two tracks
                   (centres y -2.2 / +2.2), sleepers, a cable trough. Placed end to end along the route.
  SM_Metro_Cap     the pier cap under the deck: a 7 m hammerhead from z -1.2 to -2.6.
  SM_Metro_Column  1 m of the round pier column (radius 0.75) from z 0 down to -1; scaled in Z to the ground.
  SM_Metro_Station an 80 m station: side platforms at coach-floor height either side of the tracks, a canopy on
                   columns, benches, edge lines, and two station-name boards (MS_Name, texture per station)."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/metro")
os.makedirs(OUT, exist_ok=True)
reset()
STEEL = mat("MS_Steel", (0.72, 0.73, 0.75), 0.35, 0.9)
TEAL = mat("MS_Teal", (0.02, 0.42, 0.45), 0.4, 0.2)
ORANGE = mat("MS_Orange", (0.85, 0.38, 0.05), 0.4, 0.2)
DARK = mat("MS_Dark", (0.05, 0.05, 0.06), 0.6, 0.3)
GLASS = mat("MS_Glass", (0.05, 0.07, 0.08), 0.05)
FLOOR = mat("MS_Floor", (0.25, 0.26, 0.28), 0.7)
SEAT = mat("MS_Seat", (0.62, 0.64, 0.66), 0.3, 0.9)
LIGHT = mat("MS_Light", (1.0, 0.98, 0.92), 0.2)
INNER = mat("MS_Inner", (0.86, 0.87, 0.85), 0.5)
CONC = mat("MS_Concrete", (0.6, 0.6, 0.58), 0.9)
LINE = mat("MS_Line", (0.9, 0.75, 0.1), 0.7)
NAME = mat("MS_Name", (1, 1, 1), 0.6)


def coach():
    b = Builder("SM_Metro_Coach")
    L, Wd, F, H = 21.5, 3.0, 1.1, 3.95           # length, width, floor height, roof height (above rail)
    x0, x1, y0, y1 = -L / 2, L / 2, -Wd / 2, Wd / 2
    t = 0.06
    b.box(x0, x1, y0, y1, F - 0.2, F, FLOOR)                                          # floor
    b.box(x0, x1, y0 + 0.1, y1 - 0.1, F - 0.5, F - 0.2, DARK)                         # underframe
    b.box(x0, x1, y0, y1, H - 0.08, H, STEEL)                                         # roof
    b.box(x0 + 0.3, x1 - 0.3, y0 + 0.2, y1 - 0.2, H - 0.12, H - 0.08, INNER)          # ceiling
    doors = [-7.4, -2.5, 2.5, 7.4]
    holes = []
    for dx in doors:
        holes.append((dx - 0.7, dx + 0.7, F, F + 2.0))
    wins = []
    for a, c in zip([x0 + 0.6] + [d + 0.9 for d in doors], [d - 0.9 for d in doors] + [x1 - 0.6]):
        wins.append((a, c, F + 0.95, F + 2.0))
    for side, c in ((-1, y0), (1, y1 - t)):
        b.wall("y", c, x0, x1, F, H - 0.08, holes + wins, STEEL, t)
        yy = c - 0.005 if side < 0 else c + t + 0.005
        yb = (yy - 0.01, yy) if side < 0 else (yy, yy + 0.01)
        for a, c2, z0, z1 in wins:
            b.box(a, c2, c + 0.02, c + t - 0.02, z0, z1, GLASS)
        for dx in doors:
            b.box(dx - 0.7, dx + 0.7, c + 0.02, c + t - 0.02, F, F + 2.0, DARK)          # door leaves
            b.box(dx - 0.6, dx - 0.05, c + 0.01, c + t - 0.01, F + 0.9, F + 1.9, GLASS)
            b.box(dx + 0.05, dx + 0.6, c + 0.01, c + t - 0.01, F + 0.9, F + 1.9, GLASS)
        # livery: teal band under the windows, orange pin stripe above, on the outside
        o0, o1 = (c - 0.012, c) if side < 0 else (c + t, c + t + 0.012)
        for a, c2 in zip([x0] + [d + 0.7 for d in doors], [d - 0.7 for d in doors] + [x1]):
            b.box(a, c2, o0, o1, F + 0.45, F + 0.8, TEAL)
            b.box(a, c2, o0, o1, F + 2.1, F + 2.18, ORANGE)
    # end walls with gangway openings (1.2 x 2.0)
    for c in (x0, x1 - t):
        b.wall("x", c, y0, y1, F, H - 0.08, [(-0.6, 0.6, F, F + 2.0)], STEEL, t)
    # benches along the walls between the doors, poles, overhead rails, light strips
    for a, c2 in zip([x0 + 0.5] + [d + 0.85 for d in doors], [d - 0.85 for d in doors] + [x1 - 0.5]):
        for ys in (-1, 1):
            yb = (y0 + 0.08, y0 + 0.55) if ys < 0 else (y1 - 0.55, y1 - 0.08)
            b.box(a, c2, yb[0], yb[1], F + 0.42, F + 0.48, SEAT)
            b.box(a, c2, yb[0] + 0.05, yb[1] - 0.05, F, F + 0.42, DARK)
    for dx in doors:
        for py in (-0.9, 0.9):
            b.cyl(dx, py, F, H - 0.12, 0.02, SEAT, seg=8)
    for py in (-0.7, 0.7):
        b.box(x0 + 0.4, x1 - 0.4, py - 0.015, py + 0.015, H - 0.42, H - 0.39, SEAT)
    for py in (-0.35, 0.35):
        b.box(x0 + 0.6, x1 - 0.6, py - 0.07, py + 0.07, H - 0.14, H - 0.12, LIGHT)
    # bogies
    for bx in (x0 + 3.0, x1 - 3.0):
        b.box(bx - 1.3, bx + 1.3, -1.0, 1.0, 0.35, 0.65, DARK)
        for wx in (bx - 0.9, bx + 0.9):
            for wy in (-0.72, 0.72):
                b.box(wx - 0.42, wx + 0.42, wy - 0.06, wy + 0.06, 0.0, 0.84, DARK)
    # front/back faces of the cab ends: headlight strip and a destination band
    for c, s in ((x0 - 0.01, -1), (x1, 1)):
        b.box(c, c + 0.01, -1.2, -0.6, F + 0.3, F + 0.45, LIGHT)
        b.box(c, c + 0.01, 0.6, 1.2, F + 0.3, F + 0.45, LIGHT)
        b.box(c, c + 0.01, -1.4, 1.4, H - 0.5, H - 0.25, ORANGE)
    return b.finish()


def deck():
    b = Builder("SM_Metro_Deck")
    L, Wd = 15.0, 9.6
    b.box(0, L, -Wd / 2, Wd / 2, -1.2, -0.25, CONC)
    for s in (-1, 1):
        y = s * Wd / 2
        b.box(0, L, min(y, y - s * 0.3), max(y, y - s * 0.3), -1.2, 1.1, CONC)       # parapets
    b.box(0, L, -0.4, 0.4, -0.25, 0.1, CONC)                                          # centre cable trough
    for tc in (-2.2, 2.2):
        b.box(0, L, tc - 1.4, tc + 1.4, -0.25, -0.18, mat("MS_Ballast", (0.3, 0.29, 0.27), 0.95))
        k = 0.3
        while k < L:
            b.box(k, k + 0.25, tc - 1.25, tc + 1.25, -0.18, -0.12, CONC)              # sleepers
            k += 0.6
        for r in (-0.75, 0.75):
            b.box(0, L, tc + r - 0.04, tc + r + 0.04, -0.12, 0.0, STEEL)              # rails
    return b.finish()


def cap():
    b = Builder("SM_Metro_Cap")
    b.hexa([(-1.2, -3.5, -1.9), (1.2, -3.5, -1.9), (1.2, 3.5, -1.9), (-1.2, 3.5, -1.9)],
           [(-1.2, -3.5, -1.2), (1.2, -3.5, -1.2), (1.2, 3.5, -1.2), (-1.2, 3.5, -1.2)], CONC)
    b.hexa([(-0.9, -1.2, -2.6), (0.9, -1.2, -2.6), (0.9, 1.2, -2.6), (-0.9, 1.2, -2.6)],
           [(-1.2, -3.5, -1.9), (1.2, -3.5, -1.9), (1.2, 3.5, -1.9), (-1.2, 3.5, -1.9)], CONC)
    return b.finish()


def column():
    b = Builder("SM_Metro_Column")
    b.cyl(0, 0, -1.0, 0.0, 0.75, CONC, seg=20)
    return b.finish()


def station():
    b = Builder("SM_Metro_Station")
    L = 80.0
    for s in (-1, 1):
        ya, yb = sorted((s * 3.85, s * 8.6))
        b.box(0, L, ya, yb, -1.2, 1.05, CONC)                                          # platform at floor height
        ea = s * 3.85
        b.box(0, L, min(ea, ea + s * 0.5), max(ea, ea + s * 0.5), 1.05, 1.07, LINE)    # edge line
        b.box(0, L, min(s * 8.6, s * 8.9), max(s * 8.6, s * 8.9), -1.2, 2.2, CONC)    # back wall
        k = 6.0
        while k < L:
            cy = s * 7.8
            b.box(k - 0.15, k + 0.15, cy - 0.15, cy + 0.15, 1.05, 6.0, STEEL)          # canopy columns
            if int(k) % 12 == 6:
                b.box(k + 2, k + 5, s * 7.0 - 0.25, s * 7.0 + 0.25, 1.5, 1.55, SEAT)   # benches
                b.box(k + 2.2, k + 4.8, s * 7.0 - 0.2, s * 7.0 + 0.2, 1.05, 1.5, DARK)
            k += 10.0
        # name boards facing the tracks
        if s > 0:     # on the +Y back wall, facing -Y (the viewer on the platform looks +Y)
            b.picture((36.0, s * 8.55, 2.6), (-1, 0, 0), (0, 0, 1), 6.0, 1.0, NAME)
        else:         # on the -Y back wall, facing +Y
            b.picture((30.0, s * 8.55, 2.6), (1, 0, 0), (0, 0, 1), 6.0, 1.0, NAME)
    b.box(-2, L + 2, -9.2, 9.2, 6.0, 6.3, mat("MS_Roof", (0.8, 0.82, 0.84), 0.4, 0.6))  # canopy
    for k in range(0, int(L), 10):
        b.box(k + 1, k + 9, -0.1, 0.1, 5.85, 6.0, LIGHT)
    return b.finish()


objs = [coach(), deck(), cap(), column(), station()]
for o in objs:
    export(o, OUT)
print("METRO OK", [o.name for o in objs], [len(o.data.polygons) for o in objs])
