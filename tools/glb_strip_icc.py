# Removes ICC colour profiles (APP2 segments) from the JPEG pictures inside .glb files. Blender writes one into sRGB JPEGs and
# Godot's JPEG reader refuses pictures that carry it (the texture then loads white). Pure Python, no packages.
#   python glb_strip_icc.py file.glb [more.glb ...]
import json, struct, sys

def strip_app2(d: bytes) -> bytes:
    if d[:2] != b'\xff\xd8': return d
    out = bytearray(d[:2]); k = 2
    while k < len(d) - 4:
        if d[k] != 0xFF: break
        m = d[k + 1]
        if m == 0xDA: out += d[k:]; return bytes(out)          # start of scan: the rest is picture data
        L = struct.unpack('>H', d[k + 2:k + 4])[0]
        if m != 0xE2: out += d[k:k + 2 + L]
        k += 2 + L
    return d

def fix(path):
    b = open(path, 'rb').read()
    if b[:4] != b'glTF': return 0
    jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl])
    binoff = 20 + jl; bl = struct.unpack('<I', b[binoff:binoff + 4])[0]; bin_ = b[binoff + 8:binoff + 8 + bl]
    imgviews = {im['bufferView'] for im in j.get('images', []) if im.get('mimeType') == 'image/jpeg' and 'bufferView' in im}
    if not imgviews: return 0
    new = bytearray(); changed = 0
    for i, bv in enumerate(j['bufferViews']):
        data = bin_[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        if i in imgviews:
            nd = strip_app2(data)
            if len(nd) != len(data): changed += 1
            data = nd
        while len(new) % 4: new += b'\x00'
        bv['byteOffset'] = len(new); bv['byteLength'] = len(data); new += data
    if not changed: return 0
    while len(new) % 4: new += b'\x00'
    j['buffers'][0]['byteLength'] = len(new)
    js = json.dumps(j, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    total = 12 + 8 + len(js) + 8 + len(new)
    out = b'glTF' + struct.pack('<II', 2, total) + struct.pack('<I', len(js)) + b'JSON' + js + struct.pack('<I', len(new)) + b'BIN\x00' + bytes(new)
    open(path, 'wb').write(out)
    return changed

if __name__ == '__main__':
    import os
    for p in sys.argv[1:]:
        if not os.path.exists(p): continue
        n = fix(p)
        if n: print('ICC stripped', n, p)
