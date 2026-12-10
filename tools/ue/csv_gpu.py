"""Unreal CSV profile summary: python3 csv_gpu.py <csv> [n]
Median (ms) of frame/thread times, top GPU passes, top render-thread and game-thread exclusive stats; skips the first
20 s (loading)."""
import csv, sys
rows = list(csv.reader(open(sys.argv[1], errors="ignore")))
hdr = rows[0]
data = [r for r in rows[1:] if len(r) == len(hdr)]
data = data[min(len(data) // 6, 600):]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 15
def med(i):
    v = []
    for r in data:
        try: v.append(float(r[i]))
        except ValueError: pass
    v.sort()
    return v[len(v) // 2] if v else 0.0
def top(pred, n):
    return sorted(((med(i), h) for i, h in enumerate(hdr) if pred(h)), reverse=True)[:n]
print("frames", len(data))
for h in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime", "RHIThreadTime"):
    if h in hdr: print("%7.2f  %s (median)" % (med(hdr.index(h)), h))
for title, p in (("GPU", lambda h: h.startswith("GPU/")),
                 ("RenderThread", lambda h: h.startswith("Exclusive/RenderThread/")),
                 ("GameThread", lambda h: h.startswith("Exclusive/GameThread/")),
                 ("Counts", lambda h: h.startswith(("RHI/", "Nanite/", "View/", "DrawCall")))):
    print("--", title)
    for a, h in top(p, N):
        print("%9.2f  %s" % (a, h))
