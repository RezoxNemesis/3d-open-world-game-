"""Procedural clothing for MPFB people (Blender), fitted to the body and skinned to the same rig:
tops (tee, tank, crop, blouse, jacket), bottoms (jeans, trousers, shorts, leggings), skirts and dresses.

Shell garments are copies of the body surface for a region, pushed out along the normals and given a little
thickness - so they follow the body exactly and deform with it (they keep the body's vertex weights).
Skirts are lofted cones measured from the body's cross-sections, skinned by copying the nearest body weights.

garments(body, arm, specs)   specs: [{"type": "crop", "color": [r,g,b], ...}, ...]"""
import math
import bmesh
import bpy
from mathutils import Vector

ARMS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
LOWER_ARMS = ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")


def _mat(name, rgb, rough=0.8, sheen=0.0, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


def _levels(arm):
    def z(b):
        return (arm.matrix_world @ arm.data.bones[b].head_local).z
    L = {"pelvis": z("pelvis"), "knee": z("calf_l"), "ankle": z("foot_l"), "neck": z("neck_01"),
         "shoulder": z("upperarm_l"), "spine2": z("spine_02"), "spine3": z("spine_03")}
    L["waist"] = L["pelvis"] + 0.10
    L["chest"] = L["spine3"] + 0.02
    L["thigh_mid"] = (L["pelvis"] + L["knee"]) / 2
    return L


def _wsum(o, v, prefixes):
    names = {g.index: g.name for g in o.vertex_groups}
    return sum(g.weight for g in v.groups if names.get(g.group, "").startswith(prefixes))


def _shell(body, name, keep, offset, thick, mat):
    o = body.copy()
    o.data = body.data.copy()
    o.name = name
    bpy.context.scene.collection.objects.link(o)
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    dvl = bm.verts.layers.deform.active
    names = {g.index: g.name for g in o.vertex_groups}
    mw = o.matrix_world
    kill = []
    for v in bm.verts:
        w = {names[k]: x for k, x in v[dvl].items()} if dvl else {}
        if any(("helper" in n.lower() or "joint" in n.lower()) for n in w) or not keep(mw @ v.co, w):
            kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset
    # cloth, not skin: smooth away the anatomy and the stair-stepped cut edges
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:            # smoothing shrinks a shell: put it back over the skin
        v.co += v.normal * 0.006
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.002
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.material_index = 0
        p.use_smooth = True
    if thick > 0:
        s = o.modifiers.new("thick", "SOLIDIFY")
        s.thickness = thick
        s.offset = 1.0
        # keep the armature last
        arm_md = [m for m in o.modifiers if m.type == "ARMATURE"]
        for m in arm_md:
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_move_to_index(modifier=m.name, index=len(o.modifiers) - 1)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="thick")
    return o


def _wsum_d(w, prefixes):
    return sum(x for n, x in w.items() if n.startswith(prefixes))


def top(body, arm, L, color, kind="tee"):
    """tee (short sleeves), tank (no sleeves), crop (bare midriff), blouse (3/4 sleeves), jacket (long, thicker)"""
    bottom = {"tee": L["pelvis"] + 0.02, "tank": L["pelvis"] + 0.03, "crop": L["spine2"] + 0.04,
              "blouse": L["pelvis"] + 0.0, "jacket": L["pelvis"] - 0.07}[kind]
    neck = L["neck"] - (0.07 if kind in ("tank", "crop") else 0.035)

    def keep(p, w):
        if p.z < bottom or p.z > neck:
            return False
        a = _wsum_d(w, ARMS)
        if kind in ("tank", "crop"):
            return a < 0.35
        if kind == "tee":
            return _wsum_d(w, LOWER_ARMS) < 0.05 and (a < 0.4 or p.z > L["shoulder"] - 0.16)
        if kind == "blouse":
            return _wsum_d(w, ("hand", "thumb", "index", "middle", "ring", "pinky")) < 0.05 and \
                _wsum_d(w, ("lowerarm",)) < 0.6
        return _wsum_d(w, ("hand", "thumb", "index", "middle", "ring", "pinky")) < 0.05
    rough = 0.55 if kind == "jacket" else 0.85
    return _shell(body, "top_" + kind, keep, 0.009 if kind != "jacket" else 0.016, 0.003,
                  _mat("cloth_top_" + kind, color, rough))


