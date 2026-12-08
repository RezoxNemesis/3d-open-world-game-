extends CanvasLayer
var lab: Label
var ammo: Label
var cross: Control
var main: Node
var mini: TextureRect
var mini_mat: ShaderMaterial
var big: TextureRect
var mapinfo = {}
var marks: Control
var speedo: Label
var stars: Label
var big_msg: Label
var msg_t = 0.0
var hurt: ColorRect
var hp_bar: ColorRect
func setup(m: Node) -> void:
	main = m
	lab = Label.new(); lab.position = Vector2(20, 16); lab.add_theme_font_size_override("font_size", 16)
	lab.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8)); add_child(lab)
	ammo = Label.new(); ammo.add_theme_font_size_override("font_size", 30); ammo.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	ammo.anchor_left = 1.0; ammo.anchor_right = 1.0; ammo.anchor_top = 1.0; ammo.anchor_bottom = 1.0; ammo.offset_left = -330; ammo.offset_top = -70
	add_child(ammo)
	speedo = Label.new(); speedo.add_theme_font_size_override("font_size", 44); speedo.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	speedo.anchor_left = 1.0; speedo.anchor_right = 1.0; speedo.anchor_top = 1.0; speedo.anchor_bottom = 1.0; speedo.offset_left = -260; speedo.offset_top = -120
	add_child(speedo)
	stars = Label.new(); stars.add_theme_font_size_override("font_size", 34); stars.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	stars.anchor_left = 1.0; stars.anchor_right = 1.0; stars.offset_left = -260; stars.offset_top = 18; stars.add_theme_color_override("font_color", Color(1.0, 0.85, 0.3))
	add_child(stars)
	big_msg = Label.new(); big_msg.add_theme_font_size_override("font_size", 96); big_msg.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	big_msg.add_theme_constant_override("shadow_offset_x", 4); big_msg.add_theme_constant_override("shadow_offset_y", 4)
	big_msg.set_anchors_preset(Control.PRESET_CENTER); big_msg.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; big_msg.offset_left = -400; big_msg.offset_right = 400; big_msg.offset_top = -160
	big_msg.visible = false; add_child(big_msg)
	# red at the screen edges when hurt
	hurt = ColorRect.new(); hurt.set_anchors_preset(Control.PRESET_FULL_RECT); hurt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sm = ShaderMaterial.new(); var sh = Shader.new()
	sh.code = "shader_type canvas_item; uniform float k = 0.0; void fragment(){ vec2 p = UV - 0.5; float v = smoothstep(0.25, 0.75, length(p * vec2(1.2, 1.0)) * 1.3); COLOR = vec4(0.55, 0.0, 0.0, v * k); }"
	sm.shader = sh; hurt.material = sm; add_child(hurt)
	hp_bar = ColorRect.new(); hp_bar.color = Color(0.3, 0.85, 0.35, 0.85); hp_bar.anchor_top = 1.0; hp_bar.anchor_bottom = 1.0
	hp_bar.offset_left = 28; hp_bar.offset_top = -22; hp_bar.offset_right = 268; hp_bar.offset_bottom = -16; add_child(hp_bar)
	cross = Control.new(); cross.set_anchors_preset(Control.PRESET_FULL_RECT); cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cross.draw.connect(_draw_cross); add_child(cross)
	_map_setup()
func _process(_d: float) -> void:
	var c = main.city
	var s = "LUMEN CITY  ·  New York\n%02d:%02d   %d fps" % [int(main.hour), int(fmod(main.hour, 1.0) * 60), Engine.get_frames_per_second()]
	if c and not c.ready_all: s += "\nBuilding the city %d / %d" % [c.loaded, max(1, c.target)]
	s += "\nWASD move · Shift sprint · Ctrl walk · Space jump · F enter car · E web swing · 1 pistol · 2 rifle · Right mouse aim · Left mouse fire · R reload · M map · K weather · T time · Esc mouse"
	if main.weather: s = s.replace("New York", "New York  ·  " + main.weather.NAMES[main.weather.state])
	lab.text = s
	var w = main.player.weapon if main.player else null
	ammo.visible = w != null and w.drawn
	if w: ammo.text = ("RIFLE   " if w.current == "rifle" else "PISTOL   ") + "%d  /  %d" % [w.ammo, w.reserve] + ("   reloading" if w.reloading > 0.0 else "")
	cross.queue_redraw()
	if main.player:
		var hp = main.player.health / 100.0
		hp_bar.offset_right = 28 + 240.0 * hp; hp_bar.color = Color(0.3, 0.85, 0.35, 0.85) if hp > 0.35 else Color(0.9, 0.2, 0.15, 0.9)
		(hurt.material as ShaderMaterial).set_shader_parameter("k", clamp((1.0 - hp) * 1.2 - 0.2, 0.0, 0.9) + (0.4 if main.player.hurt_t < 0.25 else 0.0))
	if msg_t > 0.0:
		msg_t -= _d; big_msg.modulate.a = clamp(msg_t, 0.0, 1.0); big_msg.visible = msg_t > 0.0
	stars.text = "★".repeat(main.wanted) + "☆".repeat(5 - main.wanted) if main.wanted > 0 else ""
	if main.wanted > 0 and fmod(Time.get_ticks_msec() / 1000.0, 0.8) < 0.25 and main.wanted_t < 3.0: stars.modulate.a = 0.3
	else: stars.modulate.a = 1.0
	var v = main.player.in_vehicle if main.player else null
	speedo.visible = v != null
	if v: speedo.text = "%d km/h\n%s  %d rpm" % [int(v.speed_kmh()), ("R" if v.forward_speed() < -0.5 else str(v.gear)), int(v.rpm)]
