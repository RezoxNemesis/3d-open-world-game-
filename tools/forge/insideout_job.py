"""OREZ Forge · inside-out build of a finished Object Mode vehicle, in stages:
    1 skeleton + cabin + measured shell        forge_insideout.py
    2 clean shell, doors, windows, bonnet, boot, hinges, lamps, symmetry   forge_cleanshell.py
    3 interior parts (seats, dash, steering wheel, wheels) + clearance test   forge_assemble.py
    4 colour (and what you keep fixing, learned)                            adjust.py / learn.py
    5 score card                                                           scorecard.py
    python insideout_job.py <job dir> [--from skeleton|shell|interior|colour|score] [--resume]
Each stage's result is kept (game_after_<stage>/), so a later stage can be redone alone (--from) and a failed run
continues where it stopped (--resume). Every full run keeps the previous previews in stages/history/<time>/.
Each stage's preview is written to <job>/stages/NN_name.glb and announced as 'STAGE n label path'."""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
STEPS = ["skeleton", "shell", "interior", "colour", "score"]
job = sys.argv[1]
start = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "skeleton"
rep = json.load(open(os.path.join(job, "object_report.json")))
name = rep["name"]
if rep.get("category") != "car":
    sys.exit("the inside-out build is for vehicles for now")
gdir = os.path.join(job, "game")
src = os.path.join(job, "game_before_insideout")
LOG = os.path.join(job, "build.json")
build = json.load(open(LOG)) if os.path.isfile(LOG) else {"runs": []}
if "--resume" in sys.argv and build.get("failed_at") in STEPS:
    start = build["failed_at"]
if start not in STEPS:
    sys.exit("unknown stage " + start)


def snap(step):
    d = os.path.join(job, "game_after_" + step)
    if os.path.isdir(d): shutil.rmtree(d)
    shutil.copytree(gdir, d)


def restore(step):
    d = os.path.join(job, "game_after_" + step)
    if not os.path.isdir(d):
        return False
    for f in os.listdir(gdir): os.remove(os.path.join(gdir, f))
    for f in os.listdir(d): shutil.copy2(os.path.join(d, f), os.path.join(gdir, f))
    return True


def mark(step, ok, note=""):
    build.setdefault("steps", {})[step] = {"ok": ok, "t": int(time.time()), "note": note}
    if not ok:
        build["failed_at"] = step
    elif build.get("failed_at") == step:
        build.pop("failed_at", None)
    json.dump(build, open(LOG, "w"), indent=1)


def run(script, args, prefixes, ok_word):
    p = subprocess.Popen([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, script), "--"] + args,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    ok = False; tail = []
    for line in p.stdout:
        tail = (tail + [line.rstrip()])[-12:]
        if line.startswith(prefixes) or line.startswith(("Traceback", "  File")):
            print(line.rstrip(), flush=True)
        if line.startswith(ok_word):
            ok = True
    p.wait()
    return ok, "\n".join(tail)


stages = os.path.join(job, "stages"); os.makedirs(stages, exist_ok=True)
i0 = STEPS.index(start)
if i0 == 0:
    # a full run: the old previews are kept as a version, the build starts from the measured shell
    old = [f for f in os.listdir(stages) if f.endswith(".glb")]
    if old:
        hv = os.path.join(stages, "history", time.strftime("%Y%m%d-%H%M%S")); os.makedirs(hv, exist_ok=True)
        for f in old: shutil.move(os.path.join(stages, f), os.path.join(hv, f))
    if not os.path.isdir(src):
        base = os.path.join(job, "game_before_parts")
        shutil.copytree(base if os.path.isdir(base) else gdir, src)
    for f in os.listdir(src):
        shutil.copy2(os.path.join(src, f), os.path.join(gdir, f))
    for old_ in ("game_original", "adjust.json"):     # earlier adjustments were made on the old build
        pth = os.path.join(job, old_)
        if os.path.isdir(pth): shutil.rmtree(pth)
        elif os.path.isfile(pth): os.remove(pth)
else:
    if not restore(STEPS[i0 - 1]):
        print(f"no saved result before the {start} stage; building from the start", flush=True)
        i0 = 0
        os.execv(sys.executable, [sys.executable, __file__, job])
    print(f"redoing from the {start} stage (earlier stages kept)", flush=True)
