extends Node3D
# Third-person camera: mouse/stick orbit around the hero's shoulders, pulled in by walls (SpringArm3D), slight lag.
var target: Node3D
var yaw = PI
var pitch = -0.18
var arm: SpringArm3D
var camera: Camera3D
var dist = 3.6
var sens = 0.0025
var aim_k = 0.0
var kick_p = 0.0
func kick(up: float, side: float) -> void:
	pitch = clamp(pitch + up * 0.6, -1.2, 0.9); kick_p += up * 0.4; yaw += side
func setup(t: Node3D) -> void:
	target = t
	arm = SpringArm3D.new(); arm.spring_length = dist; arm.margin = 0.25; arm.collision_mask = 1
	var sh = SphereShape3D.new(); sh.radius = 0.2; arm.shape = sh
	add_child(arm)
	camera = Camera3D.new(); camera.fov = 62.0; camera.near = 0.08; camera.far = 12000.0; arm.add_child(camera); camera.current = true
	arm.add_excluded_object(t.get_rid())
	global_position = t.global_position + Vector3(0, 1.6, 0)
func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= e.relative.x * sens; pitch = clamp(pitch - e.relative.y * sens, -1.2, 0.9)
	if e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP: dist = max(1.6, dist - 0.4)
		if e.button_index == MOUSE_BUTTON_WHEEL_DOWN: dist = min(14.0, dist + 0.4)
func _physics_process(dt: float) -> void:
	if target == null: return
	var v = target.get("in_vehicle")
	var focus: Vector3 = target.global_position + Vector3(0, 1.55, 0)
	var want_dist = dist
	var w = target.get("weapon")
	aim_k = move_toward(aim_k, 1.0 if (w and w.aiming) else 0.0, dt * 5.0)
	want_dist = lerp(dist, 1.55, aim_k)
	camera.fov = lerp(62.0, 48.0, aim_k)
	kick_p = move_toward(kick_p, 0.0, dt * 0.35)
	if v: focus = v.global_position + Vector3(0, 1.4, 0); want_dist = max(dist, v.get("cam_dist") if v.get("cam_dist") else 6.5)
	var rs = Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
	if rs.length() > 0.15: yaw -= rs.x * dt * 2.6; pitch = clamp(pitch - rs.y * dt * 1.8, -1.2, 0.9)
	global_position = global_position.lerp(focus, 1.0 - exp(-18.0 * dt))
	rotation = Vector3(pitch + kick_p, yaw, 0)
	arm.spring_length = lerp(arm.spring_length, want_dist, 1.0 - exp(-6.0 * dt))
	arm.position = Vector3(0.0 if v else lerp(0.35, 0.62, aim_k), lerp(0.0, 0.08, aim_k), 0)
