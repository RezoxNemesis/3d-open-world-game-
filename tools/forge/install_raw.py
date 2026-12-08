# The raw-output experiment: put Forge's generated model into the game exactly as it came out of the generator,
# with no Forge processing on the mesh (no hollowing, no door cuts, no decimation, no colour change).
# Only what the game needs to place it is added: one wrapper node that turns, scales and grounds it to the same size
# and direction as the processed build, and the processed build's wheel/size numbers so it can sit on the road.
#   python install_raw.py <forge job dir> <game name>          e.g.  .../assets/..._sedan3  sedan3raw
# place() is also used by the clean-shell build (the generator's surface, placed, is its starting point).
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import adjust as A


def occ(X, lo, hi, n=48):
    """Three silhouettes (side, top, front) of a point cloud on a fixed grid."""
    g = np.clip(((X - lo) / (hi - lo) * (n - 1)).astype(int), 0, n - 1)
    out = []
    for a, b in ((2, 1), (0, 2), (0, 1)):
        m = np.zeros((n, n), bool); m[g[:, a], g[:, b]] = True; out.append(m)
    return out


def fit(P, Q):
    """Heading, scale and ground for raw points P onto reference points Q (glTF frame: x right, y up, z front).
    glTF is y-up and the generator follows it, so up stays up; only the four headings are tried
    (a silhouette alone can't tell a car from the same car upside down)."""
    qlo, qhi = Q.min(0), Q.max(0); qc = (qlo + qhi) / 2; qsize = qhi - qlo
    Qo = occ(Q, qlo, qhi)
    u = np.array([0.0, 1.0, 0.0]); f0 = np.array([0.0, 0.0, 1.0])
    best = None
    for k in range(4):
        ang = k * np.pi / 2
        fwd = f0 * np.cos(ang) + np.cross(u, f0) * np.sin(ang)
        R = np.stack([np.cross(u, fwd), u, fwd])                   # rows: new x, y, z
        X = P @ R.T
        lo, hi = X.min(0), X.max(0)
        s = qsize[2] / max(hi[2] - lo[2], 1e-6)                    # same length as the reference
        X = (X - (lo + hi) / 2) * s
        X[:, 1] -= X[:, 1].min()                                   # tyres on the ground (y = 0)
        X[:, [0, 2]] += qc[[0, 2]]
        iou = np.mean([(a & b).sum() / max((a | b).sum(), 1) for a, b in zip(occ(X, qlo, qhi), Qo)])
        if best is None or iou > best[0]:
            M = np.eye(4); M[:3, :3] = R * s
            Y = P @ M[:3, :3].T; lo2, hi2 = Y.min(0), Y.max(0)
            M[:3, 3] = [qc[0] - (lo2[0] + hi2[0]) / 2, -lo2[1], qc[2] - (lo2[2] + hi2[2]) / 2]
            best = (float(iou), M)
    return best


def place(job, ref_body):
    """The generator's model.glb wrapped in one node that places it onto ref_body. Returns (Glb, match)."""
    raw = A.Glb(os.path.join(job, "model.glb"))
    iou, M = fit(A.world_points(raw, 200000), A.world_points(A.Glb(ref_body), 200000))
    A.wrap(raw, M, "ForgeRawPlace")
    return raw, iou


if __name__ == "__main__":
    job, target = sys.argv[1], sys.argv[2]
    rep = json.load(open(os.path.join(job, "object_report.json"))); name = rep["name"]
    gdir = os.path.join(job, "game")
    ref = os.path.join(job, "game_before_insideout", name + "_body.glb")
    if not os.path.isfile(ref):
        ref = os.path.join(gdir, name + "_body.glb")
    info = json.load(open(os.path.join(gdir, name + ".json")))
    raw, iou = place(job, ref)
    print("raw model placed: silhouette match with the processed build %.3f" % iou)
    dst = os.path.join(os.path.expanduser("~/Games/LumenNYC"), "game_data", "vehicles" if rep["category"] == "car" else "props")
    raw.save(os.path.join(dst, target + "_body.glb"))
    ri = {k: v for k, v in info.items() if k not in ("parts", "steer", "cabin", "skeleton", "lights")}
    ri["name"] = target; ri["raw"] = True
    json.dump(ri, open(os.path.join(dst, target + ".json"), "w"), indent=1)
    for old in ("_lod.glb", "_wheel.glb", "_steer.glb"):
        pth = os.path.join(dst, target + old)
        if os.path.isfile(pth): os.remove(pth)
    print("installed raw", target, "into", dst, "(no wheel or steering files: the generated wheels are part of the body)")
