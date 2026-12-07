extends Node
# Automatic pictures on the PC's graphics card: waits for the city, then frames a list of views and saves them as PNG.
# Run: godot --path game -- --test --shots=<dir>
var shots := []
var out := ""
var t := 0.0
var i := -1
var main: Node
func _ready() -> void:
	main = get_parent()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="): out = a.substr(8)
	if out == "": out = OS.get_user_data_dir() + "/shots"
	DirAccess.make_dir_recursive_absolute(out)
	# [name, camera pos, look at, hour]
	shots = [
		["times_square_street", Vector3(-6, 1.7, 22), Vector3(10, 12, -60), 15.5],
		["hero_close", null, null, 15.5],
		["midtown_aerial", Vector3(-600, 420, 900), Vector3(200, 60, -200), 16.5],
		["esb_from_street", Vector3(200, 2.0, 600), Vector3(260, 120, 900), 10.0],
		["hudson_cliffs", Vector3(-2600, 60, -800), Vector3(-3400, 30, -1400), 17.8],
		["avenue_dusk", Vector3(-400, 2, 300), Vector3(-200, 10, -100), 19.6],
		["night_skyline", Vector3(-3300, 80, 400), Vector3(0, 80, 0), 22.0],
		["car_close", null, null, 14.0],
	]
var cam: Camera3D
func _process(dt: float) -> void:
	if not main.placed: return
	t += dt
	if i == -1:
		if t < 4.0: return
		cam = Camera3D.new(); cam.far = 15000.0; cam.near = 0.1; add_child(cam); i = 0; t = 0.0; _frame()
		return
	if t > 2.5:
		var img := get_viewport().get_texture().get_image()
		img.save_png(out + "/" + shots[i][0] + ".png")
		print("SHOT ", shots[i][0], " fps=", Engine.get_frames_per_second())
		i += 1; t = 0.0
		if i >= shots.size(): print("SHOTS DONE"); get_tree().quit(); return
		_frame()
func _frame() -> void:
	var s = shots[i]
	main.set_time(s[3])
	var p = s[1]; var l = s[2]
	if s[0] == "hero_close":
		var h: Node3D = main.player; var f := Vector3(sin(h.yaw), 0, cos(h.yaw))
		p = h.global_position + f * 2.6 + Vector3(0.8, 1.5, 0); l = h.global_position + Vector3(0, 1.1, 0)
	if s[0] == "car_close":
		var vs = get_tree().get_nodes_in_group("vehicles")
		if vs.size():
			var v: Node3D = vs[0]; p = v.global_position + v.global_transform.basis.z * 5.0 + v.global_transform.basis.x * 3.0 + Vector3(0, 1.4, 0); l = v.global_position + Vector3(0, 0.6, 0)
		else: p = Vector3(0, 3, 10); l = Vector3.ZERO
	cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
	main.city.focus = p
