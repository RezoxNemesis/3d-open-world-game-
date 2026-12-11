"""python3 india_ads.py <out_dir> - six hoarding ads (2048 x 1012, 8 x 4 m), all fictional brands of Lumen City:
  T_IN_Ad0  Varuna Infra - "LUMEN 2030 - Your City. Our Future."   (the villain's project, on every main road)
  T_IN_Ad1  Koli Masala Chai - "Garam. Khaas."
  T_IN_Ad2  Sky Mobile 6G - "Fastest in Lumen"
  T_IN_Ad3  Neel Mart - "Sab Kuch, Sasta"
  T_IN_Ad4  Bandar Steel - "Strong since 1962"
  T_IN_Ad5  film poster - "DAMAN DUO - Now Showing" """
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
W, H = 2048, 1012
FD = "/usr/share/fonts/truetype/dejavu/"
F = lambda s, b=True: ImageFont.truetype(FD + ("DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf"), s)
rng = np.random.default_rng(4)


def grad(c0, c1):
    t = np.linspace(0, 1, H)[:, None, None]
    a = np.array(c0) * (1 - t) + np.array(c1) * t
    return Image.fromarray(np.repeat(a, W, axis=1).astype(np.uint8))


def weather(im):
    a = np.asarray(im).astype(np.float32) / 255
    n = rng.standard_normal((H // 32, W // 32))
    n = np.array(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255.0
    a *= (0.86 + 0.16 * n)[..., None]
    yy = np.arange(H)[:, None] / H
    streak = (np.abs(np.sin(np.arange(W)[None, :] / 7.0)) > 0.985) * yy * 0.25
    a *= (1 - streak)[..., None]
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))


def text(d, xy, s, size, fill, anchor="la", shadow=True):
    f = F(size)
    if shadow:
        d.text((xy[0] + 5, xy[1] + 5), s, font=f, fill=(0, 0, 0), anchor=anchor)
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


# 0 Varuna Infra
im = grad((10, 30, 70), (20, 90, 150)); d = ImageDraw.Draw(im)
for k in range(14):
    x = 900 + k * 80; h = 200 + (k * 137) % 520
    d.rectangle((x, H - h, x + 62, H), fill=(200, 215, 235))
    for j in range(0, h - 40, 34):
        d.rectangle((x + 10, H - h + 20 + j, x + 52, H - h + 30 + j), fill=(250, 210, 90) if (j + k) % 3 else (120, 150, 190))
d.ellipse((1500, 80, 1700, 280), fill=(255, 205, 90))
text(d, (80, 120), "VARUNA INFRA", 120, (255, 205, 90))
text(d, (80, 300), "LUMEN 2030", 190, (255, 255, 255))
text(d, (80, 560), "Your City. Our Future.", 80, (230, 240, 255))
text(d, (80, 800), "New homes rising on Koliwada's shore", 52, (255, 205, 90), shadow=False)
weather(im).save(f"{OUT}/T_IN_Ad0.png")
# 1 chai
im = grad((240, 120, 20), (180, 40, 10)); d = ImageDraw.Draw(im)
d.ellipse((1250, 180, 1850, 780), fill=(250, 245, 235)); d.ellipse((1320, 250, 1780, 710), fill=(150, 80, 30))
for k in range(4):
    d.arc((1400 + k * 60, 40, 1500 + k * 60, 220), 200, 340, fill=(255, 255, 255), width=10)
text(d, (90, 160), "KOLI", 170, (255, 235, 180)); text(d, (90, 360), "MASALA CHAI", 150, (255, 255, 255))
text(d, (90, 640), "Garam. Khaas.", 110, (255, 220, 120))
weather(im).save(f"{OUT}/T_IN_Ad1.png")
# 2 mobile
im = grad((60, 10, 110), (160, 30, 160)); d = ImageDraw.Draw(im)
d.rounded_rectangle((1450, 120, 1800, 900), 50, fill=(20, 20, 30)); d.rounded_rectangle((1475, 170, 1775, 840), 20, fill=(80, 200, 250))
for r in (120, 200, 280):
    d.arc((1625 - r, 500 - r, 1625 + r, 500 + r), 220, 320, fill=(255, 255, 255), width=14)
text(d, (90, 170), "SKY MOBILE", 160, (255, 255, 255)); text(d, (90, 400), "6G", 260, (120, 230, 255))
text(d, (90, 760), "Fastest in Lumen", 90, (255, 230, 255))
weather(im).save(f"{OUT}/T_IN_Ad2.png")
# 3 supermarket
im = grad((20, 140, 70), (10, 90, 40)); d = ImageDraw.Draw(im)
for k, c in enumerate([(240, 60, 40), (250, 200, 40), (250, 140, 30), (120, 200, 60)]):
    d.ellipse((1300 + k * 150, 500 + (k % 2) * 80, 1460 + k * 150, 660 + (k % 2) * 80), fill=c)
d.polygon([(1250, 480), (1950, 480), (1880, 860), (1320, 860)], outline=(255, 255, 255), width=14)
text(d, (90, 160), "NEEL MART", 190, (255, 255, 255)); text(d, (90, 460), "Sab Kuch, Sasta", 120, (255, 240, 150))
text(d, (90, 720), "Open 7 am - 11 pm", 70, (220, 255, 220), shadow=False)
weather(im).save(f"{OUT}/T_IN_Ad3.png")
# 4 steel
im = grad((70, 75, 85), (30, 32, 38)); d = ImageDraw.Draw(im)
for k in range(9):
    d.rectangle((1150 + k * 95, 200, 1210 + k * 95, 900), fill=(150 + 8 * k, 155 + 8 * k, 165 + 8 * k))
d.rectangle((1100, 860, 2000, 920), fill=(200, 60, 30))
text(d, (90, 200), "BANDAR", 200, (230, 235, 245)); text(d, (90, 430), "STEEL", 200, (255, 120, 60))
text(d, (90, 720), "Strong since 1962", 90, (230, 230, 230))
weather(im).save(f"{OUT}/T_IN_Ad4.png")
# 5 film poster
im = grad((120, 10, 10), (20, 0, 0)); d = ImageDraw.Draw(im)
for k in range(30):
    a = k * 12
    d.line((1500, 520, 1500 + 900 * math.cos(math.radians(a)), 520 + 900 * math.sin(math.radians(a))), fill=(170, 40, 20), width=18)
d.ellipse((1250, 200, 1500, 450), fill=(40, 25, 20)); d.polygon([(1180, 1012), (1300, 450), (1450, 450), (1570, 1012)], fill=(40, 25, 20))
d.ellipse((1550, 240, 1780, 470), fill=(30, 20, 18)); d.polygon([(1500, 1012), (1610, 470), (1740, 470), (1860, 1012)], fill=(30, 20, 18))
text(d, (90, 140), "DAMAN DUO", 190, (255, 220, 120)); text(d, (90, 420), "NOW SHOWING", 110, (255, 255, 255))
text(d, (90, 640), "Filmistan Talkies - 3 shows daily", 60, (255, 200, 160), shadow=False)
weather(im).save(f"{OUT}/T_IN_Ad5.png")
print("ads ok")
