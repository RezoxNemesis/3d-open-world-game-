"""Summarise the newest Unreal CSV profile: mean of every column, biggest game-thread costs first.
python3 csv_summary.py <project Saved/Profiling/CSV dir>"""
import csv, glob, os, sys
f = max(glob.glob(os.path.join(sys.argv[1], "*.csv")), key=os.path.getmtime)
rows = list(csv.reader(open(f, errors="ignore")))
head = rows[0]; data = [r for r in rows[1:] if len(r) == len(head) and r[1].replace(".", "").isdigit()]
means = {}
for i, h in enumerate(head):
    try:
        v = [float(r[i]) for r in data if r[i] != ""]
        if v:
            means[h] = sum(v) / len(v)
    except ValueError:
        pass
print(os.path.basename(f), len(data), "frames")
for k in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime"):
    if k in means: print("%-28s %.2f" % (k, means[k]))
ex = sorted(((v, k) for k, v in means.items() if k.startswith("Exclusive/GameThread/")), reverse=True)[:25]
for v, k in ex:
    print("%-60s %.3f" % (k.replace("Exclusive/GameThread/", "GT/"), v))
