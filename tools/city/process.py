# Lumen City NYC: turns real map data of Midtown Manhattan (OpenStreetMap: buildings with their real heights and parts,
# streets, parks, piers, the shoreline, trees) and real elevation (Terrarium / USGS) into game-ready mesh data, tile by tile.
#   python process.py <data dir> <out dir>        (data dir: buildings.json, streets.json, dem.npy, dem.json)
# Output: <out>/tile_<i>_<j>.npz (one set of arrays per material) and <out>/manifest.json (tiles, props, trees, lamps...).
# Then tools/city/blender_build.py assembles the tiles in Blender and exports one .glb per tile for the game.
# Map data (c) OpenStreetMap contributors, ODbL. Units: metres; x east, y north, z up; origin = Times Square.
import json, math, os, sys, time, hashlib
import numpy as np
import shapely, shapely.prepared
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box, GeometryCollection
from shapely.ops import unary_union, polygonize, linemerge
import mapbox_earcut as earcut

DATA, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
def log(*a): print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)

LAT0, LON0 = 40.7580, -73.9855
phi = math.radians(LAT0)
KY = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
KX = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)
def proj(lat, lon): return ((lon - LON0) * KX, (lat - LAT0) * KY)
LATA, LATB, LONA, LONB = 40.742, 40.775, -74.030, -73.955
if os.path.isfile(f'{DATA}/bbox.json'):          # full New York (fetch_nyc.py): the box the data was fetched for
    _bb = json.load(open(f'{DATA}/bbox.json')); LATA, LATB, LONA, LONB = _bb['lat_a'], _bb['lat_b'], _bb['lon_a'], _bb['lon_b']
XA, YA = proj(LATA, LONA); XB, YB = proj(LATB, LONB)
TILE = 500.0
NX, NY = int(math.ceil((XB - XA) / TILE)), int(math.ceil((YB - YA) / TILE))
WORLD = box(XA, YA, XA + NX * TILE, YA + NY * TILE)

def H(s, salt=''):   # stable 0..1 hash
    return int(hashlib.md5((str(s) + salt).encode()).hexdigest()[:8], 16) / 0xffffffff

# ------------------------------------------------------------------ elevation
dm = json.load(open(f'{DATA}/dem.json')); dem = np.load(f'{DATA}/dem.npy').astype(np.float32)
dem[(dem < -60) | (dem > 300)] = np.nan
Z = dm['z']; N2 = 2 ** Z
def dem_px(lat, lon):
    x = (lon + 180) / 360 * N2; r = np.radians(lat); y = (1 - np.log(np.tan(r) + 1 / np.cos(r)) / np.pi) / 2 * N2
    return (x - dm['x0']) * 256 - 0.5, (y - dm['y0']) * 256 - 0.5
# fill holes, then a gentle blur so streets are smooth
m = np.isnan(dem)
if m.any():
    from numpy import nanmedian
    for _ in range(40):
        if not np.isnan(dem).any(): break
        p = np.pad(dem, 1, mode='edge'); st = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        fill = np.nanmean(np.where(np.isnan(st), np.nan, st), axis=0); dem = np.where(np.isnan(dem), fill, dem)
    dem = np.nan_to_num(dem, nan=0.0)
def blur(a, r):
    for _ in range(2):
        c = np.cumsum(np.pad(a, ((0, 0), (r + 1, r)), mode='edge'), axis=1); a = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
        c = np.cumsum(np.pad(a, ((r + 1, r), (0, 0)), mode='edge'), axis=0); a = (c[2 * r + 1:, :] - c[:-2 * r - 1, :]) / (2 * r + 1)
    return a
demS = blur(dem, 2)
def ground_raw(x, y):
    x = np.asarray(x, np.float64); y = np.asarray(y, np.float64)
    lat = LAT0 + y / KY; lon = LON0 + x / KX
    px, py = dem_px(lat, lon); px = np.clip(px, 0, dem.shape[1] - 1.001); py = np.clip(py, 0, dem.shape[0] - 1.001)
    i = np.floor(py).astype(int); j = np.floor(px).astype(int); fy = py - i; fx = px - j
    a = demS[i, j]; b = demS[i, j + 1]; c = demS[i + 1, j]; d = demS[i + 1, j + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

# ------------------------------------------------------------------ OSM
def load(f):
    d = json.load(open(f)); nodes = {}; ways = {}; rels = []
    for e in d['elements']:
        if e['type'] == 'node': nodes[e['id']] = e
        elif e['type'] == 'way': ways[e['id']] = e
        elif e['type'] == 'relation': rels.append(e)
    return nodes, ways, rels
bn, bw, br = load(f'{DATA}/buildings.json'); sn, sw, sr = load(f'{DATA}/streets.json')
NODES = {**sn, **bn}
def coords(w):
    out = []
    for nid in w.get('nodes', []):
        n = NODES.get(nid)
        if n and 'lat' in n: out.append(proj(n['lat'], n['lon']))
    return out
def way_poly(w):
    c = coords(w)
    if len(c) < 4 or c[0] != c[-1]: return None
    p = Polygon(c)
    if not p.is_valid: p = p.buffer(0)
    return p if not p.is_empty and p.area > 0.5 else None
def rel_poly(r, WAYS):
    outer, inner = [], []
    for mbr in r['members']:
        if mbr['type'] != 'way' or mbr['ref'] not in WAYS: continue
        c = coords(WAYS[mbr['ref']])
        if len(c) >= 2: (inner if mbr.get('role') == 'inner' else outer).append(LineString(c))
    try:
        po = list(polygonize(linemerge(unary_union(outer)))) if outer else []; pi = list(polygonize(linemerge(unary_union(inner)))) if inner else []
    except Exception: return None
    if not po: return None
    g = unary_union(po)
    if pi: g = g.difference(unary_union(pi))
    return g if not g.is_empty else None
def polys(g):
    if g is None or g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    if hasattr(g, 'geoms'): return [p for x in g.geoms for p in polys(x)]
    return []
def num(v, d=None):
    if v is None: return d
    s = str(v).strip().lower().replace(',', '.')
    try:
        if s.endswith('ft') or "'" in s: return float(s.replace('ft', '').replace("'", '').strip()) * 0.3048
        return float(s.replace('m', '').strip())
    except Exception: return d

# ------------------------------------------------------------------ land and water
log('shoreline')
# the rivers: OpenStreetMap draws the Hudson and the East River as riverbank areas that are often incomplete in an extract, so the
# shoreline comes from the elevation itself (below the water line = river), cleaned up, plus the mapped piers
STEP = 3.0
gx = np.arange(WORLD.bounds[0], WORLD.bounds[2] + STEP, STEP); gy = np.arange(WORLD.bounds[1], WORLD.bounds[3] + STEP, STEP)
GX, GY = np.meshgrid(gx, gy); wet = ground_raw(GX, GY) < 0.35
rects = []
for r in range(len(gy) - 1):
    row = wet[r]; d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]])); st = np.where(d == 1)[0]; en = np.where(d == -1)[0]
    for a_, b_ in zip(st, en):
        if b_ - a_ >= 2: rects.append(box(gx[a_], gy[r], gx[min(b_, len(gx) - 1)], gy[r + 1]))
WET = unary_union(rects).buffer(6, quad_segs=2).buffer(-12, quad_segs=2).buffer(6, quad_segs=2).simplify(1.5)
WET = unary_union([p for p in polys(WET) if p.area > 20000])          # only the rivers, not puddles in the elevation data
land = [WORLD.difference(WET)]
piers = [p for w in sw.values() if w.get('tags', {}).get('man_made') == 'pier' for p in [way_poly(w)] if p]
LAND = unary_union(land + piers).intersection(WORLD)
inland_water = [g for w in sw.values() if w.get('tags', {}).get('natural') == 'water' for g in [way_poly(w)] if g] + \
               [g for r in sr if r.get('tags', {}).get('natural') == 'water' for g in [rel_poly(r, sw)] if g]
INWATER = unary_union([g.intersection(WORLD) for g in inland_water if g.intersects(WORLD)]) if inland_water else Polygon()
LAND = LAND.difference(INWATER.buffer(0))
log('land area km2', round(LAND.area / 1e6, 2))
def ground(x, y):
    g = ground_raw(x, y); return np.maximum(g, 0.9)            # land never below the water line (the DEM is noisy at the shore)

# ------------------------------------------------------------------ streets
ROADW = {'motorway': 11.0, 'trunk': 11.0, 'primary': 18.0, 'secondary': 15.0, 'tertiary': 12.0, 'residential': 10.0, 'unclassified': 9.0,
         'living_street': 7.0, 'service': 5.5, 'motorway_link': 7.0, 'trunk_link': 7.0, 'primary_link': 7.0, 'secondary_link': 7.0, 'tertiary_link': 7.0}
roads = []
for w in sw.values():
    t = w.get('tags', {}); k = t.get('highway')
    if k not in ROADW: continue
    if t.get('tunnel') in ('yes', 'building_passage') or num(t.get('layer'), 0) < 0 or t.get('area') == 'yes': continue
    if k == 'service' and t.get('service') in ('parking_aisle', 'drive-through'): continue
    c = coords(w)
    if len(c) < 2: continue
    lanes = num(t.get('lanes'))
    wd = num(t.get('width')) or (lanes * 3.2 + (4.8 if k in ('primary', 'secondary', 'tertiary', 'residential') else 0) if lanes else ROADW[k])
    wd = float(np.clip(wd, 4.0, 30.0))
    roads.append({'id': w['id'], 'k': k, 'line': LineString(c), 'w': wd, 'lanes': int(lanes) if lanes else max(1, int(round((wd - (4.8 if k in ('primary', 'secondary', 'tertiary', 'residential') else 0)) / 3.3))),
                  'oneway': t.get('oneway') in ('yes', '1', '-1') or k in ('motorway',), 'nodes': w['nodes'], 'name': t.get('name', ''), 'bridge': t.get('bridge') == 'yes'})
log('roads', len(roads))
ROAD = unary_union([r['line'].buffer(r['w'] / 2, cap_style='flat', join_style='round', quad_segs=3) for r in roads])
# junction areas get round corners: every node where roads meet gets a disc as wide as its widest road
deg = {}
for r in roads:
    for i, nid in enumerate(r['nodes']):
        deg.setdefault(nid, []).append((r, i))
junc = []
for nid, lst in deg.items():
    if len(lst) >= 2 and (len(lst) >= 3 or any(0 < i < len(rr['nodes']) - 1 for rr, i in lst)):
        n = NODES.get(nid)
        if n: junc.append((nid, proj(n['lat'], n['lon']), lst))
ROAD = unary_union([ROAD] + [Point(p).buffer(max(rr['w'] for rr, i in lst) / 2 + 1.5, quad_segs=4) for nid, p, lst in junc if len(lst) >= 2]).intersection(LAND)
ROAD = ROAD.buffer(0)
log('roadway km2', round(ROAD.area / 1e6, 3))

