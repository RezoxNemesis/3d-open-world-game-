# OREZ Forge "object mode" stage 2: take the AI (TRELLIS) model and make it match every reference view.
#   1. register: find the turn of the AI model that best matches the views, then scale each axis to the measured size
#   2. fit: pull the outline of the model onto each view's outline (silhouette-driven vertex moves + smoothing)
#   3. paint: every texel of the AI model's own UV atlas takes colour from the views that really SEE it
#      (orthographic depth test + facing weight); texels no view sees keep the AI texture
#   4. glass (cars): dark, low-saturation texels above the belt line become a separate glossy glass material
#   python3 fit.py <model.glb from TRELLIS> <blueprint dir> out.glb [--category car|prop] [--iters 8]
import argparse, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import trimesh

ap = argparse.ArgumentParser()
ap.add_argument('model'); ap.add_argument('bp'); ap.add_argument('out')
ap.add_argument('--category', default='prop')
ap.add_argument('--iters', type=int, default=0)        # outline fitting OFF by default: it damages the AI shape
ap.add_argument('--tex', type=int, default=2048)
ap.add_argument('--tris', type=int, default=0)
ap.add_argument('--yaw', type=float, default=None)      # skip the search
ap.add_argument('--person', type=int, default=0)        # a standing person: strip any ground disc / pedestal the AI added
ap.add_argument('--report', default='')
ap.add_argument('--paint', type=float, default=0.0)
ap.add_argument('--rear', type=float, default=-1)      # paint the back view onto rear-facing surfaces (-1 = auto: cars)    # 0 = keep the AI texture only
a = ap.parse_args()
D = a.bp
bp = json.load(open(f'{D}/bp.json'))
L, H = bp['L'], bp['H']
s_side = bp['scale']

def load(v):
    p = f'{D}/{v}.png'
    if not os.path.exists(p): return None
    return (np.asarray(Image.open(p).convert('RGB')), np.asarray(Image.open(f'{D}/{v}_mask.png')) > 127)
views = {v: load(v) for v in ('side', 'top', 'front', 'back')}
views = {k: v for k, v in views.items() if v is not None}

# ---- view geometry (same conventions as hull.py: x front->rear, y = right, z up; front of object at x=0)
gpx = bp['ground_px']
def bot_of(m): return np.nonzero(m.any(1))[0].max()
def top_of(m): return np.nonzero(m.any(1))[0].min()
P = {'side': lambda x, y, z: (x / s_side, gpx - z / s_side)}
DIR = {'side': np.array([0, -1.0, 0]), 'front': np.array([-1.0, 0, 0]), 'back': np.array([1.0, 0, 0]), 'top': np.array([0, 0, 1.0])}
W = bp.get('W', 1.0)
if 'front' in views:
    fm = views['front'][1]; sf = H / (bot_of(fm) - top_of(fm)); gf = bot_of(fm); ucf = fm.shape[1] / 2
    P['front'] = lambda x, y, z, sf=sf, gf=gf, ucf=ucf: (ucf - y / sf, gf - z / sf)
    W = fm.shape[1] * sf
if 'back' in views:
    bm = views['back'][1]; sb = H / (bot_of(bm) - top_of(bm)); gb = bot_of(bm); ucb = bm.shape[1] / 2
    P['back'] = lambda x, y, z, sb=sb, gb=gb, ucb=ucb: (ucb + y / sb, gb - z / sb)
if 'top' in views:
    tm = views['top'][1]; Ht, Wt = tm.shape; st = W / Ht
    P['top'] = lambda x, y, z, Wt=Wt, st=st, Ht=Ht: (x / L * Wt, Ht / 2 - y / st)
# a side view shows the object's LEFT (y<0) side; the right side is assumed mirror-alike
SDF = {}
RAWM = {}
for v, (img, m) in views.items():
    rp = f'{D}/{v}_mask_raw.png'
    if os.path.exists(rp): m = np.asarray(Image.open(rp)) > 127      # with the gaps: fit to the real outline
    RAWM[v] = m
    inside = ndi.distance_transform_edt(m); outside = ndi.distance_transform_edt(~m)
    SDF[v] = outside - inside                                    # >0 outside the picture outline (px)

