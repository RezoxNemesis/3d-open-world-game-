"""blender -b -P speedboat_build.py -- <out_dir>
The smugglers' speedboat (Act 2, mission 15 Sea Route): a 6.6 m open centre-console boat with a deep-V hull, a white
deck, a dark console with a tinted windscreen, a red stripe, rails, and a twin outboard on the transom. Metres, +X to
the bow, origin at the waterline amidships (the hull sits 0.45 m deep). One mesh: SM_Speedboat."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/speedboat")
os.makedirs(OUT, exist_ok=True)
reset()
HULL = mat("SB_Hull", (0.85, 0.86, 0.88), 0.3, 0.1)
BOTTOM = mat("SB_Bottom", (0.10, 0.12, 0.16), 0.5)
STRIPE = mat("SB_Stripe", (0.65, 0.05, 0.05), 0.4)
DECK = mat("SB_Deck", (0.75, 0.74, 0.70), 0.7)
DARK = mat("SB_Dark", (0.05, 0.05, 0.06), 0.4, 0.3)
GLASS = mat("SB_Glass", (0.08, 0.10, 0.12), 0.05)
STEEL = mat("SB_Steel", (0.80, 0.80, 0.82), 0.2, 1.0)


def build():
    b = Builder("SM_Speedboat")
    # hull: a run of sections from the transom (x -3.2) to the bow (x 3.4); each section: keel, chine, sheer
    secs = []
    for k in range(9):
        t = k / 8.0
        x = -3.2 + 6.6 * t
        half = 1.15 * (1.0 if t < 0.6 else math.cos((t - 0.6) / 0.4 * math.pi / 2) ** 0.7) + 0.02
        keel = -0.45 + 0.35 * max(0.0, t - 0.75) / 0.25
        sheer = 0.55 + 0.25 * t ** 2
        secs.append((x, half, keel, sheer))
    for (x0, h0, k0, s0), (x1, h1, k1, s1) in zip(secs, secs[1:]):
        for side in (-1, 1):
            # bottom (keel -> chine at 0.75 of the half width, 0.15 above the keel)
            b.hexa([(x0, 0, k0), (x1, 0, k1), (x1, side * 0.75 * h1, k1 + 0.2), (x0, side * 0.75 * h0, k0 + 0.2)][::side],
                   [(x0, 0, k0 + 0.02), (x1, 0, k1 + 0.02), (x1, side * 0.75 * h1, k1 + 0.22), (x0, side * 0.75 * h0, k0 + 0.22)][::side],
                   BOTTOM)
            # topsides (chine -> sheer), stripe band near the top
            b.hexa([(x0, side * 0.75 * h0, k0 + 0.2), (x1, side * 0.75 * h1, k1 + 0.2), (x1, side * h1, s1 - 0.25), (x0, side * h0, s0 - 0.25)][::side],
                   [(x0, side * 0.75 * h0 - side * 0.03, k0 + 0.2), (x1, side * 0.75 * h1 - side * 0.03, k1 + 0.2),
                    (x1, side * h1 - side * 0.03, s1 - 0.25), (x0, side * h0 - side * 0.03, s0 - 0.25)][::side], HULL)
            b.hexa([(x0, side * h0, s0 - 0.25), (x1, side * h1, s1 - 0.25), (x1, side * h1, s1 - 0.13), (x0, side * h0, s0 - 0.13)][::side],
                   [(x0, side * h0 - side * 0.03, s0 - 0.25), (x1, side * h1 - side * 0.03, s1 - 0.25),
                    (x1, side * h1 - side * 0.03, s1 - 0.13), (x0, side * h0 - side * 0.03, s0 - 0.13)][::side], STRIPE)
            b.hexa([(x0, side * h0, s0 - 0.13), (x1, side * h1, s1 - 0.13), (x1, side * h1, s1), (x0, side * h0, s0)][::side],
                   [(x0, side * h0 - side * 0.03, s0 - 0.13), (x1, side * h1 - side * 0.03, s1 - 0.13),
                    (x1, side * h1 - side * 0.03, s1), (x0, side * h0 - side * 0.03, s0)][::side], HULL)
    # deck, transom, console, windscreen, rails, outboards
    b.box(-3.2, 2.0, -1.05, 1.05, 0.30, 0.36, DECK)
    b.box(2.4, 3.0, -0.4, 0.4, 0.55, 0.62, DECK)
    b.box(-3.25, -3.2, -1.15, 1.15, -0.3, 0.56, HULL)
    b.box(-0.2, 0.6, -0.45, 0.45, 0.36, 1.25, DARK)
    b.hexa([(0.6, -0.45, 1.25), (0.6, 0.45, 1.25), (0.7, 0.45, 1.25), (0.7, -0.45, 1.25)],
           [(0.35, -0.42, 1.6), (0.35, 0.42, 1.6), (0.42, 0.42, 1.6), (0.42, -0.42, 1.6)], GLASS)
    b.cyl(0.1, 0.0, 1.25, 1.32, 0.17, STEEL, seg=12)                                # wheel
    b.box(-1.2, -0.6, -0.6, 0.6, 0.36, 0.85, DARK)                                  # leaning post / seat
    for side in (-1, 1):
        b.box(-2.8, 2.8, side * 1.0 - 0.02, side * 1.0 + 0.02, 0.95, 0.99, STEEL)
        for rx in (-2.6, -1.2, 0.2, 1.6, 2.7):
            b.cyl(rx, side * 1.0, 0.6, 0.97, 0.015, STEEL, seg=6)
    for oy in (-0.4, 0.4):
        b.box(-3.75, -3.25, oy - 0.2, oy + 0.2, 0.35, 1.05, DARK)                   # outboard cowl
        b.box(-3.6, -3.4, oy - 0.07, oy + 0.07, -0.55, 0.35, DARK)                  # leg
        b.box(-3.7, -3.3, oy - 0.1, oy + 0.1, -0.65, -0.5, STEEL)                   # skeg
    return b.finish()


o = build()
export(o, OUT)
print("SPEEDBOAT OK", len(o.data.polygons))
