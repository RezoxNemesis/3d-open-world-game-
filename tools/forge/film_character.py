# Lumen City asset forge: a character made for the owner's films (MakeHuman / MPFB body, sculpted face, film hair as curves,
# procedural film skin) -> one game-ready .glb (baked skin, the beard and hair roots painted into the skin, hair as ribbons,
# simple PBR materials, the MakeHuman rig). The game side is src/filmbody.js.
#
# Run on the owner's PC, in Blender (the open window, or in the background):
#   blender -b <film .blend> --python tools/forge/film_character.py -- --prefix Hero --out ~/Games/LumenCity/forge/hero --name vikas_film
# The film file is never written: the work is saved as <out>/<name>_game.blend. Takes about half a minute on the RTX 3050.
#
# What it expects in the film file (the riders/*.blend layout): <Prefix>.rig, <Prefix> (body), <Prefix>.high-poly (eyes),
# <Prefix>.teeth_base, <Prefix>.eyebrow*, <Prefix>.eyelashes*, <Prefix>.*suit* (clothes), <Prefix>.shoes*, curves <Prefix>Hair,
# and optionally <Prefix>Beard, <Prefix>Brows, <Prefix>Cuff.L/.R, <Prefix>Hem.
import bpy, bmesh, os, sys, time, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

def arg(k, d=None):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return a[a.index('--' + k) + 1] if '--' + k in a else d
PRE = arg('prefix', 'Hero'); OUT = os.path.expanduser(arg('out', '~/Games/LumenCity/forge/' + PRE.lower())); NAME = arg('name', PRE.lower() + '_film')
RIBBONS = int(arg('ribbons', '3200')); S = 2048
TEX = OUT + '/tex'; os.makedirs(TEX, exist_ok=True)
C = bpy.context; sc = C.scene; D = bpy.data.objects; I = bpy.data.images; T0 = time.time()
if bpy.data.filepath and not bpy.data.filepath.startswith(OUT): bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/{NAME}_game.blend')

arm = D[PRE + '.rig']; body = D[PRE]
def find(pat): return [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(PRE) and pat in o.name]
clothes = find('suit'); shoes = find('shoes'); eyes = find('high-poly'); teeth = find('teeth'); brows = find('eyebrow'); lashes = find('eyelashes'); ribs = find('Cuff') + find('Hem')
meshes = [body] + clothes + shoes + eyes + teeth + brows + lashes + ribs
curves = {k: D.get(PRE + k) for k in ('Hair', 'Beard', 'Brows')}

# ---- 1. rest pose, standing at the origin, nothing but the person
for pb in arm.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
arm.animation_data_clear(); mw = arm.matrix_world.copy(); arm.parent = None; arm.matrix_world = mw
C.view_layer.update()
for o in meshes:
    if o.data.users > 1: o.data = o.data.copy()
    with C.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
        if o.data.shape_keys: bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
        for m in list(o.modifiers):
            if m.type == 'MASK': bpy.ops.object.modifier_apply(modifier=m.name)          # the skin hidden under clothes is cut away for good
            elif m.type == 'SUBSURF':
                if o in ribs: m.levels = 1; bpy.ops.object.modifier_apply(modifier=m.name)
                else: o.modifiers.remove(m)
    for p in o.data.polygons: p.use_smooth = True

# ---- 2. bakes (Cycles on the graphics card)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 12; sc.cycles.use_denoising = False
sc.render.bake.margin = 8; sc.render.bake.use_clear = True; sc.render.bake.use_selected_to_active = False
def bake(o, kind, size, tag):
    img = I.get(tag) or I.new(tag, size, size, alpha=True); img.colorspace_settings.name = 'sRGB' if kind == 'DIFFUSE' else 'Non-Color'
    for s in o.material_slots:
        nt = s.material.node_tree; n = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage'); n.name = 'BAKE_TARGET'; n.image = img
        for x in nt.nodes: x.select = False
        n.select = True; nt.nodes.active = n
    for x in bpy.data.objects: x.select_set(False)
    o.hide_set(False); o.select_set(True); C.view_layer.objects.active = o
    if kind == 'DIFFUSE': bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'})
    elif kind == 'NORMAL': bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    else: bpy.ops.object.bake(type=kind)
    return img
