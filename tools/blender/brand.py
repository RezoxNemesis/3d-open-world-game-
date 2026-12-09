"""LUMEN brand identity for the platform cars (original design).

Emblem: a bold "L" whose foot throws a beam of light up to a four-point star; the star sits in the gap of an open
ring - the light escaping the circle.  Brand colour: Lumen Cyan.  Signature lighting: a thin white light line across the
nose with the emblem lit in its centre, and the emblem set in the middle of the rear light bar.

Shapes are defined in a unit circle (radius 1, +Y up) and extruded; every placed piece carries the bone it rides on."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
import interior_build as ib
from interior_build import M, mat

CYAN = (0.0, 0.62, 0.85)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def mats():
    M["logo"] = mat("LumenChrome", (0.92, 0.93, 0.95), 0.08, 1.0)
    M["logo_lit"] = mat("LumenStarLit", (0.6, 0.9, 1.0), 0.2, emit=(0.55, 0.92, 1.0), estr=12.0)
    M["cyan_lit"] = mat("LumenCyanLit", CYAN, 0.3, emit=CYAN, estr=6.0)
    M["sill"] = mat("LumenSillPlate", (0.02, 0.02, 0.022), 0.25, 0.8)
    M["lumen_cyan"] = mat("LumenCyanPaint", CYAN, 0.25, 0.3, coat=1.0)


# ------------------------------------------------------------------ emblem shapes (unit circle)
GAP0, GAP1 = math.radians(22), math.radians(68)          # ring opening (upper right), star sits in it
STAR_C = Vector((math.cos(math.radians(45)) * 0.93, math.sin(math.radians(45)) * 0.93))


def ring_poly(r0=0.84, r1=1.0, seg=72):
    a0, a1 = GAP1, GAP0 + 2 * math.pi
    outer = [Vector((r1 * math.cos(a0 + (a1 - a0) * i / seg), r1 * math.sin(a0 + (a1 - a0) * i / seg))) for i in range(seg + 1)]
    inner = [Vector((r0 * math.cos(a0 + (a1 - a0) * i / seg), r0 * math.sin(a0 + (a1 - a0) * i / seg))) for i in range(seg + 1)]
    return outer + inner[::-1]


def star_poly(c=STAR_C, R=0.30, r=0.065, rot=0.0):
    pts = []
    for k in range(8):
        a = rot + k * math.pi / 4
        rr = R if k % 2 == 0 else r
        pts.append(Vector((c.x + rr * math.cos(a), c.y + rr * math.sin(a))))
    return pts


def l_poly():
    # stem with a slanted top, foot that ends in a cut toward the star
    return [Vector(p) for p in ((-0.46, -0.56), (0.52, -0.56), (0.40, -0.32), (-0.20, -0.32), (-0.20, 0.50), (-0.46, 0.62))]


def beam_poly():
    a, b = Vector((-0.08, -0.20)), STAR_C + (Vector((-0.5, -0.5)).normalized() * 0.20)
    d = (b - a).normalized(); n = Vector((-d.y, d.x))
    return [a - n * 0.035, b - n * 0.012, b + n * 0.012, a + n * 0.035]


def emblem(name, diameter, base="logo", star="logo_lit", depth=0.004):
    """emblem mesh in local XY (facing +Z), centred, diameter in metres. Returns one object (2 materials)."""
    s = diameter / 2
    bm = bmesh.new()
    def add(poly, mi, z0, z1):
        vb = [bm.verts.new((p.x * s, p.y * s, z0)) for p in poly]
        vt = [bm.verts.new((p.x * s, p.y * s, z1)) for p in poly]
        ft = bm.faces.new(vt); ft.material_index = mi
        fb = bm.faces.new(vb[::-1]); fb.material_index = mi
        n = len(poly)
        for i in range(n):
            f = bm.faces.new((vb[i], vb[(i + 1) % n], vt[(i + 1) % n], vt[i])); f.material_index = mi
    add(ring_poly(), 0, 0, depth)
    add(l_poly(), 0, 0, depth * 1.2)
    add(beam_poly(), 1, 0, depth * 1.1)
    add(star_poly(), 1, 0, depth * 1.3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = ib.obj(name, bm, base, 0, smooth_=False, extra=(star,))
    return o


def text_mesh(name, text, height, base, depth=0.002, spacing=1.25):
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body = text; cu.size = height * 1.38; cu.extrude = depth / 2; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    cu.space_character = spacing
    try:
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception:
        pass
    tmp = bpy.data.objects.new(name + "_tmp", cu); bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True); bpy.data.curves.remove(cu)
    me.materials.clear(); me.materials.append(M[base])
    o = bpy.data.objects.new(name, me)
    return o


def orient(o, c, normal, up):
    """local +Z -> normal, local +Y -> up (projected), placed at c."""
    z = Vector(normal).normalized(); y = (Vector(up) - z * Vector(up).dot(z)).normalized(); x = y.cross(z)
    Mx = Matrix((x, y, z)).transposed().to_4x4(); Mx.translation = Vector(c)
    o.matrix_world = Mx
    return o


def link(o, coll, bone):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o); o["bone"] = bone
    return o


def logo_render(path, light=False):
    """the emblem + wordmark as a picture (for the owner): ortho render on a dark or light background."""
    sc = bpy.data.scenes.new("LumenLogo"); win = bpy.context.window
    old = win.scene; win.scene = sc
    try:
        ink = (0.04, 0.05, 0.07) if light else (0.95, 0.96, 0.98)
        flat = mat("LumenLogoFlat", ink, 0.5, emit=ink, estr=1.0)
        star = mat("LumenLogoStar", CYAN, 0.5, emit=CYAN, estr=1.0)
        e = emblem("logo_preview", 1.0); e.data.materials[0] = flat; e.data.materials[1] = star
        for c in list(e.users_collection):
            c.objects.unlink(e)
        sc.collection.objects.link(e)
        t = text_mesh("logo_word", "LUMEN", 0.22, "logo", 0.01, 1.6); t.data.materials[0] = flat
        sc.collection.objects.link(t)
        t.location = (0, -0.82, 0)
        cam = bpy.data.objects.new("lc", bpy.data.cameras.new("lc")); sc.collection.objects.link(cam); sc.camera = cam
        cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.2; cam.location = (0, -0.18, 3)
        names = [x.identifier for x in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
        sc.render.resolution_x = sc.render.resolution_y = 1400
        sc.world = bpy.data.worlds.new("lw"); sc.world.use_nodes = True
        bg = (0.92, 0.93, 0.95, 1) if light else (0.012, 0.014, 0.02, 1)
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = bg
        sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = 0.0
        for loc, en in (((-2, -2, 4), 900), ((2, 1, 3), 500)):
            l = bpy.data.objects.new("ll", bpy.data.lights.new("ll", "AREA")); l.data.energy = en; l.data.size = 2; l.location = loc
            l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(l)
        sc.render.filepath = path; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        win.scene = old
        for ob in list(sc.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(sc)
