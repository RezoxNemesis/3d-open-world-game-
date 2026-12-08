"""OREZ Forge · the planned skeleton, measured from the reference sheet BEFORE anything is generated.
    python skeleton_preview.py <job dir> [--category car|prop|character] [--length L] [--height H]
Runs the sheet measurement (blueprint) and writes <job>/stages/01_skeleton.glb in seconds, so the build shows up
on screen straight away: vehicles get wheels, axles, floor, cabin frame and door outlines; other things a size box.
Pure Python (no Blender): a tiny glTF writer with coloured materials."""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- tiny glb writer
class Scene:
    def __init__(self):
        self.meshes = []      # (positions, normals, indices, material index)
        self.mats = []

    def mat(self, rgba, emissive=0.0):
        self.mats.append({"pbrMetallicRoughness": {"baseColorFactor": list(rgba), "metallicFactor": 0.0, "roughnessFactor": 0.7},
                          **({"emissiveFactor": [c * emissive for c in rgba[:3]]} if emissive else {})})
        return len(self.mats) - 1

    def add(self, P, N, I, m):
        self.meshes.append((np.asarray(P, np.float32), np.asarray(N, np.float32), np.asarray(I, np.uint32), m))

    def box(self, c, s, m):
        c = np.array(c, float); s = np.array(s, float) / 2
        P, N, I = [], [], []
        for ax in range(3):
            for sg in (-1, 1):
                n = np.zeros(3); n[ax] = sg
                u = np.zeros(3); u[(ax + 1) % 3] = 1
                v = np.zeros(3); v[(ax + 2) % 3] = 1
                base = len(P)
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    P.append(c + s * (n + a * u + b * v)); N.append(n)
                I += ([base, base + 1, base + 2, base, base + 2, base + 3] if sg > 0 else [base, base + 2, base + 1, base, base + 3, base + 2])
        self.add(P, N, I, m)

    def bar(self, p0, p1, r, m, seg=8):
        p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d)
        if L < 1e-6:
            return
        w = d / L; a = np.array([1, 0, 0]) if abs(w[0]) < 0.9 else np.array([0, 1, 0])
        u = np.cross(w, a); u /= np.linalg.norm(u); v = np.cross(w, u)
        P, N, I = [], [], []
        for i in range(seg):
            t = 2 * math.pi * i / seg; n = math.cos(t) * u + math.sin(t) * v
            P += [p0 + r * n, p1 + r * n]; N += [n, n]
        for i in range(seg):
            a0, a1, b0, b1 = 2 * i, 2 * i + 1, (2 * i + 2) % (2 * seg), (2 * i + 3) % (2 * seg)
            I += [a0, b0, a1, a1, b0, b1]
        self.add(P, N, I, m)

    def disc(self, c, axis, r, w, m, seg=28):
        c = np.array(c, float); ax = np.array(axis, float)
        self.bar(c - ax * w / 2, c + ax * w / 2, r, m, seg)
        for sg in (-1, 1):
            cc = c + ax * w / 2 * sg
            a = np.array([0, 0, 1]) if abs(ax[2]) < 0.9 else np.array([1, 0, 0])
            u = np.cross(ax, a); u /= np.linalg.norm(u); v = np.cross(ax, u)
            P = [cc] + [cc + r * (math.cos(2 * math.pi * i / seg) * u + math.sin(2 * math.pi * i / seg) * v) for i in range(seg)]
            N = [ax * sg] * (seg + 1)
            I = []
            for i in range(seg):
                I += [0, 1 + i, 1 + (i + 1) % seg] if sg > 0 else [0, 1 + (i + 1) % seg, 1 + i]
            self.add(P, N, I, m)

    def save(self, path):
        """Write a .glb. Points are given in the vehicle json frame (x right, -y front, z up): turned to glTF here."""
        js = {"asset": {"version": "2.0", "generator": "OREZ Forge skeleton"}, "scene": 0, "scenes": [{"nodes": []}],
              "nodes": [], "meshes": [], "materials": self.mats, "accessors": [], "bufferViews": [], "buffers": []}
        blob = bytearray()

        def view(data, target):
            while len(blob) % 4:
                blob.append(0)
            js["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
            blob.extend(data)
            return len(js["bufferViews"]) - 1
        for P, N, I, m in self.meshes:
            Pg = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1).astype(np.float32)
            Ng = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1).astype(np.float32)
            vp = view(Pg.tobytes(), 34962); vn = view(Ng.tobytes(), 34962); vi = view(I.astype(np.uint32).tobytes(), 34963)
            ai = len(js["accessors"])
            js["accessors"] += [{"bufferView": vp, "componentType": 5126, "count": len(Pg), "type": "VEC3",
                                 "min": Pg.min(0).tolist(), "max": Pg.max(0).tolist()},
                                {"bufferView": vn, "componentType": 5126, "count": len(Ng), "type": "VEC3"},
                                {"bufferView": vi, "componentType": 5125, "count": len(I), "type": "SCALAR"}]
            js["meshes"].append({"primitives": [{"attributes": {"POSITION": ai, "NORMAL": ai + 1}, "indices": ai + 2, "material": m}]})
            js["nodes"].append({"mesh": len(js["meshes"]) - 1})
            js["scenes"][0]["nodes"].append(len(js["nodes"]) - 1)
        while len(blob) % 4:
            blob.append(0)
        js["buffers"].append({"byteLength": len(blob)})
        jb = json.dumps(js).encode()
        while len(jb) % 4:
            jb += b" "
        out = struct.pack("<III", 0x46546C67, 2, 28 + len(jb) + len(blob)) + struct.pack("<II", len(jb), 0x4E4F534A) + jb \
            + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
        tmp = path + ".tmp"; open(tmp, "wb").write(out); os.replace(tmp, path)


