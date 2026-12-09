"""Render the minimap texture from the city road graph: 2048 px for 1800 x 1800 m around the origin (0.88 m/px),
north up (image x = east, image y = south, same as Unreal X/Y).  Roads drawn by class width, darker side streets.
python3 minimap_gen.py <city.json> <out.png>"""
import json, sys
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
R, N = 900.0, 2048
m = json.load(open(SRC))
img = Image.new("RGBA", (N, N), (18, 22, 28, 235))
d = ImageDraw.Draw(img)
STYLE = {"motorway": (7, (235, 170, 70)), "trunk": (6, (230, 175, 90)), "primary": (5, (215, 210, 195)),
         "secondary": (4, (190, 190, 185)), "tertiary": (3, (165, 168, 170)), "residential": (2, (120, 125, 132)),
         "unclassified": (2, (115, 120, 128))}


def px(x, y):
    return ((x + R) / (2 * R) * N, (y + R) / (2 * R) * N)


for k in ["residential", "unclassified", "tertiary", "secondary", "primary", "trunk", "motorway"]:
    w, col = STYLE[k]
    w = w * 2
    for r in m["roads"]:
        kk = r["k"].replace("_link", "")
        if kk != k:
            continue
        pts = r["pts"]
        if not any(abs(p[0]) < R + 50 and abs(p[1]) < R + 50 for p in pts):
            continue
        d.line([px(p[0], p[1]) for p in pts], fill=col + (255,), width=w, joint="curve")
img = img.filter(ImageFilter.SMOOTH)
img.save(OUT)
print("minimap", OUT)
