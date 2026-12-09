"""Finishing pass for a rigged car (car_rig.build_rig): game-ready textures + LODs + final FBX files.

1. Seamless tile textures generated with numpy (fabric weave, patterned seat insert, carpet, plastic grain, soft-touch,
   tyre rubber, e-coat, door vinyl, honeycomb grille mesh): base colour + normal map, 512 px, saved as PNG.
2. UVs: box projection per face, scaled per material by the real size of its tile (so the weave is ~4 mm, the insert
   pattern ~12 cm, the honeycomb ~6 cm everywhere on the car).
3. Materials rebuilt with image textures (procedural bump removed) - exports to Unreal through FBX.
4. LODs: LOD1 35 %, LOD2 12 %, LOD3 4 % of the faces (weights kept, same skeleton).
5. FBX: <name>.fbx (LOD0, textures embedded) + <name>_LOD1..3.fbx."""
import bpy, bmesh, math, os
import numpy as np

TILES = {   # material: (kind, tile size m, normal strength, colour variation)
    "SeatFabric": ("weave", 0.05, 0.9, 0.25), "SeatInsert": ("pattern", 0.12, 1.2, 0.35), "Carpet": ("carpet", 0.10, 1.0, 0.3),
    "DashPlastic": ("grain", 0.08, 0.35, 0.08), "SoftTouch": ("grain", 0.12, 0.3, 0.06), "TyreRubber": ("grain", 0.10, 0.4, 0.1),
    "FrameEcoat": ("grain", 0.25, 0.2, 0.06), "DoorVinyl": ("leather", 0.10, 0.6, 0.12), "GTMesh": ("hex", 0.06, 0.6, 0.2),
    "MatRubber": ("carpet", 0.08, 0.6, 0.15), "Belt": ("weave", 0.03, 0.8, 0.15), "GTTrimBlack": ("grain", 0.10, 0.25, 0.05),
    "Caliper": ("grain", 0.05, 0.2, 0.05), "Battery": ("grain", 0.1, 0.2, 0.05), "Hose": ("grain", 0.05, 0.3, 0.05),
}
N = 512


def _noise(beta, seed, lo=1, hi=None):
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((N, N)))
    ky = np.fft.fftfreq(N)[:, None] * N; kx = np.fft.fftfreq(N)[None, :] * N
    k = np.sqrt(kx ** 2 + ky ** 2); k[0, 0] = 1
    filt = 1 / k ** beta
    filt[k < lo] = 0
    if hi:
        filt[k > hi] = 0
    h = np.real(np.fft.ifft2(f * filt))
    return (h - h.min()) / (h.max() - h.min() + 1e-9)


def _cells(n_pts, seed):
    """periodic Worley distance (F2-F1 edges) on a torus."""
    rng = np.random.default_rng(seed)
    pts = rng.random((n_pts, 2))
    yy, xx = np.mgrid[0:N, 0:N] / N
    d1 = np.full((N, N), 9.0); d2 = np.full((N, N), 9.0)
    for px, py in pts:
        dx = np.abs(xx - px); dx = np.minimum(dx, 1 - dx)
        dy = np.abs(yy - py); dy = np.minimum(dy, 1 - dy)
        d = np.sqrt(dx * dx + dy * dy)
        m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d)); d1 = np.where(m, d, d1)
    return d1, d2


def height(kind, seed=1):
    yy, xx = np.mgrid[0:N, 0:N] / N
    if kind == "weave":           # 12 x 12 over/under threads + fibre noise
        k = 12
        wx = np.sin(2 * np.pi * k * xx) * np.sign(np.sin(np.pi * k * yy))
        wy = np.sin(2 * np.pi * k * yy) * np.sign(np.sin(np.pi * k * xx))
        h = 0.5 + 0.25 * (np.abs(wx) + np.abs(wy)) / 2 + 0.25 * _noise(0.5, seed, 40)
    elif kind == "pattern":       # the reference's swirly embossed insert: cells + fine weave
        d1, d2 = _cells(18, seed)
        ridge = np.clip((d2 - d1) * 14, 0, 1)
        h = 0.55 * ridge + 0.25 * height("weave", seed + 1) + 0.2 * _noise(1.0, seed + 2, 2)
    elif kind == "carpet":
        h = 0.7 * _noise(0.3, seed, 60) + 0.3 * _noise(1.2, seed + 3, 2)
    elif kind == "grain":
        h = 0.8 * _noise(0.6, seed, 30) + 0.2 * _noise(1.5, seed + 5, 1)
    elif kind == "leather":
        d1, d2 = _cells(160, seed)
        h = 0.7 * np.clip((d2 - d1) * 30, 0, 1) + 0.3 * _noise(0.8, seed + 7, 20)
    elif kind == "hex":           # honeycomb grille: 6 x 6 hex cells, deep holes
        s3 = math.sqrt(3)
        u = xx * 6; v = yy * 6 * s3 / s3
        best = np.full((N, N), 9.0)
        for cx in range(-1, 8):
            for cy in range(-1, 8):
                ox = cx + (0.5 if cy % 2 else 0.0)
                d = np.maximum(np.abs(u - ox) * 1.0, (np.abs(u - ox) * 0.5 + np.abs(v - cy * 1.0) * s3 / 2))
                best = np.minimum(best, d)
        h = 1 - np.clip((0.42 - best) * 12, 0, 1)
    else:
        h = _noise(1.0, seed)
    return (h - h.min()) / (h.max() - h.min() + 1e-9)


def normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * N / 64.0 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * N / 64.0 * strength
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def save_img(name, rgb, path, non_color=False):
    img = bpy.data.images.get(name) or bpy.data.images.new(name, N, N, alpha=False)
    if img.size[0] != N:
        img.scale(N, N)
    rgba = np.ones((N, N, 4), np.float32); rgba[:, :, :3] = rgb
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = path; img.file_format = "PNG"
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    img.save()
    return img


def make_textures(tex_dir):
    os.makedirs(tex_dir, exist_ok=True)
    made = {}
    for k, (mname, spec) in enumerate(TILES.items()):
        m = bpy.data.materials.get(mname)
        if not m:
            continue
        kind, tile, strength, var = spec
        h = height(kind, seed=11 + k)
        col = np.array(m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
        shade = 1 + var * (h - 0.5) * 2
        base = np.clip(col[None, None, :] * shade[:, :, None], 0, 1) ** (1 / 2.2)     # sRGB texture
        bc = save_img(mname + "_BC", base, os.path.join(tex_dir, mname + "_BC.png"))
        nm = save_img(mname + "_N", normal_map(h, strength), os.path.join(tex_dir, mname + "_N.png"), True)
        made[mname] = (bc, nm, tile, strength)
        rebuild_material(m, bc, nm)
    return made


def rebuild_material(m, bc, nm):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    for n in list(nt.nodes):
        if n.type in ("TEX_NOISE", "TEX_VORONOI", "BUMP", "TEX_COORD"):
            nt.nodes.remove(n)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bc; t.location = (-500, 200)
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nm; tn.location = (-500, -150)
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (-250, -150)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tn.outputs["Color"], nmap.inputs["Color"]); nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])


def box_uv(obj, tiles):
    me = obj.data
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    size = {}
    for i, m in enumerate(me.materials):
        size[i] = tiles[m.name][2] if (m and m.name in tiles) else 0.25
    for f in bm.faces:
        n = f.normal; a = max(range(3), key=lambda i: abs(n[i]))
        u_ax, v_ax = [(1, 2), (0, 2), (0, 1)][a]
        s = size.get(f.material_index, 0.25)
        for l in f.loops:
            l[uv].uv = (l.vert.co[u_ax] / s, l.vert.co[v_ax] / s)
    bm.to_mesh(me); bm.free()


def smooth_by_angle(o, deg=35):
    """sharp edges stay sharp (no smeared shading on thin shells after decimation)."""
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me)
    lim = math.radians(deg)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > lim) and len(e.link_faces) == 2
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me); bm.free()


def make_lods(obj, ratios=(0.35, 0.12, 0.04)):
    lods = []
    for k, r in enumerate(ratios, 1):
        o = obj.copy(); o.data = obj.data.copy(); o.name = obj.name + "_LOD%d" % k
        for c in obj.users_collection:
            c.objects.link(o)
        d = o.modifiers.new("dec", "DECIMATE"); d.ratio = r; d.use_collapse_triangulate = True
        o.modifiers.move(len(o.modifiers) - 1, 0)
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier="dec")
        smooth_by_angle(o)
        o.hide_set(True); o.hide_render = True
        lods.append(o)
    return lods


def export(arm, mesh, path):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    hidden = mesh.hide_get(); mesh.hide_set(False)
    arm.select_set(True); mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             bake_anim=False, use_armature_deform_only=False, mesh_smooth_type="FACE",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", primary_bone_axis="Y",
                             secondary_bone_axis="X", path_mode="COPY", embed_textures=True)
    mesh.hide_set(hidden)


def finish(name, out_dir):
    arm = bpy.data.objects["TaxiSkeleton"]; mesh = bpy.data.objects[name]
    for o in [o for o in bpy.data.objects if o.name.startswith(name + "_LOD")]:
        bpy.data.objects.remove(o, do_unlink=True)
    made = make_textures(os.path.join(out_dir, "textures"))
    box_uv(mesh, made)
    smooth_by_angle(mesh, 50)
    lods = make_lods(mesh)
    export(arm, mesh, os.path.join(out_dir, name + ".fbx"))
    for k, o in enumerate(lods, 1):
        export(arm, o, os.path.join(out_dir, "%s_LOD%d.fbx" % (name, k)))
    return {"textures": len(made), "lod_faces": [len(mesh.data.polygons)] + [len(o.data.polygons) for o in lods]}
