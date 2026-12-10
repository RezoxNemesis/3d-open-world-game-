"""blender -b -P house_build.py -- <out_dir>
Vikas's lab-home in Koliwada: a two-storey fisherman's house, 8 x 6 m, front (door) facing the sea (+X).
House space: metres, origin at the back-left outside corner, +X towards the front, +Y along the front, Z up,
ground-floor tiles at z 0.
  SM_LabHouse_Shell  walls (outer plaster + inner plaster), floors, stairs, railings, window grilles, roof,
                     parapet, water tank, front step
  SM_LabHouse_Props  furniture baked in place: the lab (workbench, vise, pegboard, web-shooter prototypes,
                     shelves, desk + laptop, gas cylinder, Baba's fishing net and oar), upstairs living room
                     (divan, TV, table, Baba's photo) and bedroom (bed, steel almirah), tube lights, fans
  SM_LabDoor         front door leaf, 1.0 x 2.12 m, pivot on the hinge edge (leaf runs along +Y from the pivot)
All meshes are pre-mirrored in Y (the FBX importer mirrors Y back), so in Unreal house +Y = world +Y.
Door opening: front wall x 7.8..8.0, y 1.0..2.05, z 0..2.15; door pivot at (7.86, 1.02, 0)."""
import bpy, bmesh, math, os, sys

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.expanduser("~/Games/LumenCity/house")
os.makedirs(OUT, exist_ok=True)

L, W = 8.0, 6.0          # length (x), width (y)
T = 0.2                  # wall thickness (two 0.1 layers)
H1, SLAB = 3.0, 0.2      # ground storey height, first-floor slab
Z1 = H1 + SLAB           # first-floor level 3.2
H2 = 3.0
ZR = Z1 + H2             # roof slab bottom 6.2
DOOR = (1.0, 2.05, 0.0, 2.15)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, rough=0.85, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


