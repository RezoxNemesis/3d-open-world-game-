# Godot's JPEG loader refuses files with an embedded ICC profile (Blender writes one into sRGB saves).
# Drop the APP2 ICC_PROFILE segments in place:  python3 tools/jpg_strip_icc.py <file.jpg> ...
import sys
def strip(path):
    b = open(path, 'rb').read()
    if b[:2] != b'\xff\xd8': return 0
    out = bytearray(b[:2]); i = 2; n = 0
    while i < len(b):
        if b[i] != 0xFF: out += b[i:]; break
        m = b[i + 1]
        if m == 0xDA or m == 0xD9: out += b[i:]; break          # start of scan: the rest is image data
        L = int.from_bytes(b[i + 2:i + 4], 'big')
        seg = b[i:i + 2 + L]
        if m == 0xE2 and seg[4:16] == b'ICC_PROFILE\0': n += 1
        else: out += seg
        i += 2 + L
    if n: open(path, 'wb').write(bytes(out))
    return n
for p in sys.argv[1:]:
    k = strip(p)
    if k: print('stripped', k, p)
