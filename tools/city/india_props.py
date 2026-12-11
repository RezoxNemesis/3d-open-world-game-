"""python3 india_props.py <manifest.json (city.json)> <out india_props.json>
Indian street life placed along our own city's roads (map metres, x east, y north, z = ground; Unreal: X = x*100,
Y = -y*100, yaw_ue = -yaw). Each item is [x, y, z, yaw_deg, a, b] (a/b per kind, below).
  pole       electric pole on the street edge, every ~32 m, bazaar / Koliwada / Old Fort / port side streets   a=variant
             (0 plain, 1 with transformer)
  wire       a sagging bundle of cables between two consecutive poles, and now and then across the street
             a = span length m (the mesh is 1 m long on +X; Unreal scales X by a)
  handcart   a fruit / vegetable thela on the bazaar sidewalks                                             a=variant 0..2
  chai       a chai stall on a junction corner (bazaar, Koliwada, port)
  shrine     a small roadside shrine on a corner (bazaar, Old Fort, Koliwada)
  auto       a parked auto-rickshaw, in rows of 3-4 at stands by main-road junctions                     a=colour seed
  hoarding   a big roadside hoarding on two legs facing a main road                                      a=ad 0..5
The roads are the city graph (process.py manifest 'roads': pts in map metres with ground z)."""
import json
import math
import random
import sys

R = random.Random(11)
M = json.load(open(sys.argv[1]))
OUT = sys.argv[2] if len(sys.argv) > 2 else "india_props.json"


def district(x, y):
    if 700 <= x <= 1209 and -700 <= y <= -200:
        return "koliwada"
    if x > 500 and y > -200:
        return "marine"
    if (200 <= x <= 1400 and y < -700) or (x < 200 and y < -1400):
        return "bandar"
    if -1100 <= x <= 500 and y >= 400:
        return "sky"
    if x < -1100 and y >= 600:
        return "hill"
    if x < -500:
        return "fort"
    return "bazaar"


out = {k: [] for k in ("pole", "wire", "handcart", "chai", "shrine", "auto", "hoarding")}


