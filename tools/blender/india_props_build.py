"""blender -b -P india_props_build.py -- <out_dir>
Indian street props for tools/city/india_props.py's placements (metres, +X = along the road / the prop's front,
pre-mirrored in Y by kw_lib so Unreal sees them as built):
  SM_IN_Pole0 / SM_IN_Pole1   9 m concrete electric pole with a cross-arm and insulators (1: + transformer)
  SM_IN_Wire                  a bundle of 4 sagging cables 1 m long on +X (Unreal scales X to the span), ends at z 1.0
  SM_IN_Handcart0..2          a thela: plank deck on four wheels, handles, a tarp canopy, piles of fruit / vegetables
  SM_IN_Chai                  a chai stall: wooden box, blue tarp roof, counter, kettle on a stove, glasses, a bench
  SM_IN_Shrine                a small whitewashed roadside shrine with a saffron flag and a lamp niche
  SM_IN_Hoarding0..5          a 8 x 4 m hoarding on two steel legs (picture faces +X), ad texture slot IN_Ad<k>
Ad pictures: tools/tex/india_ads.py."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kw_lib import Builder, export, mat, reset

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/india")
os.makedirs(OUT, exist_ok=True)
reset()
CON = mat("LH_Concrete", (0.46, 0.45, 0.43), 0.95)
WOOD = mat("LH_Wood", (0.32, 0.19, 0.10), 0.7)
IRON = mat("LH_Iron", (0.10, 0.11, 0.12), 0.5, 0.6)
STEEL = mat("LH_Steel", (0.55, 0.57, 0.60), 0.35, 0.9)
FAB = mat("LH_Fabric", (0.55, 0.12, 0.10), 0.95)
BRASS = mat("LH_Brass", (0.75, 0.55, 0.20), 0.35, 1.0)
TARP = mat("IN_TarpBlue", (0.10, 0.30, 0.70), 0.6)
CABLE = mat("IN_Cable", (0.03, 0.03, 0.03), 0.6)
WHITE = mat("IN_Whitewash", (0.92, 0.90, 0.84), 0.9)
SAFF = mat("IN_Saffron", (0.95, 0.45, 0.05), 0.6)
PROD = [mat("IN_ProduceOrange", (0.95, 0.50, 0.05), 0.5), mat("IN_ProduceYellow", (0.95, 0.80, 0.15), 0.5),
        mat("IN_ProduceRed", (0.75, 0.08, 0.06), 0.4), mat("IN_ProduceGreen", (0.25, 0.55, 0.12), 0.6)]
CERAM = mat("IN_Ceramic", (0.93, 0.93, 0.90), 0.3)


def out(B):
    export(B.finish(), OUT)


# ---------------------------------------------------------------- poles
for v in (0, 1):
    P = Builder("SM_IN_Pole%d" % v)
    P.hexa([(-0.14, -0.14, 0), (0.14, -0.14, 0), (0.14, 0.14, 0), (-0.14, 0.14, 0)],
           [(-0.08, -0.08, 9.0), (0.08, -0.08, 9.0), (0.08, 0.08, 9.0), (-0.08, 0.08, 9.0)], CON)
    P.box(-0.06, 0.06, -0.85, 0.85, 8.1, 8.22, IRON)                        # cross-arm (across the road)
    for y in (-0.75, -0.25, 0.25, 0.75):
        P.cyl(0.0, y, 8.22, 8.36, 0.035, CERAM, 8)                          # insulators
    P.box(-0.02, 0.02, -0.4, 0.4, 7.6, 7.65, IRON)                          # a lower bracket with junk cables
    for k in range(5):
        P.box(0.08, 0.10, -0.05 + 0.02 * k, -0.03 + 0.02 * k, 3.0 + 0.4 * k, 6.5, CABLE)   # cables down the pole
    if v == 1:
        P.box(0.15, 0.85, -0.45, 0.45, 5.0, 6.2, STEEL)                     # transformer
        for y in (-0.25, 0.0, 0.25):
            P.cyl(0.5, y, 6.2, 6.5, 0.05, CERAM, 8)
        P.box(0.14, 0.9, -0.5, 0.5, 4.9, 5.0, IRON)
    out(P)

# ---------------------------------------------------------------- wire bundle (1 m on +X, Unreal stretches X)
W = Builder("SM_IN_Wire")
N = 12
for k, (y, z0, sag) in enumerate(((-0.75, 1.0, 0.55), (-0.25, 1.0, 0.62), (0.25, 1.0, 0.5), (0.75, 1.0, 0.68))):
    for i in range(N):
        a, b = i / N, (i + 1) / N
        za = z0 - sag * 4 * a * (1 - a)
        zb = z0 - sag * 4 * b * (1 - b)
        W.hexa([(a, y - 0.008, za - 0.008), (b, y - 0.008, zb - 0.008), (b, y + 0.008, zb - 0.008), (a, y + 0.008, za - 0.008)],
               [(a, y - 0.008, za + 0.008), (b, y - 0.008, zb + 0.008), (b, y + 0.008, zb + 0.008), (a, y + 0.008, za + 0.008)], CABLE)
out(W)

# ---------------------------------------------------------------- handcarts
for v in range(3):
    H = Builder("SM_IN_Handcart%d" % v)
    H.box(-1.0, 1.0, -0.55, 0.55, 0.78, 0.84, WOOD)                         # deck
    for x in (-0.95, 0.95):
        H.box(x - 0.03, x + 0.03, -0.55, 0.55, 0.84, 0.95, WOOD)            # rims
    for x in (-0.7, 0.7):
        for y in (-0.6, 0.6):
            H.box(x - 0.33, x + 0.33, y - 0.025, y + 0.025, 0.05, 0.71, IRON)   # wheels (discs, side view)
    H.box(-0.75, 0.75, -0.62, 0.62, 0.36, 0.40, IRON)                       # axle frame
    H.box(1.0, 1.6, -0.45, -0.4, 0.82, 0.86, WOOD)                          # handles
    H.box(1.0, 1.6, 0.4, 0.45, 0.82, 0.86, WOOD)
    for x, y in ((-0.95, -0.5), (-0.95, 0.5), (0.95, -0.5), (0.95, 0.5)):
        H.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.84, 2.1, WOOD)      # canopy posts
    H.hexa([(-1.15, -0.7, 2.1), (1.15, -0.7, 2.1), (1.15, 0.7, 2.1), (-1.15, 0.7, 2.1)],
           [(-1.15, -0.7, 2.14), (1.15, -0.7, 2.14), (1.15, 0.7, 2.25), (-1.15, 0.7, 2.25)], (TARP, FAB, SAFF)[v])
    for i in range(6):
        for j in range(3):
            m = PROD[(v + i + j) % 4] if v != 1 else PROD[1 if (i + j) % 3 else 3]
            x = -0.78 + i * 0.31
            y = -0.35 + j * 0.35
            H.cyl(x, y, 0.84, 0.84 + 0.12 + 0.05 * ((i * 7 + j) % 3), 0.13, m, 10)
    H.box(0.2, 0.5, -0.5, -0.3, 0.84, 1.1, STEEL)                           # weighing scale
    out(H)

# ---------------------------------------------------------------- chai stall
C = Builder("SM_IN_Chai")
C.box(-0.8, 0.8, -0.6, 0.6, 0.0, 1.0, WOOD)                                 # counter box
C.box(-0.85, 0.85, -0.65, 0.65, 1.0, 1.05, STEEL)
for x, y in ((-0.8, -0.6), (-0.8, 0.6), (0.8, -0.6), (0.8, 0.6)):
    C.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 1.05, 2.3, WOOD)
C.hexa([(-1.3, -1.0, 2.3), (1.6, -1.0, 2.1), (1.6, 1.0, 2.1), (-1.3, 1.0, 2.3)],
       [(-1.3, -1.0, 2.34), (1.6, -1.0, 2.14), (1.6, 1.0, 2.14), (-1.3, 1.0, 2.34)], TARP)    # tarp roof
C.cyl(-0.4, 0.0, 1.05, 1.15, 0.16, IRON, 12)                               # stove
C.cyl(-0.4, 0.0, 1.15, 1.42, 0.12, BRASS, 12)                              # kettle (patila)
for k in range(6):
    C.cyl(0.2 + 0.1 * (k % 3), -0.3 + 0.2 * (k // 3), 1.05, 1.15, 0.03, CERAM, 8)   # cutting-chai glasses
C.box(-0.75, 0.75, -0.55, -0.5, 1.4, 1.9, SAFF)                            # biscuit tins / sign strip
C.box(1.1, 2.3, -0.2, 0.2, 0.0, 0.45, WOOD)                                # bench
out(C)

# ---------------------------------------------------------------- shrine
S = Builder("SM_IN_Shrine")
S.box(-0.6, 0.6, -0.5, 0.5, 0.0, 0.35, WHITE)                              # plinth
S.box(-0.5, 0.5, -0.4, 0.4, 0.35, 1.4, WHITE)
S.box(0.38, 0.52, -0.22, 0.22, 0.55, 1.15, SAFF)                           # niche face (saffron)
S.cyl(0.5, 0.0, 0.6, 0.9, 0.08, SAFF, 10)                                  # idol stone
S.cyl(0.55, 0.15, 0.55, 0.6, 0.04, BRASS, 8)                               # lamp
S.hexa([(-0.55, -0.45, 1.4), (0.55, -0.45, 1.4), (0.55, 0.45, 1.4), (-0.55, 0.45, 1.4)],
       [(-0.02, -0.02, 2.1), (0.02, -0.02, 2.1), (0.02, 0.02, 2.1), (-0.02, 0.02, 2.1)], WHITE)   # spire
S.cyl(-0.45, 0.35, 0.35, 3.2, 0.02, WOOD, 6)                               # flag pole
S.hexa([(-0.45, 0.35, 2.7), (-0.45, 0.35, 2.7), (-0.45, 0.95, 2.95), (-0.45, 0.95, 2.95)],
       [(-0.44, 0.35, 3.15), (-0.44, 0.35, 3.15), (-0.44, 0.95, 2.97), (-0.44, 0.95, 2.97)], SAFF)
out(S)

# ---------------------------------------------------------------- hoardings
for k in range(6):
    A = mat("IN_Ad%d" % k, (0.8, 0.8, 0.8), 0.7)
    B = Builder("SM_IN_Hoarding%d" % k)
    for y in (-2.6, 2.6):
        B.box(-0.12, 0.12, y - 0.12, y + 0.12, 0.0, 6.2, STEEL)
    B.box(-0.1, 0.1, -4.1, 4.1, 6.0, 10.1, IRON)                           # frame
    B.box(-0.3, 0.3, -4.0, 4.0, 5.85, 5.95, IRON)                          # catwalk
    B.picture((0.11, 4.0, 6.05), (0, -1, 0), (0, 0, 1), 8.0, 3.95, A)      # faces +X (viewer looks -X)
    for y in (-3.0, 0.0, 3.0):
        B.box(0.3, 0.38, y - 0.08, y + 0.08, 5.95, 6.25, STEEL)            # flood lamps
    out(B)
print("INDIA PROPS OK", OUT)
