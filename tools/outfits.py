"""Wardrobe for Vikas: recolours the shirt and trousers areas of his body texture (the UV layout of the Rocketbox body:
trousers in the two top corners, shirt down the middle, sleeves in the dark bands beside it) into extra outfits.
Usage: python3 tools/outfits.py   -> assets/avatars/vikas/outfit_<n>.jpg (1024 px). Outfit 0 is the original texture."""
import numpy as np
from PIL import Image, ImageFilter
SRC = 'assets/avatars/vikas/body_c.jpg'
OUTFITS = [  # name, shirt rgb, trousers rgb, shirt lift (dark cloth needs less), trousers lift
    ('White tee, blue jeans', (236, 234, 228), (58, 84, 128)),
    ('Red jacket, black jeans', (168, 30, 34), (30, 31, 36)),
    ('Grey hoodie, charcoal joggers', (128, 132, 138), (52, 54, 58)),
    ('Navy shirt, sand chinos', (34, 50, 86), (186, 164, 126)),
    ('Teal bomber, dark denim', (20, 110, 112), (36, 46, 70)),
]
a = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32) / 255
H, W, _ = a.shape; yy, xx = np.mgrid[0:H, 0:W]; u = xx / W; v = yy / H
lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
trou = (v < 0.445) & ((u < 0.295) | (u > 0.705))
shirt = ((u > 0.315) & (u < 0.685) & (v < 0.91)) | ((v > 0.44) & (v < 0.615) & ((u < 0.31) | (u > 0.69)) & (lum < 0.22))
shirt &= ~((v > 0.72) & (lum > 0.3))            # not the hands that overlap the foot of the shirt island
def soft(m): return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255
def shade(mask):
    l = lum[mask]; lo, hi = np.percentile(l, 4), np.percentile(l, 97); return np.clip((lum - lo) / max(hi - lo, 1e-3), 0, 1)
ss, ts = shade(shirt), shade(trou); ms, mt = soft(shirt)[..., None], soft(trou)[..., None]
for i, (name, sc, tc) in enumerate(OUTFITS, 1):
    s = (0.34 + 0.66 * ss ** 0.85)[..., None] * (np.array(sc, np.float32) / 255)
    t = (0.38 + 0.62 * ts ** 0.9)[..., None] * (np.array(tc, np.float32) / 255)
    o = a * (1 - ms) + s * ms; o = o * (1 - mt) + t * mt
    Image.fromarray((np.clip(o, 0, 1) * 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS).save(f'assets/avatars/vikas/outfit_{i}.jpg', quality=88)
    print(i, name)
