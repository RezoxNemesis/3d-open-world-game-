extends VehicleBody3D
const CarParts = preload("res://scripts/car_parts.gd")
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
var shift_t = 0.0
var flip_t = 0.0

var last_v = Vector3.ZERO
var crash_cool = 0.0
var parts = {}           # Forge Object Mode: hinged doors / bonnet / boot
var lmats = {}           # light materials by group (head, brake, indl, indr)
var blink_t = 0.0
var door_t = {}
var head_spots = []
func build(dir: String, name_: String, color: Color) -> void:
	contact_monitor = true; max_contacts_reported = 4
	body_entered.connect(_on_hit)
	info = JSON.parse_string(FileAccess.get_file_as_string(dir + "/" + name_ + ".json"))
	paint_color = color
	mass = 1450.0
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM; center_of_mass = Vector3(0, 0.38, 0.08)      # about knee height: the body leans in corners and dips under braking
	continuous_cd = true
	collision_layer = 4; collision_mask = 1 | 2 | 4          # solid against the city (1), Vikas (2), traffic and other cars (4)
	var body = _glb(dir + "/" + name_ + "_body.glb")
	if body: add_child(body); _materials(body)
	parts = CarParts.attach(self, dir, info)
	for c in get_children():
		if c.name == "Interior" or String(c.name).begins_with("Hinge_"): _materials(c)
	# the cabin and the steering wheel are only drawn up close (they can't be seen from further away anyway)
	var inner = find_child("Interior", true, false)
	if inner: _range(inner, 35.0)
	# Forge far copy: the full car up close, a light closed copy past 30 m (a street holds dozens of cars)
	var far = _glb(dir + "/" + name_ + "_lod.glb")
	if far:
		add_child(far); _materials(far); _range_from(far, 30.0)
		if body: _range(body, 30.0)
		for c in get_children():
			if String(c.name).begins_with("Hinge_"): _range(c, 30.0)
	CarParts.light_mats(self, lmats)
	for hp in info.get("lights", {}).get("head", []):
		var sp = SpotLight3D.new(); sp.position = CarParts.b2g(hp) + Vector3(0, 0, 0.05); sp.rotation.x = deg_to_rad(-6.0)
		sp.rotate_y(PI); sp.spot_range = 38.0; sp.spot_angle = 32.0; sp.light_energy = 0.0; sp.light_color = Color(1.0, 0.94, 0.82)
		sp.shadow_enabled = false; add_child(sp); head_spots.append(sp)
	# collision: Forge cars collide with their own shape (one convex hull of the far copy); others with two boxes
	# (lower body and cabin). The wheels are rays either way.
	var mn: Array = info.min; var mx: Array = info.max
	var L = float(mx[1]) - float(mn[1]); var W = float(mx[0]) - float(mn[0]); var H = float(mx[2])
	var hulls = 0
	if far:
		for mi in far.find_children("*", "MeshInstance3D", true, false):
			var sh = (mi as MeshInstance3D).mesh.create_convex_shape(true, true)
			if sh == null: continue
			var csh = CollisionShape3D.new(); csh.shape = sh
			add_child(csh); csh.global_transform = (mi as Node3D).global_transform
			hulls += 1
	if hulls == 0:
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
		# ~2 Hz springs (a saloon, not a go-kart) with dampers near a third of critical: it settles in one bounce
		w.suspension_stiffness = 38.0; w.suspension_max_force = 22000.0; w.damping_compression = 1.7; w.damping_relaxation = 2.4
		w.wheel_roll_influence = 0.1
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
			var s: Array = info.steer; var piv = Node3D.new(); piv.position = Vector3(float(s[0]), float(s[2]), -float(s[1])); add_child(piv); piv.add_child(steer_mesh); _range(steer_mesh, 35.0); steer_mesh = piv
	engine_audio = AudioStreamPlayer3D.new(); add_child(engine_audio)

func _range(n: Node, far: float) -> void:
	if n is GeometryInstance3D: n.visibility_range_end = far; n.visibility_range_end_margin = 4.0
	for c in n.get_children(): _range(c, far)

func _range_from(n: Node, near: float) -> void:
	if n is GeometryInstance3D: n.visibility_range_begin = near; n.visibility_range_begin_margin = 4.0
	for c in n.get_children(): _range_from(c, near)

func _glb(p: String) -> Node3D:
	if not FileAccess.file_exists(p): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return null
	return doc.generate_scene(st)

