"""OREZ Forge · Adjust: change an Object Mode result's size, direction and colour directly, without Blender.

The geometry is never re-meshed: size and direction go into one transform node wrapped around the model, so
the shape stays exactly what the AI made.  Colour edits touch only the texture pixels that belong to the chosen
material (or the chosen colour range) and are always done from the untouched originals in game_original/, so
adjusting again never stacks blur or banding.

    python adjust.py <job dir> recipe.json           apply a recipe (also saved as <job>/adjust.json)
    python adjust.py <job dir> --length 6.5 --yaw 180 --saturation 0.85
    python adjust.py <job dir> --reset               back to the original Forge output
    python adjust.py <job dir> --info                print size, facing and materials

Recipe keys (all optional):
  length / width / height   metres along the model's own front-back / left-right / up axes
  scale                     factor for everything
  keep_proportions          true (default): one size value scales the whole model evenly; false: each given
                            axis is stretched on its own (only use small corrections there)
  yaw / pitch / roll        degrees (yaw 180 turns the front to the back; + is to the left seen from above)
  ground                    true (default when size/direction changes): stand on y = 0
  center                    true: centre it left-right and front-back (default false: keep the original pivot)
  brightness, contrast, saturation, gamma    1.0 = unchanged      hue  degrees      tint "#rrggbb" + tint_strength 0..1
  roughness / metallic      0..1 absolute (roughness 0.6+ = matte, no oily shine)
  emissive "#rrggbb"
  select_hue [from, to]     colour edits only on pixels of that hue range (e.g. [15, 45] = orange)
  materials {"paint": {...}, "glass": {...}}   per-material edits (name contains the key); same keys as above
  text                      plain English, e.g. "6.5 m long, facing back, less orange, matte, paint taxi yellow"
"""
from __future__ import annotations

import colorsys
import copy
import io
import json
import math
import os
import shutil
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

COLOUR_KEYS = ("brightness", "contrast", "saturation", "gamma", "hue", "tint", "tint_strength", "select_hue", "shift", "even")
MAT_KEYS = ("roughness", "metallic", "emissive")
TEMPLATE_SUFFIXES = ("_wheel.glb", "_steer.glb")     # placed by the json, transformed around their own origin


# ---------------------------------------------------------------- glb io
class Glb:
    def __init__(self, path):
        raw = open(path, "rb").read()
        magic, _ver, _len = struct.unpack_from("<III", raw, 0)
        assert magic == 0x46546C67, "not a glb"
        off, self.bin = 12, b""
        while off < len(raw):
            ln, typ = struct.unpack_from("<II", raw, off); off += 8
            chunk = raw[off:off + ln]; off += ln
            if typ == 0x4E4F534A:
                self.js = json.loads(chunk.decode("utf-8"))
            elif typ == 0x004E4942:
                self.bin = chunk
        self.path = path

    def view(self, i):
        bv = self.js["bufferViews"][i]
        o = bv.get("byteOffset", 0)
        return self.bin[o:o + bv["byteLength"]]

    def accessor(self, i):
        a = self.js["accessors"][i]
        if "bufferView" not in a:
            return None
        bv = self.js["bufferViews"][a["bufferView"]]
        ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8, 5122: np.int16, 5120: np.int8}[a["componentType"]]
        isz = np.dtype(dt).itemsize
        stride = bv.get("byteStride", 0) or ncomp * isz
        base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = a["count"]
        buf = np.frombuffer(self.bin, dtype=np.uint8, count=stride * (n - 1) + ncomp * isz, offset=base)
        out = np.lib.stride_tricks.as_strided(buf, shape=(n, ncomp * isz), strides=(stride, 1)).copy().view(dt).reshape(n, ncomp)
        if a.get("normalized"):
            out = out.astype(np.float32) / float(np.iinfo(dt).max)
        return out.astype(np.float64) if dt == np.float32 else out

    def save(self, path, replace_views: dict | None = None):
        """Write the glb, rebuilding the binary chunk so replaced images don't leave dead bytes behind."""
        replace_views = replace_views or {}
        js = self.js
        new = bytearray()
        for i, bv in enumerate(js.get("bufferViews", [])):
            data = replace_views.get(i, self.view(i))
            while len(new) % 4:
                new += b"\0"
            bv["byteOffset"] = len(new); bv["byteLength"] = len(data)
            new += data
        while len(new) % 4:
            new += b"\0"
        if js.get("buffers"):
            js["buffers"][0]["byteLength"] = len(new)
            js["buffers"][0].pop("uri", None)
        jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
        while len(jb) % 4:
            jb += b" "
        out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + (8 + len(new) if new else 0))
        out += struct.pack("<II", len(jb), 0x4E4F534A) + jb
        if new:
            out += struct.pack("<II", len(new), 0x004E4942) + bytes(new)
        tmp = path + ".tmp"
        open(tmp, "wb").write(out); os.replace(tmp, path)


