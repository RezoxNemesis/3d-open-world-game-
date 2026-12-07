# OREZ Forge core, step 2: carve a 3-D shape out of the orthographic view silhouettes (visual hull), smooth it, and
# paint it by projecting each view onto the faces that look at it. Category-independent (cars, props, furniture...);
# category steps (wheels, doors, rigs) run after this on the hull.
#   python3 hull.py <blueprint dir from blueprint.py> out.glb [--res 0.02] [--category car]
import sys, json, argparse
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
import trimesh

ap = argparse.ArgumentParser()
ap.add_argument('bp'); ap.add_argument('out')
ap.add_argument('--res', type=float, default=0.02)
ap.add_argument('--category', default='car')
ap.add_argument('--game', default='')                     # write <game>_body.glb/_wheel.glb/.json (game format) next to out
ap.add_argument('--round', type=float, default=0.0)        # >0: superellipse cross-sections (2 = round, 4 = rounded box) per height
ap.add_argument('--tris', type=int, default=60000)
ap.add_argument('--tex', type=int, default=2048)
ap.add_argument('--slack', type=float, default=0.03)     # front/back views are near-perspective: dilate them this much
a = ap.parse_args()
D = a.bp
bp = json.load(open(f'{D}/bp.json'))

def load(v):
    try:
        img = np.asarray(Image.open(f'{D}/{v}.png').convert('RGB'))
        m = np.asarray(Image.open(f'{D}/{v}_mask.png')) > 127
        return img, m
    except FileNotFoundError:
        return None, None

views = {v: load(v) for v in ('side', 'top', 'front', 'back')}
s = bp['scale']; L = bp['L']
side_img, side_m = views['side']
Hs, Ws = side_m.shape
gpx = bp['ground_px']
H = bp['H']

# per view: world (x, y, z) -> pixel (u, v). x: 0 front .. L rear, y: + = car's right, z: up from the ground
def bot_of(m):
    return np.nonzero(m.any(1))[0].max()

P = {}
P['side'] = lambda x, y, z: (x / s, gpx - z / s)
if views['front'][1] is not None:
    fm = views['front'][1]; Hf, Wf = fm.shape
    sf = H / (bot_of(fm) - np.nonzero(fm.any(1))[0].min())
    gf = bot_of(fm); ucf = Wf / 2
    P['front'] = lambda x, y, z: (ucf - y / sf, gf - z / sf)
    W = Wf * sf
if views['back'][1] is not None:
    bm = views['back'][1]; Hb, Wb = bm.shape
    sb = H / (bot_of(bm) - np.nonzero(bm.any(1))[0].min())
    gb = bot_of(bm); ucb = Wb / 2
    P['back'] = lambda x, y, z: (ucb + y / sb, gb - z / sb)
if 'W' in bp and 'front' not in P: W = bp['W']
if views['top'][1] is not None:
    tm = views['top'][1]; Ht, Wt = tm.shape
    st = W / Ht; vct = Ht / 2
    P['top'] = lambda x, y, z: (x / L * Wt, vct - y / st)
print('L %.2f W %.2f H %.2f' % (L, W, H))

# carve
r = a.res
xs = np.arange(0, L, r) + r / 2
ys = np.arange(-W / 2, W / 2, r) + r / 2
zs = np.arange(0, H, r) + r / 2
X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
occ = np.ones(X.shape, bool)
for v, (img, m) in views.items():
    if m is None or v not in P: continue
    if v in ('front', 'back'):
        m = ndi.binary_dilation(m, iterations=max(1, int(a.slack * m.shape[1])))
    if v == 'top' and a.category == 'car':
        # mirrors stick out of the top silhouette and would extrude a fin down the door: open them away
        k = max(3, int(0.06 * m.shape[0]))
        m = ndi.binary_opening(m, structure=np.ones((k, k), bool))
    u, w = P[v](X, Y, Z)
    ui = np.round(u).astype(int); wi = np.round(w).astype(int)
    ok = (ui >= 0) & (ui < m.shape[1]) & (wi >= 0) & (wi < m.shape[0])
    hit = np.zeros(X.shape, bool)
    hit[ok] = m[wi[ok], ui[ok]]
    occ &= hit
    print(v, 'keeps %.1f%%' % (100 * occ.mean()))

