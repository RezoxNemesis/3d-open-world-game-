"""Taxi car rig: interior (interior_build.py) + rolling chassis (chassis_build.py) welded onto ONE skeleton,
so every movement in Unreal is a bone rotation/translation and no part can drift out of place.

Run in Blender (GUI or -b):  import car_rig; car_rig.build_rig()  -> collection TaxiRig:
  armature  TaxiSkeleton  +  one skinned mesh  TaxiCar  (every vertex 100 % on one bone, except the parts that
  must stretch with the suspension: springs, dampers, arms, tie rods, drive shafts - blended body <-> wheel).

Bones (car space: +X forward, +Y left, +Z up, cabin floor z = 0; the root sits on the ground):
  root                      ground centre
  body                      everything fixed to the shell
  susp_FL/FR/RL/RR          at the wheel centre      - TRANSLATE local Y (= car Z) for bump / droop
  steer_FL/FR               kingpin at the hub       - ROTATE about local Y (= car Z) to steer
  wheel_FL/FR/RL/RR         axle                     - ROTATE about local Y (= car Y, the axle) to roll
  steering_wheel            hub, along the column    - ROTATE about local Y (the column)
  seat_driver / seat_pass   on the rails             - TRANSLATE local Y (= car X) to slide
  seat_driver_back / _pass_back  recline hinge       - ROTATE about local Y (= car Y) to recline
  gear_lever                lever pivot              - ROTATE about local X/Z
  pedal_brake / pedal_accel pedal hinge              - ROTATE about local X (= car Y)
  door_front_l/r, door_rear_l/r  hinge line          - ROTATE about local Y (= car Z) to open
Every bone's head = its pivot and its local Y axis = the axis named above (written to rig_pivots.json too)."""
import bpy, bmesh, math, json, os, re
from mathutils import Vector, Matrix
import interior_build as ib
import chassis_build as cb

RIG = "TaxiRig"
CW = cb.WX, cb.WY