def walk(pts, every, start=0.0):
    """points every `every` metres along a polyline: (x, y, z, dx, dy)"""
    acc = start
    for (x0, y0, z0), (x1, y1, z1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-3:
            continue
        dx, dy = (x1 - x0) / L, (y1 - y0) / L
        s = acc
        while s < L:
            t = s / L
            yield x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t, dx, dy
            s += every
        acc = s - L


WIRED = {"bazaar", "koliwada", "fort", "bandar"}


def near_end(pts, x, y, gap=14.0):
    """inside a junction mouth: poles and carts there stand on the cross street's asphalt"""
    return any(math.hypot(x - q[0], y - q[1]) < gap for q in (pts[0], pts[-1]))
for r in M["roads"]:
    pts = r["pts"]
    if len(pts) < 2:
        continue
    w = r["w"]
    k = r["k"]
    mx, my = pts[len(pts) // 2][0], pts[len(pts) // 2][1]
    d = district(mx, my)
    side = 1 if R.random() < 0.5 else -1
    # poles + wires on the smaller streets of the old districts
    if d in WIRED and k in ("tertiary", "residential", "secondary"):
        prev = None
        for x, y, z, dx, dy in walk(pts, R.uniform(28, 36), R.uniform(4, 12)):
            if near_end(pts, x, y):
                prev = None
                continue
            nx, ny = -dy * side, dx * side
            px, py = x + nx * (w / 2 + 1.9), y + ny * (w / 2 + 1.9)
            yaw = math.degrees(math.atan2(dy, dx))
            out["pole"].append([round(px, 2), round(py, 2), round(z, 2), round(yaw, 1), 1 if R.random() < 0.12 else 0, 0])
            if prev:
                L = math.hypot(px - prev[0], py - prev[1])
                if 8 < L < 45:
                    out["wire"].append([round(prev[0], 2), round(prev[1], 2), round(prev[2] + 7.2, 2),
                                        round(math.degrees(math.atan2(py - prev[1], px - prev[0])), 1), round(L, 2), 0])
            if R.random() < 0.22:                                   # a bundle across the street
                qx, qy = x - nx * (w / 2 + 1.9), y - ny * (w / 2 + 1.9)
                out["wire"].append([round(px, 2), round(py, 2), round(z + 7.0, 2),
                                    round(math.degrees(math.atan2(qy - py, qx - px)), 1), round(w + 3.8, 2), 1])
            prev = (px, py, z)
    # handcarts on bazaar sidewalks
    if d == "bazaar" and k in ("tertiary", "secondary"):
        for x, y, z, dx, dy in walk(pts, R.uniform(18, 30), R.uniform(3, 15)):
            if R.random() < 0.45 and not near_end(pts, x, y):
                s2 = 1 if R.random() < 0.5 else -1
                out["handcart"].append([round(x - dy * s2 * (w / 2 + 1.1), 2), round(y + dx * s2 * (w / 2 + 1.1), 2), round(z, 2),
                                        round(math.degrees(math.atan2(dy, dx)) + R.uniform(-8, 8), 1), R.randint(0, 2), 0])
    # hoardings facing the main roads (not in the Sky Quarter / Hill Colony)
    if k == "primary" and d in ("bazaar", "bandar", "fort", "marine"):
        for x, y, z, dx, dy in walk(pts, R.uniform(140, 220), R.uniform(30, 90)):
            s2 = 1 if R.random() < 0.5 else -1
            hx, hy = x - dy * s2 * (w / 2 + 4.5), y + dx * s2 * (w / 2 + 4.5)
            face = math.degrees(math.atan2(dy, dx)) + (-90 if s2 > 0 else 90)     # +X (the picture) points at the road
            out["hoarding"].append([round(hx, 2), round(hy, 2), round(z, 2), round(face, 1), R.randint(0, 5), 0])

# junction corners: chai stalls, shrines, auto stands
for key, (jx, jy) in M["junctions"].items():
    d = district(jx, jy)
    arms = [r for r in M["roads"] if r["a"] == key or r["b"] == key]
    if not arms:
        continue
    wmax = max(r["w"] for r in arms)
    z = None
    for r in arms:
        p = r["pts"][0] if r["a"] == key else r["pts"][-1]
        z = p[2]
    ang = R.uniform(0, 2 * math.pi)
    cx, cy = jx + math.cos(ang) * (wmax / 2 + 4.0), jy + math.sin(ang) * (wmax / 2 + 4.0)
    if d in ("bazaar", "koliwada", "bandar") and R.random() < 0.3:
        out["chai"].append([round(cx, 2), round(cy, 2), round(z, 2), round(math.degrees(ang) + 180, 1), 0, 0])
    elif d in ("bazaar", "fort", "koliwada") and R.random() < 0.08:
        out["shrine"].append([round(cx, 2), round(cy, 2), round(z, 2), round(math.degrees(ang) + 180, 1), 0, 0])
    if any(r["k"] == "primary" for r in arms) and d in ("bazaar", "koliwada", "bandar", "marine", "fort") and R.random() < 0.35:
        r = [r for r in arms if r["k"] == "primary"][0]
        P = r["pts"] if r["a"] == key else r["pts"][::-1]
        if len(P) >= 2:
            dx, dy = P[1][0] - P[0][0], P[1][1] - P[0][1]
            L = math.hypot(dx, dy) or 1
            dx, dy = dx / L, dy / L
            for n in range(R.randint(3, 4)):
                t = wmax / 2 + 8 + n * 3.2
                ox, oy = jx + dx * t - dy * (r["w"] / 2 - 1.3), jy + dy * t + dx * (r["w"] / 2 - 1.3)
                out["auto"].append([round(ox, 2), round(oy, 2), round(z, 2), round(math.degrees(math.atan2(dy, dx)) + 180, 1), R.randint(0, 9), 0])

json.dump(out, open(OUT, "w"))
print({k: len(v) for k, v in out.items()})
