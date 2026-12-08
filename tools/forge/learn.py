"""OREZ Forge · learning from what you approve and fix.
Every approval, redo and adjustment is written to ~/Applications/OrezForge/learn.json (per category). When the same
fix keeps being made (the same setting moved the same way in at least 2 of the last 3 fixes of that category), Forge
starts making new builds with that fix already in, and says so. Nothing is learned from a single fix.
    python learn.py show                     # what has been learned
    python learn.py forget [category]        # start again
"""
import json
import os
import sys
import time

STORE = os.path.expanduser("~/Applications/OrezForge/learn.json")
LEARNABLE = ("brightness", "contrast", "saturation", "gamma", "roughness", "metallic", "hue")


def _load():
    try:
        return json.load(open(STORE))
    except Exception:
        return {"events": []}


def _save(d):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".tmp"
    json.dump(d, open(tmp, "w"), indent=1); os.replace(tmp, STORE)


def record(kind, category, job="", recipe=None, note=""):
    """kind: 'approve' | 'redo' | 'adjust' | 'reject'."""
    d = _load()
    d["events"].append({"t": int(time.time()), "kind": kind, "category": category or "prop", "job": os.path.basename(job),
                        "recipe": recipe or {}, "note": note})
    d["events"] = d["events"][-400:]
    _save(d)


def _flat(recipe):
    out = {}
    for k in LEARNABLE:
        if k in recipe and isinstance(recipe[k], (int, float)):
            out[k] = float(recipe[k])
    for mk, mv in (recipe.get("materials") or {}).items():
        for k in LEARNABLE:
            if isinstance(mv, dict) and isinstance(mv.get(k), (int, float)):
                out[f"{mk}.{k}"] = float(mv[k])
    return out


def suggest(category):
    """The fix to build in by default for this category (an adjust recipe), and why. Empty when nothing is settled."""
    ev = [e for e in _load()["events"] if e["kind"] == "adjust" and e["category"] == (category or "prop")][-3:]
    if len(ev) < 2:
        return {}, ""
    flats = [_flat(e["recipe"]) for e in ev]
    keys = set().union(*flats)
    rec, why = {}, []
    for k in keys:
        vals = [f[k] for f in flats if k in f]
        neutral = 0.0 if k.endswith("hue") else 1.0 if any(x in k for x in ("brightness", "contrast", "saturation", "gamma")) else None
        if len(vals) < 2:
            continue
        if neutral is not None:
            ups = [v > neutral for v in vals]
            if not (all(ups) or not any(ups)):
                continue
        v = sum(vals) / len(vals)
        if "." in k:
            mk, kk = k.split(".", 1)
            rec.setdefault("materials", {}).setdefault(mk, {})[kk] = round(v, 3)
        else:
            rec[k] = round(v, 3)
        why.append(f"{k} {v:.2f} ({len(vals)} of your last {len(ev)} fixes)")
    return rec, "; ".join(why)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "forget":
        d = _load(); cat = sys.argv[2] if len(sys.argv) > 2 else None
        d["events"] = [e for e in d["events"] if cat and e["category"] != cat]
        _save(d); print("forgotten", cat or "everything")
    else:
        d = _load()
        cats = sorted({e["category"] for e in d["events"]})
        for c in cats:
            r, w = suggest(c)
            n = sum(1 for e in d["events"] if e["category"] == c)
            print(f"{c}: {n} events; learned: {w or 'nothing settled yet'}")
