# OREZ Forge Object Mode runner (called by the app after TRELLIS made model.glb, or by hand).
#   split:  python run_object.py split <sheet.png> <job_dir>        -> job_dir/views/{34,front,back,side,top}.png + boxes.json
#   finish: python run_object.py finish <job_dir> [--category car|prop|auto] [--length m] [--height m]
# finish = blueprint (measure the views) -> fit.py (turn, true size, ground, colour match; AI shape+texture kept)
#        -> Blender forge_parts.py (materials, parts, rig, interior, decimate) -> previews -> object_report.json
import sys, os, json, subprocess, argparse, re, shutil
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

SIZES = [
    (r'man|woman|girl|boy|person|vendor|officer|cop|character|npc|guard|hero|kid|lady|worker|tourist|jogger|runner|pedestrian|student|nurse|doctor|chef', ('character', 0, 1.75)),   # keyword -> (category, length m, height m)   used when the request gives no size
    (r'boat|yacht|ferry', ('prop', 7.0, 0)), (r'box_?truck|delivery|npr|food_?truck', ('car', 6.5, 0)), (r'fire_?(truck|engine)|pumper', ('car', 10.0, 0)), (r'hot_?dog|food_?cart|cart|kiosk', ('prop', 0, 2.35)),
    (r'news_?box|newsbox|newspaper', ('prop', 0, 1.1)), (r'phone_?booth|booth', ('prop', 0, 2.2)),
    (r'taxi|sedan|cab\b|car\b', ('car', 4.86, 0)), (r'police|suv|cruiser|jeep', ('car', 5.05, 0)),
    (r'van|ambulance', ('car', 6.0, 0)), (r'bus', ('car', 12.0, 0)), (r'truck|lorry', ('car', 7.5, 0)),
    (r'rickshaw|auto', ('car', 2.7, 0)), (r'bike|scooter|motorcycle', ('car', 2.1, 0)),
    (r'hydrant', ('prop', 0, 0.85)), (r'mailbox|postbox', ('prop', 0, 1.25)), (r'meter', ('prop', 0, 1.35)),
    (r'bench', ('prop', 0, 0.86)), (r'bin|trash|dustbin', ('prop', 0, 1.0)), (r'lamp|streetlight', ('prop', 0, 6.0)),
    (r'chair', ('prop', 0, 0.9)), (r'table', ('prop', 0, 0.75)), (r'tree', ('prop', 0, 8.0)), (r'door', ('prop', 0, 2.1)),
]

def guess(name):
    for pat, v in SIZES:
        if re.search(pat, name, re.I): return v
    return ('prop', 0, 1.0)

