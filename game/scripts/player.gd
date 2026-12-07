extends CharacterBody3D
# Vikas on foot: a capsule that stands on the real surfaces (floor snapping, steps up kerbs), moves relative to the camera,
# and drives the film body's motion-capture clips by real ground speed so the feet do not slide.

var cam: Node3D
var model: Node3D
var anim: AnimationPlayer
var speed = 0.0
var want_yaw = 0.0
var yaw = 0.0
var in_vehicle: Node = null
var weapon: Node3D
var web: Node3D
var back_k = 1.0     # walking backwards while aiming plays the clip in reverse
const WALK := 1.6
const RUN := 4.2
const SPRINT := 6.8
const ACCEL := 9.0
const GRAV := 22.0
const JUMP_V := 5.4
var clip_speed = {"walk": 1.45, "run": 3.9, "sprint": 6.4}     # ground speed of each clip as captured (set from the clips if known)
var cur = ""

func setup(data_dir: String, cam_rig: Node3D) -> void:
	cam = cam_rig
	var cap = CapsuleShape3D.new(); cap.radius = 0.3; cap.height = 1.78
	var cs = CollisionShape3D.new(); cs.name = "CollisionShape3D"; cs.shape = cap; cs.position.y = 0.89; add_child(cs)
	floor_snap_length = 0.45; floor_max_angle = deg_to_rad(48.0); floor_stop_on_slope = true; safe_margin = 0.02
	collision_layer = 2; collision_mask = 1 | 4
	var path = data_dir + "/chars/vikas.glb"
	if FileAccess.file_exists(path):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(path, st) == OK:
			model = doc.generate_scene(st); add_child(model)
			anim = _find_anim(model)
			var sk = _find_skel(model)
			if sk:
				var fik = preload("res://scripts/foot_ik.gd").new(); fik.body = self; sk.add_child(fik)
			_fix_materials(model)
			var meta_p = data_dir + "/chars/vikas_clips.json"
			if FileAccess.file_exists(meta_p):
				var m = JSON.parse_string(FileAccess.get_file_as_string(meta_p))
				for k in m: clip_speed[k] = float(m[k].speed)
	if model == null:
		var mi = MeshInstance3D.new(); var cm = CapsuleMesh.new(); cm.radius = 0.3; cm.height = 1.78; mi.mesh = cm; mi.position.y = 0.89; add_child(mi); model = mi
	if anim:
		for a in anim.get_animation_list():
			var A = anim.get_animation(a); A.loop_mode = Animation.LOOP_LINEAR
		_play("idle", 0.0)

