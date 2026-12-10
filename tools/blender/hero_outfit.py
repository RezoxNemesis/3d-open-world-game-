"""Hero street outfit fitted to Vikas' MetaHuman body: jeans, T-shirt, sneakers.
Each garment is a shell grown from the body's own faces (picked by which bones drive them), pushed out
along the normals and thickened, so it follows the body exactly and never shows skin through it.
Weights are copied from the body, so in Unreal it is leader-posed to the body like the MetaHuman outfit.
blender -b -P hero_outfit.py -- <body.fbx> <out.fbx> <preview.png>"""
import sys, math
import bpy, bmesh
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, PREV = argv[0], argv[1], argv[2]
OUTFIT = argv[3] if len(argv) > 3 else None
SHOES = argv[4] if len(argv) > 4 else None      # an MPFB character on the Manny skeleton whose shoes we take
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("MESHES", [(o.name, len(o.data.vertices)) for o in meshes])
# the MetaHuman body comes in as several parts (torso, arms, legs...); keep LOD0 parts only and join them
meshes = [o for o in meshes if "LOD" not in o.name.upper() or "LOD0" in o.name.upper()]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.0001)
bpy.ops.object.mode_set(mode="OBJECT")
print("BODY", body.name, len(body.data.vertices), "dims", tuple(round(d, 3) for d in body.dimensions))

GROUPS = {g.index: g.name for g in body.vertex_groups}


def bone_weights(v):
    return {GROUPS[g.group]: g.weight for g in v.groups if g.weight > 0.001}


def has(names, keys):
    return any(any(k in n for k in keys) for n in names)


def pick(test):
    """Face indices whose vertices all pass test(weights dict, co)."""
    me = body.data
    ok = [test(bone_weights(v), v.co) for v in me.vertices]
    return [f.index for f in me.polygons if all(ok[i] for i in f.vertices)]


L_SIGN = 1.0 if (arm.matrix_world @ arm.data.bones['thigh_l'].head_local).x > 0 else -1.0
zs = [v.co.z for v in body.data.vertices]
H = max(zs) - min(zs)
Z0 = min(zs)
UNIT = 1.0 if H > 50 else 0.01  # body in cm (UE export) or m
print("height", H, "Z0", Z0, "world zmin", min((body.matrix_world @ v.co).z for v in body.data.vertices))


def w_sum(w, keys):
    return sum(x for n, x in w.items() if any(k in n.lower() for k in keys))


LEG = ("pelvis", "thigh", "calf")
FOOT = ("foot", "ball", "toe")
TORSO = ("spine", "clavicle", "upperarm")
ARMS_LOW = ("lowerarm", "hand", "neck", "head")

jeans = lambda w, co: w_sum(w, LEG + ("spine_01",)) > 0.45 and w_sum(w, FOOT) < 0.4 and co.z > Z0 + 0.045 * H and co.z < Z0 + 0.60 * H
tee = lambda w, co: w_sum(w, TORSO) > 0.5 and w_sum(w, ARMS_LOW) < 0.15 and w_sum(w, ("thigh",)) < 0.05 and co.z > Z0 + 0.50 * H and co.z < Z0 + 0.83 * H \
    and not (w_sum(w, ("upperarm",)) > 0.5 and abs(co.x) > 0.25 * H)
shoe = lambda w, co: co.z < Z0 + 0.075 * H


def shell(name, faces, offset, thick, color, rough=0.8, push_w=None):
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    keep = set(faces)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    m2 = bpy.data.meshes.new(name)
    bm.to_mesh(m2)
    bm.free()
    o = bpy.data.objects.new(name, m2)
    bpy.context.collection.objects.link(o)
    o.matrix_world = body.matrix_world
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    for g in body.vertex_groups:
        o.vertex_groups.new(name=g.name)
    bpy.context.view_layer.objects.active = o
    # smooth the shell a little so it drapes instead of hugging every muscle
    sm = o.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
    sm.factor, sm.iterations, sm.use_only_smooth = 0.5, 6, True
    disp = o.modifiers.new("push", "DISPLACE")
    disp.strength, disp.mid_level, disp.direction = offset * UNIT * 100, 0.0, "NORMAL"
    if push_w:
        pg = o.vertex_groups.new(name="_push")
        for v in o.data.vertices:
            pg.add([v.index], push_w(v.co), "REPLACE")
        disp.vertex_group = "_push"
    sol = o.modifiers.new("thick", "SOLIDIFY")
    sol.thickness, sol.offset, sol.use_rim = thick * UNIT * 100, 1.0, True
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    dt = o.modifiers.new("w", "DATA_TRANSFER")
    dt.object, dt.use_vert_data, dt.data_types_verts, dt.vert_mapping = body, True, {"VGROUP_WEIGHTS"}, "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "ALL", "NAME"
    bpy.ops.object.modifier_apply(modifier="w")
    am = o.modifiers.new("arm", "ARMATURE")
    am.object = arm
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    bb = [o.matrix_world @ Vector(b) for b in o.bound_box]
    print(name, len(o.data.vertices), "verts", "zmin", round(min(b.z for b in bb), 3), "zmax", round(max(b.z for b in bb), 3))
    return o


