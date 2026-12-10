"""python3 lab_posters.py <out_dir>
Paper sheets pinned up in Vikas's lab (story props, all original):
  T_LH_Blueprint1  web shooter Mk-III side + section: cuff, cartridge, nozzle, trigger pad, with dimensions/notes
  T_LH_Blueprint2  cartridge + fluid notes: polymer mix steps, pressure curve, failed attempts crossed out
  T_LH_Poster      Koliwada Machhimar Sahakari Sanstha (fishermen's co-op) 2026 calendar sheet
Paper colour, slight crumple shading and pin holes come from code; 768 x 1024 (portrait A-size)."""
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
W, H = 768, 1024
FD = "/usr/share/fonts/truetype/dejavu/"
rng = np.random.default_rng(3)


def font(sz, mono=False, bold=False):
    n = "DejaVuSansMono" if mono else "DejaVuSans"
    if bold:
        n += "-Bold"
    try:
        return ImageFont.truetype(FD + n + ".ttf", sz)
    except OSError:
        return ImageFont.load_default()


def paper(bg):
    """flat colour + crumple shading + edge darkening"""
    a = np.ones((H, W, 3)) * np.array(bg) / 255.0
    n = rng.standard_normal((H // 32, W // 32))
    n = np.array(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255.0
    a *= (0.9 + 0.12 * n)[..., None]
    yy, xx = np.mgrid[0:H, 0:W]
    edge = np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy)) / 60.0
    a *= (0.82 + 0.18 * np.clip(edge, 0, 1))[..., None]
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))


def finish(im, name):
    d = ImageDraw.Draw(im)
    for (x, y) in ((24, 22), (W - 30, 20)):
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(170, 30, 25))       # drawing pins
        d.ellipse((x - 2, y - 3, x + 1, y), fill=(235, 120, 110))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im.save(os.path.join(OUT, name + ".png"))
    print(name)


def dim(d, x0, y0, x1, y1, txt, c, f):
    d.line((x0, y0, x1, y1), fill=c, width=1)
    for (x, y, s) in ((x0, y0, 1), (x1, y1, -1)):
        ang = math.atan2(y1 - y0, x1 - x0)
        for da in (0.4, -0.4):
            d.line((x, y, x + s * 12 * math.cos(ang + da), y + s * 12 * math.sin(ang + da)), fill=c, width=1)
    d.text(((x0 + x1) / 2 + 4, (y0 + y1) / 2 - 18), txt, fill=c, font=f)


# ---------------- blueprint 1: the shooter
im = paper((24, 62, 128))
d = ImageDraw.Draw(im)
L = (215, 232, 250)
fs, fm, fb = font(15, True), font(19, True), font(30, True, True)
for x in range(0, W, 32):
    d.line((x, 0, x, H), fill=(38, 80, 150), width=1)
for y in range(0, H, 32):
    d.line((0, y, W, y), fill=(38, 80, 150), width=1)
d.rectangle((30, 30, W - 30, H - 30), outline=L, width=3)
d.text((50, 50), "WEB SHOOTER  MK-III", fill=L, font=fb)
d.text((52, 92), "V. RANE  /  KOLIWADA WORKSHOP  /  REV 7", fill=L, font=fs)
# side view: forearm cuff (rounded band) + cartridge barrel + nozzle
cx, cy = 384, 330
d.rounded_rectangle((150, cy - 70, 560, cy + 70), radius=60, outline=L, width=3)
d.rounded_rectangle((185, cy - 45, 525, cy + 45), radius=40, outline=L, width=1)
d.rectangle((300, cy - 120, 520, cy - 70), outline=L, width=3)          # cartridge housing on top
d.rectangle((520, cy - 108, 600, cy - 82), outline=L, width=3)          # nozzle
d.polygon([(600, cy - 108), (630, cy - 100), (630, cy - 90), (600, cy - 82)], outline=L)
for k in range(5):
    d.line((320 + k * 40, cy - 118, 320 + k * 40, cy - 72), fill=L, width=1)
