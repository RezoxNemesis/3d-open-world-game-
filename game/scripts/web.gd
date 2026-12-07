extends Node3D
# Vikas's web shooter (built in his lab). Hold E: a line shoots up and ahead to the nearest wall or roof edge it can reach and
# he swings on it like a pendulum - gravity does the work, W/A/S/D pumps and steers, letting go flings him with all the speed
# he built up. Space while swinging lets go with an extra hop. Works only where there is something tall to hang from.
var player
var cam_rig
var active = false
var anchor = Vector3.ZERO
var rope_len = 0.0
var vel = Vector3.ZERO
var airborne = false             # after letting go, until he lands
var line: MeshInstance3D
var shoot_t = 0.0                # the line flying out before it catches
var cool = 0.0
var safe_len = 1e9         # longest line whose lowest point still clears the street
const RANGE = 95.0
const GRAV = 22.0

func setup(p, rig) -> void:
	player = p; cam_rig = rig
	line = MeshInstance3D.new(); var cm = CylinderMesh.new(); cm.top_radius = 0.006; cm.bottom_radius = 0.006; cm.height = 1.0; cm.radial_segments = 5
	var m = StandardMaterial3D.new(); m.albedo_color = Color(0.92, 0.93, 0.95); m.roughness = 0.4; m.emission_enabled = true; m.emission = Color(0.4, 0.42, 0.45)
	cm.material = m; line.mesh = cm; line.top_level = true; line.visible = false; line.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(line)

func _find_anchor() -> Variant:
	var cam: Camera3D = get_viewport().get_camera_3d()
	var fwd = -cam.global_transform.basis.z; fwd.y = 0; fwd = fwd.normalized()
	var right = fwd.cross(Vector3.UP)
	var o = player.global_position + Vector3(0, 1.6, 0)
	var best = null; var best_score = -1e9
	var space = get_world_3d().direct_space_state
	for el in [55.0, 45.0, 65.0, 35.0, 75.0]:
		for az in [0.0, -20.0, 20.0, -40.0, 40.0]:
			var d = (fwd.rotated(Vector3.UP, deg_to_rad(az)) * cos(deg_to_rad(el)) + Vector3.UP * sin(deg_to_rad(el))).normalized()
			var q = PhysicsRayQueryParameters3D.create(o, o + d * RANGE); q.collision_mask = 1; q.exclude = [player.get_rid()]
			var h = space.intersect_ray(q)
			if h.is_empty(): continue
			var p: Vector3 = h.position
			var rise = p.y - o.y
			if rise < 6.0: continue
			# prefer high, ahead, not too far
			var score = rise * 0.6 + (p - o).dot(fwd) * 0.5 - abs(az) * 0.05 - (p - o).length() * 0.15
			if score > best_score: best_score = score; best = p
	return best

func _physics_process(dt: float) -> void:
	if player == null or player.in_vehicle or player.frozen: return
	cool -= dt
	if Input.is_action_just_pressed("web") and not active and cool <= 0.0:
		var a = _find_anchor()
		if a != null:
			anchor = a; active = true; shoot_t = 0.12; cool = 0.25
			rope_len = (player.global_position + Vector3(0, 1.5, 0)).distance_to(anchor) * 0.97
			safe_len = max(6.0, anchor.y - player.global_position.y - 3.2)
			vel = player.velocity
			if player.is_on_floor(): vel.y = max(vel.y, 6.5)        # a little hop off the ground to start the arc
			var au = get_tree().get_first_node_in_group("audio")
			if au: au.play_at("web", player.global_position, -4.0)
	if active and (not Input.is_action_pressed("web") or Input.is_action_just_pressed("jump")):
		_release(Input.is_action_just_pressed("jump"))
	if active: _swing(dt)
	elif airborne: _fly(dt)
	_draw_line(dt)

func _swing(dt: float) -> void:
	var hand = player.global_position + Vector3(0, 1.5, 0)
	var r = hand - anchor; var dist = r.length(); var rn = r / max(dist, 0.001)
	# input: pump along the direction of travel, steer sideways (relative to the camera)
	var input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var cyaw: float = cam_rig.yaw
	var want = Vector3(input.x, 0, input.y).rotated(Vector3.UP, cyaw)
	vel += Vector3.DOWN * GRAV * dt
	vel += want * 11.0 * dt
	# reel in slowly so the arc rises, cap swing speed
	# reel in: fast while the arc would scrape the street, then slowly so the swing rises
	rope_len = max(6.0, rope_len - dt * (16.0 if rope_len > safe_len else 1.2))
	var nxt = hand + vel * dt
	var off = nxt - anchor
	if off.length() > rope_len:
		# taut line: take away the outward part of the velocity and put him back on the sphere
		var on = off.normalized()
		var radial = vel.dot(on)
		if radial > 0.0: vel -= on * radial
	vel = vel.limit_length(42.0)
	player.velocity = vel
	player.move_and_slide()
	# keep exactly on the rope (move_and_slide may push him off it a little)
	var h2 = player.global_position + Vector3(0, 1.5, 0)
	if (h2 - anchor).length() > rope_len:
		player.global_position = anchor + (h2 - anchor).normalized() * rope_len - Vector3(0, 1.5, 0)
	if player.is_on_floor() and vel.y < 0.0: _release(false)
	_face(dt)

func _release(hop: bool) -> void:
	active = false; airborne = true
	vel = player.velocity
	if hop: vel.y += 7.0
	vel += vel.normalized() * 2.0          # the flick of letting go

func _fly(dt: float) -> void:
	var input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var want = Vector3(input.x, 0, input.y).rotated(Vector3.UP, cam_rig.yaw)
	vel += Vector3.DOWN * GRAV * dt + want * 4.0 * dt
	vel.x *= 1.0 - dt * 0.08; vel.z *= 1.0 - dt * 0.08
	player.velocity = vel; player.move_and_slide(); vel = player.velocity
	_face(dt)
	if player.is_on_floor():
		airborne = false
		player.speed = Vector2(vel.x, vel.z).length() * 0.6

func _face(dt: float) -> void:
	var h = Vector2(vel.x, vel.z)
	if h.length() > 0.5:
		player.want_yaw = atan2(h.x, h.y)
		player.yaw = lerp_angle(player.yaw, player.want_yaw, 1.0 - exp(-6.0 * dt))
		if player.model: player.model.rotation.y = player.yaw

func _draw_line(dt: float) -> void:
	if not active: line.visible = false; return
	var hand = player.global_position + Vector3(0, 1.75, 0) + Vector3(sin(player.yaw), 0, cos(player.yaw)) * 0.2
	shoot_t = max(0.0, shoot_t - dt)
	var tip = anchor.lerp(hand, shoot_t / 0.12)
	var L = hand.distance_to(tip)
	if L < 0.05: line.visible = false; return
	line.visible = true
	var up = (tip - hand) / L
	var x = up.cross(Vector3.FORWARD if abs(up.z) < 0.9 else Vector3.RIGHT).normalized(); var z = x.cross(up)
	line.global_transform = Transform3D(Basis(x, up * L, z), (hand + tip) * 0.5)

func busy() -> bool: return active or airborne
