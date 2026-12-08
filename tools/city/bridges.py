"""Lumen City · the bridges over the rivers (Brooklyn, Manhattan, Williamsburg, Queensboro, George Washington, the Harlem
River bridges...). The tiles keep only roads on land, so every road the map marks as a bridge that crosses water is built
here as a raised deck: it climbs from both shores to a height set by the span, with kerb walls, a steel edge, and piers
standing in the water. One mesh with vertex colours; the game gives it collision so it can be driven and walked.
    python bridges.py <map data dir> <game_data dir>
Writes <game_data>/bridges.glb (x east, z = -north, origin Times Square, like the tiles)."""
import json, math, os, struct, sys
import numpy as np
from shapely.geometry import LineString
from shapely.ops import linemerge, unary_union

DATA, OUT = sys.argv[1], sys.argv[2]
LAT0, LON0 = 40.7580, -73.9855
phi = math.radians(LAT0)
KY = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
KX = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)
def proj(lat, lon): return ((lon - LON0) * KX, (lat - LAT0) * KY)

# elevation (the same z15 grid the tiles use): below the water line = river
dm = json.load(open(f'{DATA}/dem.json')); dem = np.load(f'{DATA}/dem.npy').astype(np.float32)
dem[(dem < -60) | (dem > 300)] = 0.0
N2 = 2 ** dm['z']
def ground(x, y):
    x = np.asarray(x, np.float64); y = np.asarray(y, np.float64)
    lat = LAT0 + y / KY; lon = LON0 + x / KX
    px = ((lon + 180) / 360 * N2 - dm['x0']) * 256; r = np.radians(lat)
    py = ((1 - np.log(np.tan(r) + 1 / np.cos(r)) / np.pi) / 2 * N2 - dm['y0']) * 256
    i = np.clip(py.astype(int), 0, dem.shape[0] - 1); j = np.clip(px.astype(int), 0, dem.shape[1] - 1)
    return dem[i, j]

d = json.load(open(f'{DATA}/streets.json'))
NODES = {e['id']: e for e in d['elements'] if e['type'] == 'node'}
ROADK = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'motorway_link', 'trunk_link',
         'primary_link', 'secondary_link', 'tertiary_link', 'footway', 'cycleway', 'pedestrian', 'path'}
WIDTH = {'motorway': 11.0, 'trunk': 11.0, 'primary': 12.0, 'secondary': 10.0, 'tertiary': 9.0, 'residential': 8.0, 'unclassified': 8.0,
         'footway': 4.0, 'cycleway': 3.5, 'pedestrian': 5.0, 'path': 3.5}
lines = []
for e in d['elements']:
    if e['type'] != 'way': continue
    t = e.get('tags', {})
    if t.get('bridge') in (None, 'no') or t.get('highway') not in ROADK: continue
    c = [proj(NODES[n]['lat'], NODES[n]['lon']) for n in e['nodes'] if n in NODES]
    if len(c) < 2: continue
    k = t['highway']
    try: lanes = float(t.get('lanes', 0))
    except ValueError: lanes = 0
    w = lanes * 3.3 + 1.0 if lanes else WIDTH.get(k.replace('_link', ''), 8.0) * (0.7 if k.endswith('_link') else 1.0)
    try: layer = int(t.get('layer', 1))
    except ValueError: layer = 1
    lines.append({'L': LineString(c), 'w': float(np.clip(w, 3.0, 26.0)), 'k': k, 'name': t.get('name', ''), 'layer': layer})
print('bridge ways', len(lines))

# join the pieces of one crossing (same name and width class), then keep those that actually cross water
groups = {}
for l in lines:
    groups.setdefault((l['name'], l['k'] in ('footway', 'cycleway', 'path', 'pedestrian')), []).append(l)
