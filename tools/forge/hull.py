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
    u, w = P[v](X, Y, Z)
    ui = np.round(u).astype(int); wi = np.round(w).astype(int)
    ok = (ui >= 0) & (ui < m.shape[1]) & (wi >= 0) & (wi < m.shape[0])
    hit = np.zeros(X.shape, bool)
    hit[ok] = m[wi[ok], ui[ok]]
    occ &= hit
    print(v, 'keeps %.1f%%' % (100 * occ.mean()))

# category: car -> hollow wheel arches, wheels become separate parts
parts = {}
if a.category == 'car':
    R = bp['R']; tw = 0.24
    for name, wx in (('front', bp['wheel_front']), ('rear', bp['wheel_rear'])):
        d = np.sqrt((X - wx) ** 2 + (Z - R) ** 2)
        occ &= ~((d < R * 1.1) & (np.abs(Y) > W / 2 - tw - 0.06))
    occ &= Z > 0.13                                        # floor shadow left in the side mask / under-tray
    parts['wheels'] = [(bp['wheel_front'], R), (bp['wheel_rear'], R)]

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

# projected texture atlas: side | top / front | back, one image; right side uses the side view mirrored in v? no:
# a side view shows the car's left; the right side is its mirror image in x only when the car is symmetric, which
# for the projection just means using the same side picture (u = x) - correct for symmetric cars.
tiles = [v for v in ('side', 'top', 'front', 'back') if views[v][0] is not None]
TW = 1024
atlas = Image.new('RGB', (TW * 2, TW * 2), (40, 40, 40))
slot = {}
for i, v in enumerate(tiles):
    img = Image.fromarray(views[v][0]); w0, h0 = img.size
    k = min(TW / w0, TW / h0); img = img.resize((int(w0 * k), int(h0 * k)), Image.LANCZOS)
    ox, oy = (i % 2) * TW, (i // 2) * TW
    atlas.paste(img, (ox, oy)); slot[v] = (ox, oy, k)
fn = mesh.face_normals
tri = mesh.vertices[mesh.faces]                       # (F,3,3)
choice = np.full(len(fn), 'side', object)
ax, ay, az = np.abs(fn[:, 0]), np.abs(fn[:, 1]), fn[:, 2]
choice[(az > ay * 0.9) & (az > ax) & ('top' in slot)] = 'top'
if 'front' in slot: choice[(-fn[:, 0] > ay * 1.1) & (-fn[:, 0] > az)] = 'front'
if 'back' in slot: choice[(fn[:, 0] > ay * 1.1) & (fn[:, 0] > az)] = 'back'
uv = np.zeros((len(fn), 3, 2))
for v in slot:
    sel = choice == v
    if not sel.any(): continue
    t = tri[sel]
    u, w = P[v](t[..., 0], t[..., 1], t[..., 2])
    ox, oy, k = slot[v]
    uv[sel, :, 0] = (ox + u * k) / atlas.width
    uv[sel, :, 1] = 1 - (oy + w * k) / atlas.height
under = fn[:, 2] < -0.6
uv[under] = [1 - 2 / atlas.width, 1 - 2 / atlas.height]   # a dark corner pixel for the underside
atlas.putpixel((atlas.width - 2, 1), (20, 20, 20))
flat_v = tri.reshape(-1, 3); flat_f = np.arange(len(flat_v)).reshape(-1, 3)
tm_ = trimesh.Trimesh(flat_v, flat_f, process=False)
tm_.visual = trimesh.visual.TextureVisuals(uv=uv.reshape(-1, 2), image=atlas)
tm_.merge_vertices(merge_tex=False, merge_norm=True)
atlas.save(a.out.replace('.glb', '_atlas.png'))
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
            c.apply_translation([wx, side * (W / 2 - 0.13), R])
            scene.add_geometry(c, node_name=f'wheel_{i}_{side}', transform=Tm)
scene.export(a.out)
json.dump({'L': L, 'W': W, 'H': H, 'R': bp.get('R'), 'wheels': parts.get('wheels')}, open(a.out.replace('.glb', '.json'), 'w'))
print('wrote', a.out)
