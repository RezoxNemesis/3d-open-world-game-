extends Node3D
# Lumen City - New York. Sets up the world, the city, the player and the camera.

var data_dir = ""
var city: Node3D
var player: CharacterBody3D
var cam_rig: Node3D
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var env: Environment
var hud: CanvasLayer
var sky_mat: ShaderMaterial
var traffic: Node3D
var peds: Node3D
var focus_lock = false   # the test camera moves the streaming centre itself
var night_v = 0.0
var weather_k = 0.0
var inside = false
var wanted = 0               # stars: police come after Vikas
var wanted_t = 0.0           # seconds since the last crime
var bust_t = 0.0             # how long a cruiser has had him cornered
var interior: Node3D
var law: Node
var fire_escapes: Node3D
var doors: Node3D
var weather: Node3D
var audio: Node
func night_k() -> float: return night_v
func if_moon_off() -> void:
	if moon: moon.visible = false
var quality = "ultra"
var test_mode = false
var off = []      # --off=peds,traffic,audio,weapon,web,props,billboards (for finding what costs frame time)

func _ready() -> void:
	var args = OS.get_cmdline_user_args()
	data_dir = _find_data()
	for a in args:
		if a.begins_with("--quality="): quality = a.substr(10)
		if a == "--test": test_mode = true
		if a.begins_with("--off="): off = a.substr(6).split(",")
	# one copy at a time: two copies of the city on a 6 GB card overflow its memory and can freeze the whole PC
	if not _take_lock():
		OS.alert("Lumen City is already running.", "Lumen City"); get_tree().quit(); return
	Engine.max_fps = 0 if test_mode else 75          # no point drawing faster than the screen; keeps the card cool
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
	player.global_position = Vector3(0, 40, 0); city.focus = player.global_position
	if test_mode: add_child(preload("res://scripts/test_runner.gd").new())
	else: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _find_data() -> String:
	var cands = []
	var e = OS.get_environment("LUMEN_DATA")
	if e != "": cands.append(e)
	cands.append(OS.get_executable_path().get_base_dir() + "/data")
	cands.append(ProjectSettings.globalize_path("res://") + "../data")
	for c in cands:
		if FileAccess.file_exists(c + "/city.json"): return c
	push_error("city data not found in %s" % [cands])
	return cands[-1]

func _inputs() -> void:
	var keys = {
		"move_forward": [KEY_W, KEY_UP], "move_back": [KEY_S, KEY_DOWN], "move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"sprint": [KEY_SHIFT], "jump": [KEY_SPACE], "interact": [KEY_F, KEY_ENTER], "walk": [KEY_CTRL], "handbrake": [KEY_SPACE],
		"camera": [KEY_V], "reload": [KEY_R], "web": [KEY_E], "weather": [KEY_K], "map": [KEY_M], "weapon_toggle": [KEY_1], "weapon_2": [KEY_2], "pause": [KEY_ESCAPE], "horn": [KEY_H], "time_fwd": [KEY_T], "photo": [KEY_P],
	}
	for a in keys:
		if not InputMap.has_action(a): InputMap.add_action(a)
		for k in keys[a]:
			var ev = InputEventKey.new(); ev.physical_keycode = k; InputMap.action_add_event(a, ev)
	for pair in [["attack", MOUSE_BUTTON_LEFT], ["aim", MOUSE_BUTTON_RIGHT]]:
		if not InputMap.has_action(pair[0]): InputMap.add_action(pair[0])
		var mb = InputEventMouseButton.new(); mb.button_index = pair[1]; InputMap.action_add_event(pair[0], mb)