# ---- load the AI model (keep its UVs + texture)
sc = trimesh.load(a.model, force='scene')
geoms = [g for g in sc.dump() if isinstance(g, trimesh.Trimesh)]
mesh = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]
V0 = mesh.vertices.copy()                                        # glTF frame: Y up
print('AI model', len(mesh.vertices), 'verts', len(mesh.faces), 'faces')
# floaters: little bits of geometry the generator leaves away from the object stretch its bounding box (and then the
# whole model gets squeezed to the measured size). Keep the main body and whatever touches its box.
try:
    # (not for people: their AI meshes come in many small pieces, and a ground disc would be the "main body")
    cc = trimesh.graph.connected_components(mesh.face_adjacency, nodes=np.arange(len(mesh.faces)), min_len=1) if not a.person else []
    if len(cc) > 1:
        nF = len(mesh.faces); yall = np.ptp(mesh.vertices[:, 1])
        big = [c_ for c_ in cc if len(c_) > 0.02 * nF and np.ptp(mesh.vertices[np.unique(mesh.faces[c_])][:, 1]) > 0.1 * yall] or [max(cc, key=len)]
        # the keep-box is where almost all of the model is (robust percentiles), not just the biggest pieces: a
        # generated car's roof, pillars and glass often come as many small pieces above the body and must stay
        lo_, hi_ = np.percentile(mesh.vertices, 0.5, axis=0), np.percentile(mesh.vertices, 99.5, axis=0)
        vm = mesh.vertices[np.unique(mesh.faces[np.concatenate(big)])]
        lo_, hi_ = np.minimum(lo_, vm.min(0)), np.maximum(hi_, vm.max(0)); mg = (hi_ - lo_) * 0.06
        keep_faces = np.ones(len(mesh.faces), bool)
        for comp in cc:
            if len(comp) > 0.02 * nF: continue
            vc = mesh.vertices[np.unique(mesh.faces[comp])]
            outside = np.any(vc.max(0) < lo_ - mg) or np.any(vc.min(0) > hi_ + mg)
            if outside: keep_faces[comp] = False
        if (~keep_faces).sum():
            print('floaters removed: %d faces' % int((~keep_faces).sum()))
            mesh.update_faces(keep_faces); mesh.remove_unreferenced_vertices(); V0 = mesh.vertices.copy()
except Exception as e:
    print('floater check skipped', e)
if a.person:
    # the 3-D generator sometimes stands a person on a round base. Faces in the lowest few percent that reach far outside
    # the feet are that base: drop them (the feet themselves stay)
    y = V0[:, 1]; y0, y1 = y.min(), y.max(); hgt_ = y1 - y0
    fc = V0[mesh.faces].mean(1)
    feet = (fc[:, 1] > y0 + 0.04 * hgt_) & (fc[:, 1] < y0 + 0.12 * hgt_)
    low = fc[:, 1] < y0 + 0.05 * hgt_
    if feet.sum() > 20 and low.sum() > 20:
        fx0, fx1 = np.percentile(fc[feet, 0], [1, 99]); fz0, fz1 = np.percentile(fc[feet, 2], [1, 99])
        lx = np.ptp(fc[low, 0]); fw = fx1 - fx0
        if lx > fw * 1.4:
            pad = 0.03 * hgt_
            outside = low & ((fc[:, 0] < fx0 - pad) | (fc[:, 0] > fx1 + pad) | (fc[:, 2] < fz0 - pad) | (fc[:, 2] > fz1 + pad))
            thin = low & (np.abs(mesh.face_normals[:, 1]) > 0.6) & ~((fc[:, 0] > fx0 - pad) & (fc[:, 0] < fx1 + pad) & (fc[:, 2] > fz0 - pad) & (fc[:, 2] < fz1 + pad) & (fc[:, 1] > y0 + 0.02 * hgt_))
            drop = outside | thin
            keepf = ~drop
            mesh.update_faces(keepf); mesh.remove_unreferenced_vertices()
            # anything left lower than the soles (the disc's underside under the feet) goes too
            fc2 = mesh.vertices[mesh.faces].mean(1); ys = mesh.vertices[:, 1]
            sole = np.percentile(fc2[(fc2[:, 1] < ys.min() + 0.12 * hgt_), 1], 2) if len(fc2) else ys.min()
            print('pedestal removed: %d faces (base %.2f wide vs feet %.2f)' % (int(drop.sum()), lx, fw))
            V0 = mesh.vertices.copy()

