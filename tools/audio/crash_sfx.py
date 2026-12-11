"""Car-crash impact sound for traffic wrecks: a low body thump, crumpling sheet metal (filtered noise bursts),
ringing panel modes and falling glass.  python3 crash_sfx.py OUT.wav"""
import sys, wave
import numpy as np

SR = 48000
rng = np.random.default_rng(7)
T = 1.8
t = np.arange(int(SR * T)) / SR
out = np.zeros_like(t)
# thump: 55 Hz with a fast pitch drop
f = 70 * np.exp(-t * 6) + 40
out += 0.9 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
# crumple: a few noise bursts, low-passed by a moving average
for k, (t0, a) in enumerate(((0.0, 1.0), (0.05, 0.7), (0.11, 0.5), (0.2, 0.35))):
    n = rng.normal(0, 1, len(t))
    n = np.convolve(n, np.ones(6) / 6, "same")
    env = np.where(t >= t0, np.exp(-(t - t0) * 14), 0)
    out += 0.6 * a * n * env
# metal panel modes
for fr, dec, a in ((420, 5, 0.25), (737, 6, 0.18), (1180, 8, 0.12), (1910, 10, 0.08), (2650, 12, 0.06)):
    out += a * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) * np.exp(-t * dec) * (t > 0.01)
# glass: short bright ticks scattered over 0.1-1.3 s
for i in range(70):
    t0 = 0.08 + rng.gamma(2.0, 0.18)
    if t0 > T - 0.05:
        continue
    i0 = int(t0 * SR)
    L = int(0.03 * SR)
    fr = rng.uniform(3500, 9000)
    tt = np.arange(L) / SR
    out[i0:i0 + L] += rng.uniform(0.03, 0.12) * np.exp(-0.9 * i / 70) * np.sin(2 * np.pi * fr * tt) * np.exp(-tt * 180)
out = out / np.max(np.abs(out)) * 0.9
w = wave.open(sys.argv[1], "wb")
w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((out * 32767).astype(np.int16).tobytes())
w.close()