func _environment() -> void:
	var we = WorldEnvironment.new(); env = Environment.new(); we.environment = env; add_child(we)
	var sky = Sky.new(); sky_mat = ShaderMaterial.new(); sky_mat.shader = load("res://shaders/sky.gdshader")
	sky.sky_material = sky_mat; sky.radiance_size = Sky.RADIANCE_SIZE_256; env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_sky_contribution = 1.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.0; env.tonemap_white = 6.0
	env.ssao_enabled = true; env.ssao_radius = 1.6; env.ssao_intensity = 2.2; env.ssao_power = 1.6; env.ssao_detail = 0.6
	env.ssil_enabled = false; env.ssil_radius = 6.0; env.ssil_intensity = 0.8
	env.ssr_enabled = true; env.ssr_max_steps = 64; env.ssr_fade_in = 0.15; env.ssr_fade_out = 2.0; env.ssr_depth_tolerance = 0.4
	env.glow_enabled = true; env.glow_intensity = 0.45; env.glow_bloom = 0.04; env.glow_hdr_threshold = 1.2; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_DEPTH; env.fog_light_color = Color(0.72, 0.78, 0.86); env.fog_density = 0.0
	env.fog_depth_begin = 900.0; env.fog_depth_end = 9000.0; env.fog_depth_curve = 1.6; env.fog_aerial_perspective = 0.75; env.fog_sky_affect = 0.0
	env.volumetric_fog_enabled = quality == "ultra"; env.volumetric_fog_density = 0.0016; env.volumetric_fog_albedo = Color(0.85, 0.88, 0.92); env.volumetric_fog_length = 200.0; env.volumetric_fog_anisotropy = 0.5; env.volumetric_fog_sky_affect = 0.0
	env.sdfgi_enabled = false
	if quality == "cinematic":
		# real-time global illumination: light bouncing off streets and walls into the canyons (heavier)
		env.volumetric_fog_enabled = true
		env.sdfgi_enabled = true; env.sdfgi_cascades = 4; env.sdfgi_min_cell_size = 0.5; env.sdfgi_use_occlusion = true; env.sdfgi_energy = 1.0
		env.ssil_enabled = true
	env.adjustment_enabled = true; env.adjustment_contrast = 1.06; env.adjustment_saturation = 1.04
	sun = DirectionalLight3D.new(); sun.name = "Sun"; add_child(sun)
	sun.light_energy = 2.6; sun.light_color = Color(1.0, 0.96, 0.9); sun.shadow_enabled = true; sun.light_angular_distance = 0.5
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS; sun.directional_shadow_max_distance = 320.0
	sun.directional_shadow_split_1 = 0.04; sun.directional_shadow_split_2 = 0.14; sun.directional_shadow_split_3 = 0.4; sun.directional_shadow_blend_splits = true
	sun.shadow_bias = 0.03; sun.shadow_normal_bias = 1.2
	moon = DirectionalLight3D.new(); moon.name = "Moon"; add_child(moon); moon.light_color = Color(0.62, 0.72, 1.0); moon.light_energy = 0.0; moon.shadow_enabled = true
	moon.directional_shadow_max_distance = 300.0; moon.rotation = Vector3(deg_to_rad(-48), deg_to_rad(210), 0)
	set_time(15.5)

var hour = 15.5
func set_time(h: float) -> void:
	hour = fposmod(h, 24.0)
	# New York in summer: sunrise ~5:40, sunset ~20:20. Sun path for latitude 40.76 N.
	var day = (hour - 6.0) / 14.0 * PI
	var elev = sin(day) * deg_to_rad(68.0)
	var az = deg_to_rad(90.0 + (hour - 6.0) / 14.0 * 180.0)      # east -> south -> west
	var dir = Vector3(sin(az) * cos(elev), sin(elev), -cos(az) * cos(elev))
	sun.look_at_from_position(Vector3.ZERO, -dir, Vector3.UP if abs(dir.y) < 0.99 else Vector3.FORWARD)
	var dayk = clamp(sin(day) * 3.0, 0.0, 1.0)
	sun.light_energy = 2.6 * dayk * (1.0 - 0.8 * weather_k)
	sun.light_color = Color(1.0, 0.72 + 0.24 * clamp(elev * 3.0, 0.0, 1.0), 0.5 + 0.4 * clamp(elev * 3.0, 0.0, 1.0))
	sun.visible = dayk > 0.01
	var night = 1.0 - clamp(sin(day) * 4.0 + 0.3, 0.0, 1.0)
	night_v = night
	if city: city.set_night(night)
	env.background_energy_multiplier = 1.0
	if sky_mat: sky_mat.set_shader_parameter("night", night); sky_mat.set_shader_parameter("dusk", clamp(1.0 - abs(elev) * 6.0, 0.0, 1.0))
	env.ambient_light_energy = lerp(1.0, 0.75, night)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY if night < 0.5 else Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.3, 0.32, 0.4)
	env.tonemap_exposure = lerp(1.0, 1.8, night)
	if moon: moon.light_energy = 0.22 * night; moon.visible = night > 0.05
	# air colour through the day: hazy blue, golden at dusk, sodium-and-navy at night; a touch more contrast in daylight
	var dusk_k = clamp(1.0 - abs(elev) * 6.0, 0.0, 1.0) * (1.0 - night * 0.7)
	if not (weather and weather.cloud > 0.3):
		env.fog_light_color = Color(0.72, 0.78, 0.86).lerp(Color(0.95, 0.62, 0.42), dusk_k).lerp(Color(0.14, 0.15, 0.22), night)
	env.adjustment_enabled = true
	env.adjustment_saturation = lerp(1.08, 0.92, night) + dusk_k * 0.1
	env.adjustment_contrast = lerp(1.06, 1.0, night)
	if inside:
		sun.visible = false; if_moon_off()
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.3, 0.26, 0.22); env.ambient_light_energy = 0.5; env.tonemap_exposure = 1.0