def to_obj(Vg, yaw):
    # glTF (X, Y up, Z) -> object frame (x along length, y right, z up) after turning by yaw about the up axis
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    X, Yu, Z = Vg[:, 0], Vg[:, 1], Vg[:, 2]
    xr = c * X - s * Z; zr = s * X + c * Z
    return np.stack([zr, xr, Yu], 1)

def normalise(Vo):
    mn, mx = Vo.min(0), Vo.max(0)
    tgt = np.array([L, W, H])
    out = (Vo - mn) / np.maximum(mx - mn, 1e-6) * tgt
    out[:, 1] -= W / 2
    return out

def raster_sil(Vo, F, v, shape):
    u, w = P[v](Vo[:, 0], Vo[:, 1], Vo[:, 2])
    import cv2
    img = np.zeros(shape, np.uint8)
    tri = np.stack([u, w], 1)[F].astype(np.int32)
    cv2.fillPoly(img, list(tri), 1)
    return img > 0

def score(Vo, F):
    ious = {}
    for v, (img, m) in views.items():
        mr_ = RAWM.get(v, m)
        s = raster_sil(Vo, F, v, mr_.shape)
        ious[v] = (s & mr_).sum() / max(1, (s | mr_).sum())
    return float(np.mean(list(ious.values()))), ious

def missing(Vo, F):
    """Completeness: where a view's picture has the object but the model doesn't (a missing roof, panel or end).
    The largest missing patch per view: its share of the picture's outline and where it sits (top/middle/bottom)."""
    out = {}
    for v, (img, m) in views.items():
        mr_ = RAWM.get(v, m)
        s = raster_sil(Vo, F, v, mr_.shape)
        miss = ndi.binary_opening(mr_ & ~s, iterations=2)
        lab, n = ndi.label(miss)
        if not n:
            out[v] = {'frac': 0.0}; continue
        sizes = ndi.sum(miss, lab, range(1, n + 1)); k = int(np.argmax(sizes)) + 1
        ys_ = np.nonzero(lab == k)[0]; rows = np.nonzero(mr_.any(1))[0]
        rel = (ys_.mean() - rows.min()) / max(1, rows.max() - rows.min())
        out[v] = {'frac': round(float(sizes[k - 1] / max(1, mr_.sum())), 4),
                  'where': 'top' if rel < 0.33 else ('bottom' if rel > 0.67 else 'middle')}
    return out

F = mesh.faces
Fs = F[np.random.default_rng(0).choice(len(F), min(len(F), 40000), replace=False)]
if a.yaw is None:
    best = None
    # a long thing (bus, car, bench) must lie along its length: turns that would stretch its width into its length are out
    def proportion_ok(yaw):
        Vr = to_obj(V0, yaw); ex = Vr.max(0) - Vr.min(0)
        tr = L / max(W, 1e-3); mr = ex[0] / max(ex[1], 1e-3)
        return not ((tr > 1.4 and mr < 1.0) or (tr < 1 / 1.4 and mr > 1.0))
    for yaw in range(0, 360, 15):
        if not proportion_ok(yaw): continue
        sc_, _ = score(normalise(to_obj(V0, yaw)), Fs)
        if best is None or sc_ > best[0]: best = (sc_, yaw)
    y0 = best[1]
    for yaw in np.arange(y0 - 12, y0 + 13, 3):
        if not proportion_ok(yaw): continue
        sc_, _ = score(normalise(to_obj(V0, yaw)), Fs)
        if sc_ > best[0]: best = (sc_, yaw)
    # square it up: man-made things (vehicles, carts, benches, booths) sit square to their own footprint. The turn whose
    # footprint box is smallest is the model's true axis; prefer it (or a quarter turn of it) unless the free search
    # is clearly better, so a car never comes out 15 degrees askew with its wheels and cabin poking through the sides.
    sub = V0[np.random.default_rng(1).choice(len(V0), min(len(V0), 30000), replace=False)]
    areas = []
    for t in np.arange(0, 90, 1.0):
        Vr = to_obj(sub, t); ex = Vr.max(0) - Vr.min(0); areas.append((ex[0] * ex[1], t))
    t_sq = min(areas)[1]
    sq = None
    for k in range(4):
        yv = (t_sq + 90 * k) % 360
        if not proportion_ok(yv): continue
        sc_, _ = score(normalise(to_obj(V0, yv)), Fs)
        if sq is None or sc_ > sq[0]: sq = (sc_, yv)
    if sq is not None and not a.person and (a.category == 'car' or sq[0] >= best[0] - 0.03):
        print('squared to its footprint: yaw %.0f (free search %.0f, %.3f vs %.3f)' % (sq[1], best[1], sq[0], best[0]))
        best = sq
    yaw = best[1]
