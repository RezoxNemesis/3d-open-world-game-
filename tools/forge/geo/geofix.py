"""OREZ Forge - Geometry fix (runs inside Blender: blender -b --factory-startup --python geofix.py -- src.glb dst.glb [opts])

Makes the shape of a generated model proper without touching its textures (vertices move, UVs stay):
  1. symmetry plane  - finds the mirror plane (vertical planes only; refined ICP-style), symmetry score
  2. round parts     - vehicles: finds the wheels (circles in the side outline that touch the ground),
                       one-sided rings (steering wheel) by RANSAC; makes each a true surface of revolution,
                       all wheels share one profile and radius, left/right wheel centres mirror each other
  3. symmetrize      - every vertex whose mirrored partner surface exists is moved halfway to it, so left
                       and right become one shape; one-sided parts (steering wheel, taxi meter) are left alone
  4. normals         - the model's own normals are rotated with the surface (no re-shading of untouched parts)
Writes dst.glb and a JSON report (--report). Nothing is written to src.
"""
import bpy, bmesh, sys, json, math, time, argparse, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--report", default="")
ap.add_argument("--category", default="")
ap.add_argument("--no-round", action="store_true")
ap.add_argument("--no-sym", action="store_true")
ap.add_argument("--min-sym", type=float, default=0.45, help="below this the asset is taken as not meant to be symmetric")
ap.add_argument("--debug", default="", help="folder for debug files")
A = ap.parse_args(argv)
T0 = time.time()
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append([round(time.time() - T0, 1), s]); print("GEO", s, flush=True)


rng = np.random.default_rng(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=A.src)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not objs:
    raise SystemExit("no mesh")

# ---------------------------------------------------------------- gather (world space, welded)
co_list, offs, tris_l, loopv_l = [], [0], [], []
for o in objs:
    me = o.data
    n = len(me.vertices)
    c = np.empty(n * 3, np.float64); me.vertices.foreach_get("co", c); c = c.reshape(-1, 3)
    M = np.array(o.matrix_world, np.float64)
    co_list.append(c @ M[:3, :3].T + M[:3, 3])
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", t)
    tris_l.append(t.reshape(-1, 3) + offs[-1])
    offs.append(offs[-1] + n)
CO = np.concatenate(co_list)
TR = np.concatenate(tris_l)
lo, hi = CO.min(0), CO.max(0)
DIAG = float(np.linalg.norm(hi - lo))
q = np.round((CO - lo) / (DIAG * 2e-6)).astype(np.int64)
_, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
inv = inv.ravel()
P0 = CO[first].copy()                       # unique (welded) positions
NV = len(P0)
F = inv[TR]                                 # triangles on welded vertices
F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
E = np.unique(np.sort(E, 1), axis=0)
DEG = np.bincount(E.ravel(), minlength=NV).astype(np.float64)
log(f"model: {len(CO)} vertices ({NV} welded), {len(F)} triangles, size {np.round(hi - lo, 3).tolist()}")


def smooth(x, it, mask=None):
    """Laplacian smoothing of a per-vertex field (scalar or vector) along mesh edges."""
    one = x.ndim == 1
    x = (x[:, None] if one else x).astype(np.float64).copy()
    dg = np.maximum(DEG, 1)[:, None]
    for _ in range(it):
        s = np.stack([np.bincount(E[:, 0], x[E[:, 1], k], NV) + np.bincount(E[:, 1], x[E[:, 0], k], NV)
                      for k in range(x.shape[1])], 1)
        avg = np.where(DEG[:, None] > 0, s / dg, x)
        x = 0.5 * x + 0.5 * avg
    return x[:, 0] if one else x


def vnormals(P):
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    vn = np.zeros_like(P)
    for k in range(3):
        for j in range(3):
            vn[:, j] += np.bincount(F[:, k], fn[:, j], NV)
    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)


