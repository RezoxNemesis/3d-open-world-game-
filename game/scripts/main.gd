extends Node3D
# Lumen City - New York. Sets up the world, the city, the player and the camera.

var data_dir := ""
var city: Node3D
var player: CharacterBody3D
var cam_rig: Node3D
var sun: DirectionalLight3D
var env: Environment
var hud: CanvasLayer
var quality := "ultra"
var test_mode := false

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	data_dir = _find_data()
	for a in args:
		if a.begins_with("--quality="): quality = a.substr(10)
		if a == "--test": test_mode = true
	Input.use_accumulated_input = false
	_inputs()
	_environment()
	city = preload("res://scripts/city.gd").new(); city.name = "City"; add_child(city)
	city.setup(data_dir, quality)
	player = preload("res://scripts/player.gd").new(); player.name = "Player"; add_child(player)
	cam_rig = preload("res://scripts/camera_rig.gd").new(); cam_rig.name = "CameraRig"; add_child(cam_rig)
	player.setup(data_dir, cam_rig)
	cam_rig.setup(player)
	hud = preload("res://scripts/hud.gd").new(); add_child(hud); hud.setup(self)
	var spawn := city.spawn_point()
	player.global_position = spawn
	city.focus = spawn
	if test_mode: add_child(preload("res://scripts/test_runner.gd").new())
	else: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _find_data() -> String:
	var cands := []
	var e := OS.get_environment("LUMEN_DATA")
	if e != "": cands.append(e)
	cands.append(OS.get_executable_path().get_base_dir() + "/data")
	cands.append(ProjectSettings.globalize_path("res://") + "../data")
	for c in cands:
		if FileAccess.file_exists(c + "/city.json"): return c
	push_error("city data not found in %s" % [cands])
	return cands[-1]

func _inputs() -> void:
	var keys := {
		"move_forward": [KEY_W, KEY_UP], "move_back": [KEY_S, KEY_DOWN], "move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"sprint": [KEY_SHIFT], "jump": [KEY_SPACE], "interact": [KEY_F, KEY_ENTER], "walk": [KEY_CTRL], "handbrake": [KEY_SPACE],
		"camera": [KEY_V], "pause": [KEY_ESCAPE], "horn": [KEY_H], "time_fwd": [KEY_T], "photo": [KEY_P],
	}
	for a in keys:
		if not InputMap.has_action(a): InputMap.add_action(a)
		for k in keys[a]:
			var ev := InputEventKey.new(); ev.physical_keycode = k; InputMap.action_add_event(a, ev)
	for pair in [["attack", MOUSE_BUTTON_LEFT], ["aim", MOUSE_BUTTON_RIGHT]]:
		if not InputMap.has_action(pair[0]): InputMap.add_action(pair[0])
		var mb := InputEventMouseButton.new(); mb.button_index = pair[1]; InputMap.action_add_event(pair[0], mb)

func _environment() -> void:
	var we := WorldEnvironment.new(); env = Environment.new(); we.environment = env; add_child(we)
	var sky := Sky.new(); var ps := PhysicalSkyMaterial.new()
	ps.rayleigh_coefficient = 2.0; ps.mie_coefficient = 0.005; ps.mie_eccentricity = 0.8; ps.turbidity = 8.0; ps.sun_disk_scale = 1.0; ps.ground_color = Color(0.25, 0.24, 0.22); ps.energy_multiplier = 1.0
	sky.sky_material = ps; sky.radiance_size = Sky.RADIANCE_SIZE_256; env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_sky_contribution = 1.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.0; env.tonemap_white = 6.0
	env.ssao_enabled = true; env.ssao_radius = 1.6; env.ssao_intensity = 2.2; env.ssao_power = 1.6; env.ssao_detail = 0.6
	env.ssil_enabled = quality == "ultra"; env.ssil_radius = 6.0; env.ssil_intensity = 0.8
	env.ssr_enabled = true; env.ssr_max_steps = 64; env.ssr_fade_in = 0.15; env.ssr_fade_out = 2.0; env.ssr_depth_tolerance = 0.4
	env.glow_enabled = true; env.glow_intensity = 0.45; env.glow_bloom = 0.04; env.glow_hdr_threshold = 1.2; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_DEPTH; env.fog_light_color = Color(0.72, 0.78, 0.86); env.fog_density = 0.0
	env.fog_depth_begin = 900.0; env.fog_depth_end = 9000.0; env.fog_depth_curve = 1.6; env.fog_aerial_perspective = 0.75; env.fog_sky_affect = 0.0
	env.volumetric_fog_enabled = quality == "ultra"; env.volumetric_fog_density = 0.0016; env.volumetric_fog_albedo = Color(0.85, 0.88, 0.92); env.volumetric_fog_length = 200.0; env.volumetric_fog_anisotropy = 0.5; env.volumetric_fog_sky_affect = 0.0
	env.sdfgi_enabled = false
	env.adjustment_enabled = true; env.adjustment_contrast = 1.06; env.adjustment_saturation = 1.04
	sun = DirectionalLight3D.new(); sun.name = "Sun"; add_child(sun)
	sun.light_energy = 2.6; sun.light_color = Color(1.0, 0.96, 0.9); sun.shadow_enabled = true; sun.light_angular_distance = 0.5
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS; sun.directional_shadow_max_distance = 600.0
	sun.directional_shadow_split_1 = 0.04; sun.directional_shadow_split_2 = 0.14; sun.directional_shadow_split_3 = 0.4; sun.directional_shadow_blend_splits = true
	sun.shadow_bias = 0.03; sun.shadow_normal_bias = 1.2
	set_time(15.5)

var hour := 15.5
func set_time(h: float) -> void:
	hour = fposmod(h, 24.0)
	# New York in summer: sunrise ~5:40, sunset ~20:20. Sun path for latitude 40.76 N.
	var day := (hour - 6.0) / 14.0 * PI
	var elev := sin(day) * deg_to_rad(68.0)
	var az := deg_to_rad(90.0 + (hour - 6.0) / 14.0 * 180.0)      # east -> south -> west
	var dir := Vector3(sin(az) * cos(elev), sin(elev), -cos(az) * cos(elev))
	sun.look_at_from_position(Vector3.ZERO, -dir, Vector3.UP if abs(dir.y) < 0.99 else Vector3.FORWARD)
	var dayk = clamp(sin(day) * 3.0, 0.0, 1.0)
	sun.light_energy = 2.6 * dayk
	sun.light_color = Color(1.0, 0.72 + 0.24 * clamp(elev * 3.0, 0.0, 1.0), 0.5 + 0.4 * clamp(elev * 3.0, 0.0, 1.0))
	sun.visible = dayk > 0.01
	var night = 1.0 - clamp(sin(day) * 4.0 + 0.3, 0.0, 1.0)
	if city: city.set_night(night)
	env.background_energy_multiplier = lerp(1.0, 0.05, night)
	env.ambient_light_energy = lerp(1.0, 0.25, night)

func _process(delta: float) -> void:
	if Input.is_action_pressed("time_fwd"): set_time(hour + delta * 2.0)
	if city and player: city.focus = player.global_position
	if Input.is_action_just_pressed("pause"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED else Input.MOUSE_MODE_CAPTURED