# ---------------------------------------------------------------- the plan
def run(job, category="auto", length=0.0, height=0.0):
    sys.path.insert(0, HERE)
    views = os.path.join(job, "views")
    boxes = json.load(open(os.path.join(views, "boxes.json")))
    name = os.path.basename(job).split("_", 2)[-1]
    import run_object as ro
    gcat, gl, gh = ro.guess(name)
    cat = gcat if category in ("auto", "", None) else category
    if not length and not height:
        length, height = gl, gh
    work = os.path.join(job, "object"); os.makedirs(work, exist_ok=True)
    box = lambda k: ",".join(str(int(v)) for v in boxes[k])
    cmd = [sys.executable, os.path.join(HERE, "blueprint.py"), os.path.join(views, "sheet.png"), os.path.join(work, "bp"),
           "--category", "car" if cat == "car" else "prop"]
    for k in ("side", "front", "back", "top"):
        if k in boxes:
            cmd += [f"--{k}", box(k)]
    if length:
        cmd += ["--length", str(length)]
    elif height:
        cmd += ["--height", str(height or 1.75)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    bpd = os.path.join(work, "bp")
    bj = [f for f in os.listdir(bpd) if f.endswith(".json")] if os.path.isdir(bpd) else []
    if r.returncode or not bj:
        sys.exit("measure failed: " + (r.stderr or r.stdout)[-300:])
    bp = json.load(open(os.path.join(bpd, bj[0])))
    L, H = bp["L"], bp["H"]; W = bp.get("W") or L * 0.4
    sc = Scene()
    mw = sc.mat((0.15, 0.6, 1.0, 1), 1.0); mc = sc.mat((1.0, 0.75, 0.1, 1), 1.0); md = sc.mat((1.0, 0.25, 0.2, 1), 1.0)
    mf = sc.mat((0.35, 0.35, 0.38, 1)); mb = sc.mat((0.6, 0.6, 0.65, 1))
    y0 = -L / 2                                          # front at -y, like the game json
    if cat == "car":
        R = bp.get("R", 0.33); yf = y0 + bp["wheel_front"]; yr = y0 + bp["wheel_rear"]; tx = W / 2 - 0.15
        for y in (yf, yr):
            for sd in (-1, 1):
                sc.disc((sd * tx, y, R), (1, 0, 0), R, 0.22, mw)
            sc.bar((-tx, y, R), (tx, y, R), 0.035, mw)
        floor = R * 0.9
        # cabin: where the side profile's roof is high (a car's cabin ends before the rear wheels' arch)
        prof = bp.get("profile_top") or []
        ys = [y0 + p[0] for p in prof if p[1] > 0.78 * max(q[1] for q in prof)] if prof else []
        c0, c1 = (min(ys), max(ys)) if ys else (y0 + L * 0.3, y0 + L * 0.75)
        c0 -= 0.2
        if L <= 5.8:                                     # passenger cars: doors sit between the wheel arches
            c0 = max(c0, yf + R * 1.1); c1 = min(c1, yr - R * 0.6)
            if c1 - c0 > 0.52 * L:                       # a cabin is about half a car's length at most
                mid = (c0 + c1) / 2; c0, c1 = mid - 0.26 * L, mid + 0.26 * L
        sc.box((0, (c0 + c1) / 2, floor), (W * 0.86, c1 - c0, 0.02), mf)
        belt = H * 0.58; roof = H - 0.08; cw = W / 2 - 0.12
        for (xa, ya, za), (xb, yb, zb) in [((-cw, c0, floor), (-cw, c0, roof)), ((cw, c0, floor), (cw, c0, roof)),
                                           ((-cw, c1, floor), (-cw, c1, roof)), ((cw, c1, floor), (cw, c1, roof)),
                                           ((-cw, c0, roof), (cw, c0, roof)), ((-cw, c1, roof), (cw, c1, roof)),
                                           ((-cw, c0, roof), (-cw, c1, roof)), ((cw, c0, roof), (cw, c1, roof)),
                                           ((-cw, c0, belt), (-cw, c1, belt)), ((cw, c0, belt), (cw, c1, belt))]:
            sc.bar((xa, ya, za), (xb, yb, zb), 0.025, mc)
        doors = [(c0 + 0.1, c1)] if L > 5.8 else [(c0 + 0.1, c0 + 0.55 * (c1 - c0)), (c0 + 0.57 * (c1 - c0), c1)]
        for da, db in doors:
            for sd in (-1, 1):
                x = sd * (W / 2 + 0.02)
                for pa, pb in [((x, da, floor), (x, db, floor)), ((x, da, roof - 0.05), (x, db, roof - 0.05)),
                               ((x, da, floor), (x, da, roof - 0.05)), ((x, db, floor), (x, db, roof - 0.05))]:
                    sc.bar(pa, pb, 0.02, md)
        plan = {"category": "car", "L": L, "W": W, "H": H, "R": R, "axles": [yf, yr], "cabin": [c0, c1], "doors": doors}
    else:
        # anything else: its true-size box and a centre line (people: a standing figure's height)
        sc.box((0, 0, 0.005), (W, L, 0.01), mf)
        for (xa, ya, za), (xb, yb, zb) in [((-W / 2, y0, 0), (-W / 2, y0, H)), ((W / 2, y0, 0), (W / 2, y0, H)),
                                           ((-W / 2, -y0, 0), (-W / 2, -y0, H)), ((W / 2, -y0, 0), (W / 2, -y0, H)),
                                           ((-W / 2, y0, H), (W / 2, y0, H)), ((-W / 2, -y0, H), (W / 2, -y0, H)),
                                           ((-W / 2, y0, H), (-W / 2, -y0, H)), ((W / 2, y0, H), (W / 2, -y0, H))]:
            sc.bar((xa, ya, za), (xb, yb, zb), 0.012 * max(1.0, H), mc)
        sc.bar((0, 0, 0), (0, 0, H), 0.02 * max(1.0, H), mb)
        plan = {"category": cat, "L": L, "W": W, "H": H}
    st = os.path.join(job, "stages"); os.makedirs(st, exist_ok=True)
    out = os.path.join(st, "01_skeleton.glb")
    sc.save(out)
    json.dump(plan, open(os.path.join(st, "plan.json"), "w"), indent=1)
    print("STAGE 1 Skeleton", out, flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("--category", default="auto")
    ap.add_argument("--length", type=float, default=0.0)
    ap.add_argument("--height", type=float, default=0.0)
    a = ap.parse_args()
    run(a.job, a.category, a.length, a.height)