def split_sheet(sheet, out):
    img = np.asarray(Image.open(sheet).convert('RGB')).astype(np.float32)
    if img.shape[1] > 1400:
        im = Image.open(sheet).convert('RGB'); k = 1400 / im.width
        im = im.resize((1400, int(im.height * k)), Image.LANCZOS); img = np.asarray(im).astype(np.float32)
    H, W = img.shape[:2]
    border = np.concatenate([img[:8].reshape(-1, 3), img[-8:].reshape(-1, 3), img[:, :8].reshape(-1, 3), img[:, -8:].reshape(-1, 3)])
    bg = np.median(border, 0)
    d = np.sqrt(((img - bg) ** 2).sum(2)); sat = img.max(2) - img.min(2)
    fg = (d > 30) | (sat > 45)
    fg = ndi.binary_opening(fg, iterations=2)
    # rows and columns separated by empty bands (projection cuts); soft floor shadows don't count
    fg2 = (d > 42) | (sat > 50)
    fg2 = ndi.binary_opening(fg2, iterations=2)
    def runs(prof, mingap, minlen):
        segs, on, st, gap = [], False, 0, 0
        for i, v in enumerate(list(prof) + [False] * (mingap + 1)):
            if v:
                if not on: on, st = True, i
                gap = 0; last = i
            elif on:
                gap += 1
                if gap > mingap: on = False; segs.append((st, last + 1))
        return [g for g in segs if g[1] - g[0] >= minlen]
    # views = connected blobs: colour difference OR outlines (a white box on a light background still has edges),
    # closed a little so a truck's cab and box, or a cart's umbrella, stay one view
    gy_ = ndi.sobel(img.mean(2), 0); gx_ = ndi.sobel(img.mean(2), 1)
    edges = np.hypot(gx_, gy_) > 60
    blob = ndi.binary_fill_holes(ndi.binary_closing(fg2 | ndi.binary_opening(edges, iterations=1), iterations=6))
    blob = ndi.binary_opening(blob, iterations=2)
    lab_, nlab = ndi.label(blob)
    boxes = []
    for sl in ndi.find_objects(lab_):
        if sl is None: continue
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        if (y1 - y0) * (x1 - x0) < H * W * 0.004: continue
        boxes.append([x0, y0, x1, y1])
    # boxes inside other boxes (a detached detail) join their host
    boxes.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    kept = []
    for b in boxes:
        host = next((k for k in kept if b[0] >= k[0] - 4 and b[2] <= k[2] + 4 and b[1] >= k[1] - 4 and b[3] <= k[3] + 4), None)
        if host is None: kept.append(b)
    rows = []
    if kept:
        cy = sorted(kept, key=lambda b: (b[1] + b[3]) / 2)
        cys = [(b[1] + b[3]) / 2 for b in cy]
        gaps = [(cys[i + 1] - cys[i], i) for i in range(len(cys) - 1)]
        if gaps and max(gaps)[0] > H * 0.15:
            i = max(gaps)[1]; rows = [cy[:i + 1], cy[i + 1:]]
        else:
            rows = [cy]
        rows = [sorted(r, key=lambda b: b[0]) for r in rows]
    names = {}
    def merge_to(r, n):
        # a view broken by a thin background band (a truck's cab and box, a cart's umbrella) is one view: join the closest pair
        r = [list(b) for b in r]
        while len(r) > n:
            i = min(range(len(r) - 1), key=lambda j: r[j + 1][0] - r[j][2])
            a_, b_ = r[i], r.pop(i + 1)
            r[i] = [a_[0], min(a_[1], b_[1]), b_[2], max(a_[3], b_[3])]
        return r
    if len(rows) >= 2:
        rows[0] = merge_to(rows[0], 3); rows[1] = merge_to(rows[1], 2)
    if len(rows) >= 2 and len(rows[0]) == 3 and len(rows[1]) == 2:
        names = {'34': rows[0][0], 'front': rows[0][1], 'back': rows[0][2], 'side': rows[1][0], 'top': rows[1][1]}
    else:      # unknown layout: biggest = 3/4, the rest by aspect (widest = side)
        flat = sorted([b for r in rows for b in r], key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
        if flat: names['34'] = flat[0]
        rest = sorted(flat[1:], key=lambda b: -(b[2] - b[0]) / max(1, b[3] - b[1]))
        for k, b in zip(('side', 'top', 'front', 'back'), rest): names[k] = b
    # white shoes / pale hems on a light sheet fade into it: grow each view down through soft outlines that belong to it
    soft = (d > 14) | (np.hypot(gx_, gy_) > 26)
    soft = ndi.binary_closing(soft, iterations=2)
    for k in list(names):
        x0, y0, x1, y1 = names[k]
        win = soft[y0:min(H, y1 + 70), max(0, x0 - 6):min(W, x1 + 6)]
        labw, nw = ndi.label(win)
        if nw == 0: continue
        band = labw[max(0, (y1 - y0) - max(4, (y1 - y0) // 6)):(y1 - y0), :]
        ids = set(np.unique(band)) - {0}
        if not ids: continue
        sel = np.isin(labw, list(ids))
        ys = np.nonzero(sel.any(1))[0]
        nb = y0 + int(ys.max()) + 1
        # never into another view
        for k2, b2 in names.items():
            if k2 != k and b2[1] > y0 and not (b2[2] < x0 or b2[0] > x1): nb = min(nb, b2[1] - 1)
        if nb > y1: names[k] = [x0, y0, x1, nb]
    os.makedirs(out, exist_ok=True)
    m = 8
    for k, b in names.items():
        x0, y0, x1, y1 = max(0, b[0] - m), max(0, b[1] - m), min(W, b[2] + m), min(H, b[3] + m)
        names[k] = [int(x0), int(y0), int(x1), int(y1)]
        # each view picture gets a generous border of the sheet's own background: the 3-D generator needs room
        # around the subject (a crop touching the edges can come back as a flat relief on a card)
        crop = img[y0:y1, x0:x1].astype(np.uint8); ph_, pw_ = crop.shape[:2]; pad = int(0.18 * max(ph_, pw_))
        canvas = np.empty((ph_ + 2 * pad, pw_ + 2 * pad, 3), np.uint8); canvas[:] = bg.astype(np.uint8)
        canvas[pad:pad + ph_, pad:pad + pw_] = crop
        Image.fromarray(canvas).save(f'{out}/{k}.png')
        if k in ('34', 'front'):
            # a ready-cut (RGBA) copy: the 3-D engine uses it as is instead of guessing the background
            # (a beige coat on a grey sheet came back as a flat card when the engine cut it out itself)
            try:
                bl_ = blob[y0:y1, x0:x1]
                lab2, n2 = ndi.label(bl_)
                if n2 > 1:
                    sizes = ndi.sum(bl_, lab2, range(1, n2 + 1)); bl_ = lab2 == (1 + int(np.argmax(sizes)))
                import cv2
                gm = np.where(ndi.binary_erosion(bl_, iterations=6), cv2.GC_FGD,
                              np.where(bl_, cv2.GC_PR_FGD, np.where(ndi.binary_dilation(bl_, iterations=10), cv2.GC_PR_BGD, cv2.GC_BGD))).astype(np.uint8)
                bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
                cv2.grabCut(np.ascontiguousarray(crop[..., ::-1]), gm, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
                al = np.isin(gm, (cv2.GC_FGD, cv2.GC_PR_FGD))
                al = ndi.binary_fill_holes(ndi.binary_opening(al, iterations=1))
                if al.sum() < 0.9 * bl_.sum():
                    al = ndi.binary_fill_holes(bl_)          # colour cut ate a white panel: the outline blob is safer
                a8 = (ndi.gaussian_filter(al.astype(np.float32), 0.8) * 255).astype(np.uint8)
                rgba = np.zeros((ph_ + 2 * pad, pw_ + 2 * pad, 4), np.uint8); rgba[..., :3] = canvas
                rgba[pad:pad + ph_, pad:pad + pw_, 3] = a8
                Image.fromarray(rgba, 'RGBA').save(f'{out}/{k}_cut.png')
            except Exception as e:
                print('cut-out skipped for', k, e)
    Image.fromarray(img.astype(np.uint8)).save(f'{out}/sheet.png')
    json.dump(names, open(f'{out}/boxes.json', 'w'), indent=1)
    return names

def photos(folder, out):
    """A folder of separate photos (front/side/back/top/34 in the file names) -> the same views/ layout as a sheet."""
    keys = {'34': r'34|three|quarter|main|hero', 'front': r'front', 'back': r'back|rear', 'side': r'side|left|right|profile',
            'top': r'top|above|plan'}
    files = [f for f in sorted(os.listdir(folder)) if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
    pick = {}
    for k, pat in keys.items():
        for f in files:
            if f not in pick.values() and re.search(pat, os.path.splitext(f)[0], re.I): pick[k] = f; break
    if '34' not in pick and files: pick['34'] = [f for f in files if f not in pick.values()][0] if len(pick) < len(files) else files[0]
    ims = {k: Image.open(os.path.join(folder, f)).convert('RGB') for k, f in pick.items()}
    hgt = 600
    for k in ims: ims[k] = ims[k].resize((max(1, int(ims[k].width * hgt / ims[k].height)), hgt), Image.LANCZOS)
    W = sum(im.width for im in ims.values()) + 40 * len(ims)
    sheet = Image.new('RGB', (W, hgt + 40), (200, 200, 200)); x = 20; boxes = {}
    os.makedirs(out, exist_ok=True)
    for k, im in ims.items():
        sheet.paste(im, (x, 20)); boxes[k] = [x, 20, x + im.width, 20 + hgt]; im.save(f'{out}/{k}.png'); x += im.width + 40
    sheet.save(f'{out}/sheet.png'); json.dump(boxes, open(f'{out}/boxes.json', 'w'), indent=1)
    return boxes

def finish(job, cat='auto', length=0.0, height=0.0, log=print):
    views = os.path.join(job, 'views')
    jd = json.load(open(os.path.join(job, 'job.json'))) if os.path.exists(os.path.join(job, 'job.json')) else {}
    name = re.sub(r'[^A-Za-z0-9_]+', '_', jd.get('name', os.path.basename(job))).strip('_').lower() or 'asset'
    gcat, gl, gh = guess(name)
    if cat == 'auto': cat = gcat
    if not length and not height: length, height = gl, gh
    boxes = json.load(open(f'{views}/boxes.json'))
    work = os.path.join(job, 'object'); os.makedirs(work, exist_ok=True)
    def box(k): return ','.join(str(int(v)) for v in boxes[k])
    # top view turn: its horizontal extent should be the length (side) relative to the width (front)
    rot = ''
    if all(k in boxes for k in ('side', 'front', 'top')):
        sw, sh = boxes['side'][2] - boxes['side'][0], boxes['side'][3] - boxes['side'][1]
        fw, fh = boxes['front'][2] - boxes['front'][0], boxes['front'][3] - boxes['front'][1]
        tw, th = boxes['top'][2] - boxes['top'][0], boxes['top'][3] - boxes['top'][1]
        want = (sw / sh) / max(0.05, fw / fh)          # L / W
        if abs(np.log((tw / th) / want)) > abs(np.log((th / tw) / want)): rot = 'top:-1'
    cmd = [PY, os.path.join(HERE, 'blueprint.py'), f'{views}/sheet.png', f'{work}/bp', '--category', 'car' if cat == 'car' else 'prop']
    if cat == 'character' and not height: height = 1.75
    for k in ('side', 'front', 'back', 'top'):
        if k in boxes: cmd += [f'--{k}', box(k)]
    if rot: cmd += ['--rot', rot]
    if length: cmd += ['--length', str(length)]
    elif height: cmd += ['--height', str(height)]
    log('measure: ' + ' '.join(cmd[2:])); r = subprocess.run(cmd, capture_output=True, text=True); log(r.stdout[-400:] + r.stderr[-800:])
    if r.returncode: raise RuntimeError('blueprint failed')
    fitted = f'{work}/{name}_fit.glb'
    yaw_fix = ['--yaw', os.environ['FORGE_YAW']] if os.environ.get('FORGE_YAW') else []      # manual turn when front/back is ambiguous
    r = subprocess.run([PY, os.path.join(HERE, 'fit.py'), os.path.join(job, 'model.glb'), f'{work}/bp', fitted, '--category', 'prop' if cat == 'character' else cat] + yaw_fix + (['--person', '1'] if cat == 'character' else []),
                       capture_output=True, text=True); log(r.stdout[-600:] + r.stderr[-800:])
    if r.returncode: raise RuntimeError('fit failed')
    # quality gate: a model that doesn't match its own pictures (a flat card, a wrong shape) is not installed anywhere
    rep_ = json.load(open(fitted.replace('.glb', '_report.json'))); pv_ = sorted(rep_.get('per_view', {}).values(), reverse=True)
    # one view's outline can fail (a white bus back on a grey sheet): judge by the best three views
    iou_ = float(np.mean(pv_[:3])) if len(pv_) >= 4 else rep_.get('iou', 1.0)
    thr_ = 0.75 if cat == 'car' else 0.55            # good cars score 0.82-0.91 on their best three views
    side_ = rep_.get('per_view', {}).get('side')
    if cat == 'car' and side_ is not None and side_ < 0.7:
        # the side view shows the whole length: a missing cab or panel shows up there first (food truck 0.64 had no front)
        iou_ = min(iou_, side_)
    # completeness: a large piece missing from a view (a roof, a side panel, an end) fails the gate even when the
    # overall match looks fine; the app then makes it again with a different input
    miss_ = rep_.get('missing', {})
    gaps_ = {v: m_ for v, m_ in miss_.items() if m_.get('frac', 0) > (0.06 if cat == 'car' else 0.1)}
    if gaps_:
        log('completeness: missing ' + ', '.join(f"{m_['where']} of the {v} view ({m_['frac'] * 100:.0f}%)" for v, m_ in gaps_.items()))
        if cat == 'car' and any(m_.get('where') == 'top' for m_ in gaps_.values()):
            iou_ = min(iou_, thr_ - 0.01)          # a car without its roof is not a car
    accept_ = os.environ.get('FORGE_ACCEPT') == '1' and iou_ >= thr_ - 0.07   # the app's last try: keep the best of 3 if it is close
    json.dump({'iou': round(iou_, 3), 'threshold': thr_, 'ok': bool(iou_ >= thr_ or accept_), 'accepted_close': bool(accept_ and iou_ < thr_),
               'missing': miss_},
              open(os.path.join(job, 'gate.json'), 'w'))
    if iou_ < thr_ and not accept_:
        raise RuntimeError(f'the 3-D model does not match the views (match {iou_:.2f}); make it again (Try again)')
    if iou_ < thr_: log(f'gate: kept the best of the automatic tries (match {iou_:.2f}, target {thr_:.2f})')
    blender = shutil.which('blender') or '/usr/bin/blender'
    gdir = os.path.join(job, 'game'); os.makedirs(gdir, exist_ok=True)
    if cat == 'character':
        env_ = dict(os.environ, FORGE_STAGES=os.path.join(job, 'stages'))
        r = subprocess.run([blender, '-b', '--factory-startup', '-P', os.path.join(HERE, 'forge_rig_human.py'), '--', fitted, gdir, name],
                           capture_output=True, text=True, timeout=3600, env=env_)
        for l in r.stdout.splitlines():
            if l.startswith('STAGE'): print(l, flush=True)       # skeleton, body, weights, test pose: shown live in the app
        log('\n'.join(l for l in r.stdout.splitlines() if 'OK' in l or 'height' in l or 'weights' in l)[-1500:] + r.stderr[-600:])
        if 'RIG OK' not in r.stdout: raise RuntimeError('rig failed')
        for tag, f in (('', f'{gdir}/{name}_rigged.glb'), ('posed_', f'{gdir}/{name}_posed_preview.glb')):
            subprocess.run([blender, '-b', '--factory-startup', '-P', os.path.join(HERE, 'hull_preview2.py'), '--', f, f'{job}/object_preview_{tag}'],
                           capture_output=True, timeout=1800)
        # motion: bake the game's walk/run/idle/phone/wave clips onto the new skeleton (same bake as the city's NPCs)
        Hh = os.path.expanduser('~/Games/LumenNYC')
        BN = f'{Hh}/ext/bandai/dataset/Bandai-Namco-Research-Motiondataset-1/data/dataset-1'
        RS = f'{Hh}/ext/rocketbox/Assets/Animations/all_animations_max_motextr_static'
        fem = bool(re.search(r'woman|girl|lady|female', name, re.I))
        g = 'feminine' if fem else 'normal'; p_ = 'f' if fem else 'm'
        clips = (f"walk={BN}_walk_{g}_001.bvh!loop,run={BN}_run_{g}_001.bvh!loop,idle={RS}/{p_}_idle_neutral_01.max.fbx,"
                 f"idle2={RS}/{p_}_idle_neutral_02.max.fbx,look={RS}/{p_}_idle_look_around_01.max.fbx,wave={BN}_byebye_{g}_001.bvh,"
                 f"dash={BN}_dash_{g}_001.bvh!loop")
        baker = os.path.join(Hh, 'repo', 'tools', 'chars', 'bake_pos.py')
        if os.path.exists(baker) and os.path.isdir(f'{Hh}/ext'):
            r = subprocess.run([blender, '-b', '--python', baker, '--', '--target', f'{gdir}/{name}_rigged.glb', '--out', f'{gdir}/{name}_npc.glb',
                                '--clips', clips], capture_output=True, text=True, timeout=5400)
            log('\n'.join(l for l in r.stdout.splitlines() if l.startswith(('CLIP', 'BAKE', 'MISSING', 'ANIM')))[-1500:] + r.stderr[-400:])
        rep = {'name': name, 'category': cat, 'size': {'height': height}, 'gender': 'f' if fem else 'm',
               'fit': json.load(open(fitted.replace('.glb', '_report.json'))), 'rig': json.load(open(f'{gdir}/{name}_rig.json')),
               'game_files': sorted(os.listdir(gdir))}
        json.dump(rep, open(os.path.join(job, 'object_report.json'), 'w'), indent=1)
        log('OBJECT DONE ' + json.dumps(rep['fit']))
        return rep
    faces_ = ['30000'] if cat == 'prop' and length and length > 3.0 else []      # big props (boats) keep their curves
    r = subprocess.run([blender, '-b', '--factory-startup', '-P', os.path.join(HERE, 'forge_parts.py'), '--', fitted, f'{work}/bp/bp.json',
                        gdir, name, cat] + faces_, capture_output=True, text=True, timeout=3600)
    log('\n'.join(l for l in r.stdout.splitlines() if 'OK' in l or 'classes' in l or 'wheel outer' in l or 'body colour' in l)[-2000:] + r.stderr[-600:])
    if 'PARTS OK' not in r.stdout: raise RuntimeError('parts failed')
    if cat != 'car' and re.search(r'tree|palm|bush|shrub|plant|hedge', name, re.I):
        # trees inside out: trunk and branches, then the leaves as their own part (they sway in the game)
        env_ = dict(os.environ, FORGE_STAGES=os.path.join(job, 'stages'))
        r = subprocess.run([blender, '-b', '--factory-startup', '-P', os.path.join(HERE, 'forge_tree.py'), '--',
                            f'{gdir}/{name}.glb', f'{gdir}/{name}.glb', name], capture_output=True, text=True, timeout=1800, env=env_)
        for l in r.stdout.splitlines():
            if l.startswith(('STAGE', 'TREE')): print(l, flush=True)
        log('\n'.join(l for l in r.stdout.splitlines() if l.startswith('TREE')) + r.stderr[-400:])
    prev = os.path.join(HERE, 'forge_rig_preview.py' if cat == 'car' else 'hull_preview2.py')
    if cat == 'car':
        subprocess.run([blender, '-b', '--factory-startup', '-P', prev, '--', gdir, name, f'{job}/object_preview_open_', '1.0'], capture_output=True, timeout=1800)
        subprocess.run([blender, '-b', '--factory-startup', '-P', prev, '--', gdir, name, f'{job}/object_preview_', '0.0'], capture_output=True, timeout=1800)
    else:
        subprocess.run([blender, '-b', '--factory-startup', '-P', prev, '--', f'{gdir}/{name}.glb', f'{job}/object_preview_'], capture_output=True, timeout=1800)
    rep = {'name': name, 'category': cat, 'size': {'length': length, 'height': height},
           'fit': json.load(open(fitted.replace('.glb', '_report.json'))),
           'game_files': sorted(os.listdir(gdir))}
    json.dump(rep, open(os.path.join(job, 'object_report.json'), 'w'), indent=1)
    log('OBJECT DONE ' + json.dumps(rep['fit']))
    return rep

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('what'); ap.add_argument('a'); ap.add_argument('b', nargs='?')
    ap.add_argument('--category', default='auto'); ap.add_argument('--length', type=float, default=0); ap.add_argument('--height', type=float, default=0)
    x = ap.parse_args()
    if x.what == 'split':
        print(json.dumps(split_sheet(x.a, x.b)))
    elif x.what == 'photos':
        print(json.dumps(photos(x.a, x.b)))
    else:
        finish(x.a, x.category, x.length, x.height)
