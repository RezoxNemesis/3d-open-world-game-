"""Jobs, the asset library, the inbox folder and the job runner (automatic fallback + Ultra detail)."""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import time
import uuid

from PySide6.QtCore import QObject, QTimer, Signal

from engine import Engine, LaunchProfile, STAGE_NAMES
from ultra import Ultra
from objectrun import ObjectRun
from forgetools import ToolRun, spec_from_request

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

QUALITY = {   # key -> (label, geometry resolution)
    "draft": ("Draft · 512 (fastest)", 512),
    "high": ("High · 1024 (recommended)", 1024),
    "ultra": ("Ultra · 1536 (big GPUs)", 1536),
}
USE = {       # key -> (label, faces, atlas)
    "film": ("Film / render · 300k faces", 300000, "auto"),
    "game": ("Game · 60k faces", 60000, 2048),
    "mobile": ("Mobile / web · 15k faces", 15000, 1024),
}
BG = {
    "auto": "Auto (AI cut-out)",
    "threshold": "Plain white background",
}
DETAIL = {    # key -> (label, texture size or 0 for standard)
    "ultra": ("Ultra · paint the real picture on (4K)", 4096),
    "ultra8k": ("Ultra max · 8K texture (big files)", 8192),
    "standard": ("Standard · AI texture only", 0),
}
ENGINES = {
    "trellis": "TRELLIS.2",
    "pixal3d": "Pixal3D · shape closer to picture",
}
MEMORY_RE = re.compile(r"out of memory|cudaMalloc|OutOfDeviceMemory|failed to allocate|alloc|CUDA error|"
                       r"bad_alloc|vk::|ErrorDeviceLost", re.I)


def slug(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", s).strip("-")
    return (s or "model")[:40]


class Job:
    def __init__(self, folder: str, data: dict):
        self.folder = folder
        self.data = data

    @property
    def id(self): return self.data["id"]
    @property
    def name(self): return self.data.get("name", "model")
    @property
    def status(self): return self.data.get("status", "queued")
    @property
    def glb(self): return os.path.join(self.folder, "model.glb")
    @property
    def ultra_glb(self): return os.path.join(self.folder, "model_ultra.glb")
    @property
    def ultra_blend(self): return os.path.join(self.folder, "model_ultra.blend")
    @property
    def best_glb(self):
        u = self.data.get("ultra") or {}
        g = self.ultra_glb if u.get("status") == "done" and os.path.isfile(self.ultra_glb) else self.glb
        pol = os.path.splitext(g)[0] + "_polished.glb"       # Forge 4.2 Polish (clean mesh, no oily paint)
        if self.data.get("polish", True) and os.path.isfile(pol) and os.path.getmtime(pol) >= os.path.getmtime(g):
            return pol
        return g
    @property
    def thumb(self): return os.path.join(self.folder, "thumb.png")
    @property
    def image(self): return os.path.join(self.folder, self.data.get("input", "input.png"))
    @property
    def face(self):
        f = self.data.get("face_input")
        return os.path.join(self.folder, f) if f else None

    @property
    def extras(self) -> list[tuple[str, str]]:
        """Extra pictures of the same subject: [(path, role)]. role: auto/face/mouth/back/left/right/detail."""
        out = [(os.path.join(self.folder, e["file"]), e.get("role", "auto")) for e in self.data.get("extras", [])]
        if self.face and os.path.isfile(self.face) and not any(p == self.face for p, _ in out):
            out.insert(0, (self.face, "face"))
        return [(p, r) for p, r in out if os.path.isfile(p)]

    @property
    def prompt(self) -> str:
        return self.data.get("prompt", "") or ""

    def save(self):
        tmp = os.path.join(self.folder, "job.json.tmp")
        with open(tmp, "w") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, os.path.join(self.folder, "job.json"))


class Library:
    def __init__(self, assets_dir: str):
        self.dir = assets_dir
        os.makedirs(self.dir, exist_ok=True)

    def all(self) -> list[Job]:
        jobs = []
        for d in sorted(os.listdir(self.dir), reverse=True):
            p = os.path.join(self.dir, d, "job.json")
            if os.path.isfile(p):
                try:
                    with open(p) as f:
                        jobs.append(Job(os.path.dirname(p), json.load(f)))
                except Exception:
                    pass
        return jobs

    def find(self, key: str) -> Job | None:
        for j in self.all():
            if key in (j.id, os.path.basename(j.folder)):
                return j
        return None

    def create(self, image_src: str, settings: dict, name: str | None = None, source: str = "app",
               move: bool = False, face_src: str | None = None, extras: list | None = None,
               prompt: str = "") -> Job:
        name = name or os.path.splitext(os.path.basename(image_src))[0]
        jid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
        folder = os.path.join(self.dir, f"{jid}_{slug(name)}")
        os.makedirs(folder, exist_ok=True)
        ext = os.path.splitext(image_src)[1].lower() or ".png"
        (shutil.move if move else shutil.copy2)(image_src, os.path.join(folder, "input" + ext))
        data = {"id": jid, "name": name, "created": time.time(), "status": "queued", "source": source,
                "input": "input" + ext, "settings": settings, "attempts": [], "result": None}
        job = Job(folder, data)
        if face_src:
            set_face(job, face_src, move=move)
        for src, role in extras or []:
            add_extra(job, src, role, move=move)
        if prompt:
            job.data["prompt"] = prompt.strip()
        job.save()
        return job

    def delete(self, job: Job):
        shutil.rmtree(job.folder, ignore_errors=True)


def set_face(job: Job, face_src: str, move=False):
    ext = os.path.splitext(face_src)[1].lower() or ".png"
    (shutil.move if move else shutil.copy2)(face_src, os.path.join(job.folder, "face" + ext))
    job.data["face_input"] = "face" + ext


PICTURE_ROLES = {"auto": "Auto", "face": "Face close-up", "mouth": "Mouth / teeth close-up", "back": "Back view",
                 "left": "Side (her/his left)", "right": "Side (her/his right)", "detail": "Detail close-up"}


def add_extra(job: Job, src: str, role: str = "auto", move=False):
    role = role if role in PICTURE_ROLES else "auto"
    ext = os.path.splitext(src)[1].lower() or ".png"
    n = 1 + max([0] + [int(re.sub(r"\D", "", e["file"]) or 0) for e in job.data.get("extras", [])])
    name = f"extra_{n}{ext}"
    (shutil.move if move else shutil.copy2)(src, os.path.join(job.folder, name))
    job.data.setdefault("extras", []).append({"file": name, "role": role})


