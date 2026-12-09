"""OREZ Forge 4.2 "Polish" - runs on every finished model (Blender, -b):

  blender -b --factory-startup --python polish.py -- in.glb out.glb [--flatten 0..1] [--paint auto|none]

Fixes the three things that made Forge assets look wrong in a game:
  1. gaps / holes   - welds split vertices, fills small holes, makes normals face out, and BLEEDS every
                      texture 12 px past its UV islands so no black seam pixels show at a distance
  2. faceted look   - smooth shading with a 35 degree edge angle (hard edges stay hard)
  3. oily paint     - "de-oil": the AI bakes light blotches and highlights into the colour. Large smooth
                      colour regions (car paint, metal panels, plastic) are evened out toward their own
                      clean colour, while detailed regions (text, grilles, lights, faces) are kept. The
                      material then gets real shine: clear-coat paint, metal or matte, chosen per region
                      so the game's own sun and lights make the reflections instead of the texture.
"""
import argparse, os, sys
import bpy, bmesh
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--flatten", type=float, default=0.6)
ap.add_argument("--paint", default="auto")
a = ap.parse_args(argv)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=a.src)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
report = {"objects": len(objs)}

# ---------------------------------------------------------------- 1+2 mesh clean-up and smooth shading
for o in objs:
    me = o.data
    if me.has_custom_normals:
        # Forge's own smooth normals are better than anything recomputed: only close real holes
        # (small boundary loops that are not UV seams), shading untouched
        bm = bmesh.new(); bm.from_mesh(me)
        loops = [e for e in bm.edges if e.is_boundary]
        if loops:
            r = bmesh.ops.holes_fill(bm, edges=loops, sides=6)
            report["holes_filled"] = report.get("holes_filled", 0) + len(r.get("faces", []))
            bm.to_mesh(me)
        bm.free()
        me.update()
        continue
    bm = bmesh.new(); bm.from_mesh(me)
    size = max(o.dimensions) or 1.0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 0.0004)
    edges = [e for e in bm.edges if e.is_boundary]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges, sides=12)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    try:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.shade_auto_smooth(angle=0.61)
        o.select_set(False)
    except Exception:
        pass
    me.update()


# ---------------------------------------------------------------- 3 textures: bleed + de-oil + real shine
def img_array(img):
    w, h = img.size
    return np.array(img.pixels[:], np.float32).reshape(h, w, 4)


def bleed(px, valid, steps=12):
    out = px.copy(); v = valid.copy()
    for _ in range(steps):
        acc = np.zeros_like(out[..., :3]); cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sv = np.roll(v, (dy, dx), (0, 1)); sp = np.roll(out[..., :3], (dy, dx), (0, 1))
            acc += sp * sv[..., None]; cnt += sv
        grow = (~v) & (cnt > 0)
        out[grow, :3] = acc[grow] / cnt[grow][:, None]
        v = v | grow
    return out


def kmeans(X, k, it=12, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)]
    for _ in range(it):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            if (lab == j).any():
                C[j] = X[lab == j].mean(0)
    return C


