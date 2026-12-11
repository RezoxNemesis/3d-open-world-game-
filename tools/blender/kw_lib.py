"""Shared building kit for the Koliwada buildings (house_build.py's Builder, moved here for koliwada_build.py):
boxes, cylinders, walls with openings, double-sided pictures; meshes are pre-mirrored in Y on finish() for the FBX
importer, so building +Y = Unreal world +Y."""
import bpy, bmesh, math, os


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
            # wound for finish()'s Y pre-mirror (which flips winding): faces point OUT in Unreal
            f = self.bm.faces.new((bot[s], top[s], top[(s + 1) % seg], bot[(s + 1) % seg]))
            f.material_index = i
            for lo in f.loops:
                lo[self.uv].uv = (s / seg * 2 * math.pi * r, lo.vert.co.z)
        for ring, rev in ((bot, False), (top, True)):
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

    def hexa(self, bot, top, m, uvs=1.0, swap=False):
        """solid from 4 bottom + 4 top corners (each counter-clockwise seen from above); planar UVs in metres"""
        i = self.mi(m)
        vb = [self.bm.verts.new(p) for p in bot]
        vt = [self.bm.verts.new(p) for p in top]
        faces = [list(reversed(vb)), vt] + [[vb[k], vb[(k + 1) % 4], vt[(k + 1) % 4], vt[k]] for k in range(4)]
        for fv in faces:
            f = self.bm.faces.new(fv)
            f.material_index = i
            f.normal_update()
            n = f.normal
            for lo in f.loops:
                p = lo.vert.co
                if abs(n.z) > max(abs(n.x), abs(n.y)):
                    lo[self.uv].uv = (p.y * uvs, p.x * uvs) if swap else (p.x * uvs, p.y * uvs)
                elif abs(n.x) > abs(n.y):
                    lo[self.uv].uv = (p.y * uvs, p.z * uvs)
                else:
                    lo[self.uv].uv = (p.x * uvs, p.z * uvs)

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


def export(o, out):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, o.name + ".fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_space_transform=True)