def _coll(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


# ------------------------------------------------------------------ bones
def bone_table():
    WX, WY, WZ = cb.WX, cb.WY, cb.WZ
    B = {}   # name: (head, tail, parent)
    B["root"] = (Vector((0, 0, cb.GROUND)), Vector((0, 0.3, cb.GROUND)), None)
    B["body"] = (Vector((0, 0, 0)), Vector((0, 0.3, 0)), "root")   # along +Y like root: identity frame in UE (Chaos uses it)
    for tag, x, y in (("FL", WX, WY), ("FR", WX, -WY), ("RL", -WX, WY), ("RR", -WX, -WY)):
        c = Vector((x, y, WZ)); side = 1 if y > 0 else -1
        B["susp_" + tag] = (c, c + Vector((0, 0, 0.15)), "body")
        par = "susp_" + tag
        if tag[0] == "F":
            B["steer_" + tag] = (c, c + Vector((0, 0, 0.12)), par); par = "steer_" + tag
        B["wheel_" + tag] = (c, c + Vector((0, side * 0.15, 0)), par)
    sc = Vector((ib.SX(370), ib.SEAT_Y, ib.SZ(128))); n = Vector((-0.914, 0, 0.405)).normalized()
    B["steering_wheel"] = (sc, sc + n * 0.12, "body")
    for nm, y in (("seat_driver", ib.SEAT_Y), ("seat_pass", -ib.SEAT_Y)):
        h = Vector((ib.SX(480), y, 0.02))
        B[nm] = (h, h + Vector((0.12, 0, 0)), "body")
        hb = ib.F_BACK_BASE + Vector((0, y, 0))
        B[nm + "_back"] = (hb, hb + Vector((0, 0.12, 0)), nm)
    g = Vector((0.565, -0.012, 0.31)); B["gear_lever"] = (g, g + Vector((0, 0, 0.1)), "body")
    pb = Vector((1.00, 0.33, 0.37)); B["pedal_brake"] = (pb, pb + Vector((0, -0.08, 0)), "body")
    pa = Vector((1.03, 0.47, 0.33)); B["pedal_accel"] = (pa, pa + Vector((0, -0.08, 0)), "body")
    B["hood"] = (Vector((1.45, 0, 0.60)), Vector((1.45, 0.12, 0.60)), "body")        # hinge at the cowl, opens about car Y
    B["trunk"] = (Vector((-2.07, 0, 0.772)), Vector((-2.07, 0.12, 0.772)), "body")   # hinge at the rear glass
    for nm, x, s in (("door_front_l", 0.98, 1), ("door_front_r", 0.98, -1), ("door_rear_l", 0.01, 1), ("door_rear_r", 0.01, -1)):
        h = Vector((x, s * 0.80, 0.06)); B[nm] = (h, h + Vector((0, 0, 0.6)), "body")
    return B


def side_tag(s, front):
    return ("F" if front else "R") + ("L" if s > 0 else "R")


def assign(name):
    """object name -> bone, or ('blend', bone_a, bone_b, pa, pb) for parts that stretch between two bones."""
    m = re.match(r"(tyre|rim_barrel|spoke|spokeface|rim_centre|rim_cap|lugnut|disc|disc_hat)_(FL|FR|RL|RR)", name)
    if m:
        return "wheel_" + m.group(2)
    m = re.match(r"caliper_(FL|FR|RL|RR)", name)
    if m:
        t = m.group(1); return ("steer_" if t[0] == "F" else "susp_") + t
    m = re.match(r"(knuckle|hub|balljoint)_(f|r)_(-?1)", name)
    if m:
        t = side_tag(int(m.group(3)), m.group(2) == "f")
        return ("steer_" if m.group(2) == "f" else "susp_") + t
    m = re.match(r"(damper|damper_rod|spring|spring_seat_lo|spring_seat_hi|bump_stop|arm_a|arm_b|trailing_arm|driveshaft|cv_boot|tie_rod)_(f_|r_)?(-?1)", name)
    if m:
        kind = m.group(1); s = int(m.group(3))
        front = (m.group(2) == "f_") if m.group(2) else kind in ("driveshaft", "cv_boot", "tie_rod")
        if kind == "trailing_arm":
            front = False
        t = side_tag(s, front)
        lower = ("steer_" if (front and kind == "tie_rod") else "susp_") + t
        return ("blend", lower, "body")
    if name.startswith("spring_seat_lo") or name.startswith("spring_seat_hi"):
        return "body"
    if re.match(r"(steering_wheel|wheel_trim|wheel_btn|wheel_logo)", name):
        return "steering_wheel"
    for seat in ("seat_driver", "seat_pass"):
        if name.startswith(seat + "_"):
            rest = name[len(seat) + 1:]
            if rest.startswith(("back", "headrest", "hrpost", "hrguide")):
                return seat + "_back"
            if rest.startswith("rail"):
                return "body"
            return seat
    if name.startswith(("gear_stem", "gear_knob", "gear_button")):
        return "gear_lever"
    if name.startswith("pedal_brake"):
        return "pedal_brake"
    if name.startswith("pedal_accel"):
        return "pedal_accel"
    m = re.match(r"door_[a-z_]+?_(front|rear)_(l|r)(_\d+)?$", name)
    if m:
        return "door_%s_%s" % (m.group(1), m.group(2))
    return "body"


# ------------------------------------------------------------------ build
def build_rig(save=None, fbx=None, body=None, name="TaxiCar"):
    """body=None -> platform only (taxi interior); body="gt" -> Lumen GT shell on the same skeleton, no taxi meter."""
    for cn in (ib.COL, cb.COL):
        lc = bpy.context.view_layer.layer_collection.children.get(cn)
        if lc:
            lc.exclude = False
    ib.build(); cb.build()
    if body == "gt":
        import sport_body as sb
        lc = bpy.context.view_layer.layer_collection.children.get(sb.COL)
        if lc:
            lc.exclude = False
        sb.build()
    rig = _coll(RIG)
    for o in list(rig.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.armatures if a.users == 0]:
        bpy.data.armatures.remove(a)
    B = bone_table()
    # armature
    arm = bpy.data.armatures.new("TaxiSkeleton"); ao = bpy.data.objects.new("TaxiSkeleton", arm); rig.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ao.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for nm, (h, t, par) in B.items():
        eb = arm.edit_bones.new(nm); eb.head = h; eb.tail = t; eb.roll = 0
        eb.use_deform = nm != "root"
    for nm, (h, t, par) in B.items():
        if par:
            arm.edit_bones[nm].parent = arm.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    # bake every source part (modifiers applied, world space) into one skinned mesh
    dg = bpy.context.evaluated_depsgraph_get()
    bm_all = bmesh.new()
    deform = bm_all.verts.layers.deform.verify()
    groups = [n for n in B if n != "root"]
    gi = {n: i for i, n in enumerate(groups)}
    mat_index = {}; mats = []
    srcs = list(bpy.data.collections[ib.COL].objects) + list(bpy.data.collections[cb.COL].objects)
    if body == "gt":
        srcs = [o for o in srcs if not o.name.startswith("meter_")] + list(bpy.data.collections["GTBody"].objects)
    stats = {}
    for o in srcs:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev)
        me.transform(o.matrix_world)
        tmp = bmesh.new(); tmp.from_mesh(me)
        remap = []
        for m in me.materials:
            if m is None:
                m = me.materials[0] if me.materials[0] is not None else bpy.data.materials["DashPlastic"]
            if m.name not in mat_index:
                mat_index[m.name] = len(mats); mats.append(m)
            remap.append(mat_index[m.name])
        rule = o.get("bone") or assign(o.name)
        vmap = {}
        if isinstance(rule, tuple):
            # stretch part: weight runs from the wheel-side bone (low end) to the body (high end / inner end)
            lo_b, hi_b = rule[1], rule[2]
            pc = B[lo_b][0]
            dists = [(v.co - pc).length for v in tmp.verts]
            dmin, dmax = min(dists), max(dists)
            if dmax - dmin < 0.10:      # small piece (boot, seat, stop): rigid on the nearer end
                rule = lo_b if sum(dists) / len(dists) < 0.25 else hi_b
        for v in tmp.verts:
            nv = bm_all.verts.new(v.co); vmap[v] = nv
            if isinstance(rule, tuple):
                t = 0.0 if dmax - dmin < 1e-6 else ((v.co - pc).length - dmin) / (dmax - dmin)
                t = max(0.0, min(1.0, t))
                nv[deform][gi[lo_b]] = 1 - t; nv[deform][gi[hi_b]] = t
            else:
                nv[deform][gi[rule]] = 1.0
        for f in tmp.faces:
            try:
                nf = bm_all.faces.new([vmap[v] for v in f.verts])
                nf.material_index = remap[f.material_index] if remap else 0
                nf.smooth = f.smooth
            except ValueError:
                pass
        tmp.free(); bpy.data.meshes.remove(me)
        key = rule if isinstance(rule, str) else "blend:" + rule[1]
        stats[key] = stats.get(key, 0) + 1
    me = bpy.data.meshes.new(name); bm_all.to_mesh(me); bm_all.free()
    for m in mats:
        me.materials.append(m)
    co = bpy.data.objects.new(name, me); rig.objects.link(co)
    for n in groups:
        co.vertex_groups.new(name=n)
    co.parent = ao
    md = co.modifiers.new("Armature", "ARMATURE"); md.object = ao
    # source collections are kept (hidden) for editing; the rig is what gets exported
    for cn in (ib.COL, cb.COL, "GTBody"):
        lc = bpy.context.view_layer.layer_collection.children.get(cn)
        if lc:
            lc.exclude = True
    pivots = {n: {"head": list(h), "axis_local_y": list((t - h).normalized()), "parent": p} for n, (h, t, p) in B.items()}
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=save, copy=True)
        with open(os.path.join(os.path.dirname(save), "rig_pivots.json"), "w") as f:
            json.dump(pivots, f, indent=1)
    if fbx:
        export_fbx(fbx)
    return {"verts": len(me.vertices), "faces": len(me.polygons), "bones": len(B), "parts": stats}


def export_fbx(path):
    rig = bpy.data.collections[RIG]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in rig.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["TaxiSkeleton"]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=False, use_armature_deform_only=False,
                             mesh_smooth_type="FACE", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             primary_bone_axis="Y", secondary_bone_axis="X")


def pose(values):
    """test helper: values {bone: ('rot', axis, deg) | ('loc', (x,y,z))}"""
    ao = bpy.data.objects["TaxiSkeleton"]
    for pb in ao.pose.bones:
        pb.rotation_mode = "XYZ"; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)
    for n, v in values.items():
        pb = ao.pose.bones[n]
        if v[0] == "rot":
            e = [0, 0, 0]; e["XYZ".index(v[1])] = math.radians(v[2]); pb.rotation_euler = e
        else:
            pb.location = v[1]
    bpy.context.view_layer.update()