def set_extras(job: Job, items: list[tuple[str, str]]):
    """Replace the job's extra pictures with [(path, role)]; paths may be inside or outside the job folder."""
    before = {e["file"] for e in job.data.get("extras", [])}
    if job.data.get("face_input"):
        before.add(job.data["face_input"])
    folder = os.path.abspath(job.folder)
    new, outside = [], []
    for src, role in items:
        if os.path.dirname(os.path.abspath(src)) == folder:
            new.append({"file": os.path.basename(src), "role": role if role in PICTURE_ROLES else "auto"})
        else:
            outside.append((src, role))
    job.data["extras"] = new
    job.data.pop("face_input", None)
    for src, role in outside:
        add_extra(job, src, role)
    for f in before - {e["file"] for e in job.data["extras"]}:
        try:
            os.remove(os.path.join(job.folder, f))
        except OSError:
            pass


def solid_cutout(views: str) -> str | None:
    """The 3/4 view cut out with its holes filled: see-through windows in a picture must not reach the generator
    as holes, or a sedan comes back as a convertible (roof gone, only the pillars left)."""
    try:
        import numpy as np
        from PIL import Image
        from scipy import ndimage as ndi
        src = os.path.join(views, "34_cut.png")
        if not os.path.isfile(src):
            return None
        cut = Image.open(src).convert("RGBA")
        a = np.asarray(cut.getchannel("A")) > 20
        a = ndi.binary_closing(a, iterations=3)
        filled = ndi.binary_fill_holes(a)
        rgb = np.asarray(cut.convert("RGB")).copy()
        raw_p = os.path.join(views, "34.png")
        if os.path.isfile(raw_p):
            raw = Image.open(raw_p).convert("RGB")
            if raw.size == cut.size:
                hole = filled & ~(np.asarray(cut.getchannel("A")) > 20)
                rgb[hole] = np.asarray(raw)[hole]       # the window glass as painted, now solid
        out = np.dstack([rgb, (filled * 255).astype(np.uint8)])
        dst = os.path.join(views, "34_solid.png")
        Image.fromarray(out, "RGBA").save(dst)
        return dst
    except Exception as e:
        print("solid cut-out failed:", e)
        return None


def normalize_settings(s: dict | None) -> dict:
    s = dict(s or {})
    pick = lambda k, d, table: s.get(k, d) if s.get(k, d) in table else d
    return {
        "quality": pick("quality", "high", QUALITY),
        "use": pick("use", "film", USE),
        "bg": pick("bg", "auto", BG),
        "detail": pick("detail", "ultra", DETAIL),
        "engine": pick("engine", "trellis", ENGINES),
        "seed": int(s.get("seed", -1)) if str(s.get("seed", -1)).lstrip("-").isdigit() else -1,
        "height": float(s.get("height", 0) or 0),
        # Object Mode: "object" = props/vehicles from a reference sheet or several photos (parts, rig, game files)
        "mode": s.get("mode", "standard") if s.get("mode", "standard") in ("standard", "object") else "standard",
        "category": s.get("category", "auto") if s.get("category", "auto") in ("auto", "car", "prop", "character") else "auto",
        "length": float(s.get("length", 0) or 0),
    }


_ROLE_SUFFIX = re.compile(r"^(?P<stem>.+?)[._](?P<role>face|mouth|teeth|back|left|right|side|detail)\d*$", re.I)


def _extra_of(n: str):
    """'girl.face.png' -> ('girl', 'face'); 'girl_back.jpg' -> ('girl', 'back'); else None."""
    m = _ROLE_SUFFIX.match(os.path.splitext(n)[0])
    if not m:
        return None
    role = m.group("role").lower()
    role = {"teeth": "mouth", "side": "auto"}.get(role, role)
    return m.group("stem"), role


def _is_face_name(n: str) -> bool:
    return _extra_of(n) is not None


