"""NYC street trees, made from scratch in Blender (no add-ons): recursive branching skeleton -> tapered tube mesh
(bark), leaf-cluster cards at the twig ends (alpha texture), vertex colour R = sway weight (0 trunk base .. 1 twig
tips) for the wind shader in Unreal.  Species after the city's real street-tree census mix:
London plane (broad, the most common), honey locust (airy, fine leaves), pin oak (pyramidal), ginkgo (upright),
Callery pear (dense oval).  Three seeds each.
blender -b -P street_trees.py -- OUTDIR"""
import bpy, bmesh, sys, os, math, random
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.expanduser("~/Games/LumenNYC/work/trees")
os.makedirs(OUT, exist_ok=True)

# species: trunk height, trunk radius, levels, children per branch, branch angle, length ratio, upward pull,
# crown spread, leaf card size, cards per twig
SPECIES = {
    "LondonPlane": dict(h=4.2, r=0.20, lv=4, kids=(3, 4), ang=(38, 55), ratio=0.62, up=0.15, card=0.85, cards=4, bend=0.10),
    "HoneyLocust": dict(h=3.6, r=0.15, lv=4, kids=(2, 4), ang=(40, 65), ratio=0.66, up=0.05, card=0.70, cards=3, bend=0.15),
    "PinOak":      dict(h=5.5, r=0.17, lv=4, kids=(3, 5), ang=(55, 80), ratio=0.50, up=-0.05, card=0.70, cards=4, bend=0.05, leader=True),
    "Ginkgo":      dict(h=5.0, r=0.14, lv=3, kids=(3, 4), ang=(25, 40), ratio=0.55, up=0.35, card=0.60, cards=4, bend=0.05, leader=True),
    "CalleryPear": dict(h=3.0, r=0.15, lv=4, kids=(3, 5), ang=(25, 45), ratio=0.60, up=0.30, card=0.75, cards=5, bend=0.08),
}
# Lumen City: Indian street / park trees (h trunk to first fork, metres)
SPECIES_IN = {
    "Neem":     dict(h=2.6, r=0.24, lv=4, kids=(3, 4), ang=(35, 55), ratio=0.64, up=0.20, card=0.95, cards=6, bend=0.12),
    "Gulmohar": dict(h=3.0, r=0.26, lv=4, kids=(3, 4), ang=(42, 62), ratio=0.68, up=0.14, card=1.0, cards=5, bend=0.10),
    "Ashoka":   dict(h=1.2, r=0.18, lv=3, kids=(5, 7), ang=(70, 95), ratio=0.22, up=-0.45, card=0.90, cards=4, bend=0.05,
                     leader=True, leader_len=9.0),
    "Peepal":   dict(h=3.0, r=0.34, lv=4, kids=(3, 5), ang=(35, 60), ratio=0.66, up=0.10, card=1.05, cards=6, bend=0.14),
    "RainTree": dict(h=3.2, r=0.38, lv=4, kids=(3, 4), ang=(48, 66), ratio=0.70, up=0.10, card=1.1, cards=6, bend=0.12),
}


def frame(d):
    d = d.normalized()
    a = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    x = d.cross(a).normalized()
    y = d.cross(x).normalized()
    return x, y


def grow(sp, rnd):
    """returns branches [(points[], radii[], level)] and twig tips [(pos, dir)]"""
    branches, tips = [], []

    def branch(p0, d, length, r0, level, sway0):
        n = max(4, int(length / 0.35))
        pts, rad, sw = [p0.copy()], [r0], [sway0]
        p, dd = p0.copy(), d.copy()
        for i in range(1, n + 1):
            # gentle random bend + pull up (or down for pin oak lower limbs)
            dd = (dd + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * sp["bend"]
                  + Vector((0, 0, sp["up"] * 0.15))).normalized()
            p = p + dd * (length / n)
            pts.append(p.copy())
            rad.append(r0 * (1 - 0.75 * i / n) + 0.004)
            sw.append(min(1.0, sway0 + (1 - sway0) * 0.35 * i / n))
        branches.append((pts, rad, level, sw))
        if level >= sp["lv"]:
            tips.append((p.copy(), dd.copy(), sw[-1]))
            return
        k = rnd.randint(*sp["kids"])
        x, y = frame(dd)
        for j in range(k):
            t = rnd.uniform(0.45, 1.0) if level > 0 else rnd.uniform(0.55, 1.0)
            idx = min(len(pts) - 1, max(1, int(t * (len(pts) - 1))))
            phi = 2 * math.pi * (j / k) + rnd.uniform(-0.4, 0.4)
            th = math.radians(rnd.uniform(*sp["ang"]))
            nd = (dd * math.cos(th) + (x * math.cos(phi) + y * math.sin(phi)) * math.sin(th)).normalized()
            if level == 0 and sp.get("leader") and j == 0:
                nd = (dd * 3 + nd).normalized()
            branch(pts[idx], nd, length * sp["ratio"] * rnd.uniform(0.85, 1.15), rad[idx] * 0.7, level + 1, sw[idx])

    # trunk with a straight clear bole (street trees are pruned up for traffic/pedestrians)
    if sp.get("leader_len"):
        L = sp["leader_len"]
        n = 14
        pts = [Vector((0, 0, 0))]; rad = [sp["r"]]; sw = [0.0]
        for i in range(1, n + 1):
            pts.append(Vector((rnd.uniform(-.04, .04), rnd.uniform(-.04, .04), L * i / n))); rad.append(sp["r"] * (1 - 0.85 * i / n) + 0.01)
            sw.append(0.5 * i / n)
        branches.append((pts, rad, 0, sw))
        for i in range(3, n + 1):
            for j in range(rnd.randint(*sp["kids"])):
                phi = rnd.uniform(0, 2 * math.pi)
                th = math.radians(rnd.uniform(*sp["ang"]))
                nd = Vector((math.cos(phi) * math.sin(th), math.sin(phi) * math.sin(th), math.cos(th))).normalized()
                ln = 2.2 * (1.15 - i / n) + 0.5            # long low branches, short at the spire: a narrow cone
                branch(pts[i], nd, ln, rad[i] * 0.5, 2, sw[i])
        tips.append((pts[-1], Vector((0, 0, 1)), 1.0))
        return branches, tips
    branch(Vector((0, 0, 0)), Vector((rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), 1)), sp["h"], sp["r"], 0, 0.0)
    return branches, tips


