"""python3 tools/tex/varuna_art.py <repo>
The LED wall at Varuna Infra's launch rehearsal (SM_Varuna_Lounge, slot VA_Screen, 8.4 x 3.2 m): the "LUMEN 2030"
slide - a night skyline of new glass towers where the fishing village stands, the company mark and the slogan.
-> assets/textures/T_VA_Screen.png"""
import os, sys, random
from PIL import Image, ImageDraw, ImageFont

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = os.path.join(REPO, "assets", "textures", "T_VA_Screen.png")
DJ = "/usr/share/fonts/truetype/dejavu/"
NOTO = "/usr/share/fonts/truetype/noto/"
W, H = 2100, 800
rnd = random.Random(2030)
im = Image.new("RGB", (W, H))
d = ImageDraw.Draw(im)
for y in range(H):                                   # night-blue to gold sky
    t = y / H
    d.line([(0, y), (W, y)], fill=(int(10 + 120 * t ** 3), int(20 + 70 * t ** 2), int(60 + 30 * t)))
x = 0
while x < W:                                         # the dream skyline: glass towers
    w = rnd.randrange(60, 140)
    h = rnd.randrange(180, 560)
    c = rnd.randrange(30, 60)
    d.rectangle([x, H - h, x + w, H], fill=(c, c + 15, c + 40))
    for wy in range(H - h + 10, H - 10, 18):
        for wx in range(x + 8, x + w - 8, 14):
            if rnd.random() < 0.6:
                d.rectangle([wx, wy, wx + 6, wy + 8], fill=(255, 220, 140))
    x += w + rnd.randrange(4, 20)
d.rectangle([0, 0, W, 210], fill=(8, 12, 30))
d.text((70, 30), "LUMEN 2030", font=ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 130), fill=(255, 214, 120))
d.text((1020, 40), "VARUNA INFRA", font=ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 64), fill=(235, 235, 240))
d.text((1020, 128), "Who we become.", font=ImageFont.truetype(DJ + "DejaVuSans.ttf", 44), fill=(200, 205, 220))
d.text((1420, 116), "हम क्या बनेंगे।", font=ImageFont.truetype(NOTO + "NotoSansDevanagari-Regular.ttf", 46), fill=(200, 205, 220))
im.save(OUT)
print("VARUNA ART OK")
