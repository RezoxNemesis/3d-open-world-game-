"""Runs OREZ Forge's no-Blender finishing tools one after another in the background:
adjust (size, direction, colour, shine) and install into Lumen City."""
from __future__ import annotations

import json
import os
import sys
import time

from PySide6.QtCore import QObject, QProcess, Signal

APP_DIR = os.path.dirname(os.path.abspath(__file__))
OM = os.path.join(APP_DIR, "objectmode")
ADJUST_KEYS = ("length", "width", "height", "scale", "keep_proportions", "yaw", "pitch", "roll", "ground", "center",
               "brightness", "contrast", "saturation", "gamma", "hue", "tint", "tint_strength", "select_hue",
               "roughness", "metallic", "emissive", "materials", "text", "reset")


def spec_from_request(job_folder: str) -> tuple[dict, str | None]:
    """What a sheet's sidecar (name.sheet.json) asks for after the model is made: an adjust recipe and an install target.
    length/height in the sidecar already set the true size while fitting; width, direction, colour and
    a plain-English "describe" are applied afterwards."""
    p = os.path.join(job_folder, "request.json")
    if not os.path.isfile(p):
        return {}, None
    try:
        meta = json.load(open(p))
    except Exception:
        return {}, None
    rec = dict(meta.get("adjust") or {})
    for k in ADJUST_KEYS:
        if k in meta and k not in ("length", "height"):
            rec.setdefault(k, meta[k])
    if meta.get("describe"):
        rec.setdefault("text", meta["describe"])
    if "width" in rec:                     # width with a fitted length/height: stretch only that axis
        rec.setdefault("keep_proportions", False)
        for k in ("length", "height"):
            if meta.get(k):
                rec.setdefault(k, meta[k])
    inst = meta.get("install")
    target = None
    if inst:
        target = inst if isinstance(inst, str) else (meta.get("name") or "")
    return rec, target


class ToolRun(QObject):
    """A small queue of (label, argv) steps; each job's steps run in order, one process at a time."""
    message = Signal(str, bool)       # text, ok
    log = Signal(str)
    finished = Signal(str, bool)      # job folder, ok

    def __init__(self, parent=None):
        super().__init__(parent)
        self.queue: list[tuple[str, list[tuple[str, list[str]]]]] = []
        self.proc: QProcess | None = None
        self.cur = None
        self.out = ""

    def busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def post(self, job_folder: str, recipe: dict | None, install: str | None, assemble: bool = False):
        steps = []
        if assemble:
            steps.append(("Assembling parts", [os.path.join(OM, "assemble_job.py"), job_folder]))
        if recipe:
            rf = os.path.join(job_folder, f"adjust_request_{int(time.time())}.json")
            json.dump(recipe, open(rf, "w"), indent=1)
            steps.append(("Adjusting", [os.path.join(OM, "adjust.py"), job_folder, rf]))
        if install is not None:
            args = [os.path.join(OM, "install_to_game.py"), job_folder] + ([install] if install else [])
            steps.append(("Installing into Lumen City", args))
        if steps:
            self.queue.append((job_folder, steps))
            self._next()

    def _next(self):
        if self.busy():
            return
        if self.cur is None:
            if not self.queue:
                return
            self.cur = [self.queue[0][0], list(self.queue[0][1]), True]
            self.queue.pop(0)
        folder, steps, ok = self.cur
        if not steps:
            self.cur = None
            self.finished.emit(folder, ok)
            self._next()
            return
        label, args = steps.pop(0)
        self.out = ""
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(lambda code, _s, label=label: self._done(label, code))
        self.log.emit(f"── {label}: {os.path.basename(folder)}")
        self.proc.start(sys.executable, ["-u"] + args)

    def _read(self):
        t = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self.out += t
        for line in t.splitlines():
            if line.strip():
                self.log.emit("── tools: " + line[:300])

    def _done(self, label, code):
        lines = [l for l in self.out.strip().splitlines() if l.strip()]
        text = (lines[-1] if lines else "") if code == 0 else ((lines[-1] if lines else "failed")[:200])
        if code == 0 and label == "Assembling parts":
            text = " · ".join(l[4:] for l in lines if l.startswith("ASM ")) or text
        if code == 0 and label == "Adjusting":
            pick = [l for l in lines if l.startswith(("adjusted", "no material"))]
            text = " · ".join(pick) or text
        self.message.emit(f"{label} {os.path.basename(self.cur[0]).split('_', 2)[-1]}: {text}", code == 0)
        if code != 0:
            self.cur[1] = []      # don't install a model whose adjustment failed
            self.cur[2] = False
        self._next()