def save_jpg(img, q=90): img.filepath_raw = f'{TEX}/{img.name}.jpg'; img.file_format = 'JPEG'; img.save(quality=q)
def src_skin():       # the film skin's own colour picture (the first picture in the skin material that is not MPFB's scatter map)
    def walk(nt):
        for n in nt.nodes:
            if n.type == 'TEX_IMAGE' and n.image and 'sss' not in n.image.name.lower() and n.name != 'BAKE_TARGET': return n.image
            if n.type == 'GROUP' and n.node_tree:
                r = walk(n.node_tree)
                if r: return r
    return walk(body.material_slots[0].material.node_tree)
skin_src = src_skin()
tag = NAME.replace('_film', '')
body_c = bake(body, 'DIFFUSE', S, tag + '_body_c'); body_n = bake(body, 'NORMAL', S, tag + '_body_n'); save_jpg(body_n)
cl_tex = []
for i, o in enumerate(clothes):
    c = bake(o, 'DIFFUSE', S, f'{tag}_clothes{i}_c'); n = bake(o, 'NORMAL', S, f'{tag}_clothes{i}_n'); r = bake(o, 'ROUGHNESS', 1024, f'{tag}_clothes{i}_r')
    for im in (c, n, r): save_jpg(im)
    cl_tex.append((c, n, r))

# ---- 3. skin colour: back to the film skin's own brightness (the bake leaves out the light that travels under the skin), then
#         the beard, the brows and the roots of the hair painted in from the film's own strands
lin = lambda a: np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4); enc = lambda a: np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - 0.055)
px = np.array(body_c.pixels[:], np.float32).reshape(S, S, 4); bl = lin(px[..., :3])
if skin_src:
    sp = np.array(skin_src.pixels[:], np.float32).reshape(skin_src.size[1], skin_src.size[0], -1)[::4, ::4, :3].reshape(-1, 3)
    m = bl.reshape(-1, 3); gain = lin(sp[sp.mean(1) > 0.02]).mean(0) / m[m.mean(1) > 0.004].mean(0); bl = np.clip(bl * gain[None, None, :] * 0.94, 0, 1)
me = body.data; me.calc_loop_triangles(); verts = [v.co.copy() for v in me.vertices]; tris = [tuple(t.vertices) for t in me.loop_triangles]; tl = [tuple(t.loops) for t in me.loop_triangles]
bvh = BVHTree.FromPolygons(verts, tris); uvl = me.uv_layers.active.data
hb = arm.data.bones['head']; head_z = (arm.matrix_world @ hb.head_local).z
ear = max(abs(v.x) for v in verts if v.z > head_z - 0.06) - 0.016            # nothing is painted on the ears
def strands(o):
    d = o.data; k = len(d.points); P = np.empty(k * 3, np.float32); d.points.foreach_get('position', P); P = P.reshape(k, 3)
    off = np.empty(len(d.curves) + 1, np.int32); d.curve_offset_data.foreach_get('value', off); M = np.array(o.matrix_world); return P @ M[:3, :3].T + M[:3, 3], off
def splat(o, step):
    dn = np.zeros((S, S), np.float32)
    if not o: return dn
    P, off = strands(o)
    for r in P[off[:-1]][::step]:
        loc, nor, fi, dist = bvh.find_nearest(Vector(r), 0.01)
        if fi is None or abs(loc.x) > ear: continue
        a, b, c = tris[fi]; wa, wb, wc = poly_3d_calc([verts[a], verts[b], verts[c]], loc); la, lb, lc = tl[fi]; u = uvl[la].uv * wa + uvl[lb].uv * wb + uvl[lc].uv * wc
        dn[int(u.y * S) % S, int(u.x * S) % S] += step
    return dn
def blur(a, r):
    for _ in range(3):
        c = np.cumsum(np.pad(a, ((0, 0), (r + 1, r)), mode='edge'), axis=1); a = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
        c = np.cumsum(np.pad(a, ((r + 1, r), (0, 0)), mode='edge'), axis=0); a = (c[2 * r + 1:, :] - c[:-2 * r - 1, :]) / (2 * r + 1)
    return a
