#!/usr/bin/env python3
"""OREZ Forge — turn a picture into a textured 3D model, fully offline on your own GPU.

Engine: trellis.cpp (MIT) running Microsoft TRELLIS.2 (MIT) weights. Viewer: Google model-viewer (Apache-2.0).
Ultra (v3): several pictures of the same subject + plain-English instructions -> sculpted, reference-painted
model with relief detail, mouth interior (teeth, gums, tongue), jaw rig and a match score.
"""
from __future__ import annotations

import base64
import functools
import glob
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
sys.path.insert(0, APP_DIR)

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--ignore-gpu-blocklist")

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout, QWidget)

try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    HAVE_WEB = True
except Exception:  # pragma: no cover
    HAVE_WEB = False

from engine import Engine, gpu_info, STAGE_NAMES
from jobs import (BG, DETAIL, ENGINES, IMAGE_EXTS, PICTURE_ROLES, QUALITY, USE, Inbox, Job, Library, Runner,
                  normalize_settings, set_extras)
from forge_prompt import parse as parse_prompt
from ultra import find_blender as find_blender_bin
from downloads import Pixal3DDownload
from style import QSS

DATA_DIR = os.path.join(ROOT, "data")
ASSETS_DIR = os.path.join(ROOT, "assets")
INBOX_DIR = os.path.join(ROOT, "inbox")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
VERSION = "5.0.0"
WHATS_NEW = ("<b>What's new in OREZ Forge 5.0</b><br><br>"
             "• <b>Sheet check first:</b> before anything is made, the sheet is checked for views at different sizes, "
             "a copied back view, shadows, see-through windows, a busy background and colours that disagree.<br>"
             "• <b>The car looks like the generator made it:</b> the outside is the generated surface, untouched; Forge "
             "only cuts what moves and fills what is hidden.<br>"
             "• <b>Everything that opens, on real joints:</b> doors on hinges with an edge, a door card and an armrest; "
             "side windows that slide down into the doors; a bonnet and a boot lid on gooseneck hinges, all found on the "
             "car by Forge's own rules. Under the bonnet a fitted engine bay, in the boot a carpeted floor.<br>"
             "• <b>Lamps that light:</b> headlights, tail lights and indicators found by colour and made glowing parts.<br>"
             "• <b>Checks while building:</b> complete (nothing missing from any view), symmetric (a lopsided car is "
             "repaired from its good half), cabin clearance (seats under the roof, room for the driver).<br>"
             "• <b>Score card:</b> every build ends with a grade and what to fix; measurements are shown under the viewer.<br>"
             "• <b>Redo only what failed:</b> select a stage under the viewer and ↻ Redo rebuilds from there; a failed "
             "build continues where it stopped; every run keeps its previous stage previews.<br>"
             "• <b>Learns from you:</b> approvals and fixes are remembered; a fix you keep making is built in next time.<br>"
             "• <b>Parts library:</b> wheels, seats, dashboards and steering wheels made once are reused for vehicles "
             "without a parts sheet.<br>"
             "• <b>Game-ready:</b> a light far copy for distance and collision in the vehicle's own shape.<br>"
             "• <b>Characters and trees inside out:</b> people show skeleton → body → weights → test pose; trees show "
             "trunk and branches, then the leaves as their own part, which sway in the wind in Lumen City.<br>"
             "• <b>Even out lighting:</b> type “even out the lighting” in Adjust to take baked light and shadow out of a texture.")
MAX_EXTRAS = 5


# --------------------------------------------------------------------------- helpers
def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def human_time(sec: float) -> str:
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}h {m:02d}m" if h else (f"{m}m {s:02d}s" if m else f"{s}s")


def human_bytes(n: int) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def find_blender() -> list[str] | None:
    for c in ("blender",):
        p = shutil.which(c)
        if p:
            return [p]
    for p in ["/snap/bin/blender", os.path.expanduser("~/Applications/blender/blender")] + \
             sorted(glob.glob(os.path.expanduser("~/Applications/blender*/blender")), reverse=True) + \
             sorted(glob.glob(os.path.expanduser("~/blender*/blender")), reverse=True):
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return [p]
    if shutil.which("flatpak"):
        try:
            import subprocess
            out = subprocess.run(["flatpak", "info", "org.blender.Blender"], capture_output=True, timeout=5)
            if out.returncode == 0:
                return ["flatpak", "run", "org.blender.Blender"]
        except Exception:
            pass
    return None


def _is_blank(img: QImage) -> bool:
    """True when a snapshot is (almost) one flat colour, i.e. nothing was rendered."""
    small = img.scaled(24, 24)
    cols = {small.pixelColor(x, y).name() for x in range(24) for y in range(24) if small.pixelColor(x, y).alpha() > 10}
    return len(cols) < 6


def app_icon() -> QIcon:
    for name in ("icon.png", "icon.svg"):
        p = os.path.join(APP_DIR, name)
        if os.path.isfile(p):
            return QIcon(p)
    return QIcon()


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def start_file_server(root: str) -> int:
    handler = functools.partial(_QuietHandler, directory=root)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


# --------------------------------------------------------------------------- widgets
class Card(QFrame):
    def __init__(self, title: str | None = None):
        super().__init__()
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 16)
        self.lay.setSpacing(10)
        if title:
            t = QLabel(title.upper())
            t.setObjectName("cardTitle")
            self.lay.addWidget(t)