# ------------------------------------------------------------------ parks, plazas, paths
GREEN_KEYS = [('leisure', 'park'), ('leisure', 'garden'), ('leisure', 'playground'), ('landuse', 'grass'), ('landuse', 'flowerbed'), ('landuse', 'greenery'), ('natural', 'wood'), ('natural', 'scrub'),
              ('natural', 'grassland'), ('landuse', 'forest'), ('landuse', 'recreation_ground'), ('landuse', 'meadow')]
WOODS = [('natural', 'wood'), ('landuse', 'forest'), ('natural', 'scrub')]
green, woods = [], []
for w in sw.values():
    t = w.get('tags', {})
    if t.get('name') == 'The High Line' or t.get('layer') in ('1', '2', '3'): continue
    if any(t.get(a) == b for a, b in GREEN_KEYS):
        p = way_poly(w)
        if p: green.append(p); (woods.append(p) if any(t.get(a) == b for a, b in WOODS) else None)
for r in sr:
    t = r.get('tags', {})
    if t.get('name') == 'The High Line': continue
    if any(t.get(a) == b for a, b in GREEN_KEYS):
        p = rel_poly(r, sw)
        if p: green.append(p)
paths = [LineString(coords(w)).buffer(1.3 if w['tags'].get('highway') in ('footway', 'path', 'cycleway', 'bridleway') else 2.5, cap_style='round', quad_segs=2)
         for w in sw.values() if w.get('tags', {}).get('highway') in ('footway', 'path', 'cycleway', 'bridleway', 'pedestrian', 'steps') and len(coords(w)) >= 2 and w['tags'].get('tunnel') != 'yes']
GREEN = unary_union(green).intersection(LAND).difference(ROAD).buffer(0) if green else Polygon()
WOOD = unary_union(woods).intersection(GREEN).buffer(0) if woods else Polygon()
PATHS = unary_union(paths).intersection(GREEN).buffer(0) if paths else Polygon()
GREEN = GREEN.difference(PATHS).buffer(0)
log('green km2', round(GREEN.area / 1e6, 3))

# ------------------------------------------------------------------ buildings
def colour(s):
    if not s: return None
    s = s.strip().lower()
    named = {'white': (0.86, 0.85, 0.82), 'grey': (0.55, 0.55, 0.55), 'gray': (0.55, 0.55, 0.55), 'black': (0.12, 0.12, 0.13), 'brown': (0.45, 0.3, 0.22), 'red': (0.55, 0.2, 0.15),
             'beige': (0.8, 0.74, 0.62), 'tan': (0.74, 0.62, 0.48), 'yellow': (0.85, 0.75, 0.4), 'blue': (0.3, 0.42, 0.6), 'silver': (0.7, 0.72, 0.75), 'green': (0.35, 0.45, 0.35),
             'darkgray': (0.3, 0.3, 0.32), 'darkgrey': (0.3, 0.3, 0.32), 'lightgray': (0.75, 0.75, 0.75), 'lightgrey': (0.75, 0.75, 0.75), 'orange': (0.75, 0.45, 0.25), 'pink': (0.8, 0.6, 0.6)}
    if s in named: return named[s]
    if s.startswith('#') and len(s) in (4, 7):
        s = s[1:]; s = ''.join(c * 2 for c in s) if len(s) == 3 else s
        try: return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))
        except Exception: return None
    return None
MATS = {'glass': 'glass', 'brick': 'brick', 'stone': 'stone', 'limestone': 'stone', 'sandstone': 'stone', 'granite': 'stone', 'marble': 'stone', 'concrete': 'concrete', 'metal': 'metal',
        'steel': 'metal', 'plaster': 'concrete', 'cement_block': 'concrete', 'wood': 'brick', 'mirror': 'glass'}
blist = []
def add_b(id_, g, t, part):
    for p in polys(g):
        if p.area < 4: continue
        blist.append({'id': id_, 'poly': p, 't': t, 'part': part})
for w in bw.values():
    t = w.get('tags', {})
    if 'building' not in t and 'building:part' not in t: continue
    if t.get('building') in ('no', 'roof', 'construction') and 'building:part' not in t: continue
    if num(t.get('layer'), 0) < 0 or t.get('location') == 'underground': continue
    p = way_poly(w)
    if p: add_b(w['id'], p, t, 'building:part' in t)
for r in br:
    t = r.get('tags', {})
    if 'building' not in t and 'building:part' not in t: continue
    p = rel_poly(r, bw)
    if p: add_b('r' + str(r['id']), p, t, 'building:part' in t)
parts = [b for b in blist if b['part']]; outl = [b for b in blist if not b['part']]
ptree = shapely.STRtree([b['poly'].representative_point() for b in parts]) if parts else None
keep = []
for b in outl:
    hit = ptree.query(b['poly'], predicate='contains') if ptree is not None else []
    if len(hit) and sum(parts[i]['poly'].area for i in hit) > b['poly'].area * 0.4: continue      # drawn by its parts
    keep.append(b)
blds = keep + parts
LANDB = shapely.prepared.prep(LAND.buffer(30))
blds = [b for b in blds if LANDB.intersects(b['poly'])]
log('buildings', len(blds), 'outlines kept', len(keep), 'parts', len(parts))
for b in blds:
    t = b['t']; p = b['poly']
    lv = num(t.get('building:levels')); h = num(t.get('height')) or (lv * 3.4 + 1.0 if lv else None)
    if not h:
        a = p.area; h = 12.0 + 10.0 * H(b['id'], 'h') if a < 400 else 18.0 + 20 * H(b['id'], 'h')
    mh = num(t.get('min_height')) or (num(t.get('building:min_level'), 0) * 3.4)
    rh = num(t.get('roof:height'), 0) or 0
    shape = t.get('roof:shape', 'flat')
    if shape not in ('flat', 'pyramidal', 'dome', 'hipped', 'gabled', 'skillion', 'onion', 'cone'): shape = 'flat'
    if shape in ('hipped', 'gabled', 'skillion') and not rh: rh = min(3.0, h * 0.15)
    if shape in ('pyramidal', 'cone') and not rh: rh = min(h * 0.3, math.sqrt(p.area) * 0.6)
    if shape in ('dome', 'onion') and not rh: rh = math.sqrt(p.area / math.pi)
    rh = min(rh, h - mh - 0.5) if h - mh > 1 else 0
    mat = MATS.get((t.get('building:material') or t.get('building:facade:material') or '').lower())
    hh = H(b['id'], 's')
    if not mat:
        if h > 120: mat = 'glass' if hh < 0.65 else 'stone'
        elif h > 60: mat = 'glass' if hh < 0.4 else 'stone' if hh < 0.8 else 'concrete'
        elif h > 20: mat = 'stone' if hh < 0.42 else 'brick' if hh < 0.85 else 'concrete'
        else: mat = 'brick' if hh < 0.7 else 'stone' if hh < 0.9 else 'concrete'
    if mat == 'metal': mat = 'glass'
    col = colour(t.get('building:colour'))
    if not col:
        r2 = H(b['id'], 'c')
        col = {'glass': [(0.42, 0.52, 0.6), (0.3, 0.38, 0.45), (0.52, 0.58, 0.6), (0.36, 0.44, 0.42)][int(r2 * 4)],
               'stone': [(0.78, 0.74, 0.66), (0.7, 0.66, 0.58), (0.84, 0.82, 0.76), (0.62, 0.58, 0.52)][int(r2 * 4)],
               'brick': [(0.52, 0.27, 0.2), (0.6, 0.36, 0.26), (0.45, 0.24, 0.19), (0.68, 0.5, 0.38)][int(r2 * 4)],
               'concrete': [(0.66, 0.66, 0.64), (0.58, 0.58, 0.57), (0.74, 0.72, 0.68), (0.5, 0.5, 0.5)][int(r2 * 4)]}[mat]
    rc = colour(t.get('roof:colour'))
    b.update(h=h, mh=mh, rh=rh, shape=shape, mat=mat, col=col, rcol=rc, seed=H(b['id'], 'w'))
# landmarks: made in OREZ Forge as whole models and stood on their real spot; the map's own outlines there are taken out
LANDMARKS = [   # name, lat, lon, footprint radius m, heading (degrees, the model's front from north, clockwise)
    ('empire_state', 40.748440, -73.985664, 60, 29), ('chrysler', 40.751652, -73.975311, 40, 29),
    ('one_wtc', 40.712742, -74.013382, 50, 0), ('statue_of_liberty', 40.689247, -74.044502, 45, 135),
    ('flatiron', 40.741061, -73.989699, 30, 29), ('bridge_tower', 40.707400, -73.999400, 30, 132),
    ('bridge_tower', 40.704100, -73.993100, 30, 132)]
LM = []
if os.path.isfile(f'{DATA}/bbox.json') and json.load(open(f'{DATA}/bbox.json')).get('landmarks') is False:
    LANDMARKS = []                                   # our own city (citygen.py): no New York landmarks
for nm, la, lo, r_, hd in LANDMARKS:
    x_, y_ = proj(la, lo)
    if not WORLD.contains(Point(x_, y_)): continue
    LM.append({'name': nm, 'x': round(x_, 2), 'y': round(y_, 2), 'r': r_, 'heading': hd})
if LM:
    cut = [Point(l['x'], l['y']).buffer(l['r']) for l in LM]
    n0 = len(blds)
    blds = [b for b in blds if not any(c.intersects(b['poly'].representative_point()) for c in cut)]
    log('landmarks', [l['name'] for l in LM], 'replace', n0 - len(blds), 'map outlines')
BTREE = shapely.STRtree([b['poly'] for b in blds])

