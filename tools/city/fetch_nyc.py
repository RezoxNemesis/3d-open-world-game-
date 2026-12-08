"""Lumen City · full New York data: OpenStreetMap (Overpass) in chunks + Terrarium elevation tiles for a big box.
    python fetch_nyc.py <data dir> [lat_a lon_a lat_b lon_b]
Default box: all of Manhattan and the shores around it (Jersey City/Hoboken, Brooklyn and Queens waterfront, the islands
and bridges): 40.685..40.882 N, 74.060..73.900 W. Writes buildings.json, streets.json (merged, de-duplicated), dem.npy,
dem.json and bbox.json (read by process.py). Chunks that fail are retried; a finished chunk is cached (chunks/)."""
import io, json, math, os, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image

D = sys.argv[1]
LA, OA, LB, OB = (map(float, sys.argv[2:6]) if len(sys.argv) >= 6 and not sys.argv[2].startswith("--") else (40.685, -74.060, 40.882, -73.900))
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


def from_pbf(pbf):
    """The same two files from a local extract (BBBike / Geofabrik .osm.pbf) when Overpass is overloaded."""
    import osmium
    BLD = ("building", "building:part")
    def street_tags(t):
        return ("highway" in t or t.get("leisure") == "park" or t.get("natural") in ("water", "wood", "scrub", "grassland", "beach", "coastline", "tree_row")
                or "landuse" in t or t.get("man_made") in ("pier", "bridge") or "railway" in t or "bridge" in t or "waterway" in t)
    inbox = lambda la, lo: LA <= la <= LB and OA <= lo <= OB
    # pass 1: relations we want and their member ways
    rels_b, rels_s, want_ways = [], [], set()
    class R(osmium.SimpleHandler):
        def relation(self, r):
            t = {k.k: k.v for k in r.tags}
            isb = "building" in t or "building:part" in t
            iss = t.get("leisure") == "park" or t.get("natural") == "water"
            if not (isb or iss): return
            mem = [{"type": {"n": "node", "w": "way", "r": "relation"}[m.type], "ref": m.ref, "role": m.role} for m in r.members]
            e = {"type": "relation", "id": r.id, "members": mem, "tags": t}
            (rels_b if isb else rels_s).append(e)
            for m in mem:
                if m["type"] == "way": want_ways.add(m["ref"])
    R().apply_file(pbf)
    # pass 2: ways (with node locations) that are tagged for us and touch the box, or are members of those relations
    ways_b, ways_s, nodes = [], [], {}
    trees = []
    class W(osmium.SimpleHandler):
        def node(self, n):
            if n.tags.get("natural") == "tree" and n.location.valid() and inbox(n.location.lat, n.location.lon):
                trees.append({"type": "node", "id": n.id, "lat": n.location.lat, "lon": n.location.lon, "tags": {"natural": "tree"}})
        def way(self, w):
            t = {k.k: k.v for k in w.tags}
            isb = any(k in t for k in BLD); iss = street_tags(t); mem = w.id in want_ways
            if not (isb or iss or mem): return
            try:
                locs = [(nd.ref, nd.location.lat, nd.location.lon) for nd in w.nodes if nd.location.valid()]
            except Exception:
                return
            if not locs: return
            near = any(inbox(la, lo) for _, la, lo in locs[:: max(1, len(locs) // 8)] + locs[-1:])
            if not (near or (mem and any(abs(la - (LA + LB) / 2) < 0.3 and abs(lo - (OA + OB) / 2) < 0.3 for _, la, lo in locs[:1]))):
                return
            e = {"type": "way", "id": w.id, "nodes": [r for r, _, _ in locs], "tags": t}
            for r, la, lo in locs: nodes[r] = (la, lo)
            (ways_b if (isb or (mem and w.id in bmem)) else ways_s).append(e)
    bmem = {m["ref"] for r in rels_b for m in r["members"] if m["type"] == "way"}
    W().apply_file(pbf, locations=True, idx="flex_mem")
    nd = lambda ids: [{"type": "node", "id": i, "lat": nodes[i][0], "lon": nodes[i][1]} for i in ids if i in nodes]
    bnodes = {i for w in ways_b for i in w["nodes"]}; snodes = {i for w in ways_s for i in w["nodes"]}
    json.dump({"version": 0.6, "elements": ways_b + rels_b + nd(bnodes)}, open(os.path.join(D, "buildings.json"), "w"))
    json.dump({"version": 0.6, "elements": ways_s + rels_s + trees + nd(snodes)}, open(os.path.join(D, "streets.json"), "w"))
    print("osm from pbf:", len(ways_b), "building ways,", len(ways_s), "other ways,", len(trees), "trees", flush=True)


# ---- OpenStreetMap in a grid of chunks (each small enough for Overpass)
NI, NJ = 5, 4
if "--pbf" in sys.argv:
    from_pbf(sys.argv[sys.argv.index("--pbf") + 1])
    NI = NJ = 0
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
if NI:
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
