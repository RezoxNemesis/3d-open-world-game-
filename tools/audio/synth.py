"""Procedural game audio for Lumen City (no downloads): engine loops, footsteps, city ambience, horns.
python3 synth.py OUTDIR  -> 48 kHz 16-bit WAVs."""
import sys, os, numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt
from scipy.io import wavfile

SR = 48000
rng = np.random.default_rng(7)


def lp(x, f, o=4):
    return sosfiltfilt(butter(o, f, 'low', fs=SR, output='sos'), x)


def hp(x, f, o=2):
    return sosfiltfilt(butter(o, f, 'high', fs=SR, output='sos'), x)


def bp(x, a, b, o=2):
    return sosfiltfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)


def norm(x, peak=0.89):
    return x / (np.abs(x).max() + 1e-9) * peak


def loopify(x, fade=0.25):
    """Crossfade the tail into the head so the clip loops without a click."""
    n = int(fade * SR)
    w = np.linspace(0, 1, n)
    y = x[:-n].copy()
    y[:n] = y[:n] * w + x[-n:] * (1 - w)
    return y


def save(d, name, x, stereo=False):
    x = np.clip(x, -1, 1)
    if stereo and x.ndim == 1:
        x = np.stack([x, x], 1)
    wavfile.write(os.path.join(d, name + '.wav'), SR, (x * 32767).astype(np.int16))


def engine(rpm, dur, cyl=6, rough=0.35, bright=1.0):
    """A four-stroke engine at a fixed rpm: firing pulses with per-cylinder jitter, exhaust resonance, intake noise.
    Loops are made at fixed rpm; the game raises pitch with speed."""
    t = np.arange(int(dur * SR)) / SR
    fire = rpm / 60 * cyl / 2            # firing frequency (Hz)
    n = len(t)
    x = np.zeros(n)
    per = SR / fire
    k = 0
    pos = 0.0
    pulse_len = int(per * 1.6)
    env = np.exp(-np.arange(pulse_len) / (per * 0.28))
    while pos < n - pulse_len:
        a = 1.0 + rough * (rng.random() - 0.5) + 0.25 * np.sin(2 * np.pi * (k % cyl) / cyl)
        i = int(pos)
        x[i:i + pulse_len] += a * env * np.sin(2 * np.pi * fire * 0.5 * np.arange(pulse_len) / SR * (1 + 0.02 * rng.random()))
        pos += per * (1 + 0.012 * (rng.random() - 0.5))
        k += 1
    # exhaust body: low resonance + harmonics
    body = lp(x, 900 * bright) + 0.5 * bp(x, 120, 400)
    intake = bp(rng.standard_normal(n), 600, 3000) * 0.05 * bright
    sub = 0.35 * np.sin(2 * np.pi * fire / 2 * t)
    y = body + intake + sub * (0.6 + 0.4 * np.sin(2 * np.pi * 3.1 * t))
    return norm(loopify(y))


def footstep(kind, seed):
    r = np.random.default_rng(seed)
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    heel = np.exp(-t / 0.012) * r.standard_normal(n)
    thump = np.exp(-t / 0.03) * np.sin(2 * np.pi * (70 + 20 * r.random()) * t)
    toe_d = int((0.06 + 0.03 * r.random()) * SR)
    toe = np.zeros(n)
    toe[toe_d:] = np.exp(-t[:n - toe_d] / 0.02) * r.standard_normal(n - toe_d) * 0.55
    if kind == 'concrete':
        x = bp(heel, 300, 5000) + 0.8 * thump + bp(toe, 800, 6000)
        x += 0.15 * hp(np.exp(-t / 0.05) * r.standard_normal(n), 4000)   # grit scrape
    else:                                                               # dirt / grass verge
        x = lp(heel, 1800) + 0.5 * thump + lp(toe, 2500) * 0.7
    return norm(x, 0.8 * (0.85 + 0.15 * r.random()))


def horn(f1, f2, dur, wobble=0.0):
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.05)
    s = 0
    for f in (f1, f2):
        ph = 2 * np.pi * f * t + wobble * np.sin(2 * np.pi * 6 * t)
        for h in range(1, 9):
            s = s + np.sign(np.sin(h * ph)) * (0.6 / h)
    return norm(lp(s * env, 3500), 0.7)


