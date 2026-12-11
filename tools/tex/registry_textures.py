"""python3 registry_textures.py <out_dir>
Textures for the Old Fort land registry (Paper Trail):
  T_OF_Basalt    Bombay-colonial ashlar: dark grey-brown basalt blocks (courses 45 cm, blocks 60-110 cm) with pale lime
                 mortar, monsoon-black streaks under each course, lichen. Tileable. Covers 2 x 2 m.
  T_OF_Files     the front of a records shelf: red cloth bundles (bastas) and buff cardboard files stacked flat, labels.
                 Covers one 1 m wide x 0.4 m high shelf bay.
  T_OF_Sign      the board over the gate: "जिल्हाधिकारी कार्यालय - भूमि अभिलेख" / "COLLECTORATE - LAND RECORDS OFFICE
                 - FORT DIVISION". 2048 x 384.
  T_OF_Clock     the clock face of the pediment (Roman numerals, hands at ten past ten)."""
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
N = 1024
rng = np.random.default_rng(31)
fy = np.fft.fftfreq(N)[:, None]
fx = np.fft.fftfreq(N)[None, :]
NOTO = "/usr/share/fonts/truetype/noto/"
DJ = "/usr/share/fonts/truetype/dejavu/"


def noise(scale, aniso=(1.0, 1.0)):
    f = np.sqrt((fx * aniso[0]) ** 2 + (fy * aniso[1]) ** 2) * scale
    amp = 1.0 / (1.0 + f ** 2)
    amp[0, 0] = 0
    n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * amp))
    return (n - n.min()) / (n.max() - n.min())


def save(name, rgb):
    a = np.clip(rgb * 255, 0, 255).astype(np.uint8)
    Image.fromarray(a, "RGB").save(os.path.join(OUT, name + ".png"))
    print(name, a.shape, a.mean(axis=(0, 1)).round(1))


def basalt():
    px = N / 2.0                                   # px per metre (2 m tile)
    course = int(0.45 * px)                        # 230 px; 1024 / 230 is not whole -> use 4 courses of 256 px (0.5 m)
    course = N // 4
    y = np.arange(N)[:, None].repeat(N, 1)
    x = np.arange(N)[None, :].repeat(N, 0)
    row = y // course
    # block joints per row (periodic in x): random lengths 0.6-1.1 m that sum to the tile
    blockid = np.zeros((N, N), int)
    joint = np.zeros((N, N), bool)
    tone = np.zeros((N, N))
    noise_j = noise(4)
    for r in range(4):
        cuts, s = [], int(rng.integers(0, 200))
        while True:
            cuts.append(s % N)
            s += int(rng.integers(int(0.6 * px), int(1.1 * px)))
            if s - cuts[0] > N - int(0.5 * px):
                break
        cuts = sorted(cuts)
        m = row == r
        xs = x[m]
        idx = np.searchsorted(cuts, xs, side="right") % len(cuts)
        blockid[m] = idx + r * 20
        for c in cuts:
            d = np.minimum(np.abs(x - c), N - np.abs(x - c))
            joint |= m & (d < 2.5 + 3.0 * noise_j)
        for k in range(len(cuts)):
            tone[m & (blockid == k + r * 20)] = rng.uniform(-0.09, 0.07)
    yin = y % course
    joint |= (yin < 3) | (yin > course - 3)
    n1, n2, n3 = noise(3), noise(14), noise(60)
    pits = noise(1.5) > 0.82
    chis = noise(2.2)                              # tool-dressed face: fine bumpy relief
    base = 0.19 + 0.10 * n2 + 0.06 * n3 + tone + 0.08 * (chis - 0.5)
    base = base - 0.05 * pits
    # rough chisel edge: blocks darker toward their joints
    edge = np.clip(1.0 - np.minimum(yin, course - yin) / 14.0, 0, 1)
    base -= 0.07 * edge
    streak = noise(20, (3.0, 0.15))                # vertical rain streaks below each course
    wet = np.clip((streak - 0.55) * 2.5, 0, 1) * np.clip(1 - yin / course, 0, 1)
    base -= 0.07 * wet
    lich = np.clip((noise(25) - 0.7) * 4, 0, 1) * (n1 > 0.4)
    rgb = np.stack([base * 1.06, base * 1.0, base * 0.93], -1)
    rgb += lich[..., None] * np.array([0.03, 0.06, 0.02])
    mortar = np.stack([0.42 + 0.10 * n1, 0.40 + 0.10 * n1, 0.36 + 0.09 * n1], -1) - 0.18 * wet[..., None]
    rgb = np.where(joint[..., None], mortar, rgb)
    save("T_OF_Basalt", rgb)


