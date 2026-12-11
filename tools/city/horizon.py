"""Lumen City · the land beyond the playable map, as one light backdrop mesh (no collision; the game puts blocking walls
on the map edge). West and north: the city thins into low suburbs, then green hills rise (a Western-Ghats skyline,
up to ~260 m); south: low mangrove flats along the creek. East is the sea (the game's ocean), so nothing there.
The ring meets the city ground exactly at the map edge (citygen.height on the border).
    python3 horizon.py <out.glb> [preview.png]
glb in the tiles' convention: x east, y up, z = -north (metres), origin = the map origin; place the actor at (0,0,0)."""
import json
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, _argv = [sys.argv[0], "/tmp/_hz_unused"], sys.argv          # citygen reads argv at import; keep it quiet
import importlib.util
spec = importlib.util.spec_from_file_location("cg", os.path.join(os.path.dirname(os.path.abspath(__file__)), "citygen.py"))
OUT = _argv[1]
PREV = _argv[2] if len(_argv) > 2 else None

# only the terrain helpers of citygen are needed: copy them without running the generator
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "citygen.py")).read()
ns = {"math": math, "np": np}
exec(src[src.index("X0, X1, Y0, Y1"):src.index("\n", src.index("X0, X1, Y0, Y1"))], ns)
exec(src[src.index("def coast_x"):src.index("LAND = ")], ns)
start = src.index("HILL_C")
exec(src[start:src.index("\n", start)], ns)
fs = src.index("FORT_C")
exec(src[fs:src.index("\n", fs)], ns)
hs = src.index("def height")
he = src.index("\n\n\n", hs)
exec(src[hs:he], ns)
X0, X1, Y0, Y1 = ns["X0"], ns["X1"], ns["Y0"], ns["Y1"]
coast_x, height = ns["coast_x"], ns["height"]

R = 6000.0          # how far the backdrop reaches past the map edge
STEP = 50.0
rng = np.random.default_rng(7)


def vnoise(x, y, seed):
    xi, yi = np.floor(x), np.floor(y)
    xf, yf = x - xi, y - yi
    def h(a, b):
        v = np.sin(a * 127.1 + b * 311.7 + seed * 74.7) * 43758.5453
        return v - np.floor(v)
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    return (h(xi, yi) * (1 - u) + h(xi + 1, yi) * u) * (1 - v) + (h(xi, yi + 1) * (1 - u) + h(xi + 1, yi + 1) * u) * v


def fbm(x, y, seed, oct=5):
    s, a, f = 0.0, 0.5, 1.0
    for o in range(oct):
        s = s + a * vnoise(x * f, y * f, seed + o)
        a *= 0.5; f *= 2.03
    return s


xs = np.arange(X0 - R, X1 + 400 + STEP / 2, STEP)
ys = np.arange(Y0 - R, Y1 + R + STEP / 2, STEP)
GX, GY = np.meshgrid(xs, ys)
# distance outside the map rectangle
dx = np.maximum(X0 - GX, 0) + np.maximum(GX - X1, 0)
dy = np.maximum(Y0 - GY, 0) + np.maximum(GY - Y1, 0)
d = np.hypot(dx, dy)
cx = np.clip(GX, X0, X1)
cy = np.clip(GY, Y0, Y1)
edge_h = np.vectorize(height)(cx, cy)
south = GY < Y0
# hills: west and north rise to a ridge; the south stays low (mangroves, creek)
ridge = 30.0 + 230.0 * fbm(GX / 2200.0, GY / 2200.0, 3.0) ** 1.6
rise = np.clip((d - 700.0) / 2600.0, 0.0, 1.0) ** 1.4
hill = np.where(south, 8.5 + 3.0 * fbm(GX / 600.0, GY / 600.0, 9.0), 12.0 + ridge * rise)
s = np.clip(d / 500.0, 0.0, 1.0)
s = s * s * (3 - 2 * s)
H = edge_h * (1 - s) + hill * s
# the sea side: land only west of the coast line continued past the map
coastc = np.vectorize(coast_x)(np.clip(GY, Y0, Y1))
land = (GX < coastc + 10.0) & (d > 0.5)
H = np.where(GX > coastc + 10.0, -8.0, H)
# colours: dusty green hills with brown scars, darker mangrove green in the south, grey-brown suburbs near the city
n1 = fbm(GX / 300.0, GY / 300.0, 21.0)
green = np.stack([0.16 + 0.08 * n1, 0.25 + 0.10 * n1, 0.09 + 0.04 * n1], -1)
brown = np.array([0.36, 0.30, 0.22])
scar = np.clip((fbm(GX / 450.0, GY / 450.0, 33.0) - 0.55) * 4.0, 0, 1)[..., None] * rise[..., None]
col = green * (1 - scar) + brown * scar
mang = np.stack([0.07 + 0.03 * n1, 0.16 + 0.05 * n1, 0.07 + 0.02 * n1], -1)
col = np.where(south[..., None], mang, col)
sub = np.clip(1.0 - d / 1500.0, 0, 1)[..., None]
col = col * (1 - sub * 0.7) + np.array([0.42, 0.40, 0.37]) * sub * 0.7

