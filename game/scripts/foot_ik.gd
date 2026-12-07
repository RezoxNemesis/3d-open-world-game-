extends SkeletonModifier3D
# Feet on the real ground: after the clip, a ray under each foot finds the surface (kerb, step, slope); the hips drop to the
# lower foot and each leg bends (two-bone solve, knee forward) so the sole sits on what is actually there, not in it or above it.
var body: CharacterBody3D
var weight = 1.0
var pelvis_off = 0.0
var foot_off = [0.0, 0.0]
var B = {}
const LEGS = [["upperleg01.L", "lowerleg01.L", "foot.L"], ["upperleg01.R", "lowerleg01.R", "foot.R"]]

func _bone(n: String) -> int:
	if not B.has(n): B[n] = get_skeleton().find_bone(n)
	return B[n]

func _process_modification() -> void:
	var sk: Skeleton3D = get_skeleton()
	if sk == null or body == null: return
	var dt = get_process_delta_time()
	var on = body.is_on_floor() and body.get("in_vehicle") == null and not (body.get("web") and body.web.busy())
	weight = move_toward(weight, 1.0 if on else 0.0, dt * 6.0)
	if weight < 0.01: return
	var xf = sk.global_transform; var inv = xf.affine_inverse()
	var space = sk.get_world_3d().direct_space_state
	var want = [0.0, 0.0]
	for i in 2:
		var fi = _bone(LEGS[i][2])
		if fi < 0: return
		var fw: Vector3 = xf * sk.get_bone_global_pose(fi).origin
		var lift = fw.y - body.global_position.y          # how high the clip holds this foot above the capsule's floor
		var q = PhysicsRayQueryParameters3D.create(Vector3(fw.x, body.global_position.y + 0.6, fw.z), Vector3(fw.x, body.global_position.y - 0.6, fw.z))
		q.collision_mask = 1; q.exclude = [body.get_rid()]
		var h = space.intersect_ray(q)
		if h.is_empty() or h.normal.y < 0.6: continue
		want[i] = clamp(h.position.y - body.global_position.y, -0.45, 0.45)
		want[i] = want[i] if lift < 0.25 else want[i] * 0.4   # a foot in the air (mid-stride) follows less
	var k = 1.0 - exp(-14.0 * dt)
	for i in 2: foot_off[i] = lerp(foot_off[i], want[i], k)
	pelvis_off = lerp(pelvis_off, min(0.0, min(foot_off[0], foot_off[1])), k)
	# hips down
	var root = _bone("root")
	if root >= 0:
		var r: Transform3D = sk.get_bone_global_pose(root)
		r.origin += inv.basis * Vector3(0, pelvis_off * weight, 0)
		sk.set_bone_global_pose(root, r)
	# legs: each foot to its own ground height
	var fwd = inv.basis * Vector3(sin(body.yaw), 0, cos(body.yaw))
	for i in 2:
		var a = _bone(LEGS[i][0]); var b = _bone(LEGS[i][1]); var c = _bone(LEGS[i][2])
		if a < 0 or b < 0 or c < 0: continue
		var C: Transform3D = sk.get_bone_global_pose(c)
		var target = C.origin + inv.basis * Vector3(0, (foot_off[i] - pelvis_off) * weight, 0)
		_two_bone(sk, a, b, c, target, fwd)

func _two_bone(sk: Skeleton3D, a: int, b: int, c: int, target: Vector3, pole_dir: Vector3) -> void:
	var A: Transform3D = sk.get_bone_global_pose(a); var Bt: Transform3D = sk.get_bone_global_pose(b); var C: Transform3D = sk.get_bone_global_pose(c)
	var la = A.origin.distance_to(Bt.origin); var lb = Bt.origin.distance_to(C.origin)
	var to_t = target - A.origin
	var d = clamp(to_t.length(), 0.05, (la + lb) * 0.999)
	var dir = to_t.normalized()
	var cos_a = clamp((la * la + d * d - lb * lb) / (2.0 * la * d), -1.0, 1.0)
	var pn = pole_dir - dir * pole_dir.dot(dir)
	if pn.length() < 0.001: return
	pn = pn.normalized()
	var knee = A.origin + dir * la * cos_a + pn * la * sqrt(1.0 - cos_a * cos_a)
	var keep_c = C.basis
	var v1 = (Bt.origin - A.origin).normalized(); var v2 = (knee - A.origin).normalized()
	if v1.dot(v2) < 0.99999: sk.set_bone_global_pose(a, Transform3D(Basis(Quaternion(v1, v2)) * A.basis, A.origin))
	Bt = sk.get_bone_global_pose(b); C = sk.get_bone_global_pose(c)
	var u1 = (C.origin - Bt.origin).normalized(); var u2 = (target - Bt.origin).normalized()
	if u1.dot(u2) < 0.99999: sk.set_bone_global_pose(b, Transform3D(Basis(Quaternion(u1, u2)) * Bt.basis, Bt.origin))
	# the foot keeps the clip's orientation (flat on flat ground)
	C = sk.get_bone_global_pose(c)
	sk.set_bone_global_pose(c, Transform3D(keep_c, C.origin))
