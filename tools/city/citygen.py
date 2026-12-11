"""python3 citygen.py <data_dir> [preview.png]
Lumen City's own map: a fictional Indian coastal mega-city, generated as the same input process.py takes for New York
(OpenStreetMap-style buildings.json / streets.json, a Terrarium-style elevation grid dem.npy + dem.json, bbox.json),
so the whole tile pipeline (process.py -> blender_build.py -> Unreal ue_city.py, traffic lanes from the road graph)
builds it unchanged.

Map metres, x east, y north, origin = process.py's origin (Unreal: X = x*100, Y = -y*100). The sea is east. The pieces
already in the game stay where they are: the Koliwada quay + lab-home + jetty (x 1208-1226, y -336..-400) and the
Marine Drive beach (y -450..-630) sit on the coast line x = 1209.

Seven districts (story doc "Lumen City - Story and Missions"):
  Koliwada          fishing village, x 700..1209, y -700..-200: narrow lanes, 1-3 storey houses, tile roofs
  Neel Marine Drive the bay north of Koliwada: a curved sea boulevard, 8-20 storey pastel Art-Deco blocks, palms
  Bandar Port       the south-east: port road, big sheds and warehouses, wide blocks, the coast pushed out to x 1400
  Gully Bazaar      the centre: dense irregular streets, 3-6 storey colourful buildings, a maidan
  Sky Quarter       the north-centre: a business grid, 15-60 storey glass towers, a central park
  Old Fort          the west: a walled fort on a low plateau with radial roads, colonial stone buildings
  Hill Colony       the north-west hill (up to ~80 m): curving roads, bungalows in gardens, woods
"""
import json
import math
import os
import random
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union

OUT = sys.argv[1] if len(sys.argv) > 1 else "citydata"
PREVIEW = sys.argv[2] if len(sys.argv) > 2 else None
os.makedirs(OUT, exist_ok=True)
R = random.Random(2026)

# ---------------------------------------------------------------- projection (must match process.py)
LAT0, LON0 = 40.7580, -73.9855
phi = math.radians(LAT0)
KY = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
KX = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)


def unproj(x, y):
    return LAT0 + y / KY, LON0 + x / KX


X0, X1, Y0, Y1 = -2800.0, 1600.0, -2000.0, 2000.0


# ---------------------------------------------------------------- coast and districts
def coast_x(y):
    """the sea starts east of this x"""
    if y < -760:
        return 1400.0                                                # Bandar Port: reclaimed land pushed out
    if y < -700:
        return 1209.0 + (1400.0 - 1209.0) * (-700 - y) / 60.0
    if y < -200:
        return 1209.0                                                # Koliwada: the quay, jetty and beach are here
    t = min(1.0, (y + 200) / 2200.0)
    return 1209.0 - 140.0 * math.sin(math.pi * t)                    # Marine Drive bay


LAND = Polygon([(X0, Y0)] + [(coast_x(y), y) for y in np.arange(Y0, Y1 + 1, 10.0)] + [(X0, Y1)]).buffer(0)

DIST = {
    "koliwada": box(700, -700, 1209, -200),
    "marine": Polygon([(500, -200)] + [(coast_x(y), y) for y in np.arange(-200, Y1 + 1, 50)] + [(500, Y1)]),
    "bandar": box(200, Y0, 1400, -700).union(box(-2800, Y0, 200, -1400)),
    "bazaar": box(-500, -1400, 700, 400).union(box(200, -700, 700, -200)),
    "sky": box(-1100, 400, 500, Y1),
    "fort": box(X0, -1400, -500, 600),
    "hill": box(X0, 600, -1100, Y1),
}
NAMES = {"koliwada": "Koliwada", "marine": "Neel Marine Drive", "bandar": "Bandar Port", "bazaar": "Gully Bazaar",
         "sky": "Sky Quarter", "fort": "Old Fort", "hill": "Hill Colony"}
FORT_C = (-1650.0, -350.0)
HILL_C = (-2000.0, 1400.0)


def district(x, y):
    p = Point(x, y)
    for k in ("koliwada", "marine", "sky", "hill", "bazaar", "bandar", "fort"):
        if DIST[k].contains(p):
            return k
    return "bazaar"


