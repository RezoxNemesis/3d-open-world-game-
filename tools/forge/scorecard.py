"""OREZ Forge · score card for a finished build: does it match its sheet, is it complete, does everything that should
move move, will it run well in the game. Writes <job>/scorecard.json and prints one 'SCORE ...' line per check.
    python scorecard.py <job dir>
Grade: A (ready), B (usable, notes), C (needs a fix before the game)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)


def faces_of(path):
    try:
        import adjust
        g = adjust.Glb(path); n = 0
        for m in g.js.get("meshes", []):
            for pr in m["primitives"]:
                if "indices" in pr:
                    n += g.js["accessors"][pr["indices"]]["count"] // 3
        return n
    except Exception:
        return None


def card(job):
    rep = json.load(open(os.path.join(job, "object_report.json")))
    name, cat = rep["name"], rep.get("category", "prop")
    gdir = os.path.join(job, "game")
    info = json.load(open(os.path.join(gdir, name + ".json"))) if os.path.isfile(os.path.join(gdir, name + ".json")) else {}
    items, issues, notes = [], [], []

    def add(key, value, ok, text):
        items.append({"check": key, "value": value, "ok": ok, "text": text})
        (notes if ok is None else issues if not ok else []).append(text)

    # 1 the sheet
    sc = os.path.join(job, "views", "sheet_check.json")
    if os.path.isfile(sc):
        w = json.load(open(sc)).get("warnings", [])
        add("sheet", len(w), None if w else True, f"sheet check: {len(w)} warning(s)" + (": " + w[0] if w else ""))
    # 2 shape vs the sheet (gate) and completeness
    gp = os.path.join(job, "gate.json")
    if os.path.isfile(gp):
        g = json.load(open(gp))
        add("match", g.get("iou"), g.get("ok", False), f"shape matches the sheet {g.get('iou', 0):.2f} (needs {g.get('threshold', 0):.2f})")
        miss = {v: m for v, m in (g.get("missing") or {}).items() if m.get("frac", 0) > 0.06}
        add("complete", len(miss), not miss,
            "nothing missing from any view" if not miss else "missing: " + ", ".join(f"{m['where']} of {v} ({m['frac'] * 100:.0f}%)" for v, m in miss.items()))
    # 3 size against what was asked
    req = {}
    rp = os.path.join(job, "request.json")
    if os.path.isfile(rp):
        try: req = json.load(open(rp))
        except Exception: req = {}
    if info.get("min") and info.get("max"):
        L = info["max"][1] - info["min"][1]; W = info["max"][0] - info["min"][0]; H = info["max"][2] - info["min"][2]
        txt = f"size {L:.2f} × {W:.2f} × {H:.2f} m"
        ok = True
        for k, v in (("length", L), ("width", W), ("height", H)):
            if req.get(k):
                d = abs(v - float(req[k])) / float(req[k])
                txt += f"; {k} {d * 100:.0f}% from the asked {float(req[k]):.2f}"
                ok = ok and d < 0.06
        add("size", [round(L, 2), round(W, 2), round(H, 2)], ok, txt)
    # 4 symmetry
    sym = info.get("symmetry") or {}
    if "asymmetric" in sym:
        add("symmetry", sym["asymmetric"], sym["asymmetric"] < 0.05 or "repaired" in sym,
            f"left/right agree on {100 - sym['asymmetric'] * 100:.0f}% of the sides" + (f" ({sym['repaired']})" if "repaired" in sym else ""))
    # 5 moving parts (vehicles)
    parts = info.get("parts") or {}
    if cat == "car":
        doors = [k for k in parts if k.startswith("door_")]
        wins = [k for k in parts if k.startswith("win_")]
        add("doors", len(doors), len(doors) >= 2, f"{len(doors)} doors on hinges, {len(wins)} sliding windows")
        add("bonnet", "bonnet" in parts, True if "bonnet" in parts else None, "bonnet opens" if "bonnet" in parts else "no bonnet found (fine for vans/trucks with a cab-over)")
        add("boot", "boot" in parts, True if "boot" in parts else None, "boot lid opens" if "boot" in parts else "no boot lid (hatchback/van/truck)")
        lights = info.get("lights") or {}
        add("lights", sorted(lights), bool(lights.get("head")) or None, "lamps: " + (", ".join(sorted(lights)) or "none found"))
        add("steering", "steer" in info, True if "steer" in info else None, "steering wheel in place" if "steer" in info else "no steering wheel")
        clr = info.get("clearance") or {}
        if clr:
            bad = clr.get("seat_head_room_m", 1) < 0 or clr.get("steering_to_seat_m", 1) < 0.2
            add("clearance", clr, not bad, "cabin clearance: " + ", ".join(f"{k} {v}" for k, v in clr.items()))
    # 6 game cost
    fb = faces_of(os.path.join(gdir, name + "_body.glb"))
    if fb:
        add("faces", fb, fb < 300000, f"{fb:,} faces up close (a hero car: up to 300k; the far copy covers distance)")
    lod = os.path.isfile(os.path.join(gdir, name + "_lod.glb"))
    add("far_copy", lod, True if lod else None, "far copy for distance" if lod else "no far copy (whole model drawn at every distance)")
    grade = "C" if issues else ("B" if notes else "A")
    res = {"name": name, "category": cat, "grade": grade, "items": items, "issues": issues, "notes": notes}
    json.dump(res, open(os.path.join(job, "scorecard.json"), "w"), indent=1)
    return res


if __name__ == "__main__":
    r = card(sys.argv[1])
    for it in r["items"]:
        mark = "✓" if it["ok"] is True else ("✗" if it["ok"] is False else "·")
        print(f"SCORE {mark} {it['text']}")
    print(f"SCORE grade {r['grade']}" + (f" — fix: {'; '.join(r['issues'])}" if r["issues"] else ""))