def bottoms(body, arm, L, color, kind="jeans"):
    """jeans / trousers (to the ankle), shorts (mid thigh), leggings (skin tight, to the ankle)"""
    hem = {"jeans": L["ankle"] + 0.035, "trousers": L["ankle"] + 0.02, "shorts": L["thigh_mid"] - 0.02,
           "leggings": L["ankle"] + 0.05}[kind]
    top_z = L["waist"] if kind != "leggings" else L["waist"] + 0.03

    def keep(p, w):
        return hem < p.z < top_z and _wsum_d(w, ARMS) < 0.05
    off = {"jeans": 0.007, "trousers": 0.010, "shorts": 0.008, "leggings": 0.003}[kind]
    rough = {"jeans": 0.9, "trousers": 0.75, "shorts": 0.85, "leggings": 0.45}[kind]
    return _shell(body, "bottom_" + kind, keep, off, 0.003, _mat("cloth_bottom_" + kind, color, rough))


def skirt(body, arm, L, color, hem=None, flare=0.10, name="skirt", rings=10, seg=40):
    """a lofted skirt from the waist to the hem, measured on the body's hips and thighs"""
    me = body.data
    mw = body.matrix_world
    names = {g.index: g.name for g in body.vertex_groups}
    pts = []
    for v in me.vertices:
        w = {names[g.group]: g.weight for g in v.groups}
        if _wsum_d(w, ARMS) < 0.05:
            pts.append(mw @ v.co)
    waist = L["waist"]
    hem = hem if hem is not None else L["knee"] + 0.08
    cx = sum(p.x for p in pts if abs(p.z - L["pelvis"]) < 0.03) / max(1, sum(1 for p in pts if abs(p.z - L["pelvis"]) < 0.03))
    cy = sum(p.y for p in pts if abs(p.z - L["pelvis"]) < 0.03) / max(1, sum(1 for p in pts if abs(p.z - L["pelvis"]) < 0.03))
    bm = bmesh.new()
    rows = []
    rmax = 0.0
    for i in range(rings + 1):
        u = i / rings
        z = waist + (hem - waist) * u
        band = [p for p in pts if abs(p.z - z) < 0.025]
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            dx, dy = math.cos(a), math.sin(a)
            # body extent in this direction at this height
            r = max([((p.x - cx) * dx + (p.y - cy) * dy) for p in band] + [0.10])
            rmax = max(rmax, r) if u < 0.4 else rmax
            rr = max(r, rmax * (1.0 - 0.15 * u)) + 0.012 + flare * u * u
            row.append(bm.verts.new((cx + dx * rr, cy + dy * rr, z)))
        rows.append(row)
    for i in range(rings):
        for k in range(seg):
            a, b, c, d = rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][(k + 1) % seg], rows[i + 1][k]
            bm.faces.new((a, b, c, d))
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    m.materials.append(_mat("cloth_" + name, color, 0.8))
    for pl in m.polygons:
        pl.use_smooth = True
    s = o.modifiers.new("thick", "SOLIDIFY")
    s.thickness = 0.004
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="thick")
    # weights: copy from the nearest body surface, legs blended so it swings with the walk
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    dt = o.modifiers.new("dt", "DATA_TRANSFER")
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.modifier_apply(modifier="dt")
    am = o.modifiers.new("Armature", "ARMATURE")
    am.object = arm
    o.parent = body.parent
    return o


def _bone_head(arm, b):
    return arm.matrix_world @ arm.data.bones[b].head_local


def _body_pts(body, groups=None, exclude=ARMS, minw=0.3):
    """world positions of body vertices (optionally only those weighted to groups)"""
    me = body.data
    mw = body.matrix_world
    names = {g.index: g.name for g in body.vertex_groups}
    out = []
    for v in me.vertices:
        w = {names[g.group]: g.weight for g in v.groups}
        if any(("helper" in n.lower() or "joint" in n.lower()) for n in w):
            continue
        if groups is not None and _wsum_d(w, groups) < minw:
            continue
        if exclude and _wsum_d(w, exclude) > 0.05:
            continue
        out.append(mw @ v.co)
    return out