def tube(bm, pts, rad, sw, uvlayer, col, sides):
    rings = []
    for i, (p, r) in enumerate(zip(pts, rad)):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        x, y = frame(d)
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v = bm.verts.new(p + (x * math.cos(a) + y * math.sin(a)) * r)
            ring.append(v)
        rings.append((ring, sw[i], i))
    for (r0, s0, i0), (r1, s1, i1) in zip(rings, rings[1:]):
        for k in range(sides):
            f = bm.faces.new((r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k]))
            for li, (u, v, s) in zip(f.loops, ((k / sides, i0 * 0.35, s0), ((k + 1) / sides, i0 * 0.35, s0),
                                                ((k + 1) / sides, i1 * 0.35, s1), (k / sides, i1 * 0.35, s1))):
                li[uvlayer].uv = (u, v)
                li[col] = (s * 0.3, 0, 0, 1)          # trunk/branches sway little


def leaves(bm, tips, sp, rnd, uvlayer, col):
    for p, d, s in tips:
        for c in range(sp["cards"]):
            cen = p + Vector((rnd.uniform(-.25, .25), rnd.uniform(-.25, .25), rnd.uniform(-.15, .2)))
            n = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.3, 1))).normalized()
            x, y = frame(n)
            sz = sp["card"] * rnd.uniform(0.8, 1.2) / 2
            q = rnd.randint(0, 3)                    # one of 4 clusters in the 2x2 atlas
            u0, v0 = (q % 2) * 0.5, (q // 2) * 0.5
            vs = [bm.verts.new(cen + (x * a + y * b) * sz) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            f = bm.faces.new(vs)
            for li, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                li[uvlayer].uv = (u0 + u * 0.5, v0 + v * 0.5)
                li[col] = (1.0, rnd.random(), 0, 1)  # R sway, G per-card phase/tint variation


def build(name, sp, seed, bark="M_Tree_Bark"):
    rnd = random.Random(seed)
    branches, tips = grow(sp, rnd)
    for part, mat in (("bark", bark), ("leaves", "M_Tree_Leaves_" + name)):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        col = bm.loops.layers.color.new("Col")
        if part == "bark":
            for pts, rad, lv, sw in branches:
                if rad[0] < 0.006:
                    continue
                tube(bm, pts, rad, sw, uv, col, 10 if lv == 0 else (6 if lv < 3 else 4))
        else:
            leaves(bm, tips, sp, rnd, uv, col)
        me = bpy.data.meshes.new("%s_%d_%s" % (name, seed, part))
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(o)
        m = bpy.data.materials.get(mat) or bpy.data.materials.new(mat)
        me.materials.append(m)
        for pl in me.polygons:
            pl.use_smooth = part == "bark"
    return len(tips)


def export(name, seed):
    objs = [o for o in bpy.data.objects if o.name.startswith("%s_%d_" % (name, seed))]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = "SM_Tree_%s_%d" % (name, seed)
    bpy.ops.object.select_all(action="DESELECT")
    j.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, j.name + ".fbx"), use_selection=True, object_types={"MESH"},
                             mesh_smooth_type="FACE", colors_type="LINEAR")
    bpy.data.objects.remove(j)


bpy.ops.wm.read_factory_settings(use_empty=True)
INDIA = len(argv) > 1 and argv[1] == "india"
for name, sp in (SPECIES_IN if INDIA else SPECIES).items():
    for seed in (1, 2, 3):
        n = build(name, sp, seed * 101 + len(name), "M_Tree_BarkIN" if INDIA else "M_Tree_Bark")
        export(name, seed * 101 + len(name))
        print("TREE", name, seed, "tips", n)
print("TREES DONE")