class Builder:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UV")
        self.mats = []

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def box(self, x0, x1, y0, y1, z0, z1, m):
        if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
            return
        i = self.mi(m)
        v = {}
        for a, x in enumerate((x0, x1)):
            for b, y in enumerate((y0, y1)):
                for c, z in enumerate((z0, z1)):
                    v[a, b, c] = self.bm.verts.new((x, y, z))
        faces = [((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), ((1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)),
                 ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)), ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)),
                 ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), ((0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1))]
        for k, f in enumerate(faces):
            face = self.bm.faces.new([v[q] for q in f])
            face.material_index = i
            for lo in face.loops:
                p = lo.vert.co
                lo[self.uv].uv = ((p.y, p.z) if k < 2 else (p.x, p.z) if k < 4 else (p.x, p.y))

    def cyl(self, cx, cy, z0, z1, r, m, seg=16):
        i = self.mi(m)
        bot = [self.bm.verts.new((cx + r * math.cos(2 * math.pi * s / seg), cy + r * math.sin(2 * math.pi * s / seg), z0)) for s in range(seg)]
        top = [self.bm.verts.new((cx + r * math.cos(2 * math.pi * s / seg), cy + r * math.sin(2 * math.pi * s / seg), z1)) for s in range(seg)]
        for s in range(seg):
            f = self.bm.faces.new((bot[s], bot[(s + 1) % seg], top[(s + 1) % seg], top[s]))
            f.material_index = i
            for lo in f.loops:
                lo[self.uv].uv = (s / seg * 2 * math.pi * r, lo.vert.co.z)
        for ring, rev in ((bot, True), (top, False)):
            f = self.bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = i
            for lo in f.loops:
                lo[self.uv].uv = (lo.vert.co.x, lo.vert.co.y)

    def picture(self, p0, right, up, w, h, m):
        """flat picture (both sides) with 0..1 UVs: p0 = bottom-left as seen from the room, right/up = unit vectors in
        Unreal's view of the room (the importer keeps house +Y = world +Y), so U runs to the viewer's right."""
        i = self.mi(m)
        c = [[p0[k] + right[k] * a * w + up[k] * b * h for k in range(3)] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for order in ((0, 1, 2, 3), (3, 2, 1, 0)):
            vs = [self.bm.verts.new(q) for q in c]          # own verts per side (bmesh refuses a duplicate face)
            f = self.bm.faces.new([vs[k] for k in order])
            f.material_index = i
            for lo, k in zip(f.loops, order):
                lo[self.uv].uv = uvs[k]

    def wall(self, axis, c, a0, a1, z0, z1, holes, m, t=0.1):
        """wall slab at axis-coordinate c..c+t running a0..a1 (along the other axis), z0..z1, minus rectangular
        holes [(u0, u1, h0, h1)]: split into vertical strips at the hole edges, each strip filled outside its holes."""
        cuts = sorted({a0, a1} | {u for h in holes for u in h[:2] if a0 < u < a1})
        for u0, u1 in zip(cuts, cuts[1:]):
            mid = (u0 + u1) / 2
            spans = sorted((h[2], h[3]) for h in holes if h[0] < mid < h[1])
            z = z0
            for h0, h1 in spans + [(z1, z1)]:
                if h0 > z:
                    if axis == "x":
                        self.box(c, c + t, u0, u1, z, h0, m)
                    else:
                        self.box(u0, u1, c, c + t, z, h0, m)
                z = max(z, h1)

    def finish(self):
        for v in self.bm.verts:
            v.co.y = -v.co.y                    # pre-mirror for the FBX importer (no face reversal)
        me = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def export(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + ".fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_space_transform=True)


# ------------------------------------------------------------------ materials
reset()
EXT = mat("LH_ExtPlaster", (0.16, 0.48, 0.50), 0.9)        # faded Koliwada turquoise
EXT2 = mat("LH_ExtTrim", (0.85, 0.72, 0.35), 0.85)         # ochre plinth / sill bands
INT = mat("LH_IntPlaster", (0.80, 0.76, 0.64), 0.9)
TILE = mat("LH_FloorTile", (0.42, 0.16, 0.11), 0.55)       # red-oxide floor
CON = mat("LH_Concrete", (0.46, 0.45, 0.43), 0.95)
WOOD = mat("LH_Wood", (0.32, 0.19, 0.10), 0.7)
DOORP = mat("LH_DoorPaint", (0.10, 0.24, 0.50), 0.6)       # blue painted wood
IRON = mat("LH_Iron", (0.10, 0.11, 0.12), 0.5, 0.6)
STEEL = mat("LH_Steel", (0.55, 0.57, 0.60), 0.35, 0.9)
TANK = mat("LH_TankBlack", (0.04, 0.04, 0.04), 0.6)
FAB = mat("LH_Fabric", (0.55, 0.12, 0.10), 0.95)
FAB2 = mat("LH_FabricGreen", (0.15, 0.35, 0.22), 0.95)
NET = mat("LH_Net", (0.18, 0.42, 0.30), 0.95)
RED = mat("LH_RedPaint", (0.60, 0.06, 0.05), 0.5)
LIGHT = mat("LH_TubeLight", (1.0, 1.0, 0.95), 0.3)
SCREEN = mat("LH_Screen", (0.02, 0.03, 0.05), 0.2)
BRASS = mat("LH_Brass", (0.75, 0.55, 0.20), 0.35, 1.0)
GLOW = mat("LH_ShooterGlow", (0.10, 0.70, 0.90), 0.3)
PH = mat("LH_Photo", (0.7, 0.6, 0.5), 0.6)
BP1 = mat("LH_Blueprint1", (0.1, 0.25, 0.5), 0.8)
BP2 = mat("LH_Blueprint2", (0.9, 0.88, 0.8), 0.8)
CAL = mat("LH_Poster", (0.9, 0.9, 0.85), 0.8)

# ------------------------------------------------------------------ shell
S = Builder("SM_LabHouse_Shell")
# window / door holes per wall: (u0, u1, z0, z1), u along the wall
front = [DOOR, (3.5, 5.0, 1.0, 2.2), (1.2, 3.2, Z1 + 0.9, Z1 + 2.3), (4.2, 5.4, Z1 + 0.9, Z1 + 2.3)]  # x = 8, u = y
back = [(2.2, 3.2, 1.2, 2.2), (1.5, 3.0, Z1 + 0.9, Z1 + 2.2)]                                      # x = 0, u = y
south = [(4.6, 6.2, 1.0, 2.2), (1.5, 3.0, Z1 + 0.9, Z1 + 2.2), (5.0, 6.5, Z1 + 0.9, Z1 + 2.2)]       # y = 0, u = x
north = [(6.0, 7.0, 1.2, 2.2), (6.2, 7.2, Z1 + 0.9, Z1 + 2.2)]                                      # y = 6, u = x
top = ZR + SLAB
for holes, axis, cout, cin, a0, a1 in ((front, "x", L - 0.1, L - T, 0, W), (back, "x", 0.0, 0.1, 0, W),
                                         (south, "y", 0.0, 0.1, T, L - T), (north, "y", W - 0.1, W - T, T, L - T)):
    S.wall(axis, cout, a0, a1, 0.0, top, holes, EXT)
    S.wall(axis, cin, a0 + (0 if axis == "y" else T), a1 - (0 if axis == "y" else T), 0.0, top, holes, INT)
# plinth band + floor band outside
S.box(L, L + 0.03, -0.03, DOOR[0], -0.3, 0.45, EXT2)        # front band stops at the door (it blocked the doorway)
S.box(L, L + 0.03, DOOR[1], W + 0.03, -0.3, 0.45, EXT2)
S.box(-0.03, 0.0, -0.03, W + 0.03, -0.3, 0.45, EXT2)
S.box(0.0, L, -0.03, 0.0, -0.3, 0.45, EXT2)
S.box(0.0, L, W, W + 0.03, -0.3, 0.45, EXT2)
S.box(L, L + 0.06, -0.06, W + 0.06, H1, Z1, EXT2)            # first-floor band on the front
# window sills (ochre) under every window
for (u0, u1, z0, z1) in front[1:]:
    S.box(L, L + 0.08, u0 - 0.05, u1 + 0.05, z0 - 0.06, z0, EXT2)
for (u0, u1, z0, z1) in back:
    S.box(-0.08, 0.0, u0 - 0.05, u1 + 0.05, z0 - 0.06, z0, EXT2)
for (u0, u1, z0, z1) in south:
    S.box(u0 - 0.05, u1 + 0.05, -0.08, 0.0, z0 - 0.06, z0, EXT2)
for (u0, u1, z0, z1) in north:
    S.box(u0 - 0.05, u1 + 0.05, W, W + 0.08, z0 - 0.06, z0, EXT2)
# iron window grilles (vertical bars, two rails) set in the middle of each opening
WIN = []


def grille(axis, c, u0, u1, z0, z1):
    WIN.append([c, (u0 + u1) / 2, (z0 + z1) / 2, u1 - u0, z1 - z0, "x"] if axis == "x" else [(u0 + u1) / 2, c, (z0 + z1) / 2, u1 - u0, z1 - z0, "y"])
    n = max(3, int((u1 - u0) / 0.12))
    for k in range(1, n):
        u = u0 + (u1 - u0) * k / n
        if axis == "x":
            S.box(c - 0.01, c + 0.01, u - 0.01, u + 0.01, z0, z1, IRON)
        else:
            S.box(u - 0.01, u + 0.01, c - 0.01, c + 0.01, z0, z1, IRON)
    for z in (z0 + 0.25, z1 - 0.25):
        if axis == "x":
            S.box(c - 0.012, c + 0.012, u0, u1, z - 0.015, z + 0.015, IRON)
        else:
            S.box(u0, u1, c - 0.012, c + 0.012, z - 0.015, z + 0.015, IRON)
for (u0, u1, z0, z1) in front[1:]:
    grille("x", L - 0.1, u0, u1, z0, z1)
for (u0, u1, z0, z1) in back:
    grille("x", 0.1, u0, u1, z0, z1)
for (u0, u1, z0, z1) in south:
    grille("y", 0.1, u0, u1, z0, z1)
for (u0, u1, z0, z1) in north:
    grille("y", W - 0.1, u0, u1, z0, z1)
# door frame (wood) inside the door opening
y0, y1, _, dz = DOOR
S.box(L - T, L, y0, y0 + 0.04, 0, dz, WOOD)
S.box(L - T, L, y1 - 0.04, y1, 0, dz, WOOD)
S.box(L - T, L, y0, y1, dz - 0.05, dz, WOOD)
# ground floor
S.box(T, L - T, T, W - T, -0.12, 0.0, TILE)
S.box(L - T, L, y0, y1, -0.12, 0.0, CON)                     # threshold
S.box(L, L + 0.9, y0 - 0.4, y1 + 0.4, -0.3, -0.12, CON)        # front step (ground outside is at about -0.3)
S.box(-0.4, L + 0.4, -0.4, W + 0.4, -0.6, -0.3, CON)           # plinth slab the house sits on
# first floor slab with the stair hole (x 1.0..5.5, y 4.8..5.8)
HX0, HX1, HY0 = 1.0, 5.5, 4.8
for (a0, a1, b0, b1) in ((T, L - T, T, HY0), (T, HX0, HY0, W - T), (HX1, L - T, HY0, W - T)):
    S.box(a0, a1, b0, b1, H1, H1 + SLAB - 0.02, CON)
    S.box(a0, a1, b0, b1, H1 + SLAB - 0.02, Z1, TILE)
# stairs: 15 risers along the back wall, bottom step at the front (x 5.3), climbing to x 1.25 at the top
N, RUN = 15, 0.27
rise = Z1 / N
for k in range(N):
    xa = 5.3 - (k + 1) * RUN
    S.box(xa, xa + RUN, HY0 + 0.05, W - T, 0.0, (k + 1) * rise, CON)
# railing around the stair hole on the first floor
for x in [HX0 + 0.3 + 0.45 * k for k in range(10) if HX0 + 0.3 + 0.45 * k < HX1]:
    S.box(x - 0.015, x + 0.015, HY0 - 0.015, HY0 + 0.015, Z1, Z1 + 0.95, IRON)
S.box(HX0 + 0.25, HX1, HY0 - 0.025, HY0 + 0.025, Z1 + 0.92, Z1 + 0.98, IRON)
for y in (HY0 + 0.35, HY0 + 0.7):
    S.box(HX1 - 0.015, HX1 + 0.015, y - 0.015, y + 0.015, Z1, Z1 + 0.95, IRON)
S.box(HX1 - 0.025, HX1 + 0.025, HY0, W - T, Z1 + 0.92, Z1 + 0.98, IRON)
# upstairs partition at x 4.0 (y 0.2..4.8) with a doorway y 1.5..2.5
S.wall("x", 4.0, T, HY0, Z1, ZR, [(1.5, 2.5, Z1, Z1 + 2.1)], INT, t=0.12)
# roof slab, parapet, water tank and its stand, stair hatch box
S.box(T, L - T, T, W - T, ZR, top, CON)
for (a0, a1, b0, b1) in ((0, L, 0, 0.15), (0, L, W - 0.15, W), (0, 0.15, 0, W), (L - 0.15, L, 0, W)):
    S.box(a0, a1, b0, b1, top, top + 0.9, EXT)
    S.box(a0 - 0.02, a1 + 0.02, b0 - 0.02, b1 + 0.02, top + 0.9, top + 0.97, EXT2)
for (x, y) in ((1.0, 1.0), (2.2, 1.0), (1.0, 2.2), (2.2, 2.2)):
    S.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, top, top + 0.8, IRON)
S.box(0.85, 2.35, 0.85, 2.35, top + 0.8, top + 0.86, IRON)
S.cyl(1.6, 1.6, top + 0.86, top + 2.1, 0.62, TANK, 24)
S.cyl(1.6, 1.6, top + 2.1, top + 2.2, 0.22, TANK, 16)
S.cyl(7.3, 5.5, top, top + 2.2, 0.03, IRON, 6)                 # cable mast
export(S.finish())

# ------------------------------------------------------------------ props (baked in house space)
P = Builder("SM_LabHouse_Props")
# --- ground floor: the lab
# workbench along the south wall
P.box(1.5, 4.0, 0.25, 0.95, 0.86, 0.92, WOOD)
for x in (1.56, 3.94):
    for y in (0.31, 0.89):
        P.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.0, 0.86, STEEL)
