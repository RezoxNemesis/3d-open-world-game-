# The raw-output experiment: put Forge's generated model into the game exactly as it came out of the generator,
# with no Forge processing on the mesh (no hollowing, no door cuts, no decimation, no colour change).
# Only what the game needs to place it is added: one wrapper node that turns, scales and grounds it to the same size
# and direction as the processed build, and the processed build's wheel/size numbers so it can sit on the road.
#   python install_raw.py <forge job dir> <game name>          e.g.  .../assets/..._sedan3  sedan3raw
import sys, os, json, shutil
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import adjust as A

job, target = sys.argv[1], sys.argv[2]
rep = json.load(open(os.path.join(job, "object_report.json"))); name = rep["name"]
gdir = os.path.join(job, "game")
info = json.load(open(os.path.join(gdir, name + ".json")))
raw = A.Glb(os.path.join(job, "model.glb"))
P = A.world_points(raw, 200000)
Q = A.world_points(A.Glb(os.path.join(gdir, name + "_body.glb")), 200000)     # processed body, glTF frame (y up, front +z)


def occ(X, lo, hi, n=48):
    """Three silhouettes (side, top, front) of a point cloud on a fixed grid."""
    g = np.clip(((X - lo) / (hi - lo) * (n - 1)).astype(int), 0, n - 1)
    out = []
    for a, b in ((2, 1), (0, 2), (0, 1)):
        m = np.zeros((n, n), bool); m[g[:, a], g[:, b]] = True; out.append(m)
    return out


qlo, qhi = Q.min(0), Q.max(0); qc = (qlo + qhi) / 2; qsize = qhi - qlo
Qo = occ(Q, qlo, qhi)
axes = np.eye(3)
best = None
# glTF is y-up and the generator follows it, so up stays up ("as generated"); only the heading is searched
# (a silhouette alone can't tell a car from the same car upside down)
for up in (1,):
    for su in (1,):
        u = axes[up] * su
        f0 = axes[(up + 1) % 3]
        for k in range(4):
            ang = k * np.pi / 2
            fwd = f0 * np.cos(ang) + np.cross(u, f0) * np.sin(ang)
            right = np.cross(u, fwd)                               # glTF: x right, y up, z front
            R = np.stack([right, u, fwd])                          # rows: new x, y, z
            X = P @ R.T
            lo, hi = X.min(0), X.max(0)
            s = qsize[2] / max(hi[2] - lo[2], 1e-6)                # same length as the processed build
            X = (X - (lo + hi) / 2) * s
            X[:, 1] += -X[:, 1].min() + qlo[1]                      # standing on the same ground
            X[:, [0, 2]] += qc[[0, 2]]
            Xo = occ(X, qlo, qhi)
            iou = np.mean([(a & b).sum() / max((a | b).sum(), 1) for a, b in zip(Xo, Qo)])
            if best is None or iou > best[0]:
                M = np.eye(4); M[:3, :3] = R * s
                lo2 = (P @ M[:3, :3].T).min(0); hi2 = (P @ M[:3, :3].T).max(0)
                M[:3, 3] = [qc[0] - (lo2[0] + hi2[0]) / 2, qlo[1] - lo2[1], qc[2] - (lo2[2] + hi2[2]) / 2]
                best = (iou, M)
print("raw model placed: silhouette match with the processed build %.3f" % best[0])
A.wrap(raw, best[1], "ForgeRawPlace")
dst = os.path.join(os.path.expanduser("~/Games/LumenNYC"), "game_data", "vehicles" if rep["category"] == "car" else "props")
raw.save(os.path.join(dst, target + "_body.glb"))
ri = {k: v for k, v in info.items() if k not in ("parts", "steer", "cabin", "skeleton", "lights")}
ri["name"] = target; ri["raw"] = True
json.dump(ri, open(os.path.join(dst, target + ".json"), "w"), indent=1)
print("installed raw", target, "into", dst, "(no wheel or steering files: the generated wheels are part of the body)")
