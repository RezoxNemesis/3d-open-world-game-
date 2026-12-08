# Vehicle blueprint from a reference sheet: crop the orthographic views, cut each out of the studio background, and
# measure the car from them (side profile top/bottom, wheel centres and radius, plan width from the top view, the
# cross-section from the front view). Writes <out>/bp.json + the view crops + their masks for blueprint_car.py (Blender).
#   python3 blueprint.py sheet.jpg out_dir --side x0,y0,x1,y1 --front ... --back ... --top ... [--length 4.86]
import sys, json, argparse, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument('sheet'); ap.add_argument('out')
for v in ('side', 'front', 'back', 'top'): ap.add_argument('--' + v)
ap.add_argument('--length', type=float, default=0.0)        # real length (m); else from the wheelbase guess
ap.add_argument('--category', default='car')               # car | prop (props: no wheels; give --height or --length)
ap.add_argument('--rot', default='')                        # e.g. top:-1 = turn the top view 90 deg clockwise first
ap.add_argument('--height', type=float, default=0.0)
ap.add_argument('--front_left', type=int, default=1)       # side and top views: car's front on the left
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sheet = np.asarray(Image.open(a.sheet).convert('RGB')).astype(np.float32)

def cut(box):
    x0, y0, x1, y1 = map(int, box.split(','))
    c = sheet[y0:y1, x0:x1]
    if cur_view in ROT: c = np.ascontiguousarray(np.rot90(c, ROT[cur_view]))
    border = np.concatenate([c[:4].reshape(-1, 3), c[:, :4].reshape(-1, 3), c[:, -4:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    # background varies (soft floor shadow): compare with a vertical background gradient from the left/right edges
    rows = np.median(np.concatenate([c[:, :6], c[:, -6:]], axis=1), axis=1)      # per-row bg colour
    d = np.sqrt(((c - rows[:, None, :]) ** 2).sum(2))
    sat = c.max(2) - c.min(2)
    # GrabCut seeded from the crop border (background) - works for white / grey / black cars on grey studio floors
    import cv2
    img8 = c.astype(np.uint8)[:, :, ::-1].copy()
    gm = np.full(img8.shape[:2], cv2.GC_PR_FGD, np.uint8)
    e = 6
    gm[:e] = gm[-e:] = cv2.GC_BGD; gm[:, :e] = gm[:, -e:] = cv2.GC_BGD
    sat = c.max(2) - c.min(2)
    strong = (d > 60) | (sat > 60)
    gm[ndi.binary_erosion(strong, iterations=2)] = cv2.GC_FGD
    gm[(d < 10) & (sat < 15)] = cv2.GC_PR_BGD
    bgm = np.zeros((1, 65), np.float64); fgm = np.zeros((1, 65), np.float64)
    cv2.grabCut(img8, gm, None, bgm, fgm, 6, cv2.GC_INIT_WITH_MASK)
    m = (gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)
    # soft floor shadow: low-saturation and only slightly darker than the floor, in the bottom band
    lum = c.mean(2); bgl = rows.mean(1)[:, None]
    shadow = (sat < 18) & (lum > bgl - 75) & (lum < bgl - 3)
    hh = c.shape[0]; shadow[:int(hh * 0.8)] = False
    m &= ~shadow
    global RAW
    RAW = ndi.binary_opening(m, iterations=1)          # gaps kept (slats, spokes, legs) for shape fitting
    m = ndi.binary_fill_holes(ndi.binary_closing(m, iterations=3))
    m = ndi.binary_opening(m, iterations=2)
    lab, n = ndi.label(m)
    if n > 1:
        sizes = ndi.sum(m, lab, range(1, n + 1)); m = lab == (1 + int(np.argmax(sizes)))
    return c, m

ROT = {k: int(n) for k, n in (q.split(':') for q in a.rot.split(',') if q)}
views = {}
for v in ('side', 'front', 'back', 'top'):
    box = getattr(a, v)
    if not box: continue
    cur_view = v
    c, m = cut(box)
    ys, xs = np.nonzero(m)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    c, m = c[y0:y1, x0:x1], m[y0:y1, x0:x1]
    Image.fromarray(c.astype(np.uint8)).save(f'{a.out}/{v}.png')
    Image.fromarray((m * 255).astype(np.uint8)).save(f'{a.out}/{v}_mask.png')
    Image.fromarray(((RAW[y0:y1, x0:x1] & m) * 255).astype(np.uint8)).save(f'{a.out}/{v}_mask_raw.png')
    views[v] = (c, m)

bp = {'views': {}}
c, m = views['side']
H, W = m.shape
if not a.front_left: c, m = c[:, ::-1], m[:, ::-1]
top = np.array([np.argmax(m[:, x]) if m[:, x].any() else H for x in range(W)], float)
bot = np.array([H - 1 - np.argmax(m[::-1, x]) if m[:, x].any() else 0 for x in range(W)], float)
if a.category == 'car':
    # wheels: two circles (Hough) in the lower half of the side view
    import cv2
    g = cv2.medianBlur(cv2.cvtColor(c.astype(np.uint8), cv2.COLOR_RGB2GRAY), 5)
    # tall vehicles (step vans, trucks, buses) have wheels far smaller than 15 % of their height: size the search
    # by the length too
    cs = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1.2, minDist=W // 3, param1=120, param2=40,
                          minRadius=int(min(H * 0.15, W * 0.04)), maxRadius=int(min(H * 0.32, W * 0.13)))
    if cs is not None:
        # keep circles that sit on the ground (lower 45 % of the side view)
        keep = [q for q in cs[0] if q[1] > H * 0.55]
        cs = np.array([keep]) if len(keep) >= 2 else None
    cs = sorted([tuple(map(float, q)) for q in cs[0][:2]], key=lambda q: q[0]) if cs is not None else []
    if len(cs) == 2:
        (fx, fy, fr), (rx, ry, rr) = cs
        # radius from the tyre itself: the lowest dark pixel under each centre (Hough often locks onto the wheel arch)
        lum_ = c.mean(2)
        def tyre_r(x0, y0, r0):
            col = lum_[:, max(0, int(x0) - 4):int(x0) + 5].mean(1)
            ys = np.nonzero(col[int(y0):] < 85)[0]
            return float(ys.max()) if len(ys) else r0
        r1, r2 = tyre_r(fx, fy, fr), tyre_r(rx, ry, rr)
        r1, r2 = min(r1, fr), min(r2, rr)
        r_px = (r1 + r2) / 2; ground = max(fy + r1, ry + r2)
        print('hough r', fr, rr, 'tyre r', r1, r2)
    else:
        # no clean circles: the tyres are the dark blobs touching the ground line
        lum_ = c.mean(2); gnd = int(bot.max())
        band = (lum_[max(0, gnd - int(H * 0.2)):gnd + 1] < 70) & m[max(0, gnd - int(H * 0.2)):gnd + 1]
        colv = band.sum(0) > max(3, band.shape[0] * 0.35)
        runs, x = [], 0
        while x < W:
            if colv[x]:
                x0 = x
                while x < W and colv[x]: x += 1
                runs.append((x0, x))
            x += 1
        runs = [r_ for r_ in runs if (r_[1] - r_[0]) > W * 0.04]
        if len(runs) >= 2:
            runs = sorted(sorted(runs, key=lambda r_: r_[1] - r_[0])[-2:])
            (a0, a1), (b0, b1) = runs
            fx, rx = (a0 + a1) / 2, (b0 + b1) / 2
            r_px = ((a1 - a0) + (b1 - b0)) / 4; ground = gnd
            print('tyres from dark blobs at', fx, rx, 'r', r_px)
        else:
            fx, rx, r_px, ground = W * 0.2, W * 0.78, min(H * 0.22, W * 0.075), bot.max()
    fx, rx = int(fx), int(rx)

else:
    fx, rx, r_px = 0, W - 1, 0.0; ground = float(bot.max())
L_px = W
scale = (a.length / L_px) if a.length else (a.height / (ground - top.min()) if a.height else 2.83 / (rx - fx))       # m per px
bp['scale'] = scale; bp['ground_px'] = float(ground)
bp['L'] = L_px * scale; bp['H'] = (ground - top.min()) * scale
bp['category'] = a.category
if a.category == 'car': bp['wheel_front'] = fx * scale; bp['wheel_rear'] = rx * scale; bp['R'] = r_px * scale
n = 80
xs = np.linspace(0, W - 1, n)
bp['profile_top'] = [[float(x * scale), float((ground - top[int(x)]) * scale)] for x in xs]
bp['profile_bot'] = [[float(x * scale), float((ground - bot[int(x)]) * scale)] for x in xs]
# plan width from the top view (front on the left too), scaled to the side view's length
if 'top' in views:
    ct, mt = views['top']
    if not a.front_left: mt = mt[:, ::-1]
    Wt = mt.shape[1]; k = W / Wt
    half_w = []
    for x in xs:
        col = mt[:, min(Wt - 1, int(x / k))]
        ys = np.nonzero(col)[0]
        half_w.append(float((ys.max() - ys.min()) / 2 * scale * k) if len(ys) else 0.0)
    bp['plan_half'] = [[float(x * scale), w] for x, w in zip(xs, half_w)]
# cross-section shape from the front view: half width at each height, normalised to the overall width and height
if 'front' in views:
    cf, mf = views['front']
    Hf, Wf = mf.shape
    sec = []
    for i in range(40):
        y = int((Hf - 1) * (1 - i / 39)); row = np.nonzero(mf[y])[0]
        sec.append([i / 39, float((row.max() - row.min()) / Wf) if len(row) else 0.0])
    bp['section'] = sec
    # front view: width relative to height above ground, mirrors excluded (body width at 60% of the widest rows)
    bp['W_front_ratio'] = float(Wf / Hf)
if 'plan_half' in bp:
    hw = sorted(w for _, w in bp['plan_half']); bp['W'] = 2 * hw[int(len(hw) * 0.85)]
json.dump(bp, open(f'{a.out}/bp.json', 'w'), indent=1)
print('L %.2f H %.2f W %.2f' % (bp['L'], bp['H'], bp.get('W', 0)), {k: round(bp[k], 3) for k in ('wheel_front', 'wheel_rear', 'R') if k in bp})
