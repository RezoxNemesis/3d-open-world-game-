# A New York street front built from the facade kit and the street props, to judge the look in Blender (Cycles, GPU).
# Runs in the open Blender (exec) after facade_kit.py has built its modules into the scene. Real openings here (boolean
# cuts with a masonry reveal and a sash); the game draws the same reveal and sash in shaders/window.gdshader.
import bpy, bmesh, math, os, random
from mathutils import Vector
R = os.path.expanduser('~/Games/LumenNYC')
PH = R + '/ext/ph'
random.seed(7)
sc = bpy.context.scene
kit = {o.name: o for o in bpy.data.collections['FacadeKit'].objects}
STYLE = {'stone': dict(fh=3.6, bw=1.9, ww=0.52, wh=0.56, y0=0.28), 'brick': dict(fh=3.2, bw=2.2, ww=0.46, wh=0.56, y0=0.28),
         'concrete': dict(fh=3.5, bw=2.5, ww=0.6, wh=0.5, y0=0.28)}

col = bpy.data.collections.get('Showcase')
if col:
    for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
else:
    col = bpy.data.collections.new('Showcase'); sc.collection.children.link(col)
bpy.data.collections['FacadeKit'].hide_render = True; bpy.data.collections['FacadeKit'].hide_viewport = True
if 'KitWall' in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects['KitWall'])

for m_ in list(bpy.data.materials):
    if m_.name.startswith('SC_'): bpy.data.materials.remove(m_)
def pbr(name, ph, tint=(1, 1, 1), rough=None, scale=1.0, metal=0.0, proj='BOX'):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Metallic'].default_value = metal
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    def T(file, nc=False):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{PH}/{ph}/{file}', check_existing=True); t.projection = proj; t.projection_blend = 0.2
        if nc: t.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector']); return t
    if os.path.exists(f'{PH}/{ph}/diff.jpg'):
        d = T('diff.jpg'); mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
        mix.inputs['B'].default_value = (*tint, 1); nt.links.new(d.outputs['Color'], mix.inputs['A']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    else: b.inputs['Base Color'].default_value = (*tint, 1)
    if os.path.exists(f'{PH}/{ph}/nor.jpg'):
        n = T('nor.jpg', True); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if rough is not None: b.inputs['Roughness'].default_value = rough
    elif os.path.exists(f'{PH}/{ph}/rough.jpg'): r = T('rough.jpg', True); nt.links.new(r.outputs['Color'], b.inputs['Roughness'])
    return m
def flat(name, c, rough=0.5, metal=0.0, emit=0.0, alpha=1.0, trans=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = emit
    if trans: b.inputs['Transmission Weight'].default_value = trans
    return m

MB = {'brick': pbr('SC_Brick', 'red_brick_03', (1.0, 0.92, 0.88), scale=0.55),
      'brick2': pbr('SC_Brick2', 'brown_brick_02', (1.0, 1.0, 1.0), scale=0.55),
      'stone': pbr('SC_Lime', 'large_sandstone_blocks', (1.05, 1.0, 0.92), scale=0.3),
      'walk': pbr('SC_Walk', 'concrete_pavement_02', (0.95, 0.95, 0.95), scale=0.25),
      'road': pbr('SC_Road', 'asphalt_02', (0.8, 0.8, 0.82), scale=0.12),
      'curb': pbr('SC_Curb', 'granite_tile', (0.8, 0.8, 0.8), scale=0.6),
      'metal': pbr('SC_Metal', 'painted_metal_shutter', (0.25, 0.26, 0.26), scale=1.0, metal=0.5)}
GLASS = flat('SC_Glass', (0.85, 0.9, 0.9), 0.0, 0.0, 0, 1, 1.0)
SASH = flat('SC_Sash', (0.86, 0.85, 0.8), 0.45)
SASH_D = flat('SC_SashDark', (0.08, 0.09, 0.08), 0.4)
ROOM = flat('SC_Room', (0.9, 0.72, 0.5), 0.8, 0.0, 0.0)
ROOM_LIT = flat('SC_RoomLit', (1.0, 0.75, 0.48), 0.8, 0.0, 2.5)
SHOPGLASS = flat('SC_ShopGlass', (0.9, 0.93, 0.93), 0.0, 0.0, 0, 1, 1.0)
SIGN = flat('SC_Sign', (0.06, 0.07, 0.08), 0.4)
SIGN2 = flat('SC_Sign2', (0.45, 0.08, 0.06), 0.4)

def link(o): col.objects.link(o); return o
def boxmesh(name, m, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts); bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); me.materials.append(m); return link(o)
def room(name, m_back, x0, x1, y0, y1, z0, z1):
    # a room seen through an opening: back wall, floor, ceiling, sides (no front)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts); bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    bm.faces.ensure_lookup_table()
    front = [f for f in bm.faces if f.normal.y > 0.9]
    bmesh.ops.delete(bm, geom=front, context='FACES')
    floor_m = flat('SC_RoomFloor', (0.32, 0.21, 0.13), 0.6); wall_m = flat('SC_RoomWall', (0.7, 0.66, 0.58), 0.9)
    me = bpy.data.meshes.new(name); me.materials.append(wall_m); me.materials.append(floor_m); me.materials.append(m_back)
    for f in bm.faces:
        f.material_index = 1 if f.normal.z > 0.9 else (2 if f.normal.y < -0.9 else 0)
    bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); return link(o)