# triangles: cells whose 4 corners are outside the map and on land
ny_, nx_ = GX.shape
idx = np.arange(nx_ * ny_).reshape(ny_, nx_)
keep = land[:-1, :-1] | land[1:, :-1] | land[:-1, 1:] | land[1:, 1:]
inside = (dx == 0) & (dy == 0)
cell_in = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
keep &= ~cell_in
a, b, c_, e = idx[:-1, :-1][keep], idx[:-1, 1:][keep], idx[1:, :-1][keep], idx[1:, 1:][keep]
tris = [np.stack([a, c_, b], 1), np.stack([b, c_, e], 1)]
P = np.stack([GX.ravel(), H.ravel(), -GY.ravel()], 1).astype(np.float32)
C = col.reshape(-1, 3).astype(np.float32)
T = np.concatenate(tris).astype(np.uint32)

# suburbs: low concrete blocks scattered in the first 1.5 km (denser near the city), not in the south flats
blocks = []
for _ in range(5200):
    side = rng.integers(0, 2)
    if side == 0:                                                         # west
        x = X0 - rng.exponential(420.0); y = rng.uniform(Y0 - 600, Y1 + 600)
    else:                                                                 # north
        x = rng.uniform(X0 - 600, ns["coast_x"](Y1) - 40); y = Y1 + rng.exponential(420.0)
    dd = math.hypot(max(X0 - x, 0, x - X1), max(Y0 - y, 0, y - Y1))
    if dd < 25.0 or dd > 1600.0:
        continue
    w, l = rng.uniform(8, 22), rng.uniform(8, 26)
    hh = rng.uniform(6, 14) if rng.random() < 0.85 else rng.uniform(18, 42)
    yaw = rng.uniform(0, math.pi)
    tone = rng.choice([[0.62, 0.60, 0.56], [0.70, 0.66, 0.58], [0.55, 0.58, 0.60], [0.72, 0.62, 0.50], [0.60, 0.68, 0.62]])
    blocks.append((x, y, w, l, hh, yaw, np.array(tone) * rng.uniform(0.75, 1.0)))
gh = lambda x, y: float(H[min(max(int(round((y - ys[0]) / STEP)), 0), ny_ - 1), min(max(int(round((x - xs[0]) / STEP)), 0), nx_ - 1)])
BP, BC, BT = [], [], []
for (x, y, w, l, hh, yaw, tone) in blocks:
    z0 = gh(x, y) - 2.0
    ca, sa = math.cos(yaw), math.sin(yaw)
    corners = [(x + ca * u - sa * v, y + sa * u + ca * v) for u, v in ((-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2))]
    base = len(P) + len(BP)
    for (px, py) in corners:
        BP.append((px, z0, -py)); BC.append(tone * 0.8)
    for (px, py) in corners:
        BP.append((px, z0 + hh + 2.0, -py)); BC.append(tone)
    for k in range(4):
        k2 = (k + 1) % 4
        BT += [(base + k, base + k2, base + 4 + k), (base + k2, base + 4 + k2, base + 4 + k)]
    BT += [(base + 4, base + 5, base + 6), (base + 4, base + 6, base + 7)]
P = np.concatenate([P, np.array(BP, np.float32)])
C = np.concatenate([C, np.array(BC, np.float32)])
T = np.concatenate([T, np.array(BT, np.uint32)])
# both windings for the block faces (cheap, avoids caring about orientation on a backdrop)
T = np.concatenate([T, T[:, ::-1]])

# normals (smooth for the ground, good enough for the blocks)
Nn = np.zeros_like(P)
fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
for k in range(3):
    np.add.at(Nn, T[:, k], fn)
Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-6)
Nn[Nn[:, 1] < 0] *= -1.0

# minimal glb
def glb(path, P, Nn, C, T):
    bufs = [P.tobytes(), Nn.astype(np.float32).tobytes(), np.concatenate([C, np.ones((len(C), 1), np.float32)], 1).tobytes(), T.ravel().tobytes()]
    off, views = 0, []
    for k, bb in enumerate(bufs):
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(bb), "target": 34963 if k == 3 else 34962})
        off += len(bb)
        pad = (-off) % 4
        bufs[k] = bb + b"\0" * pad; off += pad
    acc = [{"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3", "min": P.min(0).tolist(), "max": P.max(0).tolist()},
           {"bufferView": 1, "componentType": 5126, "count": len(P), "type": "VEC3"},
           {"bufferView": 2, "componentType": 5126, "count": len(P), "type": "VEC4"},
           {"bufferView": 3, "componentType": 5125, "count": int(T.size), "type": "SCALAR"}]
    j = {"asset": {"version": "2.0", "generator": "lumen horizon.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"mesh": 0, "name": "Horizon"}],
         "materials": [{"name": "Horizon", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}],
         "meshes": [{"name": "SM_Horizon", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "material": 0}]}],
         "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": off}]}
    js = json.dumps(j).encode(); js += b" " * ((-len(js)) % 4)
    bin_ = b"".join(bufs)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942)); f.write(bin_)


glb(OUT, P, Nn, C, T)
print("HORIZON", len(P), "verts", len(T), "tris", len(blocks), "blocks", "H", float(H.min()), float(H.max()))
if PREV:
    from PIL import Image
    img = (np.clip(col, 0, 1) * 255).astype(np.uint8)[::-1]
    shade = np.clip(0.6 + (H - 10) / 400.0, 0.4, 1.2)[::-1, :, None]
    img = np.clip(img * shade, 0, 255).astype(np.uint8)
    img[np.where(inside[::-1])] = [200, 60, 60]
    Image.fromarray(img).save(PREV)