# ---------------------------------------------------------------- elevation (metres above the sea)
def height(x, y):
    xc = coast_x(y)
    if x > xc + 18:
        return -6.0
    base = 10.9 + 0.6 * math.sin(x / 310.0) * math.cos(y / 270.0)
    dh = math.hypot(x - HILL_C[0], y - HILL_C[1])
    base += 72.0 * math.exp(-(dh / 520.0) ** 2)                      # Hill Colony
    df = math.hypot(x - FORT_C[0], y - FORT_C[1])
    base += 5.0 / (1.0 + math.exp((df - 330.0) / 25.0))              # the fort plateau
    if x > xc - 60:                                                  # flat by the sea (quay, beach, boulevard)
        k = (x - (xc - 60)) / 60.0
        base = base * (1 - k) + 10.9 * k
    if x > xc:
        base = 10.9 - (x - xc) / 18.0 * 16.9                         # sea wall drop
    return base


# ---------------------------------------------------------------- roads
ROADS = []          # (LineString, tags)


def road(pts, k, name="", lanes=None, oneway=False):
    t = {"highway": k}
    if name:
        t["name"] = name
    if lanes:
        t["lanes"] = str(lanes)
    if oneway:
        t["oneway"] = "yes"
    g = LineString(pts).intersection(LAND.buffer(-3))
    for part in getattr(g, "geoms", [g]):
        if part.geom_type == "LineString" and part.length > 8:
            ROADS.append((part, t))


# arterials: the frame every district hangs on
AY = [(-1400, "Dockyard Road"), (-700, "Koli Galli Marg"), (0, "Bazaar Road"), (750, "Tower Avenue"), (1500, "Hill Road")]
AX = [(-2200, "Fort Ring West"), (-1200, "Rampart Road"), (-300, "Mandi Marg"), (500, "Central Avenue")]
for y, n in AY:
    xe = min(coast_x(y) - 60, 1150 if -700 <= y <= -200 else 2000)
    road([(X0 + 60, y), (xe, y)], "primary", n, 4)
for x, n in AX:
    road([(x, Y0 + 60), (x, Y1 - 60)], "primary", n, 4)
# Neel Marine Drive: the curved boulevard along the bay, then south as the port road
md = [(coast_x(y) - 45, y) for y in np.arange(-150, Y1 - 59, 25.0)]
road(md, "primary", "Neel Marine Drive", 6)
road([(1340, Y0 + 60), (1340, -760), (1160, -720), (1160, -150)], "primary", "Bandar Port Road", 4)
road([(1160, -150), md[0]], "primary", "Neel Marine Drive", 4)

# cells between arterials, filled per district
xs = [X0 + 60] + [x for x, _ in AX] + [1340]
ys = [Y0 + 60] + [y for y, _ in AY] + [Y1 - 60]


def grid(x0, x1, y0, y1, sx, sy, k, jit=0.0, lanes=None):
    nx = max(1, int(round((x1 - x0) / sx)))
    ny = max(1, int(round((y1 - y0) / sy)))
    gx = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    gy = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    J = {(i, j): (gx[i] + (R.uniform(-jit, jit) if 0 < i < nx else 0), gy[j] + (R.uniform(-jit, jit) if 0 < j < ny else 0))
         for i in range(nx + 1) for j in range(ny + 1)}
    for i in range(1, nx):
        road([J[i, j] for j in range(ny + 1)], k, lanes=lanes)
    for j in range(1, ny):
        road([J[i, j] for i in range(nx + 1)], k, lanes=lanes)


for a in range(len(xs) - 1):
    for b in range(len(ys) - 1):
        x0, x1, y0, y1 = xs[a], xs[a + 1], ys[b], ys[b + 1]
        d = district((x0 + x1) / 2, (y0 + y1) / 2)
        if d == "sky":
            grid(x0, x1, y0, y1, 170, 125, "secondary", lanes=3)
        elif d == "bazaar":
            grid(x0, x1, y0, y1, 80, 70, "tertiary", jit=14)
        elif d == "bandar":
            grid(x0, x1, y0, y1, 230, 170, "secondary", lanes=2)
        elif d == "hill":
            ny = max(1, int((y1 - y0) / 130))
            for j in range(1, ny):
                yy = y0 + (y1 - y0) * j / ny
                road([(x, yy + 38 * math.sin(x / 140.0 + j)) for x in np.arange(x0, x1 + 1, 20)], "residential")
            nx = max(1, int((x1 - x0) / 260))
            for i in range(1, nx):
                xx = x0 + (x1 - x0) * i / nx
                road([(xx + 30 * math.sin(y / 120.0 + i), y) for y in np.arange(y0, y1 + 1, 20)], "residential")
        elif d == "fort":
            if not Point(FORT_C).within(box(x0, y0, x1, y1).buffer(40)):
                grid(x0, x1, y0, y1, 140, 120, "residential")