# rounded objects: four silhouettes give a square-ish hull; carve each horizontal slice to the superellipse that fits
# its x and y extents (protrusions like nozzles widen their own slices, the silhouettes still trim them)
if a.round > 0:
    pw = a.round
    for k in range(occ.shape[2]):
        sl = occ[:, :, k]
        if not sl.any(): continue
        ii, jj = np.nonzero(sl)
        cx_, cy_ = (xs[ii.min()] + xs[ii.max()]) / 2, (ys[jj.min()] + ys[jj.max()]) / 2
        ax_ = (xs[ii.max()] - xs[ii.min()]) / 2 + r; ay_ = (ys[jj.max()] - ys[jj.min()]) / 2 + r
        e = np.abs((xs[:, None] - cx_) / ax_) ** pw + np.abs((ys[None, :] - cy_) / ay_) ** pw
        occ[:, :, k] = sl & (e <= 1.0)

# category: car -> hollow wheel arches, wheels become separate parts
parts = {}
if a.category == 'car':
    R = bp['R']; tw = 0.24
    # body half-width at the axles at wheel-centre height (mirrors excluded): the tyre's outer face sits flush there
    hws = []
    for wx in (bp['wheel_front'], bp['wheel_rear']):
        i = min(len(xs) - 1, int(wx / r)); k = min(len(zs) - 1, int(R / r))
        cols = np.nonzero(occ[max(0, i - 3):i + 4, :, max(0, k - 3):k + 4].any((0, 2)))[0]
        hws.append((ys[cols.max()] - ys[cols.min()]) / 2 if len(cols) else W / 2)
    HWB = float(min(hws))
    for name, wx in (('front', bp['wheel_front']), ('rear', bp['wheel_rear'])):
        d = np.sqrt((X - wx) ** 2 + (Z - R) ** 2)
        occ &= ~((d < R * 1.1) & (np.abs(Y) > HWB - tw - 0.06))
    occ &= Z > 0.13                                        # floor shadow left in the side mask / under-tray
    parts['wheels'] = [(bp['wheel_front'], R), (bp['wheel_rear'], R)]

# thin fins (a mirror seen in the top + front views lines up with the body below it) -> open each cross-section
rr = max(2, int(round(0.05 / r)))
yy, zz = np.mgrid[-rr:rr + 1, -rr:rr + 1]
st2 = (yy ** 2 + zz ** 2 <= rr * rr)[None]
if a.category == 'car': occ = ndi.binary_opening(occ, structure=st2)
occ = ndi.binary_opening(occ, iterations=1)
lab, n = ndi.label(occ)
if n > 1:
    occ = lab == 1 + int(np.argmax(ndi.sum(occ, lab, range(1, n + 1))))
pad = np.pad(occ, 1).astype(np.float32)
pad = ndi.gaussian_filter(pad, 1.0)
verts, faces, normals, _ = measure.marching_cubes(pad, 0.5, spacing=(r, r, r))
verts = verts - r + np.array([xs[0], ys[0], zs[0]])
mesh = trimesh.Trimesh(verts, faces, process=True)
if mesh.volume < 0: mesh.invert()
trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=25)
print('hull tris', len(mesh.faces))