func _draw_cross() -> void:
	var w = main.player.weapon if main.player else null
	if w == null or not w.drawn or w.weight < 0.5: return
	var c = cross.size * 0.5
	var g = 6.0 + w.spread * 900.0
	var col = Color(1, 1, 1, 0.9); var sh = Color(0, 0, 0, 0.6)
	for d in [Vector2(1, 0), Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)]:
		cross.draw_line(c + d * g + Vector2(1, 1), c + d * (g + 9.0) + Vector2(1, 1), sh, 3.0)
		cross.draw_line(c + d * g, c + d * (g + 9.0), col, 2.0)
	cross.draw_circle(c, 1.6, col)
	if w.hit_marker > 0.0:
		for d in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			cross.draw_line(c + d * 7.0, c + d * 14.0, Color(1, 0.3, 0.2), 2.5)

func _map_setup() -> void:
	var c = main.city
	if c == null or not c.man.has("map"): return
	mapinfo = c.man.map
	var p = c.data_dir + "/" + String(mapinfo.file)
	if not FileAccess.file_exists(p): return
	var img = Image.load_from_file(p)
	if img == null: return
	img.generate_mipmaps()
	var tex = ImageTexture.create_from_image(img)
	mini_mat = ShaderMaterial.new(); mini_mat.shader = load("res://shaders/minimap.gdshader")
	mini_mat.set_shader_parameter("map", tex); mini_mat.set_shader_parameter("aspect", float(mapinfo.w) / float(mapinfo.h))
	mini = TextureRect.new(); mini.texture = tex; mini.material = mini_mat; mini.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	mini.anchor_top = 1.0; mini.anchor_bottom = 1.0; mini.offset_left = 28; mini.offset_top = -268; mini.offset_right = 268; mini.offset_bottom = -28
	add_child(mini)
	big = TextureRect.new(); big.texture = tex; big.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; big.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	big.set_anchors_preset(Control.PRESET_FULL_RECT); big.offset_left = 80; big.offset_right = -80; big.offset_top = 80; big.offset_bottom = -80
	big.modulate = Color(1, 1, 1, 0.95); big.visible = false; add_child(big)
	marks = Control.new(); marks.set_anchors_preset(Control.PRESET_FULL_RECT); marks.mouse_filter = Control.MOUSE_FILTER_IGNORE; marks.draw.connect(_draw_marks); add_child(marks)

func _map_uv(g: Vector3) -> Vector2:
	return Vector2((g.x - float(mapinfo.x0)) / float(mapinfo.mpp) / float(mapinfo.w), (float(mapinfo.y1) + g.z) / float(mapinfo.mpp) / float(mapinfo.h))

func _physics_process(_d: float) -> void:
	if mini == null or main.player == null: return
	if Input.is_action_just_pressed("map"): big.visible = not big.visible
	var pp: Vector3 = main.player.global_position
	if main.player.in_vehicle: pp = main.player.in_vehicle.global_position
	mini_mat.set_shader_parameter("center", _map_uv(pp))
	var spd = main.player.in_vehicle.linear_velocity.length() if main.player.in_vehicle else main.player.speed
	mini_mat.set_shader_parameter("radius", lerp(140.0, 320.0, clamp(spd / 25.0, 0.0, 1.0)) / float(mapinfo.mpp) / float(mapinfo.w))
	mini_mat.set_shader_parameter("rot", -main.cam_rig.yaw)
	marks.queue_redraw()

func _draw_marks() -> void:
	if mini == null: return
	var yaw = main.player.yaw
	var cam_yaw = main.cam_rig.yaw
	# the player arrow in the middle of the minimap, pointing where he faces relative to the camera
	var c = mini.get_global_rect().get_center()
	var a = yaw - cam_yaw + PI
	var f = Vector2(sin(a), -cos(a)) * -1.0
	var r = Vector2(-f.y, f.x)
	marks.draw_colored_polygon(PackedVector2Array([c + f * 11, c - f * 7 + r * 7, c - f * 3, c - f * 7 - r * 7]), Color(1.0, 0.85, 0.25))
	# north marker on the rim
	var n = Vector2(sin(cam_yaw), -cos(cam_yaw)) * -1.0
	marks.draw_string(ThemeDB.fallback_font, c + Vector2(n.x, n.y) * 108 - Vector2(5, -6), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.9))
	if big.visible:
		var rect = big.get_global_rect()
		var tw = float(mapinfo.w); var th = float(mapinfo.h)
		var k = min(rect.size.x / tw, rect.size.y / th)
		var o = rect.position + (rect.size - Vector2(tw, th) * k) * 0.5
		var pp: Vector3 = main.player.global_position
		var uv = _map_uv(pp)
		var at = o + Vector2(uv.x * tw, uv.y * th) * k
		marks.draw_circle(at, 7.0, Color(1.0, 0.85, 0.25)); marks.draw_arc(at, 11.0, 0, TAU, 24, Color(0, 0, 0, 0.7), 2.0)
		# boats moored off the shores: a small blue hull so they can be found
		for b in get_tree().get_nodes_in_group("boats"):
			var bu = _map_uv(b.global_position); var bat = o + Vector2(bu.x * tw, bu.y * th) * k
			marks.draw_colored_polygon(PackedVector2Array([bat + Vector2(0, -9), bat + Vector2(5, 3), bat + Vector2(0, 7), bat + Vector2(-5, 3)]), Color(0.3, 0.75, 1.0))
			marks.draw_string(ThemeDB.fallback_font, bat + Vector2(8, 5), "Boat", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(0.8, 0.95, 1.0))

func flash_message(t: String, c: Color) -> void:
	big_msg.text = t; big_msg.add_theme_color_override("font_color", c); msg_t = 4.0; big_msg.visible = true