# Old Fort: ring road + spokes around the fort walls
ring = [(FORT_C[0] + 300 * math.cos(t), FORT_C[1] + 300 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 73)]
road(ring, "secondary", "Qila Ring")
for k in range(8):
    t = k * math.pi / 4 + 0.2
    road([(FORT_C[0] + 300 * math.cos(t), FORT_C[1] + 300 * math.sin(t)), (FORT_C[0] + 720 * math.cos(t), FORT_C[1] + 720 * math.sin(t))], "residential")
# Koliwada: narrow lanes (service, one car wide) off the two arterials, the coast lane kept free for the quay
for x in np.arange(760, 1150, 48):
    road([(x + R.uniform(-6, 6), -690), (x + R.uniform(-6, 6), -210)], "service")
for y in np.arange(-650, -220, 55):
    road([(700, y + R.uniform(-5, 5)), (1150, y + R.uniform(-5, 5))], "service")
# Neel Marine Drive back streets
grid(500, 1160, -200, 1940, 120, 110, "residential")

# ---------------------------------------------------------------- noding: one way per piece between junctions
lines = unary_union([l for l, _ in ROADS])
pieces = list(getattr(lines, "geoms", [lines]))
src = [l for l, _ in ROADS]
tree = shapely.STRtree(src)
RANK = {"primary": 5, "secondary": 4, "tertiary": 3, "residential": 2, "service": 1}
ways = []
for p in pieces:
    m = p.interpolate(0.5, normalized=True)
    best = None
    for k in tree.query(m.buffer(1.0)):
        if src[k].distance(m) < 0.6 and (best is None or RANK[ROADS[k][1]["highway"]] > RANK[ROADS[best][1]["highway"]]):
            best = k
    if best is None:
        best = int(tree.nearest(m))
    ways.append((p, dict(ROADS[best][1])))
print("road pieces", len(ways))

# ---------------------------------------------------------------- blocks and buildings
WIDTH = {"primary": 18.0, "secondary": 15.0, "tertiary": 11.0, "residential": 10.0, "service": 5.5}
road_area = unary_union([l.buffer(WIDTH[t["highway"]] / 2 + 2.5, cap_style="flat") for l, t in ways])
faces = [f for f in polygonize(lines) if f.area > 150]
# the outer belt between the last roads and the land edge is a block too
faces += [g for g in getattr(LAND.buffer(-4).difference(unary_union(faces).buffer(1)), "geoms", []) if g.area > 400]
print("blocks", len(faces))

STYLE = {   # lot target m2, setback m, levels (min, max), material, colours, roof
    "koliwada": (55, 0.6, (1, 3), "concrete", ["#d98c6a", "#5fb3b0", "#e6c75a", "#8cc08a", "#c76f8f", "#7aa6d6", "#e8e0cc"], "gabled"),
    "marine": (900, 3.0, (8, 18), "stone", ["#efe3c8", "#f0d4cc", "#d8e6d5", "#e9dcb8", "#f2efe6", "#d5dbe6"], "flat"),
    "bandar": (2600, 6.0, (2, 4), "concrete", ["#8a8f93", "#a49c8e", "#6f7d86", "#9aa39a", "#b5a58a"], "flat"),
    "bazaar": (180, 0.8, (3, 6), "concrete", ["#e8b84a", "#e07b5f", "#4fa3a5", "#c45d7a", "#9cc46b", "#e9dfc6", "#7d8fd1", "#f0a35e"], "flat"),
    "sky": (2200, 8.0, (14, 60), "glass", None, "flat"),
    "fort": (650, 3.0, (3, 5), "stone", ["#d9c49a", "#cdb68c", "#e3d4b0", "#c8a77c", "#ded7c6"], "flat"),
    "hill": (900, 9.0, (2, 3), "stone", ["#f1ece0", "#e5d7bf", "#dfe7dc", "#f3e4d0"], "hipped"),
}
PARKS = []
BLDS = []


