# Lumen City NYC: more of what a New York sidewalk is full of (exported one .glb each into <out>/props/).
#   blender -b --python tools/props/props2.py -- <out dir> <texture dir>
# Same conventions as props.py (whose helpers this reuses): one object per prop, metres, Z up, front (the street) = +Y.
import os, sys, math, random
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'props.py')).read()
exec(_src[:_src.index('# ---------------------------------------------------------------- NYC rooftop water tower')])
random.seed(11)

def bag(name, m, r, loc, squash=0.75, seed=0):
    # a full rubbish bag: a lumpy sphere, flattened where it sits, the tied neck on top
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=r)
    rnd = random.Random(seed)
    for v in bm.verts:
        n = v.co.normalized(); k = 1.0 + 0.12 * math.sin(n.x * 7 + seed) * math.cos(n.y * 5 - seed) + rnd.uniform(-0.04, 0.04)
        v.co = v.co * k; v.co.z *= squash
        if v.co.z < -r * squash * 0.55: v.co.z = -r * squash * 0.55          # flat bottom
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc) + Vector((0, 0, r * squash * 0.55)))
    o = obj_from_bm(bm, name, m)
    neck = cyl(name + 'n', m, 0.05, 0.02, 0.16, 8, Vector(loc) + Vector((0, 0, r * squash * 1.4)))
    return [o, neck]

# ---------------------------------------------------------------- Muni-Meter: the grey pay-and-display kiosk on a post
reset()
grey = mat('Meter_Grey', (0.42, 0.44, 0.45), 0.4, 0.6)
parts = [cyl('post', steel(), 0.05, 0.05, 1.0, 12), boxo('body', grey, (0.34, 0.26, 0.62), (0, 0, 1.28), bevel=0.03),
         boxo('screen', mat('Meter_Screen', (0.05, 0.08, 0.1), 0.15, 0.1, emit=(0.02, 0.05, 0.08)), (0.16, 0.01, 0.1), (0, 0.13, 1.42)),
         boxo('slot', dark(), (0.08, 0.01, 0.02), (0.08, 0.13, 1.3)), boxo('panel', mat('Solar', (0.04, 0.05, 0.1), 0.1, 0.4), (0.4, 0.3, 0.02), (0, 0, 1.62), Matrix.Rotation(-0.35, 4, 'X')),
         boxo('cap', grey, (0.42, 0.32, 0.03), (0, -0.02, 1.6)), cyl('foot', steel(), 0.12, 0.1, 0.06, 12)]
export(join(parts, 'Meter'), 'meter.glb')

# ---------------------------------------------------------------- rubbish bags piled at the kerb for collection (3 piles)
for v in range(3):
    reset(); random.seed(20 + v)
    black = mat('Bag_Black', (0.015, 0.015, 0.017), 0.25, 0.0); clear = mat('Bag_Clear', (0.55, 0.55, 0.5), 0.2, 0.0); white = mat('Bag_White', (0.75, 0.75, 0.72), 0.35, 0.0)
    parts = []
    for i in range(4 + v * 2):
        m = random.choice([black, black, black, clear, white])
        parts += bag(f'b{i}', m, random.uniform(0.26, 0.36), (random.uniform(-0.7, 0.7), random.uniform(-0.3, 0.3), 0.0 if i < 4 else 0.3), random.uniform(0.65, 0.85), i + v * 10)
    if v == 2: parts.append(boxo('box', mat('Cardboard', (0.45, 0.33, 0.2), 0.9), (0.5, 0.4, 0.35), (0.9, 0.1, 0.18), Matrix.Rotation(0.4, 4, 'Z')))
    export(join(parts, f'Bags{v}'), f'trash_bags_{v}.glb')

# ---------------------------------------------------------------- newspaper / free-paper boxes (3 colours)
for v, c in enumerate([(0.08, 0.2, 0.45), (0.6, 0.08, 0.06), (0.85, 0.78, 0.2)]):
    reset()
    m = mat(f'NewsBox{v}', c, 0.45, 0.3)
    parts = [boxo('body', m, (0.5, 0.42, 0.62), (0, 0, 0.7), bevel=0.02), boxo('window', mat('NewsGlass', (0.2, 0.22, 0.22), 0.05, 0.1), (0.36, 0.01, 0.26), (0, 0.21, 0.78)),
             boxo('handle', steel(), (0.2, 0.03, 0.03), (0, 0.23, 0.58)), boxo('top', m, (0.52, 0.44, 0.03), (0, 0, 1.02))]
    for x in (-0.2, 0.2):
        for y in (-0.15, 0.15): parts.append(boxo(f'leg{x}{y}', dark(), (0.04, 0.04, 0.4), (x, y, 0.2)))
    export(join(parts, f'NewsBox{v}'), f'news_box_{v}.glb')

# ---------------------------------------------------------------- the blue round-topped mailbox (no lettering)
reset()
blue = mat('Mail_Blue', (0.03, 0.09, 0.3), 0.4, 0.3)
parts = [boxo('body', blue, (0.5, 0.52, 0.82), (0, 0, 0.62)), cyl('dome', blue, 0.26, 0.26, 0.5, 20, (0.25, 0, 1.03), Matrix.Rotation(math.pi / 2, 4, 'Y')),
         boxo('chute', mat('Mail_Dark', (0.02, 0.04, 0.12), 0.4, 0.4), (0.3, 0.06, 0.12), (0, 0.27, 1.02), Matrix.Rotation(0.3, 4, 'X')),
         boxo('panel', mat('Mail_Label', (0.75, 0.75, 0.72), 0.5), (0.22, 0.005, 0.12), (0, 0.262, 0.7))]