beard = splat(curves['Beard'], 1); brow = splat(curves['Brows'], 1); scalp = splat(curves['Hair'], 2)
grain = 0.75 + 0.5 * np.random.default_rng(5).random((S, S)).astype(np.float32)
a_beard = np.clip(blur(beard, 3) * 1.1, 0, 1) * 0.42 * grain + np.clip(blur(beard, 1) * 1.3, 0, 1) * 0.4      # stubble: a shadow under it, the single hairs on top
a_brow = np.clip(blur(brow, 2) * 1.2, 0, 1) * 0.8 * (0.85 + 0.3 * (grain - 0.75))
a_scalp = np.clip(blur(scalp, 4) * 2.2, 0, 1) * 0.92                                                           # solid dark under the hair
alpha = np.clip(np.maximum(np.maximum(a_beard, a_brow), a_scalp), 0, 0.95)
HAIR_LIN = np.array([0.006, 0.0045, 0.0035], np.float32)
bl = bl * (1 - alpha[..., None]) + HAIR_LIN * alpha[..., None]
px[..., :3] = enc(bl); body_c.pixels.foreach_set(px.ravel()); save_jpg(body_c, 92)

# ---- 4. hair: ribbons along a share of the film's own strands, lying on the head, shaded as one soft surface
hair_obj = None
if curves['Hair']:
    P, off = strands(curves['Hair']); nc = len(off) - 1; per = int(off[1] - off[0]); rng = np.random.default_rng(7); N = min(RIBBONS, nc); pick = rng.choice(nc, N, replace=False)
    idx = np.unique(np.round(np.linspace(0, per - 1, 5)).astype(int)); K = len(idx); pts = P[off[pick][:, None] + idx[None, :]]
    centre = np.array(arm.matrix_world @ ((hb.head_local + hb.tail_local) / 2), np.float32)
    tan = np.gradient(pts, axis=1); tan /= np.linalg.norm(tan, axis=2, keepdims=True) + 1e-9
    rad = pts - centre; rad /= np.linalg.norm(rad, axis=2, keepdims=True) + 1e-9
    side = np.cross(tan, rad); side /= np.linalg.norm(side, axis=2, keepdims=True) + 1e-9
    wid = (np.linspace(0.0052, 0.0022, K)[None, :, None] * (0.75 + 0.5 * rng.random((N, 1, 1)))).astype(np.float32); lift = np.linspace(0.0, 0.0015, K)[None, :, None]
    Vv = np.stack([pts - side * wid + rad * lift, pts + side * wid + rad * lift], axis=2).reshape(-1, 3); nor = np.repeat(rad[:, :, None, :] * 0.8, 2, axis=2).reshape(-1, 3)
    faces = []; uvs = []; u0 = rng.integers(0, 4, N) / 4.0
    for i in range(N):
        b = i * K * 2
        for k in range(K - 1):
            a = b + k * 2; faces.append((a, a + 1, a + 3, a + 2)); v0, v1 = k / (K - 1), (k + 1) / (K - 1); uvs += [(u0[i], v0), (u0[i] + 0.25, v0), (u0[i] + 0.25, v1), (u0[i], v1)]
    hm = bpy.data.meshes.new(PRE + 'HairCards'); hm.from_pydata(Vv.tolist(), [], faces); hm.update()
    hm.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(uvs, np.float32).ravel())
    for p in hm.polygons: p.use_smooth = True
    hm.normals_split_custom_set_from_vertices(nor.tolist())
    hair_obj = bpy.data.objects.new(PRE + 'HairCards', hm); sc.collection.objects.link(hair_obj)
    hair_obj.vertex_groups.new(name='head').add(list(range(len(Vv))), 1.0, 'REPLACE'); hair_obj.parent = arm; hair_obj.modifiers.new('Armature', 'ARMATURE').object = arm
    # the strand picture: four strips of fine strands, each a little different, thinning to nothing at the tip
    Tn = 256; tex = np.zeros((Tn, Tn, 4), np.float32); r2 = np.random.default_rng(3)
    for s in range(4):
        strip = np.zeros((Tn, 64), np.float32); shade = np.zeros((Tn, 64), np.float32)
        for k in range(26):
            cx = r2.uniform(3, 61); w = r2.uniform(0.8, 2.0); ln = r2.uniform(0.55, 1.0); br = r2.uniform(0.5, 1.25); drift = r2.uniform(-5, 5); v = np.arange(Tn) / (Tn - 1)
            g = np.exp(-((np.arange(64)[None, :] - (cx + drift * v ** 1.5)[:, None]) / w) ** 2) * np.clip((ln - v) / 0.18, 0, 1)[:, None]
            shade = np.where(g > strip, br, shade); strip = np.maximum(strip, g)
        tex[:, s * 64:s * 64 + 64, 3] = np.clip(strip * 1.5, 0, 1); tex[:, s * 64:s * 64 + 64, :3] = np.array([0.022, 0.016, 0.012])[None, None, :] * (0.55 + shade[..., None])
    hair_c = I.get(tag + '_hair_c') or I.new(tag + '_hair_c', Tn, Tn, alpha=True); hair_c.pixels.foreach_set(tex.ravel()); hair_c.filepath_raw = f'{TEX}/{tag}_hair_c.png'; hair_c.file_format = 'PNG'; hair_c.save()