# ---------------------------------------------------------------- math
def node_matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
    t = np.array(n.get("translation", [0, 0, 0]), dtype=np.float64)
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    s = np.array(n.get("scale", [1, 1, 1]), dtype=np.float64)
    m = np.eye(4); m[:3, :3] = r * s; m[:3, 3] = t
    return m


def rot_matrix(yaw=0.0, pitch=0.0, roll=0.0):
    """glTF frame (Y up). yaw about +Y, pitch about +X, roll about +Z, applied roll -> pitch -> yaw."""
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return ry @ rx @ rz


def world_points(g: Glb, max_pts=400000, skip=()):
    """Every vertex in scene space (bind pose for skinned meshes)."""
    js = g.js
    pts = []
    scene = js.get("scenes", [{}])[js.get("scene", 0)]

    def walk(i, parent):
        n = js["nodes"][i]
        m = parent @ node_matrix(n)
        if n.get("name") in skip:
            return
        if "mesh" in n:
            for prim in js["meshes"][n["mesh"]]["primitives"]:
                pi = prim["attributes"].get("POSITION")
                if pi is None:
                    continue
                p = g.accessor(pi)
                if p is None:   # compressed: fall back to the accessor box
                    a = js["accessors"][pi]
                    lo, hi = np.array(a["min"]), np.array(a["max"])
                    p = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
                m_ = np.eye(4) if "skin" in n else m
                pts.append(p[:, :3] @ m_[:3, :3].T + m_[:3, 3])
        for c in n.get("children", []):
            walk(c, m)

    for r in scene.get("nodes", []):
        walk(r, np.eye(4))
    if not pts:
        return np.zeros((1, 3))
    P = np.concatenate(pts)
    if len(P) > max_pts:
        P = P[np.linspace(0, len(P) - 1, max_pts).astype(int)]
    return P


def wrap(g: Glb, M: np.ndarray, name="ForgeAdjust"):
    js = g.js
    si = js.get("scene", 0)
    scene = js["scenes"][si]
    roots = scene.get("nodes", [])
    js["nodes"].append({"name": name, "matrix": [float(v) for v in M.T.reshape(-1)], "children": list(roots)})
    scene["nodes"] = [len(js["nodes"]) - 1]


def bake(g: Glb, M: np.ndarray, local_only=()):
    """Move the vertices themselves (positions, normals, tangents) by M. Exact affine maths: the shape is unchanged.
    Nodes named in local_only (car doors kept in hinge space, placed by the game) get only the turn/size part.
    Skinned meshes are wrapped in a transform node instead (their bones carry the pose)."""
    js = g.js
    data = bytearray(g.bin)
    done = set()
    skinned = False
    scene = js.get("scenes", [{}])[js.get("scene", 0)]
    Lonly = np.eye(4); Lonly[:3, :3] = M[:3, :3]

    def put(ai, arr):
        a = js["accessors"][ai]
        bv = js["bufferViews"][a["bufferView"]]
        ncomp = arr.shape[1]
        stride = bv.get("byteStride", 0) or ncomp * 4
        base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        view = np.ndarray(shape=(len(arr), ncomp), dtype="<f4", buffer=data, offset=base, strides=(stride, 4))
        view[:] = arr.astype(np.float32)
        if a["type"] == "VEC3" and key_is_pos(ai):
            a["min"] = [float(x) for x in view.min(0)]; a["max"] = [float(x) for x in view.max(0)]

    pos_set = set()
    key_is_pos = lambda ai: ai in pos_set

    def walk(i, parent):
        nonlocal skinned
        n = js["nodes"][i]
        W = parent @ node_matrix(n)
        if "mesh" in n:
            if "skin" in n:
                skinned = True
            else:
                Me = Lonly if n.get("name") in local_only else M
                A = np.linalg.inv(W) @ Me @ W
                A3 = A[:3, :3]; Nm = np.linalg.inv(A3).T
                for prim in js["meshes"][n["mesh"]]["primitives"]:
                    at = prim["attributes"]
                    for key in ("POSITION", "NORMAL", "TANGENT"):
                        ai = at.get(key)
                        if ai is None or ai in done or js["accessors"][ai].get("componentType") != 5126:
                            continue
                        done.add(ai)
                        if key == "POSITION":
                            pos_set.add(ai)
                        v = g.accessor(ai)
                        if key == "POSITION":
                            v[:, :3] = v[:, :3] @ A3.T + A[:3, 3]
                        elif key == "NORMAL":
                            w = v[:, :3] @ Nm.T; v[:, :3] = w / np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-12)
                        else:
                            w = v[:, :3] @ A3.T; v[:, :3] = w / np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-12)
                            if np.linalg.det(A3) < 0: v[:, 3] = -v[:, 3]
                        put(ai, v)
        for c in n.get("children", []):
            walk(c, W)

    for r in scene.get("nodes", []):
        walk(r, np.eye(4))
    g.bin = bytes(data)
    if skinned:
        wrap(g, M)