P.box(1.55, 3.95, 0.3, 0.9, 0.25, 0.28, WOOD)                 # lower shelf
P.box(1.8, 2.3, 0.35, 0.75, 0.28, 0.52, RED)                   # red toolbox
# vice at the right end
P.box(3.6, 3.9, 0.7, 0.9, 0.92, 1.05, IRON)
P.box(3.65, 3.85, 0.62, 0.7, 0.98, 1.08, IRON)
P.cyl(3.75, 0.58, 1.02, 1.04, 0.012, STEEL, 6)
# web-shooter prototypes: three cuffs, the newest glowing
for k, x in enumerate((2.2, 2.6, 3.0)):
    P.cyl(x, 0.6, 0.92, 1.0, 0.045, STEEL if k < 2 else BRASS, 14)
    P.cyl(x, 0.6, 1.0, 1.015, 0.02, GLOW if k == 2 else IRON, 10)
P.box(3.2, 3.45, 0.45, 0.6, 0.92, 0.95, SCREEN)                # circuit board
P.cyl(1.75, 0.45, 0.92, 1.25, 0.012, IRON, 6)                  # desk lamp stem
P.box(1.7, 1.86, 0.45, 0.6, 1.22, 1.28, STEEL)
# pegboard with tools over the bench
P.box(1.5, 4.0, 0.2, 0.23, 1.2, 2.1, WOOD)
for k in range(9):
    x = 1.7 + k * 0.26
    h = 0.18 + 0.12 * ((k * 7) % 3)
    P.box(x - 0.02, x + 0.02, 0.23, 0.26, 1.85 - h, 1.85, STEEL if k % 2 else RED)
