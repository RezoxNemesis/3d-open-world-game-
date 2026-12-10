# Compare the skeletons of two glb files (joint names and rest transforms). python3 glb_cmp.py a.glb b.glb
import json, struct, sys


def load(p):
    b = open(p, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    return json.loads(b[20:20 + n])


def joints(g):
    nodes = g['nodes']
    out = {}
    for s in g.get('skins', []):
        for j in s['joints']:
            nd = nodes[j]
            out[nd['name']] = (nd.get('translation', [0, 0, 0]), nd.get('rotation', [0, 0, 0, 1]), nd.get('scale', [1, 1, 1]))
    return out


A, B = joints(load(sys.argv[1])), joints(load(sys.argv[2]))
print('joints', len(A), len(B), 'missing', sorted(set(A) ^ set(B))[:10])
worst = 0.0
for k in A:
    if k in B:
        d = max(abs(x - y) for p, q in zip(A[k], B[k]) for x, y in zip(p, q))
        worst = max(worst, d)
print('max TRS diff', round(worst, 6))
