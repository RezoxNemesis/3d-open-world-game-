"""Top GPU passes (average ms) from an Unreal CSV profile: python3 csv_gpu.py <csv> [n]"""
import csv, sys
rows = list(csv.reader(open(sys.argv[1], errors="ignore")))
hdr = rows[0]
data = [r for r in rows[1:] if len(r) == len(hdr)]
def avg(i):
    v = []
    for r in data:
        try: v.append(float(r[i]))
        except ValueError: pass
    return sum(v) / len(v) if v else 0.0
res = sorted(((avg(i), h) for i, h in enumerate(hdr) if h.startswith("GPU/") or h in ("FrameTime", "GPUTime", "RenderThreadTime", "GameThreadTime", "DynamicResolutionPercentage")), reverse=True)
for a, h in res[: int(sys.argv[2]) if len(sys.argv) > 2 else 30]:
    print("%7.2f  %s" % (a, h))
