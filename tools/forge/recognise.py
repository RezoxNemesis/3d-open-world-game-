"""OREZ Forge · what is this picture?  Tells a reference sheet, a parts sheet and a single photo apart, so a project
folder with many pictures is built in the right order (skeleton and parts first, then the shell, then the rig).

    python recognise.py <image> [<image> ...]      prints one JSON line per image: {"file", "kind", "views", "why"}

kinds: "reference" (several views of ONE object: 3/4, front, back, side, top), "parts" (a grid of DIFFERENT
separate parts), "photo" (one view), "unknown". File names win when they say it (parts, interior, sheet, ref...)."""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

NAME_HINTS = [("parts", "parts"), ("interior", "parts"), ("cabin", "parts"), ("rig", "rig"), ("pose", "rig"),
              ("sheet", "reference"), ("reference", "reference"), ("_ref", "reference"), ("views", "reference")]


def blobs(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((900, 900))
    rgb = np.asarray(im).astype(np.float32)
    H, W = rgb.shape[:2]
    border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
    bg = np.median(border, 0)
    m = np.abs(rgb - bg).max(-1) > 24
    m = ndi.binary_closing(m, iterations=4)
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    out = []
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl is None:
            continue
        area = (lab[sl] == i + 1).sum()
        if area < H * W * 0.006:
            continue
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        out.append({"box": [x0 / W, y0 / H, x1 / W, y1 / H], "area": area / (H * W),
                    "mean": rgb[sl][lab[sl] == i + 1].mean(0).tolist()})
    return out, (W, H), bg.tolist()


def rows_of(bs):
    cy = sorted((b["box"][1] + b["box"][3]) / 2 for b in bs)
    rows, cur = [], [cy[0]] if cy else []
    for c in cy[1:]:
        if c - cur[-1] > 0.18:
            rows.append(cur); cur = [c]
        else:
            cur.append(c)
    if cur:
        rows.append(cur)
    return [len(r) for r in rows]


def similarity(bs):
    """Different parts look different (colour, shape); views of one object share its colours."""
    cols = np.array([b["mean"] for b in bs])
    asp = np.array([(b["box"][2] - b["box"][0]) / max(1e-3, b["box"][3] - b["box"][1]) for b in bs])
    return float(np.std(cols, 0).mean()), float(np.std(np.log(asp)))


def recognise(path):
    low = os.path.basename(path).lower()
    for key, kind in NAME_HINTS:
        if key in low:
            return {"file": path, "kind": kind, "why": f"name says {key}"}
    try:
        bs, (W, H), bg = blobs(path)
    except Exception as e:
        return {"file": path, "kind": "unknown", "why": str(e)}
    n = len(bs); rows = rows_of(bs) if bs else []
    if n <= 1:
        return {"file": path, "kind": "photo", "views": n, "why": "one object"}
    col_sd, asp_sd = similarity(bs)
    if n == 6 and rows == [3, 3]:
        kind = "parts"                  # Forge reference sheets have 5 views (3 + 2); a 3 x 2 grid is a parts sheet
    elif n == 5 and rows in ([3, 2], [2, 3]):
        kind = "reference"
    elif n >= 4 and asp_sd > 0.45 and col_sd > 22:
        kind = "parts"
    elif n >= 3:
        kind = "reference"
    else:
        kind = "photo"
    return {"file": path, "kind": kind, "views": n, "rows": rows, "colour_spread": round(col_sd, 1),
            "shape_spread": round(asp_sd, 2), "why": "layout"}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(recognise(p)))