else:
    yaw = a.yaw
Vo = normalise(to_obj(V0, yaw))
s0, i0 = score(Vo, F)
print('registered yaw %.0f  IoU %.3f' % (yaw, s0), {k: round(x, 3) for k, x in i0.items()})

# ---- silhouette fit: move outline vertices onto each picture's outline (in that picture's plane only)
def grad_px(sdf, u, w):
    gy, gx = np.gradient(sdf)
    ui = np.clip(np.round(u).astype(int), 0, sdf.shape[1] - 1); wi = np.clip(np.round(w).astype(int), 0, sdf.shape[0] - 1)
    return sdf[wi, ui], gx[wi, ui], gy[wi, ui]
adj = mesh.vertex_neighbors
nbr_idx = np.concatenate([np.array(n, int) for n in adj]); nbr_cnt = np.array([len(n) for n in adj])
nbr_row = np.repeat(np.arange(len(adj)), nbr_cnt)
def laplace(Vx, k=0.5):
    acc = np.zeros_like(Vx); np.add.at(acc, nbr_row, Vx[nbr_idx])
    avg = acc / np.maximum(nbr_cnt, 1)[:, None]
    return Vx + k * (avg - Vx)
PXS = {}
for v in views:   # metres per pixel in that view
    if v == 'side': PXS[v] = s_side
    elif v == 'front': PXS[v] = sf
    elif v == 'back': PXS[v] = sb
    else: PXS[v] = st
AX = {'side': (0, 2), 'front': (1, 2), 'back': (1, 2), 'top': (0, 1)}
SGN = {'side': (1, -1), 'front': (-1, -1), 'back': (1, -1), 'top': (L, -1)}
bestV, bestS = Vo.copy(), score(Vo, Fs)[0]
for it in range(a.iters):
    tmp = trimesh.Trimesh(Vo, F, process=False)
    N = tmp.vertex_normals
    disp = np.zeros_like(Vo); wsum = np.zeros(len(Vo))
    for v in views:
        d = DIR[v]
        rim = 1.0 - np.abs(N @ d)                             # 1 on the outline as this picture sees it
        rim = np.clip((rim - 0.55) / 0.45, 0, 1)
        u, w = P[v](Vo[:, 0], Vo[:, 1], Vo[:, 2])
        sdv, gx, gy = grad_px(SDF[v], u, w)
        gn = np.sqrt(gx ** 2 + gy ** 2) + 1e-6
        step = -np.clip(sdv, -40, 40)                         # px to move along the outward gradient (neg = inward)
        mu, mw = step * gx / gn, step * gy / gn               # pixel move
        # pixel move -> metres in object axes
        i0_, i1_ = AX[v]; ps = PXS[v]
        dm = np.zeros_like(Vo)
        if v == 'top':
            dm[:, 0] = mu * (L / views['top'][1].shape[1]); dm[:, 1] = -mw * ps
        elif v == 'side':
            dm[:, 0] = mu * ps; dm[:, 2] = -mw * ps
        elif v == 'front':
            dm[:, 1] = -mu * ps; dm[:, 2] = -mw * ps
        else:
            dm[:, 1] = mu * ps; dm[:, 2] = -mw * ps
        # outside the picture: everyone pulls in; inside: only outline vertices push out
        wgt = np.where(sdv > 0, 1.0, rim)
        disp += dm * wgt[:, None]; wsum += wgt
    dsp = disp / np.maximum(wsum, 1)[:, None]
    for _ in range(6): dsp = laplace(dsp, 0.6)              # smooth the move field, not the shape: keeps detail
    Vo = Vo + 0.5 * dsp
    s1, i1 = score(Vo, Fs)
    print(' fit iter', it, 'IoU %.3f' % s1, {k: round(float(x), 3) for k, x in i1.items()})
    if s1 > bestS: bestV, bestS = Vo.copy(), s1
    elif s1 < bestS - 0.01: break