# shelf rack on the back wall with boxes and jars
for z in (0.0, 0.5, 1.0, 1.5, 2.0):
    P.box(0.22, 0.62, 1.0, 3.2, z + 0.02, z + 0.05, STEEL)
for x, y in ((0.24, 1.02), (0.6, 1.02), (0.24, 3.18), (0.6, 3.18)):
    P.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0.0, 2.1, IRON)
for k in range(12):
    z = 0.05 + 0.5 * (k % 4)
    y = 1.15 + 0.5 * (k // 4) + 0.1 * (k % 2)
    if k % 3 == 0:
        P.cyl(0.42, y + 0.15, z, z + 0.22, 0.07, BRASS if k % 2 else GLOW, 12)
    else:
        P.box(0.28, 0.58, y, y + 0.35, z, z + 0.25 + 0.05 * (k % 2), WOOD if k % 2 else RED)
# stool
P.cyl(2.7, 1.35, 0.0, 0.6, 0.03, STEEL, 8)
P.cyl(2.7, 1.35, 0.6, 0.65, 0.18, WOOD, 16)
# desk under the front window with an old laptop and monitor
P.box(6.6, 7.7, 3.4, 4.4, 0.74, 0.78, WOOD)
for x in (6.64, 7.66):
    for y in (3.44, 4.36):
        P.box(x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0.0, 0.74, WOOD)
P.box(7.2, 7.45, 3.6, 4.2, 0.78, 0.8, IRON)                    # laptop base
P.box(7.42, 7.45, 3.6, 4.2, 0.8, 1.1, SCREEN)
P.box(6.75, 6.95, 3.55, 3.85, 0.0, 0.45, IRON)                 # cpu box under the desk
# gas cylinder + bundle of pipes in the front corner
P.cyl(7.45, 0.5, 0.0, 0.85, 0.16, RED, 18)
P.cyl(7.45, 0.5, 0.85, 0.95, 0.05, STEEL, 8)
# Baba's fishing net (heap) and oar against the north wall by the door corner
P.cyl(6.4, 5.4, 0.0, 0.18, 0.45, NET, 18)
P.cyl(6.35, 5.38, 0.18, 0.32, 0.32, NET, 16)
P.cyl(6.3, 5.4, 0.32, 0.4, 0.16, NET, 12)
P.box(7.0, 7.06, 5.65, 5.75, 0.0, 2.3, WOOD)                   # oar shaft
P.box(6.94, 7.12, 5.62, 5.78, 0.0, 0.55, WOOD)                 # blade
# pinned sheets: blueprint 1 on the south wall left of the bench (viewer looks -Y, right = +X), blueprint 2 on the
# front wall between door and window (viewer looks +X, right = +Y), the co-op calendar on the back wall
P.picture((0.45, 0.203, 1.15), (1, 0, 0), (0, 0, 1), 0.75, 1.0, BP1)
P.picture((7.797, 2.35, 1.15), (0, 1, 0), (0, 0, 1), 0.75, 1.0, BP2)
P.picture((0.203, 4.3, 1.05), (0, -1, 0), (0, 0, 1), 0.66, 0.88, CAL)
# tube lights + fan, ground floor
P.box(3.0, 4.2, 2.9, 3.0, 2.92, 2.97, LIGHT)
P.cyl(4.0, 2.5, 2.7, 3.0, 0.02, STEEL, 6)
P.cyl(4.0, 2.5, 2.66, 2.72, 0.12, STEEL, 12)
for a in range(3):
    t = a * 2 * math.pi / 3
    P.box(4.0 + 0.1 * math.cos(t) - 0.04, 4.0 + 0.6 * math.cos(t) + 0.04, 2.5 + 0.6 * math.sin(t) - 0.04,
          2.5 + 0.6 * math.sin(t) + 0.04, 2.68, 2.69, STEEL)
# --- first floor: living room (x < 4)
Z = Z1
P.box(0.3, 2.4, 0.3, 1.1, Z, Z + 0.4, WOOD)                    # divan
P.box(0.3, 2.4, 0.3, 1.1, Z + 0.4, Z + 0.52, FAB2)
P.box(0.3, 2.4, 0.22, 0.38, Z + 0.52, Z + 0.95, FAB2)
P.box(1.4, 2.2, 1.8, 2.4, Z + 0.4, Z + 0.44, WOOD)             # low table
for x in (1.44, 2.16):
    for y in (1.84, 2.36):
        P.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, Z, Z + 0.4, WOOD)