def _loft_mesh(name, path, pts, off, seg=36, slab=0.025, cap_ratio=None, flare=None):
    """tube along path (list of centres); each ring's outline = support function of nearby body points
    (a convex hull of the body section) + off - fabric bridges hollows instead of hugging the skin."""
    bm = bmesh.new()
    rows, last = [], None
    for i, c in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        t = (b - a).normalized() if (b - a).length > 1e-6 else Vector((0, 0, 1))
        ref = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        band = [p - c for p in pts if abs((p - c).dot(t)) < slab]
        radii = []
        for k in range(seg):
            ang = 2 * math.pi * k / seg
            d = u * math.cos(ang) + v * math.sin(ang)
            r = max([q.dot(d) for q in band], default=None)
            radii.append(r)
        if all(r is None for r in radii):
            radii = last or [0.05] * seg
        radii = [r if r is not None else 0.05 for r in radii]
        # gentle angular smoothing of the outline
        radii = [(radii[k - 1] + 2 * radii[k] + radii[(k + 1) % seg]) / 4 for k in range(seg)]
        last = radii
        extra = flare(i / max(1, len(path) - 1)) if flare else 0.0
        row = []
        for k in range(seg):
            ang = 2 * math.pi * k / seg
            d = u * math.cos(ang) + v * math.sin(ang)
            row.append(bm.verts.new(c + d * (radii[k] + off + extra)))
        rows.append(row)
    for i in range(len(rows) - 1):
        for k in range(seg):
            bm.faces.new((rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][(k + 1) % seg], rows[i + 1][k]))
    # outward normals whichever way the path ran (solidify then thickens inwards, never through the skin side)
    for f in bm.faces:
        c = f.calc_center_median()
        i = min(range(len(path)), key=lambda j: (path[j] - c).length)
        if f.normal.dot(c - path[i]) < 0:
            f.normal_flip()
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return m


def _skin_like(body, arm, o, mat, thick=0.003):
    o.data.materials.append(mat)
    for pl in o.data.polygons:
        pl.use_smooth = True
    bpy.context.scene.collection.objects.link(o)
    if thick:
        s = o.modifiers.new("thick", "SOLIDIFY")
        s.thickness = thick
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier="thick")
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    dt = o.modifiers.new("dt", "DATA_TRANSFER")
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier="dt")
    am = o.modifiers.new("Armature", "ARMATURE")
    am.object = arm
    o.parent = body.parent
    return o


def _join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def _centres(pts, z0, z1, n):
    out = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        band = [p for p in pts if abs(p.z - z) < 0.03]
        if band:
            out.append(Vector((sum(p.x for p in band) / len(band), sum(p.y for p in band) / len(band), z)))
        elif out:
            out.append(Vector((out[-1].x, out[-1].y, z)))
    return out


def _chain(arm, bones, t_end):
    """points along a bone chain from its first head, t_end = fraction of the total length to stop at"""
    hs = [_bone_head(arm, b) for b in bones]
    segs = list(zip(hs, hs[1:]))
    total = sum((b - a).length for a, b in segs)
    stop = total * t_end
    out, acc = [hs[0]], 0.0
    for a, b in segs:
        L = (b - a).length
        n = max(2, int(L / 0.03))
        for i in range(1, n + 1):
            d = acc + L * i / n
            if d > stop:
                return out
            out.append(a.lerp(b, i / n))
        acc += L
    return out


def top2(body, arm, L, color, kind="tee"):
    """torso as one loft from the hem up to the collar (fabric bridges the chest and drapes over the shoulders,
    no separate shoulder piece, so no crease or gap where pieces meet); sleeves lofted along the arms and started
    inside the shoulder so the sleeve always meets the body of the top. tank/crop end as a clean tube top."""
    mat = _mat("cloth_top_" + kind, color, 0.55 if kind == "jacket" else 0.85)
    bottom = {"tee": L["pelvis"] + 0.02, "tank": L["pelvis"] + 0.03, "crop": L["spine2"] + 0.04,
              "blouse": L["pelvis"], "jacket": L["pelvis"] - 0.07}[kind]
    top_z = L["shoulder"] - 0.05 if kind in ("tank", "crop") else L["neck"] - 0.035
    torso_pts = _body_pts(body)
    path = _centres(torso_pts, bottom, top_z, 18)
    # a top sits outside the waistband of any bottoms (bottoms use about 9 mm), never at the same distance
    off = 0.03 if kind == "jacket" else 0.016
    parts = [_skin_like(body, arm, bpy.data.objects.new("torso", _loft_mesh("torso", path, torso_pts, off)), mat)]
    sleeve = {"tee": 0.32, "blouse": 0.72, "jacket": 0.97}.get(kind)
    if sleeve:
        for sd in ("l", "r"):
            pts = _body_pts(body, groups=("upperarm_" + sd, "lowerarm_" + sd), exclude=None, minw=0.4)
            path = _chain(arm, ["upperarm_" + sd, "lowerarm_" + sd, "hand_" + sd], sleeve)
            # start 7 cm inside the shoulder, back towards the clavicle
            sh = _bone_head(arm, "upperarm_" + sd)
            d = (path[1] - path[0]).normalized() if len(path) > 1 else Vector((0, 0, -1))
            path = [sh - d * 0.07, sh - d * 0.035] + path
            mm = _loft_mesh("sleeve", path, pts, off + 0.002, seg=20, slab=0.035)
            parts.append(_skin_like(body, arm, bpy.data.objects.new("sleeve_" + sd, mm), mat))
    return _join(parts, "top_" + kind)