class Inbox(QObject):
    """Pictures dropped into the inbox become jobs.
       name.png              main picture          name.json   optional settings {"name":..,"settings":{..}}
       name.face.png         extra pictures of the same subject (also .mouth .back .left .right .side .detail,
       name.back.png         with an optional number: name.detail2.png); they are matched to name.png
       name.prompt.txt       optional instructions ("blue eyes, mouth open 30%, 1.2 m tall")
       anything.ultra.json   {"job": "<job folder or id>", "face": "<close-up in inbox>",
                              "pictures": [{"file": "x.png", "role": "back"}], "prompt": "..."}
                             = make an existing model Ultra again with these pictures / instructions
    """
    found = Signal(object)          # new Job
    refine = Signal(object)         # existing Job to make Ultra
    adjust = Signal(object, dict, object)   # existing Object Mode job, recipe, install target (None = don't install)
    parts = Signal(object, str)             # finished Object Mode job, parts sheet path (moved into the job)
    build = Signal(object, dict)            # finished vehicle job: rebuild inside out with stage previews

    def __init__(self, inbox_dir: str, library: Library, parent=None):
        super().__init__(parent)
        self.dir = inbox_dir
        self.lib = library
        os.makedirs(self.dir, exist_ok=True)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.scan)    # started by the window after unfinished jobs are resumed

    def start(self):
        self.scan()
        self.timer.start(3000)

    def _settled(self, p):
        return time.time() - os.path.getmtime(p) >= 2

    def scan(self):
        try:
            names = sorted(os.listdir(self.dir))
        except FileNotFoundError:
            return
        # 1) requests first, so pictures they refer to are never mistaken for new jobs
        reserved = set()
        for n in names:
            p = os.path.join(self.dir, n)
            if n.lower().endswith(".ultra.json") and os.path.isfile(p):
                try:
                    rq = json.load(open(p))
                    for f in [rq.get("face")] + [x.get("file") for x in rq.get("pictures", [])]:
                        if f:
                            reserved.add(os.path.basename(f))
                except Exception:
                    pass
                if self._settled(p):
                    self._ultra_request(p)
        # 1a) name.adjust.json: change a finished Object Mode model (size, direction, colour) and optionally install it
        for n in sorted(os.listdir(self.dir)):
            p = os.path.join(self.dir, n)
            if not n.lower().endswith(".adjust.json") or not os.path.isfile(p) or not self._settled(p):
                continue
            done_dir = os.path.join(self.dir, "processed"); os.makedirs(done_dir, exist_ok=True)
            try:
                rq = json.load(open(p))
                key = rq.pop("job", None) or n[: -len(".adjust.json")]
                job = self.lib.find(key) or next((j for j in self.lib.all() if j.name == key and
                                                  (j.data.get("object") or {}).get("status") == "done"), None)
                if job is None:
                    raise RuntimeError("no finished Object Mode job called " + key)
                inst = rq.pop("install", None)
                target = (inst if isinstance(inst, str) else "") if inst else None
                shutil.move(p, os.path.join(job.folder, time.strftime("adjust_inbox_%Y%m%d-%H%M%S.json")))
                self.adjust.emit(job, rq, target)
            except Exception as e:
                print("adjust request failed:", e)
                shutil.move(p, os.path.join(done_dir, n))
        # 1a1) name.build.json: rebuild a finished vehicle inside out (stage previews, waits for approval unless "review": false)
        for n in sorted(os.listdir(self.dir)):
            p = os.path.join(self.dir, n)
            if not n.lower().endswith(".build.json") or not os.path.isfile(p) or not self._settled(p):
                continue
            try:
                rq = json.load(open(p))
            except Exception:
                rq = {}
            key = rq.get("job") or n[: -len(".build.json")]
            job = self.lib.find(key) or next((j for j in self.lib.all() if j.name == key and
                                              (j.data.get("object") or {}).get("status") == "done"), None)
            done_dir = os.path.join(self.dir, "processed"); os.makedirs(done_dir, exist_ok=True)
            shutil.move(p, os.path.join(done_dir, n))
            if job is not None:
                self.build.emit(job, rq)
        # 1a2) name.parts.png: a sheet of separate parts (wheel, steering wheel, seat, dashboard...) for a vehicle.
        # It waits in the inbox until the vehicle's Object Mode job has finished.
        for n in sorted(os.listdir(self.dir)):
            p = os.path.join(self.dir, n)
            stem = os.path.splitext(n)[0]
            if not (os.path.isfile(p) and n.lower().endswith(IMAGE_EXTS) and stem.lower().endswith((".parts", "_parts"))):
                continue
            if not self._settled(p):
                continue
            key = stem[:-6]
            job = next((j for j in self.lib.all() if j.name == key and (j.data.get("object") or {}).get("status") == "done"), None)
            if job is None:
                continue
            dst = os.path.join(job.folder, "parts_sheet" + os.path.splitext(n)[1].lower())
            side = os.path.join(self.dir, stem + ".json")      # e.g. {"extra": "rear_seat"}
            if os.path.isfile(side):
                shutil.move(side, os.path.join(job.folder, "parts_request.json"))
            shutil.move(p, dst)
            self.parts.emit(job, dst)
        names = sorted(os.listdir(self.dir))
        # 1b) Object Mode: a reference sheet (name.sheet.png) or a folder of photos (name/ with front/side/back/top/34)
        for n in names:
            p = os.path.join(self.dir, n)
            if n in ("faces", "processed") or n.startswith("."):
                continue                      # hidden = still being copied in
            is_sheet = os.path.isfile(p) and n.lower().endswith(IMAGE_EXTS) and os.path.splitext(n)[0].lower().endswith((".sheet", "_sheet"))
            if os.path.splitext(n)[0].lower().endswith((".parts", "_parts")):
                continue
            is_dir = os.path.isdir(p) and any(f.lower().endswith(IMAGE_EXTS) for f in os.listdir(p))
            if not (is_sheet or is_dir) or not self._settled(p):
                continue
            if is_dir and self._project(p, n):
                continue
            try:
                self._object_job(p, is_sheet)
            except Exception as e:
                print("object job failed to start:", e)
                os.makedirs(os.path.join(self.dir, "processed"), exist_ok=True)
                shutil.move(p, os.path.join(self.dir, "processed", n))
        names = sorted(os.listdir(self.dir))
        # 2) new pictures
        for n in names:
            p = os.path.join(self.dir, n)
            if not os.path.isfile(p) or not self._settled(p) or n in reserved:
                continue
            if not n.lower().endswith(IMAGE_EXTS) or _is_face_name(n):
                continue
            if os.path.splitext(n)[0].lower().endswith((".sheet", "_sheet", ".parts", "_parts")):
                continue
            stem = os.path.splitext(n)[0]
            side = os.path.join(self.dir, stem + ".json")
            extras = []
            for f in names:
                ex = _extra_of(f)
                if ex and ex[0].lower() == stem.lower() and f.lower().endswith(IMAGE_EXTS) and f not in reserved:
                    extras.append((os.path.join(self.dir, f), ex[1]))
            prompt = ""
            ptxt = os.path.join(self.dir, stem + ".prompt.txt")
            if os.path.isfile(ptxt):
                try:
                    prompt = open(ptxt, encoding="utf-8").read().strip()
                except Exception:
                    pass
            settings, name = {}, stem
            if os.path.isfile(side):
                try:
                    meta = json.load(open(side))
                    settings = meta.get("settings", meta)
                    name = meta.get("name", stem)
                except Exception:
                    pass
            if not prompt and os.path.isfile(side):
                try:
                    prompt = str(json.load(open(side)).get("prompt", ""))
                except Exception:
                    pass
            job = self.lib.create(p, normalize_settings(settings), name=name, source="inbox", move=True,
                                  extras=extras, prompt=prompt)
            if os.path.isfile(side):
                shutil.move(side, os.path.join(job.folder, "request.json"))
            if os.path.isfile(ptxt):
                shutil.move(ptxt, os.path.join(job.folder, "prompt.txt"))
            self.found.emit(job)

    def _project(self, p: str, n: str) -> bool:
        """A project folder: several pictures of one asset (reference sheet, parts sheet, ...). Each picture is
        recognised and handed on in build order: the sheet starts the build (skeleton first), the parts sheet waits
        for it and is made into separate parts. Returns False for an ordinary folder of photos."""
        import subprocess, sys
        app_dir = os.path.dirname(os.path.abspath(__file__))
        if any(not self._settled(os.path.join(p, f)) for f in os.listdir(p)):
            return True              # still being copied in
        pics = [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith(IMAGE_EXTS)]
        if not pics:
            return False
        r = subprocess.run([sys.executable, os.path.join(app_dir, "objectmode", "recognise.py")] + pics,
                           capture_output=True, text=True, timeout=120)
        kinds = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        refs = [k["file"] for k in kinds if k["kind"] == "reference"]
        parts = [k["file"] for k in kinds if k["kind"] == "parts"]
        if not refs:
            return False
        name = re.sub(r"[^A-Za-z0-9_]+", "_", n).strip("_").lower() or "asset"
        for side in ("project.json", "settings.json", "request.json"):
            sp = os.path.join(p, side)
            if os.path.isfile(sp):
                shutil.copy2(sp, os.path.join(self.dir, name + ".sheet.json")); break
        if parts:
            ext = os.path.splitext(parts[0])[1].lower()
            shutil.copy2(parts[0], os.path.join(self.dir, "." + name + ".parts" + ext))
            os.replace(os.path.join(self.dir, "." + name + ".parts" + ext), os.path.join(self.dir, name + ".parts" + ext))
            ps = os.path.join(p, "parts.json")
            if os.path.isfile(ps):
                shutil.copy2(ps, os.path.join(self.dir, name + ".parts.json"))
        ext = os.path.splitext(refs[0])[1].lower()
        shutil.copy2(refs[0], os.path.join(self.dir, "." + name + ".sheet" + ext))
        os.replace(os.path.join(self.dir, "." + name + ".sheet" + ext), os.path.join(self.dir, name + ".sheet" + ext))
        done_dir = os.path.join(self.dir, "processed"); os.makedirs(done_dir, exist_ok=True)
        dst = os.path.join(done_dir, n)
        if os.path.exists(dst):
            shutil.rmtree(dst, ignore_errors=True)
        shutil.move(p, dst)
        with open(os.path.join(dst, "recognised.json"), "w") as f:
            json.dump(kinds, f, indent=1)
        print(f"project {name}: sheet {os.path.basename(refs[0])}, parts {[os.path.basename(x) for x in parts]}")
        return True

    def _object_job(self, p: str, is_sheet: bool):
        import subprocess, sys, tempfile
        app_dir = os.path.dirname(os.path.abspath(__file__))
        run = os.path.join(app_dir, "objectmode", "run_object.py")
        stem = os.path.splitext(os.path.basename(p))[0]
        stem = re.sub(r"[._]sheet$", "", stem, flags=re.I)
        tmp = tempfile.mkdtemp(prefix="forge_obj_")
        views = os.path.join(tmp, "views")
        if is_sheet:
            r = subprocess.run([sys.executable, run, "split", p, views], capture_output=True, text=True, timeout=300)
        else:
            r = subprocess.run([sys.executable, run, "photos", p, views], capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not os.path.isfile(os.path.join(views, "34.png")):
            raise RuntimeError((r.stderr or r.stdout)[-300:])
        settings, name = {}, stem
        side = (os.path.splitext(p)[0] + ".json") if is_sheet else os.path.join(p, "settings.json")
        if os.path.isfile(side):
            try:
                meta = json.load(open(side)); settings = meta.get("settings", meta); name = meta.get("name", stem)
            except Exception:
                pass
        settings = {"quality": "high", "use": "game", "detail": "standard", **settings, "mode": "object"}
        # people are made from the straight front view (A-pose); things from the 3/4 view
        person = settings.get("category") == "character" or re.search(
            r"man|woman|girl|boy|person|vendor|officer|cop|character|npc|guard|hero|kid|lady|worker|tourist|jogger|runner|pedestrian|student|nurse|doctor|chef", name, re.I)
        main_pic = os.path.join(views, "front.png" if person and os.path.isfile(os.path.join(views, "front.png")) else "34.png")
        if person and os.path.isfile(os.path.join(views, "front_cut.png")):
            main_pic = os.path.join(views, "front_cut.png")      # ready-cut person: no flat-card models
        if not person:
            solid = solid_cutout(views)
            if solid:
                main_pic = solid
        job = self.lib.create(main_pic, normalize_settings(settings), name=name, source="inbox",
                              move=False, extras=[], prompt="")
        shutil.copytree(views, os.path.join(job.folder, "views"), dirs_exist_ok=True)
        done_dir = os.path.join(self.dir, "processed"); os.makedirs(done_dir, exist_ok=True)
        shutil.move(p, os.path.join(job.folder, os.path.basename(p)))
        if is_sheet and os.path.isfile(side):
            shutil.move(side, os.path.join(job.folder, "request.json"))
        shutil.rmtree(tmp, ignore_errors=True)
        # skeleton first: measured from the sheet in a second or two, on screen before anything is generated
        try:
            st = job.data["settings"]
            args = [sys.executable, os.path.join(app_dir, "objectmode", "skeleton_preview.py"), job.folder,
                    "--category", "character" if person else st.get("category", "auto")]
            if float(st.get("length", 0) or 0):
                args += ["--length", str(st["length"])]
            elif float(st.get("height", 0) or 0):
                args += ["--height", str(st["height"])]
            subprocess.run(args, capture_output=True, text=True, timeout=120)
        except Exception as e:
            print("skeleton preview failed:", e)
        # the sheet itself is checked before anything is generated (sizes, shadows, see-through windows, ...)
        try:
            subprocess.run([sys.executable, os.path.join(app_dir, "objectmode", "sheet_check.py"), job.folder],
                           capture_output=True, text=True, timeout=60)
        except Exception as e:
            print("sheet check failed:", e)
        self.found.emit(job)

    def _ultra_request(self, p):
        try:
            req = json.load(open(p))
        except Exception:
            return
        job = self.lib.find(str(req.get("job", "")))
        done_dir = os.path.join(self.dir, "processed")
        os.makedirs(done_dir, exist_ok=True)
        if job is not None:
            f = req.get("face")
            if f and os.path.isfile(os.path.join(self.dir, f)):
                set_face(job, os.path.join(self.dir, f), move=True)
            for x in req.get("pictures", []):
                fp = os.path.join(self.dir, x.get("file", ""))
                if x.get("file") and os.path.isfile(fp):
                    add_extra(job, fp, x.get("role", "auto"), move=True)
            if "prompt" in req:
                job.data["prompt"] = str(req["prompt"]).strip()
            if "settings" in req:
                job.data["settings"].update(normalize_settings({**job.data["settings"], **req["settings"]}))
            job.save()
            self.refine.emit(job)
        shutil.move(p, os.path.join(done_dir, os.path.basename(p)))


class Runner(QObject):
    """Runs queued jobs one by one: generate (with GPU-memory fallback), then Ultra detail."""
    queueChanged = Signal(int)
    jobStarted = Signal(object, str)        # job, attempt description
    jobStage = Signal(object, int, int, str)
    jobDone = Signal(object)
    jobFailed = Signal(object, str)
    notice = Signal(str)
    log = Signal(str)

    def __init__(self, engine: Engine, library: Library, settings: dict, save_settings, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.lib = library
        self.settings = settings
        self.save_settings = save_settings
        self.queue: list[Job] = []
        self.current: Job | None = None
        self.ladder: list[dict] = []
        self.idx = 0
        self._waiting_engine = False
        self._t0 = 0.0
        self._ultra_offset = 0
        self.ultra = Ultra(self)
        self.ultra.stage.connect(self._on_ultra_stage)
        self.ultra.log.connect(self.log)
        self.ultra.done.connect(self._on_ultra_done)
        self.ultra.failed.connect(self._on_ultra_failed)
        self.objrun = ObjectRun(self)
        self.objrun.stage.connect(self._on_obj_stage)
        self.objrun.log.connect(self.log)
        self.objrun.done.connect(self._on_obj_done)
        self.objrun.failed.connect(self._on_obj_failed)
        self.tools = ToolRun(self)
        self.tools.log.connect(self.log)
        engine.generated.connect(self._on_generated)
        engine.failed.connect(self._on_failed)
        engine.stage.connect(self._on_stage)
        engine.stateChanged.connect(self._on_engine_state)

    # ------------------------------------------------------------ queueing
    def _known(self, job: Job) -> bool:
        ids = {j.id for j in self.queue} | ({self.current.id} if self.current is not None else set())
        return job.id in ids

    def add(self, job: Job):
        if self._known(job):          # never queue the same job twice
            return
        self.queue.append(job)
        self.queueChanged.emit(len(self.queue))
        QTimer.singleShot(0, self._next)

    def add_refine(self, job: Job):
        """Make an existing finished model Ultra (no new generation)."""
        job.data["pending"] = "refine"
        job.data["status"] = "queued"
        job.save()
        self.add(job)

    def resume_pending(self):
        for j in reversed(self.lib.all()):
            if j.status in ("queued", "running", "refining"):
                if j.status == "refining" and j.data.get("settings", {}).get("mode") == "object" and os.path.isfile(j.glb):
                    j.data["pending"] = "object"          # the model is made: only Object Mode's finishing was cut short
                elif j.status == "refining" or (j.data.get("pending") == "refine"):
                    j.data["pending"] = "refine"
                if self._known(j):
                    continue
                j.data["status"] = "queued"
                j.save()
                self.queue.append(j)
        self.queueChanged.emit(len(self.queue))
        QTimer.singleShot(0, self._next)

    def cancel_current(self):
        if self.current is None:
            return
        job = self.current
        if self.ultra.busy():
            self.ultra.cancel()
        elif self.objrun.busy():
            self.objrun.cancel()
        else:
            self.engine.cancel()
        job.data["status"] = "cancelled" if job.data.get("pending") != "refine" else "done"
        job.data.pop("pending", None)
        job.save()
        self.current = None
        self._waiting_engine = False
        self.jobFailed.emit(job, "Cancelled")
        QTimer.singleShot(500, self._next)

    # -------------------------------------------------------------- ladder
    def _ladder_for(self, job: Job) -> list[dict]:
        s = job.data["settings"]
        res = QUALITY[s["quality"]][1]
        gpu = int(self.settings.get("gpu", 0))
        cpu_ok = self.settings.get("allow_cpu", True)
        if s.get("engine") == "pixal3d" and self.engine.has_pixal3d():
            # Pixal3D textures need the 1024 path: step down memory, not resolution
            steps = [dict(res=1024, gpu=gpu, tok=49152, model="pixal3d"), dict(res=1024, gpu=gpu, tok=24576, model="pixal3d"),
                     dict(res=1024, gpu=gpu, tok=16384, model="pixal3d")]
            if cpu_ok:
                steps += [dict(res=1024, gpu=-1, tok=49152, cpu=True, model="pixal3d")]
            steps += [dict(res=1024, gpu=gpu, tok=24576, model="trellis")]       # last resort: TRELLIS.2
        else:
            if s.get("engine") == "pixal3d":
                self.notice.emit("Pixal3D isn't downloaded yet (menu → Download Pixal3D). Using TRELLIS.2.")
            if res > 512 and not self.engine.has_hr_models():
                self.notice.emit("High-quality model files are missing, using 512.")
                res = 512
            steps = []
            if res == 1536:
                steps += [dict(res=1536, gpu=gpu, tok=49152), dict(res=1024, gpu=gpu, tok=32768)]
            if res >= 1024:
                steps += [dict(res=1024, gpu=gpu, tok=49152), dict(res=1024, gpu=gpu, tok=24576)]
            steps += [dict(res=512, gpu=gpu, tok=49152)]
            if cpu_ok:
                steps += [dict(res=512, gpu=-1, tok=49152, cpu=True)]
        if gpu >= 0 and self.settings.get("ram_spill", True):
            # GPU and system RAM together from the start: the GPU does the work, anything that doesn't fit in
            # its memory lives in RAM (CUDA unified memory), so a big job slows down instead of being cancelled.
            # Measured on the RTX 3050: same speed as GPU-only while it fits.
            for st in steps:
                if not st.get("cpu"):
                    st["ram"] = True
        if gpu < 0:
            steps = [st for st in steps if st.get("cpu")] or [dict(res=512, gpu=-1, tok=49152, cpu=True)]
        bad = set(self.settings.get("failed_levels", []))
        keep = [st for st in steps if self._lkey(st) not in bad]
        return keep or steps[-1:]

    @staticmethod
    def _lkey(s: dict) -> str:
        return (f"{s.get('model', 'trellis')}|{s['res']}|gpu{s['gpu']}|tok{s['tok']}" + ("|ram" if s.get("ram") else "")).replace("trellis|", "")

    # ------------------------------------------------------------- running
    def _next(self):
        if self.current is not None or not self.queue:
            return
        self.current = self.queue.pop(0)
        self.queueChanged.emit(len(self.queue))
        job = self.current
        job.data["started"] = time.time()
        if job.data.get("pending") == "object":
            job.data.pop("pending", None)
            job.data["status"] = "refining"; job.save()
            self.ladder = self._ladder_for(job); self.idx = 0     # so an automatic re-roll has a GPU level to use
            self.jobStarted.emit(job, "Object Mode: size, parts and rig")
            st = job.data["settings"]
            self.objrun.start(job.folder, st.get("category", "auto"), float(st.get("length", 0) or 0), float(st.get("height", 0) or 0))
            return
        if job.data.get("pending") == "refine":
            if not os.path.isfile(job.glb):
                job.data.pop("pending", None)
                job.data["status"] = "failed"
                job.save()
                self.current = None
                self.jobFailed.emit(job, "No model to improve")
                QTimer.singleShot(200, self._next)
                return
            self._ultra_offset = 0
            self.jobStarted.emit(job, "Ultra detail on the existing model")
            self._start_ultra(job)
            return
        self.ladder = self._ladder_for(job)
        self.idx = 0
        job.data["status"] = "running"
        job.save()
        sk = os.path.join(job.folder, "stages", "01_skeleton.glb")
        if os.path.isfile(sk):
            self.tools.stagePreview.emit(job.folder, "Skeleton", sk)
        self._attempt()

    def _attempt(self):
        job = self.current
        if job is None:
            return
        step = self.ladder[self.idx]
        prof = LaunchProfile(gpu=step["gpu"], max_tokens=step["tok"], ram=bool(step.get("ram")))
        mode = "CPU (slow, uses system RAM)" if step.get("cpu") else ("GPU + RAM" if step.get("ram") else "GPU")
        desc = (f"{ENGINES.get(step.get('model', 'trellis'), 'TRELLIS.2').split(' ·')[0]} · {step['res']} · {mode}"
                + (" · safer memory" if step["tok"] < 49152 else ""))
        self.jobStarted.emit(job, desc)
        if step.get("cpu") and int(self.settings.get("gpu", 0)) >= 0:
            self.notice.emit("Your GPU ran out of memory, so this job is continuing on the CPU. "
                             "It will be slow (often an hour or more) but it will finish. "
                             "Tip: close games, Blender or other GPU apps while making models.")
        if self.engine.state in ("ready",) and self.engine.profile.key() == prof.key():
            self._send()
        else:
            self._waiting_engine = True
            self.engine.start(prof)

    def _on_engine_state(self, state: str, detail: str):
        if not self._waiting_engine or self.current is None:
            return
        if state == "ready":
            self._waiting_engine = False
            QTimer.singleShot(0, self._send)
        elif state == "error":
            self._waiting_engine = False
            self._fail_attempt("Engine failed to start: " + detail, memory_like=True)

    def _send(self):
        job = self.current
        if job is None:
            return
        step = self.ladder[self.idx]
        s = job.data["settings"]
        if not os.path.isfile(job.image):
            # the picture is gone (moved or deleted): the engine would wait for it forever and block the queue
            job.data["status"] = "failed"; job.data["error"] = "picture missing: " + str(job.image); job.save()
            self.current = None
            self.jobFailed.emit(job, "The picture for this job is missing")
            QTimer.singleShot(200, self._next)
            return
        rerolls = len(job.data.get("om_tries", []))
        seed = (s["seed"] + 7919 * rerolls) if s["seed"] >= 0 else random.randint(0, 2**31 - 1)
        _, faces, atlas = USE[s["use"]]
        faces = min(faces, 150000) if step["res"] == 512 and s["use"] == "film" else faces
        fields = {
            "resolution": step["res"], "seed": seed, "faces": faces, "atlas": atlas,
            "webp": "off",          # PNG textures: open everywhere (Blender, Unreal, Unity)
            "model": step.get("model", "trellis"), "uv": "xatlas",
        }
        if s["bg"] == "threshold":
            fields["bg_removal"] = "threshold"
        job.data["attempts"].append({"res": step["res"], "gpu": step["gpu"], "max_tokens": step["tok"],
                                     "model": fields["model"], "seed": seed, "started": time.time()})
        job.save()
        self._t0 = time.time()
        self.engine.generate(job.image, fields)

    def _wants_ultra(self, job: Job) -> bool:
        return DETAIL.get(job.data["settings"].get("detail", "standard"), ("", 0))[1] > 0

    def _total_stages(self, job: Job) -> int:
        if job.data["settings"].get("mode") == "object":
            return 7 + 4
        return 7 + (5 if self._wants_ultra(job) else 0)

    def _on_stage(self, i: int, n: int, raw: str):
        if self.current is not None:
            self.jobStage.emit(self.current, i, self._total_stages(self.current), STAGE_NAMES.get(i, raw))

    def _on_generated(self, glb: bytes):
        job = self.current
        if job is None:
            return
        with open(job.glb, "wb") as f:
            f.write(glb)
        att = job.data["attempts"][-1]
        att.update(ended=time.time(), ok=True)
        step = self.ladder[self.idx]
        self.settings.setdefault("fail_counts", {}).pop(self._lkey(step), None)
        self.save_settings()
        job.data["result"] = {"glb": "model.glb", "bytes": len(glb), "seconds": round(time.time() - self._t0),
                              "res": step["res"], "mode": "cpu" if step.get("cpu") else "gpu",
                              "model": step.get("model", "trellis"), "seed": att["seed"]}
        if job.data["settings"].get("mode") == "object":
            job.data["status"] = "refining"; job.save()
            # the raw generated shell, live in the viewer while it is measured, fitted and cut
            try:
                st_dir = os.path.join(job.folder, "stages"); os.makedirs(st_dir, exist_ok=True)
                raw = os.path.join(st_dir, "02_raw_shell.glb"); shutil.copyfile(job.glb, raw)
                self.tools.stagePreview.emit(job.folder, "Raw shell", raw)
            except Exception:
                pass
            s = job.data["settings"]
            self.objrun.start(job.folder, s.get("category", "auto"), float(s.get("length", 0) or 0),
                              float(s.get("height", 0) or 0))
            return
        if self._wants_ultra(job):
            self._ultra_offset = 7
            self._start_ultra(job)
            return
        self._finish(job)

    # ------------------------------------------------------------- parts sheets
    PART_MAKE = ("wheel", "steer", "seat", "dash")      # parts that are made in 3-D and assembled (vehicles)

    def add_parts(self, parent: Job, sheet: str):
        import subprocess, sys
        app_dir = os.path.dirname(os.path.abspath(__file__))
        pdir = os.path.join(parent.folder, "parts")
        r = subprocess.run([sys.executable, os.path.join(app_dir, "objectmode", "parts_sheet.py"), "split", sheet, pdir,
                            "--layout", "car"], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            self.notice.emit(f"Couldn't read the parts sheet for “{parent.name}”: {(r.stderr or r.stdout)[-200:]}")
            return
        info = json.load(open(os.path.join(pdir, "parts.json")))
        # the free cells can be named by a request next to the sheet: {"extra": "rear_seat"}
        try:
            rq = json.load(open(os.path.join(parent.folder, "parts_request.json")))
        except Exception:
            rq = {}
        make = list(self.PART_MAKE)
        for cell, what in rq.items():
            if cell in info.get("parts", {}) and what in ("rear_seat",):
                for ext in (".png", "_cut.png"):
                    src = os.path.join(pdir, cell + ext)
                    if os.path.isfile(src):
                        shutil.copyfile(src, os.path.join(pdir, what + ext))
                info["parts"][what] = info["parts"][cell]
                make.append(what)
        made = []
        for part in make:
            if part not in info.get("parts", {}):
                continue
            pic = os.path.join(pdir, part + ".png")
            j = self.lib.create(pic, normalize_settings({"quality": "draft", "use": "mobile", "detail": "standard"}),
                                name=f"{parent.name} · {part}", source="parts", move=False, extras=[], prompt="")
            j.data["part_of"] = parent.folder; j.data["part"] = part; j.save()
            self.add(j); made.append(part)
        parent.data["parts"] = {"status": "making", "parts": made}; parent.save()
        self.notice.emit(f"Parts sheet for “{parent.name}”: making {', '.join(made)} as separate 3-D parts "
                         f"({len(made)} jobs), then fitting them into the vehicle.")

    def _part_done(self, job: Job):
        parent_dir = job.data.get("part_of")
        if not parent_dir or not os.path.isdir(parent_dir):
            return
        part = job.data.get("part")
        if job.status == "done" and os.path.isfile(job.glb):
            shutil.copyfile(job.glb, os.path.join(parent_dir, "parts", part + ".glb"))
        parent = Job(parent_dir, json.load(open(os.path.join(parent_dir, "job.json"))))
        want = (parent.data.get("parts") or {}).get("parts", [])
        siblings = [j for j in self.lib.all() if j.data.get("part_of") == parent_dir]
        if any(j.status in ("queued", "running", "refining") for j in siblings):
            return
        have = [p for p in want if os.path.isfile(os.path.join(parent_dir, "parts", p + ".glb"))]
        parent.data["parts"] = {"status": "assembling" if have else "failed", "parts": want, "made": have}; parent.save()
        if not have:
            self.notice.emit(f"None of the parts for “{parent.name}” could be made.")
            return
        _, target = spec_from_request(parent_dir)
        if target is None and (self.settings.get("auto_install") or os.path.isfile(os.path.join(
                os.path.expanduser("~/Games/LumenNYC/game_data/vehicles"), parent.name + ".json"))):
            target = ""          # already in the game (or auto install): put the improved one in
        self.tools.post(parent_dir, None, target, assemble=True)

    # ------------------------------------------------------------- object mode
    def _on_obj_stage(self, i, n, label):
        if self.current is not None:
            self.jobStage.emit(self.current, 7 + i, 7 + n, "Object: " + label)

    def _on_obj_done(self, rep: dict):
        job = self.current
        if job is None:
            return
        job.data["object"] = {"status": "done", "report": rep, "game": "game/", "gate": self._gate(job),
                              "tries": len(job.data.get("om_tries", [])) + (0 if job.data.get("om_final") else 1)}
        fit = rep.get("fit", {})
        self.notice.emit(f"Object Mode finished “{job.name}”: match {self._gate(job).get('iou', fit.get('iou', 0)):.2f} "
                         f"after {job.data['object']['tries']} {'try' if job.data['object']['tries'] == 1 else 'tries'}, "
                         f"{len(rep.get('game_files', []))} game files in its game/ folder.")
        # what the sheet's request asked for after making: exact width / direction / colour, then straight into the game
        recipe, target = spec_from_request(job.folder)
        if target is None and self.settings.get("auto_install"):
            target = ""
        if rep.get("category") == "car":
            # vehicles are rebuilt inside out (skeleton, cabin, shell, moving parts) with a preview per stage
            review = self.settings.get("review_stages", True)
            try:
                review = json.load(open(os.path.join(job.folder, "request.json"))).get("review", review)
            except Exception:
                pass
            self.tools.post(job.folder, recipe, target, insideout=True, review=review)
        elif recipe or target is not None:
            self.tools.post(job.folder, recipe, target)
        self._finish(job)

    OM_TRIES = 3

    def _gate(self, job: Job) -> dict:
        try:
            return json.load(open(os.path.join(job.folder, "gate.json")))
        except Exception:
            return {}

    def _on_obj_failed(self, msg: str):
        job = self.current
        if job is None:
            return
        if "does not match the views" in msg and os.path.isfile(job.glb) and not job.data.get("om_final"):
            tries = job.data.setdefault("om_tries", [])
            g = self._gate(job)
            keep = os.path.join(job.folder, f"model_try{len(tries) + 1}.glb")
            try:
                shutil.copyfile(job.glb, keep)
            except Exception:
                keep = ""
            seed = (job.data.get("result") or {}).get("seed")
            tries.append({"iou": g.get("iou", 0.0), "threshold": g.get("threshold", 0.0), "glb": os.path.basename(keep), "seed": seed})
            job.save()
            if len(tries) < self.OM_TRIES and self.ladder:
                # each new try changes what the generator sees: try 2 the solid cut-out cropped tight (bigger in
                # frame), try 3 the plain picture with the generator's own background removal
                try:
                    from PIL import Image
                    vdir = os.path.join(job.folder, "views")
                    solid = os.path.join(vdir, "34_solid.png")
                    if not os.path.isfile(solid):
                        solid = solid_cutout(vdir) or os.path.join(vdir, "34_cut.png")
                    if len(tries) == 1 and os.path.isfile(solid):
                        im = Image.open(solid).convert("RGBA")
                        bb = im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
                        if bb:
                            w, h = bb[2] - bb[0], bb[3] - bb[1]; side_ = int(max(w, h) * 1.12)
                            c = Image.new("RGBA", (side_, side_), (0, 0, 0, 0))
                            c.paste(im.crop(bb), ((side_ - w) // 2, (side_ - h) // 2))
                            c.save(os.path.join(vdir, "34_tight.png")); job.data["input"] = "views/34_tight.png"
                    elif len(tries) == 2 and os.path.isfile(os.path.join(vdir, "34.png")):
                        job.data["input"] = "views/34.png"
                    job.save()
                except Exception as e:
                    self.log.emit(f"── object: input change for the next try failed ({e})")
                self.notice.emit(f"“{job.name}”: try {len(tries)} matched its pictures {g.get('iou', 0):.2f} "
                                 f"(needs {g.get('threshold', 0):.2f}). Making it again automatically with a new seed "
                                 f"({len(tries) + 1} of {self.OM_TRIES})…")
                self.log.emit(f"── object: automatic re-roll {len(tries) + 1}/{self.OM_TRIES} (match {g.get('iou', 0):.2f})")
                job.data["status"] = "running"; job.save()
                QTimer.singleShot(1500, self._attempt)
                return
            best = max((t for t in tries if t.get("glb")), key=lambda t: t.get("iou", 0), default=None)
            if best and best["iou"] >= best["threshold"] - 0.07:
                shutil.copyfile(os.path.join(job.folder, best["glb"]), job.glb)
                job.data["om_final"] = True
                if (job.data.get("result") or {}).get("seed") is not None:
                    job.data["result"]["seed"] = best.get("seed")
                job.save()
                self.notice.emit(f"“{job.name}”: keeping the best of {len(tries)} tries (match {best['iou']:.2f}) and finishing it.")
                s = job.data["settings"]
                self.objrun.start(job.folder, s.get("category", "auto"), float(s.get("length", 0) or 0),
                                  float(s.get("height", 0) or 0), env={"FORGE_ACCEPT": "1"})
                return
            msg = (f"{len(tries)} automatic tries didn't match the pictures (best {best['iou']:.2f} of {best['threshold']:.2f} needed). "
                   "A cleaner sheet (plain background, whole object in each view) usually fixes this.") if best else msg
        job.data["object"] = {"status": "failed", "error": msg}
        self.notice.emit(f"Object Mode didn't finish for “{job.name}” ({msg}); the AI model is kept.")
        self._finish(job)

    # ------------------------------------------------------------- ultra
    def _start_ultra(self, job: Job):
        job.data["status"] = "refining"
        job.save()
        size = DETAIL.get(job.data["settings"].get("detail", "ultra"), ("", 4096))[1] or 4096
        self._ultra_t0 = time.time()
        self.ultra.start(job.folder, job.glb, job.image, job.extras, size=size,
                         height=float(job.data["settings"].get("height", 0) or 0), prompt=job.prompt)

    def _on_ultra_stage(self, i, n, label):
        if self.current is not None:
            tot = self._ultra_offset + n
            self.jobStage.emit(self.current, self._ultra_offset + i, tot, "Ultra: " + label)

    def _on_ultra_done(self, rep: dict):
        job = self.current
        if job is None:
            return
        job.data["ultra"] = {"status": "done", "glb": "model_ultra.glb", "blend": "model_ultra.blend",
                             "seconds": round(time.time() - self._ultra_t0), "report": rep,
                             "face_used": rep.get("face_used"), "face_lock": rep.get("face_lock"),
                             "score": rep.get("match_score"), "rig": rep.get("rig", False),
                             "pictures": rep.get("pictures_used", 1), "prompt": rep.get("prompt")}
        try:
            os.remove(job.thumb)       # re-make the library picture from the Ultra model
        except OSError:
            pass
        for n in rep.get("notes", []):
            self.notice.emit(n)
        self._finish(job)

    def _on_ultra_failed(self, msg: str):
        job = self.current
        if job is None:
            return
        job.data["ultra"] = {"status": "failed", "error": msg}
        self.notice.emit(f"Ultra detail didn't work for “{job.name}” ({msg}) — the standard model is kept.")
        self._finish(job)

    def _polish(self, job: Job):
        """Forge 4.2 Polish on every finished model, in the background: welds gaps, fills holes, bleeds
        texture seams, smooth shading, and 'de-oil' (even paint, real shine). The viewer switches to the
        polished model when it is ready; the original stays next to it."""
        return                  # owner's call (9 Dec): no Polish pass at all; models stay exactly as Forge makes them
        import threading, subprocess as sp
        try:
            from ultra import find_blender
        except Exception:
            return
        bl = find_blender()
        src = job.best_glb
        if not bl or not os.path.isfile(src) or src.endswith("_polished.glb"):
            return
        dst = os.path.splitext(src)[0] + "_polished.glb"
        person = bool(re.search(r"(man|woman|girl|boy|person|people|character|hero|kid|child|face)", job.name, re.I)) \
            if "re" in globals() else False
        flat = "0.0"            # de-oil made glass, lamps and the roof sign worse (owner's check, 9 Dec): seam fix only
        tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "objectmode", "polish.py")

        def work():
            r = sp.run(bl + ["-b", "--factory-startup", "--python", tool, "--", src, dst, "--flatten", flat, "--paint", "none"],
                       capture_output=True, text=True)
            ok = "POLISH_OK" in (r.stdout or "")
            self.log.emit("── polish: " + ("done → " + os.path.basename(dst) if ok else "failed " + (r.stderr or r.stdout)[-300:]))
            if ok:
                job.data["polished"] = os.path.basename(dst); job.save()
                self.jobDone.emit(job)
        threading.Thread(target=work, daemon=True).start()

    def _finish(self, job: Job):
        job.data["status"] = "done"
        job.data.pop("pending", None)
        job.save()
        self.current = None
        self.jobDone.emit(job)
        self._polish(job)
        if job.data.get("part_of"):
            self._part_done(job)
        QTimer.singleShot(200, self._next)

    # ------------------------------------------------------------- failures
    def _on_failed(self, msg: str, crashed: bool):
        if self.current is None or self.current.data.get("status") == "refining":
            return
        self._fail_attempt(msg, memory_like=crashed or bool(MEMORY_RE.search(msg)))

    def _fail_attempt(self, msg: str, memory_like: bool):
        job = self.current
        step = self.ladder[self.idx]
        if job.data["attempts"] and "ended" not in job.data["attempts"][-1]:
            job.data["attempts"][-1].update(ended=time.time(), ok=False, error=msg[-1500:])
        else:
            job.data["attempts"].append({"res": step["res"], "gpu": step["gpu"], "max_tokens": step["tok"],
                                         "ok": False, "error": msg[-1500:], "ended": time.time()})
        job.save()
        if memory_like and not step.get("cpu"):
            # A setting is skipped in future only after it ran out of memory twice
            # (one failure can just mean another app was holding GPU memory at the time).
            counts = self.settings.setdefault("fail_counts", {})
            k = self._lkey(step)
            counts[k] = counts.get(k, 0) + 1
            if counts[k] >= 2:
                bad = set(self.settings.get("failed_levels", []))
                bad.add(k)
                self.settings["failed_levels"] = sorted(bad)
            self.save_settings()
        nxt = self.idx + 1
        # Non-memory errors never fall through to the hours-long CPU path.
        while nxt < len(self.ladder) and self.ladder[nxt].get("cpu") and not memory_like:
            nxt += 1
        if nxt < len(self.ladder):
            self.idx = nxt
            n = self.ladder[nxt]
            how = ("on the CPU" if n.get("cpu") else
                   f"at {n['res']} using GPU + system RAM" if n.get("ram") else
                   f"at {n['res']}" + (" with safer memory settings" if n["tok"] < 49152 else ""))
            if n.get("model", "trellis") != step.get("model", "trellis"):
                how = "with TRELLIS.2 instead"
            why = "Not enough GPU memory for that setting" if memory_like else f"That try failed ({msg.splitlines()[0][:100]})"
            self.notice.emit(f"{why} — retrying {how} automatically…")
            QTimer.singleShot(1500, self._attempt)
            return
        job.data["status"] = "failed"
        job.data["error"] = msg[-1500:]
        job.save()
        self.current = None
        self.jobFailed.emit(job, msg)
        if job.data.get("part_of"):
            self._part_done(job)
        QTimer.singleShot(500, self._next)