func _find_anim(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer: return n
	for c in n.get_children():
		var r = _find_anim(c)
		if r: return r
	return null

func _fix_materials(n: Node) -> void:
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m: Material = n.mesh.surface_get_material(i)
			if m is StandardMaterial3D:
				var nm = String(m.resource_name)
				if nm.ends_with("_ALPHA"):
					m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_HASH if "Hair" in nm else BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					m.alpha_scissor_threshold = 0.4; m.alpha_hash_scale = 1.2; m.cull_mode = BaseMaterial3D.CULL_DISABLED
				if "Skin" in nm:
					m.subsurf_scatter_enabled = true; m.subsurf_scatter_strength = 0.35; m.subsurf_scatter_skin_mode = true
				if "Eyes" in nm: m.roughness = 0.05; m.clearcoat_enabled = true; m.clearcoat = 1.0
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for c in n.get_children(): _fix_materials(c)

func _play(name: String, blend := 0.25) -> void:
	if anim == null or not anim.has_animation(name): return
	if cur != name: anim.play(name, blend); cur = name

var frozen = true
var step_d = 0.0
var idle_t = 0.0
var health = 100.0
var hurt_t = 0.0           # seconds since last hit (health comes back after a while)
var dead = false
var climbing = null        # the ladder being climbed (fire_escapes.gd)
func _physics_process(dt: float) -> void:
	if frozen or dead: return
	hurt_t += dt
	if hurt_t > 6.0 and health < 100.0: health = min(100.0, health + dt * 4.0)
	if Input.is_action_just_pressed("interact"):
		var it = get_tree().get_first_node_in_group("interior")
		if not (it and it.near_any()): _toggle_vehicle()
	if in_vehicle:
		global_position = in_vehicle.global_position
		return
	if web and web.busy():
		# swinging / flying: the web drives the body; the arm reaches up the line, legs tucked
		var ik = weapon.ik if weapon else null
		if ik: ik.web_w = move_toward(ik.web_w, 1.0 if web.active else 0.0, 0.1); ik.web_point = web.anchor
		_play("jog" if anim and anim.has_animation("jog") else "run", 0.3)
		if anim: anim.speed_scale = 0.35
		return
	if weapon and weapon.ik and weapon.ik.web_w > 0.0: weapon.ik.web_w = move_toward(weapon.ik.web_w, 0.0, 0.1)
	_melee(dt)
	if _climb(dt): return
	var input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if action_t > 0.0 and action in ["punch", "kick", "landing"]: input = Vector2.ZERO        # planted while striking
	var cam_yaw: float = cam.yaw if cam else 0.0
	var dir = Vector3(input.x, 0, input.y).rotated(Vector3.UP, cam_yaw)
	var target = 0.0
	if dir.length() > 0.05:
		target = SPRINT if Input.is_action_pressed("sprint") else WALK if Input.is_action_pressed("walk") else RUN
		target *= min(1.0, dir.length())
		want_yaw = atan2(dir.x, dir.z)
	if weapon and (weapon.aiming or weapon.weight > 0.5):
		# aiming: face where the camera looks, move in any direction (strafe), no sprinting
		target = min(target, RUN * 0.55)
		want_yaw = cam_yaw + PI
	speed = move_toward(speed, target, ACCEL * dt * (1.6 if target < speed else 1.0))
	yaw = lerp_angle(yaw, want_yaw, 1.0 - exp(-12.0 * dt))
	var fwd = Vector3(sin(yaw), 0, cos(yaw))
	var mv = fwd
	if weapon and weapon.weight > 0.5: mv = dir.normalized() if dir.length() > 0.05 else Vector3.ZERO
	back_k = -1.0 if mv.dot(fwd) < -0.3 else 1.0
	velocity.x = mv.x * speed; velocity.z = mv.z * speed
	if is_on_floor():
		if Input.is_action_just_pressed("jump"): velocity.y = JUMP_V
		else: velocity.y = -0.5
	else:
		velocity.y -= GRAV * dt
	var pre = global_position
	move_and_slide()
	_step_up(fwd, dt, pre)
	if model: model.rotation.y = yaw
	_animate()
	# footsteps: one every half stride (longer strides when running), only with a foot on the ground
	if is_on_floor() and speed > 0.4:
		step_d += Vector2(global_position.x - pre.x, global_position.z - pre.z).length()
		var stride = 0.72 if speed < 2.6 else (1.05 if speed < 5.4 else 1.55)
		if step_d > stride:
			step_d = 0.0
			var au = get_tree().get_first_node_in_group("audio")
			if au: au.footstep(global_position, speed > 2.6)

# kerbs and single steps (up to 35 cm): when the capsule is stopped by something low, try the same move from higher up
func _step_up(fwd: Vector3, dt: float, pre: Vector3) -> void:
	if speed < 0.3 or not is_on_wall(): return
	var moved = Vector2(global_position.x - pre.x, global_position.z - pre.z).length()
	if moved > speed * dt * 0.6: return
	var up = Vector3(0, 0.36, 0); var ahead: Vector3 = fwd * max(0.12, speed * dt * 1.5)
	if test_move(global_transform, up): return
	var t = global_transform.translated(up)
	if test_move(t, ahead): return
	t = t.translated(ahead)
	var col = KinematicCollision3D.new()
	if test_move(t, Vector3(0, -0.4, 0), col):
		global_position = t.origin + col.get_travel()
		apply_floor_snap()

var action = ""            # a one-shot that owns the body for a moment: punch, kick, land
var action_t = 0.0
var air_t = 0.0
var combo = 0
func _animate() -> void:
	if anim == null: return
	var dt = get_physics_process_delta_time()
	if action_t > 0.0:
		action_t -= dt
		if action_t > 0.0: return
		action = ""
	# airborne: the take-off, then the fall pose; a hard landing plays the landing
	if not is_on_floor():
		air_t += dt
		if velocity.y > 0.5 and air_t < 0.6: _play("jump" if anim.has_animation("jump") else "idle", 0.1); anim.speed_scale = 1.3
		elif air_t > 0.45 and anim.has_animation("fall"): _play("landing" if anim.has_animation("landing") else "fall", 0.3); anim.speed_scale = 0.0 if not anim.has_animation("landing") else 0.6
		return
	if air_t > 0.9 and anim.has_animation("landing"):
		air_t = 0.0; _one_shot("landing", 0.55, 1.4); return
	air_t = 0.0
	if speed < 0.25:
		# standing still a while: he looks around now and then; with a gun he stays ready
		idle_t += dt
		var c0 = "look" if fmod(idle_t, 16.0) > 10.0 and anim.has_animation("look") else "idle"
		_play(c0, 0.5); anim.speed_scale = 1.0; return
	idle_t = 0.0
	# aiming: strafe and back-pedal clips by the direction of travel relative to where he faces
	if weapon and weapon.weight > 0.5 and anim.has_animation("strafe_l"):
		var fwd = Vector3(sin(yaw), 0, cos(yaw)); var right = Vector3(-fwd.z, 0, fwd.x)
		var mv = Vector3(velocity.x, 0, velocity.z).normalized()
		var f = mv.dot(fwd); var r = mv.dot(right)
		var c1 = "walk"
		if f < -0.5: c1 = "walk_back"
		elif r > 0.5: c1 = "strafe_r"
		elif r < -0.5: c1 = "strafe_l"
		_play(c1, 0.2)
		anim.speed_scale = clamp(speed / max(0.3, float(clip_speed.get(c1, 1.2))), 0.6, 1.8)
		return
	var c = "walk" if speed < 2.6 else ("run" if speed < 5.4 else "sprint")
	_play(c, 0.25)
	anim.speed_scale = clamp(speed / max(0.3, float(clip_speed.get(c, speed))), 0.6, 1.6) * back_k     # feet keep pace with the ground

func _one_shot(clip: String, dur: float, spd := 1.0) -> void:
	if anim == null or not anim.has_animation(clip): return
	action = clip; action_t = dur; anim.play(clip, 0.1); anim.speed_scale = spd; cur = clip

# ---------------------------------------------------------------- fists: left click with no gun out
var melee_cool = 0.0
func _melee(dt: float) -> void:
	melee_cool -= dt
	if weapon and weapon.drawn: return
	if not Input.is_action_just_pressed("attack") or melee_cool > 0.0 or Input.mouse_mode != Input.MOUSE_MODE_CAPTURED: return
	combo = (combo + 1) % 3
	var clip = "kick" if combo == 2 and anim.has_animation("kick") else "punch"
	melee_cool = 0.55 if clip == "punch" else 0.9
	# face the camera direction (or the nearest person ahead) before swinging
	var cam_yaw: float = cam.yaw if cam else yaw
	yaw = cam_yaw + PI; want_yaw = yaw
	if model: model.rotation.y = yaw
	_one_shot(clip, melee_cool, 1.5 if clip == "punch" else 1.2)
	get_tree().create_timer(0.22 if clip == "punch" else 0.35).timeout.connect(_melee_hit.bind(clip))

func _melee_hit(clip: String) -> void:
	var main = get_parent()
	var fwd = Vector3(sin(yaw), 0, cos(yaw))
	var reach = 1.4 if clip == "punch" else 1.7
	var au = get_tree().get_first_node_in_group("audio")
	if main.peds:
		for w in main.peds.walkers:
			if w.get("dead", false): continue
			var rel: Vector3 = w.node.global_position - global_position; rel.y = 0
			if rel.length() < reach and rel.normalized().dot(fwd) > 0.5:
				main.peds.knock_down(w, fwd)
				if au: au.play_at("impact", w.node.global_position + Vector3(0, 1.4, 0), 2.0, 0.7)
				if main.law: main.law.crime("assault", w.node.global_position)
				return
	if main.law:
		for o in main.law.officers:
			if o.dead: continue
			var rel2: Vector3 = o.node.global_position - global_position; rel2.y = 0
			if rel2.length() < reach and rel2.normalized().dot(fwd) > 0.5:
				main.law.hit_officer(o, 25.0, fwd)
				if au: au.play_at("impact", o.node.global_position + Vector3(0, 1.4, 0), 2.0, 0.7)
				return
	if main.get("doors") and main.doors.melee(global_position, fwd, reach, clip != "punch"): return

func _toggle_vehicle() -> void:
	if in_vehicle:
		var v = in_vehicle
		# step out on a side that is actually free. Appearing inside the car's own collision made the physics push the
		# car out at huge speed (the "blast into the sky"); the car also ignores Vikas for a moment while he steps clear.
		var spot = _free_exit_spot(v)
		if spot == null: return                          # boxed in on every side: stay in the car
		add_collision_exception_with(v); v.add_collision_exception_with(self)
		get_tree().create_timer(0.8).timeout.connect(_clear_exception.bind(v))
		global_position = spot
		v.linear_velocity = v.linear_velocity * 0.5; v.angular_velocity = Vector3.ZERO
		var au0 = get_tree().get_first_node_in_group("audio")
		if au0: au0.set_car(null); au0.play_at("door", v.global_position, -4.0)
		if v.has_method("open_door"): v.open_door("door_FL")
		v.driver = null; v.brake = 6.0; in_vehicle = null; visible = true; $CollisionShape3D.disabled = false
		velocity = Vector3.ZERO; yaw = atan2(v.global_transform.basis.x.x * -1.0, v.global_transform.basis.x.z * -1.0); return
	var best = null; var bd = 4.0
	for v in get_tree().get_nodes_in_group("vehicles"):
		var d: float = v.global_position.distance_to(global_position)
		if d < bd: bd = d; best = v
	# no parked car near: a car in traffic within reach gets hijacked
	var main = get_parent()
	if best == null and main.traffic and main.traffic.has_method("nearest"):
		var tc = main.traffic.nearest(global_position, 3.6)
		if tc and tc.v < 6.0: best = main.traffic.hijack(tc)
	if best:
		in_vehicle = best; best.driver = self; visible = false
		if best.has_method("open_door"): best.open_door("door_FL")
		var au1 = get_tree().get_first_node_in_group("audio")
		if au1: au1.play_at("door", best.global_position, -4.0); au1.set_car(best)
		for c in get_children():
			if c is CollisionShape3D: c.disabled = true

func _find_skel(n: Node) -> Skeleton3D:
	if n is Skeleton3D: return n
	for c in n.get_children():
		var r = _find_skel(c)
		if r: return r
	return null

func _clear_exception(v) -> void:
	if is_instance_valid(v):
		remove_collision_exception_with(v); v.remove_collision_exception_with(self)

# driver's door first (left), then the other side, then behind and in front; each spot is tested with the capsule
func _free_exit_spot(v) -> Variant:
	var b: Basis = v.global_transform.basis
	var half_w = 1.0; var half_l = 2.5
	if v.info.has("min"): half_w = max(abs(float(v.info.min[0])), abs(float(v.info.max[0]))); half_l = max(abs(float(v.info.min[1])), abs(float(v.info.max[1])))
	var cands = [-b.x * (half_w + 0.55), b.x * (half_w + 0.55), -b.z * (half_l + 0.6), b.z * (half_l + 0.6)]
	var space = get_world_3d().direct_space_state
	var shape = CapsuleShape3D.new(); shape.radius = 0.32; shape.height = 1.78
	for off in cands:
		var p: Vector3 = v.global_position + off
		# ground under the spot
		var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 2.0, 0), p + Vector3(0, -3.0, 0)); q.collision_mask = 1; q.exclude = [v.get_rid()]
		var h = space.intersect_ray(q)
		if h.is_empty(): continue
		p = h.position + Vector3(0, 0.05, 0)
		var sq = PhysicsShapeQueryParameters3D.new(); sq.shape = shape; sq.collision_mask = 1 | 4
		sq.transform = Transform3D(Basis(), p + Vector3(0, 0.95, 0)); sq.exclude = [v.get_rid(), get_rid()]
		if space.intersect_shape(sq, 1).is_empty(): return p
	return null