def _bone_head(name):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.head_local


def sneakers():
    """Real sneaker shape per foot: lofted rounded sections from heel to toe around the foot, flat sole on the ground,
    white upper + dark sole, skinned to foot/ball bones."""
    mw = body.matrix_world
    wv = [mw @ v.co for v in body.data.vertices]
    ground = min(v.z for v in wv)
    bm = bmesh.new()
    vg = {}
    for side in ("l", "r"):
        a, b = _bone_head("foot_" + side), _bone_head("ball_" + side)
        fwd = Vector((b.x - a.x, b.y - a.y, 0)).normalized()
        lat = Vector((-fwd.y, fwd.x, 0))
        pts = [v for v in wv if v.z < ground + 0.11 and (v - a).xy.length < 0.25 and (v - a).dot(lat) * (1 if side == "l" else 1) is not None]
        pts = [v for v in pts if abs((v - a).dot(lat)) < 0.09]
        u = [(v - a).dot(fwd) for v in pts]
        u0, u1 = min(u) - 0.012, max(u) + 0.018
        N, M = 18, 20
        rings = []
        for i in range(N + 1):
            t = i / N
            uu = u0 + (u1 - u0) * t
            sl = [v for v, x in zip(pts, u) if abs(x - uu) < 0.02] or pts
            ls = [(v - a).dot(lat) for v in sl]
            cx = (min(ls) + max(ls)) / 2
            hw = (max(ls) - min(ls)) / 2 + 0.010
            top = max(v.z for v in sl) + 0.010 + 0.025 * max(0.0, 1 - abs(t - 0.25) / 0.25)
            # toe cap rounds down, heel counter rounds the back
            end = min(t / 0.12, (1 - t) / 0.22, 1.0)
            hw *= 0.55 + 0.45 * math.sqrt(max(end, 0))
            top = ground + (top - ground) * (0.55 + 0.45 * math.sqrt(max(end, 0)))
            top = min(top, ground + 0.13)
            ring = []
            for k in range(M):
                ang = 2 * math.pi * k / M
                cxs, sn = math.cos(ang), math.sin(ang)
                # superellipse section: flat bottom, rounded top
                ex = math.copysign(abs(cxs) ** 0.6, cxs)
                ey = math.copysign(abs(sn) ** (0.6 if sn > 0 else 0.25), sn)
                zc = ground + (top - ground) / 2
                p = a + fwd * uu + lat * (cx + ex * hw)
                p.z = zc + ey * (top - ground) / 2
                p.z = max(p.z, ground - 0.002)
                ring.append(bm.verts.new(mw.inverted() @ p))
                vg[ring[-1]] = (side, t)
            rings.append(ring)
        for i in range(N):
            for k in range(M):
                bm.faces.new((rings[i][k], rings[i][(k + 1) % M], rings[i + 1][(k + 1) % M], rings[i + 1][k]))
        for r, rev in ((rings[0], True), (rings[-1], False)):
            bm.faces.new(list(reversed(r)) if rev else r)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Hero_Sneakers")
    bm.verts.index_update()
    order = list(bm.verts)
    bm.to_mesh(me)
    o = bpy.data.objects.new("Hero_Sneakers", me)
    bpy.context.collection.objects.link(o)
    o.matrix_world = body.matrix_world
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    white = bpy.data.materials.new("Hero_SneakerUpper"); white.use_nodes = True
    white.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.86, 0.86, 0.84, 1)
    sole = bpy.data.materials.new("Hero_SneakerSole"); sole.use_nodes = True
    sole.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.06, 0.06, 0.07, 1)
    o.data.materials.append(white); o.data.materials.append(sole)
    for poly in o.data.polygons:
        z = (o.matrix_world @ poly.center).z
        poly.material_index = 1 if z < ground + 0.022 else 0
        poly.use_smooth = True
    for g in ("foot_l", "ball_l", "foot_r", "ball_r"):
        o.vertex_groups.new(name=g)
    for v, bv in zip(o.data.vertices, order):
        side, t = vg[bv]
        wb = min(max((t - 0.55) / 0.25, 0.0), 1.0)
        o.vertex_groups["foot_" + side].add([v.index], 1 - wb, "REPLACE")
        if wb > 0:
            o.vertex_groups["ball_" + side].add([v.index], wb, "REPLACE")
    am = o.modifiers.new("arm", "ARMATURE"); am.object = arm
    print("Hero_Sneakers", len(o.data.vertices), "verts")
    return o


