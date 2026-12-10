"""python3 glass_break.py <out.wav>  - a window pane shattering, synthesized (48 kHz mono, 1.6 s):
an impact crack (broadband burst with a fast decay), the sheet splitting (filtered noise sweep) and 40 falling shards
(short bright resonant pings at random times/pitches, each a decaying sum of 3 inharmonic partials)."""
import sys
import wave
import numpy as np

SR = 48000
D = 1.6
rng = np.random.default_rng(11)
t = np.arange(int(SR * D)) / SR
out = np.zeros_like(t)
# impact crack
n = rng.standard_normal(t.size)
out += n * np.exp(-t / 0.012) * 0.9
# splitting: high-passed noise, decays over ~0.25 s
hp = np.diff(rng.standard_normal(t.size + 1))
out += hp * np.exp(-t / 0.09) * 0.45
# falling shards
for k in range(40):
    t0 = 0.02 + rng.gamma(1.6, 0.12)
    if t0 > D - 0.1:
        continue
    f0 = rng.uniform(2500, 7500)
    a = rng.uniform(0.08, 0.3) * np.exp(-t0 / 0.6)
    tt = t - t0
    m = tt > 0
    s = np.zeros_like(t)
    for ratio, amp in ((1.0, 1.0), (2.76, 0.5), (5.4, 0.25)):
        s[m] += amp * np.sin(2 * np.pi * f0 * ratio * tt[m] + rng.uniform(0, 6))
    s[m] *= np.exp(-tt[m] / rng.uniform(0.02, 0.07))
    out += a * s
# a little room tail
k = np.exp(-np.arange(int(0.08 * SR)) / (0.02 * SR)) * rng.standard_normal(int(0.08 * SR)) * 0.02
out = out + np.convolve(out, k)[: out.size]
out *= np.clip(1.0 - (t - (D - 0.2)) / 0.2, 0, 1)
out = out / np.abs(out).max() * 0.85
pcm = (out * 32767).astype(np.int16)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("ok", sys.argv[1], round(D, 2), "s")