Vo = bestV
Vo[:, 2] -= Vo[:, 2].min()
s1, i1 = score(Vo, F)

if a.paint <= 0:
    keep = mesh.copy(); keep.vertices = Vo
    # colour match (safe, global): the AI texture's paint drifts (yellow cab -> orange). Move the texture's colour
    # statistics (Lab mean/std of the bright, saturated paint) to the reference pictures' paint statistics.
    import cv2
    try:
        bct = keep.visual.material.baseColorTexture
        T = np.asarray(bct.convert('RGB')).astype(np.uint8)
        ref = np.concatenate([views[v][0][views[v][1]] for v in views]).astype(np.uint8)
        def paint_px(px):
            mx = px.max(1).astype(float); sat = (mx - px.min(1)) / np.maximum(mx, 1)
            return px[(sat > 0.35) & (mx > 60)]
        rl = cv2.cvtColor(paint_px(ref)[None], cv2.COLOR_RGB2LAB)[0].astype(float)
        tl_all = cv2.cvtColor(T, cv2.COLOR_RGB2LAB).astype(float)
        tp = paint_px(T.reshape(-1, 3))
        tl = cv2.cvtColor(tp[None], cv2.COLOR_RGB2LAB)[0].astype(float)
        # only for a coloured body (yellow cab, blue sedan): on a white / grey / black body the "paint" pixels are just
        # lamps and stickers, and pulling everything toward them turned black bumpers brown
        frac_r = len(rl) / max(1, len(ref)); frac_t = len(tp) / max(1, T.shape[0] * T.shape[1])
        print('colour match: coloured share picture %.2f texture %.2f' % (frac_r, frac_t))
        if len(rl) > 500 and len(tl) > 500 and frac_r > 0.22 and frac_t > 0.12:
            mt, st_ = tl.mean(0), tl.std(0) + 1e-3; mr, sr = rl.mean(0), rl.std(0) + 1e-3
            k = np.clip(sr / st_, 0.7, 1.4)
            mask = (((T.max(2).astype(float) - T.min(2)) / np.maximum(T.max(2), 1) > 0.25) & (T.max(2) > 60))[..., None]
            adj = (tl_all - mt) * k + mr
            adj[..., 0] = tl_all[..., 0] * 0.7 + adj[..., 0] * 0.3          # keep the AI shading/lightness mostly
            out_l = np.where(mask, adj, tl_all)
            T2 = cv2.cvtColor(np.clip(out_l, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
            keep.visual.material.baseColorTexture = Image.fromarray(T2)
            print('colour match: AI paint Lab', np.round(mt, 1), '-> picture', np.round(mr, 1))
    except Exception as e:
        print('colour match skipped:', e)
    Tm = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, -L / 2], [0, 0, 0, 1]], float)
    # rear fill: the AI only saw the 3/4 front, so its rear is guessed. Where a surface faces straight back and the
    # back picture really sees it (depth test), take the back picture's colour; feathered by how squarely it faces.
    rear = a.rear if a.rear >= 0 else (1.0 if a.category == 'car' else 0.0)
    if rear > 0 and 'back' in views and i0.get('back', 0) > 0.8:
        import cv2
        T = np.asarray(keep.visual.material.baseColorTexture.convert('RGB')).astype(np.float32)
        TH_, TW_ = T.shape[:2]
        uvk = keep.visual.uv; Fk = keep.faces; Vk = keep.vertices
        Nk = trimesh.Trimesh(Vk, Fk, process=False).vertex_normals
        d = DIR['back']
        fn = trimesh.Trimesh(Vk, Fk, process=False).face_normals
        sel = np.nonzero(fn @ d > 0.45)[0]                                  # faces turned toward the back camera
        img, mk = views['back']
        zb = np.full(mk.shape, np.inf, np.float32)
        u_, w_ = P['back'](Vk[:, 0], Vk[:, 1], Vk[:, 2]); dep_ = -(Vk @ d)
        order = np.argsort(-dep_[Fk].mean(1))
        for i in order:
            cv2.fillPoly(zb, [np.stack([u_[Fk[i]], w_[Fk[i]]], 1).astype(np.int32)], float(dep_[Fk[i]].min()))
        acc = np.zeros((TH_, TW_, 3), np.float32); wt = np.zeros((TH_, TW_), np.float32)
        puv = np.stack([uvk[:, 0] * (TW_ - 1), (1 - uvk[:, 1]) * (TH_ - 1)], 1)
        for fi in sel:
            f = Fk[fi]; t = puv[f]
            x0, y0 = np.floor(t.min(0)).astype(int); x1, y1 = np.ceil(t.max(0)).astype(int) + 1
            gx_, gy_ = np.meshgrid(np.arange(max(0, x0), min(TW_, x1)), np.arange(max(0, y0), min(TH_, y1)))
            if gx_.size == 0: continue
            px = gx_.ravel() + 0.0; py = gy_.ravel() + 0.0
            (ax_, ay_), (bx, by), (cx, cy) = t
            den = (by - cy) * (ax_ - cx) + (cx - bx) * (ay_ - cy)
            if abs(den) < 1e-12: continue
            l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
            l2 = ((cy - ay_) * (px - cx) + (ax_ - cx) * (py - cy)) / den
            l3 = 1 - l1 - l2
            ins = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
            if not ins.any(): continue
            Lb = np.stack([l1[ins], l2[ins], l3[ins]], 1)
            P3 = Lb @ Vk[f]; N3 = Lb @ Nk[f]; N3 /= np.linalg.norm(N3, axis=1, keepdims=True) + 1e-9
            uu, ww = P['back'](P3[:, 0], P3[:, 1], P3[:, 2])
            ui = np.clip(np.round(uu).astype(int), 0, mk.shape[1] - 1); wi = np.clip(np.round(ww).astype(int), 0, mk.shape[0] - 1)
            vis = (-(P3 @ d)) <= zb[wi, ui] + 0.03 * max(L, H)
            fac = np.clip((N3 @ d - 0.45) / 0.35, 0, 1) ** 2
            w = rear * fac * vis * mk[wi, ui]
            xi = gx_.ravel()[ins]; yi = gy_.ravel()[ins]
            acc[yi, xi] = img[wi, ui].astype(np.float32) * w[:, None]; wt[yi, xi] = w
        if wt.max() > 0:
            # match the photo's brightness to the AI texture around it (photo light vs baked light)
            m_ = wt > 0.5
            if m_.sum() > 200:
                ph = acc[m_] / wt[m_][:, None]; ai = T[m_]
                gain = np.clip(np.median(ai, 0) / np.maximum(np.median(ph, 0), 1), 0.7, 1.3)
                acc *= gain
            wt_s = cv2.GaussianBlur(wt, (0, 0), 1.2)
            col = acc / np.maximum(wt, 1e-6)[..., None]
            T = T * (1 - wt_s[..., None]) + np.nan_to_num(col) * wt_s[..., None]
            keep.visual.material.baseColorTexture = Image.fromarray(np.clip(T, 0, 255).astype(np.uint8))
            print('rear fill: %d texels from the back view' % int((wt > 0.3).sum()))
    keep.apply_transform(Tm)
    if np.linalg.det(Tm[:3, :3]) < 0: pass
    keep.export(a.out, include_normals=True)
    json.dump({'yaw': float(yaw), 'iou': s0, 'per_view': {k: float(x) for k, x in i0.items()}, 'size': [L, W, H],
               'missing': missing(Vo, F)}, open(a.out.replace('.glb', '_report.json'), 'w'), indent=1)
    print('wrote', a.out, '(AI shape + texture kept) IoU %.3f' % s0); sys.exit(0)
