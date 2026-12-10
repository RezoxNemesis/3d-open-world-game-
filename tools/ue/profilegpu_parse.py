"""Summarise ProfileGPU tables in an Unreal log: total GPU time and passes above a threshold (inclusive ms).
python3 profilegpu_parse.py <log> [min_ms]"""
import re, sys
th = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
tables, cur = [], None
for line in open(sys.argv[1], errors="ignore"):
    if "ShowLeafEvents" in line:
        cur = []; tables.append(cur); continue
    if cur is None or "┃" not in line:
        continue
    parts = line.rstrip("\n").split("┃")
    if len(parts) < 4:
        continue
    m = re.findall(r"([\d.]+) ms", parts[2])
    if not m:
        continue
    name = parts[3] if len(parts) > 3 else ""
    depth = len(name) - len(name.lstrip(" │├└─"))
    cur.append((float(m[-1]), depth, name.strip(" │├└─")))
for k, t in enumerate(tables):
    print("== profile %d  total %.2f ms" % (k, t[0][0] if t else 0))
    for ms, d, n in t[1:]:
        if ms >= th and d <= 14:
            print("  %6.2f %s%s" % (ms, " " * (d // 2), n[:70]))
