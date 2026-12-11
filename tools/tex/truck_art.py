"""python3 truck_art.py <repo>  -> assets/textures/T_TR_Tailgate.png (1024x512): Indian goods-truck tailgate art:
"HORN OK PLEASE", "बुरी नज़र वाले तेरा मुँह काला", "USE DIPPER AT NIGHT", flowers and a lotus border; and
T_TR_Cab.png (1024x256): the cab's front band with a painted name plate "बंदर ट्रांसपोर्ट" and tassels."""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = os.path.join(ROOT, "assets", "textures"); os.makedirs(OUT, exist_ok=True)
NOTO = "/usr/share/fonts/truetype/noto/"; DJ = "/usr/share/fonts/truetype/dejavu/"
rng = np.random.default_rng(5)


def grime(im, k=0.15):
    a = np.asarray(im).astype(float) / 255
    n = rng.random((a.shape[0] // 8 + 1, a.shape[1] // 8 + 1))
    n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((a.shape[1], a.shape[0]), Image.BILINEAR)).astype(float) / 255
    streak = np.clip(np.linspace(0, 1, a.shape[0])[:, None] ** 2 * 0.6, 0, 1)
    a = a * (1 - k * n[..., None]) * (1 - 0.25 * streak[..., None])
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def flower(d, cx, cy, r, c1, c2):
    for k in range(8):
        a = k * math.pi / 4
        d.ellipse((cx + r * math.cos(a) - r * 0.55, cy + r * math.sin(a) - r * 0.55, cx + r * math.cos(a) + r * 0.55, cy + r * math.sin(a) + r * 0.55), fill=c1)
    d.ellipse((cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5), fill=c2)


# tailgate
W, H = 1024, 512
im = Image.new("RGB", (W, H), (232, 186, 40))
d = ImageDraw.Draw(im)
d.rectangle((0, 0, W, 60), fill=(200, 30, 40)); d.rectangle((0, H - 60, W, H), fill=(30, 110, 60))
for x in range(20, W, 70):
    flower(d, x, 30, 18, (255, 240, 240), (240, 160, 20)); flower(d, x + 35, H - 30, 18, (250, 220, 60), (200, 30, 40))
en = ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 92)
hi = ImageFont.truetype(NOTO + "NotoSansDevanagari-Bold.ttf", 58)
sm = ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 34)
d.text((W // 2, 170), "HORN OK PLEASE", font=en, fill=(170, 20, 30), anchor="mm", stroke_width=4, stroke_fill=(20, 20, 20))
d.text((W // 2, 300), "बुरी नज़र वाले तेरा मुँह काला", font=hi, fill=(20, 60, 160), anchor="mm")
d.text((W // 2, 395), "USE DIPPER AT NIGHT", font=sm, fill=(20, 20, 20), anchor="mm")
for cx in (90, W - 90):
    flower(d, cx, 290, 40, (240, 60, 120), (250, 230, 60))
grime(im.filter(ImageFilter.GaussianBlur(0.7)), 0.3).save(os.path.join(OUT, "T_TR_Tailgate.png"))
# cab band
W, H = 1024, 256
im = Image.new("RGB", (W, H), (30, 90, 170))
d = ImageDraw.Draw(im)
d.rectangle((0, 0, W, 34), fill=(240, 200, 40)); d.rectangle((0, H - 34, W, H), fill=(240, 200, 40))
d.text((W // 2, H // 2), "बंदर ट्रांसपोर्ट", font=ImageFont.truetype(NOTO + "NotoSansDevanagari-Bold.ttf", 96), fill=(255, 245, 220), anchor="mm", stroke_width=3, stroke_fill=(120, 20, 20))
for x in range(15, W, 40):
    d.polygon([(x, 34), (x + 20, 34), (x + 10, 60)], fill=(220, 40, 60))
grime(im, 0.25).save(os.path.join(OUT, "T_TR_Cab.png"))
print("truck art ok")
