"""OREZ Forge · put the generated parts (parts/<part>.glb) into a finished Object Mode job's game files.
    python assemble_job.py <job dir>
Works on the untouched originals (game_original/ when the model was adjusted) and then re-applies the adjustment,
so wheels, seats and the dashboard follow any size / direction / colour change."""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
job = sys.argv[1]
rep = json.load(open(os.path.join(job, "object_report.json")))
name = rep["name"]
if rep.get("category") != "car":
    sys.exit("parts assembly is for vehicles for now (this is a %s)" % rep.get("category"))
gdir = os.path.join(job, "game_original") if os.path.isdir(os.path.join(job, "game_original")) else os.path.join(job, "game")
pdir = os.path.join(job, "parts")
bak = os.path.join(job, "game_before_parts")
if not os.path.isdir(bak):
    shutil.copytree(gdir, bak)          # the shell-only result, in case the parts are worse
blender = shutil.which("blender") or "/usr/bin/blender"
r = subprocess.run([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "forge_assemble.py"), "--", gdir, name, pdir],
                   capture_output=True, text=True, timeout=1800)
for l in r.stdout.splitlines():
    if l.startswith(("ASM", "ASSEMBLE")):
        print(l)
if "ASSEMBLE OK" not in r.stdout:
    print(r.stdout[-1500:], r.stderr[-1500:])
    sys.exit("assembly failed")
if gdir.endswith("game_original") and os.path.isfile(os.path.join(job, "adjust.json")):
    sys.path.insert(0, HERE)
    import adjust
    rec = json.load(open(os.path.join(job, "adjust.json")))
    rec.pop("result", None)
    adjust.apply(job, rec)
print("assembled parts into", name)