func _materials(n: Node) -> void:
	if info.has("forge"):
		_forge_materials(n); return
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m: Material = n.mesh.surface_get_material(i)
			if not (m is StandardMaterial3D): continue
			var nm = String(m.resource_name)
			var mm: StandardMaterial3D = m.duplicate()
			if nm.begins_with("Paint"):
				mm.albedo_color = paint_color; mm.metallic = 0.55; mm.roughness = 0.32; mm.clearcoat_enabled = true; mm.clearcoat = 1.0; mm.clearcoat_roughness = 0.05
			elif nm.begins_with("ForgePaint"):
				# Forge Object Mode paint: keep the model's own colours, satin finish with a light clear coat (not oily)
				mm.roughness = 0.45; mm.metallic = 0.0; mm.clearcoat_enabled = true; mm.clearcoat = 0.35; mm.clearcoat_roughness = 0.12
			elif nm.begins_with("ForgeTrim") or nm.begins_with("ForgeRubber") or nm.begins_with("ForgeSeat") or nm.begins_with("ForgeDash"):
				mm.roughness = 0.75; mm.metallic = 0.0; mm.clearcoat_enabled = false
			elif nm.begins_with("ForgeBody"):
				# OREZ Forge car: the paint is in the baked texture (roughness map keeps glass glossy); add a clear coat
				mm.clearcoat_enabled = true; mm.clearcoat = 0.7; mm.clearcoat_roughness = 0.08
			elif "Chrome" in nm: mm.albedo_color = Color(0.9, 0.9, 0.92); mm.metallic = 1.0; mm.roughness = 0.08
			elif "Glass" in nm or "Greenhouse" in nm or "Window" in nm:
				mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mm.albedo_color = Color(0.08, 0.1, 0.12, 0.35); mm.roughness = 0.02; mm.metallic = 0.2
			elif "Tire" in nm: mm.albedo_color = Color(0.03, 0.03, 0.03); mm.roughness = 0.9
			elif "Lens" in nm: mm.roughness = 0.05
			n.set_surface_override_material(i, mm)
	for c in n.get_children(): _materials(c)

# OREZ Forge vehicles look exactly as they do in Forge's own viewer: their materials are used as made.
# The windows are dark tinted glass, as the reference sheets ask for: the cabin shows as a shape, not as the
# generator's leftovers behind the glass (open a door to see inside).
func _forge_materials(n: Node) -> void:
	if n is MeshInstance3D and n.mesh:
		for i in n.mesh.get_surface_count():
			var m: Material = n.mesh.surface_get_material(i)
			if m is StandardMaterial3D and String(m.resource_name).begins_with("ForgeGlass"):
				var mm: StandardMaterial3D = m.duplicate()
				mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mm.albedo_color = Color(0.04, 0.05, 0.06, 0.86); mm.roughness = 0.04; mm.metallic = 0.3
				n.set_surface_override_material(i, mm)
	for c in n.get_children(): _forge_materials(c)

