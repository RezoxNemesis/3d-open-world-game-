# Lumen City NYC: the facade kit. Real geometry for what makes a New York wall read as New York up close: window glass
# (the game draws the reveal, sash and the room behind it in a shader), stone sills and lintels, brick arches, moulded
# architraves and pediments, precast frames, window air conditioners, and the big bracketed cornices on the roof line.
#
# Sizes match the facade shader's grid exactly (floor height, bay width, window size per style), so a module sits where the
# shader draws its window from far away and the two cross-fade without a jump.
#   blender [-b] --python tools/city/facade_kit.py -- <game_data dir> [<polyhaven dir>] [--show]
# Blender units = metres, Z up. Each module: origin at the bottom centre of the window opening ON the wall plane, the street
# in front at +Y (the game's -Z, like the other props). Materials are named; the game swaps in its own.
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.expanduser(argv[0] if argv else '~/Games/LumenNYC/game_data') + '/facade'
PH = os.path.expanduser(argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '~/Games/LumenNYC/ext/ph')
SHOW = '--show' in argv
os.makedirs(OUT, exist_ok=True)

# the facade shader's grid (game/shaders/facade.gdshader + city.gd): floor height, bay width, window width/height fractions
STYLE = {'stone': dict(fh=3.6, bw=1.9, ww=0.52, wh=0.56, y0=0.28),
         'brick': dict(fh=3.2, bw=2.2, ww=0.46, wh=0.56, y0=0.28),
         'concrete': dict(fh=3.5, bw=2.5, ww=0.6, wh=0.5, y0=0.28)}
def win_size(s): S = STYLE[s]; return S['ww'] * S['bw'], S['wh'] * S['fh']