# ---- paint: bake the views into the AI model's own UV atlas with an orthographic depth test
mat = mesh.visual.material
uv = mesh.visual.uv
try:
    base = mat.baseColorTexture
except AttributeError:
    base = getattr(mat, 'image', None)
TS = a.tex
base_img = np.asarray(base.convert('RGB').resize((TS, TS), Image.LANCZOS)).astype(np.float32) if base is not None else np.full((TS, TS, 3), 128, np.float32)
# texel -> 3-D position + normal via UV rasterisation
pos = np.zeros((TS, TS, 3), np.float32); nor = np.zeros((TS, TS, 3), np.float32); cov = np.zeros((TS, TS), bool)
Nv = trimesh.Trimesh(Vo, F, process=False).vertex_normals
puv = np.stack([uv[:, 0] * (TS - 1), (1 - uv[:, 1]) * (TS - 1)], 1)
for f in F:
    t = puv[f]
    x0, y0 = np.floor(t.min(0)).astype(int); x1, y1 = np.ceil(t.max(0)).astype(int) + 1
    gx_, gy_ = np.meshgrid(np.arange(max(0, x0), min(TS, x1)), np.arange(max(0, y0), min(TS, y1)))
    if gx_.size == 0: continue
    px = gx_.ravel() + 0.0; py = gy_.ravel() + 0.0
    (ax_, ay_), (bx, by), (cx, cy) = t
    den = (by - cy) * (ax_ - cx) + (cx - bx) * (ay_ - cy)
    if abs(den) < 1e-12: continue
    l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
    l2 = ((cy - ay_) * (px - cx) + (ax_ - cx) * (py - cy)) / den
    l3 = 1 - l1 - l2; e = -0.5 / max(1.0, abs(den)) ** 0.5
    ins = (l1 >= e) & (l2 >= e) & (l3 >= e)
    if not ins.any(): continue
    Lb = np.stack([l1[ins], l2[ins], l3[ins]], 1)
    xi = gx_.ravel()[ins]; yi = gy_.ravel()[ins]
    pos[yi, xi] = Lb @ Vo[f]; nor[yi, xi] = Lb @ Nv[f]; cov[yi, xi] = True