P.box(3.4, 3.85, 1.4, 2.4 - 1.0 + 1.0, Z, Z + 0.55, WOOD)      # TV stand against the partition
P.box(3.75, 3.82, 1.5, 2.3, Z + 0.6, Z + 1.05, SCREEN)
P.box(0.5, 2.8, 2.6, 4.4, Z, Z + 0.01, FAB)                    # floor mat
# Baba's photo on the back wall (beside the window, y 3.4..4.0) with a marigold garland
P.box(0.2, 0.24, 3.4, 4.0, Z + 1.5, Z + 2.2, WOOD)
# (wall at x 0.2 faces +X: the viewer looks -X, their right is -Y)
P.picture((0.252, 3.92, Z + 1.57), (0, -1, 0), (0, 0, 1), 0.44, 0.58, PH)
for k in range(9):
    yy = 3.45 + 0.0625 * k
    zz = Z + 1.5 - 0.12 * math.sin(math.pi * k / 8)
    P.cyl(0.27, yy, zz - 0.03, zz + 0.03, 0.035, EXT2, 8)
P.box(1.5, 2.7, 2.0, 2.1, ZR - 0.08, ZR - 0.03, LIGHT)
# --- first floor: bedroom (x > 4)
P.box(5.6, 7.7, 3.6, 4.7, Z, Z + 0.45, WOOD)                   # bed
P.box(5.65, 7.65, 3.65, 4.65, Z + 0.45, Z + 0.62, FAB)
P.box(7.4, 7.7, 3.6, 4.7, Z, Z + 0.95, WOOD)                   # headboard
P.box(7.05, 7.38, 3.8, 4.5, Z + 0.62, Z + 0.74, FAB2)          # pillow
P.box(4.3, 5.2, 0.25, 0.85, Z, Z + 1.9, STEEL)                 # steel almirah
P.box(4.74, 4.76, 0.85, 0.87, Z + 0.9, Z + 1.2, IRON)
P.box(6.0, 7.2, 0.25, 0.35, ZR - 0.08, ZR - 0.03, LIGHT)
P.cyl(6.0, 2.5, ZR - 0.3, ZR, 0.02, STEEL, 6)
for a in range(3):
    t = a * 2 * math.pi / 3 + 0.4
    P.box(6.0 + 0.1 * math.cos(t) - 0.04, 6.0 + 0.6 * math.cos(t) + 0.04, 2.5 + 0.6 * math.sin(t) - 0.04,
          2.5 + 0.6 * math.sin(t) + 0.04, ZR - 0.32, ZR - 0.31, STEEL)
export(P.finish())

# ------------------------------------------------------------------ door leaf
D = Builder("SM_LabDoor")
D.box(-0.022, 0.022, 0.0, 1.0, 0.0, 2.08, DOORP)
for (z0, z1) in ((0.15, 0.95), (1.15, 1.95)):                   # raised panels both sides
    D.box(-0.032, 0.032, 0.12, 0.88, z0, z1, DOORP)
D.box(-0.06, 0.06, 0.86, 0.9, 1.0, 1.05, BRASS)                 # handle
D.box(-0.05, 0.05, 0.84, 0.92, 1.12, 1.2, BRASS)                # latch plate
export(D.finish())
import json
json.dump({"windows": WIN}, open(os.path.join(OUT, "house.json"), "w"), indent=1)
print("HOUSE OK", OUT, len(WIN), "windows")