def inst(name, x, z, yrot=0.0, sx=1.0):
    src = kit[name]; o = bpy.data.objects.new(name + '_i', src.data); o.location = (x, 0, z); o.scale = (sx, 1, 1); return link(o)

def building(x0, nb, st, floors_h, mat, var, shop_signs, lit_p=0.12, cornice=True):
    S = STYLE[st]; fh, bw = S['fh'], S['bw']; w, h, y0 = S['ww'] * bw, S['wh'] * fh, S['y0'] * fh
    W = nb * bw; top = floors_h; shopH = 3.8 if st == 'brick' else 4.6
    wall = boxmesh(f'Wall_{x0}', MB[mat], x0, x0 + W, -0.4, 0.0, 0.0, top + 1.0)
    cutters = []
    for c in range(nb):
        xc = x0 + (c + 0.5) * bw
        for fl in range(0, int(top / fh) + 1):
            vb = fl * fh + y0
            if vb < shopH or vb + h + 0.35 > top: continue
            cutters.append((xc, vb))
    # openings: cut, then reveal (the cut faces keep the masonry), the sash set back, glass, a room behind
    bm = bmesh.new(); bm.from_mesh(wall.data)
    cut = bpy.data.meshes.new('cut'); cb = bmesh.new()
    for xc, vb in cutters:
        r = bmesh.ops.create_cube(cb, size=1.0); vs = r['verts']
        bmesh.ops.scale(cb, vec=(w, 1.4, h), verts=vs); bmesh.ops.translate(cb, vec=(xc, 0.0, vb + h / 2), verts=vs)
    # the shop floor: storefront openings between piers
    piers = max(2, int(W / 4.5))
    sw = W / piers
    for k in range(piers):
        r = bmesh.ops.create_cube(cb, size=1.0); vs = r['verts']
        bmesh.ops.scale(cb, vec=(sw - 0.5, 1.4, shopH - 1.3), verts=vs); bmesh.ops.translate(cb, vec=(x0 + (k + 0.5) * sw, 0.0, 0.3 + (shopH - 1.3) / 2), verts=vs)
    cb.to_mesh(cut); cb.free(); bm.free()
    co = bpy.data.objects.new('cutter', cut); sc.collection.objects.link(co)
    mod = wall.modifiers.new('cut', 'BOOLEAN'); mod.object = co; mod.operation = 'DIFFERENCE'; mod.solver = 'EXACT'
    bpy.context.view_layer.objects.active = wall; wall.select_set(True)
    with bpy.context.temp_override(object=wall, active_object=wall): bpy.ops.object.modifier_apply(modifier='cut')
    bpy.data.objects.remove(co); bpy.data.meshes.remove(cut)
    rev = {'brick': 0.14, 'stone': 0.12, 'concrete': 0.08}[st]
    for xc, vb in cutters:
        dark = random.random() < 0.25 and st == 'stone'
        sm = SASH_D if dark else SASH; f = 0.06
        for (a, b_, c_, d_) in ((xc - w / 2, xc - w / 2 + f, vb, vb + h), (xc + w / 2 - f, xc + w / 2, vb, vb + h), (xc - w / 2, xc + w / 2, vb, vb + f),
                                (xc - w / 2, xc + w / 2, vb + h - f, vb + h), (xc - w / 2, xc + w / 2, vb + h * 0.5 - 0.035, vb + h * 0.5 + 0.035)):
            boxmesh('sash', sm, a, b_, -rev - 0.05, -rev, c_, d_)
        g = boxmesh('glass', GLASS, xc - w / 2 + f, xc + w / 2 - f, -rev - 0.03, -rev - 0.025, vb + f, vb + h - f)
        lit = random.random() < lit_p
        room('room', ROOM_LIT if lit else ROOM, xc - w / 2 - 1.2, xc + w / 2 + 1.2, -3.8, -0.4, vb - 0.9, vb + h + 0.5)
        if random.random() < 0.3:   # curtains
            cc = flat(f'SC_Curtain{random.randint(0, 2)}', random.choice([(0.8, 0.76, 0.66), (0.5, 0.2, 0.17), (0.7, 0.68, 0.6)]), 0.9)
            boxmesh('curtain', cc, xc - w / 2, xc - w / 2 + 0.22, -rev - 0.25, -rev - 0.2, vb, vb + h); boxmesh('curtain', cc, xc + w / 2 - 0.22, xc + w / 2, -rev - 0.25, -rev - 0.2, vb, vb + h)
        inst(f'win_{st}_{var}', xc, vb)
        if st != 'stone' and random.random() < 0.13: inst('ac_unit', xc + random.uniform(-0.15, 0.15), vb + 0.02)
    # storefronts: glass, mullions, a kick plate, the sign band
    for k in range(piers):
        a = x0 + k * sw + 0.25; b_ = x0 + (k + 1) * sw - 0.25
        boxmesh('shopglass', SHOPGLASS, a, b_, -0.35, -0.33, 0.3, shopH - 1.0)
        boxmesh('kick', MB['metal'], a, b_, -0.36, -0.3, 0.0, 0.5)
        for m_ in range(1, 3): xm = a + (b_ - a) * m_ / 3; boxmesh('mullion', MB['metal'], xm - 0.03, xm + 0.03, -0.36, -0.3, 0.3, shopH - 1.0)
        boxmesh('transom', MB['metal'], a, b_, -0.36, -0.3, shopH - 1.35, shopH - 1.25)
        room('shoproom', ROOM_LIT if random.random() < 0.6 else ROOM, a - 0.3, b_ + 0.3, -6.0, -0.4, 0.0, shopH - 0.5)
        boxmesh('sign', SIGN2 if shop_signs[k % len(shop_signs)] else SIGN, a - 0.15, b_ + 0.15, 0.0, 0.08, shopH - 0.95, shopH - 0.15)
        word = random.choice(WORDS)
        cu = bpy.data.curves.new('signtext', 'FONT'); cu.body = word; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.5; cu.extrude = 0.015
        to = bpy.data.objects.new('signtext', cu); to.location = ((a + b_) / 2, 0.1, shopH - 0.55); to.rotation_euler = (math.pi / 2, 0, math.pi)
        cu.materials.append(flat('SC_Letters', (1.0, 0.95, 0.85), 0.3, 0.0, 1.5)); link(to)
    if st != 'concrete':
        for k in range(int(W)): inst('belt_0' if st == 'stone' else 'belt_1', x0 + k * W / int(W), shopH - 0.25, sx=W / int(W))
    if cornice:
        for k in range(int(W)): inst('cornice_0' if st == 'brick' else 'cornice_1', x0 + k * W / int(W), top + 1.0 - 1.06, sx=W / int(W))
    return wall

