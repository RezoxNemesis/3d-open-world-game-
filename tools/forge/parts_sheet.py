"""OREZ Forge · parts sheet: cut a sheet of separate parts (wheel, steering wheel, seat, dashboard, ...) into one clean
picture per part, so each part is made as its own 3-D model instead of being guessed out of the outer shell.

    python parts_sheet.py split <sheet.png> <out dir> [--layout car|character|prop] [--names a,b,c,...]

The sheet is a grid (cars: 3 x 2, left to right then top to bottom: wheel, steer, seat, dash, door_inner, extra).
Each cell is cropped to its part on the plain background and saved as <name>.png with a clean border, plus
parts.json (names, boxes, how many of each the vehicle uses)."""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from PIL import Image

LAYOUTS = {
    # name, how many the model uses, what it becomes
    "car": [("wheel", 4), ("steer", 1), ("seat", 2), ("dash", 1), ("door_inner", 0), ("extra", 0)],
    "character": [("head", 0), ("hands", 0), ("shoes", 0), ("hair", 0), ("accessory", 0), ("extra", 0)],
    "prop": [("part1", 1), ("part2", 1), ("part3", 1), ("part4", 1), ("part5", 1), ("part6", 1)],
}


def background(rgb):
    b = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3), rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)])
    return np.median(b, 0)


def fg_mask(rgb, bg):
    d = np.abs(rgb.astype(np.float32) - bg).max(-1)
    m = d > 22
    # close tiny gaps, drop speckle
    from scipy import ndimage as ndi
    m = ndi.binary_closing(m, iterations=3)
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    if n:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        keep = [i + 1 for i, s in enumerate(sizes) if s > m.size * 0.0015]
        m = np.isin(lab, keep)
    return m


def grid_shape(n):
    return (3, 2) if n == 6 else (int(np.ceil(np.sqrt(n))), int(np.ceil(n / np.ceil(np.sqrt(n)))))


def split(sheet, out, layout="car", names=None):
    os.makedirs(out, exist_ok=True)
    im = Image.open(sheet).convert("RGB")
    rgb = np.asarray(im)
    H, W = rgb.shape[:2]
    spec = LAYOUTS.get(layout, LAYOUTS["prop"])
    if names:
        spec = [(n, 1) for n in names]
    cols, rows = grid_shape(len(spec))
    bg = background(rgb)
    mask = fg_mask(rgb, bg)
    res = {"layout": layout, "parts": {}}
    for i, (name, count) in enumerate(spec):
        r, c = divmod(i, cols)
        if r >= rows:
            break
        x0, x1 = int(W * c / cols), int(W * (c + 1) / cols)
        y0, y1 = int(H * r / rows), int(H * (r + 1) / rows)
        cm = mask[y0:y1, x0:x1]
        # ignore anything touching the cell border (a neighbour's edge spilling over)
        from scipy import ndimage as ndi
        lab, n = ndi.label(cm)
        if n == 0:
            continue
        sizes = ndi.sum(cm, lab, range(1, n + 1))
        border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        keep = [j + 1 for j, s in enumerate(sizes) if s > cm.size * 0.004 and ((j + 1) not in border or s > cm.size * 0.25)]
        if not keep:
            continue
        cm = np.isin(lab, keep)
        ys, xs = np.nonzero(cm)
        bx0, bx1, by0, by1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        crop = rgb[y0 + by0:y0 + by1, x0 + bx0:x0 + bx1]
        a = (cm[by0:by1, bx0:bx1] * 255).astype(np.uint8)
        # square canvas, part filling ~70 %, plain background: the best input for the 3-D generator
        h, w = crop.shape[:2]
        side = int(max(h, w) / 0.7)
        canvas = Image.new("RGB", (side, side), tuple(int(v) for v in bg))
        canvas.paste(Image.fromarray(crop), ((side - w) // 2, (side - h) // 2), Image.fromarray(a))
        canvas = canvas.resize((1024, 1024), Image.LANCZOS) if side < 1024 else canvas
        p = os.path.join(out, f"{name}.png")
        canvas.save(p)
        rgba = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        rgba.paste(Image.fromarray(np.dstack([crop, a])), ((side - w) // 2, (side - h) // 2))
        rgba.save(os.path.join(out, f"{name}_cut.png"))
        res["parts"][name] = {"file": f"{name}.png", "box": [int(x0 + bx0), int(y0 + by0), int(x0 + bx1), int(y0 + by1)],
                              "count": count, "aspect": round(w / max(h, 1), 3)}
    json.dump(res, open(os.path.join(out, "parts.json"), "w"), indent=1)
    print("parts:", ", ".join(res["parts"]))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("sheet")
    ap.add_argument("out")
    ap.add_argument("--layout", default="car")
    ap.add_argument("--names", default="")
    a = ap.parse_args()
    split(a.sheet, a.out, a.layout, [n for n in a.names.split(",") if n] or None)