for o in curves.values():
    if o: o.hide_set(True); o.hide_render = True

# ---- 5. game materials (names matter: src/filmbody.js reads "Skin" and the "_ALPHA" ending)
def mat(name, c=None, n=None, r=None, rough=0.7, alpha=False, color=None, two=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], o.inputs[0]); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = 0
    if color: b.inputs['Base Color'].default_value = (*color, 1)
    if c:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = c; nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        if alpha: nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    if n: t = nt.nodes.new('ShaderNodeTexImage'); t.image = n; nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if r: t = nt.nodes.new('ShaderNodeTexImage'); t.image = r; nt.links.new(t.outputs['Color'], b.inputs['Roughness'])
    m.use_backface_culling = not two; return m
def first_img(o):
    for s in o.material_slots:
        for n in s.material.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and n.name != 'BAKE_TARGET': return n.image
def setmat(o, m):
    if not o.material_slots: o.data.materials.append(m)
    for s in o.material_slots: s.material = m
P = 'LC_' + PRE
sweater = None
for o, (c, n, r) in zip(clothes, cl_tex):
    if sweater is None:      # the ribbing takes the colour of the first garment's first material (sampled before the materials are swapped)
        a = np.array(c.pixels[:], np.float32).reshape(S, S, 4); uv = o.data.uv_layers.active.data
        ls = [l for p in o.data.polygons if p.material_index == 0 for l in p.loop_indices][:4000]
        sweater = lin(np.array([a[int(uv[l].uv.y * (S - 1)) % S, int(uv[l].uv.x * (S - 1)) % S, :3] for l in ls])).mean(0) * 0.28
    setmat(o, mat(f'{P}_Clothes{clothes.index(o)}', c, n, r))
setmat(body, mat(P + '_Skin', body_c, body_n, rough=0.62))
for o in shoes: setmat(o, mat(P + '_Shoes', first_img(o), rough=0.55))
for o in teeth: setmat(o, mat(P + '_Teeth', first_img(o), rough=0.3))
for o in lashes: setmat(o, mat(P + '_Lashes_ALPHA', first_img(o), rough=0.8, alpha=True, two=True))
for o in brows: setmat(o, mat(P + '_Brows_ALPHA', first_img(o), rough=0.8, alpha=True, two=True))
if hair_obj: setmat(hair_obj, mat(P + '_Hair_ALPHA', hair_c, rough=0.62, alpha=True, two=True))
for o in eyes:               # the ball with its painted iris; the separate cornea shell is dropped (the game gives the eye its own highlight)
    ci = [i for i, s in enumerate(o.material_slots) if s.material and 'Cornea' in s.material.name]; img = first_img(o)
    if ci: bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in ci], context='FACES'); bm.to_mesh(o.data); bm.free()
    o.material_slots[0].material = mat(P + '_Eyes', img, rough=0.12)
if ribs: rib = mat(P + '_Rib', rough=0.9, color=[float(x) for x in (sweater if sweater is not None else (0.02, 0.02, 0.02))])
for o in ribs: setmat(o, rib)

# ---- 6. export
exp = [arm] + meshes + ([hair_obj] if hair_obj else [])
for o in bpy.data.objects: o.select_set(False)
for o in exp: o.hide_set(False); o.hide_render = False; o.select_set(True)
C.view_layer.objects.active = arm
glb = f'{OUT}/{NAME}.glb'
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_apply=False, export_animations=False, export_skins=True, export_morph=False, export_yup=True,
                          export_image_format='AUTO', export_jpeg_quality=88, export_materials='EXPORT', export_tangents=False, export_def_bones=False)
for o in bpy.data.objects:
    if o not in exp and o.type in ('MESH', 'EMPTY', 'CURVES'): o.hide_set(True); o.hide_render = True
bpy.ops.wm.save_mainfile()
tris = 0
for o in exp:
    if o.type == 'MESH': o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
print(f'FORGE OK {glb} {os.path.getsize(glb) / 1048576:.1f} MB, {tris} triangles, {time.time() - T0:.0f} s')
