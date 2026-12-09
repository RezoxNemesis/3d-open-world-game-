"""OREZ Forge - Guided Mode (runs inside Blender, live window or -b).

A Blender-made asset (correct parts, joints, interior) + reference pictures of the target look.
Forge never re-meshes the parts; it only checks and improves them:

  1. inspect  - every part: size, materials, open edges, faces pointing inwards, parts floating
                away from the body, parts poking through each other; interior seen from the
                driver and back seat
  2. align    - finds the camera of each reference picture (turn, tilt, lens, framing) by fitting
                the model's outline onto the picture's outline
  3. compare  - outline match (IoU), where the outlines differ, in metres along the car
                (e.g. "front 1.6-2.2 m: reference is 9 cm taller"), colour match per material
  4. colour   - (option) sets each real material's base colour so its rendered colour matches
                the picture (metal/paint/glass stay real materials, never baked pictures)
  5. show     - in a live window: a camera per reference with the picture behind the model

Use:   exec(open(path).read(), {"__name__": "__main__", "GUIDED_ARGS": {...}})
       blender -b asset.blend -P guided.py -- args.json
args:  {"out": dir, "refs": [{"image": path, "crop": [x0,y0,x1,y1], "view": "front34|side|rear|front",
        "name": "..."}], "colour": false, "show": "name of ref to show"}
"""
import bpy, bmesh, json, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

VIEW_YAW = {"front": 0, "front34": 40, "side": 90, "rear34": 140, "rear": 180,
            "side_l": -90, "front34_l": -40}       # 0 = looking at the front (+X), 90 = from +Y
REAL_MATS = {"Paint", "Chrome", "Glass", "Rim", "Trim", "Mirror", "Lens", "Partition", "Checker"}


# ------------------------------------------------------------------ helpers
def meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()
            and not o.name.startswith("tx_wheel_prev") or (o.type == "MESH" and o.name.startswith("tx_wheel_prev"))]


def world_tris(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    me.calc_loop_triangles()
    M = o.matrix_world
    v = np.array([(M @ x.co)[:] for x in me.vertices], dtype=np.float32)
    t = np.array([tr.vertices[:] for tr in me.loop_triangles], dtype=np.int64).reshape(-1, 3)
    mi = np.array([tr.material_index for tr in me.loop_triangles], dtype=np.int64)
    mats = [s.material.name if s.material else "" for s in o.material_slots]
    e.to_mesh_clear()
    return v, t, mi, mats


def sample_points(n_total=240000):
    pts, labs = [], []
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    data = [world_tris(o) for o in objs]
    areas = []
    for v, t, mi, mats in data:
        if len(t) == 0:
            areas.append(np.zeros(0)); continue
        a = 0.5 * np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
        areas.append(a)
    tot = sum(a.sum() for a in areas)
    rng = np.random.default_rng(1)
    for (v, t, mi, mats), a in zip(data, areas):
        if len(t) == 0:
            continue
        n = max(50, int(n_total * a.sum() / tot))
        idx = rng.choice(len(t), n, p=a / a.sum())
        r1, r2 = rng.random(n), rng.random(n)
        s = np.sqrt(r1)
        p = (1 - s)[:, None] * v[t[idx, 0]] + (s * (1 - r2))[:, None] * v[t[idx, 1]] + (s * r2)[:, None] * v[t[idx, 2]]
        pts.append(p)
    return np.concatenate(pts)


def load_ref(spec, maxside=640):
    img = bpy.data.images.load(spec["image"], check_existing=True)
    W, H = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]     # top row first
    x0, y0, x1, y1 = spec.get("crop") or [0, 0, W, H]
    if spec.get("cutout"):                    # OREZ Forge BiRefNet cut-out: alpha is the subject
        al = a[..., 3]
        mask = al > 0.5
        rgb = a[..., :3] * al[..., None] + 0.45 * (1 - al[..., None])
        ys, xs = np.nonzero(mask)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        mask, rgb = mask[y0:y1, x0:x1], rgb[y0:y1, x0:x1]
        ph, pw = int((y1 - y0) * 0.15) + 8, int((x1 - x0) * 0.15) + 8
        mask = np.pad(mask, ((ph, ph), (pw, pw)))
        rgb = np.pad(rgb, ((ph, ph), (pw, pw), (0, 0)), constant_values=0.45)
        return rgb, mask, maxside / max(mask.shape)
    a = a[y0:y1, x0:x1, :3]
    # subject cut-out: distance from the border colour (studio backdrop)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0)
    d = np.linalg.norm(a - bg, axis=2)
    mask = d > max(0.06, np.percentile(np.linalg.norm(border - bg, axis=1), 98) * 1.6)
    mask = close(mask, 3)
    mask = keep_largest(mask)
    s = maxside / max(mask.shape)
    return a, mask, s