# ---------------------------------------------------------------- colour
def hsv_arrays(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    nz = d > 1e-6
    rm = nz & (mx == r); gm = nz & (mx == g) & ~rm; bm = nz & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    h *= 60.0
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return h, s, mx


def colour_ops(rgb: np.ndarray, o: dict, mask: np.ndarray | None):
    """rgb float 0..1 (H, W, 3). Edits only where mask (bool) is True; the mask edge is feathered 1 px."""
    x = rgb.copy()
    if o.get("select_hue"):
        h0, h1 = o["select_hue"]
        h, s, v = hsv_arrays(x)
        sel = ((h >= h0) & (h <= h1)) if h0 <= h1 else ((h >= h0) | (h <= h1))
        sel &= (s > 0.15) & (v > 0.08)
        mask = sel if mask is None else (mask & sel)
    if "hue" in o and abs(float(o["hue"])) > 0.01:
        k = math.radians(float(o["hue"]))
        # rotate around the grey axis (keeps luminance, no banding)
        c, s_ = math.cos(k), math.sin(k)
        w = 1 / 3.0
        m = np.array([[c + (1 - c) * w, (1 - c) * w - s_ * math.sqrt(w), (1 - c) * w + s_ * math.sqrt(w)],
                      [(1 - c) * w + s_ * math.sqrt(w), c + (1 - c) * w, (1 - c) * w - s_ * math.sqrt(w)],
                      [(1 - c) * w - s_ * math.sqrt(w), (1 - c) * w + s_ * math.sqrt(w), c + (1 - c) * w]])
        x = x @ m.T
    if "saturation" in o:
        lum = (x @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
        x = lum + (x - lum) * float(o["saturation"])
    if "even" in o and float(o["even"]) > 0:
        # de-lighting: the generator paints light and shadow into the texture (a dark side, a bright roof). The broad
        # brightness changes (larger than ~1/24 of the texture) are evened out; edges, panel lines and detail stay.
        from scipy import ndimage as _ndi
        k = float(o["even"]); lum = x @ np.array([0.2126, 0.7152, 0.0722])
        sig = max(4.0, min(x.shape[:2]) / 24.0)
        wgt = np.ones_like(lum) if mask is None else mask.astype(np.float32)
        blur = _ndi.gaussian_filter(lum * wgt, sig) / np.maximum(_ndi.gaussian_filter(wgt, sig), 1e-3)
        target = float(np.median(lum[wgt > 0.5])) if (wgt > 0.5).any() else float(lum.mean())
        gain = np.clip(target / np.maximum(blur, 1e-3), 0.5, 2.0) ** k
        x = x * gain[..., None]
    if "shift" in o:                       # move the colour's average, keeping the texture's own variation
        x = x + np.array(o["shift"], dtype=np.float32)
    if "contrast" in o:
        x = (x - 0.5) * float(o["contrast"]) + 0.5
    if "brightness" in o:
        x = x * float(o["brightness"])
    if "gamma" in o and float(o["gamma"]) > 0:
        x = np.clip(x, 0, 1) ** (1.0 / float(o["gamma"]))
    if o.get("tint"):
        t = np.array([int(o["tint"].lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
        st = float(o.get("tint_strength", 0.5))
        lum = (x @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
        tl = float(t @ np.array([0.2126, 0.7152, 0.0722])) or 1e-3
        x = x * (1 - st) + (lum * t / tl) * st          # recolour, keeping the shading of the original
    x = np.clip(x, 0, 1)
    if mask is None:
        return x
    mf = mask.astype(np.float32)
    if mf.shape[0] > 2 and mf.shape[1] > 2:   # 1 px feather so the seam between parts doesn't show
        p = np.pad(mf, 1, mode="edge")
        mf = (p[1:-1, 1:-1] * 4 + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 8.0
    return rgb * (1 - mf[..., None]) + x * mf[..., None]


def uv_mask(g: Glb, prims: list, size):
    """Pixels of the texture used by these primitives (rasterised UV triangles)."""
    W, H = size
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    for prim in prims:
        ti = prim["attributes"].get("TEXCOORD_0")
        if ti is None:
            continue
        uv = g.accessor(ti)
        if uv is None:
            continue
        idx = g.accessor(prim["indices"]).reshape(-1).astype(np.int64) if "indices" in prim else np.arange(len(uv))
        tri = idx[: len(idx) // 3 * 3].reshape(-1, 3)
        px = np.stack([uv[:, 0] * W, uv[:, 1] * H], 1)       # glTF UV origin is the top-left of the image
        for t in px[tri]:
            dr.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=255)
    a = np.array(im) > 0
    # grow 2 px so texture filtering at island borders picks up the edited colour too
    for _ in range(2):
        b = a.copy(); b[1:] |= a[:-1]; b[:-1] |= a[1:]; b[:, 1:] |= a[:, :-1]; b[:, :-1] |= a[:, 1:]; a = b
    return a


def edit_colours(g: Glb, recipe: dict) -> dict:
    """Returns {bufferView index: new image bytes}."""
    js = g.js
    whole = {k: recipe[k] for k in COLOUR_KEYS if k in recipe}
    per = {k: {kk: vv for kk, vv in v.items() if kk in COLOUR_KEYS} for k, v in (recipe.get("materials") or {}).items()}
    per = {k: v for k, v in per.items() if v}
    if not whole and not per:
        return {}
    mats = js.get("materials", [])
    prims_by_mat = {}
    for m in js.get("meshes", []):
        for p in m["primitives"]:
            prims_by_mat.setdefault(p.get("material", -1), []).append(p)
    out = {}
    for img_i, img in enumerate(js.get("images", [])):
        if "bufferView" not in img:
            continue
        users = []
        for mi, m in enumerate(mats):
            bct = (m.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
            if bct is not None and js["textures"][bct["index"]].get("source") == img_i:
                users.append(mi)
        if not users:
            continue
        pil = Image.open(io.BytesIO(g.view(img["bufferView"])))
        mode = pil.mode
        rgba = np.asarray(pil.convert("RGBA")).astype(np.float32) / 255.0
        rgb = rgba[..., :3]
        changed = False
        if whole:
            rgb = colour_ops(rgb, whole, None); changed = True
        for key, ops in per.items():
            mine = [mi for mi in users if key.lower() in (mats[mi].get("name") or "").lower()]
            if not mine:
                continue
            if len(mine) == len(users) and len(users) == 1:
                rgb = colour_ops(rgb, ops, None)
            else:
                prims = [p for mi in mine for p in prims_by_mat.get(mi, [])]
                rgb = colour_ops(rgb, ops, uv_mask(g, prims, pil.size))
            changed = True
        if not changed:
            continue
        rgba[..., :3] = rgb
        res = Image.fromarray(np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")
        if "A" not in mode and mode != "P":
            res = res.convert("RGB")
        buf = io.BytesIO()
        if img.get("mimeType") == "image/jpeg":
            res.convert("RGB").save(buf, "JPEG", quality=95, subsampling=0)
        else:
            res.save(buf, "PNG", optimize=False, compress_level=6); img["mimeType"] = "image/png"
        out[img["bufferView"]] = buf.getvalue()
    return out


def edit_materials(g: Glb, recipe: dict):
    def apply(m, o):
        pbr = m.setdefault("pbrMetallicRoughness", {})
        if "roughness" in o:
            pbr["roughnessFactor"] = float(np.clip(o["roughness"], 0, 1))
        if "metallic" in o:
            pbr["metallicFactor"] = float(np.clip(o["metallic"], 0, 1))
        if o.get("emissive"):
            h = o["emissive"].lstrip("#")
            m["emissiveFactor"] = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    whole = {k: recipe[k] for k in MAT_KEYS if k in recipe}
    for m in g.js.get("materials", []):
        nm = (m.get("name") or "").lower()
        if whole and not any(w in nm for w in ("glass", "light", "lamp", "window", "mirror")):
            apply(m, whole)       # "matte" for the whole model never frosts the windows or the lamps
        for key, o in (recipe.get("materials") or {}).items():
            if key.lower() in (m.get("name") or "").lower():
                apply(m, o)


# ---------------------------------------------------------------- recipe -> transform
def plan_transform(P: np.ndarray, recipe: dict, category: str):
    lo, hi = P.min(0), P.max(0)
    ext = np.maximum(hi - lo, 1e-6)                    # x = width, y = height, z = length (glTF frame)
    S = np.ones(3)
    if "scale" in recipe:
        S *= float(recipe["scale"])
    want = {0: recipe.get("width"), 1: recipe.get("height"), 2: recipe.get("length")}
    want = {k: float(v) for k, v in want.items() if v not in (None, "", 0)}
    if want:
        if recipe.get("keep_proportions", True):
            # one even scale: average of the asked ratios (exact when only one size is given)
            f = float(np.mean([v / ext[k] for k, v in want.items()]))
            S = np.full(3, f)
        else:
            for k, v in want.items():
                S[k] = v / ext[k]
            # unspecified axes follow the mean of the specified ones so the model isn't squashed
            rest = [k for k in range(3) if k not in want]
            if rest:
                f = float(np.mean([S[k] for k in want]))
                for k in rest:
                    S[k] = f
    R = rot_matrix(float(recipe.get("yaw", 0)), float(recipe.get("pitch", 0)), float(recipe.get("roll", 0)))
    L = R @ np.diag(S)
    Q = P @ L.T
    t = np.zeros(3)
    qlo, qhi = Q.min(0), Q.max(0)
    if recipe.get("center", False):
        if category == "character":
            t[0] = -np.median(Q[:, 0]); t[2] = -np.median(Q[:, 2])
        else:
            t[0] = -(qlo[0] + qhi[0]) / 2; t[2] = -(qlo[2] + qhi[2]) / 2
    if recipe.get("ground", True):
        t[1] = -qlo[1]
    M = np.eye(4); M[:3, :3] = L; M[:3, 3] = t
    return M, S


# json (Blender, Z up) <-> glTF (Y up)
def j2g(p): return np.array([p[0], p[2], -p[1]], dtype=np.float64)
def g2j(p): return [round(float(p[0]), 4), round(float(-p[2]), 4), round(float(p[1]), 4)]


def adjust_info(info: dict, M: np.ndarray, S: np.ndarray, body_pts: np.ndarray):
    """Move every point in the game json the same way as the body, so wheels, hinges and lamps stay on the car."""
    L, t = M[:3, :3], M[:3, 3]
    R = L @ np.diag(1 / S)
    tp = lambda p: g2j(L @ j2g(p) + t)
    tv = lambda v: [round(float(c), 4) for c in g2j(R @ j2g(v))]
    if "wheels" in info:
        info["wheels"] = {k: tp(v) for k, v in info["wheels"].items()}
        # turned round: the wheels that are now at the front are the ones that steer
        fwd = R @ np.array([0.0, 0.0, 1.0])
        if fwd[2] < -0.5 and set(info["wheels"]) >= {"FL", "FR", "RL", "RR"}:
            w = info["wheels"]
            info["wheels"] = {"FL": w["RR"], "FR": w["RL"], "RL": w["FR"], "RR": w["FL"]}
    if "radius" in info:
        info["radius"] = round(float(info["radius"]) * float(S[1]), 4)
    for k in ("steer",):
        if k in info:
            info[k] = tp(info[k])
    for k, lst in (info.get("lights") or {}).items():
        info["lights"][k] = [tp(p) for p in lst]
    for p in (info.get("parts") or {}).values():
        if "hinge" in p:
            p["hinge"] = tp(p["hinge"])
        if "axis" in p:
            p["axis"] = tv(p["axis"])
    Q = body_pts @ L.T + t
    lo, hi = Q.min(0), Q.max(0)
    jl, jh = g2j(lo), g2j(hi)
    info["min"] = [min(a, b) for a, b in zip(jl, jh)]
    info["max"] = [max(a, b) for a, b in zip(jl, jh)]
    info["length"] = round(float(hi[2] - lo[2]), 4)
    info["width"] = round(float(hi[0] - lo[0]), 4)
    info["height"] = round(float(hi[1] - lo[1]), 4)
    return info


# ---------------------------------------------------------------- plain-English requests
HUES = {"red": (345, 15), "orange": (15, 45), "yellow": (45, 70), "green": (70, 170), "cyan": (170, 200),
        "blue": (200, 260), "purple": (260, 300), "pink": (300, 345)}
NAMED = {"red": "#c81e1e", "orange": "#e8731a", "yellow": "#f2c200", "taxi yellow": "#f5c518", "green": "#2e8b3a",
         "blue": "#1f4fb4", "navy": "#1b2a4a", "white": "#f2f2f2", "black": "#151515", "grey": "#8a8a8a",
         "gray": "#8a8a8a", "silver": "#b9bcc0", "brown": "#6b4423", "beige": "#d8c8a8", "purple": "#6a3d9a", "pink": "#e88aa8"}


def parse_text(text: str) -> dict:
    """'6.5 m long, 2.4 m wide, facing back, less orange, matte, paint yellow' -> recipe."""
    import re
    t = " " + text.lower().replace(",", " , ") + " "
    r: dict = {}
    num = r"(\d+(?:\.\d+)?)\s*(m|cm|mm|metres?|meters?|ft|feet)?"
    unit = lambda v, u: float(v) * {"cm": .01, "mm": .001, "ft": .3048, "feet": .3048}.get((u or "m").rstrip("s") if u not in ("feet",) else u, 1.0)
    for key, words in (("length", r"long|length|lengthwise"), ("width", r"wide|width|broad|breadth"),
                       ("height", r"tall|high|height")):
        m = re.search(num + r"\s*(?:in\s+)?(?:" + words + r")\b", t) or re.search(r"(?:" + words + r")\s*(?:of|=|:|to)?\s*" + num, t)
        if m:
            r[key] = round(unit(m.group(1), m.group(2)), 4)
    if sum(k in r for k in ("length", "width", "height")) >= 2 and not re.search(r"keep (the )?(shape|proportion)", t):
        r["keep_proportions"] = False
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|times|%)\s*(bigger|larger|smaller)?", t)
    if m and ("bigger" in t or "smaller" in t or "scale" in t or "%" in m.group(0)):
        f = float(m.group(1)) / (100.0 if "%" in m.group(0) else 1.0)
        r["scale"] = f if "smaller" not in t or f < 1 else 1.0 / f
    m = re.search(r"(?:turn|rotate|yaw)\s*(?:it\s*)?(left|right)?\s*(?:by\s*)?(-?\d+(?:\.\d+)?)\s*(?:degrees|deg|°)?\s*(left|right)?", t)
    if m:
        d = float(m.group(2)); side = m.group(1) or m.group(3)
        r["yaw"] = -d if side == "right" else d
    for w, deg in (("face back", 180), ("facing back", 180), ("backwards", 180), ("turn around", 180), ("front to back", 180),
                   ("face left", 90), ("facing left", 90), ("face right", -90), ("facing right", -90)):
        if w in t:
            r["yaw"] = deg
    m = re.search(r"tilt\s*(?:it\s*)?(forward|back)?\s*(-?\d+(?:\.\d+)?)", t)
    if m:
        r["pitch"] = float(m.group(2)) * (1 if m.group(1) != "back" else -1)
    if re.search(r"\b(much )?brighter\b|lighter", t): r["brightness"] = 1.35 if "much" in t else 1.15
    if re.search(r"\bdarker\b", t): r["brightness"] = 0.7 if "much darker" in t else 0.85
    if re.search(r"more (colou?rful|saturated|vivid)|richer colou?r", t): r["saturation"] = 1.25
    if re.search(r"less (colou?rful|saturated)|duller|muted|washed", t): r["saturation"] = 0.75
    if "more contrast" in t: r["contrast"] = 1.2
    if "less contrast" in t or "softer" in t: r["contrast"] = 0.85
    if re.search(r"matte|no (oily )?shine|not shiny|less shiny|less shine|dull finish", t): r["roughness"] = 0.75
    if re.search(r"glossy|shiny|more shine|polished", t) and "not shiny" not in t and "less shiny" not in t: r["roughness"] = 0.25
    if re.search(r"\bmetal(lic)?\b", t) and "not metal" not in t: r["metallic"] = 0.8
    if "warmer" in t: r.update(tint="#ffb070", tint_strength=0.12)
    if "cooler" in t: r.update(tint="#9cc4ff", tint_strength=0.12)
    m = re.search(r"less (red|orange|yellow|green|cyan|blue|purple|pink)\b", t)
    if m:
        lo, hi = HUES[m.group(1)]
        r["select_hue"] = [lo, hi]; r["saturation"] = 0.7
        if m.group(1) == "orange": r["hue"] = 10           # orange -> towards yellow (the taxi problem)
    m = re.search(r"\b(paint|body|glass|trim|tyre|tire|rim|seat|skin|shirt|jacket|pants|light)s?\s*(?:colou?r\s*)?(?:to\s*|=\s*|in\s*)?(taxi yellow|" + "|".join(NAMED) + r"|#[0-9a-f]{6})\b", t) or \
        re.search(r"\b(taxi yellow|" + "|".join(NAMED) + r"|#[0-9a-f]{6})\s*(paint|body|glass|trim|tyres?|tires?|rims?|seats?|skin|shirt|jacket|pants)\b", t)
    if m:
        a, b = m.group(1), m.group(2)
        part, col = (a, b) if not (a in NAMED or a.startswith("#") or a == "taxi yellow") else (b, a)
        part = {"body": "paint", "tire": "tyre", "tires": "tyre", "tyres": "tyre"}.get(part, part.rstrip("s") if part != "glass" else part)
        r.setdefault("materials", {})[part] = {"tint": NAMED.get(col, col), "tint_strength": 0.85}
    else:
        m = re.search(r"(?:make it|colou?r(?:ed)?|recolou?r(?: it)?(?: to)?)\s+(taxi yellow|" + "|".join(NAMED) + r"|#[0-9a-f]{6})\b", t)
        if m:
            r.update(tint=NAMED.get(m.group(1), m.group(1)), tint_strength=0.85)
    if re.search(r"even (out )?(the )?(light|lighting|shading)|remove (the )?(baked )?(light|shadows?)|de-?light|flat light", t): r["even"] = 0.8
    if re.search(r"\bcent(er|re)\b", t): r["center"] = True
    if re.search(r"on the ground|ground it|stand on the ground", t): r["ground"] = True
    return r


# ---------------------------------------------------------------- colour check against the sheet
def paint_match(job: str, log=print) -> dict:
    """Compare the model's paint with the body colour in the sheet's side view and return a recipe that brings
    the paint back to it (brightness + a light tint, paint only). Empty when they already agree."""
    from PIL import Image as _I
    views = os.path.join(job, "views"); bpd = os.path.join(job, "object", "bp")
    side = os.path.join(views, "side.png"); mk = os.path.join(bpd, "side_mask.png")
    if not (os.path.isfile(side) and os.path.isfile(mk)):
        return {}
    img = np.asarray(_I.open(side).convert("RGB")).astype(np.float32)
    m = np.asarray(_I.open(mk).convert("L").resize((img.shape[1], img.shape[0]))) > 127
    H = img.shape[0]
    rows = np.zeros_like(m); ys = np.nonzero(m.any(1))[0]
    if not len(ys):
        return {}
    top, bot = ys.min(), ys.max()
    rows[int(top + 0.45 * (bot - top)):int(top + 0.72 * (bot - top))] = True      # the door panels, under the windows
    px = img[m & rows]
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    px = px[(lum > np.percentile(lum, 20)) & (lum < np.percentile(lum, 85))]
    if len(px) < 200:
        return {}
    want = np.median(px, 0) / 255.0
    rep = json.load(open(os.path.join(job, "object_report.json")))
    gdir = os.path.join(job, "game"); body = main_glb(gdir, rep["name"], rep.get("category", "prop"))
    g = Glb(os.path.join(gdir, body))
    mats = g.js.get("materials", [])
    pm = [i for i, mm in enumerate(mats) if "paint" in (mm.get("name") or "").lower()]
    if not pm or not g.js.get("images"):
        return {}
    prims = [p for me in g.js["meshes"] for p in me["primitives"] if p.get("material") in pm]
    bct = (mats[pm[0]].get("pbrMetallicRoughness") or {}).get("baseColorTexture")
    if bct is None:
        return {}
    im = g.js["images"][g.js["textures"][bct["index"]]["source"]]
    tex = _I.open(io.BytesIO(g.view(im["bufferView"]))).convert("RGB")
    mask = uv_mask(g, prims, tex.size)
    tp = np.asarray(tex).astype(np.float32)[mask] / 255.0
    if len(tp) < 200:
        return {}
    tl = tp @ np.array([0.2126, 0.7152, 0.0722])
    tp = tp[(tl > np.percentile(tl, 20)) & (tl < np.percentile(tl, 85))]
    have = np.median(tp, 0)
    lw, lh = float(want @ np.array([0.2126, 0.7152, 0.0722])), float(have @ np.array([0.2126, 0.7152, 0.0722]))
    diff = float(np.abs(want - have).max())
    log(f"paint: sheet {np.round(want * 255).astype(int).tolist()} model {np.round(have * 255).astype(int).tolist()} (difference {diff:.2f})")
    if diff < 0.06:
        return {}
    # a photo of a dark car is its reflections and shading, not its paint: near-black paint photographs as dark
    # grey-blue. Lifting the texture to the photo's value turned a black car grey and blotchy (sedan3, 8 Dec), so
    # dark colours are left as generated; only clear mistakes (wrong hue or a much too dark/light car) are fixed.
    if lw < 0.3 and lh < 0.3:
        log("paint: dark car, kept as generated")
        return {}
    # shift the paint's average onto the sheet's, keep the panel shading and detail as they were generated
    return {"materials": {"Paint": {"shift": [round(float(w_ - h_), 4) for w_, h_ in zip(want, have)]}}}


# ---------------------------------------------------------------- main entry
def originals(job):
    gdir, odir = os.path.join(job, "game"), os.path.join(job, "game_original")
    if not os.path.isdir(odir):
        shutil.copytree(gdir, odir)
    return gdir, odir


def main_glb(odir, name, category):
    for cand in ([f"{name}_npc.glb", f"{name}_rigged.glb"] if category == "character" else []) + \
                [f"{name}_body.glb", f"{name}.glb"]:
        if os.path.isfile(os.path.join(odir, cand)):
            return cand
    gl = [f for f in os.listdir(odir) if f.endswith(".glb") and not f.endswith(TEMPLATE_SUFFIXES)]
    return sorted(gl, key=lambda f: -os.path.getsize(os.path.join(odir, f)))[0]


def apply(job: str, recipe: dict, log=print) -> dict:
    rep = json.load(open(os.path.join(job, "object_report.json")))
    name, category = rep["name"], rep.get("category", "prop")
    if recipe.get("text"):
        parsed = parse_text(recipe["text"])
        parsed.update({k: v for k, v in recipe.items() if k != "text"})
        parsed["text"] = recipe["text"]
        recipe = parsed
        log("understood: " + json.dumps({k: v for k, v in recipe.items() if k != "text"}))
    gdir, odir = originals(job)
    if recipe.get("reset"):
        shutil.rmtree(gdir); shutil.copytree(odir, gdir)
        if os.path.isfile(os.path.join(job, "adjust.json")):
            os.remove(os.path.join(job, "adjust.json"))
        log("reset to the original Forge output"); return {"reset": True}
    body = main_glb(odir, name, category)
    gb = Glb(os.path.join(odir, body))
    hinge_nodes = set()
    for f in os.listdir(odir):
        if f.endswith(".json") and category == "car":
            try:
                hinge_nodes |= {p.get("node") for p in (json.load(open(os.path.join(odir, f))).get("parts") or {}).values() if p.get("node")}
            except Exception:
                pass
    P = world_points(gb, skip=hinge_nodes)
    M, S = plan_transform(P, recipe, category)
    moved = any(k in recipe for k in ("length", "width", "height", "scale", "yaw", "pitch", "roll", "center")) or \
        recipe.get("ground") is True
    summary = {"files": []}
    for f in sorted(os.listdir(odir)):
        src, dst = os.path.join(odir, f), os.path.join(gdir, f)
        if f.endswith(".glb"):
            g = Glb(src)
            if moved:
                if f.endswith(TEMPLATE_SUFFIXES):
                    T = np.eye(4); T[:3, :3] = M[:3, :3]
                    if category == "car" and f.endswith("_wheel.glb"):
                        T[:3, :3] = np.diag(S)      # wheels are spun by the game: scale them, never turn them
                    bake(g, T)
                else:
                    bake(g, M, local_only=hinge_nodes)
            edit_materials(g, recipe)
            g.save(dst, edit_colours(g, recipe))
            summary["files"].append(f)
        elif f.endswith(".json") and category == "car":
            info = json.load(open(src))
            json.dump(adjust_info(info, M, S, P), open(dst, "w"), indent=1)
            summary["files"].append(f)
        elif f.endswith(".json"):
            shutil.copy2(src, dst)
    names = [m.get("name") or "" for f in summary["files"] if f.endswith(".glb")
             for m in Glb(os.path.join(gdir, f)).js.get("materials", [])]
    missing = [k for k in (recipe.get("materials") or {}) if not any(k.lower() in n.lower() for n in names)]
    if missing:
        summary["unmatched_materials"] = missing
        log("no material named " + ", ".join(missing) + " (this model has: " + ", ".join(sorted(set(names))) + ")")
    Q = P @ M[:3, :3].T + M[:3, 3]
    lo, hi = Q.min(0), Q.max(0)
    summary.update(size={"length": round(float(hi[2] - lo[2]), 3), "width": round(float(hi[0] - lo[0]), 3),
                         "height": round(float(hi[1] - lo[1]), 3)}, scale=[round(float(v), 4) for v in S])
    rec = dict(recipe); rec["result"] = summary
    json.dump(rec, open(os.path.join(job, "adjust.json"), "w"), indent=1)
    log(f"adjusted {name}: length {summary['size']['length']} m, width {summary['size']['width']} m, "
        f"height {summary['size']['height']} m; {len(summary['files'])} files")
    return summary


def info(job: str) -> dict:
    rep = json.load(open(os.path.join(job, "object_report.json")))
    name, category = rep["name"], rep.get("category", "prop")
    gdir = os.path.join(job, "game")
    g = Glb(os.path.join(gdir, main_glb(gdir, name, category)))
    skip = set()
    if category == "car":
        for f in os.listdir(gdir):
            if f.endswith(".json"):
                try:
                    skip |= {p.get("node") for p in (json.load(open(os.path.join(gdir, f))).get("parts") or {}).values() if p.get("node")}
                except Exception:
                    pass
    P = world_points(g, skip=skip)
    lo, hi = P.min(0), P.max(0)
    return {"name": name, "category": category,
            "length": round(float(hi[2] - lo[2]), 3), "width": round(float(hi[0] - lo[0]), 3), "height": round(float(hi[1] - lo[1]), 3),
            "materials": [m.get("name", "") for m in g.js.get("materials", [])],
            "adjusted": os.path.isfile(os.path.join(job, "adjust.json"))}


def _cli():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    job, rest = a[0], a[1:]
    if rest[:1] == ["--info"]:
        print(json.dumps(info(job), indent=1)); return
    recipe = {}
    if rest and rest[0].endswith(".json"):
        recipe = json.load(open(rest[0])); rest = rest[1:]
    i = 0
    while i < len(rest):
        k = rest[i].lstrip("-").replace("-", "_")
        if k == "reset":
            recipe["reset"] = True; i += 1; continue
        v = rest[i + 1]; i += 2
        try:
            recipe[k] = json.loads(v)
        except Exception:
            recipe[k] = v
    apply(job, recipe)
    # a fix you made by hand is remembered (Forge builds it in once you keep making the same fix)
    try:
        import learn
        rec = dict(recipe)
        if isinstance(rec.get("text"), str):
            rec.update(parse_text(rec["text"]))
        cat = json.load(open(os.path.join(job, "object_report.json"))).get("category", "prop")
        learn.record("adjust", cat, job, rec)
    except Exception:
        pass


if __name__ == "__main__":
    _cli()
