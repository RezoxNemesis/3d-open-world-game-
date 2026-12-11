"""Render the minimap texture from the city road graph: 4096 px for a 4800 x 4800 m square centred on map (CX, CY)
(Lumen City: x -2800..1600, y -2000..2000 -> centre (-600, 0); 1.17 m/px), north up: image x = east, image y = south
(= Unreal +Y, since Unreal Y = -north). Sea east of the coast in blue. Roads by class width, darker side streets.
The HUD (hud/hud.dsl) samples it with U = (X + (R - CX)*100) / (2R*100), V = (Y + (R + CY)*100) / (2R*100).
python3 minimap_gen.py <city.json> <out.png>"""
import json, sys
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
R, N, CX, CY = 2400.0, 4096, -600.0, 0.0
m = json.load(open(SRC))
img = Image.new("RGBA", (N, N), (18, 22, 28, 235))
d = ImageDraw.Draw(img)
STYLE = {"motorway": (7, (235, 170, 70)), "trunk": (6, (230, 175, 90)), "primary": (5, (215, 210, 195)),
         "secondary": (4, (190, 190, 185)), "tertiary": (3, (165, 168, 170)), "residential": (2, (120, 125, 132)),
         "unclassified": (2, (115, 120, 128))}


def px(x, y):
    return ((x - CX + R) / (2 * R) * N, (-y + CY + R) / (2 * R) * N)


# sea: east of the coast line (citygen.coast_x), drawn first
import math, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "city", "citygen.py")).read()
ns = {"math": math}
exec(src[src.index("def coast_x"):src.index("LAND = ")], ns)
poly = [px(ns["coast_x"](max(-2000.0, min(2000.0, yy))) + 15.0, yy) for yy in range(int(CY - R), int(CY + R) + 1, 10)]
poly += [px(CX + R, CY + R), px(CX + R, CY - R)]
d.polygon(poly, fill=(22, 52, 84, 240))


for k in ["residential", "unclassified", "tertiary", "secondary", "primary", "trunk", "motorway"]:
    w, col = STYLE[k]
    w = w * 2
    for r in m["roads"]:
        kk = r["k"].replace("_link", "")
        if kk != k:
            continue
        pts = r["pts"]
        if not any(abs(p[0] - CX) < R + 50 and abs(p[1] - CY) < R + 50 for p in pts):
            continue
        d.line([px(p[0], p[1]) for p in pts], fill=col + (255,), width=w, joint="curve")
img = img.filter(ImageFilter.SMOOTH)
img.save(OUT)
print("minimap", OUT)
