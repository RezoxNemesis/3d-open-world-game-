"""python3 house_textures.py <out_dir>
Tileable 1024 px textures for the Koliwada houses (all periodic: noise is made in the Fourier domain).
  T_LH_Plaster   near-white plaster: soft mottling, damp stains, monsoon drip streaks, hairline cracks.
                 Tinted in the material (turquoise outside, cream inside). Covers 2 x 2 m.
  T_LH_Tile      red-oxide floor: 4 x 4 tiles of 30 cm with dark grout, per-tile colour + wear. Covers 1.2 x 1.2 m.
  T_LH_Wood      wood grain (neutral warm, tinted per use). Covers 1 x 1 m.
  T_LH_Concrete  cast concrete: grey mottling, pits, formwork lines. Covers 2 x 2 m.
  T_LH_Paint     painted metal: chips showing dark metal, scratches (tinted). Covers 1 x 1 m."""
import os
import sys
import numpy as np
from PIL import Image

N = 1024
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
fy = np.fft.fftfreq(N)[:, None]
fx = np.fft.fftfreq(N)[None, :]


def noise(scale, aniso=(1.0, 1.0), power=2.0):
    """periodic band-limited noise, normalised to 0..1; scale = feature size in px"""
    f = np.sqrt((fx * aniso[0]) ** 2 + (fy * aniso[1]) ** 2) * scale
    amp = 1.0 / (1.0 + f ** power)
    amp[0, 0] = 0
    n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * amp))
    return (n - n.min()) / (n.max() - n.min())


def fbm(scales, weights):
    return sum(w * noise(s) for s, w in zip(scales, weights)) / sum(weights)


def save(name, rgb):
    a = np.clip(rgb * 255, 0, 255).astype(np.uint8)
    Image.fromarray(a, "RGB").save(os.path.join(OUT, name + ".png"))
    print(name, a.mean(axis=(0, 1)).round(1))


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- plaster
mott = fbm([300, 80, 20, 4], [1, 0.6, 0.35, 0.25])
stain = sstep(0.5, 0.9, noise(260))                       # soft damp patches
col = noise(5, aniso=(1.0, 0.015))                          # long vertical streak columns
drip = sstep(0.45, 0.75, col) * sstep(0.3, 0.8, noise(300))
crack = 1 - sstep(0.0, 0.0025, np.abs(noise(60) - 0.5)) * sstep(0.7, 0.8, noise(400))
v = 0.92 - 0.06 * (mott - 0.5) - 0.045 * stain - 0.12 * drip
v = v * (0.93 + 0.07 * crack)
rgb = np.stack([v, v * 0.985, v * 0.955], -1)
rgb *= (1 - 0.05 * stain)[..., None] * np.array([1.0, 0.97, 0.88])   # damp is a little yellow-brown
save("T_LH_Plaster", rgb)

# ---- red-oxide tiles: 4 x 4 per texture
T = N // 4
yy, xx = np.mgrid[0:N, 0:N]
ti, tj = yy // T, xx // T
u, w = (xx % T) / T, (yy % T) / T
grout = 1 - sstep(0.012, 0.022, np.minimum(np.minimum(u, 1 - u), np.minimum(w, 1 - w)))
tv = rng.uniform(-1, 1, (4, 4))[ti, tj]
wear = fbm([120, 30, 6], [1, 0.5, 0.4])
base = np.stack([0.46 + 0.05 * tv, 0.17 + 0.02 * tv, 0.115 + 0.01 * tv], -1)
base *= (0.86 + 0.28 * wear)[..., None]
scuff = sstep(0.6, 0.85, noise(40)) * 0.18
base = base * (1 - scuff[..., None]) + scuff[..., None] * np.array([0.55, 0.32, 0.25])
g = np.array([0.20, 0.18, 0.16])
rgb = base * (1 - grout[..., None]) + g * grout[..., None]
save("T_LH_Tile", rgb)

# ---- wood grain (planks run along U)
yy, xx = np.mgrid[0:N, 0:N]
warp = noise(500) * 2.5 + noise(120, aniso=(0.3, 1.0)) * 0.6
grain = 0.5 + 0.5 * np.sin((yy / N * 28 + warp) * 2 * np.pi)
grain = grain ** 2.5
fib = noise(1.5, aniso=(0.02, 1.0))
pl = yy // (N // 5)
tone = rng.uniform(-0.08, 0.08, 6)[pl]
v = 0.62 + tone - 0.22 * grain + 0.08 * (fib - 0.5)
seam = 1 - sstep(0.0, 0.005, (yy % (N // 5)) / (N // 5))
v = v * (1 - 0.55 * seam)
knots = sstep(0.93, 0.97, noise(30)) * 0.25
v = v - knots
rgb = np.stack([v * 1.0, v * 0.76, v * 0.52], -1)
save("T_LH_Wood", rgb)

# ---- concrete
m = fbm([250, 60, 12, 3], [1, 0.7, 0.4, 0.4])
pits = sstep(0.8, 0.9, noise(3)) * 0.25
form = 1 - 0.07 * (1 - sstep(0.0, 0.004, np.abs((yy % (N // 2)) / (N // 2))))
v = (0.62 + 0.22 * (m - 0.5) - pits) * form
save("T_LH_Concrete", np.stack([v, v * 0.99, v * 0.965], -1))

# ---- painted metal with chips
chips = sstep(0.72, 0.76, fbm([60, 15], [1, 0.6]))
scr = sstep(0.93, 0.97, noise(2, aniso=(1.0, 0.05)))
paint = 0.9 + 0.08 * (noise(80) - 0.5)
v = paint * (1 - chips) + 0.18 * chips
v = v * (1 - 0.35 * scr)
save("T_LH_Paint", np.stack([v, v, v], -1))

# ---- Mangalore roof tiles: overlapping rows (V runs down the slope), 1 x 1 m, 4 rows x 4 tiles
yy, xx = np.mgrid[0:N, 0:N]
R = N // 4
ry, rx = (yy % R) / R, (xx % (N // 4)) / (N // 4)
ridge = 0.5 + 0.5 * np.cos((rx - 0.5) * 2 * np.pi)              # each tile has two rounded channels
ridge = 0.65 + 0.35 * np.abs(np.sin(rx * 2 * np.pi))
shade = 0.55 + 0.45 * sstep(0.0, 0.25, ry)                         # dark under the overlap of the row above
grime = sstep(0.55, 0.9, fbm([200, 50], [1, 0.5])) * 0.35
tv = rng.uniform(-0.06, 0.06, (5, 5))[(yy // R) % 5, (xx // (N // 4)) % 5]
v = ridge * shade
rgb = np.stack([0.62 + tv, 0.30 + tv * 0.5, 0.17 + tv * 0.3], -1) * v[..., None]
rgb = rgb * (1 - grime[..., None]) + grime[..., None] * np.array([0.14, 0.13, 0.11]) * v[..., None]
save("T_LH_RoofTile", rgb)

# ---- rolling shutter: horizontal ribs every 8 cm (texture covers 1 m), dust, rust at the bottom edge
rib = 0.75 + 0.25 * np.sin((yy / N) * 12.5 * 2 * np.pi) ** 2
dust = 0.9 + 0.1 * noise(120)
rust = sstep(0.75, 0.95, noise(30)) * sstep(0.6, 1.0, yy / N) * 0.5
v = rib * dust
rgb = np.stack([v, v, v * 1.02], -1) * 0.92
rgb = rgb * (1 - rust[..., None]) + rust[..., None] * np.array([0.45, 0.22, 0.1])
save("T_LH_Shutter", rgb)
