extends SkeletonModifier3D
# Runs after the motion-capture clip every frame: turns the chest toward where the camera aims and puts both hands on the gun
# with a two-bone solve (shoulder -> elbow -> wrist) per arm, elbows bent down and out like a real two-handed stance.
var weight = 0.0              # 0 = pure animation, 1 = full aim pose
var aim_dir = Vector3.FORWARD # world
var grip = Vector3.ZERO       # world: where the right hand holds the gun
var support = Vector3.ZERO    # world: the left hand under it
var gun_fwd = Vector3.FORWARD
var B = {}
var web_w = 0.0              # right arm reaching up along the web line
var web_point = Vector3.ZERO

func _bone(n: String) -> int:
	if not B.has(n): B[n] = get_skeleton().find_bone(n)
	return B[n]

func _process_modification() -> void:
	var sk: Skeleton3D = get_skeleton()
	if sk == null: return
	var inv = sk.global_transform.affine_inverse()
	if web_w > 0.01:
		var si = _bone("upperarm01.R")
		if si >= 0:
			var shp: Vector3 = sk.get_bone_global_pose(si).origin
			var to = (inv * web_point - shp).normalized()
			var keep = weight; weight = web_w
			_two_bone(sk, "upperarm01.R", "lowerarm01.R", "wrist.R", shp + to * 0.62, Vector3.BACK + Vector3.RIGHT * -0.5, to)
			weight = keep
		# legs tucked under him like a swing, one more than the other
		for leg in [["upperleg01.L", "lowerleg01.L", 0.9, 1.5], ["upperleg01.R", "lowerleg01.R", 0.45, 0.8]]:
			var ui = _bone(leg[0]); var li = _bone(leg[1])
			if ui < 0 or li < 0: continue
			var gu: Transform3D = sk.get_bone_global_pose(ui)
			sk.set_bone_global_pose(ui, Transform3D(Basis(Vector3.RIGHT, -leg[2] * web_w) * gu.basis, gu.origin))
			var gl: Transform3D = sk.get_bone_global_pose(li)
			sk.set_bone_global_pose(li, Transform3D(Basis(Vector3.RIGHT, leg[3] * web_w) * gl.basis, gl.origin))
	if weight < 0.01: return
	var aim = (inv.basis * aim_dir).normalized()
	# chest: spread the pitch over three spine bones so the shoulders come up with the gun
	var pitch = asin(clamp(aim.y, -0.95, 0.95))
	var flat = Vector3(aim.x, 0, aim.z).normalized()
	var yaw_err = atan2(flat.x, flat.z)      # the model faces +Z in its own space
	for nm in ["spine03", "spine02", "spine01"]:
		var i = _bone(nm)
		if i < 0: continue
		var g: Transform3D = sk.get_bone_global_pose(i)
		var right = Vector3.UP.cross(flat).normalized()
		var q = Quaternion(Vector3.UP, yaw_err * 0.3 * weight) * Quaternion(right, -pitch * 0.28 * weight)
		sk.set_bone_global_pose(i, Transform3D(Basis(q) * g.basis, g.origin))
	var gp = inv * grip; var sp = inv * support
	var side = Vector3.UP.cross(flat).normalized()          # the character's left
	_two_bone(sk, "upperarm01.R", "lowerarm01.R", "wrist.R", gp, -side * 0.6 + Vector3.DOWN, inv.basis * gun_fwd)
	_two_bone(sk, "upperarm01.L", "lowerarm01.L", "wrist.L", sp, side * 0.6 + Vector3.DOWN, inv.basis * gun_fwd)

func _two_bone(sk: Skeleton3D, na: String, nb: String, nc: String, target: Vector3, pole_dir: Vector3, hand_fwd: Vector3) -> void:
	var a = _bone(na); var b = _bone(nb); var c = _bone(nc)
	if a < 0 or b < 0 or c < 0: return
	var A: Transform3D = sk.get_bone_global_pose(a); var Bt: Transform3D = sk.get_bone_global_pose(b); var C: Transform3D = sk.get_bone_global_pose(c)
	var anim_target = C.origin
	target = anim_target.lerp(target, weight)
	var la = A.origin.distance_to(Bt.origin); var lb = Bt.origin.distance_to(C.origin)
	var to_t = target - A.origin
	var d = clamp(to_t.length(), 0.05, (la + lb) * 0.999)
	var dir = to_t.normalized()
	var cos_a = clamp((la * la + d * d - lb * lb) / (2.0 * la * d), -1.0, 1.0)
	var pn = pole_dir - dir * pole_dir.dot(dir)
	if pn.length() < 0.001: pn = Vector3.DOWN
	pn = pn.normalized()
	var elbow = A.origin + dir * la * cos_a + pn * la * sqrt(1.0 - cos_a * cos_a)
	var v1 = (Bt.origin - A.origin).normalized(); var v2 = (elbow - A.origin).normalized()
	if v1.dot(v2) < 0.9999: sk.set_bone_global_pose(a, Transform3D(Basis(Quaternion(v1, v2)) * A.basis, A.origin))
	Bt = sk.get_bone_global_pose(b); C = sk.get_bone_global_pose(c)
	var u1 = (C.origin - Bt.origin).normalized(); var u2 = (target - Bt.origin).normalized()
	if u1.dot(u2) < 0.9999: sk.set_bone_global_pose(b, Transform3D(Basis(Quaternion(u1, u2)) * Bt.basis, Bt.origin))
	# the hand lines up with the gun: bone axis (+Y) along the barrel, tipped down a little toward the grip
	C = sk.get_bone_global_pose(c)
	var want = (hand_fwd.normalized() + Vector3.DOWN * 0.12).normalized()
	var cy = C.basis.y.normalized()
	if cy.dot(want) < 0.9999:
		var q = Quaternion(cy, want).slerp(Quaternion.IDENTITY, 1.0 - weight)
		sk.set_bone_global_pose(c, Transform3D(Basis(q) * C.basis, C.origin))