# ---- bake: unwrap, then every texel takes a weighted blend of all views that face it (no seams) ----
import xatlas
mesh = mesh.simplify_quadric_decimation(face_count=min(len(mesh.faces), a.tris))
vmap, idx, uvs = xatlas.parametrize(mesh.vertices, mesh.faces)
V = mesh.vertices[vmap]; N = mesh.vertex_normals[vmap]
TS = a.tex
pos = np.zeros((TS, TS, 3), np.float32); nor = np.zeros((TS, TS, 3), np.float32); cov = np.zeros((TS, TS), bool)
puv = uvs * (TS - 1)
for f in idx:
    t = puv[f]
    x0, y0 = np.floor(t.min(0)).astype(int); x1, y1 = np.ceil(t.max(0)).astype(int) + 1
    gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    px = gx.ravel() + 0.0; py = gy.ravel() + 0.0
    (ax_, ay_), (bx, by), (cx, cy) = t
    den = (by - cy) * (ax_ - cx) + (cx - bx) * (ay_ - cy)
    if abs(den) < 1e-12: continue
    l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
    l2 = ((cy - ay_) * (px - cx) + (ax_ - cx) * (py - cy)) / den
    l3 = 1 - l1 - l2
    e = -0.6 / max(1.0, abs(den)) ** 0.5            # include edge texels (conservative raster)
    ins = (l1 >= e) & (l2 >= e) & (l3 >= e)
    if not ins.any(): continue
    L3 = np.stack([l1[ins], l2[ins], l3[ins]], 1)
    xi = np.clip(gx.ravel()[ins], 0, TS - 1); yi = np.clip(gy.ravel()[ins], 0, TS - 1)
    pos[yi, xi] = L3 @ V[f]; nor[yi, xi] = L3 @ N[f]; cov[yi, xi] = True
nor /= np.linalg.norm(nor, axis=2, keepdims=True) + 1e-9
dirs = {'side': None, 'top': np.array([0, 0, 1.0]), 'front': np.array([-1.0, 0, 0]), 'back': np.array([1.0, 0, 0])}
acc = np.zeros((TS, TS, 3), np.float32); wsum = np.zeros((TS, TS), np.float32)
P3 = pos[cov]; N3 = nor[cov]
def sample(img, u, w):
    h, wd = img.shape[:2]
    u = np.clip(u, 0, wd - 1.001); w = np.clip(w, 0, h - 1.001)
    i0 = np.floor(w).astype(int); j0 = np.floor(u).astype(int); fu = (u - j0)[:, None]; fw = (w - i0)[:, None]
    im = img.astype(np.float32)
    return (im[i0, j0] * (1 - fu) * (1 - fw) + im[i0, j0 + 1] * fu * (1 - fw) + im[i0 + 1, j0] * (1 - fu) * fw + im[i0 + 1, j0 + 1] * fu * fw)
A = np.zeros((len(P3), 3), np.float32); Wt_ = np.zeros(len(P3), np.float32)
for v, d in dirs.items():
    img, m = views[v]
    if img is None or v not in P: continue
    c = np.abs(N3[:, 1]) if d is None else np.clip(N3 @ d, 0, 1)
    w = c ** 3
    u, ww = P[v](P3[:, 0], P3[:, 1], P3[:, 2])
    ui = np.clip(np.round(u).astype(int), 0, m.shape[1] - 1); wi = np.clip(np.round(ww).astype(int), 0, m.shape[0] - 1)
    w = w * m[wi, ui]
    smp = sample(img, u, ww)
    if a.category != 'car':
        # thin parts: the hull is fatter than the object, so some texels look through gaps at the studio backdrop
        cr = np.concatenate([img[:6, :6].reshape(-1, 3), img[:6, -6:].reshape(-1, 3), img[-6:, :6].reshape(-1, 3), img[-6:, -6:].reshape(-1, 3)]).astype(np.float32)
        bgc = np.median(cr, 0)
        dist = np.sqrt(((smp - bgc) ** 2).sum(1))
        w = w * np.clip((dist - 10) / 25, 0.02, 1.0)
    A += smp * w[:, None]; Wt_ += w