STEP = 6.0
spans = []
for key, ls in groups.items():
    u = unary_union([l['L'] for l in ls])
    m = u if u.geom_type == 'LineString' else linemerge(u)
    for g in (m.geoms if hasattr(m, 'geoms') else [m]):
        if g.length < 30: continue
        s = np.arange(0, g.length, STEP).tolist() + [g.length]
        P = np.array([[g.interpolate(x).x, g.interpolate(x).y] for x in s])
        wet = ground(P[:, 0], P[:, 1]) < 0.35
        # the longest unbroken run over water: a real crossing has one; a riverside walk or highway only dips at the shore
        run = best = 0
        for wv in wet:
            run = run + 1 if wv else 0; best = max(best, run)
        wl = best * STEP
        nm = key[0].lower()
        if 'bridge' not in nm and any(k in nm for k in ('walk', 'esplanade', 'pier', 'greenway', 'drive', 'highway', 'park', 'deck', 'sidewalk')): continue
        if wl < (40 if 'bridge' in nm else 120): continue
        mine = [l for l in ls if l['L'].distance(g) < 1.0 and l['L'].intersection(g.buffer(1.0)).length > 5]
        spans.append({'P': P, 's': np.array(s), 'wet': wet, 'wl': wl, 'w': max([l['w'] for l in mine] or [ls[0]['w']]), 'name': key[0], 'foot': key[1],
                      'layer': max([l['layer'] for l in mine] or [1])})
print('river crossings', len(spans), sorted({s['name'] for s in spans if s['name']}))

V, N, C, I = [], [], [], []
def quad(a, b, c, dd, col):
    a, b, c, dd = map(np.asarray, (a, b, c, dd))
    n = np.cross(b - a, dd - a); ln = np.linalg.norm(n)
    if ln < 1e-9: return
    n = n / ln; base = len(V)
    for v in (a, b, c, dd):
        V.append((v[0], v[2], -v[1])); N.append((n[0], n[2], -n[1])); C.append(col)
    I.extend([base, base + 1, base + 2, base, base + 2, base + 3])
def box(cx, cy, z0, z1, hx, hy, ang, col):
    ca, sa = math.cos(ang), math.sin(ang)
    def p(u, v, z): return (cx + u * ca - v * sa, cy + u * sa + v * ca, z)
    cs = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    for k in range(4):
        u0, v0 = cs[k]; u1, v1 = cs[(k + 1) % 4]
        quad(p(u0, v0, z0), p(u1, v1, z0), p(u1, v1, z1), p(u0, v0, z1), col)
    quad(p(-hx, -hy, z1), p(hx, -hy, z1), p(hx, hy, z1), p(-hx, hy, z1), col)

