extends CanvasLayer
var lab: Label
var ammo: Label
var cross: Control
var main: Node
func setup(m: Node) -> void:
	main = m
	lab = Label.new(); lab.position = Vector2(20, 16); lab.add_theme_font_size_override("font_size", 16)
	lab.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8)); add_child(lab)
	ammo = Label.new(); ammo.add_theme_font_size_override("font_size", 30); ammo.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	ammo.anchor_left = 1.0; ammo.anchor_right = 1.0; ammo.anchor_top = 1.0; ammo.anchor_bottom = 1.0; ammo.offset_left = -220; ammo.offset_top = -70
	add_child(ammo)
	cross = Control.new(); cross.set_anchors_preset(Control.PRESET_FULL_RECT); cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cross.draw.connect(_draw_cross); add_child(cross)
func _process(_d: float) -> void:
	var c = main.city
	var s = "LUMEN CITY  ·  New York\n%02d:%02d   %d fps" % [int(main.hour), int(fmod(main.hour, 1.0) * 60), Engine.get_frames_per_second()]
	if c and not c.ready_all: s += "\nBuilding the city %d / %d" % [c.loaded, c.tiles.size()]
	s += "\nWASD move · Shift sprint · Ctrl walk · Space jump · F enter car · E web swing · 1 pistol · Right mouse aim · Left mouse fire · R reload · K weather · T time · Esc mouse"
	if main.weather: s = s.replace("New York", "New York  ·  " + main.weather.NAMES[main.weather.state])
	lab.text = s
	var w = main.player.weapon if main.player else null
	ammo.visible = w != null and w.drawn
	if w: ammo.text = "%d  /  %d" % [w.ammo, w.reserve] + ("   reloading" if w.reloading > 0.0 else "")
	cross.queue_redraw()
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