WORDS = ['DELI', 'PIZZA', 'LAUNDROMAT', 'PHARMACY', 'NAIL SALON', 'HARDWARE', 'CAFE', 'WINE & LIQUOR', 'BAGELS', 'DRY CLEANERS', 'GROCERY', 'BARBER']
def street():
    boxmesh('Sidewalk', MB['walk'], -30, 60, 0.0, 5.0, -0.3, 0.15)
    boxmesh('Curb', MB['curb'], -30, 60, 5.0, 5.25, -0.3, 0.15)
    boxmesh('Road', MB['road'], -30, 60, 5.25, 20.0, -0.3, 0.0)
    boxmesh('SidewalkFar', MB['walk'], -30, 60, 20.0, 25.0, -0.3, 0.15)

def props():
    def imp(name, loc, rot=0.0, sc_=1.0):
        p = f'{R}/game_data/props/{name}.glb'
        if not os.path.exists(p): p = f'/tmp/p2/props/{name}.glb'
        if not os.path.exists(p): p = f'{R}/game_data/vehicles/{name}.glb'
        if not os.path.exists(p): return None
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            for c in list(o.users_collection): c.objects.unlink(o)
            col.objects.link(o)
            if o.parent is None: o.location = loc; o.rotation_euler = (0, 0, rot); o.scale = (sc_, sc_, sc_)
        return new
    imp('lamp', (4.6, 4.4, 0.15), math.pi)
    imp('lamp', (34.6, 4.4, 0.15), math.pi)
    imp('hydrant', (12.0, 4.5, 0.15))
    imp('litter_bin', (22.5, 4.3, 0.15))
    imp('tree_0', (17.0, 4.2, 0.15), 0.4, 1.0)
    imp('tree_1', (40.0, 4.2, 0.15), 1.4, 0.9)
    imp('awning_0', (2.2, 0.0, 3.0), 0.0)
    imp('meter', (8.0, 4.4, 0.15), math.pi); imp('meter', (27.0, 4.4, 0.15), math.pi)
    imp('trash_bags_1', (14.0, 4.1, 0.15), math.pi); imp('trash_bags_0', (29.5, 4.0, 0.15), math.pi + 0.3)
    imp('news_box_0', (-8.0, 3.9, 0.15), math.pi); imp('news_box_1', (-7.3, 3.9, 0.15), math.pi); imp('mailbox', (-10.0, 3.8, 0.15), math.pi)
    imp('bike_rack', (20.0, 3.7, 0.15), math.pi); imp('bike_rack', (21.0, 3.7, 0.15), math.pi)
    shed = imp('shed', (18.0, 0.0, 0.15), 0.0)
    for o in shed or []:
        if o.parent is None: o.scale = (12.0 / 6.0, 1, 1)
    imp('steam_stack', (12.0, 14.0, 0.0))
    for m in bpy.data.materials:
        if m.use_nodes and ('ALPHA' in m.name or 'eaf' in m.name or any(n.type == 'TEX_IMAGE' and n.image and 'leaves' in n.image.name for n in m.node_tree.nodes)):
            nt = m.node_tree; b = nt.nodes.get('Principled BSDF'); ti = [n for n in nt.nodes if n.type == 'TEX_IMAGE']
            if b and ti:
                nt.links.new(ti[0].outputs['Alpha'], b.inputs['Alpha'])
                # leaves let light through: a translucent layer so a backlit crown is green, not black
                out = nt.nodes['Material Output']; tr = nt.nodes.new('ShaderNodeBsdfTranslucent'); mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.45
                br = nt.nodes.new('ShaderNodeMix'); br.data_type = 'RGBA'; br.blend_type = 'MULTIPLY'; br.inputs['Factor'].default_value = 1.0; br.inputs['B'].default_value = (3.2, 3.6, 2.6, 1)
                nt.links.new(ti[0].outputs['Color'], br.inputs['A']); nt.links.new(br.outputs['Result'], tr.inputs['Color']); nt.links.new(br.outputs['Result'], b.inputs['Base Color'])
                tp = nt.nodes.new('ShaderNodeBsdfTransparent'); mx2 = nt.nodes.new('ShaderNodeMixShader')
                nt.links.new(b.outputs['BSDF'], mx.inputs[1]); nt.links.new(tr.outputs['BSDF'], mx.inputs[2])
                nt.links.new(ti[0].outputs['Alpha'], mx2.inputs['Fac']); nt.links.new(tp.outputs['BSDF'], mx2.inputs[1]); nt.links.new(mx.outputs['Shader'], mx2.inputs[2])
                nt.links.new(mx2.outputs['Shader'], out.inputs['Surface'])
    import json
    for name, x, colr in (('taxi', 3.0, None), ('suv', 9.5, (0.05, 0.06, 0.08)), ('classic', 16.5, (0.45, 0.05, 0.04)), ('van', 24.0, (0.85, 0.85, 0.83)), ('suv', 31.0, (0.5, 0.52, 0.55))):
        V = f'{R}/game_data/vehicles/{name}'
        if not os.path.exists(V + '_body.glb'): continue
        info = json.load(open(V + '.json'))
        root = bpy.data.objects.new('car_' + name, None); link(root)
        root.location = (x, 6.4, 0.0); root.rotation_euler = (0, 0, math.pi / 2)
        for part in imp(name + '_body', (0, 0, 0)) or []:
            if part.parent is None: part.parent = root; part.location = (0, 0, 0); part.rotation_euler = (0, 0, 0)
            if colr:
                for sl in part.material_slots:
                    if sl.material and sl.material.name.startswith('Paint'):
                        m2 = sl.material.copy(); m2.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*colr, 1); sl.material = m2
        for k, wp in info['wheels'].items():
            for part in imp(name + '_wheel', (0, 0, 0)) or []:
                if part.parent is None:
                    part.parent = root; part.location = (wp[0], wp[1], wp[2])
                    if (info.get('wheel_side') == 'left') != (wp[0] < 0): part.rotation_euler = (0, 0, math.pi)