def samples(P, n):
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(F), n, p=ar / ar.sum())
    u, v = rng.random(n), rng.random(n)
    fl = u + v > 1; u[fl], v[fl] = 1 - u[fl], 1 - v[fl]
    return a[idx] + u[:, None] * (b[idx] - a[idx]) + v[:, None] * (c[idx] - a[idx])


def kdt(S):
    t = KDTree(len(S))
    for i, p in enumerate(S):
        t.insert(p, i)
    t.balance(); return t


def reflect(X, n, d):
    return X - 2.0 * ((X @ n) - d)[:, None] * n


TAU = 0.003 * DIAG          # "matches" when the mirrored surface is within 0.6% of the model's size


def make_bvh(P_):
    return BVHTree.FromPolygons([tuple(p) for p in P_], [tuple(f) for f in F], all_triangles=True)


def sym_score(S, tree, n, d, tau=TAU):
    """share of the surface whose mirror image lies on the surface (within tau); tree = BVH of the mesh"""
    m = reflect(S, n, d)
    dist = np.array([(tree.find_nearest(Vector(p))[3] or 1e9) for p in m])
    return float(np.mean(dist < tau)), dist


# ---------------------------------------------------------------- 1. symmetry plane
S_all = samples(P0, 24000)
tree_all = make_bvh(P0)
S_small = S_all[rng.choice(len(S_all), 3000, replace=False)]
cen = S_all.mean(0)
cands = []
C = np.cov((S_all - cen).T); w_, V_ = np.linalg.eigh(C)
dirs = [np.array([math.cos(a), math.sin(a), 0.0]) for a in np.radians(np.arange(0, 180, 4))]
for k in range(3):
    v = V_[:, k].copy(); v[2] = 0
    if np.linalg.norm(v) > 0.3:
        dirs.append(v / np.linalg.norm(v))
best = None
for n in dirs:
    d = float(cen @ n)
    s, _ = sym_score(S_small, tree_all, n, d, TAU * 1.5)
    if best is None or s > best[0]:
        best = (s, n, d)
_, n, d = best
# ICP-like refinement (plane = perpendicular bisector of matched pairs)
for it in range(6):
    m = reflect(S_all, n, d)
    res = [tree_all.find_nearest(Vector(p)) for p in m]
    q_ = np.array([r[0] if r[0] is not None else (0, 0, 0) for r in res]); dist = np.array([r[3] if r[0] is not None else 1e9 for r in res])
    ok = dist < 3 * TAU
    pq = S_all[ok] - reflect(q_[ok], n, d) * 0 - q_[ok]       # p - q, q ~ mirror partner of p
    sgn = np.sign(pq @ n); wgt = np.abs(pq @ n)
    good = wgt > 0.05 * DIAG
    if good.sum() < 50:
        break
    n2 = (pq[good] * sgn[good, None]).sum(0); n2[2] = 0; n2 /= np.linalg.norm(n2)
    mid = 0.5 * (S_all[ok] + q_[ok])
    d2 = float(np.median(mid[good] @ n2))
    s_old, _ = sym_score(S_small, tree_all, n, d)
    s_new, _ = sym_score(S_small, tree_all, n2, d2)
    if s_new < s_old:
        break
    n, d = n2, d2
SYM0, dist0 = sym_score(S_all, tree_all, n, d)
if n @ np.array([1.0, 0, 0]) < 0 and abs(n[0]) >= abs(n[1]):
    n, d = -n, -d
log(f"mirror plane normal {np.round(n, 3).tolist()} offset {d:.4f}; symmetry {SYM0:.3f} "
    f"(within {TAU*1000:.1f} mm-units; 2x: {np.mean(dist0 < 2*TAU):.3f}, 4x: {np.mean(dist0 < 4*TAU):.3f})")
report = {"plane": {"normal": n.tolist(), "offset": d}, "symmetry_before": round(SYM0, 4), "diag": DIAG,
          "round_parts": [], "wheels": 0, "rings": 0}
UP = np.array([0, 0, 1.0])
LEN = np.cross(UP, n); LEN /= np.linalg.norm(LEN)


