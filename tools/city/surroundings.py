"""Lumen City · the surroundings beyond the playable map: the real land around New York harbour (New Jersey, Brooklyn,
Queens, the Bronx, Staten Island) from Terrarium elevation, as one light mesh: land in its own height with low city
blocks scattered on it (denser toward Manhattan), the water left to the game's sea. Seen from the city it closes the
horizon the way the real one is closed.
    python surroundings.py <game_data dir> [radius_km]
Writes <game_data>/surroundings.glb (x east, z = -north, origin Times Square, like the tiles)."""
import io, json, math, os, struct, sys, urllib.request
import numpy as np
from PIL import Image

OUT = sys.argv[1]; RKM = float(sys.argv[2]) if len(sys.argv) > 2 else 22.0
LAT0, LON0 = 40.7580, -73.9855
phi = math.radians(LAT0)
KY = 111132.92 - 559.82 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
KX = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)
man = json.load(open(os.path.join(OUT, "city.json")))
bx0, by0, bx1, by1 = man["bounds"]
Z = 12; N2 = 2 ** Z
UA = "LumenCity-game-builder/1.0"
lat_r = RKM * 1000 / KY; lon_r = RKM * 1000 / KX
def tx(lon): return (lon + 180) / 360 * N2
def ty(lat):
    r = math.radians(lat); return (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * N2
x0, x1 = int(tx(LON0 - lon_r)), int(tx(LON0 + lon_r)); y0, y1 = int(ty(LAT0 + lat_r)), int(ty(LAT0 - lat_r))
dem = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
cache = os.path.join(OUT, "..", "work", "dem12"); os.makedirs(cache, exist_ok=True)
for x in range(x0, x1 + 1):
    for y in range(y0, y1 + 1):
        p = os.path.join(cache, f"{x}_{y}.png")
        if not os.path.isfile(p):
            raw = urllib.request.urlopen(urllib.request.Request(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png",
                                                                headers={"User-Agent": UA}), timeout=60).read()
            open(p, "wb").write(raw)
        im = np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
        dem[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768
def elev(lat, lon):
    px = (tx(lon) - x0) * 256; py = (ty(lat) - y0) * 256
    return float(dem[int(np.clip(py, 0, dem.shape[0] - 1)), int(np.clip(px, 0, dem.shape[1] - 1))])

STEP = 150.0
R = RKM * 1000
xs = np.arange(-R, R + 1, STEP); ys = np.arange(-R, R + 1, STEP)
P, N, C, I = [], [], [], []
H = np.zeros((len(ys), len(xs)), np.float32)
for j, y in enumerate(ys):
    for i, x in enumerate(xs):
        H[j, i] = elev(LAT0 + y / KY, LON0 + x / KX)
land = H > 0.6
inside = lambda x, y: bx0 + 60 < x < bx1 - 60 and by0 + 60 < y < by1 - 60
rng = np.random.default_rng(7)

def quad(a, b, c, d, n, col):
    k = len(P)
    for v in (a, b, c, d):
        P.append((v[0], v[2], -v[1])); N.append((n[0], n[2], -n[1])); C.append(col)
    I.extend([k, k + 1, k + 2, k, k + 2, k + 3])

# ground: one quad per land cell outside the playable map, at the cell's height, green-grey
for j in range(len(ys) - 1):
    for i in range(len(xs) - 1):
        x, y = xs[i], ys[j]
        if not land[j, i] or inside(x + STEP / 2, y + STEP / 2):
            continue
        h = float(max(0.5, H[j, i]))
        g = 0.34 + 0.06 * rng.random()
        quad((x, y, h), (x + STEP, y, h), (x + STEP, y + STEP, h), (x, y + STEP, h), (0, 0, 1), (g * 0.85, g, g * 0.8))
        # low city blocks: more and taller near Manhattan, few on high ground (parks, the Palisades' top)
        dist = math.hypot(x, y)
        nb = int(rng.poisson(1.8 if dist < 9000 else 0.9)) if dist < 15000 else 0
        for _ in range(nb):
            w = rng.uniform(18, 45); d = rng.uniform(18, 45)
            bh = rng.uniform(8, 22) * (1.6 if dist < 7000 else 1.0) * (2.5 if rng.random() < 0.05 else 1.0)
            cx = x + rng.uniform(w / 2, STEP - w / 2); cy = y + rng.uniform(d / 2, STEP - d / 2)
            col = tuple(float(v) for v in rng.choice([(0.55, 0.42, 0.36), (0.62, 0.6, 0.57), (0.48, 0.47, 0.46), (0.7, 0.66, 0.6)]))
            z0, z1 = h, h + bh
            xa, xb, ya, yb = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
            quad((xa, ya, z1), (xb, ya, z1), (xb, yb, z1), (xa, yb, z1), (0, 0, 1), tuple(c * 0.8 for c in col))
            quad((xa, ya, z0), (xb, ya, z0), (xb, ya, z1), (xa, ya, z1), (0, -1, 0), col)
            quad((xb, ya, z0), (xb, yb, z0), (xb, yb, z1), (xb, ya, z1), (1, 0, 0), col)
            quad((xb, yb, z0), (xa, yb, z0), (xa, yb, z1), (xb, yb, z1), (0, 1, 0), col)
            quad((xa, yb, z0), (xa, ya, z0), (xa, ya, z1), (xa, yb, z1), (-1, 0, 0), col)

Pa = np.array(P, np.float32); Na = np.array(N, np.float32); Ca = np.array(C, np.float32); Ia = np.array(I, np.uint32)
tri = Ia.reshape(-1, 3); v0, v1, v2 = Pa[tri[:, 0]], Pa[tri[:, 1]], Pa[tri[:, 2]]
flip = (np.cross(v1 - v0, v2 - v0) * Na[tri[:, 0]]).sum(1) < 0
tri[flip] = tri[flip][:, ::-1]; Ia = tri.ravel().astype(np.uint32)
blobs = [Pa.tobytes(), Na.tobytes(), Ca.tobytes(), Ia.tobytes()]
offs, buf = [], b""
for bl in blobs:
    offs.append(len(buf)); buf += bl + b"\0" * ((4 - len(bl) % 4) % 4)
js = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "Surroundings"}],
      "materials": [{"name": "Surroundings", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.95}}],
      "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "material": 0}]}],
      "buffers": [{"byteLength": len(buf)}],
      "bufferViews": [{"buffer": 0, "byteOffset": offs[k], "byteLength": len(blobs[k]), "target": 34963 if k == 3 else 34962} for k in range(4)],
      "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(Pa), "type": "VEC3", "min": Pa.min(0).tolist(), "max": Pa.max(0).tolist()},
                    {"bufferView": 1, "componentType": 5126, "count": len(Na), "type": "VEC3"},
                    {"bufferView": 2, "componentType": 5126, "count": len(Ca), "type": "VEC3"},
                    {"bufferView": 3, "componentType": 5125, "count": len(Ia), "type": "SCALAR"}]}
jb = json.dumps(js).encode(); jb += b" " * ((4 - len(jb) % 4) % 4)
open(os.path.join(OUT, "surroundings.glb"), "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(buf)) +
                                                       struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(buf), 0x004E4942) + buf)
print("SURROUNDINGS OK", len(Ia) // 3, "triangles,", int(land.sum()), "land cells")
