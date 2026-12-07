extends Node3D
# Weather: K cycles clear -> overcast -> rain -> storm. Rain is a box of falling streaks that follows the camera; everything gets
# wet (darker, glossier walls, sidewalks and asphalt that mirror the lights), the sky closes in, fog thickens, and in a storm
# lightning flashes across the city with thunder a moment later.
var main
var state = 0                 # 0 clear, 1 overcast, 2 rain, 3 storm
var rain = 0.0                # current intensity 0..1 (eased toward the target)
var cloud = 0.0
var drops: GPUParticles3D
var splash: GPUParticles3D
var flash: DirectionalLight3D
var flash_t = 0.0
var thunder_at = -1.0
const NAMES = ["Clear", "Overcast", "Rain", "Storm"]

func setup(m) -> void:
	main = m
	drops = GPUParticles3D.new(); drops.amount = 9000; drops.lifetime = 1.0; drops.preprocess = 1.0; drops.visibility_aabb = AABB(Vector3(-30, -30, -30), Vector3(60, 60, 60))
	var pm = ParticleProcessMaterial.new(); pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; pm.emission_box_extents = Vector3(28, 2, 28)
	pm.direction = Vector3(0.05, -1, 0.02); pm.spread = 2.0; pm.initial_velocity_min = 24.0; pm.initial_velocity_max = 30.0; pm.gravity = Vector3.ZERO
	drops.process_material = pm; drops.local_coords = false; drops.position = Vector3(0, 18, 0)
	var q = QuadMesh.new(); q.size = Vector2(0.012, 0.55)
	var dm = StandardMaterial3D.new(); dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y; dm.albedo_color = Color(0.75, 0.8, 0.88, 0.32); dm.disable_receive_shadows = true
	q.material = dm; drops.draw_pass_1 = q; drops.emitting = false; drops.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(drops)
	splash = GPUParticles3D.new(); splash.amount = 1200; splash.lifetime = 0.25; splash.visibility_aabb = AABB(Vector3(-25, -5, -25), Vector3(50, 10, 50))
	var sp = ParticleProcessMaterial.new(); sp.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; sp.emission_box_extents = Vector3(22, 0.05, 22)
	sp.direction = Vector3.UP; sp.spread = 35.0; sp.initial_velocity_min = 0.6; sp.initial_velocity_max = 1.6; sp.gravity = Vector3(0, -9.8, 0); sp.scale_min = 0.6; sp.scale_max = 1.3
	splash.process_material = sp; splash.local_coords = false
	var sq = QuadMesh.new(); sq.size = Vector2(0.04, 0.04)
	var sm = StandardMaterial3D.new(); sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; sm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	sm.albedo_color = Color(0.8, 0.85, 0.9, 0.35); sq.material = sm; splash.draw_pass_1 = sq; splash.emitting = false; add_child(splash)
	flash = DirectionalLight3D.new(); flash.light_color = Color(0.75, 0.8, 1.0); flash.light_energy = 0.0; flash.rotation = Vector3(-1.1, 0.6, 0); flash.shadow_enabled = false; add_child(flash)

func cycle() -> void:
	state = (state + 1) % 4

func _process(dt: float) -> void:
	if main == null: return
	if Input.is_action_just_pressed("weather"): cycle()
	var want_rain = [0.0, 0.0, 0.65, 1.0][state]
	var want_cloud = [0.0, 0.7, 0.9, 1.0][state]
	rain = move_toward(rain, want_rain, dt * 0.15); cloud = move_toward(cloud, want_cloud, dt * 0.2)
	var cam = get_viewport().get_camera_3d()
	if cam:
		var c = cam.global_position
		drops.global_position = c + Vector3(0, 16, 0) - cam.global_transform.basis.z * 8.0
		var g = _ground(c)
		splash.global_position = Vector3(c.x, g + 0.05, c.z) - cam.global_transform.basis.z * 6.0
	var r_vis = 0.0 if main.inside else rain
	drops.emitting = r_vis > 0.02; drops.amount_ratio = r_vis
	splash.emitting = r_vis > 0.1; splash.amount_ratio = r_vis
	# wet world
	var wet = clamp(rain * 1.4, 0.0, 1.0)
	for m in main.city.facade_mats: m.set_shader_parameter("wet", wet)
	var sw = main.city.mats.get("Sidewalk")
	if sw: sw.set_shader_parameter("wet", wet)
	for k in ["Asphalt", "Curb", "Lot", "Path", "Roof"]:
		var am = main.city.mats.get(k)
		if am is StandardMaterial3D:
			if not am.has_meta("dry_r"): am.set_meta("dry_r", am.roughness); am.set_meta("dry_c", am.albedo_color)
			am.roughness = lerp(float(am.get_meta("dry_r")), 0.12, wet * 0.9)
			am.albedo_color = am.get_meta("dry_c").lerp(am.get_meta("dry_c") * 0.55, wet)
	# sky, sun and fog close in
	main.weather_k = cloud
	if main.sky_mat: main.sky_mat.set_shader_parameter("cloud", cloud)
	main.env.fog_density = lerp(0.0, 0.0022, rain) + cloud * 0.0004
	main.env.fog_light_color = Color(0.72, 0.78, 0.86).lerp(Color(0.5, 0.53, 0.58), cloud)
	main.env.volumetric_fog_density = 0.0016 + rain * 0.006
	if main.city.water_mat: main.city.water_mat.set_shader_parameter("wave_amp", 1.0 + cloud * 0.6 + rain * 0.9)
	# storm
	if state == 3 and randf() < dt / 9.0 and flash_t <= 0.0:
		flash_t = 0.35; thunder_at = randf_range(0.6, 3.0)
	if flash_t > 0.0:
		flash_t -= dt
		flash.light_energy = (6.0 if fmod(flash_t, 0.12) > 0.05 else 1.0) * max(0.0, flash_t / 0.35)
	else: flash.light_energy = 0.0
	if thunder_at > 0.0:
		thunder_at -= dt
		if thunder_at <= 0.0:
			var au = get_tree().get_first_node_in_group("audio")
			if au: au.play_at("thunder", (cam.global_position if cam else Vector3.ZERO) + Vector3(randf_range(-200, 200), 120, randf_range(-200, 200)), 10.0, 1.0, 0.05)
	var au2 = get_tree().get_first_node_in_group("audio")
	if au2: au2.rain = rain

func _ground(c: Vector3) -> float:
	var q = PhysicsRayQueryParameters3D.create(c + Vector3(0, 2, 0), c + Vector3(0, -60, 0)); q.collision_mask = 1
	var h = get_world_3d().direct_space_state.intersect_ray(q)
	return h.position.y if not h.is_empty() else c.y - 1.7