def frame(P):
    """lateral (signed, across mirror), length, height coordinates"""
    return np.stack([(P @ n) - d, P @ LEN, P @ UP], 1)


P = P0.copy()
VN0 = vnormals(P0)
moved_mask = np.zeros(NV)        # how much each vertex was regularized (for the report)
round_lock = np.zeros(NV)        # vertices owned by round parts (symmetrize leaves them to step 2)
vehicle = bool(A.category.lower() in ("car", "vehicle", "truck", "bus", "bike", "motorbike", "van", "taxi", "auto")) or \
    any(k in os.path.basename(os.path.dirname(A.src)).lower() for k in ("car", "taxi", "truck", "bus", "jeep", "van", "vehicle", "auto"))


# ---------------------------------------------------------------- 2. round parts
def circle_fit2(x, y):
    """algebraic (Kasa) circle fit"""
    Am = np.stack([x, y, np.ones_like(x)], 1)
    b = x * x + y * y
    s = np.linalg.lstsq(Am, b, rcond=None)[0]
    cx, cy = s[0] / 2, s[1] / 2
    return cx, cy, math.sqrt(max(s[2] + cx * cx + cy * cy, 1e-12))


def find_wheels():
    """circles in each side's outline (length x height) that touch the ground."""
    Fr = frame(P)
    half = np.abs(Fr[:, 0]).max()
    Lr = Fr[:, 1].max() - Fr[:, 1].min()
    zmin = Fr[:, 2].min()
    cell = Lr / 220.0
    out = []
    for side in (1, -1):
        sel = Fr[:, 0] * side > 0.5 * half
        if sel.sum() < 200:
            continue
        Q = Fr[sel]
        y0, z0 = Fr[:, 1].min() - 4 * cell, zmin - 4 * cell
        W = int((Fr[:, 1].max() - y0) / cell) + 9; H = int((Fr[:, 2].max() - z0) / cell) + 9
        occ = np.zeros((H, W), bool)
        # rasterize triangles' samples of this side for a filled outline
        S = samples(P, 160000); Sf = frame(S); Sf = Sf[Sf[:, 0] * side > 0.5 * half]
        occ[((Sf[:, 2] - z0) / cell).astype(int), ((Sf[:, 1] - y0) / cell).astype(int)] = True
        # close small holes
        o2 = occ.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                o2 |= np.roll(np.roll(occ, dy, 0), dx, 1)
        occ = o2
        inner = occ.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                inner &= np.roll(np.roll(occ, dy, 0), dx, 1)
        edge = occ & ~inner
        ey, ex = np.nonzero(edge)
        radii = np.arange(int(0.07 * Lr / cell), int(0.24 * Lr / cell) + 1)
        th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        best = []
        acc_all = []
        for r in radii:
            acc = np.zeros((H, W), np.float32)
            cy = (ey[:, None] - r * np.sin(th)[None]).round().astype(int).ravel()
            cx = (ex[:, None] - r * np.cos(th)[None]).round().astype(int).ravel()
            ok = (cy >= 0) & (cy < H) & (cx >= 0) & (cx < W)
            np.add.at(acc, (cy[ok], cx[ok]), 1.0)
            acc /= (2 * np.pi * r)
            # ground contact: circle bottom near the lowest point of the model
            yy = np.arange(H)[:, None]
            acc[np.abs((yy[:, 0] - r) - (zmin - z0) / cell) > max(3, 0.12 * r), :] = 0
            acc_all.append(acc)
        acc_all = np.stack(acc_all)
        log(f"wheel search side {side}: best vote {acc_all.max():.2f}, edge px {len(ey)}, grid {W}x{H}")
        if A.debug:
            im = (np.stack([occ, edge, edge], -1) * 255).astype(np.uint8)[::-1]
            with open(os.path.join(A.debug, f"side{side}.ppm"), "wb") as fh:
                fh.write(b"P6 %d %d 255\n" % (W, H)); fh.write(im.tobytes())
        for k in range(4):
            i = np.unravel_index(np.argmax(acc_all), acc_all.shape)
            v = acc_all[i]
            if v < 0.5:
                break
            r = radii[i[0]]; cy, cx = i[1], i[2]
            best.append((float(v), y0 + cx * cell, z0 + cy * cell, r * cell))
            yy, xx = np.mgrid[0:H, 0:W]
            acc_all[:, (yy - cy) ** 2 + (xx - cx) ** 2 < (1.6 * r) ** 2] = 0
        for v, cy_, cz_, r_ in best:
            out.append({"side": side, "votes": v, "y": cy_, "z": cz_, "r": r_})
    return out