# ------------------------------------------------------------------ materials (Blender look; the game has its own)
def tex_node(nt, path, non_color=False):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True)
    if non_color: t.image.colorspace_settings.name = 'Non-Color'
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.8, 0.8, 0.8)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    return t
def mat(name, col, rough=0.7, metal=0.0, ph=None, emit=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if ph and os.path.exists(f'{PH}/{ph}/diff.jpg'):
        t = tex_node(nt, f'{PH}/{ph}/diff.jpg')
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
        mix.inputs['A'].default_value = (*[c * 1.6 for c in col], 1); nt.links.new(t.outputs['Color'], mix.inputs['B']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
        if os.path.exists(f'{PH}/{ph}/nor.jpg'):
            tn = tex_node(nt, f'{PH}/{ph}/nor.jpg', True); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        if os.path.exists(f'{PH}/{ph}/rough.jpg'):
            tr = tex_node(nt, f'{PH}/{ph}/rough.jpg', True); nt.links.new(tr.outputs['Color'], b.inputs['Roughness'])
    if emit: b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    return m
M = {}
def mats():
    M['glass'] = mat('WinGlass', (0.05, 0.06, 0.07), 0.04, 0.0)
    M['stone'] = mat('Stone_Lt', (0.62, 0.59, 0.53), 0.75, 0.0, 'large_sandstone_blocks')
    M['brown'] = mat('Stone_Brown', (0.33, 0.21, 0.16), 0.8, 0.0, 'red_sandstone_wall')
    M['arch'] = mat('Brick_Arch', (0.36, 0.17, 0.12), 0.85, 0.0, 'red_brick_03')
    M['metal'] = mat('Metal_Paint', (0.16, 0.17, 0.17), 0.45, 0.6, 'painted_metal_shutter')
    M['cornice'] = mat('Cornice_Metal', (0.5, 0.48, 0.44), 0.55, 0.3, 'painted_metal_shutter')
    M['precast'] = mat('Precast', (0.58, 0.57, 0.55), 0.8, 0.0, 'concrete_wall_008')
    M['ac'] = mat('AC_Body', (0.78, 0.76, 0.7), 0.5, 0.2)
    M['grille'] = mat('AC_Grille', (0.12, 0.12, 0.12), 0.6, 0.4)

# ------------------------------------------------------------------ geometry helpers
def new_obj(name, bm, m_slots):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for m in m_slots: me.materials.append(m)
    return o
class B:
    """one module being built: a bmesh with material slots, and the boxes/prisms/quads added to it"""
    def __init__(s, name): s.name = name; s.bm = bmesh.new(); s.slots = []; s.uv = s.bm.loops.layers.uv.new('UVMap')
    def slot(s, m):
        if m not in s.slots: s.slots.append(m)
        return s.slots.index(m)
    def _faces(s, vs, faces, m, uvmode='box'):
        mi = s.slot(m); out = []
        for f in faces:
            try: fa = s.bm.faces.new([vs[i] for i in f])
            except ValueError: continue
            fa.material_index = mi; out.append(fa)
        for fa in out:
            fa.normal_update(); n = fa.normal
            for l in fa.loops:
                co = l.vert.co
                if uvmode == 'unit': continue
                ax = max(range(3), key=lambda k: abs(n[k]))
                l[s.uv].uv = (co.y, co.z) if ax == 0 else ((co.x, co.z) if ax == 1 else (co.x, co.y))
        return out
    def box(s, m, x0, x1, y0, y1, z0, z1):
        P = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        vs = [s.bm.verts.new(p) for p in P]
        # y1 is the street side (+Y); the face against the wall (y0) is left out
        s._faces(vs, [(3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2), (4, 7, 6, 5), (0, 1, 2, 3)], m)
    def prism(s, m, prof, x0, x1, caps=True):
        # a moulding: profile [(y, z), ...] (counter-clockwise seen from +X) swept along X from x0 to x1
        A = [s.bm.verts.new((x0, y, z)) for y, z in prof]; Bv = [s.bm.verts.new((x1, y, z)) for y, z in prof]; n = len(prof)
        quads = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        vs = A + Bv
        s._faces(vs, [q for q in quads if not (prof[q[0]][0] <= 0.0005 and prof[q[1]][0] <= 0.0005)], m)
        if caps:
            s._faces(vs, [tuple(reversed(range(n)))], m); s._faces(vs, [tuple(range(n, 2 * n))], m)
    def quad(s, m, x0, x1, z0, z1, y=0.0):
        vs = [s.bm.verts.new(p) for p in [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]]
        f = s._faces(vs, [(0, 1, 2, 3)], m, uvmode='unit')
        for fa in f:
            for l, uv in zip(fa.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]): l[s.uv].uv = uv
    def arch(s, m, w, z0, rise, thick, depth, seg=12):
        # a segmental arch band over the opening (the brick or stone voussoirs), its face at +Y depth
        R = (w * w / 4 + rise * rise) / (2 * rise); cz = z0 + rise - R; a0 = math.asin((w / 2) / R)
        inner = [(R * math.sin(t), cz + R * math.cos(t)) for t in [-a0 + 2 * a0 * i / seg for i in range(seg + 1)]]
        outer = [((R + thick) * math.sin(t), cz + (R + thick) * math.cos(t)) for t in [-a0 + 2 * a0 * i / seg for i in range(seg + 1)]]
        for i in range(seg):
            P = [(inner[i][0], 0, inner[i][1]), (inner[i + 1][0], 0, inner[i + 1][1]), (outer[i + 1][0], 0, outer[i + 1][1]), (outer[i][0], 0, outer[i][1])]
            Q = [(x, depth, z) for x, _, z in P]
            vs = [s.bm.verts.new(p) for p in P + Q]
            s._faces(vs, [(4, 5, 6, 7), (0, 4, 7, 3)[::-1], (1, 2, 6, 5)[::-1], (3, 7, 6, 2), (0, 1, 5, 4)], m)
    def done(s):
        bmesh.ops.remove_doubles(s.bm, verts=s.bm.verts, dist=0.0005)
        bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
        o = new_obj(s.name, s.bm, s.slots)
        for p in o.data.polygons: p.use_smooth = False
        return o

def sill(b, m, w, over=0.08, depth=0.09, h=0.08):
    # stone sill: sloped top, a drip groove underneath, ears past the opening
    prof = [(0.0, -h), (depth, -h), (depth, -h * 0.35), (depth - 0.012, -h * 0.3), (depth - 0.012, -h * 0.2), (depth, -h * 0.15), (depth, -0.01), (0.0, 0.012)]
    b.prism(m, prof, -w / 2 - over, w / 2 + over)
def flat_lintel(b, m, w, z, over=0.12, h=0.24, depth=0.035):
    b.box(m, -w / 2 - over, w / 2 + over, 0.0, depth, z, z + h)
def hood(b, m, w, z, over=0.16, depth=0.14):
    # a lintel with a little cornice on it (cyma, fillet, corona with drip)
    prof = [(0.0, 0.0), (0.03, 0.0), (0.03, 0.18), (0.05, 0.2), (0.07, 0.24), (depth, 0.27), (depth, 0.33), (0.0, 0.35)]
    b.prism(m, [(y, z + zz) for y, zz in prof], -w / 2 - over, w / 2 + over)
def surround(b, m, w, h, band=0.14, depth=0.05):
    # moulded architrave around the opening: fascia + an outer bead
    prof_in = [(0.0, 0.0), (0.02, 0.0), (0.025, band * 0.6), (depth, band * 0.65), (depth, band), (0.0, band)]
    for side in (-1, 1):
        x0 = side * w / 2; x1 = side * (w / 2 + band)
        b.box(m, min(x0, x1), max(x0, x1), 0.0, depth, 0.0, h + band)
    b.box(m, -w / 2 - band, w / 2 + band, 0.0, depth, h, h + band)
    b.box(m, -w / 2 - band - 0.03, w / 2 + band + 0.03, 0.0, depth * 0.6, -0.04, 0.0)
def corbels(b, m, w, n=2):
    for x in ([-w / 2 + 0.06, w / 2 - 0.06] if n == 2 else [0]):
        prof = [(0.0, -0.08), (0.0, -0.3), (0.03, -0.3), (0.085, -0.12), (0.085, -0.08)]
        b.prism(m, prof, x - 0.05, x + 0.05)
def pediment(b, m, w, z, over=0.2, rise=0.42, depth=0.13):
    hood(b, m, w, z, over, depth)
    zb = z + 0.35; hw = w / 2 + over
    for side in (-1, 1):
        # the raking cornice: a sloped bar each side
        P = [(0, 0, zb), (side * hw, 0, zb), (side * hw, 0, zb + 0.14), (0, 0, zb + rise + 0.14), (0, 0, zb + rise)]
        vs = [b.bm.verts.new(p) for p in P] + [b.bm.verts.new((x, depth * 0.8, z_)) for x, _, z_ in P]
        f1 = (0, 1, 2, 3, 4) if side < 0 else (4, 3, 2, 1, 0)
        b._faces(vs, [tuple(i + 5 for i in f1)], m)
        b._faces(vs, [(1, 2, 7, 6)[::(1 if side > 0 else -1)], (2, 3, 8, 7)[::(1 if side > 0 else -1)]], m)

# ------------------------------------------------------------------ the modules
def win_module(style, v):
    w, h = win_size(style); name = f'win_{style}_{v}'; b = B(name)
    b.quad(M['glass'], -w / 2, w / 2, 0.0, h, 0.004)
    if style == 'brick':
        if v == 0: sill(b, M['stone'], w); flat_lintel(b, M['stone'], w, h)
        elif v == 1:
            sill(b, M['stone'], w); b.arch(M['arch'], w + 0.06, h + 0.02, 0.16, 0.23, 0.02)
            b.box(M['stone'], -0.07, 0.07, 0.0, 0.045, h + 0.12, h + 0.42)       # keystone
        else: sill(b, M['brown'], w); hood(b, M['brown'], w, h)
    elif style == 'stone':
        surround(b, M['stone'], w, h)
        sill(b, M['stone'], w + 0.28, 0.06, 0.1, 0.1); corbels(b, M['stone'], w + 0.2)
        if v == 0: hood(b, M['stone'], w + 0.28, h + 0.14, 0.12, 0.15)
        else: pediment(b, M['stone'], w + 0.28, h + 0.14)
    else:  # concrete: a precast frame standing proud of the wall, a pressed metal sill
        band = 0.1
        b.box(M['precast'], -w / 2 - band, -w / 2, 0.0, 0.1, -0.05, h + band); b.box(M['precast'], w / 2, w / 2 + band, 0.0, 0.1, -0.05, h + band)
        b.box(M['precast'], -w / 2 - band, w / 2 + band, 0.0, 0.1, h, h + band)
        b.prism(M['metal'], [(0.0, -0.05), (0.12, -0.04), (0.12, -0.065), (0.0, -0.075)], -w / 2, w / 2)
    return b.done()

def ac_unit():
    # a through-the-window air conditioner sitting on the sill, the lower sash closed down on it
    b = B('ac_unit'); w, d, h = 0.62, 0.5, 0.38
    b.box(M['ac'], -w / 2, w / 2, -0.12, d - 0.12, 0.0, h)
    b.box(M['grille'], -w / 2 + 0.03, w / 2 - 0.03, d - 0.12, d - 0.11, 0.04, h - 0.05)
    for k in range(5):
        z = 0.08 + k * 0.05
        b.box(M['ac'], -w / 2 + 0.03, w / 2 - 0.03, d - 0.11, d - 0.095, z, z + 0.012)
    b.box(M['metal'], -w / 2 + 0.05, -w / 2 + 0.08, 0.0, 0.32, -0.25, 0.0)          # a bracket under it
    b.box(M['metal'], w / 2 - 0.08, w / 2 - 0.05, 0.0, 0.32, -0.25, 0.0)
    return b.done()

def cornice(v, L=1.0):
    # the roof-line cornice per metre of wall: frieze, dentils, a bracket, the deep corona, the cyma on top.
    # v0: pressed-metal tenement cornice (big brackets); v1: stone cornice of a pre-war building (dentils, modillions)
    b = B(f'cornice_{v}'); m = M['cornice'] if v == 0 else M['stone']
    if v == 0:
        b.box(m, 0, L, 0.0, 0.08, 0.0, 0.62)                                          # frieze panel
        b.box(m, 0.08, L - 0.08, 0.08, 0.1, 0.1, 0.52)                                # recessed panel border
        prof = [(0.0, 0.62), (0.18, 0.62), (0.22, 0.66), (0.5, 0.7), (0.62, 0.74), (0.62, 0.86), (0.56, 0.9), (0.66, 0.98), (0.66, 1.06), (0.0, 1.06)]
        b.prism(m, prof, 0, L, caps=False)
        brk = [(0.08, 0.06), (0.14, 0.1), (0.18, 0.24), (0.3, 0.42), (0.46, 0.56), (0.58, 0.6), (0.58, 0.74), (0.08, 0.74)]
        b.prism(m, brk, L / 2 - 0.07, L / 2 + 0.07)                                   # the scroll bracket
    else:
        b.box(m, 0, L, 0.0, 0.05, 0.0, 0.45)
        for k in range(int(L / 0.12)):
            x = k * 0.12 + 0.02; b.box(m, x, x + 0.07, 0.05, 0.14, 0.38, 0.5)          # dentils
        prof = [(0.0, 0.45), (0.15, 0.45), (0.15, 0.52), (0.5, 0.56), (0.5, 0.7), (0.56, 0.76), (0.56, 0.84), (0.0, 0.84)]
        b.prism(m, prof, 0, L, caps=False)
        b.prism(m, [(0.15, 0.52), (0.42, 0.53), (0.42, 0.56), (0.15, 0.6)], L / 2 - 0.08, L / 2 + 0.08)   # modillion
    return b.done()

def belt(v, L=1.0):
    # a stone string course between the shop floor and the floors above
    b = B(f'belt_{v}'); m = M['stone'] if v == 0 else M['brown']
    b.prism(m, [(0.0, 0.0), (0.06, 0.0), (0.06, 0.05), (0.1, 0.1), (0.1, 0.2), (0.0, 0.22)], 0, L, caps=False)
    return b.done()

# ------------------------------------------------------------------ build, lay out, export
def export(o):
    for x in bpy.context.view_layer.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    loc = o.location.copy(); o.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{o.name}.glb', export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                              export_materials='EXPORT', export_normals=True, export_texcoords=True, export_animations=False, export_skins=False)
    o.location = loc

def build():
    mats()
    col = bpy.data.collections.get('FacadeKit')
    if col:
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new('FacadeKit'); bpy.context.scene.collection.children.link(col)
    objs = []
    for st in ('brick', 'stone', 'concrete'):
        for v in range({'brick': 3, 'stone': 2, 'concrete': 1}[st]): objs.append(win_module(st, v))
    objs += [ac_unit(), cornice(0), cornice(1), belt(0), belt(1)]
    x = 0.0
    for o in objs:
        col.objects.link(o); o.location = (x, 0, 0); x += 2.6
    info = {'style': STYLE, 'modules': [o.name for o in objs]}
    for o in objs: export(o)
    json.dump(info, open(f'{OUT}/kit.json', 'w'))
    print('KIT', len(objs), 'modules ->', OUT, flush=True)
    return objs

objs = build()
