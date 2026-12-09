"""Turn OREZ Forge Guided Mode's traced side outline (side_profile.json, model metres) into body keys
for taxi_build.py (profile_fit.json).   python3 taxi_profile_fit.py side_profile.json profile_fit.json [blend 0..1]
The cabin glass/roof comes from ROOF, hood and trunk tops from TOP, the underside from BOT.  The roof
sign and mirrors are removed from the outline first (bumps much higher than their surroundings)."""
import json, sys
import numpy as np

src, dst = sys.argv[1], sys.argv[2]
blend = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
P = np.array(json.load(open(src))["profile"])          # x, top z, bottom z
x, top, bot = P[:, 0], P[:, 1], P[:, 2]
# bin to 5 cm along the car
bins = np.arange(np.floor(x.min() * 20) / 20, x.max() + 0.05, 0.05)
idx = np.digitize(x, bins)
X, T, B = [], [], []
for i in np.unique(idx):
    sel = idx == i
    X.append(float(x[sel].mean())); T.append(float(np.median(top[sel]))); B.append(float(np.median(bot[sel])))
X, T, B = np.array(X), np.array(T), np.array(B)
# remove the roof sign / mirrors: a top more than 4 cm above the 0.9 m-wide running lower envelope
Tc = T.copy()
for i in range(len(X)):
    w = np.abs(X - X[i]) < 0.45
    env = np.percentile(T[w], 35)
    if T[i] > env + 0.04:
        Tc[i] = env
# smooth
k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
Ts = np.convolve(np.pad(Tc, 2, mode="edge"), k, mode="valid")
Bs = np.convolve(np.pad(B, 2, mode="edge"), k, mode="valid")
# squared-off ends: the picture's outline rounds the bumper corners away, but the body itself keeps a
# vertical front and rear face (lamps and grille sit there); hold the top height to the last 4 cm
for end, sgn in ((X.max(), 1), (X.min(), -1)):
    ref_x = end - sgn * (0.40 if sgn > 0 else 0.18)          # the front stays at hood height (tall boxy nose)
    h = float(np.interp(ref_x, X, Ts))
    for i in range(len(X)):
        if sgn * (X[i] - ref_x) > 0:
            fall = max(0.0, 1 - sgn * (end - X[i]) / 0.04)      # only the last 4 cm round over
            Ts[i] = max(Ts[i], h - 0.03 - 0.10 * fall)
old = json.load(open(dst)) if blend < 1.0 else None
# windshield base / rear-glass base, found where the steep glass slope meets the flatter hood / deck
d = np.gradient(Ts, X)
WS, RG = 0.95, -1.64
for i in range(len(X)):
    if 0.75 < X[i] < 1.25 and d[i] > -0.35 and i > 0 and d[i - 1] <= -0.35:
        WS = float(X[i]); break
for i in range(len(X) - 1, -1, -1):
    if -2.15 < X[i] < -1.45 and d[i] < 0.35 and i + 1 < len(X) and d[i + 1] >= 0.35:
        RG = float(X[i]); break
WX = 1.423
TOP, ROOF, BOT = [], [], []
for xi, t, b in zip(X, Ts, Bs):
    if xi > WS - 0.02 or xi < RG + 0.02:
        TOP.append([round(xi, 3), round(t - 0.01, 4)])
    if RG - 0.05 <= xi <= WS + 0.05:
        ROOF.append([round(xi, 3), round(t - 0.016, 4)])
    if min(abs(xi - WX), abs(xi + WX)) > 0.50:           # under the wheels the outline is the tyre
        BOT.append([round(xi, 3), round(max(b, 0.16), 4)])
# the cabin (doors, glass, cut-out) is built for these ends; a longer traced glass would open a gap
# between the rear door and the C-pillar, so the traced values only nudge them a little
WS = min(max(WS, 0.93), 0.98)
RG = min(max(RG, -1.66), -1.60)
out = {"WS": round(WS, 3), "RG": round(RG, 3), "xmin": round(float(X.min()), 3), "xmax": round(float(X.max()), 3), "TOP": TOP, "ROOF": ROOF, "BOT": BOT}
if old:
    def mix(a, b):
        bd = dict((k, v) for k, v in b)
        return [[k, round(v * blend + bd.get(k, v) * (1 - blend), 4)] for k, v in a]
    for key in ("TOP", "ROOF", "BOT"):
        out[key] = mix(out[key], old.get(key, []))
json.dump(out, open(dst, "w"), indent=0)
print("PROFILE_OK", out["xmin"], out["xmax"], len(TOP), len(ROOF), len(BOT))