def ambience(dur=60.0):
    """Stereo Indian coastal city bed: distant traffic rumble, a sea wash, crows and mynas, far horns, a temple bell."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for c in range(2):
        rum = lp(rng.standard_normal(n), 220) * (0.7 + 0.3 * lp(rng.standard_normal(n), 0.3) * 30)
        hiss = bp(rng.standard_normal(n), 800, 2500) * 0.08
        sea = lp(rng.standard_normal(n), 600) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 7.3 + c)) * 0.35
        out[:, c] = rum + hiss + sea
    out = out / np.abs(out).max() * 0.35
    # far horns (the soundtrack of an Indian street), panned, quiet, filtered by distance
    for _ in range(int(dur / 2.2)):
        h = horn(rng.uniform(380, 520), rng.uniform(470, 640), rng.uniform(0.15, 0.6), rng.uniform(0, 2))
        h = lp(h, rng.uniform(1200, 2500)) * rng.uniform(0.04, 0.12)
        i = int(rng.uniform(0, dur - 1) * SR)
        p = rng.uniform(0.15, 0.85)
        out[i:i + len(h), 0] += h * (1 - p)
        out[i:i + len(h), 1] += h * p
    # crows
    for _ in range(int(dur / 5)):
        i = int(rng.uniform(0, dur - 1.5) * SR)
        for j in range(rng.integers(1, 4)):
            m = int(0.28 * SR)
            tt = np.arange(m) / SR
            f = 520 + 120 * np.sin(np.pi * tt / 0.28)
            caw = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.sin(np.pi * tt / 0.28) ** 2
            caw = bp(caw + 0.6 * rng.standard_normal(m) * np.sin(np.pi * tt / 0.28) ** 2, 500, 2600) * 0.09
            k = i + int(j * 0.42 * SR)
            p = rng.uniform(0, 1)
            out[k:k + m, 0] += caw * (1 - p)
            out[k:k + m, 1] += caw * p
    # myna / bulbul whistles
    for _ in range(int(dur / 3)):
        i = int(rng.uniform(0, dur - 1) * SR)
        m = int(rng.uniform(0.08, 0.2) * SR)
        tt = np.arange(m) / SR
        f0 = rng.uniform(1800, 3200)
        f = f0 * (1 + rng.uniform(-0.3, 0.3) * tt / tt[-1])
        w = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1]) * 0.035
        p = rng.uniform(0, 1)
        out[i:i + m, 0] += w * (1 - p)
        out[i:i + m, 1] += w * p
    # one far temple bell
    m = int(4 * SR)
    tt = np.arange(m) / SR
    bell = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt / d) for f, a, d in ((523, 1, 2.5), (1046, .5, 1.6), (1371, .4, 1.1), (2093, .2, .7)))
    i = int(dur * 0.55 * SR)
    out[i:i + m] += (lp(bell, 3000) * 0.05)[:, None]
    for c in range(2):
        out[:, c] = loopify(np.pad(out[:, c], (0, 0)))[:n] if False else out[:, c]
    n2 = int(0.5 * SR)
    w = np.linspace(0, 1, n2)[:, None]
    y = out[:-n2].copy()
    y[:n2] = y[:n2] * w + out[-n2:] * (1 - w)
    return y / np.abs(y).max() * 0.8


def night_ambience(dur=45.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for c in range(2):
        out[:, c] = lp(rng.standard_normal(n), 180) * 0.5 + lp(rng.standard_normal(n), 600) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 8 + c)) * 0.3
    out = out / np.abs(out).max() * 0.3
    # crickets: pulsed 4.5 kHz trills
    for _ in range(6):
        f = rng.uniform(4200, 5200)
        rate = rng.uniform(14, 22)
        gate = (np.sin(2 * np.pi * rate * t + rng.uniform(0, 6)) > 0.3) * (np.sin(2 * np.pi * t / rng.uniform(2, 5)) > -0.2)
        cr = np.sin(2 * np.pi * f * t) * gate * rng.uniform(0.01, 0.025)
        p = rng.uniform(0, 1)
        out[:, 0] += cr * (1 - p)
        out[:, 1] += cr * p
    n2 = int(0.5 * SR)
    w = np.linspace(0, 1, n2)[:, None]
    y = out[:-n2].copy()
    y[:n2] = y[:n2] * w + out[-n2:] * (1 - w)
    return y / np.abs(y).max() * 0.7


def main(d):
    os.makedirs(d, exist_ok=True)
    save(d, 'S_Engine_GT_Idle', engine(850, 6, cyl=6, rough=0.25))
    save(d, 'S_Engine_GT_Low', engine(2200, 6, cyl=6, rough=0.2, bright=1.3))
    save(d, 'S_Engine_Traffic', engine(1500, 5, cyl=4, rough=0.45, bright=0.8))
    save(d, 'S_Engine_Bike', engine(1800, 5, cyl=1, rough=0.6, bright=1.6))
    for i in range(6):
        save(d, 'S_Step_Concrete_%d' % i, footstep('concrete', 100 + i))
    save(d, 'S_Horn_Car', horn(415, 523, 0.55))
    save(d, 'S_Horn_Rickshaw', horn(620, 740, 0.35, 1.5))
    save(d, 'S_Amb_City_Day', ambience(), stereo=True)
    save(d, 'S_Amb_City_Night', night_ambience(), stereo=True)
    # door clunk
    n = int(0.4 * SR); t = np.arange(n) / SR
    clunk = lp(rng.standard_normal(n) * np.exp(-t / 0.02), 1500) + 0.8 * np.sin(2 * np.pi * 95 * t) * np.exp(-t / 0.06)
    save(d, 'S_Car_Door', norm(clunk, 0.8))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'out')