# hit by a bullet (or a car): health down, a flinch of the camera, the screen edge goes red (hud.gd); at zero - WASTED
func damage(n: float, from: Vector3) -> void:
	if dead: return
	health -= n; hurt_t = 0.0
	var rig = get_tree().get_first_node_in_group("cam_rig")
	if rig: rig.kick(0.02, randf_range(-0.02, 0.02))
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("impact", global_position + Vector3(0, 1.3, 0), -2.0, 0.8)
	if health <= 0.0: _die(from)

func _die(from: Vector3) -> void:
	dead = true; health = 0.0
	if in_vehicle: _toggle_vehicle()
	if anim and anim.has_animation("fall"): anim.play("fall", 0.1); anim.speed_scale = 1.0
	var main = get_parent()
	main.hud.flash_message("WASTED", Color(0.85, 0.12, 0.1))
	get_tree().create_timer(5.0).timeout.connect(_respawn)

func _respawn() -> void:
	# out of the hospital on West 59th (Mount Sinai West), patched up; the police forget him
	var main = get_parent()
	if main.law: main.law.clear_all()
	global_position = main._street_point(Vector3(-195.0, 0, -1325.0)) + Vector3(0, 0.1, 0)
	velocity = Vector3.ZERO; health = 100.0; dead = false; speed = 0.0
	if weapon: weapon.drawn = false