d.ellipse((205, cy + 80, 255, cy + 130), outline=L, width=3)            # trigger pad (palm)
d.line((230, cy + 80, 230, cy + 40), fill=L, width=2)
dim(d, 150, cy + 170, 560, cy + 170, "205 mm", L, fs)
dim(d, 610, cy - 120, 610, cy + 70, "96", L, fs)
d.text((330, cy - 160), "CARTRIDGE (x2, 40 ml)", fill=L, font=fs)
d.text((560, cy - 150), "NOZZLE 0.6", fill=L, font=fs)
d.text((160, cy + 140), "PALM PAD - 2 TAPS", fill=L, font=fs)
# section view
sy = 700
d.text((50, sy - 120), "SECTION A-A", fill=L, font=fm)
d.ellipse((120, sy - 90, 300, sy + 90), outline=L, width=3)
d.ellipse((150, sy - 60, 270, sy + 60), outline=L, width=1)
for k in range(12):
    a = k * math.pi / 6
    d.line((210 + 60 * math.cos(a), sy + 60 * math.sin(a), 210 + 90 * math.cos(a), sy + 90 * math.sin(a)), fill=L, width=1)
d.rectangle((360, sy - 60, 700, sy + 60), outline=L, width=3)
d.line((360, sy, 700, sy), fill=L, width=1)
d.text((372, sy - 50), "PUMP 12 bar", fill=L, font=fs)
d.text((372, sy + 10), "SOLENOID VALVE (Baba's", fill=L, font=fs)
d.text((372, sy + 30), " bilge pump part)", fill=L, font=fs)
notes = ["- cuff: rubber from boat fender", "- recoil kicks wrist at 12 bar -> brace?", "- range 38 m (tested Bandar crane)",
         "- DO NOT fire wet. short circuit!!"]
for i, t in enumerate(notes):
    d.text((60, 850 + i * 26), t, fill=(250, 240, 190), font=fs)
d.line((60, 850 + 3 * 26 + 22, 400, 850 + 3 * 26 + 22), fill=(250, 240, 190), width=2)
finish(im, "T_LH_Blueprint1")

# ---------------- blueprint 2: the fluid (on squared notebook paper, pencil)
im = paper((232, 226, 205))
d = ImageDraw.Draw(im)
P = (60, 60, 70)
for y in range(80, H, 26):
    d.line((0, y, W, y), fill=(170, 190, 215), width=1)
d.line((70, 0, 70, H), fill=(210, 120, 120), width=2)
fh = font(22, False, True)
d.text((90, 30), "WEB FLUID - TRIALS", fill=P, font=fh)
lines = [("#1  PVA + borax            -> sticky, no strength", True),
         ("#2  nylon 6 melt           -> clogs nozzle", True),
         ("#3  net-fibre + resin      -> snaps @ 40 kg", True),
         ("#4  shear-thick polymer    -> sets in 0.3 s  OK!", False),
         ("    holds 180 kg (me + Kabir) on crane hook", False),
         ("    dissolves: 2 hrs / seawater faster", False)]
for i, (t, x) in enumerate(lines):
    y = 92 + i * 26
    d.text((90, y), t, fill=P, font=font(16, True))
    if x:
        d.line((88, y + 10, 690, y + 12), fill=(170, 40, 40), width=2)
# pressure curve
gx0, gy0, gx1, gy1 = 110, 330, 690, 640
d.line((gx0, gy1, gx1, gy1), fill=P, width=2)
d.line((gx0, gy0, gx0, gy1), fill=P, width=2)
pts = [(gx0 + t * (gx1 - gx0), gy1 - (gy1 - gy0) * (1 - math.exp(-t * 4)) * (1 - 0.25 * t)) for t in np.linspace(0, 1, 40)]
d.line(pts, fill=(30, 60, 140), width=3)
d.text((gx1 - 120, gy1 + 8), "time (s)", fill=P, font=font(15, True))
d.text((gx0 + 6, gy0 - 24), "pressure (bar)", fill=P, font=font(15, True))
d.line((gx0, gy0 + 60, gx1, gy0 + 60), fill=(170, 40, 40), width=1)
d.text((gx1 - 170, gy0 + 38), "MAX 12 - valve!", fill=(170, 40, 40), font=font(15, True))
d.text((90, 690), "Aai ko mat batana.", fill=P, font=font(22, False, True))
d.text((90, 730), "ACP Sood - Varuna - crane site 2024 ???", fill=P, font=font(17, True))
d.line((90, 760, 520, 760), fill=P, width=1)
d.text((90, 790), "for Baba.", fill=P, font=font(26, False, True))
finish(im, "T_LH_Blueprint2")