def write_far(path, TB, ox, oy):
    """The tile's skyline for distance: its taller buildings as plain coloured blocks (outline simplified, flat roof),
    written straight as a small glb. The game shows it while the tile itself is not loaded."""
    import struct
    P, N, Cc, I = [], [], [], []
    for k in BTREE.query(TB):
        b = blds[k]
        if not TB.contains(b['poly'].representative_point()): continue
        if b['h'] < 22 and b['poly'].area < 900: continue
        g = b['poly'].simplify(3.0, preserve_topology=True)
        if g.is_empty or g.geom_type != 'Polygon': continue
        ring = list(g.exterior.coords)[:-1]
        if len(ring) < 3: continue
        if not g.exterior.is_ccw: ring = ring[::-1]
        c = g.representative_point(); zg = float(ground(c.x, c.y)); z0 = zg + b['mh']; z1 = zg + b['h']
        col = list(b['col'])
        for a_, b_ in zip(ring, ring[1:] + ring[:1]):
            ex, ey = b_[0] - a_[0], b_[1] - a_[1]; L = math.hypot(ex, ey)
            if L < 0.5: continue
            nx, ny = ey / L, -ex / L
            base = len(P)
            for (x, y, z) in ((a_[0], a_[1], z0), (b_[0], b_[1], z0), (b_[0], b_[1], z1), (a_[0], a_[1], z1)):
                P.append((x - ox, z, -(y - oy))); N.append((nx, 0.0, -ny)); Cc.append(col)
            I += [base, base + 1, base + 2, base, base + 2, base + 3]
        flat = np.array(ring, np.float64)
        tri = earcut.triangulate_float64(flat, np.array([len(ring)], np.uint32))
        base = len(P)
        for (x, y) in ring:
            P.append((x - ox, z1, -(y - oy))); N.append((0.0, 1.0, 0.0)); Cc.append([v * 0.8 for v in col])
        I += [base + int(i) for i in tri]
    if not I:
        return
    Pa = np.array(P, np.float32); Na = np.array(N, np.float32); Ca = np.array(Cc, np.float32); Ia = np.array(I, np.uint32)
    # every roof triangle faces up and every wall out: make the winding agree with the normals
    tri = Ia.reshape(-1, 3); v0, v1, v2 = Pa[tri[:, 0]], Pa[tri[:, 1]], Pa[tri[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0); flip = (fn * Na[tri[:, 0]]).sum(1) < 0
    tri[flip] = tri[flip][:, ::-1]; Ia = tri.ravel().astype(np.uint32)
    blobs = [Pa.tobytes(), Na.tobytes(), Ca.tobytes(), Ia.tobytes()]
    offs, buf = [], b''
    for bl in blobs:
        offs.append(len(buf)); buf += bl + b'\0' * ((4 - len(bl) % 4) % 4)
    js = {'asset': {'version': '2.0', 'generator': 'Lumen City far skyline'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
          'nodes': [{'mesh': 0, 'name': 'Far'}],
          'materials': [{'name': 'Far', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 0.9}}],
          'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'COLOR_0': 2}, 'indices': 3, 'material': 0}]}],
          'buffers': [{'byteLength': len(buf)}],
          'bufferViews': [{'buffer': 0, 'byteOffset': offs[i], 'byteLength': len(blobs[i]), **({'target': 34963} if i == 3 else {'target': 34962})} for i in range(4)],
          'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(Pa), 'type': 'VEC3', 'min': Pa.min(0).tolist(), 'max': Pa.max(0).tolist()},
                        {'bufferView': 1, 'componentType': 5126, 'count': len(Na), 'type': 'VEC3'},
                        {'bufferView': 2, 'componentType': 5126, 'count': len(Ca), 'type': 'VEC3'},
                        {'bufferView': 3, 'componentType': 5125, 'count': len(Ia), 'type': 'SCALAR'}]}
    jb = json.dumps(js).encode(); jb += b' ' * ((4 - len(jb) % 4) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(buf)) + struct.pack('<II', len(jb), 0x4E4F534A) + jb + struct.pack('<II', len(buf), 0x004E4942) + buf
    open(path, 'wb').write(out)
BUILT = unary_union([b['poly'] for b in blds if b['mh'] < 1.0])

# ------------------------------------------------------------------ mesh helpers
class Mesh:
    def __init__(s): s.P = []; s.N = []; s.UV = []; s.C = []; s.I = []; s.n = 0
    def add(s, P, N, UV, C, I):
        P = np.asarray(P, np.float32)
        if not len(P): return
        s.P.append(P); s.N.append(np.asarray(N, np.float32)); s.UV.append(np.asarray(UV, np.float32)); s.C.append(np.asarray(C, np.float32)); s.I.append(np.asarray(I, np.int64) + s.n); s.n += len(P)
    def arrays(s):
        if not s.P: return None
        return np.concatenate(s.P), np.concatenate(s.N), np.concatenate(s.UV), np.concatenate(s.C), np.concatenate(s.I).astype(np.uint32)
def tri_poly(p):
    rings = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in p.interiors]
    rings = [r for r in rings if len(r) >= 3]
    if not rings: return None, None
    V = np.concatenate(rings); ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    try: I = earcut.triangulate_float64(V.astype(np.float64), ends).reshape(-1, 3)
    except Exception: return None, None
    return V, I
def refine(V, I, maxe):
    # split triangles until no edge is longer than maxe (so the ground follows the land)
    V = [tuple(v) for v in V]; tris = [tuple(t) for t in I]; mid = {}
    def m(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in mid: mid[k] = len(V); V.append(((V[a][0] + V[b][0]) / 2, (V[a][1] + V[b][1]) / 2))
        return mid[k]
    out = []; stack = tris
    for _ in range(12):
        nxt = []
        for a, b, c in stack:
            la = (V[b][0] - V[c][0]) ** 2 + (V[b][1] - V[c][1]) ** 2; lb = (V[a][0] - V[c][0]) ** 2 + (V[a][1] - V[c][1]) ** 2; lc = (V[a][0] - V[b][0]) ** 2 + (V[a][1] - V[b][1]) ** 2
            L = max(la, lb, lc)
            if L <= maxe * maxe: out.append((a, b, c)); continue
            if L == la: d = m(b, c); nxt += [(a, b, d), (a, d, c)]
            elif L == lb: d = m(a, c); nxt += [(a, b, d), (d, b, c)]
            else: d = m(a, b); nxt += [(a, d, c), (d, b, c)]
        stack = nxt
        if not stack: break
    out += stack
    return np.asarray(V), np.asarray(out)
def flat_layer(mesh, g, off, ox, oy, col=(1, 1, 1, 1), maxe=9.0, uvs=1.0, zfun=None):
    for p in polys(g):
        if p.area < 0.05: continue
        V, I = tri_poly(p)
        if V is None or not len(I): continue
        V, I = refine(V, I, maxe)
        z = (zfun(V[:, 0], V[:, 1]) if zfun else ground(V[:, 0], V[:, 1])) + off
        P = np.column_stack([V[:, 0] - ox, V[:, 1] - oy, z])
        # counter-clockwise from above (earcut keeps the ring's winding: fix per triangle)
        a, b, c = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]; cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        I = np.where((cr < 0)[:, None], I[:, [0, 2, 1]], I)
        N = np.tile([0, 0, 1], (len(P), 1)); UV = V * uvs; C = np.tile(col, (len(P), 1))
        mesh.add(P, N, UV, C, I)
def wall_strip(mesh, ring, z0f, z1f, ox, oy, col, outward=True, uv0=0.0, vref=None):
    # vertical quads along a ring (z0f, z1f: arrays or callables of (x, y))
    R = np.asarray(ring.coords)
    if len(R) < 2: return
    L = np.hypot(np.diff(R[:, 0]), np.diff(R[:, 1])); keep = L > 0.02
    A = R[:-1][keep]; B = R[1:][keep]; L = L[keep]
    if not len(A): return
    za0 = z0f(A[:, 0], A[:, 1]); zb0 = z0f(B[:, 0], B[:, 1]); za1 = z1f(A[:, 0], A[:, 1]); zb1 = z1f(B[:, 0], B[:, 1])
    u0 = uv0 + np.concatenate([[0], np.cumsum(L)[:-1]]); u1 = u0 + L
    d = (B - A) / L[:, None]; n = np.column_stack([d[:, 1], -d[:, 0], np.zeros(len(d))])
    if not outward: n = -n
    k = len(A); P = np.zeros((k * 4, 3)); P[0::4, :2] = A; P[1::4, :2] = B; P[2::4, :2] = B; P[3::4, :2] = A
    P[0::4, 2] = za0; P[1::4, 2] = zb0; P[2::4, 2] = zb1; P[3::4, 2] = za1; P[:, 0] -= ox; P[:, 1] -= oy
    vr = vref if vref is not None else 0
    UV = np.zeros((k * 4, 2)); UV[0::4] = np.column_stack([u0, za0 - vr]); UV[1::4] = np.column_stack([u1, zb0 - vr]); UV[2::4] = np.column_stack([u1, zb1 - vr]); UV[3::4] = np.column_stack([u0, za1 - vr])
    N = np.repeat(n, 4, axis=0); C = np.tile(col, (k * 4, 1))
    base = np.arange(k) * 4
    I = np.column_stack([base, base + 1, base + 2, base, base + 2, base + 3]).reshape(-1, 3) if outward else np.column_stack([base, base + 2, base + 1, base, base + 3, base + 2]).reshape(-1, 3)
    mesh.add(P, N, UV, C, I)
def add_box(mesh, O, ex, en, a, b, col, inward=False):
    # an axis-aligned box in a local frame (origin O, ex along the wall, en into the building, z up); a, b: (x, n, z) corners.
    # inward=True turns the faces inside (rooms you stand in). UVs in metres.
    x0, n0, z0 = a; x1, n1, z1 = b
    def P(x, n, z): q = O + ex * x + en * n; return (q[0], q[1], z)
    C = [P(x0, n0, z0), P(x1, n0, z0), P(x1, n1, z0), P(x0, n1, z0), P(x0, n0, z1), P(x1, n0, z1), P(x1, n1, z1), P(x0, n1, z1)]
    ex3 = np.array([ex[0], ex[1], 0.0]); en3 = np.array([en[0], en[1], 0.0])
    faces = [((0, 1, 5, 4), -en3, (x1 - x0, z1 - z0)), ((2, 3, 7, 6), en3, (x1 - x0, z1 - z0)), ((3, 0, 4, 7), -ex3, (n1 - n0, z1 - z0)),
             ((1, 2, 6, 5), ex3, (n1 - n0, z1 - z0)), ((4, 5, 6, 7), np.array([0, 0, 1.0]), (x1 - x0, n1 - n0)), ((3, 2, 1, 0), np.array([0, 0, -1.0]), (x1 - x0, n1 - n0))]
    for idx, nrm, (su, sv) in faces:
        Pq = np.array([C[i] for i in idx], float)
        N = np.tile(-nrm if inward else nrm, (4, 1))
        UV = np.array([[0, 0], [su, 0], [su, sv], [0, sv]], float)
        I = np.array([[0, 2, 1], [0, 3, 2]]) if inward else np.array([[0, 1, 2], [0, 2, 3]])
        mesh.add(Pq, N, UV, np.tile(col, (4, 1)), I)
