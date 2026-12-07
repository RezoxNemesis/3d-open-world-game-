extends RigidBody3D
# A drivable speedboat (OREZ Forge model, game_data/props/speedboat.glb). It rides the same Gerstner waves the water
# shader draws: height from the swell under the hull, pitch and roll from bow/stern and port/starboard samples.
# Planing: the bow lifts as it speeds up and settles back; it carves into turns and slides a little.
# Same interface as the cars (driver, throttle, rpm, gear, linear_velocity...) so the player, camera, HUD and audio
# treat it like any other vehicle. Forward is +Z.

var info = {"min": [-1.3, -3.6, 0.0], "max": [1.3, 3.6, 1.6]}
var driver: Node = null
var cam_dist = 9.0
var brake = 0.0
var throttle = 0.0
var rpm = 900.0
var gear = 1
var wheels = []
var heading = 0.0
var v = 0.0                 # forward speed m/s
var side_v = 0.0            # sideways slip m/s
var yaw_rate = 0.0
var plane = 0.0             # 0 displacement .. 1 planing
var body: Node3D
var main
const MAX_V = 19.0          # ~37 knots
var wake: GPUParticles3D
var settle_dir = Vector3.ZERO   # moored: drift this way until the whole hull floats clear of the shore

func setup(m, glb_path: String, at: Vector3, yaw: float) -> void:
	main = m
	custom_integrator = true; gravity_scale = 0.0
	collision_layer = 4; collision_mask = 0
	heading = yaw
	global_position = at
	if FileAccess.file_exists(glb_path):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(glb_path, st) == OK:
			body = doc.generate_scene(st)
			body.rotation.y = PI          # Forge props face -Z: turn the bow to +Z
			add_child(body)
			var aabb = _aabb(body)
			if aabb.size.length() > 0.1:
				info = {"min": [-aabb.size.x * 0.5, -aabb.size.z * 0.5, 0.0], "max": [aabb.size.x * 0.5, aabb.size.z * 0.5, aabb.size.y]}
				body.position.y = -aabb.position.y - aabb.size.y * 0.42      # the hull sits well down in the water
	var bs = BoxShape3D.new(); bs.size = Vector3(float(info.max[0]) * 2.0, 1.0, float(info.max[1]) * 2.0)
	var cs = CollisionShape3D.new(); cs.shape = bs; cs.position.y = 0.4; add_child(cs)
	_make_wake()

func _aabb(n: Node) -> AABB:
	var out = AABB(); var first = true
	for c in n.find_children("*", "MeshInstance3D", true, false):
		var a: AABB = (global_transform.affine_inverse() * c.global_transform) * c.get_aabb()      # in the boat's own frame
		if first: out = a; first = false
		else: out = out.merge(a)
	return out

func speed_kmh() -> float: return absf(v) * 3.6
func forward_speed() -> float: return v

# the shader's waves, summed the same way (Gerstner: x/z move in circles, y rises and falls)
func _wave(p: Vector2, t: float) -> float:
	var amp = 1.0
	if main and main.city and main.city.water_mat:
		var a = main.city.water_mat.get_shader_parameter("wave_amp")
		if a != null: amp = float(a)
	var h = 0.0
	for w in [[Vector2(1.0, 0.3), 23.0, 0.16], [Vector2(0.6, 1.0), 11.0, 0.08], [Vector2(-0.7, 0.5), 6.5, 0.045], [Vector2(0.2, -1.0), 3.7, 0.022]]:
		var k = TAU / float(w[1]); var c = sqrt(9.8 / k); var d: Vector2 = w[0].normalized()
		h += float(w[2]) * amp * sin(k * (d.dot(p) - c * t))
	return h

func _land_ahead(p: Vector3) -> bool:
	var space = get_world_3d().direct_space_state
	var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 6.0, 0), p + Vector3(0, -1.5, 0)); q.collision_mask = 1
	var h = space.intersect_ray(q)
	return not h.is_empty() and h.position.y > -0.6

