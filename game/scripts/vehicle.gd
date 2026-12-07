extends VehicleBody3D
# A drivable car: the film car's body, interior and wheels (Blender), on Godot's raycast suspension so each tyre sits on the
# road surface it is over. Engine with gears and a torque curve, steering that tightens at speed, brakes, handbrake drift,
# downforce and anti-roll so it holds the road.

var info = {}
var wheels = []
var steer_mesh: Node3D
var driver: Node = null
var cam_dist = 6.8
var gear = 1
var rpm = 900.0
const GEARS := [0.0, 3.4, 2.15, 1.5, 1.12, 0.88, 0.72]   # 1..6
const FINAL := 3.7
const REDLINE := 6800.0
var throttle = 0.0
var brake_in = 0.0
var steer_in = 0.0
var engine_audio: AudioStreamPlayer3D
var paint_color = Color(0.8, 0.62, 0.05)

var last_v = Vector3.ZERO
var crash_cool = 0.0
func build(dir: String, name_: String, color: Color) -> void:
	contact_monitor = true; max_contacts_reported = 4
	collision_layer = 1 | 8; collision_mask = 1 | 4 | 8          # solid against the city, traffic (4) and other cars (8)
	body_entered.connect(_on_hit)
	info = JSON.parse_string(FileAccess.get_file_as_string(dir + "/" + name_ + ".json"))
	paint_color = color
	mass = 1450.0
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM; center_of_mass = Vector3(0, 0.05, 0.05)
	continuous_cd = true
	collision_layer = 4; collision_mask = 1 | 2 | 4
	var body = _glb(dir + "/" + name_ + "_body.glb")
	if body: add_child(body); _materials(body)
	# collision: a box for the lower body and one for the cabin (the wheels are rays)
	var mn: Array = info.min; var mx: Array = info.max
	var L = float(mx[1]) - float(mn[1]); var W = float(mx[0]) - float(mn[0]); var H = float(mx[2])
	var low = BoxShape3D.new(); low.size = Vector3(W * 0.96, H * 0.42, L * 0.98)
	var cs = CollisionShape3D.new(); cs.shape = low; cs.position = Vector3(0, H * 0.21 + 0.18, -(float(mn[1]) + float(mx[1])) * 0.5); add_child(cs)
	var cab = BoxShape3D.new(); cab.size = Vector3(W * 0.86, H * 0.4, L * 0.5)
	var cs2 = CollisionShape3D.new(); cs2.shape = cab; cs2.position = Vector3(0, H * 0.72, -(float(mn[1]) + float(mx[1])) * 0.5 + L * 0.05); add_child(cs2)
	var wmesh = _glb(dir + "/" + name_ + "_wheel.glb")
	var r = float(info.radius)
	for k in info.wheels:
		var p: Array = info.wheels[k]
		var w = VehicleWheel3D.new(); w.name = "Wheel_" + k
		# Blender (x, y, z) -> game (x, z, -y); the wheel's ray starts above the axle and the spring holds it there at rest
		w.position = Vector3(float(p[0]), float(p[2]) + 0.05, -float(p[1]))
		w.wheel_radius = r; w.wheel_rest_length = 0.11; w.suspension_travel = 0.3
		w.suspension_stiffness = 70.0; w.suspension_max_force = 18000.0; w.damping_compression = 2.6; w.damping_relaxation = 3.4
		w.wheel_roll_influence = 0.04
		var front = k.begins_with("F")
		w.use_as_steering = front; w.use_as_traction = not front
		w.wheel_friction_slip = 3.6 if front else 3.8
		add_child(w); wheels.append(w)
		if wmesh:
			var m = wmesh.duplicate(); w.add_child(m)
			var left = float(p[0]) < 0.0
			if (info.wheel_side == "left") != left: m.rotate_y(PI)
			_materials(m)
	if wmesh: wmesh.free()          # the template, never in the scene
	if info.has("steer"):
		steer_mesh = _glb(dir + "/" + name_ + "_steer.glb")
		if steer_mesh:
			var s: Array = info.steer; var piv = Node3D.new(); piv.position = Vector3(float(s[0]), float(s[2]), -float(s[1])); add_child(piv); piv.add_child(steer_mesh); steer_mesh = piv
	engine_audio = AudioStreamPlayer3D.new(); add_child(engine_audio)

func _glb(p: String) -> Node3D:
	if not FileAccess.file_exists(p): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return null
	return doc.generate_scene(st)