# crashes: the harder the change of speed, the louder the crunch and the bigger the jolt on the camera
func _on_hit(_b) -> void:
	if crash_cool > 0.0: return
	var dv = (linear_velocity - last_v).length()
	if dv < 3.0: return
	crash_cool = 0.4
	if _b and _b.has_method("ram"): _b.ram(dv, linear_velocity)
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
	# steering: full lock when slow, less at speed, a rack that takes time to turn; counter-steer is quicker than turn-in
	var lock = lerp(0.6, 0.13, clamp(abs(v) / 38.0, 0.0, 1.0))
	var target_steer = steer_in * lock
	var rate = 3.2 if sign(target_steer) != sign(steering) else 1.9
	steering = move_toward(steering, target_steer, dt * rate)
	# gearbox: shifts take a moment (no drive during the change), downshift under braking
	shift_t -= dt
	var wheel_rpm: float = abs(v) / max(0.1, float(info.get("radius", 0.33))) * 60.0 / TAU
	var free_rpm = wheel_rpm * GEARS[gear] * FINAL
	if shift_t <= 0.0:
		if free_rpm > 6300.0 and gear < 6: gear += 1; shift_t = 0.28
		elif free_rpm < (2400.0 if throttle > 0.2 else 1500.0) and gear > 1: gear -= 1; shift_t = 0.2
	var idle_rev = 900.0 + throttle * (3200.0 if abs(v) < 2.0 else 0.0)        # revving at a standstill
	rpm = lerp(rpm, clamp(max(free_rpm, idle_rev), 850.0, REDLINE), 1.0 - exp(-12.0 * dt))
	var torque = 260.0 * (0.7 + 0.3 * sin(clamp((rpm - 900.0) / 5400.0, 0.0, 1.0) * PI))   # Nm, peak mid-range
	if rpm > REDLINE - 150.0: torque *= 0.2                                                    # limiter
	var drive = torque * GEARS[gear] * FINAL / float(info.get("radius", 0.33)) * 0.85
	if shift_t > 0.0: drive *= 0.15
	# traction control: less drive while the driven wheels are spinning
	var slip = 1.0
	for w in wheels:
		if w.use_as_traction: slip = min(slip, w.get_skidinfo())
	if slip < 0.6 and abs(v) < 25.0: drive *= lerp(0.35, 1.0, slip / 0.6)
	if brake_in > 0.05 and v > 1.0:
		# ABS: ease off when a wheel locks
		var lockup = 1.0
		for w in wheels: lockup = min(lockup, w.get_skidinfo())
		engine_force = 0.0; brake = brake_in * (150.0 if lockup > 0.5 else 80.0)
	elif brake_in > 0.05:
		engine_force = -drive * 0.45 * brake_in; brake = 0.0                                    # reverse
	else:
		engine_force = drive * throttle; brake = 0.0 if throttle > 0.0 else 2.0                # engine braking off the pedal
	if driver == null: brake = 10.0; engine_force = 0.0          # parked: handbrake on
	var hb = driver != null and Input.is_action_pressed("handbrake")
	for w in wheels:
		# rear grip falls away on the handbrake; fronts grip a bit less than rears (stable, slight understeer)
		if not w.use_as_steering: w.brake = 35.0 if hb else 0.0; w.wheel_friction_slip = 1.3 if hb else 3.6
		else: w.wheel_friction_slip = 3.3
	# anti-roll bars: each axle resists one side compressing more than the other (no tipping in corners)
	_anti_roll("FL", "FR", 9000.0); _anti_roll("RL", "RR", 7000.0)
	# downforce and air drag
	apply_central_force(-global_transform.basis.y * linear_velocity.length_squared() * 1.4)
	apply_central_force(-linear_velocity * linear_velocity.length() * 0.38)
	# keep it upright if a crash leaves it on its side for a while
	if global_transform.basis.y.y < 0.3 and linear_velocity.length() < 1.0:
		flip_t += dt
		if flip_t > 3.0: flip_t = 0.0; global_transform = Transform3D(Basis(Vector3.UP, rotation.y), global_position + Vector3(0, 1.0, 0)); angular_velocity = Vector3.ZERO
	else: flip_t = 0.0
	if steer_mesh: steer_mesh.rotation.z = -steering * 6.0
	last_v = linear_velocity
	_parts_and_lights(dt, v)

# doors open for getting in/out; lights: headlights at night, brake lights, indicators while turning slowly
func open_door(k: String = "door_FL", hold: float = 1.1) -> void:
	if parts.has(k): parts[k].want = 1.0; door_t[k] = hold

func _parts_and_lights(dt: float, v: float) -> void:
	for k in door_t.keys():
		door_t[k] -= dt
		if door_t[k] <= 0.0: parts[k].want = 0.0; door_t.erase(k)
	CarParts.animate(parts, dt)
	if lmats.is_empty() and head_spots.is_empty(): return
	var night = 0.0
	var mn = get_tree().current_scene
	if mn and mn.has_method("night_k"): night = mn.night_k()
	var on = driver != null
	var head = 2.2 if (on and night > 0.3) else (0.25 if on else 0.0)
	CarParts.set_light(lmats, "head", head)
	for sp in head_spots: sp.light_energy = 5.0 if (on and night > 0.3) else 0.0
	var braking = on and brake_in > 0.05 and v > 0.5
	CarParts.set_light(lmats, "brake", 4.0 if braking else (0.8 if (on and night > 0.3) else 0.0))
	blink_t += dt
	var blink = fmod(blink_t, 0.8) < 0.4
	var turning = on and absf(steer_in) > 0.3 and speed_kmh() < 40.0
	CarParts.set_light(lmats, "indl", 3.0 if (turning and steer_in > 0.0 and blink) else 0.0)
	CarParts.set_light(lmats, "indr", 3.0 if (turning and steer_in < 0.0 and blink) else 0.0)

func _anti_roll(a: String, b: String, k: float) -> void:
	var wa = get_node_or_null("Wheel_" + a); var wb = get_node_or_null("Wheel_" + b)
	if wa == null or wb == null: return
	var diff = (_comp(wa) - _comp(wb)) * k
	if wa.is_in_contact(): apply_force(-global_transform.basis.y * diff, wa.global_position - global_position)
	if wb.is_in_contact(): apply_force(global_transform.basis.y * diff, wb.global_position - global_position)

func _comp(w: VehicleWheel3D) -> float:
	# how far the spring is compressed (0 = fully extended)
	if not w.is_in_contact(): return 0.0
	var d = w.global_position.distance_to(w.get_contact_point())
	return clamp(w.wheel_rest_length + w.wheel_radius - d, 0.0, w.suspension_travel)

