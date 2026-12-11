"""Lumen City dialogue → game clips.
    python3 dialogue_build.py <story/dialogue dir> <voltune renders dir> <out dir>
For every script (mNN_*.txt, barks_*.txt) and its VolTune CLI render (<renders>/<name>/scene.wav, scene.json,
lipsync.json): one 48 kHz mono WAV per *script line* (VolTune splits lines into sentences; they are regrouped here),
named <name>_<NN>.wav, and one manifest.json for the game:
  [{id, scene, group, speaker, hi, en, wav, dur, mouth: [0..1 per 1/30 s]}]
group = the "## group" heading for barks (empty for mission lines). en = the "# EN:" line above the spoken line."""
import json
import os
import re
import sys
import wave

import numpy as np

SRC, REN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
LINE = re.compile(r"^\s*\[?([A-Za-z][\w ]*?)\]?\s*(?:\(([^)]*)\))?\s*:\s*(.*)$")


def norm(s):
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", s)
    return re.sub(r"[\s\.\,\!\?।…\-—\"'“”]+", "", s)


def parse(path):
    """(speaker, hindi text, en, group) per spoken line, in order"""
    out, en, group = [], "", ""
    for raw in open(path, encoding="utf-8"):
        l = raw.rstrip("\n")
        if l.startswith("## "):
            group = l[3:].split("—")[0].strip(); continue
        if l.startswith("# EN:"):
            en = l[5:].strip()
            # stage directions are for the voice, not the subtitle: "(beat)", "(on the phone)", "(to Vikas)" go;
            # a line that is only a sound ("(gasps)") keeps it
            bare = re.sub(r"\s*\([^)]*\)\s*", " ", en).strip()
            en = re.sub(r"\s{2,}", " ", bare) if bare else en
            continue
        if not l.strip() or l.startswith("#") or l.startswith("//") or l.startswith("@") or l.strip() == "---":
            continue
        m = LINE.match(l)
        if not m:
            continue                                  # stage directions like "(kicks the crate)"
        sp, mood, text = m.group(1).strip(), m.group(2), m.group(3).strip()
        out.append({"speaker": sp, "hi": text, "en": en, "group": group})
        en = ""
    return out


def read_wav(p):
    w = wave.open(p, "rb")
    sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
    a = np.frombuffer(w.readframes(n), dtype=np.int16 if sw == 2 else np.int32).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    return a / (32768.0 if sw == 2 else 2147483648.0), sr


def write_wav(p, a, sr):
    a = np.clip(a, -1, 1)
    w = wave.open(p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((a * 32767).astype(np.int16).tobytes()); w.close()


manifest = []
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".txt"):
        continue
    name = f[:-4]
    rd = os.path.join(REN, name)
    if not os.path.isfile(os.path.join(rd, "scene.json")):
        print("not rendered:", name); continue
    lines = parse(os.path.join(SRC, f))
    sc = json.load(open(os.path.join(rd, "scene.json"), encoding="utf-8"))
    segs = sc["timeline"]
    lip = json.load(open(os.path.join(rd, "lipsync.json"), encoding="utf-8")) if os.path.isfile(os.path.join(rd, "lipsync.json")) else {}
    audio, sr = read_wav(os.path.join(rd, "scene.wav"))
    fps = sc.get("fps", 30)
    # walk the timeline: a segment belongs to the current line while the speaker matches and its words continue the
    # line's words; performed sounds ("Haaah...", "Heh.", "Oh!" - Latin text) stick to the line they are in
    assign = [[] for _ in lines]
    li, pos = 0, 0
    for sg in segs:
        sn = norm(re.sub(r"[A-Za-z]+", "", sg["text"]))
        while li < len(lines):
            want = norm(lines[li]["hi"])
            same = sg["speaker"] == lines[li]["speaker"]
            if same and sn == "":
                break
            if same and sn and want[pos:].startswith(sn):
                break
            if same and sn and not assign[li] and want.startswith(sn[:4]):
                break                                   # first words differ a little (VolTune punctuation): take it
            if not assign[li] and same and want == "":
                break
            if same and assign[li] and (li + 1 >= len(lines) or lines[li + 1]["speaker"] != sg["speaker"]):
                break                                   # more of the same speaker before someone else talks

            li += 1; pos = 0
        if li >= len(lines):
            print("  ! extra segment in", name, sg["text"][:30]); continue
        assign[li].append(sg)
        pos += len(sn)
    for i, L in enumerate(lines):
        if not assign[i]:
            print("  ! no audio for", name, i + 1, L["speaker"], L["hi"][:30]); continue
        first, last = assign[i][0], assign[i][-1]
        t0, t1 = max(0.0, first["start"] - 0.05), last["end"] + 0.12
        clip = audio[int(t0 * sr):int(t1 * sr)]
        fade = min(len(clip) // 4, int(0.01 * sr))
        if fade > 0:
            clip[:fade] *= np.linspace(0, 1, fade); clip[-fade:] *= np.linspace(1, 0, fade)
        lid = "%s_%02d" % (name, i + 1)
        write_wav(os.path.join(OUT, lid + ".wav"), clip, sr)
        tr = (lip.get("tracks") or {}).get(L["speaker"]) or {}
        op = tr.get("open", []) if isinstance(tr, dict) else tr
        mouth = [round(float(v), 2) for v in op[int(t0 * fps):int(t1 * fps)]]
        manifest.append({"id": lid, "scene": name, "group": L["group"], "speaker": L["speaker"], "hi": L["hi"],
                         "en": L["en"], "wav": lid + ".wav", "dur": round(t1 - t0, 3), "mouth": mouth})
    print(name, len(lines), "lines from", len(segs), "segments")
json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("CLIPS", len(manifest))