func _materials(n: Node) -> void:
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m: Material = n.mesh.surface_get_material(i)
			if not (m is StandardMaterial3D): continue
			var nm = String(m.resource_name)
			var mm: StandardMaterial3D = m.duplicate()
			if nm.begins_with("Paint"):
				mm.albedo_color = paint_color; mm.metallic = 0.55; mm.roughness = 0.32; mm.clearcoat_enabled = true; mm.clearcoat = 1.0; mm.clearcoat_roughness = 0.05
			elif "Chrome" in nm: mm.albedo_color = Color(0.9, 0.9, 0.92); mm.metallic = 1.0; mm.roughness = 0.08
			elif "Glass" in nm or "Greenhouse" in nm or "Window" in nm:
				mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mm.albedo_color = Color(0.08, 0.1, 0.12, 0.35); mm.roughness = 0.02; mm.metallic = 0.2
			elif "Tire" in nm: mm.albedo_color = Color(0.03, 0.03, 0.03); mm.roughness = 0.9
			elif "Lens" in nm: mm.roughness = 0.05
			n.set_surface_override_material(i, mm)
	for c in n.get_children(): _materials(c)

# crashes: the harder the change of speed, the louder the crunch and the bigger the jolt on the camera
func _on_hit(_b) -> void:
	if crash_cool > 0.0: return
	var dv = (linear_velocity - last_v).length()
	if dv < 3.0: return
	crash_cool = 0.4
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("crash", global_position, clamp(-12.0 + dv * 1.5, -12.0, 8.0), 1.0, 0.1)
	if driver:
		var rig = get_tree().get_first_node_in_group("cam_rig")
		if rig: rig.kick(clamp(dv * 0.006, 0.0, 0.08), randf_range(-0.02, 0.02))

func speed_kmh() -> float: return linear_velocity.length() * 3.6
func forward_speed() -> float: return linear_velocity.dot(global_transform.basis.z)

func _physics_process(dt: float) -> void:
	crash_cool -= dt
	var v = forward_speed()
	if driver:
		sleeping = false                      # a parked car falls asleep; engine force alone would never wake it
		throttle = Input.get_action_strength("move_forward"); brake_in = Input.get_action_strength("move_back")
		steer_in = Input.get_action_strength("move_left") - Input.get_action_strength("move_right")
	else:
		throttle = 0.0; brake_in = 0.0; steer_in = 0.0
	# steering: full lock when slow, much less at speed, smoothed like a real rack
	var lock = lerp(0.62, 0.1, clamp(abs(v) / 40.0, 0.0, 1.0))
	steering = move_toward(steering, steer_in * lock, dt * 2.2)
	# automatic gearbox
	var wheel_rpm: float = abs(v) / max(0.1, float(info.get("radius", 0.33))) * 60.0 / TAU
	rpm = max(850.0, wheel_rpm * GEARS[gear] * FINAL)
	if rpm > 6200.0 and gear < 6: gear += 1
	elif rpm < 2600.0 and gear > 1: gear -= 1
	rpm = clamp(wheel_rpm * GEARS[gear] * FINAL, 850.0, REDLINE)
	var torque = 230.0 * (0.72 + 0.28 * sin(clamp((rpm - 900.0) / 5400.0, 0.0, 1.0) * PI))  # Nm, peak mid-range
	var drive = torque * GEARS[gear] * FINAL / float(info.get("radius", 0.33)) * 0.85         # N at the tyres
	if brake_in > 0.05 and v > 1.0:
		engine_force = 0.0; brake = brake_in * 140.0
	elif brake_in > 0.05:
		engine_force = -drive * 0.45 * brake_in; brake = 0.0                                    # reverse
	else:
		engine_force = drive * throttle; brake = 0.0 if throttle > 0.0 else 1.2                # engine braking when off the pedal
	if driver == null: brake = 10.0; engine_force = 0.0          # parked: handbrake on
	var hb = driver != null and Input.is_action_pressed("handbrake")
	for w in wheels:
		if not w.use_as_steering: w.brake = 30.0 if hb else 0.0; w.wheel_friction_slip = 1.6 if hb else 3.8
	# downforce and a little air drag
	apply_central_force(-global_transform.basis.y * linear_velocity.length_squared() * 1.2)
	apply_central_force(-linear_velocity * linear_velocity.length() * 0.42)
	if steer_mesh: steer_mesh.rotation.z = -steering * 6.0
	last_v = linear_velocity
