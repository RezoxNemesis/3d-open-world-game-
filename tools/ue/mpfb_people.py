"""Blender CLI: build realistic city people with MPFB (MakeHuman for Blender) and export each as a glb with the
MPFB "game engine" rig (Unreal mannequin bone names), ready for forge_to_manny.py and Unreal.

blender -b -P mpfb_people.py -- <people.json> <out_dir> [name ...]
people.json: list of {"name", "gender", "age", "muscle", "weight", "height", "race": {asian, caucasian, african},
                      "skin", "hair", "eyebrows", "clothes": [...]}
Runs one person per Blender process when names are given (keeps memory low)."""
import bpy, json, os, sys

a = sys.argv[sys.argv.index("--") + 1:]
spec_file, out_dir, only = a[0], a[1], set(a[2:])
from bl_ext.blender_org.mpfb.services.humanservice import HumanService

people = json.load(open(spec_file))
from mathutils import Vector, Matrix
MANNY_DIRS = {}
_manny_fbx = os.path.expanduser("~/Games/LumenNYC/work/rider/manny.fbx")
if os.path.isfile(_manny_fbx) and os.environ.get("MPFB_APOSE") == "1":
    _before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=_manny_fbx)
    _new = [o for o in bpy.data.objects if o not in _before]
    _arm = next(o for o in _new if o.type == "ARMATURE")
    _mw = _arm.matrix_world
    # limbs and fingers only (pelvis/spine/neck keep MPFB's shape); each bone aims at the named child
    pairs = []
    for sd in ("l", "r"):
        pairs += [("clavicle", "upperarm"), ("upperarm", "lowerarm"), ("lowerarm", "hand"), ("hand", "middle_01"),
                  ("thigh", "calf"), ("calf", "foot"), ("foot", "ball")]
        pairs = [(p if p.endswith("_" + sd) else p, c) for p, c in pairs]
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            pairs += [(f + "_01", f + "_02"), (f + "_02", f + "_03")]
    seen = set()
    for sd in ("l", "r"):
        for p, c in [("clavicle", "upperarm"), ("upperarm", "lowerarm"), ("lowerarm", "hand"), ("hand", "middle_01"),
                     ("thigh", "calf"), ("calf", "foot"), ("foot", "ball")] + \
                    [(f + "_01", f + "_02") for f in ("thumb", "index", "middle", "ring", "pinky")] + \
                    [(f + "_02", f + "_03") for f in ("thumb", "index", "middle", "ring", "pinky")]:
            pb, cb = f"{p}_{sd}", f"{c}_{sd}"
            B, C = _arm.data.bones.get(pb), _arm.data.bones.get(cb)
            if B and C:
                v = (_mw @ C.head_local) - (_mw @ B.head_local)
                if v.length > 1e-5:
                    MANNY_DIRS[pb] = (cb, tuple(v.normalized()))
    for o in _new:
        bpy.data.objects.remove(o, do_unlink=True)
os.makedirs(out_dir, exist_ok=True)