nor /= np.linalg.norm(nor, axis=2, keepdims=True) + 1e-9
P3 = pos[cov]; N3 = nor[cov]
# depth buffers per view (orthographic): depth along the view direction, rendered at the picture's resolution
import cv2
def depth_map(v):
    img, m = views[v]; Hh, Ww = m.shape
    d = DIR[v]
    u, w = P[v](Vo[:, 0], Vo[:, 1], Vo[:, 2])
    depth = -(Vo @ d)                                           # smaller = nearer the camera
    zb = np.full((Hh, Ww), np.inf, np.float32)
    tri_u = u[F]; tri_w = w[F]; tri_d = depth[F]
    order = np.argsort(-tri_d.mean(1))                          # far first, near overwrite (painter's)
    for i in order:
        pts = np.stack([tri_u[i], tri_w[i]], 1).astype(np.int32)
        cv2.fillPoly(zb, [pts], float(tri_d[i].min()))
    return zb, u, w, depth
acc = base_img[cov] * 1.0; wsum = np.full(len(P3), 1.0, np.float32)    # the AI texture is the base
def sample(img, u, w):
    h, wd = img.shape[:2]
    u = np.clip(u, 0, wd - 1.001); w = np.clip(w, 0, h - 1.001)
    i0 = np.floor(w).astype(int); j0 = np.floor(u).astype(int); fu = (u - j0)[:, None]; fw = (w - i0)[:, None]
    im = img.astype(np.float32)
    return im[i0, j0] * (1 - fu) * (1 - fw) + im[i0, j0 + 1] * fu * (1 - fw) + im[i0 + 1, j0] * (1 - fu) * fw + im[i0 + 1, j0 + 1] * fu * fw