def split(poly, target, depth=0):
    """recursive split across the long side of the minimum rotated rectangle until lots are near the target area"""
    if poly.area <= target * 1.6 or depth > 14:
        return [poly]
    mrr = poly.minimum_rotated_rectangle
    c = list(mrr.exterior.coords)
    e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e2 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    ax = e1 if math.hypot(*e1) >= math.hypot(*e2) else e2
    L = math.hypot(*ax)
    ux, uy = ax[0] / L, ax[1] / L
    cx, cy = poly.centroid.x, poly.centroid.y
    f = R.uniform(-0.12, 0.12) * L
    mx, my = cx + ux * f, cy + uy * f
    big = 5000.0
    half = Polygon([(mx - uy * big, my + ux * big), (mx + uy * big, my - ux * big),
                    (mx + uy * big - ux * big, my - ux * big - uy * big), (mx - uy * big - ux * big, my + ux * big - uy * big)])
    out = []
    for g in (poly.intersection(half), poly.difference(half)):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 4:
                out += split(q, target, depth + 1)
    return out


bid = 0
for f in faces:
    c = f.representative_point()
    d = district(c.x, c.y)
    if not LAND.contains(c):
        continue
    target, setback, lv, matl, cols, roof = STYLE[d]
    blk = f.difference(road_area)
    for q in getattr(blk, "geoms", [blk]):
        if q.geom_type != "Polygon" or q.area < 30:
            continue
        # parks: a central park in the Sky Quarter, maidans in the bazaar and inside the fort, woods on the hill
        if d == "fort" and Point(FORT_C).buffer(290).contains(q.representative_point()):
            PARKS.append((q, {"leisure": "park", "name": "Qila Maidan"}))
            continue
        if (d == "sky" and q.intersects(Point(-300, 1150).buffer(90))) or (d == "bazaar" and q.intersects(Point(100, -350).buffer(60))) \
                or (d == "hill" and R.random() < 0.28) or (d == "marine" and R.random() < 0.04):
            PARKS.append((q, {"natural": "wood"} if d == "hill" else {"leisure": "park"}))
            continue
        for lot in split(q, target):
            fp = lot.buffer(-setback, join_style="mitre")
            for g in getattr(fp, "geoms", [fp]):
                if g.geom_type != "Polygon" or g.area < 14:
                    continue
                g = g.simplify(0.3)
                lev = R.randint(*lv)
                if d == "sky":
                    lev = int(14 + (60 - 14) * R.random() ** 2.2)
                    if g.area < 500:
                        lev = R.randint(6, 14)
                t = {"building": "yes", "building:levels": str(lev), "building:material": matl}
                if cols:
                    t["building:colour"] = R.choice(cols)
                if roof != "flat" and g.area < 400:
                    t["roof:shape"] = roof
                    t["roof:colour"] = "#a8553a" if d in ("koliwada", "hill") else "#8f8f8f"
                if d == "bandar":
                    t["height"] = str(R.choice([9, 11, 14, 16]))
                BLDS.append((g, t))
                bid += 1
# fort walls: a ring of 9 m high wall pieces just inside the ring road, four gates left open
for k in range(36):
    if k % 9 == 4:
        continue
    t0, t1 = k * 2 * math.pi / 36, (k + 1) * 2 * math.pi / 36
    a = LineString([(FORT_C[0] + 278 * math.cos(t0), FORT_C[1] + 278 * math.sin(t0)), (FORT_C[0] + 278 * math.cos(t1), FORT_C[1] + 278 * math.sin(t1))])
    BLDS.append((a.buffer(4.5, cap_style="flat"), {"building": "wall", "height": "9", "building:material": "stone", "building:colour": "#b9a27a", "name": "Qila wall"}))
print("buildings", len(BLDS), "parks", len(PARKS))

# trees: palms along Marine Drive, rows in the Sky Quarter boulevards, scattered on the hill
TREES = [p for p in LineString(md).buffer(14, cap_style="flat").exterior.coords][::3]
TREES = [(x, y) for x, y in TREES if LAND.contains(Point(x, y))]
for _ in range(1500):
    x, y = R.uniform(X0, -1100), R.uniform(600, Y1)
    if not road_area.contains(Point(x, y)) and not any(b.contains(Point(x, y)) for b, _ in BLDS[:0]):
        TREES.append((x, y))
print("trees", len(TREES))

# ---------------------------------------------------------------- write OSM-style json
nid = [1]
node_ids = {}
nodes = []


def node(x, y, tags=None):
    key = (round(x, 2), round(y, 2))
    if tags is None and key in node_ids:
        return node_ids[key]
    i = nid[0]
    nid[0] += 1
    la, lo = unproj(x, y)
    e = {"type": "node", "id": i, "lat": la, "lon": lo}
    if tags:
        e["tags"] = tags
    nodes.append(e)
    if tags is None:
        node_ids[key] = i
    return i


