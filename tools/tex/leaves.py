"""Leaf-cluster atlases (2x2 clusters, RGBA) for the five street-tree species, plus a bark texture.
python3 leaves.py OUTDIR"""
import sys, os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

N = 1024
SPEC = {
    "LondonPlane": dict(col=(62, 98, 38), n=26, size=58, shape="palm"),
    "HoneyLocust": dict(col=(110, 140, 45), n=60, size=22, shape="pinnate"),
    "PinOak":      dict(col=(52, 88, 40), n=28, size=52, shape="lobed"),
    "Ginkgo":      dict(col=(98, 132, 50), n=30, size=40, shape="fan"),
    "CalleryPear": dict(col=(48, 92, 42), n=34, size=40, shape="oval"),
}
# Lumen City (Indian coastal city) street and park trees
SPEC_IN = {
    "Neem":     dict(col=(66, 104, 38), n=190, size=22, shape="serrate"),
    "Gulmohar": dict(col=(78, 120, 44), n=230, size=15, shape="pinnate", flowers=((206, 44, 26), 24)),
    "Ashoka":   dict(col=(38, 78, 30), n=46, size=62, shape="lance"),
    "Peepal":   dict(col=(60, 102, 42), n=40, size=46, shape="heart"),
    "RainTree": dict(col=(70, 108, 40), n=180, size=20, shape="oval"),
}


def leaf_poly(shape, s, rnd):
    pts = []
    if shape == "palm":            # 5-lobed plane-tree leaf
        for i in range(60):
            a = 2 * math.pi * i / 60
            r = s * (0.55 + 0.45 * abs(math.cos(2.5 * a)) ** 0.6)
            pts.append((r * math.cos(a), r * math.sin(a) * 0.95))
    elif shape == "lobed":         # deep oak lobes
        for i in range(70):
            a = 2 * math.pi * i / 70
            r = s * (0.35 + 0.65 * abs(math.sin(3.5 * a)) ** 0.5)
            pts.append((r * 0.6 * math.cos(a), r * math.sin(a)))
    elif shape == "fan":           # ginkgo fan with a notch
        pts.append((0, 0))
        for i in range(30):
            a = math.radians(-60 + 120 * i / 29)
            r = s * (1.0 - 0.25 * (abs(i - 14.5) < 1.5))
            pts.append((r * math.sin(a), -r * math.cos(a)))
    elif shape == "serrate":       # neem leaflet: narrow, toothed, curved
        for i in range(48):
            a = 2 * math.pi * i / 48
            r = 1.0 + 0.12 * (i % 2)
            pts.append((s * 0.28 * r * math.cos(a), s * r * math.sin(a) + s * 0.15 * math.cos(a) ** 2))
    elif shape == "lance":         # ashoka: long wavy drooping blade
        for i in range(60):
            a = 2 * math.pi * i / 60
            w = 0.16 * (1 + 0.15 * math.sin(9 * a))
            pts.append((s * w * math.cos(a), s * math.sin(a)))
    elif shape == "heart":         # peepal: heart with a long drip tip
        for i in range(70):
            t = 2 * math.pi * i / 70
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            if y > 12:
                y += (y - 12) * 2.2
            pts.append((x * s / 17, y * s / 17))
    else:                          # oval / pinnate leaflet
        for i in range(40):
            a = 2 * math.pi * i / 40
            pts.append((s * 0.42 * math.cos(a), s * math.sin(a)))
    return pts


def cluster(img, cx, cy, sp, rnd):
    d = ImageDraw.Draw(img)
    base = np.array(sp["col"])
    # twig
    for k in range(4):
        a = rnd.uniform(0, 2 * math.pi)
        d.line([(cx, cy), (cx + 150 * math.cos(a), cy + 150 * math.sin(a))], fill=(70, 55, 40, 255), width=3)
    for i in range(sp["n"]):
        r = rnd.uniform(0, 200)
        a = rnd.uniform(0, 2 * math.pi)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        rot = rnd.uniform(0, 2 * math.pi)
        s = sp["size"] * rnd.uniform(0.7, 1.2)
        poly = leaf_poly(sp["shape"], s, rnd)
        pp = [(x + px * math.cos(rot) - py * math.sin(rot), y + px * math.sin(rot) + py * math.cos(rot)) for px, py in poly]
        shade = rnd.uniform(0.75, 1.25)
        c = tuple(int(min(255, v * shade)) for v in base) + (255,)
        d.polygon(pp, fill=c)
        # midrib
        d.line([(x, y), (x + s * 0.9 * math.cos(rot + math.pi / 2), y + s * 0.9 * math.sin(rot + math.pi / 2))],
               fill=tuple(int(v * 0.8) for v in c[:3]) + (255,), width=1)
    fl = sp.get("flowers")
    if fl:                         # gulmohar blossom clumps: 5 round red petals
        for i in range(fl[1]):
            r = rnd.uniform(0, 190); a = rnd.uniform(0, 2 * math.pi)
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            for k in range(5):
                b = 2 * math.pi * k / 5 + rnd.uniform(-.2, .2)
                pr = rnd.uniform(5, 8)
                px, py = x + 7 * math.cos(b), y + 7 * math.sin(b)
                sh = rnd.uniform(0.8, 1.15)
                d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=tuple(int(min(255, v * sh)) for v in fl[0]) + (255,))
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(240, 200, 60, 255))


def atlas(name, sp, out):
    rnd = random.Random(hash(name) & 0xffff)
    img = Image.new("RGBA", (N, N), sp["col"] + (0,))
    for q in range(4):
        cx, cy = (q % 2) * N // 2 + N // 4, (q // 2) * N // 2 + N // 4
        sub = Image.new("RGBA", (N // 2, N // 2), sp["col"] + (0,))
        cluster(sub, N // 4, N // 4, sp, rnd)
        img.paste(sub, ((q % 2) * N // 2, (q // 2) * N // 2))
    img.save(os.path.join(out, "T_Leaves_%s.png" % name))


def bark(out, name="T_Bark", c=((92, 86, 70), (140, 132, 108), (170, 160, 130))):
    rnd = np.random.default_rng(3)
    y, x = np.mgrid[0:512, 0:512] / 512
    n = np.zeros((512, 512))
    for f in (4, 8, 16, 32):
        for _ in range(5):
            kx, ky = rnd.integers(-f, f + 1, 2)
            n += np.cos(2 * np.pi * (kx * x + ky * y * 4) + rnd.uniform(0, 6)) / f
    n = (n - n.min()) / (n.max() - n.min())
    # plane-tree style mottled bark: olive / grey / cream patches
    c1, c2, c3 = (np.array(v) for v in c)
    t = n[..., None]
    img = np.where(t < 0.5, c1 + (c2 - c1) * (t / 0.5), c2 + (c3 - c2) * ((t - 0.5) / 0.5))
    Image.fromarray(img.astype(np.uint8)).save(os.path.join(out, name + ".png"))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "out"
    os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[2] == "india":
        for k, v in SPEC_IN.items():
            atlas(k, v, out)
        bark(out, "T_BarkIN", ((58, 50, 42), (92, 82, 68), (120, 110, 92)))   # darker, rougher tropical bark
    else:
        for k, v in SPEC.items():
            atlas(k, v, out)
        bark(out)