var placed = false
func _place() -> void:
	# once the city is in and the ground near Times Square has collision: stand Vikas on it, and park cars on the street
	var space = get_world_3d().direct_space_state
	var q = PhysicsRayQueryParameters3D.create(Vector3(0, 300, 0), Vector3(0, -50, 0)); q.collision_mask = 1
	var hit = space.intersect_ray(q)
	if hit.is_empty(): return
	placed = true
	var spawn: Vector3 = _street_point(Vector3(0, 0, 0))
	player.global_position = spawn + Vector3(0, 0.05, 0); player.frozen = false
	cam_rig.global_position = spawn + Vector3(0, 1.6, 0)
	_spawn_cars(spawn)
	_spawn_boats()
	var harbor = preload("res://scripts/harbor.gd").new(); add_child(harbor); harbor.setup(data_dir, city.man)
	traffic = preload("res://scripts/traffic.gd").new(); add_child(traffic)
	if not "traffic" in off: traffic.setup(city, data_dir + "/vehicles")
	peds = preload("res://scripts/peds.gd").new(); add_child(peds)
	if not "peds" in off: peds.setup(city, data_dir, player.anim)
	var wpn = preload("res://scripts/weapon.gd").new(); player.add_child(wpn); wpn.setup(player, cam_rig, self, data_dir); player.weapon = wpn
	weather = preload("res://scripts/weather.gd").new(); add_child(weather); weather.setup(self)
	fire_escapes = preload("res://scripts/fire_escapes.gd").new(); add_child(fire_escapes); fire_escapes.setup(city)
	doors = preload("res://scripts/doors.gd").new(); add_child(doors); doors.setup(self, city)
	law = preload("res://scripts/law.gd").new(); add_child(law); law.setup(self, data_dir)
	interior = preload("res://scripts/interior.gd").new(); add_child(interior); interior.setup(self, data_dir)
	var wb = preload("res://scripts/web.gd").new(); player.add_child(wb); wb.setup(player, cam_rig); player.web = wb
	audio = preload("res://scripts/audio.gd").new(); audio.add_to_group("audio"); add_child(audio); audio.setup(self, data_dir + "/sfx")

func _street_point(around: Vector3) -> Vector3:
	# nearest open ground (sidewalk or road, not a roof) around a point: rays in a spiral, take the lowest hit
	var space = get_world_3d().direct_space_state; var best = Vector3.ZERO; var by = 1e9
	for r in range(0, 60, 4):
		for k in range(8):
			var a = k * TAU / 8.0; var p = around + Vector3(cos(a), 0, sin(a)) * r
			var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 400, 0), p + Vector3(0, -50, 0)); q.collision_mask = 1
			var h = space.intersect_ray(q)
			if not h.is_empty() and h.position.y < by and h.normal.y > 0.9: by = h.position.y; best = h.position
		if by < 20.0: return best
	return best