func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	var dt = state.step
	var thr = 0.0; var steer = 0.0
	if driver:
		thr = Input.get_action_strength("move_forward") - Input.get_action_strength("move_back") * 0.5
		steer = Input.get_action_strength("move_left") - Input.get_action_strength("move_right")
	throttle = maxf(thr, 0.0)
	# thrust against hull drag (water drag grows with the square of speed; planing halves it)
	var drag = (0.018 + 0.03 * (1.0 - plane)) * v * absf(v) + 0.25 * v
	v += (thr * (6.5 if thr > 0.0 else 4.0) - drag) * dt
	if driver == null: v = move_toward(v, 0.0, 2.0 * dt)
	v = clampf(v, -5.0, MAX_V)
	plane = move_toward(plane, clampf((absf(v) - 6.0) / 7.0, 0.0, 1.0), dt * 0.6)
	# rudder/outboard: turns only with water flowing past, tighter at mid speed
	var authority = clampf(absf(v) / 5.0, 0.0, 1.0) * (1.0 - 0.35 * clampf((absf(v) - 12.0) / 7.0, 0.0, 1.0))
	yaw_rate = lerpf(yaw_rate, steer * 0.75 * authority * signf(v + 0.01), 1.0 - exp(-3.0 * dt))
	heading += yaw_rate * dt
	# the stern slides out in a hard turn and the water takes the slide away again
	side_v += (-yaw_rate * v * 0.18 - side_v * 1.6) * dt
	var fwd = Vector3(sin(heading), 0.0, cos(heading)); var right = Vector3(cos(heading), 0.0, -sin(heading))
	var pos = state.transform.origin
	if driver == null and settle_dir != Vector3.ZERO and absf(v) < 0.5:
		var hw_ = float(info.max[0]) + 0.6
		if _land_ahead(pos) or _land_ahead(pos - settle_dir * hw_) or _land_ahead(pos + fwd * float(info.max[1])) or _land_ahead(pos - fwd * float(info.max[1])):
			pos += settle_dir * minf(40.0 * dt, 2.0)
	var step = fwd * v * dt + right * side_v * dt
	if _land_ahead(pos + fwd * (float(info.max[1]) + 0.5) * signf(v + 0.01) + step):
		v = -v * 0.25; side_v = 0.0; step = Vector3.ZERO
		var au = get_tree().get_first_node_in_group("audio")
		if au and au.has_method("play_at"): au.play_at("crash", pos, -8.0)
	pos += step
	# ride the swell: height and attitude from four points on the hull
	var t = Time.get_ticks_msec() / 1000.0
	var L = float(info.max[1]) * 0.8; var Wd = float(info.max[0]) * 0.8
	var p2 = Vector2(pos.x, pos.z)
	var hb = _wave(p2 + Vector2(fwd.x, fwd.z) * L, t); var hs = _wave(p2 - Vector2(fwd.x, fwd.z) * L, t)
	var hp = _wave(p2 - Vector2(right.x, right.z) * Wd, t); var hsb = _wave(p2 + Vector2(right.x, right.z) * Wd, t)
	var hgt = (hb + hs + hp + hsb) * 0.25 + plane * 0.18
	pos.y = lerpf(pos.y, hgt, 1.0 - exp(-6.0 * dt))
	var pitch = atan2(hb - hs, 2.0 * L) * 0.8 - plane * deg_to_rad(5.0) * clampf(thr, 0.0, 1.0) - deg_to_rad(2.0) * plane
	var roll = atan2(hsb - hp, 2.0 * Wd) * 0.7 + yaw_rate * clampf(v / 10.0, 0.0, 1.0) * 0.35
	var b = Basis(Vector3.UP, heading) * Basis(Vector3.RIGHT, pitch) * Basis(Vector3.BACK, roll)
	state.transform = Transform3D(b, pos)
	state.linear_velocity = fwd * v + right * side_v
	state.angular_velocity = Vector3.ZERO
	rpm = 900.0 + absf(thr) * 2500.0 + absf(v) / MAX_V * 2800.0
	gear = 1 if v >= 0.0 else -1
	if wake:
		wake.emitting = absf(v) > 2.5
		wake.amount_ratio = clampf(absf(v) / MAX_V, 0.2, 1.0)

# white water thrown off the stern and the bow
func _make_wake() -> void:
	wake = GPUParticles3D.new(); wake.amount = 160; wake.lifetime = 1.6
	var pm = ParticleProcessMaterial.new()
	pm.direction = Vector3(0, 0.6, -1); pm.spread = 25.0; pm.initial_velocity_min = 2.0; pm.initial_velocity_max = 5.0
	pm.gravity = Vector3(0, -6.0, 0); pm.scale_min = 0.4; pm.scale_max = 1.2
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; pm.emission_box_extents = Vector3(0.9, 0.1, 0.3)
	var grad = Gradient.new(); grad.set_color(0, Color(1, 1, 1, 0.75)); grad.set_color(1, Color(1, 1, 1, 0.0))
	var gt = GradientTexture1D.new(); gt.gradient = grad; pm.color_ramp = gt
	wake.process_material = pm
	var qm = QuadMesh.new(); qm.size = Vector2(0.5, 0.5)
	var soft = GradientTexture2D.new(); soft.fill = GradientTexture2D.FILL_RADIAL; soft.fill_from = Vector2(0.5, 0.5); soft.fill_to = Vector2(1.0, 0.5)
	var sg = Gradient.new(); sg.set_color(0, Color(1, 1, 1, 1)); sg.set_color(1, Color(1, 1, 1, 0)); soft.gradient = sg; soft.width = 64; soft.height = 64
	var mat = StandardMaterial3D.new(); mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES; mat.vertex_color_use_as_albedo = true; mat.albedo_color = Color(0.95, 0.97, 1.0); mat.albedo_texture = soft      # round, soft-edged spray, not squares
	qm.material = mat; wake.draw_pass_1 = qm
	wake.position = Vector3(0, 0.1, float(info.min[1])); wake.emitting = false
	add_child(wake)