def lights_camera():
    w = sc.world or bpy.data.worlds.new('World'); sc.world = w; w.use_nodes = True; nt = w.node_tree
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_WORLD',): nt.nodes.remove(n)
    sky = nt.nodes.new('ShaderNodeTexSky')
    try: sky.sky_type = 'NISHITA'
    except Exception: pass
    for k, v in (('sun_elevation', math.radians(24)), ('sun_rotation', math.radians(205)), ('altitude', 50.0), ('air_density', 1.4), ('dust_density', 2.5)):
        if hasattr(sky, k): setattr(sky, k, v)
    bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 0.25
    nt.links.new(sky.outputs['Color'], bg.inputs['Color']); nt.links.new(bg.outputs['Background'], nt.nodes['World Output'].inputs['Surface'])
    sun = bpy.data.objects.get('SC_Sun')
    if sun is None:
        sd = bpy.data.lights.new('SC_Sun', 'SUN'); sun = bpy.data.objects.new('SC_Sun', sd); col.objects.link(sun)
    else: col.objects.link(sun) if sun.name not in col.objects else None
    sun.data.energy = 5.5; sun.data.color = (1.0, 0.86, 0.7); sun.data.angle = math.radians(0.6)
    sun.rotation_euler = (math.radians(66), 0, math.radians(205 - 180 + 90))
    cd = bpy.data.cameras.new('SC_Cam'); cam = bpy.data.objects.new('SC_Cam', cd); col.objects.link(cam)
    cd.lens = 22; cam.location = (-4.5, 3.4, 1.65); cam.rotation_euler = (math.radians(98), 0, math.radians(-101))
    sc.view_settings.exposure = -0.6
    sc.camera = cam
    sc.render.engine = 'CYCLES'; sc.render.resolution_x = 1920; sc.render.resolution_y = 1080; sc.render.resolution_percentage = 100
    sc.cycles.samples = 96; sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA'):
            try: prefs.compute_device_type = t; break
            except Exception: pass
        prefs.get_devices()
        for d in prefs.devices: d.use = d.type != 'CPU'
        sc.cycles.device = 'GPU'
    except Exception as e: print('GPU?', e)
    try: sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception: pass