# ladders: walk into one and press forward (or jump) to climb; at the top he steps off onto the platform or the roof
func _climb(dt: float) -> bool:
	var main = get_parent()
	var fe = main.get("fire_escapes")
	if fe == null: return false
	if climbing == null:
		var L = fe.ladder_near(global_position)
		if L == null: return false
		var want_up = Input.is_action_pressed("move_forward") and Vector3(sin(yaw), 0, cos(yaw)).dot(L.wall) > 0.3
		if not (want_up or Input.is_action_just_pressed("jump")): return false
		climbing = L; velocity = Vector3.ZERO; speed = 0.0
	var L2 = climbing
	var up = Input.get_action_strength("move_forward") - Input.get_action_strength("move_back")
	global_position.x = L2.a.x - L2.wall.x * 0.35; global_position.z = L2.a.z - L2.wall.z * 0.35
	global_position.y += up * 1.6 * dt
	yaw = atan2(L2.wall.x, L2.wall.z); want_yaw = yaw
	if model: model.rotation.y = yaw
	if anim and anim.has_animation("climb"):
		_play("climb", 0.2); anim.speed_scale = up * 1.2
	if global_position.y >= L2.b.y - 0.9:
		global_position = L2.step; climbing = null; velocity = Vector3.ZERO
	elif global_position.y <= L2.a.y - 0.05 and up < 0.0:
		climbing = null
	elif Input.is_action_just_pressed("jump") and up <= 0.0:
		climbing = null; velocity = -L2.wall * 3.0 + Vector3(0, 3.0, 0)
	return true