ASPH = (0.16, 0.16, 0.17, 1.0); WALK = (0.42, 0.41, 0.39, 1.0); STEEL = (0.36, 0.38, 0.40, 1.0); STONE = (0.55, 0.50, 0.44, 1.0); RAIL = (0.30, 0.31, 0.33, 1.0)
for sp in spans:
    P, s, wet = sp['P'], sp['s'], sp['wet']; L = s[-1]
    hmax = 62.0 if sp['wl'] > 900 else 40.0 if sp['wl'] > 350 else 18.0 if sp['wl'] > 120 else 9.0
    hmax += 6.0 * max(0, sp['layer'] - 1)
    g = ground(P[:, 0], P[:, 1]); g = np.where(wet, 0.0, np.maximum(g, 0.9))
    ze0 = hmax if wet[0] else float(g[0]); ze1 = hmax if wet[-1] else float(g[-1])     # a piece that ends over water joins another at full height
    # climb at about 5 % from each end, never below the ground under it
    z = np.minimum(hmax, np.minimum(ze0 + s * 0.05, ze1 + (L - s) * 0.05))
    z = np.maximum(z, g + 0.15)
    # smooth the profile a little
    if len(z) > 5: z = np.convolve(np.pad(z, 2, mode='edge'), np.ones(5) / 5, mode='valid')
    w = sp['w'] / 2
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    Nn = np.column_stack([-T[:, 1], T[:, 0]])
    Lft = P + Nn * w; Rgt = P - Nn * w
    top = WALK if sp['foot'] else ASPH
    for i in range(len(P) - 1):
        a0, a1, b0, b1 = Lft[i], Lft[i + 1], Rgt[i], Rgt[i + 1]; z0, z1 = z[i], z[i + 1]
        quad((*b0, z0), (*b1, z1), (*a1, z1), (*a0, z0), top)                                    # deck
        quad((*a0, z0 - 1.6), (*a1, z1 - 1.6), (*b1, z1 - 1.6), (*b0, z0 - 1.6), STEEL)           # underside
        quad((*a0, z0 - 1.6), (*a0, z0), (*a1, z1), (*a1, z1 - 1.6), STEEL)                      # edge girders
        quad((*b1, z1 - 1.6), (*b1, z1), (*b0, z0), (*b0, z0 - 1.6), STEEL)
        for e0, e1, sg in ((a0, a1, -1), (b0, b1, 1)):                                          # kerb walls 1.1 m
            i0 = e0 + Nn[i] * sg * 0.35; i1 = e1 + Nn[i + 1] * sg * 0.35
            quad((*e0, z0), (*e1, z1), (*e1, z1 + 1.1), (*e0, z0 + 1.1), RAIL)
            quad((*i1, z1), (*i0, z0), (*i0, z0 + 1.1), (*i1, z1 + 1.1), RAIL)
            quad((*e0, z0 + 1.1), (*e1, z1 + 1.1), (*i1, z1 + 1.1), (*i0, z0 + 1.1), RAIL)
    # piers in the water and under the high approaches, every ~70 m
    last = -1e9
    for i in range(len(P)):
        if s[i] - last < 70 or s[i] < 20 or L - s[i] < 20: continue
        if z[i] - g[i] < 5.0: continue
        last = s[i]; ang = math.atan2(T[i, 1], T[i, 0])
        box(P[i, 0], P[i, 1], (g[i] - 8.0) if wet[i] else g[i], z[i] - 1.6, 2.2, w * 0.8, ang, STONE if wet[i] else STEEL)
print('bridge triangles', len(I) // 3)

Pa = np.asarray(V, np.float32); Na = np.asarray(N, np.float32); Ca = np.asarray(C, np.float32); Ia = np.asarray(I, np.uint32)
if not len(Ia): sys.exit('no bridges')
bufs = [Pa.tobytes(), Na.tobytes(), Ca.tobytes(), Ia.tobytes()]
offs = []; o = 0
for b in bufs: offs.append(o); o += len(b) + (-len(b)) % 4
blob = b''.join(b + b'\0' * ((-len(b)) % 4) for b in bufs)
gj = {"asset": {"version": "2.0", "generator": "LumenCity bridges.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "Bridges"}],
      "materials": [{"name": "Bridges", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.9}}],
      "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "material": 0}]}],
      "buffers": [{"byteLength": len(blob)}],
      "bufferViews": [{"buffer": 0, "byteOffset": offs[0], "byteLength": len(bufs[0]), "target": 34962}, {"buffer": 0, "byteOffset": offs[1], "byteLength": len(bufs[1]), "target": 34962},
                      {"buffer": 0, "byteOffset": offs[2], "byteLength": len(bufs[2]), "target": 34962}, {"buffer": 0, "byteOffset": offs[3], "byteLength": len(bufs[3]), "target": 34963}],
      "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(Pa), "type": "VEC3", "min": Pa.min(0).tolist(), "max": Pa.max(0).tolist()},
                    {"bufferView": 1, "componentType": 5126, "count": len(Na), "type": "VEC3"},
                    {"bufferView": 2, "componentType": 5126, "count": len(Ca), "type": "VEC4"},
                    {"bufferView": 3, "componentType": 5125, "count": len(Ia), "type": "SCALAR"}]}
js = json.dumps(gj).encode(); js += b' ' * ((-len(js)) % 4)
with open(os.path.join(OUT, 'bridges.glb'), 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
    f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(blob), 0x004E4942)); f.write(blob)
print('BRIDGES DONE', os.path.join(OUT, 'bridges.glb'))