def build(p):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    info = HumanService._create_default_human_info_dict()
    info["name"] = p["name"]
    info["phenotype"].update({k: p[k] for k in ("gender", "age", "muscle", "weight", "height", "proportions") if k in p})
    if "race" in p:
        info["phenotype"]["race"] = p["race"]
    info["rig"] = "game_engine"
    info["eyes"] = "low-poly/low-poly.mhclo"
    info["eyebrows"] = f'{p.get("eyebrows", "eyebrow001")}/{p.get("eyebrows", "eyebrow001")}.mhclo'
    info["eyelashes"] = "eyelashes01/eyelashes01.mhclo"
    info["teeth"] = "teeth_base/teeth_base.mhclo"
    if p.get("hair"):
        info["hair"] = f'{p["hair"]}/{p["hair"]}.mhclo'
    info["clothes"] = [f"{c}/{c}.mhclo" for c in p.get("clothes", [])]
    info["skin_mhmat"] = f'{p["skin"]}/{p["skin"]}.mhmat'
    info["skin_material_type"] = "GAMEENGINE"
    info["eyes_material_type"] = "GAMEENGINE"
    info["clothes_material_type"] = "GAMEENGINE"
    st = HumanService.get_default_deserialization_settings()
    st["subdiv_levels"] = 0
    st["scale"] = 0.1
    st["detailed_helpers"] = True   # keeps the joint cubes so the rig fits the body (False left every rig at the default size)
    st["feet_on_ground"] = False   # MPFB lifts only the body, not the rig; we lift both together below
    base = HumanService.deserialize_from_dict(info, st)
    # MPFB fits the rig before lifting the body onto the ground: refit the rig (and clothes) to the final body
    bpy.context.view_layer.objects.active = base
    try:
        HumanService.refit(base)
    except Exception as e:
        print("REFIT_FAILED", e)
    # bake shape keys so the export keeps the final body shape
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.data.shape_keys:
            bpy.context.view_layer.objects.active = o
            o.shape_key_add(name="baked", from_mix=True)
            keys = o.data.shape_keys.key_blocks
            for k in list(keys)[:-1]:
                o.shape_key_remove(k)
            o.shape_key_remove(o.data.shape_keys.key_blocks[0])
    # the rig was fitted to the default body: refit every bone to the baked body from MPFB's joint helper cubes
    try:
        import glob as _glob
        _rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        _bm = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
        _rf = _glob.glob(os.path.expanduser("~/.config/blender/*/extensions/blender_org/mpfb/data/rigs/standard/rig.game_engine.json"))[0]
        _spec = json.load(open(_rf))
        _gi = {g.name: g.index for g in _bm.vertex_groups}
        _acc = {}
        for v in _bm.data.vertices:
            for g in v.groups:
                _acc.setdefault(g.group, []).append(v.co)
        _mw = _bm.matrix_world
        _aw = _rig.matrix_world.inverted()

        def _pt(d):
            if d.get("cube_name") in _gi and _gi[d["cube_name"]] in _acc:
                vs = _acc[_gi[d["cube_name"]]]
                c = sum(vs, Vector()) / len(vs)
                return _aw @ (_mw @ c)
            if "vertex_index" in d:
                return _aw @ (_mw @ _bm.data.vertices[d["vertex_index"]].co)
            if "vertex_indices" in d:
                c = sum((_bm.data.vertices[i].co for i in d["vertex_indices"]), Vector()) / len(d["vertex_indices"])
                return _aw @ (_mw @ c)
            return None
        _before = (_rig.matrix_world @ _rig.data.bones["head"].head_local).z
        bpy.context.view_layer.objects.active = _rig
        bpy.ops.object.mode_set(mode="EDIT")
        n = 0
        for bn, d in _spec.items():
            eb = _rig.data.edit_bones.get(bn)
            if eb is None:
                continue
            h, t = _pt(d.get("head", {})), _pt(d.get("tail", {}))
            roll = eb.roll
            if h is not None and t is not None and (t - h).length > 1e-4:
                eb.head, eb.tail = h, t
                eb.roll = roll
                n += 1
        bpy.ops.object.mode_set(mode="OBJECT")
        print("REFIT2", n, round(_before, 3), round((_rig.matrix_world @ _rig.data.bones["head"].head_local).z, 3))
    except Exception as e:
        import traceback; traceback.print_exc()
        print("REFIT2_FAILED", e)
    # materials: solid skin/clothes/eyes/teeth; cut-out (alpha clip) hair, eyebrows, eyelashes
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.parent is None and o.name.startswith("Cube"):
            bpy.data.objects.remove(o, do_unlink=True)
    cut = ("hair", "eyebrow", "eyelash") + tuple([p.get("hair") or "zz"])
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        alpha_in = bsdf.inputs["Alpha"]
        links = list(alpha_in.links)
        if any(k in m.name.lower() for k in cut):
            for l in links:
                src = l.from_socket
                nt.links.remove(l)
                rnd = nt.nodes.new("ShaderNodeMath"); rnd.operation = "ROUND"
                nt.links.new(src, rnd.inputs[0]); nt.links.new(rnd.outputs[0], alpha_in)
            m.surface_render_method = "DITHERED"
        else:
            for l in links:
                nt.links.remove(l)
            alpha_in.default_value = 1.0
            m.surface_render_method = "DITHERED"
        bsdf.inputs["Roughness"].default_value = 0.55 if "body" in m.name else 0.75
    # bake every object transform so the skeleton and the skin agree in world space (MPFB leaves the rig offset)
    arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    print("RIG_BEFORE", tuple(arm0.location), tuple(arm0.scale), [(o.name, tuple(o.location)) for o in bpy.data.objects if o.type == "MESH"][:2])
    dg = bpy.context.evaluated_depsgraph_get()
    bodyo = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
    ev = bodyo.evaluated_get(dg)
    minz = min((bodyo.matrix_world @ v.co).z for v in ev.to_mesh().vertices)
    ev.to_mesh_clear()
    for o in bpy.data.objects:
        if o.parent is None:
            o.location.z -= minz
    print("LIFT", round(-minz, 3))
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = arm0
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    print("RIG_AFTER", [(b.name, tuple(round(v, 3) for v in b.head_local)) for b in arm0.data.bones if b.name in ("pelvis", "foot_l", "head")])
    # match the Unreal mannequin's rest pose (A-pose): point every bone the way the same-named Manny bone points,
    # bake that into the meshes and make it the new rest pose, so Unreal's retargeter sees matching poses
    if MANNY_DIRS:
        arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        bpy.context.view_layer.objects.active = arm0
        bpy.ops.object.mode_set(mode="POSE")
        mw = arm0.matrix_world
        for pb in arm0.pose.bones:
            d = MANNY_DIRS.get(pb.name)
            if not d:
                continue
            child, tgt = d
            ch = arm0.pose.bones.get(child)
            if ch is None:
                continue
            bpy.context.view_layer.update()
            cur = (mw @ ch.head) - (mw @ pb.head)
            if cur.length < 1e-5:
                continue
            q = cur.normalized().rotation_difference(Vector(tgt))
            M = pb.matrix.copy(); loc = M.to_translation()
            R = (mw.inverted().to_3x3() @ q.to_matrix() @ mw.to_3x3()).to_4x4()
            pb.matrix = Matrix.Translation(loc) @ R @ Matrix.Translation(-loc) @ M
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.update()
        for o in [o for o in bpy.data.objects if o.type == "MESH"]:
            md = next((m for m in o.modifiers if m.type == "ARMATURE"), None)
            if md:
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.modifier_apply(modifier=md.name)
                nm = o.modifiers.new("Armature", "ARMATURE"); nm.object = arm0
        bpy.context.view_layer.objects.active = arm0
        bpy.ops.object.mode_set(mode="POSE")
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.pose.armature_apply(selected=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    if p.get("garments"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import mpfb_garments
        arm_g = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        body_g = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
        made = mpfb_garments.garments(body_g, arm_g, p["garments"])
        print("GARMENTS", [o.name for o in made])
    # one skinned mesh per person (body, clothes, hair, eyes...) so Unreal gets a single skeletal mesh
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in meshes:
        for md in list(o.modifiers):
            if md.type != "ARMATURE":
                bpy.context.view_layer.objects.active = o
                try:
                    bpy.ops.object.modifier_apply(modifier=md.name)
                except Exception:
                    o.modifiers.remove(md)
        am = next((md for md in o.modifiers if md.type == "ARMATURE"), None)
        if am:
            am.object = arm
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    body = next((o for o in meshes if o.name.endswith(".body")), meshes[0])
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = p["name"]
    # final lift: soles on z=0, measured on the joined (export) mesh
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    minz2 = min((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    for o in bpy.data.objects:
        if o.parent is None:
            o.location.z -= minz2
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    print("LIFT2", round(-minz2, 3))
    # Unreal convention: Root bone on the ground between the feet (MPFB puts it at the hips)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    rb = arm.data.edit_bones.get("Root")
    if rb:
        rb.head = (0.0, 0.0, 0.0)
        rb.tail = (0.0, 0.0, 0.15)
        rb.roll = 0.0
    bpy.ops.object.mode_set(mode="OBJECT")
    out = os.path.join(out_dir, p["name"] + ".glb")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=False, export_skins=True, export_morph=False)
    print("MPFB_OK", out, len([o for o in bpy.data.objects if o.type == "MESH"]))


for p in people:
    if not only or p["name"] in only:
        build(p)