street()
building(-14.0, 6, 'stone', 30.0, 'stone', 0, [True, False])
building(-2.6, 4, 'brick', 16.0, 'brick', 0, [False, True])
building(6.2, 4, 'brick', 19.2, 'brick2', 1, [True])
building(15.0, 6, 'stone', 26.0, 'stone', 1, [False, False])
building(26.4, 4, 'brick', 16.0, 'brick', 2, [True, False])
building(35.2, 4, 'concrete', 21.0, 'stone', 0, [False], cornice=False)
# the far side of the street: more fronts, turned to face this way
before = set(col.objects)
building(-20.0, 8, 'stone', 38.0, 'stone', 1, [False, True])
building(-4.8, 5, 'brick', 22.4, 'brick2', 2, [True, False])
building(6.2, 5, 'brick', 16.0, 'brick', 0, [False])
building(17.2, 7, 'stone', 33.0, 'stone', 0, [True, False])
far = bpy.data.objects.new('FarSide', None); col.objects.link(far); far.location = (10.0, 25.0, 0.0); far.rotation_euler = (0, 0, math.pi)
for o in set(col.objects) - before:
    if o is not far and o.parent is None: o.parent = far; o.location = (o.location.x - 10.0, o.location.y, o.location.z)
props()
for o in col.objects:
    if o.name.startswith('Cube'): o.hide_render = True; o.hide_viewport = True
lights_camera()
print('SHOWCASE OK', len(col.objects))