under = Wt_ < 1e-3
col = A / np.maximum(Wt_, 1e-6)[:, None]
col[under] = (22, 22, 24)
tex = np.zeros((TS, TS, 3), np.float32); tex[cov] = col
# fill the gutters so mip-maps don't bleed black
filled = cov.copy()
for _ in range(8):
    grow = ndi.binary_dilation(filled) & ~filled
    if not grow.any(): break
    for ch in range(3):
        sm = ndi.uniform_filter(tex[..., ch] * filled, 3); cnt = ndi.uniform_filter(filled.astype(np.float32), 3)
        tex[..., ch][grow] = (sm / np.maximum(cnt, 1e-6))[grow]
    filled |= grow
# de-light: the photos carry studio light (highlights, sky reflections). Pull the albedo down in linear space and
# flatten the brightest highlights so engine lighting isn't applied twice; keep the hue.
lin = (np.clip(np.nan_to_num(tex), 0, 255) / 255.0) ** 2.2
lum_l = lin @ np.array([0.2126, 0.7152, 0.0722])
k = np.where(lum_l > 0.45, 0.45 / np.maximum(lum_l, 1e-6), 1.0) ** 0.6
lin = lin * k[..., None] * 0.78
tex = 255.0 * np.clip(lin, 0, 1) ** (1 / 2.2)
tex8 = np.clip(tex, 0, 255).astype(np.uint8)
# material guess per texel: glass = dark, low-saturation, above the belt line; lights = bright red / white near ends
hsv_s = (tex.max(2) - tex.min(2)) / np.maximum(tex.max(2), 1)
lum = tex.mean(2)
glass = cov & (lum < 90) & (hsv_s < 0.35) & (pos[..., 2] > H * 0.5)
glass = ndi.binary_opening(glass, iterations=2)
rough = np.full((TS, TS), 0.32 if a.category == 'car' else 0.7, np.float32); rough[glass] = 0.04; rough[cov & under.reshape(-1).any() & False] = 0.9
metal = np.zeros((TS, TS), np.float32)
mr = np.zeros((TS, TS, 3), np.uint8); mr[..., 1] = (rough * 255).astype(np.uint8); mr[..., 2] = (metal * 255).astype(np.uint8)
atlas = Image.fromarray(tex8[::-1].copy())     # uv v=0 at the bottom
atlas.save(a.out.replace('.glb', '_atlas.png'))
Image.fromarray(glass[::-1].astype(np.uint8) * 255).save(a.out.replace('.glb', '_glass.png'))
mat = trimesh.visual.material.PBRMaterial(baseColorTexture=atlas, metallicRoughnessTexture=Image.fromarray(mr[::-1].copy()),
                                          name='ForgeBody', metallicFactor=1.0, roughnessFactor=1.0, alphaMode='OPAQUE', doubleSided=True)
tm_ = trimesh.Trimesh(V, idx, process=False)
tm_.visual = trimesh.visual.TextureVisuals(uv=uvs, material=mat)
scene = trimesh.Scene()
# game axes: Y up, -Z forward, centred
Tm = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, -L / 2], [0, 0, 0, 1]], float)   # (x,y,z)->(y, z, x-L/2)
scene.add_geometry(tm_, node_name='body', transform=Tm)
if 'wheels' in parts:
    # wheel picture: the front wheel disc from the side view, tyre corner pixel dark
    wx0, R0 = parts['wheels'][0]
    u0, v0 = P['side'](wx0, 0, R0); rp = R0 / s
    wheel_img = Image.fromarray(side_img).crop((int(u0 - rp), int(v0 - rp), int(u0 + rp), int(v0 + rp))).resize((512, 512))
    wheel_img.putpixel((10, 501), (18, 18, 18))
    for i, (wx, R) in enumerate(parts['wheels']):
        for side in (-1, 1):
            c = trimesh.creation.cylinder(radius=R, height=0.22, sections=48)
            c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
            c = trimesh.Trimesh(c.vertices[c.faces].reshape(-1, 3), np.arange(len(c.faces) * 3).reshape(-1, 3), process=False)
            vv = c.vertices
            cu = 0.5 + vv[:, 0] / (2 * R) * 0.98; cv = 0.5 + vv[:, 2] / (2 * R) * 0.98
            fnz = c.face_normals[:, 1]
            cap = np.repeat(np.abs(fnz) > 0.5, 3)
            uvw = np.where(cap[:, None], np.stack([cu, cv], 1), [[0.02, 0.02]])
            if side > 0: uvw[:, 0] = np.where(cap, 1 - uvw[:, 0], uvw[:, 0])
            c.visual = trimesh.visual.TextureVisuals(uv=uvw, image=wheel_img)
            c.apply_translation([wx, side * (HWB - 0.13), R])
            scene.add_geometry(c, node_name=f'wheel_{i}_{side}', transform=Tm)
