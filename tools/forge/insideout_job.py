"""OREZ Forge · inside-out rebuild of a finished Object Mode vehicle (skeleton → cabin → shell → moving parts).
    python insideout_job.py <job dir>
Each stage is written to <job>/stages/NN_name.glb and announced as 'STAGE n label path' for the app's viewer.
Starts from the first shell-only result (kept in game_before_insideout/), so it can be run again safely."""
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
    sys.exit("the inside-out build is for vehicles for now")
gdir = os.path.join(job, "game")
src = os.path.join(job, "game_before_insideout")
if not os.path.isdir(src):
    base = os.path.join(job, "game_before_parts")
    shutil.copytree(base if os.path.isdir(base) else gdir, src)
for f in os.listdir(src):            # always rebuild from the clean shell
    shutil.copy2(os.path.join(src, f), os.path.join(gdir, f))
for old in ("game_original", "adjust.json"):     # earlier adjustments were made on the old build
    pth = os.path.join(job, old)
    if os.path.isdir(pth): shutil.rmtree(pth)
    elif os.path.isfile(pth): os.remove(pth)
stages = os.path.join(job, "stages"); os.makedirs(stages, exist_ok=True)
env = dict(os.environ, FORGE_STAGES=stages)
blender = shutil.which("blender") or "/usr/bin/blender"
p = subprocess.Popen([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "forge_insideout.py"), "--", gdir, name],
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
ok = False
for line in p.stdout:
    if line.startswith(("STAGE", "IO skeleton", "IO door", "IO hollowed", "IO visible")):
        print(line.rstrip(), flush=True)
    if line.startswith("INSIDEOUT OK"):
        ok = True
p.wait()
if not ok:
    sys.exit("inside-out build failed")
# ---- clean shell (default): the outside becomes the generator's own surface, untouched; Forge only cuts the
# doors, clears the cabin and takes out the generated wheels. FORGE_SHELL=processed keeps the old processed skin.
clean = os.environ.get("FORGE_SHELL", "clean") == "clean" and os.path.isfile(os.path.join(job, "model.glb"))
if clean:
    sys.path.insert(0, HERE)
    import install_raw
    raw, iou = install_raw.place(job, os.path.join(src, name + "_body.glb"))
    rp = os.path.join(job, "object", "raw_placed.glb"); raw.save(rp)
    print("clean shell: generator surface placed (silhouette match %.3f)" % iou, flush=True)
    p = subprocess.Popen([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "forge_cleanshell.py"), "--", gdir, name, rp],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    ok = False
    for line in p.stdout:
        if line.startswith(("STAGE", "CS", "Traceback", "  File", "Error")) or "Error" in line:
            print(line.rstrip(), flush=True)
        if line.startswith("CLEANSHELL OK"):
            ok = True
    p.wait()
    if not ok:
        sys.exit("clean-shell build failed")
if os.path.isdir(os.path.join(job, "parts")) and any(f.endswith(".glb") for f in os.listdir(os.path.join(job, "parts"))):
    p = subprocess.Popen([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "forge_assemble.py"), "--", gdir, name,
                          os.path.join(job, "parts")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    for line in p.stdout:
        if line.startswith(("STAGE", "ASM", "ASSEMBLE")):
            print(line.rstrip(), flush=True)
    p.wait()
# ---- colour check: the paint against the sheet's body colour, corrected on the paint only
sys.path.insert(0, HERE)
try:
    import adjust
    rec = {} if clean else adjust.paint_match(job)        # the clean shell keeps the generator's own colours
    if rec:
        adjust.apply(job, rec)
        print("colour corrected to the sheet:", json.dumps(rec), flush=True)
    else:
        print("colour matches the sheet", flush=True)
except Exception as e:
    print("colour check skipped:", e, flush=True)
print("inside-out build done for", name)
