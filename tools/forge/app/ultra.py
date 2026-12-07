"""Ultra detail: turn the generated model into a reference-true one (runs after generation).

Chain (each step is a separate process so the UI stays responsive):
  1. refine_prep.py      (app Python + OpenCV)  cut-outs, which picture is which, outline fit + sculpt
                                                fields, face landmarks, relief maps, region colours
  2. refine_bake.py      (Blender, background)  front render of the model's face   [if a face was found]
  3. refine_prep.py      --lock                 face lock (picture features -> model features)
  4. refine_bake.py      (Blender, background)  sculpt, multi-picture projection, 4K/8K texture, relief
                                                normal map, prompt edits, mouth interior + jaw rig,
                                                GLB + .blend + previews + evaluation renders
  5. forge_score.py      (app Python + OpenCV)  match score against the pictures + report sheet
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import QObject, QProcess, Signal

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
PREP = os.path.join(APP_DIR, "refine_prep.py")
BAKE = os.path.join(APP_DIR, "refine_bake.py")
SCORE = os.path.join(APP_DIR, "forge_score.py")
DEPS = ["opencv-python-headless", "trimesh", "numpy"]


def find_blender() -> list[str] | None:
    p = shutil.which("blender")
    if p:
        return [p]
    cands = ["/snap/bin/blender", os.path.expanduser("~/Applications/blender/blender")]
    for pat in ("~/Applications/blender*/blender", "~/blender*/blender", "/opt/blender*/blender", "~/Applications/Blender*/blender"):
        cands += sorted(glob.glob(os.path.expanduser(pat)), reverse=True)
    for p in cands:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return [p]
    if shutil.which("flatpak"):
        try:
            if subprocess.run(["flatpak", "info", "org.blender.Blender"], capture_output=True, timeout=5).returncode == 0:
                return ["flatpak", "run", "org.blender.Blender"]
        except Exception:
            pass
    return None


def deps_ok() -> bool:
    try:
        r = subprocess.run([sys.executable, "-c", "import cv2, trimesh, numpy"], capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


class Ultra(QObject):
    stage = Signal(int, int, str)      # index, total, label
    log = Signal(str)
    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc: QProcess | None = None
        self.queue: list[tuple[str, list[str], str]] = []
        self.total = 4
        self.idx = 0
        self.job_dir = ""
        self.cancelled = False

    # ------------------------------------------------------------------ public
    def start(self, job_dir: str, glb: str, body: str, extras=None, size: int = 4096, height: float = 0.0,
              prompt: str = ""):
        """extras: [(path, role)] more pictures of the same subject; prompt: plain-English instructions."""
        self.cancelled = False
        self.job_dir = job_dir
        if isinstance(extras, str):                 # old call style: a single face close-up
            extras = [(extras, "face")]
        self.glb, self.body, self.extras, self.size, self.height = glb, body, list(extras or []), size, height
        self.prompt = prompt or ""
        self.work = os.path.join(job_dir, "ultra_work")
        os.makedirs(self.work, exist_ok=True)
        # prompt -> edits (size / height in the prompt win over the settings)
        self.parsed = {"edits": {}, "understood": [], "not_understood": []}
        if self.prompt.strip():
            try:
                sys.path.insert(0, APP_DIR)
                from forge_prompt import parse
                self.parsed = parse(self.prompt)
            except Exception as e:                  # never block the job over the prompt
                self.log.emit(f"── ultra: prompt not read ({e})")
        ed = self.parsed["edits"]
        if ed.get("size"):
            self.size = int(ed["size"])
        if ed.get("height"):
            self.height = float(ed["height"])
        with open(os.path.join(self.work, "edits.json"), "w") as f:
            json.dump(ed, f, indent=1)
        if self.parsed["understood"]:
            self.log.emit("── ultra: instructions understood: " + "; ".join(self.parsed["understood"]))
        if self.parsed["not_understood"]:
            self.log.emit("── ultra: not understood (ignored): " + "; ".join(self.parsed["not_understood"]))
        self.blender = find_blender()
        if not self.blender:
            self.failed.emit("Ultra detail needs Blender, and Blender was not found on this PC.")
            return
        self.idx = 0
        self.queue = []
        if not deps_ok():
            uv = os.path.join(ROOT, "tools", "uv")
            if os.path.isfile(uv):
                self.total = 6
                self._run("Setting up Ultra detail (one time, ~70 MB)", uv,
                          ["pip", "install", "--python", sys.executable] + DEPS, self._after_deps)
                return
            self.failed.emit("Ultra detail needs OpenCV; run the installer again to add it.")
            return
        self.total = 5
        self._prep()

    def cancel(self):
        self.cancelled = True
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()

    def busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    # ------------------------------------------------------------------ steps
    def _after_deps(self, ok: bool):
        if not ok or not deps_ok():
            self.failed.emit("Could not install OpenCV for Ultra detail (check the internet connection).")
            return
        self._prep()

    def _prep(self):
        args = [PREP, "--glb", self.glb, "--view", f"front={self.body}", "--out", self.work]
        for path, role in self.extras:
            args += ["--view", f"{role or 'auto'}={path}"]
        sc = self.parsed["edits"].get("sculpt")
        if sc is not None:
            args += ["--sculpt", str(sc)]
        n = 1 + len(self.extras)
        self._run(f"Reading your {n} picture{'s' if n > 1 else ''} and fitting the model's outline",
                  sys.executable, args, self._after_prep)

    def _after_prep(self, ok: bool):
        if not ok:
            return self._fail("Could not line the model up with the picture.")
        prep = self._prep_json()
        for w in prep.get("warnings", []):
            self.log.emit("── ultra: " + w)
        if prep.get("body_face"):
            front = os.path.join(self.work, "front_face.png")
            self._blender("Finding the model's own face", ["--glb", self.glb, "--prep", self._prep_path(),
                                                           "--out", self.work, "--render-front", front],
                          lambda ok: self._lock(ok, front))
        else:
            self.idx += 2
            self._bake(True)

    def _lock(self, ok: bool, front: str):
        if not ok:          # lock is an extra: continue without it
            self.idx += 1
            return self._bake(True)
        self._run("Locking the face onto the model", sys.executable,
                  [PREP, "--lock", front, "--prep", self._prep_path()], self._bake)

    def _bake(self, ok: bool):
        args = ["--glb", self.glb, "--prep", self._prep_path(), "--out", self.job_dir,
                "--name", "model_ultra", "--size", str(self.size), "--previews", "--eval",
                "--edits", os.path.join(self.work, "edits.json")]
        if self.height > 0:
            args += ["--height", str(self.height)]
        self._blender("Sculpting, painting and building the mouth", args, self._after_bake)

    def _after_bake(self, ok: bool):
        out = os.path.join(self.job_dir, "model_ultra.glb")
        if not ok or not os.path.isfile(out):
            return self._fail("Painting the pictures onto the model failed.")
        self._run("Scoring the match against your pictures", sys.executable,
                  [SCORE, "--prep", self._prep_path(), "--eval", os.path.join(self.job_dir, "eval"),
                   "--out", self.job_dir], self._after_score)

    def _after_score(self, ok: bool):
        rep = {}
        try:
            rep = json.load(open(os.path.join(self.job_dir, "ultra_report.json")))
        except Exception:
            pass
        prep = self._prep_json()
        views = prep.get("views", [])
        rep["fit_iou"] = prep.get("fit_iou")
        rep["face_used"] = any(v.get("role") == "face" and v.get("kind") == "close" for v in views)
        rep["face_lock"] = bool(prep.get("face_lock"))
        rep["pictures_used"] = sum(1 for v in views if v.get("kind") in ("full", "close", "anatomy"))
        rep["roles"] = [v.get("role") for v in views]
        rep["notes"] = [prep[k] for k in ("face_warning", "face_lock_note") if prep.get(k)]
        rep["notes"] += [w for w in prep.get("warnings", []) if "skipped" in w]
        if self.parsed["not_understood"]:
            rep["notes"].append("Instructions not understood: " + "; ".join(self.parsed["not_understood"]))
        rep["prompt"] = {"text": self.prompt, **{k: self.parsed[k] for k in ("understood", "not_understood")}}
        try:
            sc = json.load(open(os.path.join(self.job_dir, "score.json")))
            rep["match_score"] = sc.get("match_score")
            rep["subscores"] = sc.get("subscores")
        except Exception:
            pass                                       # the score is a bonus; the model is done
        self.done.emit(rep)

    # ------------------------------------------------------------------ helpers
    def _prep_path(self):
        return os.path.join(self.work, "prep.json")

    def _prep_json(self) -> dict:
        try:
            return json.load(open(self._prep_path()))
        except Exception:
            return {}

    def _fail(self, msg):
        if not self.cancelled:
            self.failed.emit(msg + " See the engine log for details.")

    def _blender(self, label, args, then):
        self._run(label, self.blender[0], self.blender[1:] + ["-b", "--factory-startup", "--python", BAKE, "--"] + args, then)

    def _run(self, label, program, args, then):
        if self.cancelled:
            return
        self.idx += 1
        self.stage.emit(self.idx, self.total, label)
        self.log.emit(f"── ultra: {os.path.basename(program)} {' '.join(os.path.basename(a) if os.sep in a else a for a in args[:6])} …")
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.setWorkingDirectory(self.job_dir)
        buf = {"s": ""}

        def read():
            buf["s"] += bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            while "\n" in buf["s"]:
                line, buf["s"] = buf["s"].split("\n", 1)
                line = line.rstrip()
                if line and ("[ultra]" in line or "Error" in line or "Traceback" in line or "error" in line.lower()[:20]):
                    self.log.emit(line)

        def fin(code, status):
            read()
            self.proc = None
            p.deleteLater()
            if self.cancelled:
                return
            then(code == 0 and status == QProcess.NormalExit)
        def err(e):
            if e == QProcess.FailedToStart:
                self.proc = None
                self.log.emit(f"── ultra: could not start {program}")
                if not self.cancelled:
                    then(False)
        p.readyReadStandardOutput.connect(read)
        p.finished.connect(fin)
        p.errorOccurred.connect(err)
        self.proc = p
        p.start(program, args)
