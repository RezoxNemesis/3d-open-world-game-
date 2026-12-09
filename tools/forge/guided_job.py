"""OREZ Forge Guided Mode job (app side, plain Python).

  python3 guided_job.py <folder>
folder/guided.json: {"name": "taxi", "asset": "/path/asset.blend|.glb",
                     "refs": [{"name": "side", "image": "/path/pic.png", "crop": [x0,y0,x1,y1], "view": "side"}]}
1. cuts every reference picture out with OREZ Forge's own BiRefNet (trellis-cli --bg-only)
2. runs guided.py inside Blender on the asset (inspect, camera fit, outline compare, overlays)
Progress lines: GUIDED_STEP n text / GUIDED_STAGE path / GUIDED_DONE report.json
"""
import json, os, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
ROOT = os.path.dirname(APP)
RT = os.path.join(ROOT, "runtime")
MODELS = os.path.join(ROOT, "models")


def blender_cmd():
    for c in ("blender", "/snap/bin/blender"):
        if subprocess.run(["which", c], capture_output=True).returncode == 0:
            return [c]
    return ["flatpak", "run", "org.blender.Blender"]


def main(folder):
    g = json.load(open(os.path.join(folder, "guided.json")))
    cut = os.path.join(folder, "cutouts")
    os.makedirs(cut, exist_ok=True)
    refs = []
    for r in g["refs"]:
        if r.get("view") in ("interior", "cockpit", "detail"):
            refs.append(dict(r)); continue
        print("GUIDED_STEP 0 Cutting out reference picture '%s'" % r["name"], flush=True)
        src = os.path.join(cut, r["name"] + ".png")
        im = Image.open(r["image"]).convert("RGB")
        if r.get("crop"):
            im = im.crop(tuple(r["crop"]))
        im.save(src)
        env = dict(os.environ, LD_LIBRARY_PATH=RT)
        subprocess.run([os.path.join(RT, "trellis-cli"), "--image", src, "--output", os.path.join(cut, r["name"] + ".glb"),
                        "-m", MODELS, "--bg-only", "--dump-bg"], env=env, capture_output=True)
        co = os.path.join(cut, r["name"] + "_cutout.png")
        refs.append(dict(r, image=co if os.path.isfile(co) else src, cutout=os.path.isfile(co), crop=None))
    args = {"out": folder, "refs": refs, "improve": g.get("improve", ["reshape", "project"]),
            "reshape_rounds": g.get("reshape_rounds", 3)}
    aj = os.path.join(folder, "guided_args.json")
    json.dump(args, open(aj, "w"), indent=1)
    p = subprocess.Popen(blender_cmd() + ["-b", g["asset"], "--python", os.path.join(HERE, "guided.py"), "--", aj],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        if line.startswith(("GUIDED_", "Traceback", "  File", "Error")):
            print(line.rstrip(), flush=True)
    p.wait()
    rp = os.path.join(folder, "guided_report.json")
    if p.returncode == 0 and os.path.isfile(rp):
        print("GUIDED_DONE " + rp, flush=True)
    else:
        print("GUIDED_FAIL blender exit %s" % p.returncode, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
