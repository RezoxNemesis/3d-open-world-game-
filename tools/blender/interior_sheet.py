"""python interior_sheet.py ref_dir render_dir out.jpg : reference vs Blender, same viewpoints, side by side."""
import sys
from PIL import Image, ImageDraw
ref, ren, out = sys.argv[1:4]
ts = Image.open(ref + "/interior_topside.png").convert("RGB")
fr = Image.open(ref + "/interior_front.png").convert("RGB")
pairs = [
    (ts.crop((670, 240, 1774, 680)), Image.open(ren + "/side.png").convert("RGB")),
    (ts.crop((40, 0, 620, 887)), Image.open(ren + "/top.png").convert("RGB").resize((580, 887))),
    (fr, Image.open(ren + "/front.png").convert("RGB")),
]
W = 1800
rows = []
for a, b in pairs:
    h = int(a.height * (W / 2) / a.width)
    rows.append((a.resize((W // 2, h)), b.resize((W // 2, h))))
H = sum(r[0].height for r in rows) + 40 * len(rows)
sheet = Image.new("RGB", (W, H), (30, 30, 30)); d = ImageDraw.Draw(sheet); y = 0
for (a, b), lab in zip(rows, ("SIDE", "TOP", "FRONT")):
    d.text((10, y + 12), lab + "   reference  |  Blender", fill=(255, 255, 255)); y += 40
    sheet.paste(a, (0, y)); sheet.paste(b, (W // 2, y)); y += a.height
sheet.save(out, quality=88)
print("SHEET_OK", out)