def files():
    W, H = 1024, 410
    im = Image.new("RGB", (W, H), (40, 28, 18))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 15)
    x = 6
    while x < W - 60:
        kind = rng.random()
        if kind < 0.45:                            # red cloth bundle, tied with string, a paper label
            w = int(rng.integers(90, 160)); h = int(rng.integers(260, 380))
            c = tuple(int(v) for v in (rng.integers(120, 165), rng.integers(18, 35), rng.integers(15, 28)))
            y0 = H - h
            d.rounded_rectangle((x, y0, x + w, H - 2), 14, fill=c, outline=(c[0] // 2, c[1] // 2, c[2] // 2), width=3)
            for k in range(4):                     # folds
                yy = y0 + int(h * (k + 1) / 5)
                d.line((x + 6, yy, x + w - 6, yy + int(rng.integers(-6, 6))), fill=(c[0] - 30, c[1], c[2]), width=2)
            d.line((x + w // 2, y0, x + w // 2, H), fill=(220, 205, 170), width=3)
            d.line((x, y0 + h // 2, x + w, y0 + h // 2), fill=(220, 205, 170), width=3)
            lx, ly = x + 12, y0 + 16
            d.rectangle((lx, ly, lx + w - 24, ly + 34), fill=(222, 210, 178))
            d.text((lx + 5, ly + 8), "S.No. %d/%d" % (rng.integers(10, 999), rng.integers(1, 99)), font=f, fill=(40, 30, 30))
            x += w + int(rng.integers(1, 4))
        else:                                      # stack of buff files lying flat
            w = int(rng.integers(140, 230))
            y = H - 2
            while y > 60:
                t = int(rng.integers(9, 22))
                g = int(rng.integers(150, 205))
                d.rectangle((x + int(rng.integers(0, 10)), y - t, x + w - int(rng.integers(0, 10)), y),
                            fill=(g, int(g * 0.82), int(g * 0.55)), outline=(g - 70, int(g * 0.6), int(g * 0.4)))
                y -= t + 1
                if y < 90 + rng.integers(0, 60):
                    break
            x += w + int(rng.integers(1, 4))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(im).astype(float) / 255.0
    dust = noise(40)[:H, :W, None]
    a = a * (0.82 + 0.25 * dust) + 0.04
    save("T_OF_Files", a)


def sign():
    W, H = 2048, 384
    im = Image.new("RGB", (W, H), (22, 38, 70))
    d = ImageDraw.Draw(im)
    d.rectangle((10, 10, W - 11, H - 11), outline=(210, 175, 90), width=8)
    mr = ImageFont.truetype(NOTO + "NotoSerifDevanagari-Bold.ttf", 120)
    en = ImageFont.truetype(DJ + "DejaVuSerif-Bold.ttf", 54)
    d.text((W // 2, 120), "जिल्हाधिकारी कार्यालय - भूमि अभिलेख", font=mr, fill=(236, 214, 150), anchor="mm")
    d.text((W // 2, 290), "COLLECTORATE - LAND RECORDS OFFICE - FORT DIVISION", font=en, fill=(236, 214, 150), anchor="mm")
    a = np.asarray(im).astype(float) / 255.0
    from numpy.random import default_rng
    r = default_rng(4)
    a *= 0.85 + 0.15 * r.random((H, 1, 1)) ** 0.2
    save("T_OF_Sign", a)


def clock():
    S = 512
    im = Image.new("RGB", (S, S), (40, 36, 30))
    d = ImageDraw.Draw(im)
    c = S // 2
    d.ellipse((8, 8, S - 8, S - 8), fill=(232, 224, 200), outline=(30, 28, 25), width=14)
    f = ImageFont.truetype(DJ + "DejaVuSerif-Bold.ttf", 44)
    for k, s in enumerate(["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]):
        a = math.radians(k * 30)
        d.text((c + 190 * math.sin(a), c - 190 * math.cos(a)), s, font=f, fill=(25, 22, 20), anchor="mm")
    for a, L, w in ((math.radians(305), 120, 14), (math.radians(60), 175, 9)):
        d.line((c, c, c + L * math.sin(a), c - L * math.cos(a)), fill=(20, 18, 16), width=w)
    d.ellipse((c - 14, c - 14, c + 14, c + 14), fill=(20, 18, 16))
    save("T_OF_Clock", np.asarray(im).astype(float) / 255.0)


basalt()
files()
sign()
clock()