def real_shoes(path):
    """Take the modelled, textured shoes off an MPFB character (Manny skeleton) and fit them to the hero's feet:
    per foot a similarity transform maps that rig's heel->ball line onto Vikas' (scale by foot length, turn about Z),
    sole dropped onto his ground; the shoe keeps its own foot/ball weights (same bone names on the MetaHuman)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    src_arm = [o for o in new if o.type == "ARMATURE"][0]
    shoe = None
    for o in new:
        if o.type == "MESH" and any(m and "shoe" in m.name.lower() for m in o.data.materials):
            shoe = o
    if shoe is None:
        raise RuntimeError("no shoes in " + path)
    # keep only the shoe faces
    names = [m.name.lower() if m else "" for m in shoe.data.materials]
    bm = bmesh.new(); bm.from_mesh(shoe.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if "shoe" not in names[f.material_index]], context="FACES")
    bm.to_mesh(shoe.data); bm.free()
    shoe_mat = [m for m in shoe.data.materials if m and "shoe" in m.name.lower()][0]
    shoe_mat.name = "Hero_Shoes"
    sw = shoe.matrix_world.copy()
    sg = {g.index: g.name for g in shoe.vertex_groups}

    def sb(name):
        b = src_arm.data.bones.get(name)
        return src_arm.matrix_world @ b.head_local

    mw = body.matrix_world
    ground = min((mw @ v.co).z for v in body.data.vertices)
    out_v, out_w = [], []
    for v in shoe.data.vertices:
        wts = {sg[g.group]: g.weight for g in v.groups if g.weight > 0.001 and g.group in sg}
        side = "l" if sum(w for n, w in wts.items() if n.endswith("_l")) >= sum(w for n, w in wts.items() if n.endswith("_r")) else "r"
        out_v.append((side, sw @ v.co))
        out_w.append(wts)
    # fit by geometry (that rig's bones do not sit where its meshes are): per side, the shoe's own long axis
    # (PCA in plan) and length are mapped onto the hero's foot (its skin verts near the ground), sole on the ground
    def pca_axis(pts):
        cx = sum(p.x for p in pts) / len(pts); cy = sum(p.y for p in pts) / len(pts)
        sxx = sum((p.x - cx) ** 2 for p in pts); syy = sum((p.y - cy) ** 2 for p in pts)
        sxy = sum((p.x - cx) * (p.y - cy) for p in pts)
        ang = 0.5 * math.atan2(2 * sxy, sxx - syy)
        d = Vector((math.cos(ang), math.sin(ang)))
        return Vector((cx, cy)), d

    mw = body.matrix_world
    wv = [mw @ v.co for v in body.data.vertices]
    ground = min(v.z for v in wv)
    xf = {}
    for side in ("l", "r"):
        sgn = 1 if _bone_head("foot_" + side).x > 0 else -1
        foot = [v for v in wv if v.z < ground + 0.06 and v.x * sgn > 0.03 and abs(v.x - _bone_head("foot_" + side).x) < 0.12]
        fc, fd = pca_axis(foot)
        fwd2 = (_bone_head("ball_" + side) - _bone_head("foot_" + side)).xy
        if fd.dot(fwd2) < 0:
            fd = -fd
        fu = [(v.xy - fc).dot(fd) for v in foot]
        flen = max(fu) - min(fu); fmid = fc + fd * ((max(fu) + min(fu)) / 2)
        sp = [p for sd, p in out_v if (p.x > 0) == (sgn > 0)]
        sc_, sd_ = pca_axis(sp)
        if sd_.y > 0:                        # that rig faces -Y like the MetaHuman
            sd_ = -sd_
        su = [(p.xy - sc_).dot(sd_) for p in sp]
        slen = max(su) - min(su); smid = sc_ + sd_ * ((max(su) + min(su)) / 2)
        sole1 = min(p.z for p in sp)
        sc = (flen + 0.03) / slen
        ang = math.atan2(fd.y, fd.x) - math.atan2(sd_.y, sd_.x)
        xf[side] = (smid, fmid, sc, ang, sole1, sgn)
    me = bpy.data.meshes.new("Hero_Shoes")
    co = []
    for side_w, p in out_v:
        side = "l" if (p.x > 0) == (xf["l"][5] > 0) else "r"
        smid, fmid, sc, ang, sole1, _ = xf[side]
        q = p.xy - smid
        x = q.x * math.cos(ang) - q.y * math.sin(ang)
        y = q.x * math.sin(ang) + q.y * math.cos(ang)
        co.append(Vector((fmid.x + x * sc, fmid.y + y * sc, ground - 0.004 + (p.z - sole1) * sc)))
    # low-cut: drop the high collar/tongue above ~11 cm (it stood up beside the jeans hem)
    cut = ground + 0.11
    keep = [f for f in shoe.data.polygons if min(co[i].z for i in f.vertices) < cut]
    me.from_pydata([tuple(c) for c in co], [], [tuple(f.vertices) for f in keep])
    keep_idx = [f.index for f in keep]
    uvl = me.uv_layers.new(name="UVMap")
    if shoe.data.uv_layers:
        src_uv = shoe.data.uv_layers.active.data
        k = 0
        for fi in keep_idx:
            f = shoe.data.polygons[fi]
            for li in range(f.loop_start, f.loop_start + f.loop_total):
                uvl.data[k].uv = src_uv[li].uv
                k += 1
    me.materials.append(shoe_mat)
    for pl in me.polygons:
        pl.use_smooth = True
    o = bpy.data.objects.new("Hero_Shoes", me)
    bpy.context.collection.objects.link(o)
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    for i, wts in enumerate(out_w):
        for n, w in wts.items():
            if n not in o.vertex_groups:
                if arm.data.bones.get(n) is None:
                    continue
                o.vertex_groups.new(name=n)
            o.vertex_groups[n].add([i], w, "REPLACE")
    am = o.modifiers.new("arm", "ARMATURE"); am.object = arm
    for ob in new:
        bpy.data.objects.remove(ob)
    print("Hero_Shoes", len(me.vertices), "verts, scale", {k: round(v[2], 3) for k, v in xf.items()})
    return o


# the MetaHuman outfit's shorts stay on (the body has no hips under them): the jeans legs must meet their hem flush
SHORTS = None
if OUTFIT:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=OUTFIT)
    new_objs = [o for o in bpy.data.objects if o not in before]
    for o in new_objs:
        if o.type == "ARMATURE":
            for c in list(o.children):
                mw_ = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = mw_
            bpy.data.objects.remove(o)
    om = [o for o in bpy.data.objects if o.type == "MESH" and o not in (body,) and o in new_objs]
    if om:
        bpy.ops.object.select_all(action="DESELECT")
        for o in om:
            o.select_set(True)
        bpy.context.view_layer.objects.active = om[0]
        if len(om) > 1:
            bpy.ops.object.join()
        SHORTS = bpy.context.view_layer.objects.active
        # keep only the shorts faces
        names = [m.name if m else "" for m in SHORTS.data.materials]
        bm = bmesh.new(); bm.from_mesh(SHORTS.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if "Short" not in names[f.material_index]], context="FACES")
        bm.to_mesh(SHORTS.data); bm.free()
        bb = [SHORTS.matrix_world @ Vector(c) for c in SHORTS.bound_box]
        print("SHORTS", len(SHORTS.data.vertices), "verts", "z", round(min(v.z for v in bb), 3), round(max(v.z for v in bb), 3))
LEGTOP = max(body.data.vertices[i].co.z for f in pick(jeans) for i in body.data.polygons[f].vertices)
# loose straight-leg fit: 1 cm off the skin at the ankle and knee, growing to 3 cm at the top of the thigh
# so the trouser meets the MetaHuman shorts' hem (the shorts are recoloured denim in Unreal)
jw = lambda co: 0.33 + 0.67 * min(max((co.z - (Z0 + 0.45 * (LEGTOP - Z0))) / (0.55 * (LEGTOP - Z0)), 0.0), 1.0)
j = shell("Hero_Jeans", pick(jeans), 0.016, 0.005, (0.05, 0.09, 0.18))
if SHORTS:
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    sw = SHORTS.matrix_world
    tree = BVHTree.FromPolygons([sw @ v.co for v in SHORTS.data.vertices], [p.vertices for p in SHORTS.data.polygons])
    jm = j.matrix_world; jmi = jm.inverted()
    me = j.data
    me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
    pos = [jm @ v.co for v in me.vertices]
    nrm = [(jm.to_3x3() @ v.normal).normalized() for v in me.vertices]
    push = [0.0] * len(pos)
    hem = {}
    for i, (p, n) in enumerate(zip(pos, nrm)):
        hit = tree.ray_cast(p - n * 0.01, n, 0.10)
        if hit[0] is not None:
            push[i] = max(0.0, (hit[0] - p).length + 0.004)
            side = "l" if p.x * L_SIGN > 0 else "r"
            hem.setdefault(side, []).append((p.z, push[i]))
    for side, lst in hem.items():
        zmin = min(z for z, _ in lst)
        near = [d for z, d in lst if z < zmin + 0.03] or [0.0]
        hp = sum(near) / len(near)
        for i, p in enumerate(pos):
            s_ = "l" if p.x * L_SIGN > 0 else "r"
            if s_ != side or push[i] > 0:
                continue
            u = min(max((p.z - (zmin - 0.20)) / 0.20, 0.0), 1.0)
            push[i] = hp * (u * u * (3 - 2 * u))
    for _ in range(4):   # smooth the push field over the mesh
        acc = list(push); cnt = [1] * len(push)
        for e in me.edges:
            a, b = e.vertices
            acc[a] += push[b]; cnt[a] += 1; acc[b] += push[a]; cnt[b] += 1
        push = [a / c for a, c in zip(acc, cnt)]
    for i, v in enumerate(me.vertices):
        v.co = jmi @ (pos[i] + nrm[i] * push[i])
    print("JEANS fitted to the shorts hem:", {k: len(v) for k, v in hem.items()})
    bpy.data.objects.remove(SHORTS)
s = real_shoes(SHOES) if SHOES else sneakers()

bpy.ops.object.select_all(action="DESELECT")
for o in (j, s):
    o.select_set(True)
bpy.context.view_layer.objects.active = j
bpy.ops.object.join()
j.name = "Hero_StreetOutfit"

# preview (body + outfit), front and back
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 900, 900
w = bpy.data.worlds.new("w"); w.color = (0.5, 0.5, 0.55); scn.world = w
c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(c); scn.camera = c
l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scn.collection.objects.link(l); l.rotation_euler = (0.8, 0.2, 0.6); l.data.energy = 4
cen = sum((body.matrix_world @ Vector(b) for b in body.bound_box), Vector()) / 8
D = (body.dimensions.z if body.dimensions.z > body.dimensions.y else body.dimensions.y) * 2.2
import os
for tag, yaw in (("front", 0), ("back", math.pi)):
    c.location = cen + Vector((math.sin(yaw) * 0, -math.cos(yaw) * D, 0)) if False else cen + Vector((0, -D if yaw == 0 else D, 0))
    d = cen - c.location
    c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = PREV.replace(".png", "_" + tag + ".png")
    bpy.ops.render.render(write_still=True)

# export just the outfit with the armature
bpy.ops.object.select_all(action="DESELECT")
j.select_set(True); arm.select_set(True)
bpy.data.objects.remove(body)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, add_leaf_bones=False, bake_anim=False,
                         apply_scale_options="FBX_SCALE_NONE", object_types={"ARMATURE", "MESH"})
print("DONE", OUT)