def revolve_regularize(sel_idx, c0, ax, R, a_lim=None, r_min=0.6, prof=None, name="", apply=True, centre=None):
    """Make the vertices sel_idx (around axis ax through c0) a surface of revolution.
    Cross-section coordinates: a (along axis), r (from axis). Section centre (ac, rc); every vertex keeps
    its angle phi around the section centre and gets the median distance rho(phi) of all vertices at that
    phi (median over the turn angle theta). Returns the profile (so other wheels can share it)."""
    X = P[sel_idx] - c0
    a = X @ ax
    rv = X - a[:, None] * ax
    r = np.linalg.norm(rv, axis=1)
    rhat = rv / np.maximum(r, 1e-12)[:, None]
    e1 = np.cross(ax, [0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.cross(ax, [1.0, 0, 0]); e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    theta = np.arctan2(rv @ e2, rv @ e1)
    core = (r > r_min * R) & (r < 1.15 * R)
    if a_lim is not None:
        core &= (a > a_lim[0]) & (a < a_lim[1])
    if core.sum() < 100:
        return None
    if prof is not None:
        ac, rc = prof["ac"], prof["rc"]
    elif centre is not None:
        ac, rc = centre
    else:
        ac, rc = float(np.median(a[core])), float(np.median(r[core]))
    phi = np.arctan2(r - rc, a - ac); rho = np.hypot(r - rc, a - ac)
    NB = 72
    pb = ((phi + np.pi) / (2 * np.pi) * NB).astype(int) % NB
    tb = ((theta + np.pi) / (2 * np.pi) * 24).astype(int) % 24
    own = np.full(NB, np.nan)
    cover = np.zeros(NB)
    for b in range(NB):
        m = core & (pb == b)
        if m.sum() >= 8:
            # outermost surface per theta sector, then the median over the turn
            per = [rho[m & (tb == t)].max() for t in range(24) if (m & (tb == t)).any()]
            cover[b] = len(per) / 24.0
            if len(per) >= 12:
                own[b] = float(np.median(per))
    prof_out = {"ac": ac, "rc": rc, "rho": own, "R": R, "cover": cover}
    use = own if prof is None else prof["rho"]
    if not apply:
        return prof_out
    target = use[pb]
    have = ~np.isnan(target)
    # only snap the outermost surface (rho close to the profile); inner details (hub, disc, spokes) stay
    dev = np.where(have, rho - np.nan_to_num(target), 1e9)
    secsize = max(np.nanmedian(use), 1e-6)
    near = np.abs(dev) < 0.45 * secsize
    wt = np.clip((r - (r_min - 0.08) * R) / (0.08 * R), 0, 1) * np.clip((1.18 * R - r) / (0.08 * R), 0, 1)
    wt *= near * have
    if a_lim is not None:
        span = a_lim[1] - a_lim[0]
        wt *= np.clip((a - a_lim[0]) / (0.1 * span), 0, 1) * np.clip((a_lim[1] - a) / (0.1 * span), 0, 1)
    new_rho = np.where(have, np.nan_to_num(target), rho)
    na = ac + new_rho * np.cos(phi); nr = rc + new_rho * np.sin(phi)
    newX = na[:, None] * ax + nr[:, None] * rhat
    disp = (newX - X) * wt[:, None]
    P[sel_idx] += disp
    moved_mask[sel_idx] = np.maximum(moved_mask[sel_idx], wt)
    round_lock[sel_idx] = np.maximum(round_lock[sel_idx], np.clip(wt * 2, 0, 1))
    return prof_out


def wheels_step():
    W = find_wheels()
    if not W:
        log("round parts: no wheels found"); return []
    Fr = frame(P)
    found = []
    for w in W:
        # refine centre/radius from the tread: outermost point per turn sector, fitted circle
        c0 = (n * (d + 0.0)) + LEN * w["y"] + UP * w["z"]
        side = w["side"]
        sel = np.nonzero((Fr[:, 0] * side > 0.35 * np.abs(Fr[:, 0]).max()) &
                         (np.hypot(Fr[:, 1] - w["y"], Fr[:, 2] - w["z"]) < 1.2 * w["r"]))[0]
        if len(sel) < 200:
            continue
        yy, zz = Fr[sel, 1] - w["y"], Fr[sel, 2] - w["z"]
        rr = np.hypot(yy, zz); th = np.arctan2(zz, yy)
        tb = ((th + np.pi) / (2 * np.pi) * 48).astype(int) % 48
        pts = []
        for t in range(48):
            m = (tb == t) & (rr < 1.15 * w["r"])
            if m.any():
                k = np.argmax(np.where(m, rr, -1))
                if rr[k] > 0.85 * w["r"]:
                    pts.append((yy[k], zz[k]))
        if len(pts) < 20:
            continue
        pts = np.array(pts)
        cy, cz, R = circle_fit2(pts[:, 0], pts[:, 1])
        resid = np.abs(np.hypot(pts[:, 0] - cy, pts[:, 1] - cz) - R)
        keep = resid < 3 * np.median(resid) + 1e-6
        cy, cz, R = circle_fit2(pts[keep, 0], pts[keep, 1])
        roundness = float(1 - np.std(np.hypot(pts[keep, 0] - cy, pts[keep, 1] - cz)) / R)
        w.update({"y": w["y"] + cy, "z": w["z"] + cz, "r": R, "roundness": roundness})
        # lateral extent of the tread (points near radius R)
        sel = np.nonzero((Fr[:, 0] * side > 0.3 * np.abs(Fr[:, 0]).max()) &
                         (np.hypot(Fr[:, 1] - w["y"], Fr[:, 2] - w["z"]) < 1.25 * R))[0]
        rr = np.hypot(Fr[sel, 1] - w["y"], Fr[sel, 2] - w["z"])
        tread = sel[rr > 0.88 * R]
        lat = Fr[tread, 0] * side
        if len(lat) < 30:
            continue
        w["x_in"], w["x_out"] = float(np.percentile(lat, 2)), float(np.percentile(lat, 99.5))
        w["sel"] = sel
        found.append(w)
    if not found:
        log("round parts: no wheels confirmed"); return []
    # pair left/right wheels: same centre (length, height), mirrored lateral position; same radius for all
    Rall = float(np.median([w["r"] for w in found]))
    for w in found:
        mate = [o for o in found if o["side"] != w["side"] and abs(o["y"] - w["y"]) < 0.6 * Rall]
        if mate:
            o = mate[0]
            w["ty"], w["tz"] = (w["y"] + o["y"]) / 2, (w["z"] + o["z"]) / 2
            w["tin"], w["tout"] = (w["x_in"] + o["x_in"]) / 2, (w["x_out"] + o["x_out"]) / 2
        else:
            w["ty"], w["tz"], w["tin"], w["tout"] = w["y"], w["z"], w["x_in"], w["x_out"]
    # move every wheel (as a block, soft edges) onto its paired centre and the shared radius
    for w in found:
        side = w["side"]
        sel = w["sel"]
        Fr = frame(P)
        lat = Fr[sel, 0] * side
        rr = np.hypot(Fr[sel, 1] - w["y"], Fr[sel, 2] - w["z"])
        width = w["x_out"] - w["x_in"]
        inside = np.clip((1.22 * w["r"] - rr) / (0.12 * w["r"]), 0, 1) * \
            np.clip((lat - (w["x_in"] - 0.15 * width)) / (0.15 * width), 0, 1)
        k = Rall / w["r"]
        yy, zz = Fr[sel, 1] - w["y"], Fr[sel, 2] - w["z"]
        new_y = w["ty"] + yy * k; new_z = w["tz"] + zz * k
        mid_old = (w["x_in"] + w["x_out"]) / 2; mid_new = (w["tin"] + w["tout"]) / 2
        new_lat = mid_new + (lat - mid_old)
        dl = (new_lat - lat) * side
        disp = dl[:, None] * n + (new_y - Fr[sel, 1])[:, None] * LEN + (new_z - Fr[sel, 2])[:, None] * UP
        P[sel] += disp * inside[:, None]
        w["c"] = n * (d + side * mid_new) + LEN * w["ty"] + UP * w["tz"]
        w["ax"] = n * side
        w["rr"] = Rall
        w["alim"] = (w["tin"] - mid_new - 0.05 * width, w["tout"] - mid_new + 0.05 * width)
    # shared cross-section: median of every wheel's own profile (outer face pointing outward)
    profs = []
    for w in found:
        p_ = revolve_regularize(w["sel"], w["c"], w["ax"], w["rr"], a_lim=w["alim"], apply=False)
        if p_ is not None:
            profs.append(p_)
    if not profs:
        return []
    ctr = (float(np.median([p_["ac"] for p_ in profs])), float(np.median([p_["rc"] for p_ in profs])))
    # re-measure every wheel about the shared section centre, then take the median profile
    profs = [revolve_regularize(w["sel"], w["c"], w["ax"], w["rr"], a_lim=w["alim"], apply=False, centre=ctr) for w in found]
    stack = np.stack([p_["rho"] for p_ in profs if p_ is not None])
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore")
        rho = np.nanmedian(stack, 0)
    shared = {"ac": ctr[0], "rc": ctr[1], "rho": rho}
    for w in found:
        revolve_regularize(w["sel"], w["c"], w["ax"], w["rr"], a_lim=w["alim"], prof=shared, name="wheel")
    out = []
    for w in found:
        out.append({"kind": "wheel", "side": "left" if w["side"] > 0 else "right", "radius": round(w["rr"], 4),
                    "radius_was": round(w["r"], 4), "roundness_was": round(w["roundness"], 4),
                    "centre": np.round(w["c"], 4).tolist()})
    log(f"round parts: {len(found)} wheels, radius {Rall:.4f} (were " +
        ", ".join(f"{w['r']:.4f}" for w in found) + "), roundness was " +
        ", ".join(f"{w['roundness']:.3f}" for w in found))
    return out


def ring_step(cands):
    """one-sided rings (steering wheel): RANSAC 3D circles with good angular coverage."""
    out = []
    Lr = np.ptp(frame(P)[:, 1])
    pool = cands.copy()
    for attempt in range(2):
        if len(pool) < 300:
            break
        sub = pool if len(pool) <= 20000 else rng.choice(pool, 20000, replace=False)
        X = P[sub]
        tree = kdt(X)
        bestc = None
        for it in range(1500):
            i = rng.integers(len(X))
            nb = tree.find_range(X[i], 0.12 * Lr)
            if len(nb) < 10:
                continue
            j, k = rng.choice(len(nb), 2, replace=False)
            a_, b_, c_ = X[i], np.array(nb[j][0]), np.array(nb[k][0])
            u, v = b_ - a_, c_ - a_
            nn = np.cross(u, v); ln = np.linalg.norm(nn)
            if ln < 1e-12:
                continue
            nn /= ln
            uu, vv, uv = u @ u, v @ v, u @ v
            den = 2 * (uu * vv - uv * uv)
            if den < 1e-18:
                continue
            s_ = vv * (uu - uv) / den; t_ = uu * (vv - uv) / den
            cc = a_ + s_ * u + t_ * v
            R = np.linalg.norm(a_ - cc)
            if not (0.025 * Lr < R < 0.09 * Lr):
                continue
            Y = X - cc
            h = Y @ nn
            rv = Y - h[:, None] * nn
            rr = np.linalg.norm(rv, axis=1)
            dist = np.hypot(rr - R, h)
            inl = dist < 0.14 * R
            if inl.sum() < 150:
                continue
            e1 = (a_ - cc) / R; e2 = np.cross(nn, e1)
            th = np.arctan2(rv[inl] @ e2, rv[inl] @ e1)
            cov = len(np.unique(((th + np.pi) / (2 * np.pi) * 36).astype(int) % 36))
            sc = cov * 1000 + inl.sum() / len(X)
            if cov >= 32 and (bestc is None or sc > bestc[0]):
                bestc = (sc, cc, nn, R, cov, int(inl.sum()))
        if bestc is None:
            break
        _, cc, nn, R, cov, ninl = bestc
        # refine: plane by PCA of inliers, circle fit in plane
        for _ in range(3):
            Y = P[pool] - cc
            h = Y @ nn; rv = Y - h[:, None] * nn; rr = np.linalg.norm(rv, axis=1)
            inl = np.hypot(rr - R, h) < 0.14 * R
            Q = P[pool][inl]
            cq = Q.mean(0)
            w_, V_ = np.linalg.eigh(np.cov((Q - cq).T)); nn = V_[:, 0]
            e1 = np.cross(nn, [0, 0, 1.0]) if abs(nn[2]) < 0.9 else np.cross(nn, [1.0, 0, 0]); e1 /= np.linalg.norm(e1)
            e2 = np.cross(nn, e1)
            x_, y_ = (Q - cq) @ e1, (Q - cq) @ e2
            cx, cy, R = circle_fit2(x_, y_)
            cc = cq + cx * e1 + cy * e2
        Y = P - cc
        h = Y @ nn; rv = Y - h[:, None] * nn; rr = np.linalg.norm(rv, axis=1)
        tube = np.hypot(rr - R, h)
        roundness = float(1 - np.std(rr[np.hypot(rr - R, h) < 0.12 * R]) / R)
        sel = np.nonzero(tube < 0.35 * R)[0]
        tw = float(np.median(tube[tube < 0.14 * R]))           # tube thickness scale
        # regularize the rim tube: cross-section around the circle line, r_min keeps spokes/hub
        prof = revolve_regularize(sel, cc, nn, R, a_lim=(-0.3 * R, 0.3 * R), r_min=0.7, name="ring")
        if prof is not None:
            out.append({"kind": "ring", "radius": round(float(R), 4), "centre": np.round(cc, 4).tolist(),
                        "axis": np.round(nn, 3).tolist(), "coverage": cov / 36, "roundness_was": round(roundness, 4)})
            log(f"round parts: ring (steering-wheel-like) radius {R:.4f}, coverage {cov}/36, roundness was {roundness:.3f}")
        pool = np.setdiff1d(pool, sel)
        break        # one ring per model for now (the driver's steering wheel)
    return out


# ---------------------------------------------------------------- 3. symmetrize
def symmetrize(rounds=3, t1=None, t2=None):
    t1 = t1 or 4.0 * TAU; t2 = t2 or 10.0 * TAU
    onesided = None
    for rd in range(rounds):
        bvh = BVHTree.FromPolygons([tuple(p) for p in P], [tuple(f) for f in F], all_triangles=True)
        VN = vnormals(P)
        M = reflect(P, n, d)
        MN = VN - 2.0 * (VN @ n)[:, None] * n
        Q = np.empty_like(P); dist = np.empty(NV); agree = np.empty(NV)
        for i in range(NV):
            loc, nor, idx, dd = bvh.find_nearest(Vector(M[i]))
            if loc is None:
                Q[i] = M[i]; dist[i] = 1e9; agree[i] = 0; continue
            Q[i] = loc; dist[i] = dd; agree[i] = MN[i] @ np.array(nor)
        w0 = np.clip((t2 - dist) / (t2 - t1), 0, 1) * np.clip((agree - 0.2) / 0.4, 0, 1)
        ws = smooth(w0, 12)
        w = w0 * np.clip((ws - 0.3) / 0.35, 0, 1)
        w *= (1 - round_lock)
        if rd == 0:
            onesided = (smooth((dist > t2).astype(float), 8) > 0.6)
        target = 0.5 * (P + reflect(Q, n, d))
        disp = (target - P) * w[:, None]
        disp = smooth(disp, 6)
        ln = np.linalg.norm(disp, axis=1); cap = t2
        disp *= np.minimum(1, cap / np.maximum(ln, 1e-12))[:, None]
        P[:] += disp
        np.maximum(moved_mask, w, out=moved_mask)
        log(f"symmetrize round {rd + 1}: {np.mean(w > 0.5):.2%} of the surface matched its mirror, "
            f"mean move {np.mean(np.linalg.norm(disp, axis=1)) / DIAG * 100:.3f}% of size")
    return onesided


rounds = []
if vehicle and not A.no_round:
    rounds += wheels_step()
if not A.no_sym and SYM0 >= A.min_sym:
    onesided = symmetrize()
    if vehicle and not A.no_round and onesided is not None:
        cand = np.nonzero(onesided & (round_lock < 0.5))[0]
        rounds += ring_step(cand)
        # the ring moved: settle its surroundings a bit
else:
    log(f"symmetrize skipped (symmetry {SYM0:.2f} < {A.min_sym})")

S_new = samples(P, 24000)
SYM1, _ = sym_score(S_new, make_bvh(P), n, d)
move = np.linalg.norm(P - P0, axis=1)
report.update({"symmetry_after": round(SYM1, 4), "round_parts": rounds,
               "wheels": sum(1 for r in rounds if r["kind"] == "wheel"), "rings": sum(1 for r in rounds if r["kind"] == "ring"),
               "max_move": float(move.max() / DIAG), "mean_move": float(move.mean() / DIAG),
               "moved_share": float(np.mean(move > 0.001 * DIAG))})
log(f"symmetry {SYM0:.3f} -> {SYM1:.3f}; moved {report['moved_share']:.1%} of vertices, "
    f"largest move {report['max_move'] * 100:.2f}% of size")

# ---------------------------------------------------------------- 4. write back (positions + rotated normals)
VN1 = vnormals(P)
for oi, o in enumerate(objs):
    me = o.data
    a0, a1 = offs[oi], offs[oi + 1]
    Minv = np.linalg.inv(np.array(o.matrix_world, np.float64))
    ids = inv[a0:a1]
    newc = P[ids] @ Minv[:3, :3].T + Minv[:3, 3]
    nl = len(me.loops)
    lv = np.empty(nl, np.int64); me.loops.foreach_get("vertex_index", lv)
    cn = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3).astype(np.float64)
    me.vertices.foreach_set("co", newc.ravel().astype(np.float32))
    # rotate each corner normal by the rotation that took the old vertex normal to the new one
    vo, vn_ = VN0[ids][lv], VN1[ids][lv]
    k = np.cross(vo, vn_); s = np.linalg.norm(k, axis=1); c = np.sum(vo * vn_, 1)
    kk = k / np.maximum(s, 1e-12)[:, None]
    rot = cn * c[:, None] + np.cross(kk, cn) * s[:, None] + kk * np.sum(kk * cn, 1)[:, None] * (1 - c)[:, None]
    rot /= np.maximum(np.linalg.norm(rot, axis=1, keepdims=True), 1e-12)
    me.update()
    me.normals_split_custom_set([tuple(v) for v in rot])
    me.update()
for o in bpy.context.scene.objects:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=A.dst, export_format="GLB", export_apply=False)
report["log"] = LOG
report["seconds"] = round(time.time() - T0, 1)
if A.report:
    json.dump(report, open(A.report, "w"), indent=1)
print("GEOFIX_OK", A.dst)