class DropArea(QLabel):
    picked = Signal(str)

    def __init__(self, empty_text: str = "Drop a picture here\n\nor use Choose picture\n\nOne object or character, "
                                          "whole body in frame", min_h: int = 280):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(120, min_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.path: str | None = None
        self._pix: QPixmap | None = None
        self.empty_text = empty_text
        self.setText(empty_text)
        self.setWordWrap(True)

    def set_image(self, path: str | None):
        self.path = path
        if path and os.path.isfile(path):
            self._pix = QPixmap(path)
            self._rescale()
        else:
            self._pix = None
            self.setPixmap(QPixmap())
            self.setText(self.empty_text)

    def _rescale(self):
        if self._pix and not self._pix.isNull():
            self.setPixmap(self._pix.scaled(self.width() - 16, self.height() - 16, Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()

    def choose(self):
        p, _ = QFileDialog.getOpenFileName(self, "Choose a picture", os.path.expanduser("~/Pictures"),
                                           "Images (*.png *.jpg *.jpeg *.webp)")
        if p:
            self.picked.emit(p)

    def mousePressEvent(self, e):
        self.choose()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            self.setProperty("hover", True); self.style().polish(self)
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.setProperty("hover", False); self.style().polish(self)

    def dropEvent(self, e):
        self.setProperty("hover", False); self.style().polish(self)
        md = e.mimeData()
        if md.hasUrls():
            for u in md.urls():
                p = u.toLocalFile()
                if p.lower().endswith(IMAGE_EXTS):
                    self.picked.emit(p)
                    return
        if md.hasImage():
            img = QImage(md.imageData())
            tmp = os.path.join(tempfile.gettempdir(), f"orezforge-drop-{int(time.time())}.png")
            img.save(tmp)
            self.picked.emit(tmp)


ROLE_SHORT = {"auto": "auto", "face": "face", "mouth": "mouth", "back": "back", "left": "left side",
              "right": "right side", "detail": "detail"}


class PicStrip(QListWidget):
    """Extra pictures of the same subject, each with a role (auto-detected unless set)."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("strip")
        self.setViewMode(QListWidget.IconMode)
        self.setFlow(QListWidget.LeftToRight)
        self.setWrapping(False)
        self.setIconSize(QSize(58, 58))
        self.setGridSize(QSize(70, 86))
        self.setFixedHeight(100)
        self.setMovement(QListWidget.Static)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.setToolTip("More pictures of the SAME subject: face close-up, back, sides, a smile showing teeth…\n"
                        "Right-click a picture to set what it shows (Auto works out most pictures).")

    def items(self) -> list[tuple[str, str]]:
        return [(self.item(i).data(Qt.UserRole), self.item(i).data(Qt.UserRole + 1)) for i in range(self.count())]

    def set_items(self, items):
        self.clear()
        for p, r in items:
            self.add(p, r, emit=False)
        self.changed.emit()

    def add(self, path: str, role: str = "auto", emit=True):
        if self.count() >= MAX_EXTRAS or not os.path.isfile(path):
            return
        pm = QPixmap(path)
        it = QListWidgetItem(QIcon(pm.scaled(58, 58, Qt.KeepAspectRatio, Qt.SmoothTransformation)), ROLE_SHORT.get(role, role))
        it.setData(Qt.UserRole, path)
        it.setData(Qt.UserRole + 1, role)
        it.setToolTip(f"{os.path.basename(path)}\n{PICTURE_ROLES.get(role, role)}")
        self.addItem(it)
        if emit:
            self.changed.emit()

    def choose(self):
        ps, _ = QFileDialog.getOpenFileNames(self, "More pictures of the same subject", os.path.expanduser("~/Pictures"),
                                             "Images (*.png *.jpg *.jpeg *.webp)")
        for p in ps:
            self.add(p)

    def set_role(self, role):
        for it in self.selectedItems() or ([self.currentItem()] if self.currentItem() else []):
            it.setData(Qt.UserRole + 1, role)
            it.setText(ROLE_SHORT.get(role, role))
            it.setToolTip(f"{os.path.basename(it.data(Qt.UserRole))}\n{PICTURE_ROLES.get(role, role)}")
        self.changed.emit()

    def remove_selected(self):
        for it in self.selectedItems():
            self.takeItem(self.row(it))
        self.changed.emit()

    def _menu(self, pos):
        it = self.itemAt(pos)
        if it is None:
            return
        if not it.isSelected():
            self.clearSelection(); it.setSelected(True)
        m = QMenu(self)
        for k, label in PICTURE_ROLES.items():
            a = m.addAction(("✓ " if it.data(Qt.UserRole + 1) == k else "    ") + label, functools.partial(self.set_role, k))
        m.addSeparator()
        m.addAction("Remove", self.remove_selected)
        m.exec(self.mapToGlobal(pos))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith(IMAGE_EXTS):
                self.add(p)
        e.acceptProposedAction()


class PromptBox(QWidget):
    """Plain-English instructions with live 'understood' feedback."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(4)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Optional instructions, e.g.  blue eyes, mouth open 30%, dress red, 1.2 m tall, 8K")
        self.edit.setFixedHeight(54)
        self.edit.setTabChangesFocus(True)
        self.fb = QLabel(""); self.fb.setObjectName("muted"); self.fb.setWordWrap(True)
        lay.addWidget(self.edit); lay.addWidget(self.fb)
        self._t = QTimer(self); self._t.setSingleShot(True); self._t.timeout.connect(self._feedback)
        self.edit.textChanged.connect(lambda: self._t.start(350))

    def text(self) -> str:
        return self.edit.toPlainText().strip()

    def set_text(self, t: str):
        self.edit.setPlainText(t or "")
        self._feedback()

    def _feedback(self):
        r = parse_prompt(self.text())
        parts = []
        if r["understood"]:
            parts.append("✓ " + " · ".join(r["understood"]))
        if r["not_understood"]:
            parts.append("✗ not understood: " + " · ".join(r["not_understood"]))
        self.fb.setText("\n".join(parts))


class UltraDialog(QDialog):
    """Make an existing model Ultra (again) with more pictures and instructions."""

    def __init__(self, job: Job, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Make “{job.name}” Ultra")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self); lay.setSpacing(10)
        t = QLabel("Ultra paints your pictures onto the model, sculpts its outline to them, adds relief detail and "
                   "a real mouth (teeth, tongue, jaw). More pictures of the same subject = more of it true to life.")
        t.setWordWrap(True); t.setObjectName("muted"); lay.addWidget(t)
        cap = QLabel("MORE PICTURES OF THE SAME SUBJECT"); cap.setObjectName("cardTitle"); lay.addWidget(cap)
        self.strip = PicStrip(); self.strip.set_items(job.extras); lay.addWidget(self.strip)
        row = QHBoxLayout()
        b1 = QPushButton("Add pictures…"); b1.clicked.connect(self.strip.choose); row.addWidget(b1)
        b2 = QPushButton("Remove"); b2.clicked.connect(self.strip.remove_selected); row.addWidget(b2)
        row.addStretch(1); lay.addLayout(row)
        cap = QLabel("INSTRUCTIONS"); cap.setObjectName("cardTitle"); lay.addWidget(cap)
        self.prompt = PromptBox(); self.prompt.set_text(job.prompt); lay.addWidget(self.prompt)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Make Ultra")
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class AdjustDialog(QDialog):
    """Change a finished Object Mode model's size, direction, colour and shine — no Blender, no re-meshing.
    Always works from the untouched Forge output, so adjusting again never wears the model down."""

    HUE_RANGES = [("All colours", None), ("Reds", [345, 15]), ("Oranges", [15, 45]), ("Yellows", [45, 70]),
                  ("Greens", [70, 170]), ("Blues", [170, 260]), ("Purples / pinks", [260, 345])]

    def __init__(self, job: Job, info: dict, last: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Adjust “{job.name}”")
        self.setMinimumWidth(560)
        self.info = info
        lay = QVBoxLayout(self); lay.setSpacing(8)
        t = QLabel("Size and direction change one transform around the model (its shape stays exactly as Forge made it). "
                   "Colour changes only touch the part or colours you pick. Wheels, doors and lights move with the car.")
        t.setWordWrap(True); t.setObjectName("muted"); lay.addWidget(t)

        cap = QLabel("DESCRIBE IT (optional)"); cap.setObjectName("cardTitle"); lay.addWidget(cap)
        self.text = QLineEdit(); self.text.setPlaceholderText("e.g.  6.5 m long, facing back, less orange, matte, paint taxi yellow")
        self.text.setText(last.get("text", "")); lay.addWidget(self.text)

        cap = QLabel(f"SIZE  (now {info['length']:.2f} m long · {info['width']:.2f} m wide · {info['height']:.2f} m tall)")
        cap.setObjectName("cardTitle"); lay.addWidget(cap)
        g = QGridLayout(); lay.addLayout(g)

        def spin(lo, hi, step, val, dec=2, suffix=""):
            b = QDoubleSpinBox(); b.setRange(lo, hi); b.setSingleStep(step); b.setDecimals(dec); b.setValue(val)
            if suffix: b.setSuffix(suffix)
            return b
        self.length = spin(0.01, 100, 0.05, info["length"], suffix=" m")
        self.width = spin(0.01, 100, 0.05, info["width"], suffix=" m")
        self.height = spin(0.01, 100, 0.05, info["height"], suffix=" m")
        for i, (lbl, w) in enumerate((("Length", self.length), ("Width", self.width), ("Height", self.height))):
            g.addWidget(QLabel(lbl), 0, i * 2); g.addWidget(w, 0, i * 2 + 1)
        self.keep = QCheckBox("Keep proportions (recommended: change one size, the rest follows)"); self.keep.setChecked(True)
        g.addWidget(self.keep, 1, 0, 1, 6)
        self._orig = (info["length"], info["width"], info["height"])
        self.length.valueChanged.connect(lambda v: self._follow(0, v))
        self.width.valueChanged.connect(lambda v: self._follow(1, v))
        self.height.valueChanged.connect(lambda v: self._follow(2, v))
        self._busy = False

        cap = QLabel("DIRECTION"); cap.setObjectName("cardTitle"); lay.addWidget(cap)
        g2 = QGridLayout(); lay.addLayout(g2)
        self.yaw = spin(-360, 360, 90, float(last.get("yaw", 0)), 1, "°")
        self.pitch = spin(-90, 90, 1, float(last.get("pitch", 0)), 1, "°")
        self.roll = spin(-90, 90, 1, float(last.get("roll", 0)), 1, "°")
        for i, (lbl, w) in enumerate((("Turn (+ left)", self.yaw), ("Tilt", self.pitch), ("Lean", self.roll))):
            g2.addWidget(QLabel(lbl), 0, i * 2); g2.addWidget(w, 0, i * 2 + 1)
        self.center = QCheckBox("Centre it on its spot"); self.center.setChecked(bool(last.get("center", False)))
        g2.addWidget(self.center, 1, 0, 1, 6)

        cap = QLabel("COLOUR AND FINISH"); cap.setObjectName("cardTitle"); lay.addWidget(cap)
        g3 = QGridLayout(); lay.addLayout(g3)
        self.part = QComboBox(); self.part.addItem("Whole model", "")
        for n in sorted(set(info.get("materials", []))):
            if n:
                self.part.addItem(n, n)
        self.hues = QComboBox()
        for lbl, rng in self.HUE_RANGES:
            self.hues.addItem(lbl, rng)
        g3.addWidget(QLabel("Part"), 0, 0); g3.addWidget(self.part, 0, 1)
        g3.addWidget(QLabel("Only"), 0, 2); g3.addWidget(self.hues, 0, 3)
        self.bright = spin(0.2, 3, 0.05, 1.0); self.contrast = spin(0.2, 3, 0.05, 1.0); self.sat = spin(0, 3, 0.05, 1.0)
        self.hue = spin(-180, 180, 5, 0.0, 0, "°")
        for i, (lbl, w) in enumerate((("Brightness", self.bright), ("Contrast", self.contrast), ("Saturation", self.sat), ("Hue shift", self.hue))):
            g3.addWidget(QLabel(lbl), 1 + i // 2, (i % 2) * 2); g3.addWidget(w, 1 + i // 2, (i % 2) * 2 + 1)
        self.tint = QLineEdit(); self.tint.setPlaceholderText("#f5c518 (optional new colour)")
        self.tint_s = spin(0, 1, 0.05, 0.85)
        g3.addWidget(QLabel("Recolour to"), 3, 0); g3.addWidget(self.tint, 3, 1)
        g3.addWidget(QLabel("Strength"), 3, 2); g3.addWidget(self.tint_s, 3, 3)
        self.rough_on = QCheckBox("Set shine"); self.rough = spin(0, 1, 0.05, 0.7)
        self.rough.setToolTip("Roughness: 0 = mirror shiny, 0.6+ = matte (no oily shine)")
        g3.addWidget(self.rough_on, 4, 0); g3.addWidget(QLabel("Roughness"), 4, 1); g3.addWidget(self.rough, 4, 2)

        self.install = QCheckBox("Install into Lumen City after adjusting"); self.install.setChecked(True)
        lay.addWidget(self.install)
        bb = QDialogButtonBox()
        self.reset_btn = bb.addButton("Back to original", QDialogButtonBox.ResetRole)
        bb.addButton("Apply", QDialogButtonBox.AcceptRole)
        bb.addButton(QDialogButtonBox.Cancel)
        self.want_reset = False
        self.reset_btn.clicked.connect(self._reset)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _reset(self):
        self.want_reset = True
        self.accept()

    def _follow(self, axis, v):
        if self._busy or not self.keep.isChecked() or self._orig[axis] <= 0:
            return
        f = v / self._orig[axis]
        self._busy = True
        for i, w in enumerate((self.length, self.width, self.height)):
            if i != axis:
                w.setValue(self._orig[i] * f)
        self._busy = False

    def recipe(self) -> dict:
        if self.want_reset:
            return {"reset": True}
        r: dict = {}
        if self.text.text().strip():
            r["text"] = self.text.text().strip()
        changed = [k for k, w, o in (("length", self.length, self._orig[0]), ("width", self.width, self._orig[1]),
                                     ("height", self.height, self._orig[2])) if abs(w.value() - o) > 0.005]
        if changed:
            r["keep_proportions"] = self.keep.isChecked()
            if self.keep.isChecked():
                k = changed[0]; r[k] = {"length": self.length, "width": self.width, "height": self.height}[k].value()
            else:
                for k in changed:
                    r[k] = {"length": self.length, "width": self.width, "height": self.height}[k].value()
        for k, w in (("yaw", self.yaw), ("pitch", self.pitch), ("roll", self.roll)):
            if abs(w.value()) > 0.05:
                r[k] = w.value()
        if self.center.isChecked():
            r["center"] = True
        c: dict = {}
        for k, w, d in (("brightness", self.bright, 1), ("contrast", self.contrast, 1), ("saturation", self.sat, 1), ("hue", self.hue, 0)):
            if abs(w.value() - d) > 0.005:
                c[k] = w.value()
        tint = self.tint.text().strip()
        if re.fullmatch(r"#?[0-9a-fA-F]{6}", tint):
            c["tint"] = "#" + tint.lstrip("#"); c["tint_strength"] = self.tint_s.value()
        if c and self.hues.currentData():
            c["select_hue"] = self.hues.currentData()
        if self.rough_on.isChecked():
            c["roughness"] = self.rough.value()
        if c:
            part = self.part.currentData()
            if part:
                r["materials"] = {part: c}
            else:
                r.update(c)
        return r


class Viewer(QWidget):
    """3D preview. Uses the bundled model-viewer inside Qt WebEngine."""
    loaded = Signal(dict)

    def __init__(self, port: int):
        super().__init__()
        self.port = port
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._check)
        self._polls = 0
        if HAVE_WEB:
            self.view = QWebEngineView()
            s = self.view.settings()
            s.setAttribute(QWebEngineSettings.WebGLEnabled, True)
            s.setAttribute(QWebEngineSettings.Accelerated2dCanvasEnabled, True)
            self.view.page().setBackgroundColor(QColor("#090d16"))
            self.view.setUrl(QUrl(f"http://127.0.0.1:{port}/app/viewer/index.html"))
            lay.addWidget(self.view)
        else:
            self.view = None
            lbl = QLabel("3D preview unavailable (Qt WebEngine missing).\nUse “Open in Blender” to view models.")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setObjectName("muted")
            lay.addWidget(lbl)

    def show_model(self, glb_path: str):
        if not self.view:
            return
        rel = os.path.relpath(glb_path, ROOT).replace(os.sep, "/")
        url = f"http://127.0.0.1:{self.port}/{rel}?t={int(time.time())}"
        self.view.page().runJavaScript(f"window.loadModel && window.loadModel({json.dumps(url)})")
        self._polls = 0
        self._poll.start(400)

    def clear(self):
        if self.view:
            self.view.page().runJavaScript("window.clearModel && window.clearModel()")

    def reset(self):
        if self.view:
            self.view.page().runJavaScript("window.resetView && window.resetView()")

    def play(self, name: str | None):
        if self.view:
            arg = json.dumps(name) if name else "null"
            self.view.page().runJavaScript(f"window.playAnim && window.playAnim({arg})")

    def _check(self):
        self._polls += 1
        if self._polls > 300:
            self._poll.stop()
            return

        def got(v):
            try:
                d = json.loads(v) if v else {}
            except Exception:
                d = {}
            if d.get("loaded"):
                self._poll.stop()
                self.loaded.emit(d)
            elif d.get("error"):
                self._poll.stop()
                self.loaded.emit(d)
        self.view.page().runJavaScript("window.modelInfo ? window.modelInfo() : ''", 0, got)

    def snapshot(self, path: str, done=None):
        if not self.view:
            return

        def got(v):
            # Only keep real renders; when WebGL is unavailable the library falls back to the input picture.
            if isinstance(v, str) and v.startswith("data:image/png;base64,") and len(v) > 4000:
                img = QImage.fromData(base64.b64decode(v.split(",", 1)[1]))
                if not img.isNull() and not _is_blank(img):
                    img.scaled(320, 320, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(path)
            if done:
                done()
        QTimer.singleShot(700, lambda: self.view.page().runJavaScript("window.snapshot()", 0, got))


# --------------------------------------------------------------------------- window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        os.makedirs(DATA_DIR, exist_ok=True)
        self.config = load_json(CONFIG_PATH, {})
        self.settings = load_json(SETTINGS_PATH, {"gpu": 0, "allow_cpu": True, "failed_levels": []})
        # An engine left running by an earlier session (app killed, crashed) holds GPU memory and the port; every GPU try
        # then "runs out of memory" and gets skipped for good. Clear such leftovers and give the GPU a fresh chance.
        try:
            import subprocess as _sp
            _sp.run(["pkill", "-f", os.path.join(ROOT, "runtime", "trellis-server")], timeout=10)
            import time as _t; _t.sleep(1.0)
        except Exception:
            pass
        if self.settings.get("failed_levels") or self.settings.get("fail_counts"):
            self.settings["failed_levels"] = []; self.settings["fail_counts"] = {}
            self.save_settings()
        self.setWindowTitle("OREZ Forge — Picture to 3D")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.port = start_file_server(ROOT)
        self.library = Library(ASSETS_DIR)
        self.engine = Engine(ROOT, self.config, self)
        self.runner = Runner(self.engine, self.library, self.settings, self.save_settings, self)
        self.inbox = Inbox(INBOX_DIR, self.library, self)
        self.selected: Job | None = None
        self._pending_thumb: Job | None = None
        self.job_started_at = 0.0
        self.gpu = gpu_info()
        self._build()
        self._wire()
        self._load_library()
        self._apply_last_settings()
        QTimer.singleShot(300, self._boot)

    # ----------------------------------------------------------------- build UI
    def _build(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        # header
        header = QFrame(); header.setObjectName("header"); header.setFixedHeight(64)
        hl = QHBoxLayout(header); hl.setContentsMargins(18, 8, 18, 8); hl.setSpacing(12)
        logo = QLabel(); logo.setPixmap(app_icon().pixmap(38, 38)); hl.addWidget(logo)
        tbox = QVBoxLayout(); tbox.setSpacing(0)
        t = QLabel("OREZ FORGE"); t.setObjectName("title")
        st = QLabel("Picture → textured 3D model · offline on your GPU"); st.setObjectName("subtitle")
        tbox.addWidget(t); tbox.addWidget(st); hl.addLayout(tbox); hl.addStretch(1)
        g = self.gpu
        gtxt = f"{g['name']} · {g['vram_mb'] // 1024 if g['vram_mb'] else '?'} GB" if g.get("name") else "GPU: not detected"
        self.gpu_lbl = QLabel(gtxt); self.gpu_lbl.setObjectName("muted"); hl.addWidget(self.gpu_lbl)
        self.pill = QLabel("Engine offline"); self.pill.setObjectName("pill"); hl.addWidget(self.pill)
        self.menu_btn = QToolButton(); self.menu_btn.setText("☰"); self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.menu_btn.setStyleSheet("QToolButton{font-size:18px;border:none;padding:4px 8px;} QToolButton::menu-indicator{image:none;}")
        self.menu_btn.setMenu(self._build_menu()); hl.addWidget(self.menu_btn)
        outer.addWidget(header)

        body = QHBoxLayout(); body.setContentsMargins(14, 14, 14, 14); body.setSpacing(14)
        outer.addLayout(body, 1)

        # left: picture + settings
        left = QVBoxLayout(); left.setSpacing(14)
        pic = Card("Picture")
        self.drop = DropArea(min_h=200); pic.lay.addWidget(self.drop, 1)
        row = QHBoxLayout()
        self.choose_btn = QPushButton("Choose picture…"); self.paste_btn = QPushButton("Paste")
        row.addWidget(self.choose_btn, 1); row.addWidget(self.paste_btn)
        pic.lay.addLayout(row)
        fl = QLabel("MORE PICTURES · SAME SUBJECT"); fl.setObjectName("cardTitle"); pic.lay.addWidget(fl)
        self.strip = PicStrip(); pic.lay.addWidget(self.strip)
        frow = QHBoxLayout(); frow.setSpacing(8)
        self.extra_add = QPushButton("Add…"); self.extra_role = QPushButton("What it shows ▾"); self.extra_clear = QPushButton("Remove")
        rm = QMenu(self)
        for k, label in PICTURE_ROLES.items():
            rm.addAction(label, functools.partial(self.strip.set_role, k))
        self.extra_role.setMenu(rm)
        frow.addWidget(self.extra_add); frow.addWidget(self.extra_role, 1); frow.addWidget(self.extra_clear)
        pic.lay.addLayout(frow)
        self.strip_hint = QLabel("Face close-up, back, sides, a smile showing teeth… up to 5. Roles are found automatically.")
        self.strip_hint.setObjectName("muted"); self.strip_hint.setWordWrap(True); pic.lay.addWidget(self.strip_hint)
        pl = QLabel("INSTRUCTIONS · OPTIONAL"); pl.setObjectName("cardTitle"); pic.lay.addWidget(pl)
        self.prompt = PromptBox(); pic.lay.addWidget(self.prompt)
        left.addWidget(pic, 1)

        sets = Card("Settings")
        grid = QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(7)
        self.name_edit = QLineEdit(); self.name_edit.setPlaceholderText("Name (optional)")
        self.q_combo = QComboBox(); [self.q_combo.addItem(v[0], k) for k, v in QUALITY.items()]
        self.u_combo = QComboBox(); [self.u_combo.addItem(v[0], k) for k, v in USE.items()]
        self.d_combo = QComboBox(); [self.d_combo.addItem(v[0], k) for k, v in DETAIL.items()]
        self.e_combo = QComboBox(); [self.e_combo.addItem(v, k) for k, v in ENGINES.items()]
        self.bg_combo = QComboBox(); [self.bg_combo.addItem(v, k) for k, v in BG.items()]
        self.seed_spin = QSpinBox(); self.seed_spin.setRange(0, 2**31 - 1); self.seed_spin.setValue(42)
        self.seed_rand = QCheckBox("Random"); self.seed_rand.setChecked(True); self.seed_spin.setEnabled(False)
        self.h_spin = QDoubleSpinBox(); self.h_spin.setRange(0, 50); self.h_spin.setDecimals(2); self.h_spin.setSingleStep(0.05)
        self.h_spin.setSpecialValueText("as generated"); self.h_spin.setSuffix(" m")
        rows = [("Name", self.name_edit), ("Detail", self.d_combo), ("Engine", self.e_combo), ("Quality", self.q_combo),
                ("Made for", self.u_combo), ("Background", self.bg_combo), ("Real height", self.h_spin)]
        for r, (lab, w) in enumerate(rows):
            l = QLabel(lab); l.setObjectName("muted"); grid.addWidget(l, r, 0); grid.addWidget(w, r, 1)
        l = QLabel("Seed"); l.setObjectName("muted"); grid.addWidget(l, len(rows), 0)
        sr = QHBoxLayout(); sr.addWidget(self.seed_spin, 1); sr.addWidget(self.seed_rand); grid.addLayout(sr, len(rows), 1)
        grid.setColumnStretch(1, 1)
        sets.lay.addLayout(grid)
        self.gen_btn = QPushButton("Generate 3D"); self.gen_btn.setObjectName("primary")
        sets.lay.addWidget(self.gen_btn)
        self.queue_lbl = QLabel(""); self.queue_lbl.setObjectName("muted"); sets.lay.addWidget(self.queue_lbl)
        left.addWidget(sets)
        lw = QWidget(); lw.setLayout(left); lw.setFixedWidth(340)
        body.addWidget(lw)

        # center: viewer + progress
        center = QVBoxLayout(); center.setSpacing(14)
        self.notice = QLabel(""); self.notice.setObjectName("notice"); self.notice.setWordWrap(True); self.notice.hide()
        center.addWidget(self.notice)
        vcard = Card(None); vcard.lay.setContentsMargins(6, 6, 6, 10)
        self.viewer = Viewer(self.port); vcard.lay.addWidget(self.viewer, 1)
        tb = QHBoxLayout(); tb.setContentsMargins(8, 0, 8, 0)
        self.info_lbl = QLabel("No model selected"); self.info_lbl.setObjectName("muted")
        tb.addWidget(self.info_lbl, 1)
        self.reset_btn = QPushButton("Reset view"); self.folder_btn = QPushButton("Open folder")
        self.blender_btn = QPushButton("Open in Blender"); self.save_btn = QPushButton("Save copy…")
        self.anim_btn = QPushButton("▶ Mouth"); self.anim_btn.setCheckable(True); self.anim_btn.hide()
        self.anim_btn.setToolTip("Play the jaw animation (MouthOpenClose / Talk)")
        self.report_btn = QPushButton("Match report"); self.report_btn.hide()
        for b in (self.anim_btn, self.report_btn, self.reset_btn, self.folder_btn, self.blender_btn, self.save_btn):
            tb.addWidget(b)
        vcard.lay.addLayout(tb)
        # build stages: every step of an inside-out build shows up here; click one to turn it in the viewer
        sb = QHBoxLayout(); sb.setContentsMargins(8, 2, 8, 0)
        cap = QLabel("BUILD STAGES"); cap.setObjectName("cardTitle"); sb.addWidget(cap)
        self.stage_list = QListWidget(); self.stage_list.setFlow(QListWidget.LeftToRight); self.stage_list.setFixedHeight(34)
        self.stage_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded); self.stage_list.setObjectName("stages")
        self.stage_list.itemClicked.connect(lambda it: self.viewer.show_model(it.data(Qt.UserRole)))
        sb.addWidget(self.stage_list, 1)
        self.approve_btn = QPushButton("✓ Approve"); self.fix_btn = QPushButton("🛠 Fix"); self.redo_btn = QPushButton("↻ Redo")
        for b in (self.approve_btn, self.fix_btn, self.redo_btn):
            b.hide(); sb.addWidget(b)
        self.approve_btn.setToolTip("These stages look right: carry on (parts, adjustments, install)")
        self.fix_btn.setToolTip("Change size, direction or colour, then Redo the stages")
        self.redo_btn.setToolTip("Build again from the stage selected in the list (earlier stages are kept): "
                                 "select a stage that looks wrong, then Redo")
        vcard.lay.addLayout(sb)
        # live measurements of the build (from the game file): change them with 🛠 Fix
        self.meas_lbl = QLabel(""); self.meas_lbl.setObjectName("muted"); self.meas_lbl.setContentsMargins(10, 0, 8, 2)
        self.meas_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        vcard.lay.addWidget(self.meas_lbl)
        self._waiting_folder = None
        center.addWidget(vcard, 1)

        pcard = Card("Progress")
        pr = QHBoxLayout()
        self.stage_lbl = QLabel("Idle"); self.stage_lbl.setStyleSheet("font-size:14px;font-weight:600;")
        self.elapsed_lbl = QLabel(""); self.elapsed_lbl.setObjectName("muted")
        pr.addWidget(self.stage_lbl, 1); pr.addWidget(self.elapsed_lbl)
        pcard.lay.addLayout(pr)
        self.bar = QProgressBar(); self.bar.setRange(0, 7); self.bar.setValue(0); self.bar.setFixedHeight(10)
        pcard.lay.addWidget(self.bar)
        pr2 = QHBoxLayout()
        self.attempt_lbl = QLabel(""); self.attempt_lbl.setObjectName("muted")
        self.cancel_btn = QPushButton("Cancel"); self.cancel_btn.setObjectName("danger"); self.cancel_btn.setEnabled(False)
        self.log_btn = QPushButton("Engine log ▾"); self.log_btn.setCheckable(True)
        pr2.addWidget(self.attempt_lbl, 1); pr2.addWidget(self.log_btn); pr2.addWidget(self.cancel_btn)
        pcard.lay.addLayout(pr2)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumBlockCount(3000)
        self.log.setFixedHeight(170); self.log.hide()
        pcard.lay.addWidget(self.log)
        center.addWidget(pcard)
        cw = QWidget(); cw.setLayout(center)
        body.addWidget(cw, 1)

        # right: library
        lib = Card("Library")
        self.list = QListWidget(); self.list.setViewMode(QListWidget.IconMode); self.list.setIconSize(QSize(112, 112))
        self.list.setResizeMode(QListWidget.Adjust); self.list.setMovement(QListWidget.Static)
        self.list.setGridSize(QSize(128, 150)); self.list.setWordWrap(True)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        lib.lay.addWidget(self.list, 1)
        self.lib_hint = QLabel(f"Tip: drop pictures into\n{INBOX_DIR}\nand they are made automatically.")
        self.lib_hint.setObjectName("muted"); self.lib_hint.setWordWrap(True)
        lib.lay.addWidget(self.lib_hint)
        lib.setFixedWidth(300)
        body.addWidget(lib)

        self.tick = QTimer(self); self.tick.timeout.connect(self._tick); self.tick.start(1000)
        self._notice_timer = QTimer(self); self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self.notice.hide)

    def _build_menu(self) -> QMenu:
        m = QMenu(self)
        a = QAction("Open assets folder", self); a.triggered.connect(lambda: self._open_path(ASSETS_DIR)); m.addAction(a)
        a = QAction("Open inbox folder", self); a.triggered.connect(lambda: self._open_path(INBOX_DIR)); m.addAction(a)
        m.addSeparator()
        a = QAction("🧩 Object Mode: make from a reference sheet…", self); a.triggered.connect(self._object_sheet); m.addAction(a)
        a = QAction("🧩 Object Mode: make from a folder of photos…", self); a.triggered.connect(self._object_photos); m.addAction(a)
        a = QAction("🧭 Guided Mode: improve a Blender-made asset with reference pictures…", self)
        a.triggered.connect(self._guided_pick); m.addAction(a)
        m.addSeparator()
        self.ram_act = QAction("Use GPU + system RAM together (big jobs never run out of memory)", self, checkable=True)
        self.ram_act.setChecked(bool(self.settings.get("ram_spill", True)))
        self.ram_act.toggled.connect(self._toggle_ram); m.addAction(self.ram_act)
        self.cpu_act = QAction("Allow CPU fallback when GPU memory runs out", self, checkable=True)
        self.cpu_act.setChecked(bool(self.settings.get("allow_cpu", True)))
        self.cpu_act.toggled.connect(self._toggle_cpu); m.addAction(self.cpu_act)
        self.force_cpu_act = QAction("Always use CPU (very slow)", self, checkable=True)
        self.force_cpu_act.setChecked(int(self.settings.get("gpu", 0)) < 0)
        self.force_cpu_act.toggled.connect(self._toggle_force_cpu); m.addAction(self.force_cpu_act)
        a = QAction("Reset GPU auto-tuning", self); a.triggered.connect(self._reset_tuning); m.addAction(a)
        self.autoinst_act = QAction("Install every finished Object Mode model into Lumen City", self, checkable=True)
        self.autoinst_act.setChecked(bool(self.settings.get("auto_install", False)))
        self.autoinst_act.toggled.connect(lambda c: (self.settings.__setitem__("auto_install", bool(c)), self.save_settings()))
        m.addAction(self.autoinst_act)
        m.addSeparator()
        self.pixal_act = QAction("Download Pixal3D engine (≈11 GB)…", self)
        self.pixal_act.triggered.connect(self._download_pixal3d); m.addAction(self.pixal_act)
        a = QAction("Restart engine", self); a.triggered.connect(lambda: self.engine.start()); m.addAction(a)
        m.addSeparator()
        a = QAction("About OREZ Forge", self); a.triggered.connect(self._about); m.addAction(a)
        return m

    def _wire(self):
        self.drop.picked.connect(self._set_picture)
        self.choose_btn.clicked.connect(self.drop.choose)
        self.paste_btn.clicked.connect(self._paste)
        self.seed_rand.toggled.connect(lambda c: self.seed_spin.setEnabled(not c))
        self.gen_btn.clicked.connect(self._generate)
        self.cancel_btn.clicked.connect(self._cancel)
        self.log_btn.toggled.connect(lambda c: (self.log.setVisible(c), self.log_btn.setText("Engine log ▴" if c else "Engine log ▾")))
        self.reset_btn.clicked.connect(self.viewer.reset)
        self.folder_btn.clicked.connect(lambda: self.selected and self._open_path(self.selected.folder))
        self.blender_btn.clicked.connect(self._open_blender)
        self.save_btn.clicked.connect(self._save_copy)
        self.list.currentItemChanged.connect(lambda cur, prev: cur and self._select(cur.data(Qt.UserRole)))
        self.list.customContextMenuRequested.connect(self._list_menu)
        self.viewer.loaded.connect(self._viewer_loaded)
        self.engine.stateChanged.connect(self._engine_state)
        self.engine.logLine.connect(self.log.appendPlainText)
        self.runner.queueChanged.connect(self._queue_changed)
        self.runner.jobStarted.connect(self._job_started)
        self.runner.jobStage.connect(self._job_stage)
        self.runner.jobDone.connect(self._job_done)
        self.runner.jobFailed.connect(self._job_failed)
        self.runner.notice.connect(lambda t: self._show_notice(t, "notice", 20000))
        QTimer.singleShot(1500, self._whats_new)
        self.inbox.found.connect(self._inbox_job)
        self.inbox.adjust.connect(lambda job, rec, target: self.runner.tools.post(job.folder, rec, target))
        self.inbox.parts.connect(lambda job, sheet: self.runner.add_parts(job, sheet))
        self.inbox.build.connect(lambda job, rq: self.runner.tools.post(job.folder, None, rq.get("install"),
                                                                        insideout=True, review=rq.get("review", True)))
        self.runner.tools.message.connect(lambda t, ok: self._show_notice(t, "noticeOk" if ok else "noticeErr", 12000))
        self.runner.tools.finished.connect(self._tools_done)
        self.runner.tools.stagePreview.connect(self._stage_preview)
        self.runner.tools.waiting.connect(self._stages_waiting)
        self.approve_btn.clicked.connect(lambda: self._stage_action("approve"))
        self.fix_btn.clicked.connect(lambda: self._stage_action("fix"))
        self.redo_btn.clicked.connect(lambda: self._stage_action("redo"))
        self.inbox.refine.connect(self._inbox_refine)
        self.runner.log.connect(self.log.appendPlainText)
        self.extra_add.clicked.connect(self.strip.choose)
        self.extra_clear.clicked.connect(self.strip.remove_selected)
        self.anim_btn.toggled.connect(self._toggle_anim)
        self.report_btn.clicked.connect(self._open_report)
        self._guided_proc = None
        self._guided_timer = QTimer(self); self._guided_timer.timeout.connect(self._guided_inbox); self._guided_timer.start(3000)
        self.e_combo.currentIndexChanged.connect(self._engine_choice)
        self.pixal = Pixal3DDownload(self.engine.models_dir(), self)
        self.pixal.progress.connect(self._pixal_progress)
        self.pixal.finished.connect(self._pixal_done)

    # ------------------------------------------------------------------ boot
    def _boot(self):
        ok, why = self.engine.installed()
        if not ok:
            self._show_notice(why, "noticeErr", 0)
            self._engine_state("error", why)
            return
        self.runner.resume_pending()
        if self.runner.current is None and not self.runner.queue:
            prof = self.engine.profile
            prof.gpu = int(self.settings.get("gpu", 0))
            self.engine.start(prof)
        self.inbox.start()

    # --------------------------------------------------------------- settings
    def save_settings(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.settings, f, indent=2)
        os.replace(tmp, SETTINGS_PATH)

    def _apply_last_settings(self):
        last = {"quality": "high", "use": "film", "bg": "auto", "detail": "ultra", "engine": "trellis"}
        last.update(self.settings.get("last", {}))
        for combo, key in ((self.q_combo, "quality"), (self.u_combo, "use"), (self.bg_combo, "bg"),
                           (self.d_combo, "detail"), (self.e_combo, "engine")):
            i = combo.findData(last.get(key))
            if i >= 0:
                combo.setCurrentIndex(i)

    def _toggle_ram(self, c):
        self.settings["ram_spill"] = bool(c); self.save_settings()
        self._show_notice("When the GPU is full, jobs now borrow system RAM and keep their quality." if c else
                          "System RAM borrowing is off: a full GPU lowers the quality instead.", "notice", 6000)

    def _whats_new(self):
        if self.settings.get("seen_version") != VERSION:
            self.settings["seen_version"] = VERSION; self.save_settings()
            self._show_notice(WHATS_NEW, "noticeOk", 30000)

    def _toggle_cpu(self, c):
        self.settings["allow_cpu"] = bool(c); self.save_settings()

    def _toggle_force_cpu(self, c):
        self.settings["gpu"] = -1 if c else 0; self.save_settings()
        self._show_notice("CPU mode is on: jobs will be very slow." if c else "GPU mode is on.", "notice", 6000)

    def _reset_tuning(self):
        self.settings["failed_levels"] = []; self.settings["fail_counts"] = {}; self.save_settings()
        self._show_notice("GPU auto-tuning reset. The next job tries the full quality again.", "noticeOk", 6000)

    # ----------------------------------------------------------------- actions
    def _set_picture(self, path: str):
        self.drop.set_image(path)
        if not self.name_edit.text().strip():
            self.name_edit.setPlaceholderText(os.path.splitext(os.path.basename(path))[0])

    def _paste(self):
        img = QApplication.clipboard().image()
        if img.isNull():
            self._show_notice("The clipboard has no picture.", "notice", 4000)
            return
        tmp = os.path.join(tempfile.gettempdir(), f"orezforge-paste-{int(time.time())}.png")
        img.save(tmp)
        self._set_picture(tmp)

    def _current_settings(self) -> dict:
        s = {"quality": self.q_combo.currentData(), "use": self.u_combo.currentData(),
             "bg": self.bg_combo.currentData(), "detail": self.d_combo.currentData(),
             "engine": self.e_combo.currentData(), "height": self.h_spin.value(),
             "seed": -1 if self.seed_rand.isChecked() else self.seed_spin.value()}
        self.settings["last"] = {k: s[k] for k in ("quality", "use", "bg", "detail", "engine")}
        self.save_settings()
        return normalize_settings(s)

    def _generate(self):
        if not self.drop.path:
            self._show_notice("Choose a picture first.", "notice", 4000)
            return
        ok, why = self.engine.installed()
        if not ok:
            self._show_notice(why, "noticeErr", 0)
            return
        name = self.name_edit.text().strip() or os.path.splitext(os.path.basename(self.drop.path))[0]
        st = self._current_settings()
        if st["detail"] != "standard" and not find_blender_bin():
            self._show_notice("Ultra detail needs Blender, which wasn't found — making a standard model.", "notice", 8000)
            st["detail"] = "standard"
        job = self.library.create(self.drop.path, st, name=name, extras=self.strip.items(), prompt=self.prompt.text())
        self._add_item(job, top=True)
        self.runner.add(job)
        self.name_edit.clear()

    def _inbox_job(self, job: Job):
        self._add_item(job, top=True)
        self.runner.add(job)
        msg = f"New picture in the inbox: “{job.name}” — added to the queue."
        sc = os.path.join(job.folder, "views", "sheet_check.json")
        try:
            w = json.load(open(sc)).get("warnings", []) if os.path.isfile(sc) else []
        except Exception:
            w = []
        if w:
            self._show_notice(msg + "  Sheet check: " + "  •  ".join(w), "notice", 30000)
            for x in w:
                self._log_line("sheet check: " + x) if hasattr(self, "_log_line") else None
        else:
            self._show_notice(msg + ("  Sheet check passed." if os.path.isfile(sc) else ""), "noticeOk", 6000)

    def _inbox_refine(self, job: Job):
        self.runner.add_refine(job)
        self._refresh_item(job)
        self._show_notice(f"Making “{job.name}” Ultra (request from the inbox).", "noticeOk", 6000)

    def _make_ultra(self, job: Job, ask: bool):
        if not find_blender_bin():
            self._show_notice("Ultra detail needs Blender, which wasn't found on this PC.", "noticeErr", 8000)
            return
        if ask:
            d = UltraDialog(job, self)
            if d.exec() != QDialog.Accepted:
                return
            set_extras(job, d.strip.items())
            job.data["prompt"] = d.prompt.text()
        if job.data["settings"].get("detail", "standard") == "standard":
            job.data["settings"]["detail"] = self.d_combo.currentData() if self.d_combo.currentData() != "standard" else "ultra"
        job.save()
        self.runner.add_refine(job)
        self._refresh_item(job)

    def _reuse(self, job: Job):
        self._set_picture(job.image)
        self.strip.set_items(job.extras)
        self.prompt.set_text(job.prompt)

    def _toggle_anim(self, on: bool):
        self.viewer.play("MouthOpenClose" if on else None)
        self.anim_btn.setText("■ Stop" if on else "▶ Mouth")

    def _open_report(self):
        if getattr(self, "_guided_sheet", None) and self.selected is None:
            self._open_path(self._guided_sheet); return
        if self.selected:
            p = os.path.join(self.selected.folder, "score_sheet.jpg")
            if os.path.isfile(p):
                self._open_path(p)

    def _engine_choice(self, _i=None):
        if self.e_combo.currentData() == "pixal3d" and not self.engine.has_pixal3d():
            self._show_notice("Pixal3D isn't downloaded yet. Use the menu (☰) → Download Pixal3D engine. "
                              "Until then TRELLIS.2 is used.", "notice", 10000)

    def _download_pixal3d(self):
        if self.engine.has_pixal3d():
            self._show_notice("Pixal3D is already installed. Choose it under Engine.", "noticeOk", 6000)
            return
        if self.pixal.running():
            self.pixal.stop(); return
        if QMessageBox.question(self, "Download Pixal3D",
                                "Download the Pixal3D engine files (about 11 GB) from Hugging Face?\n\n"
                                "Pixal3D follows the picture's shape more closely than TRELLIS.2. "
                                "The download can be paused and continued.") != QMessageBox.Yes:
            return
        self.pixal_act.setText("Pause Pixal3D download")
        self.pixal.start()

    def _pixal_progress(self, i, n, name, pct):
        self.pixal_act.setText(f"Pause Pixal3D download ({i}/{n} · {pct:.0f}%)")
        self._show_notice(f"Downloading Pixal3D: file {i} of {n} ({name}) · {pct:.0f}%", "notice", 0)

    def _pixal_done(self, ok, msg):
        self.pixal_act.setText("Download Pixal3D engine (≈11 GB)…")
        self._show_notice(msg, "noticeOk" if ok else "notice", 12000)

    def _cancel(self):
        if self.runner.current is not None:
            if QMessageBox.question(self, "Cancel job", "Stop the current job?") == QMessageBox.Yes:
                self.runner.cancel_current()

    def _open_path(self, p):
        QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    def _open_blender(self):
        if not self.selected or not os.path.isfile(self.selected.glb):
            return
        cmd = find_blender_bin()
        if not cmd:
            self._show_notice("Blender was not found. Install Blender or use Save copy…", "notice", 6000)
            return
        import subprocess
        if os.path.isfile(self.selected.ultra_blend) and self.selected.best_glb == self.selected.ultra_glb:
            subprocess.Popen(cmd + [self.selected.ultra_blend], start_new_session=True)   # ready-made scene
            return
        code = ("import bpy\n"
                "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                f"bpy.ops.import_scene.gltf(filepath={self.selected.best_glb!r})\n")
        subprocess.Popen(cmd + ["--python-expr", code], start_new_session=True)

    def _save_copy(self):
        if not self.selected or not os.path.isfile(self.selected.best_glb):
            return
        p, _ = QFileDialog.getSaveFileName(self, "Save 3D model", os.path.expanduser(f"~/{self.selected.name}.glb"),
                                           "glTF binary (*.glb)")
        if p:
            shutil.copy2(self.selected.best_glb, p)
            self._show_notice(f"Saved {p}", "noticeOk", 5000)

    # --------------------------------------------------------------- library UI
    def _load_library(self):
        self.list.clear()
        for job in self.library.all():
            self._add_item(job)

    def _item_icon(self, job: Job) -> QIcon:
        if os.path.isfile(job.thumb):
            return QIcon(job.thumb)
        if os.path.isfile(job.image):
            return QIcon(QPixmap(job.image).scaled(112, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return app_icon()

    def _item_text(self, job: Job) -> str:
        st = {"queued": "⏳ queued", "running": "⚙ making…", "refining": "✨ Ultra…", "done": "", "failed": "⚠ failed",
              "cancelled": "✕ cancelled"}.get(job.status, job.status)
        if job.status == "done" and (job.data.get("ultra") or {}).get("status") == "done":
            st = "✨ Ultra"
        return job.name + (f"\n{st}" if st else "")

    def _add_item(self, job: Job, top=False):
        it = QListWidgetItem(self._item_icon(job), self._item_text(job))
        it.setData(Qt.UserRole, job)
        it.setToolTip(job.folder)
        if top:
            self.list.insertItem(0, it)
        else:
            self.list.addItem(it)
        return it

    def _find_item(self, job: Job):
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.UserRole).id == job.id:
                return it
        return None

    def _refresh_item(self, job: Job):
        it = self._find_item(job)
        if it is None:
            it = self._add_item(job, top=True)
        it.setData(Qt.UserRole, job)
        it.setIcon(self._item_icon(job))
        it.setText(self._item_text(job))

    # ---- build stages
    def _measurements(self, folder: str) -> str:
        try:
            rep = json.load(open(os.path.join(folder, "object_report.json")))
            info = json.load(open(os.path.join(folder, "game", rep["name"] + ".json")))
        except Exception:
            return ""
        out = []
        if info.get("min") and info.get("max"):
            mn, mx = info["min"], info["max"]
            out.append(f"{mx[1] - mn[1]:.2f} m long · {mx[0] - mn[0]:.2f} m wide · {mx[2] - mn[2]:.2f} m tall")
        w = info.get("wheels") or {}
        if "FL" in w and "RL" in w:
            out.append(f"wheelbase {abs(w['RL'][1] - w['FL'][1]):.2f} m · wheels Ø {2 * float(info.get('radius', 0)):.2f} m")
        parts = info.get("parts") or {}
        if parts:
            out.append("moving: " + ", ".join(sorted(k.replace("_", " ") for k in parts)))
        sc = os.path.join(folder, "scorecard.json")
        if os.path.isfile(sc):
            try:
                c = json.load(open(sc)); out.append(f"score {c['grade']}" + (f" ({'; '.join(c['issues'])})" if c.get("issues") else ""))
            except Exception:
                pass
        return "   ·   ".join(out)

    def _load_stages(self, folder: str):
        self.stage_list.clear()
        if hasattr(self, "meas_lbl"):
            self.meas_lbl.setText(self._measurements(folder))
        d = os.path.join(folder, "stages")
        if not os.path.isdir(d):
            return
        for f in sorted(os.listdir(d)):
            if f.endswith(".glb"):
                label = f[3:-4].replace("_", " ").capitalize()
                it = QListWidgetItem(f"{int(f[:2])} · {label}"); it.setData(Qt.UserRole, os.path.join(d, f))
                self.stage_list.addItem(it)

    def _stage_preview(self, folder: str, label: str, path: str):
        # live build: the job being made takes the viewer unless a different finished model is open
        cur = self.runner.current
        live = cur is not None and cur.folder == folder
        if self.selected is None or self.selected.folder == folder or (live and self.selected.status != "done"):
            if self.selected is None and live:
                self.selected = cur
            self._load_stages(folder)
            self.viewer.show_model(path)
            for i in range(self.stage_list.count()):
                if self.stage_list.item(i).data(Qt.UserRole) == path:
                    self.stage_list.setCurrentRow(i)

    def _stages_waiting(self, folder: str, what: str):
        self._waiting_folder = folder
        for b in (self.approve_btn, self.fix_btn, self.redo_btn):
            b.show()
        name = os.path.basename(folder).split("_", 2)[-1]
        self._show_notice(f"“{name}”: {what} are ready. Turn each one in the viewer, then ✓ Approve, 🛠 Fix or ↻ Redo.", "noticeOk", 0)

    def _stage_action(self, what: str):
        f = self._waiting_folder
        if not f:
            return
        if what == "fix":
            job = next((j for j in self.library.all() if j.folder == f), None)
            if job:
                self._adjust(job)
            return
        for b in (self.approve_btn, self.fix_btn, self.redo_btn):
            b.hide()
        self._waiting_folder = None
        if what == "approve":
            self.runner.tools.approve(f)
        else:
            # only the failing piece is rebuilt: from the stage selected in the list (1-2 skeleton/cabin,
            # 3-4 shell and moving parts, 5 interior); nothing selected = everything
            it = self.stage_list.currentItem()
            n = int(it.text().split(" ")[0]) if it is not None and it.text()[:1].isdigit() else 1
            stage = "skeleton" if n <= 2 else ("shell" if n <= 4 else "interior")
            self.runner.tools.redo(f, stage)

    def _select(self, job: Job):
        self.selected = job
        self._load_stages(job.folder)
        if job.status == "done" and os.path.isfile(job.best_glb):
            self.viewer.show_model(job.best_glb)
            r = job.data.get("result") or {}
            u = job.data.get("ultra") or {}
            size = os.path.getsize(job.best_glb)
            extra = ""
            if u.get("status") == "done":
                extra = " · ✨ Ultra"
                if (u.get("pictures") or 1) > 1:
                    extra += f" from {u['pictures']} pictures"
                elif u.get("face_used"):
                    extra += " + face close-up"
                if u.get("score") is not None:
                    extra += f" · match {u['score']:.0f}/100"
                if u.get("rig"):
                    extra += " · mouth + jaw rig"
            elif u.get("status") == "failed":
                extra = " · Ultra failed, standard model shown"
            self.info_lbl.setText(f"{job.name} · {human_bytes(size)} · res {r.get('res', '?')} · "
                                  f"{(r.get('mode') or '').upper()}{extra}")
            self.anim_btn.setVisible(bool(u.get("status") == "done" and u.get("rig")))
            self.anim_btn.setChecked(False)
            self.report_btn.setVisible(os.path.isfile(os.path.join(job.folder, "score_sheet.jpg")))
        else:
            self.viewer.clear()
            self.anim_btn.hide(); self.report_btn.hide()
            msg = {"failed": "failed: " + (job.data.get("error") or "")[:160].replace("\n", " ")}.get(job.status, job.status)
            self.info_lbl.setText(f"{job.name} · {msg}")
        if os.path.isfile(job.image):
            self.drop.set_image(job.image)


    def _list_menu(self, pos):
        it = self.list.itemAt(pos)
        if not it:
            return
        job: Job = it.data(Qt.UserRole)
        m = QMenu(self)
        m.addAction("Show in folder", lambda: self._open_path(job.folder))
        m.addAction("Use these pictures + instructions again", lambda: self._reuse(job))
        if job.status in ("failed", "cancelled"):
            m.addAction("Try again", lambda: self._retry(job))
        if job.status == "done" and job is not self.runner.current and os.path.isfile(job.glb):
            m.addSeparator()
            m.addAction("✨ Make Ultra again (same pictures + instructions)", lambda: self._make_ultra(job, False))
            m.addAction("✨ Make Ultra with more pictures / instructions…", lambda: self._make_ultra(job, True))
            if os.path.isfile(os.path.join(job.folder, "score_sheet.jpg")):
                m.addAction("Open match report", lambda: self._open_path(os.path.join(job.folder, "score_sheet.jpg")))
            if os.path.isfile(os.path.join(job.folder, "object_report.json")):
                m.addAction("🛠 Adjust size, direction and colour…", lambda: self._adjust(job))
                m.addAction("🧩 Add a parts sheet (wheel, steering wheel, seat, dashboard)…", lambda: self._parts_sheet(job))
                m.addAction("🏗 Build inside-out with stage previews (skeleton → cabin → shell → moving parts)",
                            lambda: self.runner.tools.post(job.folder, None, None, insideout=True, review=True))
                m.addAction("🎮 Install into Lumen City", lambda: self._install_game(job))
                if os.path.isdir(os.path.join(job.folder, "game")):
                    m.addAction("👁 Show the game model", lambda: self._show_game_model(job))
                m.addAction("Open game files", lambda: self._open_path(os.path.join(job.folder, "game")))
            m.addSeparator()
        if job is not self.runner.current:
            m.addAction("Delete", lambda: self._delete(job, it))
        m.exec(self.list.mapToGlobal(pos))

    # ---- Object Mode (exact size, true colour, separate parts + rig): the sheet or photo folder goes through the inbox
    # ---- Guided Mode: Blender makes the structure, Forge checks it against the pictures and improves it
    def _guided_pick(self):
        a, _ = QFileDialog.getOpenFileName(self, "Blender-made asset", os.path.expanduser("~"), "Assets (*.blend *.glb *.gltf)")
        if not a:
            return
        pics, _ = QFileDialog.getOpenFileNames(self, "Reference pictures (name them front / front34 / side / rear)",
                                               os.path.expanduser("~/Pictures"), "Images (*.png *.jpg *.jpeg *.webp)")
        if not pics:
            return
        refs = []
        for p in pics:
            n = os.path.splitext(os.path.basename(p))[0].lower()
            view = next((v for v in ("front34", "rear34", "front", "side", "rear") if v in n), "front34")
            refs.append({"name": n, "image": p, "view": view})
        name = re.sub(r"[^A-Za-z0-9_]+", "_", os.path.splitext(os.path.basename(a))[0]).strip("_").lower()
        self._guided_run({"name": name, "asset": a, "refs": refs})

    def _guided_inbox(self):
        for n in sorted(os.listdir(INBOX_DIR)) if os.path.isdir(INBOX_DIR) else []:
            p = os.path.join(INBOX_DIR, n)
            if n.endswith(".guided.json") and os.path.isfile(p) and not getattr(self, "_guided_proc", None):
                try:
                    cfg = json.load(open(p))
                except Exception:
                    continue
                os.replace(p, p + ".taken")
                cfg.setdefault("name", n[:-len(".guided.json")])
                self._guided_run(cfg)
                return

    def _guided_run(self, cfg: dict):
        from PySide6.QtCore import QProcess
        folder = os.path.join(ROOT, "library", "guided", time.strftime("%Y%m%d-%H%M%S_") + cfg["name"])
        os.makedirs(folder, exist_ok=True)
        json.dump(cfg, open(os.path.join(folder, "guided.json"), "w"), indent=1)
        # the reference pictures are the target: show them in the picture panel while Forge works
        tg = os.path.join(folder, "targets"); os.makedirs(tg, exist_ok=True)
        shown = []
        for r in cfg["refs"]:
            img = QImage(r["image"])
            if img.isNull():
                continue
            if r.get("crop"):
                x0, y0, x1, y1 = r["crop"]
                img = img.copy(x0, y0, x1 - x0, y1 - y0)
            tp = os.path.join(tg, r["name"] + ".png"); img.save(tp)
            shown.append((tp, r.get("view", "")))
        if shown:
            self.drop.set_image(shown[0][0])
            try:
                self.strip.set_items([(p_, "") for p_, _v in shown[1:]])
            except Exception:
                pass
        self.selected = None
        self._guided_folder = folder
        self._guided_sheet = None
        self.stage_list.clear()
        pr = QProcess(self)
        pr.setProcessChannelMode(QProcess.MergedChannels)
        pr.readyReadStandardOutput.connect(lambda: self._guided_read(pr))
        pr.finished.connect(lambda code, _st: self._guided_end(code))
        self._guided_proc = pr
        self._guided_buf = ""
        pr.start(sys.executable, [os.path.join(APP_DIR, "objectmode", "guided_job.py"), folder])
        self._show_notice(f"🧭 Guided Mode started on “{cfg['name']}”: checking the Blender asset against "
                          f"{len(cfg['refs'])} reference pictures…", "notice", 0)

    def _guided_read(self, pr):
        self._guided_buf += bytes(pr.readAllStandardOutput()).decode(errors="replace")
        while "\n" in self._guided_buf:
            line, self._guided_buf = self._guided_buf.split("\n", 1)
            self.log.appendPlainText(line)
            if line.startswith("GUIDED_STEP"):
                self._show_notice("🧭 Guided Mode: " + line.split(" ", 2)[-1], "notice", 0)
            elif line.startswith("GUIDED_STAGE"):
                rest = line.split(" ", 1)[1].strip()
                path, label = (rest.split("|", 1) + ["Blender body"])[:2]
                self.viewer.show_model(path)
                it = QListWidgetItem(label); it.setData(Qt.UserRole, path)
                self.stage_list.addItem(it); self.stage_list.setCurrentItem(it)
            elif line.startswith("GUIDED_SCORE"):
                _, step, val = line.split()
                self._show_notice(f"🧭 Guided Mode: {step} → outline match {float(val) * 100:.1f}%", "notice", 0)
            elif line.startswith("GUIDED_DONE"):
                self._guided_report(line.split(" ", 1)[1].strip())

    def _guided_report(self, rp: str):
        try:
            rep = json.load(open(rp))
        except Exception:
            return
        self._guided_sheet = rep.get("sheet")
        parts = [f"{v['name']} {v['outline_match'] * 100:.0f}%" for v in rep.get("views", [])]
        steps = rep.get("steps", [])
        if len(steps) > 1:
            parts.append(f"(started at {steps[0]['score'] * 100:.0f}% average, now {rep.get('score', 0) * 100:.0f}%)")
        probs = rep.get("inspect", {}).get("problems", [])
        msg = "🧭 Guided Mode finished. Outline match: " + ", ".join(parts)
        msg += (" · problems: " + "; ".join(probs[:3])) if probs else " · every part is attached, no gaps or crossings"
        msg += " · press Match report for the red/green overlays"
        self.report_btn.show()
        self._show_notice(msg, "noticeOk", 0)

    def _guided_end(self, code: int):
        self._guided_proc = None
        if code != 0:
            self._show_notice("🧭 Guided Mode stopped with an error — see Engine log.", "noticeErr", 0)

    def _object_sheet(self):
        p, _ = QFileDialog.getOpenFileName(self, "Reference sheet (3/4, front, back / side, top views)", os.path.expanduser("~/Pictures"),
                                           "Images (*.png *.jpg *.jpeg *.webp)")
        if not p:
            return
        name, ok = QInputDialog.getText(self, "Object Mode", "Name (e.g. taxi, sedan, bench, vendor, woman_pedestrian):",
                                        text=re.sub(r"[^A-Za-z0-9_]+", "_", os.path.splitext(os.path.basename(p))[0]).strip("_").lower())
        if not ok or not name.strip():
            return
        ext = os.path.splitext(p)[1].lower()
        tmp = os.path.join(INBOX_DIR, "." + name + ".sheet" + ext)
        shutil.copy2(p, tmp); os.replace(tmp, os.path.join(INBOX_DIR, name + ".sheet" + ext))
        self._show_notice(f"“{name}” queued in Object Mode — size, parts and rig are made automatically.", "noticeOk", 6000)

    def _object_photos(self):
        d = QFileDialog.getExistingDirectory(self, "Folder with photos named front / side / back / top / 34", os.path.expanduser("~/Pictures"))
        if not d:
            return
        name = re.sub(r"[^A-Za-z0-9_]+", "_", os.path.basename(d.rstrip("/"))).strip("_").lower() or "object"
        tmp = os.path.join(INBOX_DIR, "." + name)
        shutil.copytree(d, tmp, dirs_exist_ok=True); os.replace(tmp, os.path.join(INBOX_DIR, name))
        self._show_notice(f"“{name}” photos queued in Object Mode.", "noticeOk", 6000)

    def _adjust_mod(self):
        sys.path.insert(0, os.path.join(APP_DIR, "objectmode"))
        import adjust
        return adjust

    def _adjust(self, job: Job):
        try:
            info = self._adjust_mod().info(job.folder)
        except Exception as e:
            self._show_notice(f"Can't read “{job.name}”'s game files: {e}", "noticeErr", 8000); return
        last = {}
        try:
            last = json.load(open(os.path.join(job.folder, "adjust.json")))
        except Exception:
            pass
        d = AdjustDialog(job, info, last, self)
        if d.exec() != QDialog.Accepted:
            return
        rec = d.recipe()
        if not rec:
            self._show_notice("Nothing to change.", "notice", 4000); return
        self._adjust_show = job
        self.runner.tools.post(job.folder, rec, "" if d.install.isChecked() else None)
        self._show_notice(f"Adjusting “{job.name}”…", "notice", 6000)

    def _parts_sheet(self, job: Job):
        p, _ = QFileDialog.getOpenFileName(self, "Parts sheet: 3 x 2 grid — wheel, steering wheel, seat / dashboard, door, extra",
                                           os.path.expanduser("~/Pictures"), "Images (*.png *.jpg *.jpeg *.webp)")
        if not p:
            return
        dst = os.path.join(job.folder, "parts_sheet" + os.path.splitext(p)[1].lower())
        shutil.copy2(p, dst)
        self.runner.add_parts(job, dst)

    def _game_main_glb(self, job: Job):
        try:
            rep = json.load(open(os.path.join(job.folder, "object_report.json")))
            gdir = os.path.join(job.folder, "game")
            return os.path.join(gdir, self._adjust_mod().main_glb(gdir, rep["name"], rep.get("category", "prop")))
        except Exception:
            return None

    def _show_game_model(self, job: Job):
        p = self._game_main_glb(job)
        if p and os.path.isfile(p):
            self.viewer.show_model(p)

    def _tools_done(self, folder: str, ok: bool):
        job = getattr(self, "_adjust_show", None)
        if ok and job is not None and job.folder == folder:
            self._show_game_model(job)

    def _install_game(self, job: Job):
        tool = os.path.join(APP_DIR, "objectmode", "install_to_game.py")
        r = subprocess.run([sys.executable, tool, job.folder], capture_output=True, text=True)
        ok = r.returncode == 0
        self._show_notice(("Installed into Lumen City: " if ok else "Install failed: ") + (r.stdout + r.stderr).strip()[-160:],
                          "noticeOk" if ok else "notice", 8000)

    def _retry(self, job: Job):
        job.data["status"] = "queued"; job.data["attempts"] = []; job.save()
        self._refresh_item(job)
        self.runner.add(job)

    def _delete(self, job: Job, it):
        if QMessageBox.question(self, "Delete", f"Delete “{job.name}” and its files?") == QMessageBox.Yes:
            self.library.delete(job)
            self.list.takeItem(self.list.row(it))

    # ------------------------------------------------------------ engine/runner
    def _engine_state(self, state: str, detail: str):
        state = self.engine.state   # signals can arrive out of order; show the engine's real state
        text = {"offline": "Engine offline", "starting": "Engine starting…", "ready": "Engine ready",
                "busy": "Making 3D…", "error": "Engine problem"}.get(state, state)
        if detail and state in ("ready", "starting"):
            text += f" · {detail}"
        self.pill.setText(text)
        self.pill.setToolTip(detail)
        self.pill.setProperty("state", state)
        self.pill.style().unpolish(self.pill); self.pill.style().polish(self.pill)

    def _queue_changed(self, n: int):
        self.queue_lbl.setText(f"{n} more in queue" if n else "")

    def _job_started(self, job: Job, desc: str):
        self.job_started_at = time.time()
        self.cancel_btn.setEnabled(True)
        self.stage_lbl.setText(f"{job.name}: starting the engine…")
        self.attempt_lbl.setText(desc if desc.startswith("Ultra") else f"Attempt {len(job.data['attempts']) + 1} · {desc}")
        self.bar.setValue(0)
        self._refresh_item(job)

    def _job_stage(self, job: Job, i: int, n: int, label: str):
        self.bar.setMaximum(max(n, 1)); self.bar.setValue(max(0, i - 1))
        self.stage_lbl.setText(f"{job.name}: {label}  ({i}/{n})")

    def _job_done(self, job: Job):
        self.bar.setValue(self.bar.maximum())
        self.cancel_btn.setEnabled(False)
        self.stage_lbl.setText(f"{job.name}: done ✓")
        self._refresh_item(job)
        it = self._find_item(job)
        if it:
            self.list.setCurrentItem(it)
        self._select(job)
        self._pending_thumb = job
        u = job.data.get("ultra") or {}
        took = time.time() - float(job.data.get("started", time.time()))
        what = "Ultra model" if u.get("status") == "done" else "model"
        self._show_notice(f"“{job.name}” {what} is ready ({human_bytes(os.path.getsize(job.best_glb))}, "
                          f"{human_time(took)}). Saved in {job.folder}", "noticeOk", 12000)

    def _viewer_loaded(self, d: dict):
        job = self.selected
        if job is None or not d.get("loaded") or job.status != "done":
            return
        if self._pending_thumb is job or not os.path.isfile(job.thumb):
            self._pending_thumb = None
            self.viewer.snapshot(job.thumb, lambda: self._refresh_item(job))

    def _job_failed(self, job: Job, msg: str):
        self.cancel_btn.setEnabled(False)
        self.stage_lbl.setText(f"{job.name}: {'cancelled' if job.status == 'cancelled' else 'failed'}")
        self._refresh_item(job)
        if job.status != "cancelled":
            self._show_notice(f"“{job.name}” failed: {msg.splitlines()[0][:200] if msg else ''}  "
                              f"(open Engine log for details)", "noticeErr", 0)

    def _tick(self):
        if self.runner.current is not None and self.job_started_at:
            self.elapsed_lbl.setText(human_time(time.time() - self.job_started_at))
        elif not self.runner.current:
            self.elapsed_lbl.setText("")

    def _show_notice(self, text: str, kind: str, ms: int):
        self.notice.setObjectName(kind)
        self.notice.style().unpolish(self.notice); self.notice.style().polish(self.notice)
        self.notice.setText(text); self.notice.show()
        self._notice_timer.stop()
        if ms:
            self._notice_timer.start(ms)

    def _about(self):
        QMessageBox.about(self, "About OREZ Forge",
                          f"<b>OREZ Forge {VERSION}</b><br>Picture → textured 3D model, offline on your own GPU.<br><br>"
                          "Engine: trellis.cpp (MIT) · Model: Microsoft TRELLIS.2 (MIT)<br>"
                          "Pixal3D: TencentARC (MIT) · Face landmarks: OpenCV YuNet (MIT) · Features: OpenCV SIFT (Apache-2.0)<br>"
                          "Ultra: sculpt, projection, relief, mouth interior and jaw rig made with Blender (GPL, separate)<br>"
                          "3D preview: Google model-viewer (Apache-2.0) · UI: Qt for Python (LGPL)")

    def closeEvent(self, e):
        if self.runner.current is not None:
            if QMessageBox.question(self, "Quit", "A model is still being made. Quit anyway? "
                                    "(It will restart next time you open the app.)") != QMessageBox.Yes:
                e.ignore()
                return
        self.engine.stop()
        e.accept()


def main():
    QApplication.setApplicationName("OREZ Forge")
    QApplication.setDesktopFileName("orez-forge")
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    app.setWindowIcon(app_icon())
    w = MainWindow()
    w.show()
    args = [a for a in sys.argv[1:] if a.lower().endswith(IMAGE_EXTS) and os.path.isfile(a)]
    if args:   # "Open with OREZ Forge" from the file manager
        w._set_picture(os.path.abspath(args[0]))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
