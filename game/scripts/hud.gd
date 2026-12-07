extends CanvasLayer
var lab: Label
var main: Node
func setup(m: Node) -> void:
	main = m
	lab = Label.new(); lab.position = Vector2(20, 16); lab.add_theme_font_size_override("font_size", 16)
	lab.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8)); add_child(lab)
func _process(_d: float) -> void:
	var c = main.city
	var s := "LUMEN CITY  ·  New York\n%02d:%02d   %d fps" % [int(main.hour), int(fmod(main.hour, 1.0) * 60), Engine.get_frames_per_second()]
	if c and not c.ready_all: s += "\nBuilding the city %d / %d" % [c.loaded, c.tiles.size()]
	s += "\nWASD move · Shift sprint · Ctrl walk · Space jump · F enter car · T time · Esc mouse"
	lab.text = s
