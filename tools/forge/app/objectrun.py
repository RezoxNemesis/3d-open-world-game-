"""Object Mode (props, vehicles, ...): after TRELLIS made model.glb from the best 3/4 view, make it game/film ready:
measure the views, turn + true size + ground + colour match (AI shape and texture kept), materials, separate parts,
hinges + light groups (rig), cabin, decimation, previews and a report.  Runs app/objectmode/run_object.py."""
from __future__ import annotations

import json
import os
import sys

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

APP_DIR = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(APP_DIR, "objectmode", "run_object.py")
STEPS = [("measure:", "Measuring the views"), ("registered", "Turning + real size + colour match"),
         ("classes", "Materials, parts and rig"), ("OBJECT DONE", "Previews and report")]


class ObjectRun(QObject):
    stage = Signal(int, int, str)
    log = Signal(str)
    done = Signal(dict)
    failed = Signal(str)
    stagePreview = Signal(str, str)      # label, glb path

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc: QProcess | None = None
        self.buf = ""
        self.job_dir = ""
        self.report = {}

    def busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def cancel(self):
        if self.busy():
            self.proc.kill()

    def start(self, job_dir: str, category: str = "auto", length: float = 0.0, height: float = 0.0, env: dict | None = None):
        self.job_dir = job_dir
        self.buf = ""
        if not os.path.isfile(os.path.join(job_dir, "views", "boxes.json")):
            self.failed.emit("Object Mode needs the reference views (drop a sheet as name.sheet.png or a folder of photos).")
            return
        args = [RUN, "finish", job_dir, "--category", category or "auto"]
        if length:
            args += ["--length", str(length)]
        if height:
            args += ["--height", str(height)]
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        if env:
            pe = QProcessEnvironment.systemEnvironment()
            for k, v in env.items():
                pe.insert(k, str(v))
            self.proc.setProcessEnvironment(pe)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.stage.emit(0, len(STEPS), STEPS[0][1])
        self.proc.start(sys.executable, ["-u"] + args)

    def _read(self):
        t = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self.buf += t
        for line in t.splitlines():
            if line.strip():
                self.log.emit("── object: " + line[:300])
            if line.startswith("STAGE "):
                bits = line.split(" ", 2)
                if len(bits) == 3 and " " in bits[2]:
                    label, path = bits[2].rsplit(" ", 1)
                    self.stagePreview.emit(label, path)
            for i, (key, label) in enumerate(STEPS):
                if key in line:
                    self.stage.emit(min(i + 1, len(STEPS) - 1), len(STEPS), STEPS[min(i + 1, len(STEPS) - 1)][1])

    def _finished(self, code, _status):
        rp = os.path.join(self.job_dir, "object_report.json")
        if code == 0 and os.path.isfile(rp):
            try:
                self.report = json.load(open(rp))
            except Exception:
                self.report = {}
            self.done.emit(self.report)
        else:
            self.failed.emit((self.buf.strip().splitlines() or ["Object Mode failed"])[-1][:300])