scene.export(a.out, include_normals=True)
json.dump({'L': L, 'W': W, 'H': H, 'R': bp.get('R'), 'wheels': parts.get('wheels')}, open(a.out.replace('.glb', '.json'), 'w'))
print('wrote', a.out)

# ---- game export (vehicle.gd format): Blender coords x = side (left -x), y = along (front -y), z up, origin between
# the axles; glTF = (bx, bz, -by). Car frame (x front->rear, y right+, z) -> glTF (y, z, -(x - mid)): a mirror, so flip.
if a.game and 'wheels' in parts:
    import os
    gd = os.path.dirname(os.path.abspath(a.out)); g = a.game
    (wf, R), (wr, _) = parts['wheels']; mid = (wf + wr) / 2
    G = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [-1, 0, 0, mid], [0, 0, 0, 1]], float)
    b = tm_.copy(); b.apply_transform(G)          # trimesh re-winds faces itself for a mirroring transform
    trimesh.Scene({'body': b}).export(f'{gd}/{g}_body.glb', include_normals=True)
    # wheel: axle along x, textured disc on the outer (-x) face, centred
    c = trimesh.creation.cylinder(radius=R, height=0.22, sections=48)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    c = trimesh.Trimesh(c.vertices[c.faces].reshape(-1, 3), np.arange(len(c.faces) * 3).reshape(-1, 3), process=False)
    vv = c.vertices; fx = np.repeat(c.face_normals[:, 0], 3)
    uvw = np.where((np.abs(fx) > 0.5)[:, None], np.stack([0.5 - vv[:, 2] / (2 * R) * 0.98, 0.5 + vv[:, 1] / (2 * R) * 0.98], 1), [[0.02, 0.02]])
    c.visual = trimesh.visual.TextureVisuals(uv=uvw, material=trimesh.visual.material.PBRMaterial(name='ForgeWheel', baseColorTexture=wheel_img, roughnessFactor=0.8, metallicFactor=0.0))
    trimesh.Scene({'wheel': c}).export(f'{gd}/{g}_wheel.glb', include_normals=True)
    hw = W / 2
    info = {'name': g, 'radius': round(R, 4), 'wheel_side': 'left', 'wheels': {}, 'forge': True}
    for key, (wx, sx) in {'FL': (wf, -1), 'FR': (wf, 1), 'RL': (wr, -1), 'RR': (wr, 1)}.items():
        info['wheels'][key] = [round(float(sx * (HWB - 0.13)), 4), round(wx - mid, 4), round(R, 4)]
    info['min'] = [round(-hw, 3), round(-mid, 3), 0.0]; info['max'] = [round(hw, 3), round(L - mid, 3), round(H, 3)]
    info['length'] = L; info['width'] = W; info['height'] = H
    json.dump(info, open(f'{gd}/{g}.json', 'w'), indent=1)
    print('game export', g, info['wheels'])

# ---- prop export (city.gd _props format): one mesh, origin at the base centre, glTF -Z = the prop's front
if a.game and a.category != 'car':
    import os
    gd = os.path.dirname(os.path.abspath(a.out))
    b = tm_.copy(); b.apply_transform(Tm)
    b.apply_translation([0, 0, 0])
    trimesh.Scene({a.game: b}).export(f'{gd}/{a.game}.glb', include_normals=True)
    print('prop export', a.game, 'size', np.round(b.extents, 2))