func _spawn_cars(at: Vector3) -> void:
	var vdir = data_dir + "/vehicles"
	if not FileAccess.file_exists(vdir + "/classic.json"): return
	var cols = [Color(0.95, 0.72, 0.05), Color(0.05, 0.05, 0.06), Color(0.75, 0.05, 0.05), Color(0.85, 0.86, 0.88), Color(0.08, 0.2, 0.45), Color(0.95, 0.72, 0.05), Color(0.3, 0.32, 0.34)]
	var lamps = []
	for it in city.man.props.lamp:
		var p = Vector3(float(it[0]), float(it[2]), -float(it[1]))
		if p.distance_to(at) < 140.0: lamps.append([p.distance_to(at), it])
	lamps.sort_custom(func(a, b): return a[0] < b[0])
	var n = 0
	for k in range(0, lamps.size(), 2):
		if n >= 10: break
		var it = lamps[k][1]
		var h = deg_to_rad(float(it[3]))
		var toward_road = Vector3(sin(h), 0, -cos(h))            # the lamp's arm direction (Blender heading -> game)
		var along = Vector3(-toward_road.z, 0, toward_road.x)
		var p = Vector3(float(it[0]), float(it[2]), -float(it[1])) + toward_road * 2.4 + along * 4.0
		var g = _ground_at(p)
		if g == null: continue
		var v = VehicleBody3D.new(); v.set_script(preload("res://scripts/vehicle.gd")); add_child(v); v.add_to_group("vehicles")
		var kinds = ["taxi", "sedan", "suv", "classic", "taxi", "food_truck", "van", "sedan"]
		var kind = kinds[n % kinds.size()]
		# --park=a,b: these vehicles take the first parking spots (Forge tests: a new build next to its raw output)
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--park="):
				var extra = a.substr(7).split(",")
				if n < extra.size(): kind = extra[n]
		if not FileAccess.file_exists(vdir + "/" + kind + ".json"): kind = "classic"
		v.build(vdir, kind, Color(0.98, 0.72, 0.02) if kind == "taxi" else cols[n % cols.size()])
		v.global_position = g + Vector3(0, 0.25, 0); v.look_at(v.global_position - along, Vector3.UP); v.rotate_object_local(Vector3.UP, PI)
		n += 1

# speedboats (OREZ Forge) moored just off the west and east shores, level with the player's latitude
var boats = []
func _spawn_boats() -> void:
	var bp = data_dir + "/props/speedboat.glb"
	if not FileAccess.file_exists(bp): return
	var pz = player.global_position.z if player else 0.0
	var px = player.global_position.x if player else 0.0
	var west = null; var east = null
	for r in city.man.get("roads", []):
		for q in r.pts:
			var p = Vector3(float(q[0]), 0.0, -float(q[1]))
			if absf(p.z - pz) > 600.0 or absf(p.x - px) > 2200.0: continue     # this island's shores, not the far side of the river
			if west == null or p.x < west.x: west = p
			if east == null or p.x > east.x: east = p
	for e in [[west, -1.0], [east, 1.0]]:
		if e[0] == null: continue
		var b = RigidBody3D.new(); b.set_script(preload("res://scripts/boat.gd")); add_child(b); b.add_to_group("vehicles"); b.add_to_group("boats")
		b.setup(self, bp, e[0] + Vector3(e[1] * 25.0, 0.0, 0.0), 0.0); b.settle_dir = Vector3(e[1], 0.0, 0.0)
		boats.append(b)

func _ground_at(p: Vector3):
	var space = get_world_3d().direct_space_state
	var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 6, 0), p + Vector3(0, -6, 0)); q.collision_mask = 1
	var h = space.intersect_ray(q)
	return null if h.is_empty() else h.position