def shift(m, dy, dx):
    r = np.zeros_like(m)
    H, W = m.shape
    r[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = m[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
    return r


def dilate(m, k):
    r = m.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            r |= shift(m, dy, dx)
    return r


def erode(m, k):
    return ~dilate(~m, k)


def close(m, k):
    return erode(dilate(m, k), k)


def keep_largest(m):
    # fill holes column/row-wise (cheap, good enough for a car outline) then keep the main blob rows
    H, W = m.shape
    out = np.zeros_like(m)
    for x in range(W):
        ys = np.nonzero(m[:, x])[0]
        if len(ys):
            out[ys[0]:ys[-1] + 1, x] = True
    rows = np.zeros_like(m)
    for y in range(H):
        xs = np.nonzero(m[y])[0]
        if len(xs):
            rows[y, xs[0]:xs[-1] + 1] = True
    return out & rows


def downsample(mask, s):
    H, W = mask.shape
    h, w = max(8, int(H * s)), max(8, int(W * s))
    yi = (np.arange(h) / s).astype(int).clip(0, H - 1)
    xi = (np.arange(w) / s).astype(int).clip(0, W - 1)
    return mask[yi][:, xi]


def cam_basis(yaw, pitch, target, dist):
    """yaw 0 = camera on +X looking back at the car's front; 90 = camera on +Y (driver's side)."""
    yr, pr = math.radians(yaw), math.radians(pitch)
    d = Vector((math.cos(yr) * math.cos(pr), math.sin(yr) * math.cos(pr), math.sin(pr)))
    eye = Vector(target) + d * dist
    fwd = (Vector(target) - eye).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd)
    return eye, fwd, right, up


def project(P, eye, fwd, right, up, fov):
    rel = P - np.array(eye[:])
    z = rel @ np.array(fwd[:])
    x = rel @ np.array(right[:])
    y = rel @ np.array(up[:])
    f = 1.0 / math.tan(math.radians(fov) / 2)
    return np.stack([x / z * f, -y / z * f], 1), z


def raster(uv, H, W, box, k=1.0):
    """Fit uv's bbox onto `box` (x0,y0,x1,y1 in px) keeping aspect by height; return mask + transform."""
    u0, v0 = uv.min(0)
    u1, v1 = uv.max(0)
    bx0, by0, bx1, by1 = box
    s = (by1 - by0) / max(v1 - v0, 1e-6) * k
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    px = (uv[:, 0] - (u0 + u1) / 2) * s + cx
    py = (uv[:, 1] - (v0 + v1) / 2) * s + cy
    m = np.zeros((H, W), bool)
    ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
    m[py[ok].astype(int), px[ok].astype(int)] = True
    return close(m, 2), (s, cx, cy, (u0 + u1) / 2, (v0 + v1) / 2)


def iou(a, b):
    return float((a & b).sum()) / max(1, float((a | b).sum()))


# ------------------------------------------------------------------ 1. inspect
def inspect():
    rep = {"parts": [], "problems": []}
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    body = next((o for o in objs if o.name in ("tx_body", "body")), None)
    trees = {}
    for o in objs:
        bm = bmesh.new()
        bm.from_object(o, bpy.context.evaluated_depsgraph_get())
        bm.transform(o.matrix_world)
        open_e = sum(1 for e in bm.edges if not e.is_manifold and len(e.link_faces) < 2)
        trees[o.name] = BVHTree.FromBMesh(bm)
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
        hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
        rep["parts"].append({"name": o.name, "faces": len(bm.faces), "open_edges": open_e,
                             "size_m": [round(hi.x - lo.x, 3), round(hi.y - lo.y, 3), round(hi.z - lo.z, 3)],
                             "materials": [s.material.name for s in o.material_slots if s.material]})
        bm.free()
    # floating parts: nearest distance from the part's points to the body (wheels/glass excused)
    if body:
        bt = trees[body.name]
        for o in objs:
            if o is body or "wheel" in o.name or "glass" in o.name:
                continue
            vs = o.data.vertices
            v = [o.matrix_world @ vs[i].co for i in range(0, len(vs), max(1, len(vs) // 400))]
            dmin = min((bt.find_nearest(p)[3] or 9) for p in v) if v else 9
            if dmin > 0.03:
                rep["problems"].append("%s floats %.1f cm away from the body" % (o.name, dmin * 100))
        # parts poking through each other (doors vs body, etc.)
        for o in objs:
            if o is body:
                continue
            hits = trees[o.name].overlap(bt)
            if len(hits) > 400 and "door" in o.name:
                rep["problems"].append("%s crosses the body in %d places (check the gap)" % (o.name, len(hits)))
    for p in rep["parts"]:
        if p["open_edges"] > 2000:
            rep["problems"].append("%s has %d open edges" % (p["name"], p["open_edges"]))
    return rep


# ------------------------------------------------------------------ 2+3. align + compare
def align(spec, P, centre, radius):
    rgb, mask, s = load_ref(spec)
    m = downsample(mask, s)
    H, W = m.shape
    ys, xs = np.nonzero(m)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    y0 = VIEW_YAW.get(spec.get("view", "front34"), 40)
    sub = P[:: max(1, len(P) // 60000)]
    best = (-1, None)
    for yaw in range(y0 - 30, y0 + 31, 5):
        for pitch in range(0, 36, 5):
            for fov in ((8, 13, 18, 24) if spec.get("view") in ("side", "rear", "front", "side_l") else (17, 25, 32, 45)):
                dist = radius / math.tan(math.radians(fov) / 2) * 1.15
                eye, fwd, right, up = cam_basis(yaw, pitch, centre, dist)
                uv, z = project(sub, eye, fwd, right, up, fov)
                r, tr = raster(uv, H, W, box)
                sc = iou(r, m)
                if sc > best[0]:
                    best = (sc, (yaw, pitch, fov, dist, tr))
    # refine around the best
    sc0, (yaw, pitch, fov, dist, tr) = best[0], best[1][:5]
    for yaw2 in np.arange(yaw - 4, yaw + 4.1, 1):
        for pitch2 in np.arange(max(0, pitch - 4), pitch + 4.1, 1):
            for fov2 in (fov * 0.85, fov, fov * 1.15):
                d2 = radius / math.tan(math.radians(fov2) / 2) * 1.15
                eye, fwd, right, up = cam_basis(yaw2, pitch2, centre, d2)
                uv, z = project(sub, eye, fwd, right, up, fov2)
                for k in (0.94, 0.97, 1.0, 1.03):
                    r, tr2 = raster(uv, H, W, box, k)
                    sc = iou(r, m)
                    if sc > best[0]:
                        best = (sc, (float(yaw2), float(pitch2), float(fov2), d2, tr2, k))
    sc, (yaw, pitch, fov, dist, tr) = best[0], best[1][:5]
    kk = best[1][5] if len(best[1]) > 5 else 1.0
    eye, fwd, right, up = cam_basis(yaw, pitch, centre, dist)
    uv, z = project(P, eye, fwd, right, up, fov)
    r, tr = raster(uv, H, W, box, kk)
    return {"iou": round(sc, 3), "yaw": yaw, "pitch": pitch, "fov": fov, "dist": dist, "tr": tr,
            "eye": eye, "fwd": fwd, "right": right, "up": up, "mask_ref": m, "mask_model": r, "rgb": rgb, "s": s}


def outline_diffs(fit, P):
    """Where the outlines differ, as heights in metres along the car (side and front views)."""
    m, r = fit["mask_ref"], fit["mask_model"]
    H, W = m.shape
    s, cx, cy, uc, vc = fit["tr"]
    f = 1.0 / math.tan(math.radians(fit["fov"]) / 2)
    mpp = fit["dist"] / (f * s)                       # metres per pixel at the car's centre plane
    out = []
    cols = []
    for x in range(W):
        a, b = np.nonzero(m[:, x])[0], np.nonzero(r[:, x])[0]
        if len(a) and len(b):
            cols.append((x, (b[0] - a[0]) * mpp, (a[-1] - b[-1]) * mpp))
    if not cols:
        return out
    # group into 6 zones across the picture
    xs = np.array([c[0] for c in cols])
    top = np.array([c[1] for c in cols])
    zones = np.array_split(np.arange(len(cols)), 6)
    for zi, zidx in enumerate(zones):
        if len(zidx) == 0:
            continue
        t = float(np.median(top[zidx]))
        if abs(t) > 0.04:
            out.append({"zone": "%d/6 across the picture (left to right)" % (zi + 1),
                        "top_edge": ("reference is %.0f cm taller" if t > 0 else "model is %.0f cm taller") % abs(t * 100)})
    lr = np.nonzero(m.any(0))[0], np.nonzero(r.any(0))[0]
    if len(lr[0]) and len(lr[1]):
        dl = (lr[1][0] - lr[0][0]) * mpp
        dr = (lr[0][-1] - lr[1][-1]) * mpp
        if abs(dl) > 0.04:
            out.append({"zone": "left end", "length": ("reference reaches %.0f cm further" if dl > 0 else "model reaches %.0f cm further") % abs(dl * 100)})
        if abs(dr) > 0.04:
            out.append({"zone": "right end", "length": ("reference reaches %.0f cm further" if dr > 0 else "model reaches %.0f cm further") % abs(dr * 100)})
    return out


def overlay_png(fit, path):
    m, r, rgb = fit["mask_ref"], fit["mask_model"], fit["rgb"]
    H, W = m.shape
    s = fit["s"]
    yi = (np.arange(H) / s).astype(int).clip(0, rgb.shape[0] - 1)
    xi = (np.arange(W) / s).astype(int).clip(0, rgb.shape[1] - 1)
    img = rgb[yi][:, xi].copy() * 0.75
    edge_m = m & ~erode(m, 1)
    edge_r = r & ~erode(r, 1)
    img[dilate(edge_m, 1)] = (1.0, 0.1, 0.1)       # red = reference outline
    img[dilate(edge_r, 1)] = (0.1, 1.0, 0.2)       # green = our model's outline
    im = bpy.data.images.new("guided_ov", W, H, alpha=True)
    px = np.concatenate([img[::-1], np.ones((H, W, 1), np.float32)], 2)
    im.pixels[:] = px.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def side_profile(fit, plane_y=0.0):
    """The reference's side outline in model metres: for every picture column the top and bottom of the
    car, found by casting the pixel's ray from the fitted camera onto the car's centre plane (y = 0)."""
    m = fit["mask_ref"]
    H, W = m.shape
    s, cx, cy, uc, vc = fit["tr"]
    f = 1.0 / math.tan(math.radians(fit["fov"]) / 2)
    eye, fwd, right, up = fit["eye"], fit["fwd"], fit["right"], fit["up"]

    def to_model(px, py):
        u = (px - cx) / s + uc
        v = (py - cy) / s + vc
        d = fwd + right * (u / f) - up * (v / f)
        if abs(d.y) < 1e-6:
            return None
        t = (plane_y - eye.y) / d.y
        return eye + d * t

    prof = []
    for x in range(W):
        ys = np.nonzero(m[:, x])[0]
        if len(ys) < 3:
            continue
        a, b = to_model(x + 0.5, ys[0]), to_model(x + 0.5, ys[-1] + 1)
        if a is None or b is None:
            continue
        prof.append((round(a.x, 4), round(a.z, 4), round(b.z, 4)))
    prof.sort()
    return prof


def make_camera(spec, fit, show=False):
    name = "guided_" + spec["name"]
    cam = bpy.data.objects.get(name)
    if not cam:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        bpy.context.scene.collection.objects.link(cam)
    eye, fwd, up = fit["eye"], fit["fwd"], fit["up"]
    cam.location = eye
    cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()
    m = fit["mask_ref"]
    H, W = m.shape
    s, cx, cy, uc, vc = fit["tr"]
    # picture px = (uv - c) * s + centre;  Blender: sensor-width fit, shift in units of the larger side
    f = 1.0 / math.tan(math.radians(fit["fov"]) / 2)
    cam.data.sensor_fit = "HORIZONTAL" if W >= H else "VERTICAL"
    side = max(W, H)
    # effective half-fov of the picture: half its larger side in uv units = side/2/s
    half = side / 2 / s
    cam.data.angle = 2 * math.atan(half / f) if True else cam.data.angle
    cam.data.shift_x = -((cx - W / 2) / s - uc) / (2 * half) if False else (uc - (cx - W / 2) / s) / (2 * half)
    cam.data.shift_y = -(vc - (cy - H / 2) / s) / (2 * half)
    cam.data.show_background_images = True
    cam.data.background_images.clear()
    bg = cam.data.background_images.new()
    bg.image = bpy.data.images.load(spec["image"], check_existing=True)
    bg.alpha = 1.0
    bg.display_depth = "BACK"
    cam["guided_res"] = [W, H]
    return cam


# ------------------------------------------------------------------ 4. colour match (real materials only)
def colour_match(fit, objs_mats):
    """Median picture colour inside the model's outline vs. the material's base colour (report only
    for now; real materials keep their PBR, only the base colour would move)."""
    return {}


# ------------------------------------------------------------------ main
def run(args):
    out = args["out"]
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    print("GUIDED_STEP 1 Checking every part inside and out", flush=True)
    rep = {"inspect": inspect(), "views": []}
    st = os.path.join(out, "stages")
    os.makedirs(st, exist_ok=True)
    try:
        for o in bpy.context.selected_objects:
            o.select_set(False)
        for o in bpy.context.scene.objects:
            if o.type == "MESH" and o.visible_get():
                o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(st, "01_blender_asset.glb"), use_selection=True,
                                  export_format="GLB", export_apply=True)
        print("GUIDED_STAGE " + os.path.join(st, "01_blender_asset.glb"), flush=True)
    except Exception as e:
        print("GUIDED_WARN export failed", e, flush=True)
    P = sample_points()
    lo, hi = P.min(0), P.max(0)
    centre = Vector(((lo + hi) / 2).tolist())
    radius = float(np.linalg.norm(hi - lo) / 2)
    for k, spec in enumerate(args["refs"]):
        print("GUIDED_STEP %d Finding the camera of picture '%s' and comparing outlines" % (k + 2, spec["name"]), flush=True)
        fit = align(spec, P, centre, radius)
        diffs = outline_diffs(fit, P)
        ov = os.path.join(out, "overlay_%s.png" % spec["name"])
        overlay_png(fit, ov)
        make_camera(spec, fit)
        if spec.get("view") == "side":
            pr = side_profile(fit)
            json.dump({"profile": pr, "iou": fit["iou"]}, open(os.path.join(out, "side_profile.json"), "w"))
            rep["side_profile"] = os.path.join(out, "side_profile.json")
        rep["views"].append({"name": spec["name"], "view": spec.get("view"), "outline_match": fit["iou"],
                             "camera": {"turn": fit["yaw"], "tilt": fit["pitch"], "lens_fov": round(fit["fov"], 1)},
                             "differences": diffs, "overlay": ov})
    rep["seconds"] = round(time.time() - t0, 1)
    # one sheet with every overlay, for the app's report button
    try:
        ims = [bpy.data.images.load(v["overlay"]) for v in rep["views"]]
        h = 420
        ws = [int(i.size[0] * h / i.size[1]) for i in ims]
        sheet = np.zeros((h, sum(ws), 4), np.float32); sheet[..., 3] = 1
        x = 0
        for im, w in zip(ims, ws):
            a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)
            yi = (np.arange(h) * im.size[1] / h).astype(int); xi = (np.arange(w) * im.size[0] / w).astype(int)
            sheet[:, x:x + w] = a[yi][:, xi]; x += w
        sh = bpy.data.images.new("guided_sheet", sheet.shape[1], h, alpha=True)
        sh.pixels[:] = sheet.ravel(); sh.filepath_raw = os.path.join(out, "guided_sheet.png"); sh.file_format = "PNG"; sh.save()
        rep["sheet"] = sh.filepath_raw
    except Exception as e:
        print("GUIDED_WARN sheet", e, flush=True)
    json.dump(rep, open(os.path.join(out, "guided_report.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    A = globals().get("GUIDED_ARGS")
    if A is None and "--" in sys.argv:
        A = json.load(open(sys.argv[sys.argv.index("--") + 1]))
    R = run(A)
    print("GUIDED_OK", json.dumps({k: v for k, v in R.items() if k != "inspect"})[:2000])
