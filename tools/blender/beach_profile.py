"""Marine Drive beach height profile (metres), shared by beach_build.py (Blender) and beach_ue.py (Unreal)."""
import math

EDGE_Z = [(0.0, 10.95), (25.0, 11.0), (50.0, 11.38), (75.0, 11.88), (100.0, 12.67), (125.0, 13.6), (150.0, 14.83),
          (175.0, 15.73), (180.0, 15.9)]          # promenade height (m) along the beach (m from y 45000)
LENGTH, OUT_D, STEP = 180.0, 120.0, 2.0


def edge_z(y):
    for (a, za), (b, zb) in zip(EDGE_Z, EDGE_Z[1:]):
        if a <= y <= b:
            return za + (zb - za) * (y - a) / (b - a)
    return EDGE_Z[-1][1]


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ground(d, y):
    """height (m) at d metres out from the edge: a soft dune shoulder, the beach slope, then the sea bed"""
    ze = edge_z(y)
    return ze * (1.0 - smooth(0.0, 72.0, d)) - 4.0 * smooth(62.0, OUT_D, d) + 0.25 * math.sin(y * 0.21) * smooth(5, 40, d) * (1 - smooth(40, 70, d))