def add_flight(mesh, O, ex, en, x0, x1, n0, tread, z0, rise, k):
    # a flight of k steps as one stepped profile swept across (x0..x1): treads and risers on top, a sloped soffit under
    def P(x, n, z): q = O + ex * x + en * n; return (q[0], q[1], z)
    prof = [(n0, z0 - 0.18)]
    for i in range(k): prof += [(n0 + i * tread, z0 + (i + 1) * rise), (n0 + (i + 1) * tread, z0 + (i + 1) * rise)]
    prof += [(n0 + k * tread, z0 + k * rise - 0.18)]
    m = len(prof)
    V = [P(x0, n, z) for n, z in prof] + [P(x1, n, z) for n, z in prof]
    I = []
    for i in range(m):
        j = (i + 1) % m; I += [[i, j, m + j], [i, m + j, m + i]]
    for i in range(1, m - 1): I += [[0, i + 1, i], [m, m + i, m + i + 1]]
    V = np.array(V, float); C = np.ones((len(V), 4)) * 0.85
    UV = np.column_stack([V[:, 0] * 0 + np.array([n for n, z in prof] * 2), V[:, 2]])
    mesh.add(V, np.tile([0, 0, 1.0], (len(V), 1)), UV, C, np.array(I))
def add_ramp(mesh, O, ex, en, x0, x1, n0, n1, z0, z1):
    # a sloped quad (collision only: the stairs' visible steps are too tall a step for a capsule to climb)
    def P(x, n, z): q = O + ex * x + en * n; return (q[0], q[1], z)
    Pq = np.array([P(x0, n0, z0), P(x1, n0, z0), P(x1, n1, z1), P(x0, n1, z1)], float)
    mesh.add(Pq, np.tile([0, 0, 1.0], (4, 1)), np.zeros((4, 2)), np.ones((4, 4)), np.array([[0, 1, 2], [0, 2, 3]]))
def orient(p, ccw=True):
    return shapely.geometry.polygon.orient(p, 1.0 if ccw else -1.0)

# ------------------------------------------------------------------ walk-in buildings: a street door, a lobby, a stair core to the roof
OPEN = {}                    # building index -> dict(edge index, door centre, frame, floors...)
ROADp0 = shapely.prepared.prep(ROAD)
for bi, b in enumerate(blds):
    if b['mh'] > 1.0 or b['mat'] == 'glass' or not (9.0 < b['h'] < 40.0): continue
    if H(b['id'], 'open') > 0.12: continue
    p = orient(b['poly'], True); ring = np.asarray(p.exterior.coords)
    for ei, (A, Bp) in enumerate(zip(ring[:-1], ring[1:])):
        L = float(np.hypot(*(Bp - A)))
        if L < 7.0: continue
        d = (Bp - A) / L; n_ = np.array([d[1], -d[0]]); t0 = L * (0.25 + 0.5 * H(b['id'], f'do{ei}'))
        mid = A + d * t0
        if not any(ROADp0.contains(Point(*(mid + n_ * dd))) for dd in (3.0, 6.0, 9.0)): continue
        en = -n_                                         # into the building
        # lobby 4.4 wide x 6 deep, then the stair core 2.8 x 5.6 behind it
        corners = [mid + d * x + en * y for x, y in ((-2.4, 0.3), (2.4, 0.3), (2.4, 12.2), (-2.4, 12.2))]
        if not p.buffer(-0.2).contains(Polygon(corners)): continue
        floors = max(2, int((b['h'] - b['rh'] - 1.0) / 3.4))
        OPEN[bi] = dict(edge=ei, t0=t0, O=mid, ex=d, en=en, floors=floors, locked=H(b['id'], 'lock') < 0.35)
        break
log('walk-in buildings', len(OPEN))
# ------------------------------------------------------------------ per-tile build
props = {'water_tower': [], 'hvac': [], 'tree': [], 'lamp': [], 'traffic_light': [], 'hydrant': [], 'door': []}
manifest = {'origin': {'lat': LAT0, 'lon': LON0}, 'tile': TILE, 'nx': NX, 'ny': NY, 'xa': XA, 'ya': YA, 'tiles': [], 'props': props,
            'credits': 'Map data (c) OpenStreetMap contributors (ODbL). Elevation: Mapzen Terrarium / USGS 3DEP.',
            'landmarks': [{**l, 'z': round(float(ground(l['x'], l['y'])), 2)} for l in LM]}
WATER = WORLD.difference(LAND).buffer(0)
landB = LAND.boundary
def bed(x, y):     # river bed: shelves down from the shore
    d = shapely.distance(shapely.points(np.column_stack([x, y])), landB)
    return np.maximum(-14.0, -4.5 - d * 0.5)
FACADE = {'glass': 'Facade_Glass', 'stone': 'Facade_Stone', 'brick': 'Facade_Brick', 'concrete': 'Facade_Concrete'}
# ------------------------------------------------------------------ facade kit placements (tools/city/facade_kit.py)
# Same grid as the facade shader: window cell c spans u in [c*bw, (c+1)*bw] along the ring, floor f spans v in [f*fh, (f+1)*fh]
# above the building's ground reference. A module goes where a whole window fits on one straight wall above the shop floor.
KSTYLE = {'stone': dict(fh=3.6, bw=1.9, ww=0.52, wh=0.56, y0=0.28, nv=2), 'brick': dict(fh=3.2, bw=2.2, ww=0.46, wh=0.56, y0=0.28, nv=3),
          'concrete': dict(fh=3.5, bw=2.5, ww=0.6, wh=0.5, y0=0.28, nv=1)}
FAC_KINDS = ['win_brick_0', 'win_brick_1', 'win_brick_2', 'win_stone_0', 'win_stone_1', 'win_concrete_0', 'ac_unit', 'cornice_0', 'cornice_1', 'belt_0', 'belt_1']
KIT_MAXV = 45.0                  # above this the facade shader's painted windows are enough
def street_facing(A, Bp, out):
    mid = (A + Bp) / 2
    return any(ROADp0.contains(Point(*(mid + out * dd))) for dd in (3.0, 7.0, 12.0, 18.0))