func _process(delta: float) -> void:
	if city == null: return
	if not placed and city.ready_all: _place()
	if wanted > 0 and player and traffic and "cars" in traffic:
		var cornered = false
		var pp: Vector3 = player.in_vehicle.global_position if player.in_vehicle else player.global_position
		var slow = (player.in_vehicle.linear_velocity.length() if player.in_vehicle else player.speed) < 1.5
		for c in traffic.cars:
			if c.get("pursue", false) and is_instance_valid(c.body) and c.body.global_position.distance_to(pp) < 8.0: cornered = true
		bust_t = bust_t + delta if cornered and slow else max(0.0, bust_t - delta * 2.0)
		if bust_t > 3.0: _busted()
	if Input.is_action_pressed("time_fwd"): set_time(hour + delta * 2.0)
	elif weather and abs(weather_k - weather.cloud) > 0.0: weather_k = weather.cloud; set_time(hour)
	_vram_guard(delta)
	if city and player:
		city.anchor = player.global_position
		if not focus_lock: city.focus = player.global_position
	if Input.is_action_just_pressed("pause"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED else Input.MOUSE_MODE_CAPTURED

func crime(type, pos := Vector3.ZERO) -> void:
	# kept for old callers: everything goes through the law (witnesses, 911 calls, officers who see it)
	if law: law.crime(type if type is String else ("murder" if int(type) >= 2 else "gunshot"), pos if pos != Vector3.ZERO else player.global_position)

func _busted() -> void:
	# caught: the screen says so, the stars go, the guns are taken, and he is let go on the sidewalk nearby
	bust_t = 0.0; wanted = 0
	if law: law.clear_all()
	if player.in_vehicle: player._toggle_vehicle()
	if player.weapon:
		for k in player.weapon.arsenal: player.weapon.arsenal[k].reserve = 0
		player.weapon.reserve = 0; player.weapon.drawn = false
	hud.flash_message("BUSTED", Color(0.4, 0.6, 1.0))

var lock_f: FileAccess
func _take_lock() -> bool:
	var p = OS.get_user_data_dir() + "/running.lock"
	if FileAccess.file_exists(p):
		var pid = FileAccess.get_file_as_string(p).strip_edges().to_int()
		if pid > 0 and pid != OS.get_process_id() and DirAccess.dir_exists_absolute("/proc/%d" % pid):
			var cmd = FileAccess.get_file_as_string("/proc/%d/cmdline" % pid)
			if "LumenCity" in cmd: return false
	lock_f = FileAccess.open(p, FileAccess.WRITE); lock_f.store_string(str(OS.get_process_id())); lock_f.flush()
	return true

func _exit_tree() -> void:
	var p = OS.get_user_data_dir() + "/running.lock"
	if FileAccess.file_exists(p): DirAccess.remove_absolute(p)

# Closing the window: release the lock and leave at once. Tearing down a whole streamed city node by node took seconds and
# ended in a heap error inside the renderer's teardown (a crash and a core dump on every quit); there is nothing to save.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: fast_quit()

func fast_quit() -> void:
	var p = OS.get_user_data_dir() + "/running.lock"
	if FileAccess.file_exists(p): DirAccess.remove_absolute(p)
	OS.kill(OS.get_process_id())

# video memory guard: if the card gets close to full, step the heaviest settings down before it can stall the PC
var vram_t = 0.0
var vram_level = 0
func _vram_guard(dt: float) -> void:
	vram_t += dt
	if vram_t < 2.0: return
	vram_t = 0.0
	var used = Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0
	# full New York streams: the first step is simply a smaller ring of loaded tiles (the far skyline covers the rest)
	if used > 3900.0 and city.STREAM_R > 1400.0:
		city.STREAM_R = 1400.0; city.UNLOAD_R = 1800.0; push_warning("VRAM %d MB: smaller streaming ring" % used)
	if used > 4300.0 and vram_level == 0:
		vram_level = 1; env.volumetric_fog_enabled = false; env.sdfgi_enabled = false; env.ssil_enabled = false
		RenderingServer.directional_shadow_atlas_set_size(2048, true); push_warning("VRAM %d MB: lighter settings" % used)
	elif used > 4800.0 and vram_level == 1:
		vram_level = 2; env.ssr_enabled = false; env.ssao_enabled = false
		if peds: peds.MAX = 25
		get_viewport().scaling_3d_scale = 0.8; push_warning("VRAM %d MB: lower resolution" % used)
