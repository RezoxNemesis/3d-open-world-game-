"""python3 tools/tex/port_art.py <repo>
Container door stencils for the Bandar Port kit (tools/blender/port_build.py, slot PC_Door via a picture on the doors).
Light-grey base (the row's paint tint multiplies it), dark stencilled owner code, the BANDAR LINES mark, the
capacity table and the door seam/rib lines; weathered with streaks.
  T_PC_Door    BNDU 447102 7 (generic: every stack)
  T_PC_Door47  the Mission 10 container: BNDU 470047 3, chalked "47" and a bilingual Syndicate tag (सिर्फ़ माल)"""
import os, sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
OUTD = os.path.join(REPO, "assets", "textures")
DJ = "/usr/share/fonts/truetype/dejavu/"
NOTO = "/usr/share/fonts/truetype/noto/"
S = 1024


def font(name, size):
    for p in (DJ + name, NOTO + name):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def door(code, special=False, seed=1):
    rnd = random.Random(seed)
    im = Image.new("RGB", (S, S), (214, 214, 210))
    d = ImageDraw.Draw(im)
    # two leaves, vertical corrugation, seam in the middle
    for k in range(0, S, 64):
        d.rectangle([k + 6, 30, k + 40, S - 30], fill=(196, 196, 192))
    d.rectangle([S // 2 - 4, 0, S // 2 + 4, S], fill=(60, 60, 60))
    bold = font("DejaVuSans-Bold.ttf", 64)
    small = font("DejaVuSans-Bold.ttf", 26)
    dark = (34, 34, 36)
    d.text((S // 2 + 40, 70), code[:4], font=bold, fill=dark)
    d.text((S // 2 + 40, 140), code[5:], font=bold, fill=dark)
    d.text((S // 2 + 40, 215), "45G1", font=small, fill=dark)
    # the line's mark on the left leaf: a wave and BANDAR LINES
    d.arc([70, 120, 230, 280], 200, 340, fill=dark, width=14)
    d.arc([150, 120, 310, 280], 200, 340, fill=dark, width=14)
    d.text((70, 260), "BANDAR", font=bold, fill=dark)
    d.text((70, 330), "LINES", font=bold, fill=dark)
    rows = ["MAX.GR. 30,480 KG", "TARE    3,750 KG", "NET    26,730 KG", "CU.CAP. 67.7 CU.M"]
    for i, r in enumerate(rows):
        d.text((S // 2 + 40, 640 + i * 34), r, font=small, fill=dark)
    if special:
        chalk = font("DejaVuSans-Bold.ttf", 230)
        d.text((80, 560), "47", font=chalk, fill=(245, 245, 240), stroke_width=2, stroke_fill=(220, 220, 215))
        dev = font("NotoSansDevanagari-Bold.ttf", 52)
        d.text((60, 860), "सिर्फ़ माल", font=dev, fill=(150, 20, 20))
    a = np.asarray(im).astype(np.float32)
    # rust streaks down from the top, grime toward the bottom
    for _ in range(40):
        x = rnd.randrange(S)
        w = rnd.randrange(2, 7)
        ln = rnd.randrange(80, 500)
        a[0:ln, x:x + w] *= np.linspace(0.75, 1.0, ln)[:, None, None]
    g = np.linspace(1.0, 0.82, S)[:, None, None]
    a *= g
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    return out


os.makedirs(OUTD, exist_ok=True)
door("BNDU 447102 7").save(os.path.join(OUTD, "T_PC_Door.png"))
door("BNDU 470047 3", special=True, seed=47).save(os.path.join(OUTD, "T_PC_Door47.png"))
def crane_number(n):
    """the number painted on a crane's machinery house: white on the crane red, with BANDAR PORT under it"""
    im = Image.new("RGB", (512, 256), (180, 30, 18))
    d = ImageDraw.Draw(im)
    d.text((40, 10), str(n), font=font("DejaVuSans-Bold.ttf", 200), fill=(240, 240, 235))
    d.text((200, 70), "BANDAR", font=font("DejaVuSans-Bold.ttf", 60), fill=(240, 240, 235))
    d.text((200, 140), "PORT", font=font("DejaVuSans-Bold.ttf", 60), fill=(240, 240, 235))
    return im


for n in (5, 6, 7, 8):
    crane_number(n).save(os.path.join(OUTD, "T_PC_Num%d.png" % n))
print("PORT ART OK")
