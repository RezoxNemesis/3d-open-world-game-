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
        if not keep(mw @ v.co, w):
            kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    # remove tiny islands / helpers
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.material_index = 0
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
                  _mat("cloth_top_" + kind, color, rough, sheen=0.3))


def bottoms(body, arm, L, color, kind="jeans"):
    """jeans / trousers (to the ankle), shorts (mid thigh), leggings (skin tight, to the ankle)"""
    hem = {"jeans": L["ankle"] + 0.035, "trousers": L["ankle"] + 0.02, "shorts": L["thigh_mid"] - 0.02,
           "leggings": L["ankle"] + 0.05}[kind]
    top_z = L["waist"] if kind != "leggings" else L["waist"] + 0.03

    def keep(p, w):
        return hem < p.z < top_z and _wsum_d(w, ARMS) < 0.05
    off = {"jeans": 0.007, "trousers": 0.010, "shorts": 0.008, "leggings": 0.003}[kind]
    rough = {"jeans": 0.9, "trousers": 0.75, "shorts": 0.85, "leggings": 0.45}[kind]
    return _shell(body, "bottom_" + kind, keep, off, 0.003, _mat("cloth_bottom_" + kind, color, rough, sheen=0.2))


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
    m.materials.append(_mat("cloth_" + name, color, 0.8, sheen=0.4))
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


def garments(body, arm, specs):
    L = _levels(arm)
    made = []
    for s in specs:
        t, col = s["type"], s.get("color", (0.2, 0.2, 0.25))
        if t in ("tee", "tank", "crop", "blouse", "jacket"):
            made.append(top(body, arm, L, col, t))
        elif t in ("jeans", "trousers", "shorts", "leggings"):
            made.append(bottoms(body, arm, L, col, t))
        elif t == "skirt":
            made.append(skirt(body, arm, L, col, hem=L["knee"] + s.get("above_knee", 0.08), flare=s.get("flare", 0.08)))
        elif t == "miniskirt":
            made.append(skirt(body, arm, L, col, hem=L["thigh_mid"] - 0.02, flare=0.05, name="miniskirt", rings=6))
        elif t == "dress":
            made.append(top(body, arm, L, col, s.get("top", "tank")))
            made.append(skirt(body, arm, L, col, hem=L["knee"] + s.get("above_knee", 0.05), flare=s.get("flare", 0.12),
                              name="dress_skirt"))
    return made