def place_facade(F, R, uv0, zlo, ztop, gref, st, b, rng):
    S = KSTYLE[st]; fh, bw = S['fh'], S['bw']; w = S['ww'] * bw; h = S['wh'] * fh; y0 = S['y0'] * fh
    shopH = 3.8 if st == 'brick' else 4.6
    kind = f"win_{st}_{int(H(b['id'], 'wv') * S['nv']) % S['nv']}"
    u = uv0; n = 0
    R = np.asarray(R)
    for A, Bp in zip(R[:-1], R[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 0.02: continue
        d = (Bp - A) / L; out = np.array([d[1], -d[0]]); yaw = -math.atan2(out[0], out[1])
        if L < w + 0.6 or not street_facing(A, Bp, out): u += L; continue
        for c in range(int(u // bw) - 1, int((u + L) // bw) + 2):
            xc = (c + 0.5) * bw
            if xc - w / 2 - 0.25 < u or xc + w / 2 + 0.25 > u + L: continue
            P = A + d * (xc - u)
            for fl in range(0, int((ztop - gref) / fh) + 1):
                vb = fl * fh + y0
                if vb < shopH or vb + h > KIT_MAXV or gref + vb + h + 0.35 > ztop or gref + vb < zlo + 0.3: continue
                z = gref + vb; sd = float(rng.random())
                F[kind].append((P[0], z, -P[1], yaw, 1.0, sd)); n += 1
                if st != 'stone' and sd < 0.11:
                    off = (rng.random() - 0.5) * (w - 0.7); Q = P + d * off
                    F['ac_unit'].append((Q[0], z + 0.02, -Q[1], yaw, 1.0, sd))
        u += L
    return n
def place_band(F, kind, R, z):
    # a moulding run along the wall in 1 m pieces (the last piece of each wall stretched to fit)
    R = np.asarray(R)
    for A, Bp in zip(R[:-1], R[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 0.5: continue
        d = (Bp - A) / L; out = np.array([d[1], -d[0]]); yaw = -math.atan2(out[0], out[1])
        if not street_facing(A, Bp, out): continue
        k = max(1, int(round(L / 2.0))); sx = L / k
        for i in range(k):
            P = A + d * (i * sx)
            F[kind].append((P[0], z, -P[1], yaw, sx, 0.0))
def write_fac(path, F):
    import struct
    with open(path, 'wb') as f:
        f.write(b'FAC1'); f.write(struct.pack('<I', len(FAC_KINDS)))
        for k in FAC_KINDS:
            a = np.asarray(F[k], np.float32).reshape(-1, 6)
            nb = k.encode(); f.write(struct.pack('<I', len(nb))); f.write(nb); f.write(struct.pack('<I', len(a))); f.write(a.tobytes())
FAC_TOTAL = {k: 0 for k in FAC_KINDS}

import pickle
CKPT = f'{OUT}/stage1.pkl'
RESUMED = os.environ.get('RESUME') == '1' and os.path.isfile(CKPT)
if RESUMED:
    _c = pickle.load(open(CKPT, 'rb')); props.update(_c['props']); manifest['tiles'] = _c['tiles']; FAC_TOTAL = _c['fac']
    log('resumed after the tile pass', len(manifest['tiles']), 'tiles')
else:
    done_b = set()
    for ti in range(NX):
        for tj in range(NY):
            x0, y0 = XA + ti * TILE, YA + tj * TILE; TB = box(x0, y0, x0 + TILE, y0 + TILE); ox, oy = x0, y0
            F = {k: [] for k in FAC_KINDS}
            M = {k: Mesh() for k in ['Asphalt', 'Sidewalk', 'Lot', 'Grass', 'Path', 'Curb', 'Paint', 'Riverbed', 'Roof', 'Trim', 'Facade_Glass', 'Facade_Stone', 'Facade_Brick', 'Facade_Concrete', 'Interior', 'IntFloor', 'Stairs', 'Landing', 'Ramp']}
            land = LAND.intersection(TB)
            if not land.is_empty:
                road = ROAD.intersection(TB); grn = GREEN.intersection(TB); pth = PATHS.intersection(TB)
                rest = land.difference(road).difference(grn).difference(pth).buffer(0)
                near = road.buffer(9.0, quad_segs=2)
                walk = rest.intersection(near).buffer(0)                 # sidewalks: the paved strip along every street
                lot = rest.difference(near).buffer(0)                    # away from streets: yards, lots, waterfront ground
                flat_layer(M['Lot'], lot, 0.15, ox, oy, uvs=0.25, maxe=30.0)
                flat_layer(M['Asphalt'], road, 0.0, ox, oy, uvs=0.25, maxe=28.0)
                flat_layer(M['Sidewalk'], walk, 0.15, ox, oy, uvs=0.5, maxe=30.0)
                flat_layer(M['Grass'], grn, 0.15, ox, oy, uvs=0.25, maxe=24.0)
                flat_layer(M['Path'], pth, 0.17, ox, oy, uvs=0.5, maxe=30.0)
                # curbs: every edge between the roadway and the raised ground
                for p in polys(land.difference(road).buffer(0)):
                    for ring in [p.exterior] + list(p.interiors):
                        seg = ring.intersection(road.buffer(0.05))
                        for ls in ([seg] if isinstance(seg, LineString) else list(getattr(seg, 'geoms', []))):
                            if isinstance(ls, LineString) and ls.length > 0.1:
                                # walls face the road: orient so the raised side is on the left
                                q = orient(p, True); outward = True
                                wall_strip(M['Curb'], ls if ring is p.exterior else ls, lambda x, y: ground(x, y) - 0.02, lambda x, y: ground(x, y) + 0.15, ox, oy, (1, 1, 1, 1), outward=(ring is p.exterior) == q.exterior.is_ccw)
            # bulkhead along the shore: a concrete wall from the ground down into the river
            if not land.is_empty:
                for p in polys(land):
                    p = orient(p, True)
                    for ring in [p.exterior] + list(p.interiors):
                        seg = ring.difference(TB.exterior.buffer(0.01)) if False else ring
                        if not seg.intersects(WATER.buffer(1.0)): continue
                        part = seg.intersection(WATER.buffer(1.0))
                        for ls in ([part] if isinstance(part, LineString) else list(getattr(part, 'geoms', []))):
                            if isinstance(ls, LineString) and ls.length > 0.5:
                                wall_strip(M['Curb'], ls, lambda x, y: np.full(len(x), -6.0), lambda x, y: ground(x, y) + 0.15, ox, oy, (1, 1, 1, 1), outward=(ring is p.exterior))
            wat = WATER.intersection(TB)
            if not wat.is_empty: flat_layer(M['Riverbed'], wat, 0.0, ox, oy, maxe=60.0, uvs=0.1, zfun=bed)
            # buildings whose footprint centre is in this tile
            for idx in BTREE.query(TB):
                b = blds[idx]
                if idx in done_b: continue
                c = b['poly'].representative_point()
                if not TB.contains(c) and not (TB.boundary.contains(c)): continue
                done_b.add(idx)
                p = orient(b['poly'], True)
                ext = np.asarray(p.exterior.coords)
                gref = float(np.min(ground(ext[:, 0], ext[:, 1])))
                base = gref - 0.6 if b['mh'] < 0.5 else gref + b['mh']
                top = gref + b['h'] - b['rh']
                if top - base < 0.5: continue
                col = (*b['col'], b['seed'])
                FM = M[FACADE[b['mat']]]
                flatroof = b['shape'] == 'flat' or b['rh'] < 0.3
                para = 1.0 if flatroof and b['h'] > 6 else 0.0
                OB = OPEN.get(idx)
                kst = b['mat'] if b['mat'] in KSTYLE else None
                krng = np.random.default_rng(int(H(b['id'], 'k') * 1e9))
                if kst in ('brick', 'stone') and flatroof and b['h'] < 40.0 and top - base > 6.0:
                    ext_r = np.asarray(p.exterior.coords)
                    place_band(F, 'cornice_0' if kst == 'brick' else 'cornice_1', ext_r, top + para - 1.06)
                    if base < gref + 1.0: place_band(F, 'belt_0' if H(b['id'], 'belt') < 0.6 else 'belt_1', ext_r, gref + (3.8 if kst == 'brick' else 4.6) - 0.25)
                for ring, outw in [(p.exterior, True)] + [(r, False) for r in p.interiors]:
                    if OB is not None and outw:          # (a fresh p.exterior is a new object: "is" never matched)
                        # the door edge in three pieces: left of the door, right of it, and the wall above it
                        R = np.asarray(ring.coords); e = OB['edge']; A, Bp = R[e], R[e + 1]; dd = OB['ex']; t0 = OB['t0']
                        rest = LineString(np.vstack([R[e + 1:], R[1:e + 1]]))
                        wall_strip(FM, rest, lambda x, y, z=base: np.full(len(x), z), lambda x, y, z=top + para: np.full(len(x), z), ox, oy, col, outward=True, vref=gref)
                        if kst is not None: place_facade(F, rest.coords, 0.0, base, top, gref, kst, b, krng)
                        for seg, zlo in ((LineString([A, A + dd * (t0 - 0.85)]), base), (LineString([A + dd * (t0 + 0.85), Bp]), base), (LineString([A + dd * (t0 - 0.85), A + dd * (t0 + 0.85)]), gref + 2.7)):
                            wall_strip(FM, seg, lambda x, y, z=zlo: np.full(len(x), z), lambda x, y, z=top + para: np.full(len(x), z), ox, oy, col, outward=True, vref=gref,
                                       uv0=float(np.linalg.norm(np.asarray(seg.coords)[0] - A)) + float(np.sum(np.hypot(np.diff(R[:e + 1, 0]), np.diff(R[:e + 1, 1])))))
                            if kst is not None: place_facade(F, seg.coords, float(np.linalg.norm(np.asarray(seg.coords)[0] - A)) + float(np.sum(np.hypot(np.diff(R[:e + 1, 0]), np.diff(R[:e + 1, 1])))), zlo, top, gref, kst, b, krng)
                        continue
                    wall_strip(FM, ring, lambda x, y, z=base: np.full(len(x), z), lambda x, y, z=top + para: np.full(len(x), z), ox, oy, col, outward=outw, vref=gref)
                    if outw and kst is not None: place_facade(F, ring.coords, 0.0, base, top, gref, kst, b, krng)
                if OB is not None:
                    O = OB['O'] - np.array([ox, oy]); ex2 = OB['ex']; en2 = OB['en']; ic = (0.86, 0.84, 0.78, H(b['id'], 'ic'))
                    g0 = gref; fl = OB['floors']; FH = 3.4; topz = top
                    # door frame (jambs and head) and threshold
                    add_box(M['Trim'], O, ex2, en2, (-0.95, -0.05, g0), (-0.8, 0.35, g0 + 2.8), (0.2, 0.2, 0.2, 1)); add_box(M['Trim'], O, ex2, en2, (0.8, -0.05, g0), (0.95, 0.35, g0 + 2.8), (0.2, 0.2, 0.2, 1))
                    add_box(M['Trim'], O, ex2, en2, (-0.95, -0.05, g0 + 2.7), (0.95, 0.35, g0 + 2.85), (0.2, 0.2, 0.2, 1))
                    add_box(M['IntFloor'], O, ex2, en2, (-0.85, -0.1, g0 - 0.3), (0.85, 0.3, g0 + 0.02), ic)
                    # lobby: floor, side walls, back wall with the way into the stair core, ceiling; mailboxes on the left wall
                    IW = M['Interior']
                    add_box(M['IntFloor'], O, ex2, en2, (-2.2, 0.3, g0 - 0.3), (2.2, 6.3, g0 + 0.02), ic)
                    add_box(IW, O, ex2, en2, (-2.35, 0.3, g0), (-2.2, 6.3, g0 + 3.3), ic); add_box(IW, O, ex2, en2, (2.2, 0.3, g0), (2.35, 6.3, g0 + 3.3), ic)
                    add_box(IW, O, ex2, en2, (-2.35, 0.3, g0 + 3.2), (2.35, 6.3, g0 + 3.35), ic)
                    add_box(IW, O, ex2, en2, (-2.2, 6.2, g0), (-1.5, 6.3, g0 + 3.2), ic); add_box(IW, O, ex2, en2, (1.5, 6.2, g0), (2.2, 6.3, g0 + 3.2), ic)
                    add_box(M['Trim'], O, ex2, en2, (-2.2, 2.0, g0 + 0.9), (-2.08, 4.0, g0 + 1.9), (0.45, 0.38, 0.25, 1))
                    # stair core 2.8 x 5.6 behind the lobby, all the way to the roof. Each storey: landing at the front, a flight of 10
                    # steps up the right half to a landing at the back, a flight back down the left half to the next storey's landing.
                    sx0, sx1, sn0, sn1 = -1.4, 1.4, 6.3, 11.9
                    span = topz - g0; fl = max(1, int(round(span / 3.4))); FH = span / fl; rs = FH / 20.0
                    add_box(IW, O, ex2, en2, (sx0 - 0.1, sn0, g0), (sx0, sn1, topz + 2.6), ic); add_box(IW, O, ex2, en2, (sx1, sn0, g0), (sx1 + 0.1, sn1, topz + 2.6), ic)
                    add_box(IW, O, ex2, en2, (sx0 - 0.1, sn1, g0), (sx1 + 0.1, sn1 + 0.1, topz + 2.6), ic)
                    add_box(IW, O, ex2, en2, (sx0 - 0.1, sn0 - 0.1, g0 + 2.6), (sx1 + 0.1, sn0, topz), ic)
                    for f_ in range(fl):
                        z = g0 + f_ * FH
                        add_box(M['Landing'], O, ex2, en2, (sx0, sn0, z - 0.2), (sx1, sn0 + 1.2, z + 0.02), ic)
                        add_flight(M['Stairs'], O, ex2, en2, 0.05, sx1, sn0 + 1.2, 0.28, z, rs, 10)
                        add_box(M['Landing'], O, ex2, en2, (sx0, sn0 + 4.0, z + 10 * rs - 0.2), (sx1, sn1, z + 10 * rs + 0.02), ic)
                        add_flight(M['Stairs'], O, ex2, en2, sx0, -0.05, sn0 + 4.0, -0.28, z + 10 * rs, rs, 10)
                        add_ramp(M['Ramp'], O, ex2, en2, 0.05, sx1, sn0 + 1.2, sn0 + 4.0, z, z + 10 * rs)
                        add_ramp(M['Ramp'], O, ex2, en2, sx0, -0.05, sn0 + 4.0, sn0 + 1.2, z + 10 * rs, z + FH)
                        add_box(IW, O, ex2, en2, (-0.05, sn0 + 1.2, z + 0.3), (0.05, sn0 + 4.0, z + FH), ic)
                    # at the roof: the landing at the front, a rail over the stairwell, and the bulkhead with its doorway
                    add_box(M['Landing'], O, ex2, en2, (sx0, sn0, topz - 0.2), (sx1, sn0 + 1.2, topz + 0.02), ic)
                    add_box(M['Landing'], O, ex2, en2, (0.05, sn0 + 1.15, topz), (sx1, sn0 + 1.25, topz + 1.0), ic)   # rail over the last flight
                    add_box(M['Roof'], O, ex2, en2, (sx0 - 0.2, sn0 - 0.2, topz + 2.6), (sx1 + 0.2, sn1 + 0.2, topz + 2.8), (0.3, 0.3, 0.3, 0.5))
                    for a2, b2 in (((sx0 - 0.2, sn0 - 0.2), (sx0, sn1 + 0.2)), ((sx1, sn0 - 0.2), (sx1 + 0.2, sn1 + 0.2)), ((sx0, sn1), (sx1, sn1 + 0.2))):
                        add_box(FM, O, ex2, en2, (a2[0], a2[1], topz), (b2[0], b2[1], topz + 2.6), col)
                    add_box(FM, O, ex2, en2, (sx0, sn0 - 0.2, topz + 2.2), (sx1, sn0, topz + 2.6), col)
                    gp = OB['O']
                    props['door'].append([round(float(gp[0]), 2), round(float(gp[1]), 2), round(float(g0), 2), round(math.degrees(math.atan2(-en2[0], -en2[1])), 1), 1.6, 1 if OB['locked'] else 0])
                rcol = (*(b['rcol'] or (0.28, 0.28, 0.29)), H(b['id'], 'r'))
                if flatroof:
                    inner = p.buffer(-0.35, join_style='mitre')
                    if OB is not None:
                        hole = Polygon([OB['O'] + OB['ex'] * x + OB['en'] * y for x, y in ((-1.4, 6.3), (1.4, 6.3), (1.4, 11.9), (-1.4, 11.9))])
                        inner = inner.difference(hole) if not inner.is_empty else inner
                        p = p.difference(hole) if para == 0 else p
                    flat_layer(M['Roof'], p if (inner.is_empty or para == 0) else inner, 0, ox, oy, rcol, maxe=1e9, uvs=0.5, zfun=lambda x, y, z=top: np.full(len(x), z))
                    if para and not inner.is_empty:
                        for q in polys(inner):
                            q = orient(q, True)
                            for ring in [q.exterior] + list(q.interiors):
                                wall_strip(M['Trim'], ring, lambda x, y, z=top: np.full(len(x), z), lambda x, y, z=top + para: np.full(len(x), z), ox, oy, (*b['col'], 1), outward=False)
                        cap = p.difference(inner).buffer(0)
                        flat_layer(M['Trim'], cap, 0, ox, oy, (*b['col'], 1), maxe=1e9, zfun=lambda x, y, z=top + para: np.full(len(x), z))
                    # cornice on masonry buildings
                    if b['mat'] in ('stone', 'brick') and 8 < b['h'] < 90 and p.area > 150:
                        out_ = p.buffer(0.45, join_style='mitre', mitre_limit=2.0)
                        for q in polys(out_):
                            q = orient(q, True); zc0, zc1 = top - 0.9, top - 0.15
                            wall_strip(M['Trim'], q.exterior, lambda x, y, z=zc0: np.full(len(x), z), lambda x, y, z=zc1: np.full(len(x), z), ox, oy, (*b['col'], 1))
                            ring_ = q.difference(p).buffer(0)
                            flat_layer(M['Trim'], ring_, 0, ox, oy, (*b['col'], 1), maxe=1e9, zfun=lambda x, y, z=zc1: np.full(len(x), z))
                    # roof props
                    hh = H(b['id'], 'wt')
                    if b['mat'] in ('brick', 'stone', 'concrete') and 14 < b['h'] < 75 and p.area > 250 and hh < 0.42 and not b['part']:
                        q = p.buffer(-4)
                        if not q.is_empty:
                            pt = q.representative_point(); props['water_tower'].append([round(pt.x, 2), round(pt.y, 2), round(top, 2), round(H(b['id'], 'a') * 360, 1)])
                    if p.area > 400:
                        q = p.buffer(-3)
                        for k in range(int(min(6, p.area / 500))):
                            if q.is_empty: break
                            bx0, by0, bx1, by1 = q.bounds
                            for _ in range(8):
                                x, y = bx0 + (bx1 - bx0) * H(b['id'], f'x{k}{_}'), by0 + (by1 - by0) * H(b['id'], f'y{k}{_}')
                                if q.contains(Point(x, y)): props['hvac'].append([round(x, 2), round(y, 2), round(top, 2), round(H(b['id'], f'r{k}') * 90, 1), int(H(b['id'], f'k{k}') * 3)]); break
                else:
                    # pitched, domed and pointed roofs: rings shrinking to the top
                    cen = p.centroid; ext2 = np.asarray(p.exterior.coords)[:-1]
                    steps = 6 if b['shape'] in ('dome', 'onion') else 1
                    prev = ext2; pz = top
                    for s in range(1, steps + 1):
                        f = s / steps
                        if b['shape'] in ('dome', 'onion'): k = math.cos(f * math.pi / 2); z = top + b['rh'] * math.sin(f * math.pi / 2)
                        else: k = 1 - f; z = top + b['rh'] * f
                        cur = np.column_stack([cen.x + (ext2[:, 0] - cen.x) * k, cen.y + (ext2[:, 1] - cen.y) * k])
                        n = len(ext2); Pp = []; I = []; UV = []
                        for i in range(n):
                            j = (i + 1) % n
                            q0 = [prev[i][0] - ox, prev[i][1] - oy, pz]; q1 = [prev[j][0] - ox, prev[j][1] - oy, pz]; q2 = [cur[j][0] - ox, cur[j][1] - oy, z]; q3 = [cur[i][0] - ox, cur[i][1] - oy, z]
                            bi = len(Pp); Pp += [q0, q1, q2, q3]; I += [[bi, bi + 1, bi + 2], [bi, bi + 2, bi + 3]]; UV += [[0, 0], [1, 0], [1, 1], [0, 1]]
                        Pp = np.asarray(Pp); I = np.asarray(I)
                        a, b_, c = Pp[I[:, 0]], Pp[I[:, 1]], Pp[I[:, 2]]; nrm = np.cross(b_ - a, c - a); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
                        N = np.repeat(nrm, 2, axis=0).reshape(-1, 3) if False else np.zeros_like(Pp)
                        for t_, tri in enumerate(I): N[tri] = nrm[t_]
                        M['Roof'].add(Pp, N, np.asarray(UV), np.tile(rcol, (len(Pp), 1)), I)
                        prev = cur; pz = z
            # streets: lane paint, crosswalks, lamps (props are collected once, by the tile that holds them)
            arrs = {k: v.arrays() for k, v in M.items()}
            arrs = {k: v for k, v in arrs.items() if v is not None}
            if not arrs: continue
            np.savez_compressed(f'{OUT}/tile_{ti}_{tj}.npz', **{f'{k}__{n}': a for k, v in arrs.items() for n, a in zip('PNUCI', v)})
            write_far(f'{OUT}/far_{ti}_{tj}.glb', TB, x0, y0)
            write_fac(f'{OUT}/tile_{ti}_{tj}_fac.bin', F)
            for k in FAC_KINDS: FAC_TOTAL[k] += len(F[k])
            manifest['tiles'].append({'i': ti, 'j': tj, 'x': x0, 'y': y0, 'tris': int(sum(len(v[4]) for v in arrs.values()))})
            log('tile', ti, tj, 'tris', manifest['tiles'][-1]['tris'])
if not RESUMED:
    pickle.dump({'props': props, 'tiles': manifest['tiles'], 'fac': FAC_TOTAL}, open(CKPT, 'wb'))
# the big unions are tested for millions of points from here on: prepare them (shapely 2 keeps an index on the geometry)
for _g in (LAND, ROAD, BUILT): shapely.prepare(_g)

# ------------------------------------------------------------------ street paint, crosswalks, lamps, signals (one pass, then cut into tiles)
log('street furniture and paint')
JR = {}
for nid, p, lst in junc:
    if len(lst) >= 3 or len({id(rr) for rr, i in lst}) >= 2: JR[nid] = (p, max(rr['w'] for rr, i in lst) / 2 + 2.0)
JZONE = unary_union([Point(p).buffer(r) for p, r in JR.values()]) if JR else Polygon()
shapely.prepare(JZONE)
paint = []   # list of shapely polygons (lines, dashes, zebra)
for r in roads:
    if r['k'] in ('service', 'living_street'): continue
    L = r['line']; w = r['w']; n = r['lanes']
    if L.length < 8: continue
    def offset(d):
        try: o = L.offset_curve(d, quad_segs=2, join_style='mitre', mitre_limit=2.0)
        except Exception: return None
        if o.is_empty: return None
        if not isinstance(o, LineString): o = max(o.geoms, key=lambda g: g.length) if hasattr(o, 'geoms') else None
        return o
    usable = w - (4.8 if r['k'] in ('primary', 'secondary', 'tertiary', 'residential') else 0)
    if r['oneway']:
        for k in range(1, n):
            o = offset(-usable / 2 + k * usable / n)
            if o is None: continue
            for s in np.arange(0, o.length - 3, 9.0):
                seg = shapely.ops.substring(o, s, s + 3.0); paint.append(seg.buffer(0.07, cap_style='flat'))
    else:
        for d in (-0.12, 0.12):
            o = offset(d)
            if o is not None: paint.append(o.buffer(0.06, cap_style='flat'))
        per = max(1, n // 2)
        for side in (-1, 1):
            for k in range(1, per):
                o = offset(side * k * (usable / 2) / per)
                if o is None: continue
                for s in np.arange(0, o.length - 3, 9.0): paint.append(shapely.ops.substring(o, s, s + 3.0).buffer(0.07, cap_style='flat'))
    # edge lines where there is parking
    if r['k'] in ('primary', 'secondary', 'tertiary', 'residential'):
        for side in (-1, 1):
            o = offset(side * usable / 2)
            if o is not None: paint.append(o.buffer(0.06, cap_style='flat'))
YELLOW = []
log('paint pieces', len(paint))
# zebra crossings on every arm of a junction
zebra = []
INDIA = os.path.isfile(f'{DATA}/bbox.json') and bool(json.load(open(f'{DATA}/bbox.json')).get('india'))
for nid, (p, rad) in JR.items():
    if INDIA and not any(x['k'] in ('primary', 'secondary', 'trunk', 'motorway') for x, _ in deg[nid]):
        continue                     # our Indian city: crossings + signals only where a main road meets
    for rr, i in deg[nid]:
        c = list(rr['line'].coords)
        for j in (i - 1, i + 1):
            if not (0 <= j < len(c)): continue
            d = np.array(c[j]) - np.array(p); l = np.linalg.norm(d)
            if l < rad + 4: continue
            d /= l; nrm = np.array([-d[1], d[0]]); cpos = np.array(p) + d * (rad + 1.6)
            for s in np.arange(-rr['w'] / 2 + 0.5, rr['w'] / 2 - 0.3, 1.2):
                a = cpos + nrm * s
                zebra.append(Polygon([a - d * 1.6, a - d * 1.6 + nrm * 0.6, a + d * 1.6 + nrm * 0.6, a + d * 1.6]))
            # stop line
            sp = cpos + d * 2.2
            zebra.append(Polygon([sp - nrm * rr['w'] / 2, sp + nrm * rr['w'] / 2, sp + nrm * rr['w'] / 2 + d * 0.4, sp - nrm * rr['w'] / 2 + d * 0.4]) if rr['oneway'] else Point(0, 0).buffer(0.001))
            # traffic signal on the near right corner of major junctions
            if len(deg[nid]) >= 3 or len({id(x) for x, _ in deg[nid]}) >= 2:
                corner = cpos + d * 1.0 + nrm * (-rr['w'] / 2 - 1.2)
                if LAND.contains(Point(*corner)) and not ROAD.contains(Point(*corner)) and not BUILT.contains(Point(*corner)):
                    props['traffic_light'].append([round(corner[0], 2), round(corner[1], 2), round(float(ground(corner[0], corner[1])) + 0.15, 2), round(math.degrees(math.atan2(-d[0], -d[1])), 1), round(rr['w'], 1)])
# paint is joined tile by tile (one union over the whole city takes hours at New York size)
PAINT_PIECES = paint; ZEBRA_PIECES = zebra
PTREE = shapely.STRtree(paint) if paint else None; ZTREE = shapely.STRtree(zebra) if zebra else None
def tile_paint(TB):
    road = ROAD.intersection(TB)
    if road.is_empty: return Polygon()
    out = []
    if PTREE is not None:
        idx = PTREE.query(TB)
        if len(idx): out.append(unary_union([paint[k] for k in idx]).difference(JZONE.intersection(TB.buffer(30))).intersection(road))
    if ZTREE is not None:
        idx = ZTREE.query(TB)
        if len(idx): out.append(unary_union([zebra[k] for k in idx]).intersection(road))
    return unary_union(out).buffer(0) if out else Polygon()
# street lamps both sides every 32 m, hydrants every ~90 m
for r in roads:
    if r['k'] in ('service', 'motorway', 'motorway_link'): continue
    L = r['line']
    for side in (-1, 1):
        try: o = L.offset_curve(side * (r['w'] / 2 + 0.7))
        except Exception: continue
        if o.is_empty: continue
        for s in np.arange(10 + 16 * (side > 0), o.length - 5, 32.0):
            pt = o.interpolate(s)
            if not LAND.contains(pt) or ROAD.contains(pt) or BUILT.contains(pt) or JZONE.contains(pt): continue
            a = o.interpolate(max(0, s - 1)); b_ = o.interpolate(min(o.length, s + 1)); dx, dy = b_.x - a.x, b_.y - a.y
            props['lamp'].append([round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2), round(math.degrees(math.atan2(dx, dy)) + (90 if side > 0 else -90), 1)])
        for s in np.arange(40, o.length - 5, 95.0):
            pt = o.interpolate(s)
            if LAND.contains(pt) and not ROAD.contains(pt) and not BUILT.contains(pt): props['hydrant'].append([round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2)])
# trees: mapped street trees, rows, and woods/lawns scattered, plus tree pits along the side streets (NYC plants them at the kerb)
trees = []
for r in roads:
    if r['k'] not in ('residential', 'tertiary', 'secondary', 'unclassified'): continue
    for side in (-1, 1):
        try: o = r['line'].offset_curve(side * (r['w'] / 2 + 1.3))
        except Exception: continue
        if o.is_empty or not isinstance(o, LineString): continue
        for d in np.arange(6 + 5 * (side > 0), o.length - 6, 11.0):
            if H(r['id'], f't{side}{d:.0f}') < 0.35: continue
            pt = o.interpolate(d); trees.append((pt.x, pt.y))
for n in sn.values():
    if n.get('tags', {}).get('natural') == 'tree': trees.append(proj(n['lat'], n['lon']))
for w in sw.values():
    if w.get('tags', {}).get('natural') == 'tree_row':
        L = LineString(coords(w)) if len(coords(w)) >= 2 else None
        if L: trees += [(L.interpolate(s).x, L.interpolate(s).y) for s in np.arange(0, L.length, 8.0)]
rng = np.random.default_rng(11)
for g, dens in [(WOOD, 1 / 55.0), (GREEN.difference(WOOD.buffer(0)), 1 / 260.0)]:
    for p in polys(g):
        k = int(p.area * dens)
        if k <= 0: continue
        bx0, by0, bx1, by1 = p.bounds; xs = rng.uniform(bx0, bx1, k * 3); ys = rng.uniform(by0, by1, k * 3)
        inside = shapely.contains_xy(p, xs, ys); trees += list(zip(xs[inside][:k], ys[inside][:k]))
T = np.asarray(trees) if trees else np.zeros((0, 2))
if len(T):
    ok = shapely.contains_xy(LAND, T[:, 0], T[:, 1]) & ~shapely.contains_xy(ROAD, T[:, 0], T[:, 1]) & ~shapely.contains_xy(BUILT, T[:, 0], T[:, 1])
    T = T[ok]; z = ground(T[:, 0], T[:, 1]) + 0.15
    for (x, y), zz in zip(T, z): props['tree'].append([round(float(x), 2), round(float(y), 2), round(float(zz), 2), round(float(rng.uniform(0, 360)), 1), round(float(rng.uniform(0.75, 1.3)), 2), int(rng.integers(0, 3))])
# paint into tiles
for t in manifest['tiles']:
    TB = box(t['x'], t['y'], t['x'] + TILE, t['y'] + TILE); pm = Mesh()
    tp = tile_paint(TB)
    if tp.is_empty: continue
    flat_layer(pm, tp.intersection(TB).simplify(0.02), 0.025, t['x'], t['y'], maxe=1e9, uvs=1.0)
    a = pm.arrays()
    if a is None: continue
    f = f'{OUT}/tile_{t["i"]}_{t["j"]}.npz'; d = dict(np.load(f)); d.update({f'Paint__{n}': x for n, x in zip('PNUCI', a)}); np.savez_compressed(f, **d)
# ------------------------------------------------------------------ traffic network: road segments between junctions, with lanes
net = []
junction_nodes = set(nid for nid, lst in deg.items() if len(lst) >= 2 or any(0 < i < len(rr['nodes']) - 1 for rr, i in lst) and len(lst) >= 2)
for r in roads:
    if r['k'] in ('service', 'living_street'): continue
    nodes = r['nodes']; cut = [0] + [i for i in range(1, len(nodes) - 1) if nodes[i] in junction_nodes] + [len(nodes) - 1]
    for a_, b_ in zip(cut[:-1], cut[1:]):
        pts = [proj(NODES[n]['lat'], NODES[n]['lon']) for n in nodes[a_:b_ + 1] if n in NODES]
        if len(pts) < 2: continue
        L = LineString(pts)
        if L.length < 4: continue
        # resample every 6 m, with the road's height
        d = np.arange(0, L.length, 6.0).tolist() + [L.length]
        P = [L.interpolate(x) for x in d]; xs = np.array([p.x for p in P]); ys = np.array([p.y for p in P])
        if not shapely.contains_xy(LAND, xs[len(xs) // 2], ys[len(ys) // 2]): continue
        zs = ground(xs, ys)
        net.append({'a': str(nodes[a_]), 'b': str(nodes[b_]), 'w': round(r['w'], 1), 'lanes': r['lanes'], 'oneway': r['oneway'], 'k': r['k'],
                    'pts': [[round(float(x), 2), round(float(y), 2), round(float(z), 2)] for x, y, z in zip(xs, ys, zs)]})
manifest['roads'] = net
# junctions with signals (3 or more arms)
arms = {}
for e in net:
    arms.setdefault(e['a'], []).append(e); arms.setdefault(e['b'], []).append(e)
manifest['junctions'] = {k: [round(proj(NODES[int(k)]['lat'], NODES[int(k)]['lon'])[0], 2), round(proj(NODES[int(k)]['lat'], NODES[int(k)]['lon'])[1], 2)] for k, v in arms.items() if len(v) >= 3}
log('road segments', len(net), 'signal junctions', len(manifest['junctions']))
# ------------------------------------------------------------------ Times Square: the big screens on the buildings around the square
bb = []
TSQ = Point(0, 0).buffer(230)
for b in blds:
    p = b['poly']
    if not TSQ.intersects(p) or b['h'] < 18: continue
    ring = np.asarray(orient(p, True).exterior.coords)
    gref = float(np.min(ground(ring[:, 0], ring[:, 1])))
    for A, Bp in zip(ring[:-1], ring[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 9: continue
        d = (Bp - A) / L; n_ = np.array([d[1], -d[0]]); mid = (A + Bp) / 2
        if not ROAD.distance(Point(*(mid + n_ * 6))) < 4: continue          # faces a street
        hh = H(b['id'], f'bb{A[0]:.0f}')
        w = min(L - 2, 8 + hh * 22); h = min(b['h'] - 8, 6 + H(b['id'], f'bh{A[0]:.0f}') * 18)
        if h < 5: continue
        z0 = gref + 6 + H(b['id'], f'bz{A[0]:.0f}') * max(0, min(14, b['h'] - h - 8))
        c = mid + n_ * 0.35
        bb.append([round(float(c[0]), 2), round(float(c[1]), 2), round(float(z0), 2), round(math.degrees(math.atan2(n_[0], n_[1])), 1), round(float(w), 1), round(float(h), 1), round(hh, 3)])
props['billboard'] = bb
# ------------------------------------------------------------------ street level: shop awnings on low and mid-rise walls that face
# a street, litter baskets at corners, benches here and there. awning: [x, y, z, heading, width, variant]
aw = []; bins = []; benches = []
# fast point tests: prepared copies of the big unions (the plain ones made this section take many minutes)
ROADp = shapely.prepared.prep(ROAD); LANDp = shapely.prepared.prep(LAND); BUILT1 = shapely.prepared.prep(BUILT.buffer(1.0, quad_segs=1))
def faces_street(c, n_):
    return any(ROADp.contains(Point(*(c + n_ * dd))) for dd in (3.0, 6.0, 9.0))
for b in blds:
    if b['mh'] > 1.0 or b['mat'] == 'glass' or b['h'] > 90: continue
    p = b['poly']; ring = np.asarray(orient(p, True).exterior.coords)
    for A, Bp in zip(ring[:-1], ring[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 5: continue
        d = (Bp - A) / L; n_ = np.array([d[1], -d[0]])
        k = 0.0
        while k + 4.5 < L:
            w = 3.5 + 3.0 * H(b['id'], f'aw{A[0]:.0f}{k:.0f}')
            if k + w > L - 0.5: break
            mid = A + d * (k + w / 2)
            if H(b['id'], f'ap{A[0]:.0f}{k:.0f}') < 0.42 and faces_street(mid, n_):
                c = mid + n_ * 0.05; z = float(ground(c[0], c[1]))
                aw.append([round(float(c[0]), 2), round(float(c[1]), 2), round(z + 0.15, 2), round(math.degrees(math.atan2(n_[0], n_[1])), 1), round(w, 2), int(H(b['id'], f'av{k:.0f}') * 3) % 3])
            k += w + 0.6 + 4 * H(b['id'], f'ag{A[0]:.0f}{k:.0f}')
props['awning'] = aw
for k_, (x, y) in manifest['junctions'].items():
    for ang in (45, 135, 225, 315):
        if H(int(k_), f'bin{ang}') > 0.45: continue
        a = math.radians(ang); pt = Point(x + math.cos(a) * 11.0, y + math.sin(a) * 11.0)
        if LANDp.contains(pt) and not ROADp.contains(pt) and not BUILT1.contains(pt):
            bins.append([round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2), round(H(int(k_), 'r') * 360, 1)])
props['litter_bin'] = bins
for e in net:
    if e['k'] in ('service', 'footway'): continue
    pts = e['pts']
    for i in range(2, len(pts) - 2, 9):
        if H(i, e['a'] + 'bench') > 0.25: continue
        x0, y0, _ = pts[i]; x1, y1, _ = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0; l = math.hypot(dx, dy) or 1
        nx, ny = dy / l, -dx / l
        for side in (1, -1):
            pt = Point(x0 + nx * side * (e['w'] / 2 + 4.2), y0 + ny * side * (e['w'] / 2 + 4.2))
            if LANDp.contains(pt) and not ROADp.contains(pt) and not BUILT1.contains(pt):
                benches.append([round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2), round(math.degrees(math.atan2(nx * side, ny * side)), 1)]); break
props['bench'] = benches
# ------------------------------------------------------------------ the clutter of a New York sidewalk (tools/props/props2.py):
# meters and bike racks at the kerb, bags of rubbish waiting for collection, news boxes and mailboxes at corners, bus shelters
# on the avenues, sidewalk sheds (scaffolding) along some buildings, the orange-and-white steam stacks in the roadway.
# [x, y, z, heading, variant | length]
for k in ('meter', 'trash_bags', 'news_box', 'mailbox', 'bike_rack', 'steam_stack', 'bus_shelter', 'shed'): props[k] = []
JZONEp = shapely.prepared.prep(JZONE)
def side_ok(pt): return LANDp.contains(pt) and not ROADp.contains(pt) and not BUILT1.contains(pt)
for r in roads:
    if r['k'] in ('service', 'motorway', 'motorway_link'): continue
    L = r['line']; rid = r.get('id', id(r))
    for side in (-1, 1):
        for off, kind, step, first, prob in ((0.6, 'meter', 38.0, 19.0, 0.8), (1.0, 'trash_bags', 23.0, 7.0, 0.35), (1.4, 'bike_rack', 57.0, 31.0, 0.3),
                                             (1.8, 'bus_shelter', 260.0, 120.0, 0.6 if r['k'] in ('primary', 'secondary', 'trunk') else 0.0)):
            if prob <= 0.0: continue
            try: o = L.offset_curve(side * (r['w'] / 2 + off))
            except Exception: continue
            if o.is_empty or o.length < 12: continue
            for s_ in np.arange(first, o.length - 8, step):
                if H(f'{rid}{side}{s_:.0f}', kind) > prob: continue
                pt = o.interpolate(s_)
                if not side_ok(pt) or JZONEp.contains(pt): continue
                a = o.interpolate(max(0, s_ - 1)); b_ = o.interpolate(min(o.length, s_ + 1)); dx, dy = b_.x - a.x, b_.y - a.y
                hd = math.degrees(math.atan2(dx, dy)) + (90 if side > 0 else -90)        # facing the street
                it = [round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2), round(hd, 1)]
                if kind == 'trash_bags': it.append(int(H(f'{rid}{s_:.0f}', 'bv') * 3) % 3)
                props[kind].append(it)
    if r['k'] in ('primary', 'secondary', 'tertiary', 'residential') and H(str(rid), 'steam') < 0.05 and L.length > 60:
        pt = L.interpolate(L.length * (0.3 + 0.4 * H(str(rid), 'sp')))
        if ROADp.contains(pt) and not JZONEp.contains(pt): props['steam_stack'].append([round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)), 2), round(H(str(rid), 'sh') * 360, 1)])
for k_, (x, y) in manifest['junctions'].items():
    for ang, kind, rad, prob in ((20, 'news_box', 9.5, 0.3), (160, 'mailbox', 9.0, 0.22), (250, 'news_box', 9.5, 0.2)):
        if H(int(k_), f'{kind}{ang}') > prob: continue
        a = math.radians(ang); pt = Point(x + math.cos(a) * rad, y + math.sin(a) * rad)
        if side_ok(pt):
            it = [round(pt.x, 2), round(pt.y, 2), round(float(ground(pt.x, pt.y)) + 0.15, 2), round(H(int(k_), kind + 'r') * 360, 1)]
            if kind == 'news_box': it.append(int(H(int(k_), f'nv{ang}') * 3) % 3)
            props[kind].append(it)
for b in blds:
    if b['mh'] > 1.0 or b['h'] < 9 or H(b['id'], 'shed') > 0.06: continue
    ring = np.asarray(orient(b['poly'], True).exterior.coords)
    for A, Bp in zip(ring[:-1], ring[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 8: continue
        d = (Bp - A) / L; n_ = np.array([d[1], -d[0]]); mid = (A + Bp) / 2
        if not faces_street(mid, n_): continue
        c = mid + n_ * 0.05
        props['shed'].append([round(float(c[0]), 2), round(float(c[1]), 2), round(float(ground(c[0], c[1])) + 0.15, 2), round(math.degrees(math.atan2(n_[0], n_[1])), 1), round(L - 0.6, 2)])
        break
# ------------------------------------------------------------------ subway entrances (OSM railway=subway_entrance), facing their street
props['subway_entrance'] = []
try:
    ep = f'{DATA}/entrances.json'
    if not os.path.isfile(ep):
        import urllib.request, urllib.parse
        bb = f'{LATA},{LONA},{LATB},{LONB}'
        q = f'[out:json][timeout:300];node["railway"="subway_entrance"]({bb});out body;'
        for ep_url in ('https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter'):
            try:
                raw = urllib.request.urlopen(urllib.request.Request(ep_url, data=urllib.parse.urlencode({'data': q}).encode(),
                                             headers={'User-Agent': 'LumenCity-game-builder/1.0'}), timeout=300).read()
                json.loads(raw); open(ep, 'wb').write(raw); break
            except Exception as e:
                log('entrances fetch', ep_url, e)
    ENT_ROADS = [r for r in roads if r['k'] not in ('service', 'footway', 'path')]; ENT_TREE = shapely.STRtree([r['line'] for r in ENT_ROADS])
    if os.path.isfile(ep):
        for e in json.load(open(ep)).get('elements', []):
            x, y = proj(e['lat'], e['lon']); pt = Point(x, y)
            if not WORLD.contains(pt) or not LANDp.contains(pt): continue
            hd = 0.0
            best = None
            for k_ in ENT_TREE.query(pt.buffer(40)):
                r = ENT_ROADS[k_]; d_ = r['line'].distance(pt)
                if d_ < 40 and (best is None or d_ < best[0]): best = (d_, r)
            if best:
                L_ = best[1]['line']; s_ = L_.project(pt); a = L_.interpolate(max(0, s_ - 1)); b_ = L_.interpolate(min(L_.length, s_ + 1))
                hd = math.degrees(math.atan2(b_.x - a.x, b_.y - a.y))         # the stairs run along the street
            props['subway_entrance'].append([round(x, 2), round(y, 2), round(float(ground(x, y)) + 0.1, 2), round(hd, 1)])
    log('subway entrances', len(props['subway_entrance']))
except Exception as e:
    log('subway entrances skipped', e)
# ------------------------------------------------------------------ fire escapes on brick and stone walk-ups (and a way to the roof):
# [x, y, ground z, heading (out of the wall), width, floors, floor height, first platform height]
fe = []
for b in blds:
    if b['mh'] > 1.0 or b['mat'] not in ('brick', 'stone') or not (11.0 < b['h'] < 48.0): continue
    if H(b['id'], 'fe') > 0.5: continue
    ring = np.asarray(orient(b['poly'], True).exterior.coords)
    best = None
    for A, Bp in zip(ring[:-1], ring[1:]):
        L = float(np.hypot(*(Bp - A)))
        if L < 9.0: continue
        d = (Bp - A) / L; n_ = np.array([d[1], -d[0]]); mid = A + d * (L * (0.3 + 0.4 * H(b['id'], 'fx')))
        if faces_street(mid, n_) and (best is None or L > best[0]): best = (L, mid, n_)
    if best is None: continue
    L, mid, n_ = best
    c = mid + n_ * 0.75; zg = float(ground(c[0], c[1]))
    floors = max(2, int((b['h'] - 4.5) / 3.4))
    fe.append([round(float(c[0]), 2), round(float(c[1]), 2), round(zg, 2), round(math.degrees(math.atan2(n_[0], n_[1])), 1), round(3.6 + 1.4 * H(b['id'], 'fw'), 2), floors, 3.4, 4.3, round(float(b['h']), 1)])
props['fire_escape'] = fe
for k, v in props.items(): log(k, len(v))
manifest['bounds'] = [XA, YA, XB, YB]

# ---------------------------------------------------------------- the map (minimap and full map in the game): 2 m per pixel
try:
    from PIL import Image, ImageDraw, ImageFilter
    MPP = max(2.0, math.ceil(max(XB - XA, YB - YA) / 4096.0 * 2) / 2)     # the map texture stays within 4096 px (video memory)
    MW, MH = int((XB - XA) / MPP), int((YB - YA) / MPP)
    im = Image.new('RGB', (MW, MH), (18, 40, 58)); dr = ImageDraw.Draw(im)
    def px(c): return [((x - XA) / MPP, (YB - y) / MPP) for x, y in c]
    def fill(geom, col, outline=None):
        for g in polys(geom):
            dr.polygon(px(g.exterior.coords), fill=col, outline=outline)
            for h in g.interiors: dr.polygon(px(h.coords), fill=(18, 40, 58) if col != (18, 40, 58) else col)
    fill(LAND, (58, 60, 62)); fill(GREEN, (52, 82, 50)); fill(WOOD, (40, 70, 42)); fill(ROAD, (112, 114, 118))
    for b in blds: fill(b['poly'], (int(150 + 60 * min(1, b['h'] / 200)), int(146 + 50 * min(1, b['h'] / 200)), 140))
    for r in roads:
        if r['w'] >= 15: dr.line(px(r['line'].coords), fill=(214, 186, 120), width=3)
    im = im.filter(ImageFilter.SMOOTH)
    im.save(f'{OUT}/map.jpg', quality=88)
    manifest['map'] = {'file': 'map.jpg', 'mpp': MPP, 'x0': XA, 'y1': YB, 'w': MW, 'h': MH}
    log('map', MW, MH)
except Exception as e:
    log('map failed', e)
json.dump(manifest, open(f'{OUT}/manifest.json', 'w'))
log('facade kit', FAC_TOTAL)
log('DONE tiles', len(manifest['tiles']), 'tris', sum(t['tris'] for t in manifest['tiles']))