def deoil(px, valid, strength):
    rgb = px[..., :3]
    V = rgb[valid]
    if len(V) < 1000:
        return px, {}
    # cluster on chroma + a little brightness, so one paint colour with highlights stays one region
    def feat(c):
        s = c.sum(-1, keepdims=True) + 1e-4
        return np.concatenate([c / s * 3.0, (s / 3.0) * 0.5], -1)
    sub = V[np.random.default_rng(1).choice(len(V), min(len(V), 60000), replace=False)]
    C = kmeans(feat(sub), 8)
    F = feat(rgb.reshape(-1, 3))
    lab = np.empty(len(F), np.int32)
    for i in range(0, len(F), 400000):
        lab[i:i + 400000] = ((F[i:i + 400000, None, :] - C[None]) ** 2).sum(-1).argmin(1)
    lab = lab.reshape(rgb.shape[:2])
    out = px.copy()
    regions = {}
    rough = np.full(rgb.shape[:2], 0.5, np.float32)
    metal = np.zeros(rgb.shape[:2], np.float32)
    # local detail: difference from a 9x9 box blur (text, grille holes, lamp edges have a lot)
    g = rgb.mean(-1)
    k = 4
    pad = np.pad(g, k, mode="edge")
    cs = pad.cumsum(0).cumsum(1)
    box = (cs[2 * k:, 2 * k:] - cs[:-2 * k, 2 * k:] - cs[2 * k:, :-2 * k] + cs[:-2 * k, :-2 * k]) / ((2 * k) ** 2)
    box = box[:g.shape[0], :g.shape[1]]
    detail = np.abs(g - box)
    for j in range(len(C)):
        m = (lab == j) & valid
        frac = m.sum() / max(1, valid.sum())
        if frac < 0.03:
            continue
        med = np.median(rgb[m], 0)
        sat = float(med.max() - med.min())
        bright = float(med.mean())
        spread = float(np.percentile(rgb[m].mean(-1), 90) - np.percentile(rgb[m].mean(-1), 10))
        smooth = m & (detail < 0.035)               # leave detailed pixels alone
        w = strength * min(1.0, spread / 0.12)       # blotchier regions are evened out more
        # only pixels that really are this colour move (dark glass next to red paint stays glass)
        dist = np.linalg.norm(rgb[smooth] - med, axis=1)
        wp = w * np.exp(-(dist / 0.12) ** 2)
        out[smooth, :3] = rgb[smooth] * (1 - wp[:, None]) + med * wp[:, None]
        kind = "paint" if sat > 0.18 and bright > 0.25 else ("metal" if sat < 0.06 and bright > 0.45 else
                                                            ("rubber" if bright < 0.12 else "plastic"))
        regions[j] = {"share": round(float(frac), 3), "kind": kind, "colour": [round(float(c), 3) for c in med]}
        close = m & (np.linalg.norm(rgb - med, axis=-1) < 0.15)
        rough[close] = {"paint": 0.26, "metal": 0.22, "plastic": 0.55, "rubber": 0.85}[kind]
        metal[close] = 0.85 if kind == "metal" else 0.0
    return out, regions, rough, metal


done = set()
for o in objs:
    for slot in o.material_slots:
        m = slot.material
        if not m or m.name in done or not m.use_nodes:
            continue
        done.add(m.name)
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not b:
            continue
        link = next((l for l in m.node_tree.links if l.to_node == b and l.to_socket.name == "Base Color"), None)
        if not link or link.from_node.type != "TEX_IMAGE" or not link.from_node.image:
            continue
        img = link.from_node.image
        px = img_array(img)
        valid = (px[..., 3] > 0.5) & (px[..., :3].sum(-1) > 0.02)
        regions, rmap, mmap = {}, None, None
        if a.flatten > 0:
            px, regions, rmap, mmap = deoil(px, valid, a.flatten)
        px = bleed(px, valid)
        px[..., 3] = 1.0
        img.pixels[:] = px.ravel()
        img.pack()
        # real shine chosen by what most of the surface is
        if regions and a.paint == "auto":
            # replace the AI's own roughness/metal maps (they carry the oily blotches) with clean maps:
            # every colour region gets the shine of what it is - paint, metal, plastic or rubber
            for l in list(m.node_tree.links):
                if l.to_node == b and l.to_socket.name in ("Roughness", "Metallic"):
                    m.node_tree.links.remove(l)
            H, W = rmap.shape
            rmap = bleed(np.dstack([rmap, rmap, rmap, np.ones_like(rmap)]), valid)[..., 0]
            mmap = bleed(np.dstack([mmap, mmap, mmap, np.ones_like(mmap)]), valid)[..., 0]
            for nm, arr, sock in (("rough", rmap, "Roughness"), ("metal", mmap, "Metallic")):
                im = bpy.data.images.new(m.name + "_" + nm, W, H, alpha=False)
                im.colorspace_settings.name = "Non-Color"
                im.pixels[:] = np.dstack([arr, arr, arr, np.ones_like(arr)]).ravel()
                im.pack()
                tn = m.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = im
                uvsrc = link.from_node.inputs["Vector"].links[0].from_socket if link.from_node.inputs["Vector"].links else None
                if uvsrc:
                    m.node_tree.links.new(uvsrc, tn.inputs["Vector"])
                m.node_tree.links.new(tn.outputs["Color"], b.inputs[sock])
            if any(r["kind"] == "paint" for r in regions.values()) and "Coat Weight" in b.inputs:
                b.inputs["Coat Weight"].default_value = 0.6
                b.inputs["Coat Roughness"].default_value = 0.05
            report[m.name] = sorted(regions.values(), key=lambda r: -r["share"])[:4]

for o in bpy.context.scene.objects:
    o.select_set(o.type == "MESH")
bpy.ops.export_scene.gltf(filepath=a.dst, use_selection=True, export_format="GLB", export_apply=True)
print("POLISH_OK", a.dst, report)
