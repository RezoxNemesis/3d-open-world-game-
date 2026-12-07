extends Node3D
# Interiors you can walk into. Vikas's lab sits under a building near Times Square: a glowing door on the sidewalk, F to go
# down; inside, the stairs take you back up. The room is a real 3D space (Blender) far below the city with its own lights;
# the sky light, fog and rain are switched off while you are inside.
var main
var lab: Node3D
var info = {}
var door_pos = Vector3.ZERO          # on the street
var door_mark: MeshInstance3D
var prompt: Label
var inside = false
const LAB_AT = Vector3(0, -600, 0)
var saved = {}

func setup(m, data_dir: String) -> void:
	main = m; add_to_group("interior")
	var p = data_dir + "/interiors/lab.glb"
	if not FileAccess.file_exists(p): return
	info = JSON.parse_string(FileAccess.get_file_as_string(data_dir + "/interiors/lab.json"))
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return
	lab = doc.generate_scene(st); add_child(lab); lab.global_position = LAB_AT
	# Blender (x, y, z) -> game (x, z, -y)
	var body = StaticBody3D.new(); body.collision_layer = 1; lab.add_child(body)
	for mi in _meshes(lab):
		var cs = CollisionShape3D.new(); cs.shape = mi.mesh.create_trimesh_shape(); body.add_child(cs); cs.global_transform = mi.global_transform
		for i in mi.mesh.get_surface_count():
			var mt = mi.mesh.surface_get_material(i)
			if mt is StandardMaterial3D and ("Screen" in mt.resource_name or "Code" in mt.resource_name or "LampLight" in mt.resource_name or "Fluid" in mt.resource_name):
				mt.emission_enabled = true; mt.emission = mt.albedo_color * 2.0; mt.emission_energy_multiplier = 3.0
	for l in info.lights:
		var L = OmniLight3D.new(); L.light_color = Color(1.0, 0.82, 0.6); L.light_energy = 2.2; L.omni_range = 7.5; L.shadow_enabled = true
		lab.add_child(L); L.position = Vector3(l[0], l[2], -l[1])
	for sp in info.screens:
		var L2 = OmniLight3D.new(); L2.light_color = Color(0.3, 0.6, 1.0); L2.light_energy = 1.2; L2.omni_range = 3.5
		lab.add_child(L2); L2.position = Vector3(sp[0], sp[2], -sp[1] + 0.5)
	var probe = ReflectionProbe.new(); probe.size = Vector3(12.5, 3.6, 9.5); probe.interior = true; probe.ambient_mode = ReflectionProbe.AMBIENT_COLOR
	probe.ambient_color = Color(0.32, 0.27, 0.22); probe.ambient_color_energy = 0.6
	lab.add_child(probe); probe.position = Vector3(0, 1.7, -4.5)
	lab.visible = false
	# the street door: on the sidewalk nearest Times Square's start, against a wall
	door_pos = main.player.global_position + Vector3(6, 0, 4)
	var hit = _wall_near(door_pos)
	if hit != null: door_pos = hit
	door_mark = MeshInstance3D.new(); var tor = TorusMesh.new(); tor.inner_radius = 0.55; tor.outer_radius = 0.68; door_mark.mesh = tor
	var dm = StandardMaterial3D.new(); dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; dm.albedo_color = Color(0.3, 0.75, 1.0, 0.8); dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.emission_enabled = true; dm.emission = Color(0.3, 0.75, 1.0); tor.material = dm
	add_child(door_mark); door_mark.global_position = door_pos + Vector3(0, 0.05, 0)
	prompt = Label.new(); prompt.add_theme_font_size_override("font_size", 26); prompt.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	prompt.anchor_left = 0.5; prompt.anchor_right = 0.5; prompt.anchor_top = 0.72; prompt.offset_left = -200; prompt.visible = false
	main.hud.add_child(prompt)

func _meshes(n) -> Array:
	var r = []
	if n is MeshInstance3D: r.append(n)
	for c in n.get_children(): r += _meshes(c)
	return r

func _wall_near(p: Vector3):
	var space = get_world_3d().direct_space_state
	var best = null; var bd = 1e9
	for k in 16:
		var a = k * TAU / 16.0; var d = Vector3(cos(a), 0, sin(a))
		var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.0, 0), p + Vector3(0, 1.0, 0) + d * 25.0); q.collision_mask = 1
		var h = space.intersect_ray(q)
		if not h.is_empty() and abs(h.normal.y) < 0.3 and h.position.distance_to(p) < bd:
			bd = h.position.distance_to(p); best = h.position + h.normal * 1.2 - Vector3(0, 1.0, 0)
	if best != null:
		var q2 = PhysicsRayQueryParameters3D.create(best + Vector3(0, 3, 0), best + Vector3(0, -5, 0)); q2.collision_mask = 1
		var g = space.intersect_ray(q2)
		if not g.is_empty(): best = g.position
	return best

func _physics_process(_dt: float) -> void:
	if lab == null or main.player == null or main.player.in_vehicle: return
	var pp: Vector3 = main.player.global_position
	var near_door = not inside and pp.distance_to(door_pos) < 1.6
	var exit_w = lab.global_transform * Vector3(info.exit[0], info.exit[2], -info.exit[1])
	var near_exit = inside and pp.distance_to(exit_w) < 1.6
	prompt.visible = near_door or near_exit
	prompt.text = "F  -  go down to the lab" if near_door else "F  -  back up to the street"
	if door_mark: door_mark.rotation.y += _dt * 0.8
	if Input.is_action_just_pressed("interact") and (near_door or near_exit):
		if near_door: _enter()
		else: _leave()

func near_any() -> bool:
	return prompt != null and prompt.visible

func _enter() -> void:
	if main.player.web: main.player.web.active = false; main.player.web.airborne = false
	inside = true; lab.visible = true
	saved = {"amb": main.env.ambient_light_energy, "fog": main.env.fog_enabled, "vfog": main.env.volumetric_fog_enabled, "sun": main.sun.visible, "sky": main.env.background_mode}
	main.env.fog_enabled = false; main.env.volumetric_fog_enabled = false; main.sun.visible = false
	main.env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; main.env.ambient_light_color = Color(0.3, 0.26, 0.22); main.env.ambient_light_energy = 0.5
	main.inside = true; main.set_time(main.hour)
	var sp = info.spawn
	main.player.global_position = lab.global_transform * Vector3(sp[0], sp[2], -sp[1]); main.player.velocity = Vector3.ZERO
	main.cam_rig.global_position = main.player.global_position + Vector3(0, 1.6, 0); main.cam_rig.dist = 2.6
	main.city.anchor = main.player.global_position

func _leave() -> void:
	inside = false; lab.visible = false; main.inside = false
	main.env.fog_enabled = saved.get("fog", true); main.env.volumetric_fog_enabled = saved.get("vfog", false)
	main.set_time(main.hour)
	main.player.global_position = door_pos + Vector3(0, 0.1, 0); main.player.velocity = Vector3.ZERO
	main.cam_rig.global_position = main.player.global_position + Vector3(0, 1.6, 0); main.cam_rig.dist = 3.6
