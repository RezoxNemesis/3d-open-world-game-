"""Tileable denim textures (no downloads): 3/1 right-hand twill of indigo warp over white weft, slub yarn
variation, fade/wear, and the matching normal map.  python3 denim.py OUTDIR [size]"""
import sys, os
import numpy as np
from PIL import Image

rng = np.random.default_rng(11)


def tile_noise(n, scale, octaves=4):
    """periodic value noise: sum of random-phase cosines on integer frequencies (tiles exactly)"""
    y, x = np.mgrid[0:n, 0:n] / n
    out = np.zeros((n, n))
    amp = 1.0
    for o in range(octaves):
        f = scale * 2 ** o
        for _ in range(6):
            kx, ky = rng.integers(-f, f + 1, 2)
            if kx == 0 and ky == 0:
                continue
            out += amp * np.cos(2 * np.pi * (kx * x + ky * y) + rng.uniform(0, 2 * np.pi))
        amp *= 0.55
    out -= out.min()
    return out / out.max()


def main(d, n=1024):
    os.makedirs(d, exist_ok=True)
    threads = 192                                   # threads across the tile
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    u, v = x / n * threads, y / n * threads
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - iu, v - iv
    warp_up = ((iu + iv) % 4) != 0                  # 3/1 twill: warp (indigo) on top 3 of 4
    # thread profiles (rounded yarn)
    prof_u = np.sin(np.pi * fu) ** 0.6              # warp runs along v -> profile across u
    prof_v = np.sin(np.pi * fv) ** 0.6
    h = np.where(warp_up, prof_u, prof_v * 0.7)
    # slub: thicker/darker warp yarns, per column
    slub = tile_noise(n, 2, 3)
    col = rng.uniform(0.85, 1.15, threads)[iu % threads]
    indigo = np.array([0.055, 0.105, 0.215]) * col[..., None] * (0.8 + 0.4 * slub[..., None])
    weft = np.array([0.62, 0.64, 0.66])
    base = np.where(warp_up[..., None], indigo, weft * 0.22 + indigo * 0.78)
    # wash/fade: lighter blotches, darker crevices between threads
    fade = tile_noise(n, 3, 4)[..., None]
    base = base * (0.75 + 0.5 * fade) * (0.7 + 0.3 * h[..., None])
    base = np.clip(base, 0, 1) ** (1 / 2.2)
    Image.fromarray((base * 255).astype(np.uint8)).save(os.path.join(d, "T_Denim_D.png"))
    # normal map from the height field (tiles: wrap-around gradients)
    hh = h + 0.15 * slub
    gx = (np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) * 2.0
    gy = (np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) * 2.0
    nz = np.ones_like(gx)
    nn = np.stack([-gx, -gy, nz], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    Image.fromarray(((nn * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(d, "T_Denim_N.png"))
    # roughness (high, slightly lower on worn spots)
    r = 0.88 - 0.1 * fade[..., 0]
    Image.fromarray((r * 255).astype(np.uint8)).save(os.path.join(d, "T_Denim_R.png"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out", int(sys.argv[2]) if len(sys.argv) > 2 else 1024)
