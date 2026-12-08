"""Lumen City · full New York data: OpenStreetMap (Overpass) in chunks + Terrarium elevation tiles for a big box.
    python fetch_nyc.py <data dir> [lat_a lon_a lat_b lon_b]
Default box: all of Manhattan and the shores around it (Jersey City/Hoboken, Brooklyn and Queens waterfront, the islands
and bridges): 40.685..40.882 N, 74.060..73.900 W. Writes buildings.json, streets.json (merged, de-duplicated), dem.npy,
dem.json and bbox.json (read by process.py). Chunks that fail are retried; a finished chunk is cached (chunks/)."""
import io, json, math, os, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image

D = sys.argv[1]
LA, OA, LB, OB = (map(float, sys.argv[2:6]) if len(sys.argv) >= 6 else (40.685, -74.060, 40.882, -73.900))
os.makedirs(os.path.join(D, "chunks"), exist_ok=True)
UA = "LumenCity-game-builder/1.0 (owner: RezoxNemesis)"
ENDPOINTS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
             "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]


def post(q, out):
    if os.path.isfile(out) and os.path.getsize(out) > 200:
        return json.load(open(out))
    for attempt in range(8):
        ep = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=600).read()
            js = json.loads(raw)
            if "elements" not in js:
                raise RuntimeError("no elements")
            open(out, "wb").write(raw)
            return js
        except Exception as e:
            print("  retry", attempt + 1, ep.split("/")[2], str(e)[:120], flush=True)
            time.sleep(20 + attempt * 15)
    raise SystemExit("overpass failed for " + out)


def merged(parts):
    seen, els = set(), []
    for js in parts:
        for e in js["elements"]:
            k = (e["type"], e["id"])
            if k in seen:
                continue
            seen.add(k); els.append(e)
    return {"version": 0.6, "elements": els}


# ---- OpenStreetMap in a grid of chunks (each small enough for Overpass)
NI, NJ = 5, 4
lat_s = np.linspace(LA, LB, NI + 1); lon_s = np.linspace(OA, OB, NJ + 1)
bparts, sparts = [], []
for i in range(NI):
    for j in range(NJ):
        bb = f"{lat_s[i]:.5f},{lon_s[j]:.5f},{lat_s[i + 1]:.5f},{lon_s[j + 1]:.5f}"
        qb = (f'[out:json][timeout:900];(way["building"]({bb});way["building:part"]({bb});relation["building"]({bb}););'
              'out body;>;out skel qt;')
        qs = (f'[out:json][timeout:900];(way["highway"]({bb});way["leisure"="park"]({bb});relation["leisure"="park"]({bb});'
              f'way["natural"~"water|wood|scrub|grassland|beach"]({bb});way["landuse"]({bb});way["man_made"~"pier|bridge"]({bb});'
              f'way["natural"="tree_row"]({bb});node["natural"="tree"]({bb});way["railway"]({bb});way["bridge"]({bb});'
              f'way["natural"="coastline"]({bb});relation["natural"="water"]({bb});way["waterway"]({bb}););out body;>;out skel qt;')
        print(f"chunk {i},{j} {bb}", flush=True)
        bparts.append(post(qb, os.path.join(D, "chunks", f"b_{i}_{j}.json"))); time.sleep(3)
        sparts.append(post(qs, os.path.join(D, "chunks", f"s_{i}_{j}.json"))); time.sleep(3)
json.dump(merged(bparts), open(os.path.join(D, "buildings.json"), "w"))
json.dump(merged(sparts), open(os.path.join(D, "streets.json"), "w"))
print("osm:", sum(1 for e in merged(bparts)["elements"] if e["type"] == "way"), "building ways", flush=True)

# ---- elevation: Terrarium tiles at zoom 15
Z = 15; N2 = 2 ** Z
def tx(lon): return (lon + 180) / 360 * N2
def ty(lat):
    r = math.radians(lat); return (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * N2
x0, x1 = int(tx(OA - 0.01)), int(tx(OB + 0.01)); y0, y1 = int(ty(LB + 0.01)), int(ty(LA - 0.01))
W, H = (x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256
dem = np.zeros((H, W), np.float32)
os.makedirs(os.path.join(D, "dem"), exist_ok=True)
for x in range(x0, x1 + 1):
    for y in range(y0, y1 + 1):
        p = os.path.join(D, "dem", f"{Z}_{x}_{y}.png")
        if not os.path.isfile(p):
            for a in range(5):
                try:
                    raw = urllib.request.urlopen(urllib.request.Request(
                        f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png", headers={"User-Agent": UA}), timeout=60).read()
                    open(p, "wb").write(raw); break
                except Exception as e:
                    print("  dem retry", x, y, e, flush=True); time.sleep(5)
        im = np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
        dem[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768
np.save(os.path.join(D, "dem.npy"), dem)
json.dump({"z": Z, "x0": x0, "y0": y0, "W": W, "H": H}, open(os.path.join(D, "dem.json"), "w"))
json.dump({"lat_a": LA, "lon_a": OA, "lat_b": LB, "lon_b": OB}, open(os.path.join(D, "bbox.json"), "w"))
print("FETCH NYC DONE", W, "x", H, "dem", flush=True)
