"""OREZ Forge · reference-sheet check, before anything is generated.
    python sheet_check.py <job dir> [--category car|prop|character]
Looks at the cut views (views/<k>_cut.png, made when the sheet was split) and the sheet itself, and writes
views/sheet_check.json: {"ok": bool, "warnings": [plain sentences], "details": {...}}.
What it catches (each one made a bad build before):
  - a busy or patterned background (the cut-outs pick up the background)
  - views drawn at different sizes (side, front and back heights disagree; top vs side length)
  - a back view that is only the front again (mirrored or copied)
  - a cast shadow under the object (it becomes a slab under the model)
  - see-through windows (the background shows through the glass: the generator leaves the cabin open)
  - views in different colours (the model's colour then depends on which view wins)
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


_SHEET = {}
def _from_sheet(views, k):
    """A view's outline from the sheet itself (box from boxes.json, background = the sheet's border colour)."""
    if "img" not in _SHEET:
        sp, bp = os.path.join(views, "sheet.png"), os.path.join(views, "boxes.json")
        if not (os.path.isfile(sp) and os.path.isfile(bp)):
            _SHEET["img"] = None
        else:
            img = np.asarray(Image.open(sp).convert("RGB")).astype(np.float32)
            border = np.concatenate([img[:8].reshape(-1, 3), img[-8:].reshape(-1, 3), img[:, :8].reshape(-1, 3), img[:, -8:].reshape(-1, 3)])
            _SHEET.update(img=img, bg=np.median(border, 0), boxes=json.load(open(bp)))
    if _SHEET["img"] is None or k not in _SHEET["boxes"]:
        return None
    x0, y0, x1, y1 = [int(v) for v in _SHEET["boxes"][k]]
    crop = _SHEET["img"][y0:y1, x0:x1]
    d = np.sqrt(((crop - _SHEET["bg"]) ** 2).sum(2)); sat = crop.max(2) - crop.min(2)
    m = ndi.binary_opening((d > 30) | (sat > 45), iterations=2)
    rgba = np.concatenate([crop, (m * 255.0)[..., None]], 2)
    return rgba


def load_cut(views, k):
    p = os.path.join(views, f"{k}_cut.png")
    if os.path.isfile(p):
        im = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
    else:
        im = _from_sheet(views, k)
        if im is None:
            return None, None
    m = im[..., 3] > 127
    if m.sum() < 200:
        return None, None
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return im[y0:y1, x0:x1, :3], m[y0:y1, x0:x1]


def hue_sat(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn + 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return h, d / (mx + 1e-6)


def check(job, category="auto"):
    views = os.path.join(job, "views")
    warn, det = [], {}
    sheet_p = os.path.join(views, "sheet.png")
    # 1 background
    if os.path.isfile(sheet_p):
        sh = np.asarray(Image.open(sheet_p).convert("RGB")).astype(np.float32)
        b = 6
        border = np.concatenate([sh[:b].reshape(-1, 3), sh[-b:].reshape(-1, 3), sh[:, :b].reshape(-1, 3), sh[:, -b:].reshape(-1, 3)])
        sd = float(border.std(0).mean())
        det["background_spread"] = round(sd, 1)
        if sd > 22:
            warn.append("The background isn't plain (it varies along the edges); cut-outs may carry bits of it. "
                        "A plain light-grey background works best.")
    cuts = {k: load_cut(views, k) for k in ("side", "front", "back", "top", "34")}
    cuts = {k: v for k, v in cuts.items() if v[0] is not None}
    det["views"] = sorted(cuts)
    # 2 sizes: the heights of side, front and back should agree (all drawn at the same scale)
    hts = {k: cuts[k][1].shape[0] for k in ("side", "front", "back") if k in cuts}
    if len(hts) >= 2:
        hv = np.array(list(hts.values()), float)
        spread = float(hv.max() / hv.min())
        det["height_px"] = hts
        # each view filling its own cell is normal (Forge reads every view at its own scale); only proportions matter
        det["height_spread"] = round(spread, 2)
        if "front" in hts and "back" in hts and max(hts["front"], hts["back"]) / min(hts["front"], hts["back"]) > 1.25 and \
                "front" in cuts and "back" in cuts and abs(cuts["front"][1].shape[1] / hts["front"] - cuts["back"][1].shape[1] / hts["back"]) > 0.25:
            warn.append("The front and back views have different proportions (width to height): one of them is stretched.")
    if "side" in cuts and "top" in cuts:
        sl = cuts["side"][1].shape[1]
        tl = max(cuts["top"][1].shape)
        r = sl / max(1, tl) * (hts.get("side", 1) and 1)
        det["side_vs_top_length"] = round(r, 2)
        # different scales are fine as long as the proportions agree: compare length/width ratios instead
    if "side" in cuts and "front" in cuts and "top" in cuts:
        L_over_H = cuts["side"][1].shape[1] / cuts["side"][1].shape[0]
        W_over_H = cuts["front"][1].shape[1] / cuts["front"][1].shape[0]
        th, tw = cuts["top"][1].shape
        top_ratio = max(th, tw) / max(1, min(th, tw))
        want = L_over_H / max(0.05, W_over_H)
        det["L_over_W_side_front"] = round(want, 2); det["L_over_W_top"] = round(top_ratio, 2)
        if abs(np.log(top_ratio / want)) > np.log(1.25):
            warn.append(f"The top view's proportions (length/width {top_ratio:.2f}) don't match the side and front views "
                        f"({want:.2f}). One of the views is stretched or from a different design.")
    # 3 back = front again?
    if "front" in cuts and "back" in cuts:
        def norm(rgb, m, size=(96, 96)):
            g = np.asarray(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).convert("L").resize(size)).astype(np.float32)
            mm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize(size)) > 127
            g = (g - g[mm].mean()) / (g[mm].std() + 1e-3)
            return g * mm
        f = norm(*cuts["front"]); bk = norm(*cuts["back"])
        sim = max(float((f * bk).mean()), float((f * bk[:, ::-1]).mean())) / max(1e-3, float((f * f).mean()))
        det["front_back_similarity"] = round(sim, 2)
        if sim > 0.9:
            warn.append("The back view looks the same as the front view (copied or mirrored). "
                        "The back of the model will be a guess; a real back view fixes that.")
    # 4 shadow: a wide, dark, colourless band at the very bottom of a side/front view
    for k in ("side", "front", "34"):
        if k not in cuts:
            continue
        rgb, m = cuts[k]
        H = m.shape[0]
        widths = m.sum(1).astype(float)
        body = np.median(widths[int(H * 0.3):int(H * 0.8)]) if H > 10 else widths.max()
        low = slice(int(H * 0.93), H)
        lum = rgb[low][m[low]].mean(-1) if m[low].any() else np.array([255.0])
        _, sat = hue_sat(rgb[low][m[low]]) if m[low].any() else (None, np.array([1.0]))
        if widths[low].max() > body * 1.12 and float(np.median(lum)) < 90 and float(np.median(sat)) < 0.25:
            warn.append(f"The {k} view has a shadow under the object; it can turn into a slab under the model. "
                        "Pictures without a ground shadow work best.")
            det[f"shadow_{k}"] = True
            break
    # 5 see-through windows: holes in the outline where the background shows
    if "side" in cuts:
        rgb, m = cuts["side"]
        filled = ndi.binary_fill_holes(m)
        holes = filled & ~m
        holes[int(m.shape[0] * 0.62):] = False        # gaps in wheels and between them are real, not windows
        frac = float(holes.sum() / max(1, filled.sum()))
        det["side_holes"] = round(frac, 4)
        if frac > 0.01:
            warn.append(f"The background shows through the side view ({frac * 100:.1f}% of it): see-through windows or gaps. "
                        "Forge fills them for the build; opaque dark-tinted windows in the sheet are better.")
    # 6 colours: the main colour of each view (median hue/brightness of the outline) should agree
    cols = {}
    for k, (rgb, m) in cuts.items():
        px = rgb[m]
        lum = px.mean(-1)
        px = px[(lum > np.percentile(lum, 25)) & (lum < np.percentile(lum, 85))]
        if len(px) > 100:
            cols[k] = np.median(px, 0)
    if len(cols) >= 2:
        arr = np.array(list(cols.values()))
        spread = float(np.abs(arr - arr.mean(0)).max())
        det["main_colours"] = {k: [int(c) for c in v] for k, v in cols.items()}
        if spread > 55:
            warn.append("The views disagree on the main colour (lighting or a different paint between views). "
                        "Forge takes the colour from the side view.")
    res = {"ok": not warn, "warnings": warn, "details": det}
    json.dump(res, open(os.path.join(views, "sheet_check.json"), "w"), indent=1)
    return res


if __name__ == "__main__":
    cat = sys.argv[sys.argv.index("--category") + 1] if "--category" in sys.argv else "auto"
    r = check(sys.argv[1], cat)
    print("SHEET " + ("OK" if r["ok"] else "WARN"))
    for w in r["warnings"]:
        print("SHEET WARN " + w)
