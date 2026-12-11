"""python3 fx_fire.py <repo_root>
Fire FX sources for BP_Fire (tools/ue/fire_ue.py):
  assets/textures/T_FX_FireNoise.png   512 px tileable turbulence (R), panned upward in the flame material
  assets/textures/T_FX_FlameMask.png   256 x 512 flame silhouette: a soft teardrop, hot core, ragged top (R)
  assets/textures/T_FX_SmokeMask.png   256 px soft round puff with a turbulent edge (R)
  assets/audio/S_Fire_Loop.wav         6 s seamless loop, 48 kHz mono: a low roar + random crackles and pops"""
import os
import sys
import wave
import numpy as np
from PIL import Image

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
TEX = os.path.join(ROOT, "assets", "textures")
AUD = os.path.join(ROOT, "assets", "audio")
os.makedirs(TEX, exist_ok=True)
os.makedirs(AUD, exist_ok=True)
rng = np.random.default_rng(11)


def pnoise(n, scale, aniso=(1.0, 1.0)):
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    f = np.sqrt((fx * aniso[0]) ** 2 + (fy * aniso[1]) ** 2) * scale
    amp = 1.0 / (1.0 + f ** 2.2)
    amp[0, 0] = 0
    z = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * amp))
    return (z - z.min()) / (z.max() - z.min())


def save(name, a):
    Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "L").save(os.path.join(TEX, name + ".png"))
    print(name, a.shape, round(float(a.mean()), 3))


# turbulence: stretched vertically (flame tongues), several octaves
n = pnoise(512, 90, (0.4, 1.0)) * 0.55 + pnoise(512, 35, (0.5, 1.0)) * 0.3 + pnoise(512, 12) * 0.15
n = np.clip((n - n.min()) / (n.max() - n.min()) * 1.3 - 0.15, 0, 1)
save("T_FX_FireNoise", n)

# flame silhouette: v = 0 at the base (bottom row), width narrows with height, ragged top
H, W = 512, 256
v = (H - 1 - np.arange(H))[:, None] / (H - 1.0)          # 0 bottom .. 1 top
u = (np.arange(W)[None, :] - (W - 1) / 2.0) / (W / 2.0)   # -1 .. 1
half = 0.95 * (1 - v) ** 0.45 * np.clip(v * 8.0, 0, 1) ** 0.3 + 0.03     # a fuller body, still tapering to tongues
edge = np.clip(1.0 - np.abs(u) / half, 0, 1)
body = edge ** 0.8 * np.clip(1.2 - v * 1.1, 0, 1)
rag = pnoise(512, 60, (1.0, 0.6))[:H, :W]
mask = np.clip(body * (0.75 + 0.5 * rag) - 0.05 * v, 0, 1)
save("T_FX_FlameMask", mask)

# smoke puff
S = 256
yy, xx = np.mgrid[0:S, 0:S]
r = np.sqrt((xx - S / 2) ** 2 + (yy - S / 2) ** 2) / (S / 2)
puff = np.clip(1 - r, 0, 1) ** 1.6
puff = np.clip(puff * (0.6 + 0.8 * pnoise(256, 40)) , 0, 1)
save("T_FX_SmokeMask", puff)

# sound: 6 s loop. Roar = noise low-passed (moving average) with a slow wobble; crackles = short decaying clicks
SR, T = 48000, 6.0
N = int(SR * T)
w = rng.standard_normal(N)
k = 180
roar = np.convolve(np.concatenate([w[-k:], w]), np.ones(k) / k, mode="valid")[:N]
roar /= np.abs(roar).max()
t = np.arange(N) / SR
roar *= 0.55 + 0.25 * np.sin(2 * np.pi * t / T * 3) + 0.15 * np.sin(2 * np.pi * t / T * 7 + 1.0)
crack = np.zeros(N)
for _ in range(110):
    p = int(rng.integers(0, N))
    L = int(rng.integers(60, 900))
    amp = rng.uniform(0.2, 1.0) ** 2
    env = np.exp(-np.arange(L) / (L / 5.0))
    burst = rng.standard_normal(L) * env * amp
    idx = (p + np.arange(L)) % N                           # wraps: seamless loop
    crack[idx] += burst
hiss = rng.standard_normal(N) * 0.04
x = roar * 0.6 + crack * 0.55 + hiss
x = x / np.abs(x).max() * 0.8
pcm = (x * 32767).astype(np.int16)
with wave.open(os.path.join(AUD, "S_Fire_Loop.wav"), "wb") as f:
    f.setnchannels(1)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes(pcm.tobytes())
print("S_Fire_Loop.wav", N / SR, "s")