for v, (img, m) in views.items():
    zb, _, _, _ = depth_map(v)
    d = DIR[v]
    u, w = P[v](P3[:, 0], P3[:, 1], P3[:, 2])
    facing = np.clip(N3 @ d, 0, 1)                           # DIR points from the object toward that camera
    dep = -(P3 @ d)
    ui = np.clip(np.round(u).astype(int), 0, m.shape[1] - 1); wi = np.clip(np.round(w).astype(int), 0, m.shape[0] - 1)
    visible = dep <= zb[wi, ui] + 0.02 * max(L, H)
    wv = 4.0 * a.paint * np.clip((facing - 0.55) / 0.35, 0, 1) ** 2 * visible * m[wi, ui]
    if v == 'side':                                          # ... and the mirrored right side (y>0)
        Pm = P3.copy(); Pm[:, 1] *= -1; Nm = N3.copy(); Nm[:, 1] *= -1
        dm_ = -(Pm @ d); fm_ = np.clip(Nm @ d, 0, 1)
        um, wm = P[v](Pm[:, 0], Pm[:, 1], Pm[:, 2])
        uim = np.clip(np.round(um).astype(int), 0, m.shape[1] - 1); wim = np.clip(np.round(wm).astype(int), 0, m.shape[0] - 1)
        vis_m = dm_ <= zb[wim, uim] + 0.02 * max(L, H)
        wm_ = 4.0 * a.paint * np.clip((fm_ - 0.55) / 0.35, 0, 1) ** 2 * vis_m * m[wim, uim]
        use_m = wm_ > wv
        u = np.where(use_m, um, u); w = np.where(use_m, wm, w); wv = np.maximum(wv, wm_)
    smp = sample(img, u, w)
    diff = np.sqrt(((smp - base_img[cov]) ** 2).sum(1))
    wv = wv * np.exp(-np.maximum(diff - 40, 0) / 40)
    acc += smp * wv[:, None]; wsum += wv
col = acc / wsum[:, None]
tex = base_img.copy(); tex[cov] = col
# de-light like hull.py
lin = (np.clip(tex, 0, 255) / 255.0) ** 2.2
lum_l = lin @ np.array([0.2126, 0.7152, 0.0722])
k = np.where(lum_l > 0.45, 0.45 / np.maximum(lum_l, 1e-6), 1.0) ** 0.6
tex = 255.0 * np.clip(lin * k[..., None] * 0.85, 0, 1) ** (1 / 2.2)
# glass / roughness
satv = (tex.max(2) - tex.min(2)) / np.maximum(tex.max(2), 1); lumv = tex.mean(2)
rough = np.full((TS, TS), 0.35 if a.category == 'car' else 0.7, np.float32)
glass = np.zeros((TS, TS), bool)
if a.category == 'car':
    glass = cov & (lumv < 95) & (satv < 0.4) & (pos[..., 2] > H * 0.48)
    glass = ndi.binary_opening(glass, iterations=2)
    rough[glass] = 0.03
mr = np.zeros((TS, TS, 3), np.uint8); mr[..., 1] = (rough * 255).astype(np.uint8)
atlas = Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8))
mat_out = trimesh.visual.material.PBRMaterial(name='ForgeBody', baseColorTexture=atlas, metallicRoughnessTexture=Image.fromarray(mr),
                                              metallicFactor=1.0, roughnessFactor=1.0, alphaMode='OPAQUE')
out = trimesh.Trimesh(Vo, F, visual=trimesh.visual.TextureVisuals(uv=uv, material=mat_out), process=False)
if a.tris and len(out.faces) > a.tris:
    pass   # decimation that keeps UVs: done in Blender by the app (Decimate keeps UV seams)
Tm = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, -L / 2], [0, 0, 0, 1]], float)
out.apply_transform(Tm)
out.export(a.out, include_normals=True)
atlas.save(a.out.replace('.glb', '_atlas.png'))
rep = {'yaw': float(yaw), 'iou_registered': s0, 'iou_fitted': s1, 'per_view': {k: float(x) for k, x in i1.items()}, 'size': [L, W, H],
       'glass_texels': int(glass.sum()), 'missing': missing(Vo, F)}
json.dump(rep, open(a.report or a.out.replace('.glb', '_report.json'), 'w'), indent=1)
print('wrote', a.out, 'IoU %.3f -> %.3f' % (s0, s1))