build["runs"].append({"t": int(time.time()), "from": STEPS[i0]})
env = dict(os.environ, FORGE_STAGES=stages)
blender = shutil.which("blender") or "/usr/bin/blender"

for step in STEPS[i0:]:
    if step == "skeleton":
        ok, tail = run("forge_insideout.py", [gdir, name], ("STAGE", "IO skeleton", "IO door", "IO hollowed", "IO visible"), "INSIDEOUT OK")
        if not ok:
            mark(step, False, tail); sys.exit("skeleton/cabin stage failed:\n" + tail)
    elif step == "shell":
        # the outside is the generator's own surface, untouched; Forge cuts the doors, windows, bonnet and boot,
        # clears the cabin and bay, adds hinges and lamps. FORGE_SHELL=processed keeps the old processed skin.
        if os.environ.get("FORGE_SHELL", "clean") == "clean" and os.path.isfile(os.path.join(job, "model.glb")):
            import install_raw
            raw, iou = install_raw.place(job, os.path.join(src, name + "_body.glb"))
            rp = os.path.join(job, "object", "raw_placed.glb"); raw.save(rp)
            print("clean shell: generator surface placed (silhouette match %.3f)" % iou, flush=True)
            ok, tail = run("forge_cleanshell.py", [gdir, name, rp], ("STAGE", "CS"), "CLEANSHELL OK")
            if not ok:
                mark(step, False, tail); sys.exit("clean-shell stage failed:\n" + tail)
    elif step == "interior":
        # parts from this job's parts sheet; without one, the shared parts library (parts made for earlier vehicles)
        pdir = os.path.join(job, "parts")
        lib = os.path.expanduser("~/Applications/OrezForge/library/car")
        have = os.path.isdir(pdir) and any(f.endswith(".glb") for f in os.listdir(pdir))
        if not have and os.path.isdir(lib) and any(f.endswith(".glb") for f in os.listdir(lib)):
            pdir = lib; have = True
            print("interior: no parts sheet for this vehicle - using the parts library (" +
                  ", ".join(sorted(f[:-4] for f in os.listdir(lib) if f.endswith(".glb"))) + ")", flush=True)
        if have:
            ok, tail = run("forge_assemble.py", [gdir, name, pdir], ("STAGE", "ASM", "ASSEMBLE"), "ASSEMBLE OK")
            if not ok:
                mark(step, False, tail); sys.exit("interior stage failed:\n" + tail)
            if pdir != lib:      # this vehicle's parts join the library for vehicles without a parts sheet
                os.makedirs(lib, exist_ok=True)
                for f in os.listdir(pdir):
                    if f.endswith(".glb"):
                        shutil.copy2(os.path.join(pdir, f), os.path.join(lib, f))
                print("parts library updated:", ", ".join(sorted(f[:-4] for f in os.listdir(pdir) if f.endswith(".glb"))), flush=True)
        else:
            print("interior: no parts (no parts sheet and an empty library) - the cabin stays an empty tub", flush=True)
    elif step == "colour":
        try:
            import adjust, learn
            clean = os.path.isfile(os.path.join(job, "object", "raw_placed.glb")) and os.environ.get("FORGE_SHELL", "clean") == "clean"
            rec = {} if clean else adjust.paint_match(job)        # the clean shell keeps the generator's own colours
            lrec, why = learn.suggest(rep.get("category", "car"))
            if lrec:
                for k, v in lrec.items():
                    if k == "materials":
                        for mk, mv in v.items(): rec.setdefault("materials", {}).setdefault(mk, {}).update(mv)
                    else:
                        rec.setdefault(k, v)
                print("learned from your fixes:", why, flush=True)
            if rec:
                adjust.apply(job, rec)
                print("colour/finish applied:", json.dumps(rec), flush=True)
            else:
                print("colour matches the sheet", flush=True)
        except Exception as e:
            print("colour step skipped:", e, flush=True)
    elif step == "score":
        r = subprocess.run([sys.executable, os.path.join(HERE, "scorecard.py"), job], capture_output=True, text=True)
        print(r.stdout.rstrip(), flush=True)
    snap(step); mark(step, True)
print("inside-out build done for", name)