def bottoms2(body, arm, L, color, kind="jeans"):
    """hips lofted from the waist to the crotch, each leg lofted down its thigh/calf"""
    mat = _mat("cloth_bottom_" + kind, color, {"jeans": 0.9, "trousers": 0.75, "shorts": 0.85, "leggings": 0.45}[kind])
    off = {"jeans": 0.007, "trousers": 0.012, "shorts": 0.009, "leggings": 0.003}[kind]
    crotch = _bone_head(arm, "thigh_l").z - 0.07
    top_z = L["waist"] + (0.03 if kind == "leggings" else 0.0)
    hip_pts = _body_pts(body)
    parts = [_skin_like(body, arm, bpy.data.objects.new("hips", _loft_mesh("hips", _centres(hip_pts, crotch - 0.05, top_z, 9), hip_pts, off + 0.002)), mat)]
    frac = {"shorts": 0.45, "jeans": 0.97, "trousers": 0.99, "leggings": 0.95}[kind]
    for sd in ("l", "r"):
        pts = _body_pts(body, groups=("thigh_" + sd, "calf_" + sd), exclude=ARMS, minw=0.4)
        path = _chain(arm, ["thigh_" + sd, "calf_" + sd, "foot_" + sd], frac)
        path = [p for p in path if p.z < crotch + 0.06]
        flare = (lambda u: 0.012 * u) if kind == "trousers" else None
        mm = _loft_mesh("leg", path, pts, off + 0.003, seg=24, slab=0.035, flare=flare)
        parts.append(_skin_like(body, arm, bpy.data.objects.new("leg_" + sd, mm), mat))
    return _join(parts, "bottom_" + kind)


def hide_under(body, keep):
    """delete the body faces fully covered by a garment (no skin poking through when walking)"""
    me = body.data
    names = {g.index: g.name for g in body.vertex_groups}
    mw = body.matrix_world
    inside = [keep(mw @ v.co, {names[g.group]: g.weight for g in v.groups}) for v in me.vertices]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    dead = [f for f in bm.faces if all(inside[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(me)
    bm.free()
    return len(dead)


def garments(body, arm, specs):
    L = _levels(arm)
    zs = [(body.matrix_world @ v.co).z for v in body.data.vertices]
    print("GLEVELS", {k: round(v, 3) for k, v in L.items()}, "body z", round(min(zs), 3), round(max(zs), 3),
          "groups", [g.name for g in body.vertex_groups][:12], len(body.vertex_groups))
    made = []
    for s in specs:
        t, col = s["type"], s.get("color", (0.2, 0.2, 0.25))
        if t in ("tee", "tank", "crop", "blouse", "jacket"):
            made.append(top2(body, arm, L, col, t))
        elif t in ("jeans", "trousers", "shorts", "leggings"):
            made.append(bottoms2(body, arm, L, col, t))
        elif t == "skirt":
            made.append(skirt(body, arm, L, col, hem=L["knee"] + s.get("above_knee", 0.08), flare=s.get("flare", 0.08)))
        elif t == "miniskirt":
            made.append(skirt(body, arm, L, col, hem=L["thigh_mid"] - 0.02, flare=0.05, name="miniskirt", rings=6))
        elif t == "dress":
            made.append(top2(body, arm, L, col, s.get("top", "tank")))
            made.append(skirt(body, arm, L, col, hem=L["knee"] + s.get("above_knee", 0.05), flare=s.get("flare", 0.12),
                              name="dress_skirt"))
    # skin that is always covered goes: torso under any top, hips under any bottom (margins keep the edges)
    tops = [s for s in specs if s["type"] in ("tee", "blouse", "jacket", "tank", "dress")]
    bots = [s for s in specs if s["type"] in ("jeans", "trousers", "leggings", "shorts")]
    if False and tops:     # (removing covered skin left see-through holes where a garment dips)
        lo = L["pelvis"] + 0.09
        hide_under(body, lambda p, w: lo < p.z < L["chest"] - 0.04 and _wsum_d(w, ARMS) < 0.02)
    if False and bots:
        hem = {"shorts": L["thigh_mid"] + 0.03}.get(bots[0]["type"], L["knee"] + 0.06)
        hide_under(body, lambda p, w: hem < p.z < L["pelvis"] and _wsum_d(w, ARMS) < 0.02)
    return made