# ---------------- poster: fishermen's co-op calendar
im = paper((238, 232, 220))
d = ImageDraw.Draw(im)
d.rectangle((0, 0, W, 300), fill=(20, 92, 130))
# a painted sea + boat banner
for k in range(12):
    y = 200 + k * 8
    d.line([(x, y + 6 * math.sin(x / 40 + k)) for x in range(0, W, 8)], fill=(60 + k * 6, 140 + k * 5, 180), width=4)
d.polygon([(200, 190), (560, 190), (520, 240), (240, 240)], fill=(200, 60, 40))
d.line((380, 190, 380, 60), fill=(80, 50, 30), width=6)
d.polygon([(385, 70), (385, 180), (500, 180)], fill=(245, 230, 200))
d.text((40, 20), "KOLIWADA MACHHIMAR", fill=(250, 240, 210), font=font(34, False, True))
d.text((40, 62), "SAHAKARI SANSTHA", fill=(250, 240, 210), font=font(26, False, True))
d.text((40, 310), "DECEMBER 2026", fill=(150, 30, 30), font=font(40, False, True))
days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
cw = (W - 80) // 7
for i, t in enumerate(days):
    d.text((40 + i * cw + 10, 380), t, fill=(150, 30, 30) if i == 0 else (40, 40, 40), font=font(18, False, True))
start = 2   # 1 Dec 2026 is a Tuesday
for n in range(31):
    c, r = (start + n) % 7, (start + n) // 7
    x, y = 40 + c * cw, 420 + r * 100
    d.rectangle((x, y, x + cw - 4, y + 96), outline=(150, 140, 120), width=1)
    d.text((x + 8, y + 6), str(n + 1), fill=(150, 30, 30) if c == 0 else (40, 40, 40), font=font(26, False, True))
    if n + 1 in (11, 12):
        d.text((x + 8, y + 48), "tide 4.6m", fill=(20, 92, 130), font=font(13))
# pen circle on the 11th
x, y = 40 + ((start + 10) % 7) * cw, 420 + ((start + 10) // 7) * 100
d.ellipse((x - 4, y - 4, x + cw + 2, y + 100), outline=(30, 50, 160), width=3)
finish(im, "T_LH_Poster")


# ---------------- shop signboards (painted tin boards, 4:0.75 ratio -> 1024 x 192)
def board(name, bg, fg, title, sub, accent):
    w, h = 1024, 192
    a = np.ones((h, w, 3)) * np.array(bg) / 255.0
    n = rng.standard_normal((h // 16, w // 16))
    n = np.array(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)) / 255.0
    a *= (0.88 + 0.14 * n)[..., None]
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, w - 8, h - 8), outline=accent, width=6)
    ft = font(64, False, True)
    tw = d.textlength(title, font=ft)
    d.text(((w - tw) / 2 + 3, 30 + 3), title, fill=(30, 20, 20), font=ft)
    d.text(((w - tw) / 2, 30), title, fill=fg, font=ft)
    fs2 = font(26, False, True)
    sw = d.textlength(sub, font=fs2)
    d.text(((w - sw) / 2, 120), sub, fill=accent, font=fs2)
    # rust streaks from the two nail holes
    for x in (60, w - 60):
        d.ellipse((x - 5, 20, x + 5, 30), fill=(60, 40, 30))
        for k in range(30):
            d.line((x - 2 + k % 5, 30, x - 2 + k % 5, 30 + rng.integers(20, 90)), fill=(140, 80, 40), width=1)
    im.filter(ImageFilter.GaussianBlur(0.5)).save(os.path.join(OUT, name + ".png"))
    print(name)


board("T_KW_SignKirana", (238, 200, 40), (170, 20, 20), "RANE KIRANA STORES", "GROCERY  -  RICE  -  OIL  -  MOBILE RECHARGE", (20, 70, 140))
board("T_KW_SignFish", (30, 100, 170), (250, 250, 245), "SALIM FRESH FISH", "POMFRET  -  SURMAI  -  BOMBIL  -  PRAWNS  -  DAILY CATCH", (250, 210, 60))