wid = [1]


def way(coords, tags):
    i = wid[0]
    wid[0] += 1
    return {"type": "way", "id": i, "nodes": [node(x, y) for x, y in coords], "tags": tags}


street_ways = [way(list(l.coords), t) for l, t in ways]
street_ways += [way(list(p.exterior.coords), t) for p, t in PARKS]
for x, y in TREES:
    node(x, y, {"natural": "tree"})
street_nodes = list(nodes)
nodes.clear()
node_ids.clear()
bld_ways = [way(list(p.exterior.coords), t) for p, t in BLDS if p.geom_type == "Polygon"]
json.dump({"elements": street_nodes + street_ways}, open(os.path.join(OUT, "streets.json"), "w"))
json.dump({"elements": nodes + bld_ways}, open(os.path.join(OUT, "buildings.json"), "w"))
la0, lo0 = unproj(X0, Y0)
la1, lo1 = unproj(X1, Y1)
json.dump({"lat_a": la0, "lat_b": la1, "lon_a": lo0, "lon_b": lo1, "landmarks": False, "india": True}, open(os.path.join(OUT, "bbox.json"), "w"))

# ---------------------------------------------------------------- elevation grid (Terrarium tile pixels)
Z = 14
N2 = 2 ** Z


def tile_xy(lat, lon):
    x = (lon + 180) / 360 * N2
    r = math.radians(lat)
    y = (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * N2
    return x, y


tx0, ty1 = tile_xy(la0 - 0.002, lo0 - 0.002)
tx1, ty0 = tile_xy(la1 + 0.002, lo1 + 0.002)
tx0, ty0, tx1, ty1 = int(tx0), int(ty0), int(tx1) + 1, int(ty1) + 1
W, Hh = (tx1 - tx0) * 256, (ty1 - ty0) * 256
dem = np.zeros((Hh, W), np.float32)
pxs = (np.arange(W) + 0.5) / 256 + tx0
pys = (np.arange(Hh) + 0.5) / 256 + ty0
lons = pxs / N2 * 360 - 180
lats = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * pys / N2))))
mx = (lons - LON0) * KX
my = (lats - LAT0) * KY
for r in range(Hh):
    yy = my[r]
    dem[r] = [height(x, yy) for x in mx]
np.save(os.path.join(OUT, "dem.npy"), dem)
json.dump({"z": Z, "x0": tx0, "y0": ty0}, open(os.path.join(OUT, "dem.json"), "w"))
print("dem", dem.shape, float(dem.min()), float(dem.max()))

# ---------------------------------------------------------------- preview
if PREVIEW:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    DC = {"koliwada": "#d9825f", "marine": "#e8d6a8", "bandar": "#8d949a", "bazaar": "#e0a93a", "sky": "#6f9fc8", "fort": "#b99c6e", "hill": "#9fbf87"}
    fig, ax = plt.subplots(figsize=(13, 12), dpi=110)
    ax.set_facecolor("#3a6f96")
    xs_, ys_ = LAND.exterior.xy
    ax.fill(xs_, ys_, color="#cfc8b8")
    for p, t in PARKS:
        ax.fill(*p.exterior.xy, color="#5d8f4a" if t.get("natural") else "#86b36a", lw=0)
    for p, t in BLDS:
        c = p.representative_point()
        ax.fill(*p.exterior.xy, color=DC[district(c.x, c.y)], lw=0)
    for l, t in ways:
        ax.plot(*l.xy, color="#2b2b2b", lw={"primary": 2.2, "secondary": 1.4, "tertiary": 0.9, "residential": 0.8, "service": 0.4}[t["highway"]])
    for k, n in NAMES.items():
        c = DIST[k].intersection(LAND).representative_point()
        ax.text(c.x, c.y, n, ha="center", fontsize=13, weight="bold", color="black", bbox=dict(fc="white", alpha=0.6, lw=0))
    ax.plot([1209, 1226, 1226, 1209], [-336, -336, -397, -397], color="red", lw=2)
    ax.text(1240, -370, "quay + lab", color="red", fontsize=9)
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)
    ax.set_aspect("equal")
    ax.set_title("Lumen City - generated map (m)")
    fig.savefig(PREVIEW, bbox_inches="tight")
    print("preview", PREVIEW)