for x in (-0.2, 0.2):
    for y in (-0.2, 0.2): parts.append(boxo(f'l{x}{y}', blue, (0.06, 0.06, 0.22), (x, y, 0.11)))
export(join(parts, 'Mailbox'), 'mailbox.glb')

# ---------------------------------------------------------------- bike rack: the circular "hoop" rack on a post
reset()
parts = [cyl('post', steel(), 0.038, 0.038, 0.62, 12)]
pts = [Vector((math.sin(t) * 0.38, 0, 0.98 + math.cos(t) * 0.38)) for t in np.linspace(0, 2 * math.pi, 28)]
parts.append(tube_path('hoop', steel(), pts, 0.025, 8))
parts.append(cyl('base', steel(), 0.09, 0.09, 0.03, 12))
export(join(parts, 'BikeRack'), 'bike_rack.glb')

# ---------------------------------------------------------------- Con Edison style steam stack: an orange-and-white striped tube in the street
reset()
orange = mat('Stack_Orange', (0.85, 0.3, 0.04), 0.5, 0.0); white = mat('Stack_White', (0.9, 0.9, 0.88), 0.5, 0.0)
parts = [cyl('ring', dark(), 0.5, 0.5, 0.06, 20)]
for k in range(8): parts.append(cyl(f's{k}', orange if k % 2 == 0 else white, 0.32, 0.32, 0.4, 20, (0, 0, 0.06 + k * 0.4), cap=(k == 7)))
parts.append(cyl('lip', dark(), 0.35, 0.35, 0.05, 20, (0, 0, 3.26)))
export(join(parts, 'SteamStack'), 'steam_stack.glb')

# ---------------------------------------------------------------- bus shelter: steel frame, glass walls, an advert panel, a bench
reset()
frame = mat('Shelter_Steel', (0.18, 0.19, 0.2), 0.4, 0.7); glass = mat('Shelter_Glass', (0.6, 0.68, 0.7), 0.05, 0.1)
ad = mat('Shelter_Ad', (0.85, 0.85, 0.8), 0.3, 0.0, emit=(0.9, 0.88, 0.8))
W, D, Hh = 4.2, 1.5, 2.6
parts = []
for x in (-W / 2, W / 2):
    for y in (-D / 2, D / 2): parts.append(boxo(f'p{x}{y}', frame, (0.07, 0.07, Hh), (x, y, Hh / 2)))
parts.append(boxo('roof', frame, (W + 0.3, D + 0.3, 0.1), (0, 0, Hh + 0.05)))
parts.append(boxo('back', glass, (W, 0.02, Hh - 0.3), (0, -D / 2, Hh / 2 + 0.1)))
parts.append(boxo('side', glass, (0.02, D, Hh - 0.3), (-W / 2, 0, Hh / 2 + 0.1)))
parts.append(boxo('adpanel', frame, (0.12, D * 0.9, 1.9), (W / 2, 0, 1.15))); parts.append(boxo('ad', ad, (0.13, D * 0.8, 1.7), (W / 2, 0, 1.15)))
parts.append(boxo('bench', steel(), (2.2, 0.38, 0.05), (-0.6, -D / 2 + 0.25, 0.48))); parts.append(boxo('benchleg', dark(), (0.05, 0.3, 0.46), (-1.5, -D / 2 + 0.25, 0.23)))
export(join(parts, 'BusShelter'), 'bus_shelter.glb')

# ---------------------------------------------------------------- sidewalk shed: the scaffolding tunnel over the pavement (6 m long, stretched)
# Steel uprights and ledgers, a plywood deck on top painted hunter green, the underside lit by a row of lamps.
reset()
green = mat('Shed_Green', (0.06, 0.18, 0.1), 0.6, 0.1); ply = mat('Shed_Ply', (0.55, 0.45, 0.32), 0.85, 0.0, img=T('wood_d.jpg'))
lampm = mat('Shed_Lamp', (1.0, 0.95, 0.85), 0.3, 0.0, emit=(1.0, 0.92, 0.75))
L, Dp, Hh = 6.0, 2.6, 3.2
parts = []
for x in np.arange(-L / 2, L / 2 + 0.01, 2.0):
    parts.append(cyl(f'u{x}', green, 0.045, 0.045, Hh, 10, (x, Dp, 0)))
    parts.append(boxo(f'pad{x}', ply, (0.3, 0.3, 0.05), (x, Dp, 0.025)))
parts.append(boxo('ledger', green, (L, 0.12, 0.22), (0, Dp, Hh - 0.11)))
parts.append(boxo('ledger2', green, (L, 0.12, 0.22), (0, 0.15, Hh - 0.11)))
parts.append(boxo('deck', ply, (L, Dp + 0.3, 0.05), (0, Dp / 2 + 0.05, Hh)))
parts.append(boxo('parapet', green, (L, 0.04, 1.0), (0, Dp + 0.17, Hh + 0.5)))
parts.append(boxo('ceiling', green, (L, Dp, 0.02), (0, Dp / 2, Hh - 0.23)))
for x in np.arange(-L / 2 + 1.0, L / 2, 2.0): parts.append(boxo(f'lamp{x}', lampm, (0.12, 0.6, 0.04), (x, Dp / 2, Hh - 0.26)))
parts.append(tube_path('brace', green, [Vector((-L / 2, Dp, 0.4)), Vector((-L / 2 + 2.0, Dp, Hh - 0.3))], 0.03, 8))
parts.append(tube_path('brace2', green, [Vector((L / 2, Dp, 0.4)), Vector((L / 2 - 2.0, Dp, Hh - 0.3))], 0.03, 8))
export(join(parts, 'Shed'), 'shed.glb')
print('PROPS2 DONE')
