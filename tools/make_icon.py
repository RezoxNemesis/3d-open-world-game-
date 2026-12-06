"""Lumen City app icon (1024 px): a night skyline with lit windows under a moon, the name in a warm-to-pink gradient.
Usage: python3 tools/make_icon.py  ->  build/icon.png"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import random
S = 1024; random.seed(7)
im = Image.new('RGB', (S, S)); d = ImageDraw.Draw(im)
for y in range(S):
    t = y / S; d.line([(0, y), (S, y)], fill=(int(10 + 40 * t), int(12 + 18 * t), int(38 + 60 * t)))
# moon with a glow
glow = Image.new('RGB', (S, S), 0); gd = ImageDraw.Draw(glow); gd.ellipse((690, 110, 890, 310), fill=(120, 130, 190)); glow = glow.filter(ImageFilter.GaussianBlur(60))
im = Image.composite(im, im, Image.new('L', (S, S), 255)); im = Image.blend(im, Image.eval(Image.merge('RGB', [Image.eval(a, lambda v: v) for a in glow.split()]), lambda v: v), 0.0)
im.paste(Image.blend(im, glow, 0.6)); d = ImageDraw.Draw(im); d.ellipse((730, 150, 850, 270), fill=(236, 240, 255))
# towers
x = -20; base = 800
cols = [(255, 214, 140), (255, 120, 200), (120, 220, 255), (255, 240, 200)]
while x < S:
    w = random.randint(70, 130); h = random.randint(230, 560); top = base - h
    d.rectangle((x, top, x + w, base), fill=(14, 14, 26))
    if random.random() < 0.4: d.rectangle((x + w // 2 - 3, top - 50, x + w // 2 + 3, top), fill=(14, 14, 26)); d.ellipse((x + w // 2 - 6, top - 60, x + w // 2 + 6, top - 48), fill=(255, 70, 70))
    for wy in range(top + 18, base - 20, 26):
        for wx in range(x + 12, x + w - 14, 22):
            if random.random() < 0.55: d.rectangle((wx, wy, wx + 11, wy + 13), fill=random.choice(cols))
    x += w + random.randint(4, 14)
# water with reflections
d.rectangle((0, base, S, S), fill=(8, 10, 26))
for k in range(90):
    y = random.randint(base + 8, S - 10); x0 = random.randint(0, S - 80); d.line([(x0, y), (x0 + random.randint(20, 110), y)], fill=random.choice(cols + [(60, 70, 120)]), width=3)
im = Image.blend(im, im.filter(ImageFilter.GaussianBlur(3)), 0.25)
# title: LUMEN (white outline look) and CITY (gradient)
f1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 150); f2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 220)
sh = Image.new('RGB', (S, S), 0); sd = ImageDraw.Draw(sh); sd.text((S // 2, 150), 'LUMEN', font=f1, fill=(255, 255, 255), anchor='mm'); sd.text((S // 2, 345), 'CITY', font=f2, fill=(255, 150, 200), anchor='mm')
im = Image.composite(Image.new('RGB', (S, S), (4, 4, 12)), im, sh.convert('L').filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, v * 2)))
d = ImageDraw.Draw(im); d.text((S // 2, 150), 'LUMEN', font=f1, fill=(255, 255, 255), anchor='mm')
mask = Image.new('L', (S, S), 0); ImageDraw.Draw(mask).text((S // 2, 345), 'CITY', font=f2, fill=255, anchor='mm')
grad = Image.new('RGB', (S, S)); g = ImageDraw.Draw(grad)
for xx in range(S):
    t = xx / S; g.line([(xx, 0), (xx, S)], fill=(255, int(214 - 90 * t), int(150 + 90 * t)))
im.paste(grad, (0, 0), mask)
# rounded corners
m = Image.new('L', (S, S), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, S, S), radius=190, fill=255)
out = Image.new('RGBA', (S, S), (0, 0, 0, 0)); out.paste(im, (0, 0), m)
out.save('build/icon.png')
