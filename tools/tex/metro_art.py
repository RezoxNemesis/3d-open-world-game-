"""python3 tools/tex/metro_art.py <repo>
Lumen Metro station name boards (6:1, the SM_Metro_Station MS_Name picture): white on the line's teal, English over
Hindi, the line's orange stripe and the metro mark.  -> assets/textures/T_MS_<Station>.png"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

REPO = sys.argv[1] if len(sys.argv) > 1 else "."
OUTD = os.path.join(REPO, "assets", "textures")
DJ = "/usr/share/fonts/truetype/dejavu/"
NOTO = "/usr/share/fonts/truetype/noto/"
NAMES = {"SkyCentral": ("SKY CENTRAL", "स्काय सेंट्रल"), "TowerWest": ("TOWER WEST", "टॉवर वेस्ट"),
         "OldFort": ("OLD FORT", "पुराना क़िला")}


def board(en, hi):
    im = Image.new("RGB", (1536, 256), (6, 104, 108))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 226, 1536, 256], fill=(216, 96, 14))
    d.ellipse([30, 38, 190, 198], outline=(255, 255, 255), width=14)
    d.text((72, 62), "M", font=ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 110), fill=(255, 255, 255))
    d.text((240, 18), en, font=ImageFont.truetype(DJ + "DejaVuSans-Bold.ttf", 104), fill=(255, 255, 255))
    d.text((244, 128), hi, font=ImageFont.truetype(NOTO + "NotoSansDevanagari-Bold.ttf", 72), fill=(235, 240, 240))
    return im


os.makedirs(OUTD, exist_ok=True)
for k, (en, hi) in NAMES.items():
    board(en, hi).save(os.path.join(OUTD, "T_MS_%s.png" % k))
print("METRO ART OK")
