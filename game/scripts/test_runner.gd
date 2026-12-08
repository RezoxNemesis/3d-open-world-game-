extends Node
# Automatic pictures on the PC's graphics card: waits for the city, then frames a list of views and saves them as PNG.
# Run: godot --path game -- --test --shots=<dir>
var shots = []
var out = ""
var t = 0.0
var i = -1
var main: Node
var only = []
var dbg = ""
var forge_car = "food_truck"     # --forgecar=<name>: which Forge vehicle the food_truck / food_truck_in shots look at
func _ready() -> void:
	main = get_parent(); main.focus_lock = true
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="): out = a.substr(8)
		if a.begins_with("--only="): only = a.substr(7).split(",")
		if a.begins_with("--forgecar="): forge_car = a.substr(11)
	if out == "": out = OS.get_user_data_dir() + "/shots"
	DirAccess.make_dir_recursive_absolute(out)
	if FileAccess.file_exists(out + "/stats.txt"): DirAccess.remove_absolute(out + "/stats.txt")
	# [name, camera pos, look at, hour]
	# [name, camera (x, metres above the ground there, z), look at (x, metres above ground, z), hour]
	shots = [
		["times_square_street", Vector3(-6, 1.7, 30), Vector3(20, 14, -80), 15.5],
		["hero_close", null, null, 15.5],
		["ped_close", null, null, 15.5],
		["forge_ped", null, null, 15.5],
		["hotdog_cart", null, null, 13.0],
		["midtown_aerial", Vector3(-700, 380, 900), Vector3(150, 40, -200), 16.5],
		["esb_from_street", Vector3(560, 1.8, 760), Vector3(380, 140, 620), 10.0],
		["hudson_cliffs", Vector3(-2500, 40, -600), Vector3(-3300, 30, -1300), 17.8],
		["avenue_dusk", Vector3(-300, 1.8, 250), Vector3(-160, 12, -120), 19.6],
		["night_skyline", Vector3(-3200, 70, 300), Vector3(0, 90, 0), 22.0],
		["car_close", null, null, 14.0],
		["car_rig", null, null, 20.6],
		["food_truck", null, null, 14.0],
		["food_truck_in", null, null, 14.0],
		["forge_door", null, null, 14.0],
		["forge_front", null, null, 14.0],
		["forge_rear", null, null, 14.0],
		["forge_engine", null, null, 14.0],
		["hero_walk", null, null, 11.0],
		["drive", null, null, 12.0],
		["boat", null, null, 17.5, 9.0],
		["aim_fire", null, null, 17.5],
		["shoot_ped", null, null, 17.0],
		["rifle_fire", null, null, 17.2],
		["web_swing", null, null, 16.0],
		["rain_street", Vector3(-6, 1.7, 30), Vector3(20, 10, -80), 18.5],
		["rain_night", Vector3(-300, 1.8, 250), Vector3(-160, 8, -120), 21.5],
		["map", null, null, 12.0],
		["police_chase", null, null, 21.0, 10.5],
		["fire_escape", null, null, 16.5, 7.0],
		["door_walk", null, null, 16.0, 5.5],
		["stairs", null, null, 16.0, 8.0],
		["door_kick", null, null, 16.0, 6.0],
		["lab", null, null, 22.0],
		["street_awnings", Vector3(-300, 1.7, 250), Vector3(-200, 4, 140), 10.5],
		["tree_near", null, null, 15.5, 12.0],
		["tree_inside", null, null, 15.5, 20.0],
		["stream_drive", Vector3(0, 60, 0), Vector3(0, 40, -200), 13.0, 75.0],
		["soak", Vector3(0, 60, 0), Vector3(0, 40, -200), 13.0, 300.0],
		# full New York: downtown, the harbour, the bridges, Central Park
		["wtc_street", Vector3(-2160, 1.8, 4790), Vector3(-2353, 220, 5025), 11.0],
		["statue_liberty", Vector3(-4650, 25, 7300), Vector3(-4979, 45, 7634), 16.0],
		["brooklyn_bridge", Vector3(-1305, 30, 6377), Vector3(-907, 45, 5801), 17.0],
		["lower_aerial", Vector3(-1500, 420, 8600), Vector3(-2000, 60, 4600), 16.5, 6.0],
		["central_park", Vector3(900, 320, -1100), Vector3(2300, 0, -3700), 14.0],
		["uptown_aerial", Vector3(2500, 600, -6000), Vector3(-500, 50, 2000), 17.0, 6.0],
	]
var cam: Camera3D
var fd0 = 0
var sd_n = 0; var sd_max = 0.0; var sd_50 = 0; var sd_100 = 0
func _filter():
	if only.is_empty(): return
	var keep = []
	for s in shots:
		if s[0] in only: keep.append(s)
	shots = keep
func _process(dt: float) -> void:
	if not main.placed: return
	t += dt
	if i == -1:
		if t < 4.0: return
		_filter()
		cam = Camera3D.new(); cam.far = 15000.0; cam.near = 0.1; add_child(cam); i = 0; t = 0.0; _frame()
		return
	if shots[i][0] == "stream_drive" or shots[i][0] == "soak":
		# a fast run across the city (60 m/s, low over the streets: tiles load ahead and unload behind, the way driving
		# does) measuring every frame: the worst frame and how many took over 50 / 100 ms
		var route = [Vector3(0, 0, 0), Vector3(-900, 0, 3800), Vector3(-2000, 0, 5200), Vector3(-1200, 0, 1000), Vector3(1800, 0, -2600)]
		var soak = shots[i][0] == "soak"
		if soak: route = [Vector3(0, 0, 0), Vector3(-900, 0, 3800), Vector3(-2000, 0, 5200), Vector3(-1200, 0, 1000), Vector3(1800, 0, -2600), Vector3(3200, 0, -9000), Vector3(0, 0, 0)]
		var dist = t * (35.0 if soak else 60.0); var p = route[0]; var acc = 0.0
		for k in route.size() - 1:
			var L = route[k].distance_to(route[k + 1])
			if dist <= acc + L: p = route[k].lerp(route[k + 1], (dist - acc) / L); break
			acc += L; p = route[k + 1]
		main.player.global_position = p + Vector3(0, 60, 0); main.player.velocity = Vector3.ZERO
		cam.global_position = p + Vector3(0, 60, 0); cam.look_at(p + Vector3(0, 30, -150) + (p - cam.global_position) * 0.0, Vector3.UP); cam.current = true
		main.city.focus = p
		if t > 1.0:
			sd_n += 1; sd_max = max(sd_max, dt)
			if dt > 0.05: sd_50 += 1
			if dt > 0.1: sd_100 += 1
		if soak and int(t / 30.0) != int((t - dt) / 30.0):
			print("SOAK t=%d fps=%d worst=%.0fms over100=%d loaded=%d vram=%dMB mem=%dMB nodes=%d" % [int(t), Engine.get_frames_per_second(), sd_max * 1000.0, sd_100, main.city.loaded, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576, OS.get_static_memory_usage() / 1048576, Performance.get_monitor(Performance.OBJECT_NODE_COUNT)])
		if t > shots[i][4] - 0.05:
			dbg = "frames=%d worst=%.0fms over50=%d over100=%d loaded=%d vram=%dMB" % [sd_n, sd_max * 1000.0, sd_50, sd_100, main.city.loaded, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576]
			print("STREAMTEST ", dbg)
	if t > (shots[i][4] if shots[i].size() > 4 else 2.5):
		var img = get_viewport().get_texture().get_image()
		img.save_png(out + "/" + shots[i][0] + ".png")
		var line = "SHOT %s proc=%.1fms phys=%.1fms nav=%d fps=%d draws=%d prims=%d objs=%d peds=%d cars=%d" % [shots[i][0], Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0, Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS), Engine.get_frames_per_second(), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME), main.peds.walkers.size() if main.peds else -1, main.traffic.cars.size() if main.traffic and "cars" in main.traffic else -1]
		line += " vram=%dMB tex=%dMB buf=%dMB ram=%dMB" % [Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576, Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576, Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1048576, Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576]
		if main.traffic and "cars" in main.traffic:
			var np = 0
			for c in main.traffic.cars: np += 1 if c.get("pursue", false) else 0
			line += " wanted=%d pursuing=%d" % [main.wanted, np]
		if main.player and main.player.web: line += " web_active=%s anchor=%s" % [main.player.web.active, main.player.web.anchor]
		if main.player and main.player.weapon: line += " gun=%s ikw=%.2f" % [main.player.weapon.gun.global_position, main.player.weapon.ik.weight if main.player.weapon.ik else -1.0]
		if main.peds and main.peds.get("t_us") != null: line += " peds_us=%d spawn_us=%d spawned=%d frame_ms=%.1f" % [main.peds.t_us, main.peds.spawn_us, main.peds.n_spawned, 1000.0 / max(1.0, Engine.get_frames_per_second())]
		if shots[i][0].begins_with("tree_"): dbg += " frames_during=%d" % (Engine.get_frames_drawn() - fd0); print("TREETEST ", shots[i][0], " ", dbg)
		if dbg != "": line += " DBG " + dbg; dbg = ""
		var sf = FileAccess.open(out + "/stats.txt", FileAccess.READ_WRITE if FileAccess.file_exists(out + "/stats.txt") else FileAccess.WRITE); sf.seek_end(); sf.store_line(line); sf.close()
		print("SHOT ", shots[i][0], " fps=", Engine.get_frames_per_second(), " draws=", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " prims=", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " objs=", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME))
		i += 1; t = 0.0
		if i >= shots.size():
			print("SHOTS DONE")
			# leave the way the window close does: tearing the streamed city down node by node ends in a heap error
			# inside the renderer (a core dump after every test run); everything is already written
			if main.has_method("fast_quit"): main.fast_quit()
			else: get_tree().quit()
			return
		_frame()
func _face(dir: Vector3) -> void:
	main.player.yaw = atan2(dir.x, dir.z); main.player.velocity = Vector3.ZERO
	if main.player.cam: main.player.cam.yaw = atan2(-dir.x, -dir.z)      # forward input is relative to the camera rig

func _frame() -> void:
	var s = shots[i]
	main.set_time(s[3])
	main.city.focus = Vector3(s[1].x, 0, s[1].z) if s[1] != null else main.player.global_position
	await get_tree().physics_frame; await get_tree().physics_frame
	var p = s[1]; var l = s[2]
	if s[0] == "tree_near" or s[0] == "tree_inside":
		# the street tree nearest the player: from 3 m, and with the camera inside its crown (where the game froze)
		var bt = null; var bdt = 1e9
		for it in main.city.man.props.get("tree", []):
			var q = Vector3(float(it[0]), float(it[2]), -float(it[1]))
			var dd = q.distance_to(main.player.global_position)
			if dd < bdt: bdt = dd; bt = q
		if bt:
			main.city.focus = bt
			if s[0] == "tree_near": cam.global_position = bt + Vector3(3.0, 2.0, 1.5); cam.look_at(bt + Vector3(0, 3.5, 0), Vector3.UP)
			else: cam.global_position = bt + Vector3(0.6, 5.0, 0.3); cam.look_at(bt + Vector3(4.0, 5.5, 2.0), Vector3.UP)
			cam.current = true
			fd0 = Engine.get_frames_drawn()
			dbg = "tree at %s dist=%.0f" % [bt, bdt]
		return
	if s[0] == "forge_ped":
		# the nearest pedestrian made by OREZ Forge, seen from the front-side
		var best = null; var bd = 1e9
		for w in main.peds.walkers:
			if not String(main.peds.files[w.get("kind", 0)]).begins_with("forge_"): continue
			var dd = w.node.global_position.distance_to(main.player.global_position)
			if dd < bd: bd = dd; best = w
		if best:
			var n: Node3D = best.node; var f3 = n.global_transform.basis.z; var r3 = n.global_transform.basis.x     # people face +Z
			cam.global_position = n.global_position + f3 * 2.6 + r3 * 1.4 + Vector3(0, 1.5, 0); cam.look_at(n.global_position + Vector3(0, 1.0, 0), Vector3.UP); cam.current = true
			main.city.focus = n.global_position
			dbg = "forge_ped file=%s dist=%.0f anim=%s" % [main.peds.files[best.kind], bd, best.aps[best.cur].current_animation]
		else: dbg = "forge_ped none"
		return
	if s[0] == "hotdog_cart":
		# the food cart nearest the player (OREZ Forge prop), seen from its serving side
		var bc = null; var bd2 = 1e9
		for it in main.city.man.props.get("hotdog_cart", []):
			var q = Vector3(float(it[0]), float(it[2]), -float(it[1]))
			var dd = q.distance_to(main.player.global_position)
			if dd < bd2: bd2 = dd; bc = [q, deg_to_rad(float(it[3]))]
		if bc:
			var fwd = Basis(Vector3.UP, -bc[1]) * Vector3(0, 0, -1)
			main.player.global_position = bc[0] + fwd * 6.0 + Vector3(0, 0.5, 0)
			await get_tree().physics_frame
			cam.global_position = bc[0] + fwd * 4.2 + Basis(Vector3.UP, -bc[1]) * Vector3(1.8, 0, 0) + Vector3(0, 1.7, 0); cam.look_at(bc[0] + Vector3(0, 1.0, 0), Vector3.UP); cam.current = true
			main.city.focus = bc[0]
			dbg = "cart at %s dist=%.0f" % [bc[0], bd2]
		else: dbg = "no carts"
		return
	if s[0] == "ped_close":
		# side view of the nearest walking woman (to judge her walk)
		var best = null; var bd = 1e9
		for w in main.peds.walkers:
			var k = main.peds.people.find(null)
			var dd = w.node.global_position.distance_to(main.player.global_position)
			if dd < bd and w.pause <= 0.0 and w.get("female", false): bd = dd; best = w
		if best == null and main.peds.walkers.size(): best = main.peds.walkers[0]
		if best:
			var n: Node3D = best.node; var f3 = -n.global_transform.basis.z; var r3 = n.global_transform.basis.x
			p = n.global_position + r3 * 3.2 + f3 * 0.6 + Vector3(0, 1.1, 0); l = n.global_position + Vector3(0, 0.95, 0)
			cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
			main.city.focus = n.global_position
			var sk = main.player._find_skel(n)
			if sk:
				var ri = sk.find_bone("root")
				dbg = "ped node=%s skel=%s root_pose=%s anim=%s vis=%s" % [n.global_position, sk.global_position, sk.get_bone_global_pose(ri).origin if ri >= 0 else Vector3.ZERO, best.aps[best.cur].current_animation, n.visible]
		return
	if s[0] == "hero_close":
		var h: Node3D = main.player; var f = Vector3(sin(h.yaw), 0, cos(h.yaw))
		p = h.global_position + f * 2.6 + Vector3(0.8, 1.5, 0); l = h.global_position + Vector3(0, 1.1, 0)
	if s[0] == "hero_walk":
		Input.action_press("move_forward"); Input.action_press("sprint")
		await get_tree().create_timer(1.6).timeout
		var h2: Node3D = main.player; var f2 = Vector3(sin(h2.yaw), 0, cos(h2.yaw)); var r2 = Vector3(cos(h2.yaw), 0, -sin(h2.yaw))
		p = h2.global_position + f2 * 1.0 + r2 * 3.4 + Vector3(0, 1.1, 0); l = h2.global_position + Vector3(0, 0.95, 0)
		Input.action_release("move_forward"); Input.action_release("sprint")
		cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true; return
	if s[0] == "aim_fire":
		var pl2 = main.player
		if pl2.in_vehicle: pl2._toggle_vehicle()
		main.cam_rig.camera.current = true; main.cam_rig.yaw = pl2.yaw + PI + 0.4; main.cam_rig.pitch = -0.05
		Input.action_press("aim")
		await get_tree().create_timer(1.0).timeout
		for k in 5:
			pl2.weapon.cool = 0.0; pl2.weapon._fire(); await get_tree().create_timer(0.18).timeout
		pl2.weapon._fire()
		await get_tree().create_timer(0.02).timeout
		return
	if s[0] == "rain_street" and main.weather:
		main.weather.state = 3; main.weather.rain = 1.0; main.weather.cloud = 1.0
	if s[0] == "shoot_ped":
		var pl5 = main.player
		var best = null; var bd = 40.0
		for w in main.peds.walkers:
			var dd = w.node.global_position.distance_to(pl5.global_position)
			if dd > 6.0 and dd < bd and not w.get("dead", false): bd = dd; best = w
		Input.action_press("aim"); pl5.weapon.drawn = true
		if best:
			for k in 40:
				var tp = best.node.global_position + Vector3(0, 1.2, 0)
				var c5 = get_viewport().get_camera_3d().global_position
				var dv = tp - c5
				main.cam_rig.yaw = atan2(-dv.x, -dv.z); main.cam_rig.pitch = atan2(dv.y, Vector2(dv.x, dv.z).length())
				await get_tree().physics_frame
			pl5.weapon.cool = 0.0; pl5.weapon._fire()
			await get_tree().create_timer(0.25).timeout
			pl5.weapon.cool = 0.0; pl5.weapon._fire()
		return
	if s[0] == "rifle_fire":
		var pr = main.player
		pr.weapon._switch("rifle"); Input.action_press("aim"); main.cam_rig.camera.current = true
		await get_tree().create_timer(0.9).timeout
		for k in 6:
			pr.weapon.cool = 0.0; pr.weapon._fire(); await get_tree().create_timer(0.08).timeout
		return
	if s[0] == "police_chase":
		if main.hud.big: main.hud.big.visible = false
		Input.action_release("web"); main.player.web.active = false; main.player.web.airborne = false
		main.law.heat = 3.0; main.law.seen_t = 0.0; main.law.last_seen = main.player.global_position
		main.cam_rig.camera.current = true
		await get_tree().create_timer(9.5).timeout
		var best = null; var bd = 1e9
		for c in main.traffic.cars:
			if c.get("pursue", false) and is_instance_valid(c.body):
				var dd = c.body.global_position.distance_to(main.player.global_position)
				if dd < bd: bd = dd; best = c
		if best:
			var cp: Vector3 = best.body.global_position
			p = cp + (main.player.global_position - cp).normalized() * -9.0 + Vector3(0, 2.5, 0); l = cp + Vector3(0, 1.0, 0)
			p = cp + Vector3(6, 3, 6); cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
		return
	if s[0] == "fire_escape" and main.fire_escapes:
		Input.action_release("aim"); main.player.weapon.drawn = false
		var fe = main.fire_escapes
		# nearest fire escape to the player: wait for it to be built, put him at its drop ladder, climb
		var best = -1; var bd = 1e12
		for k in fe.items.size():
			var it = fe.items[k]; var d = Vector2(float(it[0]) - main.player.global_position.x, -float(it[1]) - main.player.global_position.z).length()
			if d < bd: bd = d; best = k
		if best >= 0:
			var it2 = fe.items[best]
			main.player.global_position = Vector3(float(it2[0]), float(it2[2]) + 0.2, -float(it2[1])) + Vector3(0, 0, 0)
			await get_tree().create_timer(1.2).timeout
			var L = null
			for lad in fe.ladders:
				if lad.idx == best and lad.a.y < float(it2[2]) + 1.0: L = lad
			if L:
				main.player.global_position = L.a - L.wall * 0.35 + Vector3(0, 0.05, 0)
				main.player.yaw = atan2(L.wall.x, L.wall.z)
				Input.action_press("move_forward")
				await get_tree().create_timer(4.5).timeout
				var pp = main.player.global_position
				p = pp - L.wall * 6.0 + Vector3(0, 1.5, 0); l = pp + Vector3(0, 1.0, 0)
				cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
				Input.action_release("move_forward")
		return
	if s[0] in ["door_walk", "stairs", "door_kick"] and main.doors:
		Input.action_release("aim"); main.player.weapon.drawn = false
		var dm = main.doors
		var want_locked = s[0] == "door_kick"
		var best = -1; var bd = 1e12
		for k in dm.items.size():
			var it = dm.items[k]
			if (int(it[5]) == 1) != want_locked: continue
			var d = Vector2(float(it[0]) - main.player.global_position.x, -float(it[1]) - main.player.global_position.z).length()
			if d < bd: bd = d; best = k
		if best < 0: dbg = "no door"; return
		var it2 = dm.items[best]
		var X = Transform3D(Basis(Vector3.UP, -deg_to_rad(float(it2[3]))), Vector3(float(it2[0]), float(it2[2]), -float(it2[1])))
		var inz: Vector3 = X.basis.z
		main.city.focus = X.origin; main.player.global_position = X * Vector3(0, 0.3, -4.0); _face(inz)
		await get_tree().create_timer(2.0).timeout
		main.player.global_position = X * Vector3(0, 0.3, -4.0); _face(inz)
		if s[0] == "door_walk":
			Input.action_press("move_forward")
			await get_tree().create_timer(1.6).timeout
			p = X * Vector3(1.6, 2.0, -6.5); l = X * Vector3(0, 1.2, 1.0)
			cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
			await get_tree().create_timer(1.2).timeout
			Input.action_release("move_forward")
			dbg = "door %d open=%.2f lp=%s" % [best, dm.built[best].open if dm.built.has(best) else -1.0, X.affine_inverse() * main.player.global_position]
		elif s[0] == "stairs":
			# up the first flight (door-local x < 0 is the right half), then back up the second flight
			main.player.global_position = X * Vector3(-0.7, 0.3, 6.9); _face(inz)
			await get_tree().create_timer(0.6).timeout
			Input.action_press("move_forward")
			await get_tree().create_timer(2.2).timeout
			var y1 = (X.affine_inverse() * main.player.global_position)
			main.player.global_position = X * Vector3(0.7, y1.y + 0.2, 11.0); _face(-inz)
			await get_tree().create_timer(2.4).timeout
			Input.action_release("move_forward")
			var y2 = (X.affine_inverse() * main.player.global_position)
			var pp = main.player.global_position
			p = pp + X.basis.x * -1.0 + inz * 2.2 + Vector3(0, 1.6, 0); l = pp + Vector3(0, 0.9, 0)
			cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
			dbg = "stairs flight1=%s flight2=%s" % [y1, y2]
		else:
			main.player.global_position = X * Vector3(0, 0.3, -1.0); _face(inz)
			p = X * Vector3(2.2, 2.2, -4.5); l = X * Vector3(0, 1.3, 0.5)
			cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
			for k in 4:
				await get_tree().create_timer(0.6).timeout
				if dm.built.has(best): dm.damage(dm.built[best], 34.0, "kick", inz)
			dbg = "kick state=%s" % (dm.built[best].state if dm.built.has(best) else "none")
		return
	if s[0] == "lab" and main.interior and main.interior.lab:
		if main.hud.big: main.hud.big.visible = false
		Input.action_release("aim"); main.player.weapon.drawn = false
		Input.action_release("web"); Input.action_release("move_forward"); main.player.web.active = false; main.player.web.airborne = false
		main.interior._enter()
		await get_tree().create_timer(1.0).timeout
		var L = main.interior.lab.global_transform
		p = L * Vector3(3.5, 1.7, -1.5); l = L * Vector3(-1.5, 1.0, -8.0)
		cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true; return
	if s[0] == "street_awnings" and main.interior and main.interior.inside: main.interior._leave()
	if s[0] == "map":
		if main.weather: main.weather.state = 0; main.weather.rain = 0.0; main.weather.cloud = 0.0
		main.cam_rig.camera.current = true
		if main.hud.big: main.hud.big.visible = true
		return
	if s[0] == "web_swing":
		var pl3 = main.player
		Input.action_release("aim"); pl3.weapon.drawn = false
		main.cam_rig.yaw = pl3.yaw + PI
		Input.action_press("web"); Input.action_press("move_forward")
		await get_tree().create_timer(1.8).timeout
		var c3 = main.cam_rig.camera; c3.current = true
		return
	if s[0] == "boat":
		var bs_ = get_tree().get_nodes_in_group("boats")
		if bs_.size():
			var b = bs_[0]; var pl = main.player
			main.city.focus = b.global_position
			await get_tree().create_timer(2.5).timeout          # shore tiles load, the boat floats clear
			pl.global_position = b.global_position + Vector3(0, 1.5, 0)
			if pl.in_vehicle and pl.in_vehicle != b: pl.in_vehicle.driver = null; pl.in_vehicle = null      # out of the car from the drive test
			pl.in_vehicle = b; b.driver = pl; pl.visible = false
			main.cam_rig.camera.current = true
			Input.action_press("move_forward"); Input.action_press("move_right", 0.35)
			await get_tree().create_timer(5.5).timeout
			Input.action_release("move_right")
			dbg = "boat at %s v=%.1f plane=%.2f" % [b.global_position, b.v, b.plane]
			await get_tree().create_timer(0.8).timeout
			Input.action_release("move_forward")
		else: dbg = "no boats"
		return
	if s[0] == "drive":
		var vs2 = get_tree().get_nodes_in_group("vehicles")
		if vs2.size():
			var pl = main.player; pl.global_position = vs2[0].global_position + Vector3(1, 0, 0); pl._toggle_vehicle()
			main.cam_rig.camera.current = true
			Input.action_press("move_forward"); await get_tree().create_timer(3.0).timeout; Input.action_release("move_forward")
			return
	if s[0] == "car_rig":
		# Forge Object Mode car: driver in (lights on, night), every door / bonnet / boot open
		var vs3 = get_tree().get_nodes_in_group("vehicles")
		if vs3.size():
			var v3 = vs3[0]; var pl5 = main.player
			pl5.global_position = v3.global_position + Vector3(1, 0, 0); pl5._toggle_vehicle()
			await get_tree().create_timer(0.3).timeout
			if v3.has_method("open_door"):
				for k in v3.parts: v3.open_door(k, 99.0)
			await get_tree().create_timer(1.6).timeout
			p = v3.global_position - v3.global_transform.basis.z * -6.0 + v3.global_transform.basis.x * 4.0 + Vector3(0, 1.8, 0)
			l = v3.global_position + Vector3(0, 0.7, 0)
			cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
			return
	if s[0] == "forge_front" or s[0] == "forge_rear" or s[0] == "forge_engine":
		# the Forge car with everything open: bonnet (engine bay) from the front, boot from the back, high up
		for v8 in get_tree().get_nodes_in_group("vehicles"):
			if String(v8.get("info").get("name", "")) == forge_car:
				if v8.has_method("open_door"):
					for k in v8.parts: v8.open_door(k, 99.0)
				await get_tree().create_timer(1.8).timeout
				var b8 = v8.global_transform.basis; var sgn = -1.0 if s[0] == "forge_rear" else 1.0
				p = v8.global_position + b8.z * (2.6 * sgn) - b8.x * 2.9 + Vector3(0, 3.0, 0)
				l = v8.global_position + b8.z * (1.6 * sgn) + Vector3(0, 0.8, 0)
				if s[0] == "forge_engine":      # close, looking down into the open engine bay from in front
					p = v8.global_position + b8.z * 3.3 - b8.x * 0.4 + Vector3(0, 2.0, 0)
					l = v8.global_position + b8.z * 1.6 + Vector3(0, 0.6, 0)
				cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
				dbg = s[0] + " " + str(v8.parts.keys())
				return
		dbg = "no forge car parked"
		return
	if s[0] == "forge_door":
		# the Forge car's front left door open, seen from beside it at standing height (the door's edge, inside and card)
		for v7 in get_tree().get_nodes_in_group("vehicles"):
			if String(v7.get("info").get("name", "")) == forge_car:
				if v7.has_method("open_door"):
					for k in v7.parts: v7.open_door(k, 99.0)
				await get_tree().create_timer(1.8).timeout
				var b7 = v7.global_transform.basis
				p = v7.global_position - b7.x * 3.4 + b7.z * 2.2 + Vector3(0, 1.5, 0)
				l = v7.global_position - b7.x * 0.6 + b7.z * 0.6 + Vector3(0, 0.8, 0)
				cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
				dbg = "forge door " + str(v7.parts.keys())
				return
		dbg = "no forge car parked"
		return
	if s[0] == "food_truck_in":
		# the Forge food truck with its door open: the generated dashboard, seats and steering wheel inside
		for v6 in get_tree().get_nodes_in_group("vehicles"):
			if String(v6.get("info").get("name", "")) == forge_car:
				if v6.has_method("open_door"):
					for k in v6.parts: v6.open_door(k, 99.0)
				await get_tree().create_timer(1.8).timeout
				var bx = v6.global_transform.basis
				p = v6.global_position + bx.x * 2.6 + bx.z * 1.6 + Vector3(0, 2.1, 0)
				l = v6.global_position + bx.z * 1.4 + Vector3(0, 1.2, 0)
				cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
				dbg = "food truck doors " + str(v6.parts.keys())
				return
		dbg = "no food truck parked"
		return
	if s[0] == "food_truck":
		# the OREZ Forge food truck parked in the street (info.name == food_truck), seen from the front corner
		for v5 in get_tree().get_nodes_in_group("vehicles"):
			if String(v5.get("info").get("name", "")) == forge_car:
				p = v5.global_position + v5.global_transform.basis.z * 7.5 + v5.global_transform.basis.x * 4.5 + Vector3(0, 2.2, 0)
				l = v5.global_position + Vector3(0, 1.2, 0)
				cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
				dbg = "food truck at " + str(v5.global_position)
				return
		dbg = "no food truck parked"
		return
	if s[0] == "car_close":
		var vs = get_tree().get_nodes_in_group("vehicles")
		if vs.size():
			var v: Node3D = vs[0]; p = v.global_position + v.global_transform.basis.z * 5.0 + v.global_transform.basis.x * 3.0 + Vector3(0, 1.4, 0); l = v.global_position + Vector3(0, 0.6, 0)
		else: p = Vector3(0, 3, 10); l = Vector3.ZERO
	if s[1] != null:
		if s[1].y < 3.0: var rp = _road_near(p); p = Vector3(rp.x, p.y, rp.z)
		p = _on_ground(p); l = _on_ground(l)
	cam.global_position = p; cam.look_at(l, Vector3.UP); cam.current = true
	main.city.focus = p

func _on_ground(v: Vector3) -> Vector3:
	var space = get_viewport().world_3d.direct_space_state
	var q = PhysicsRayQueryParameters3D.create(Vector3(v.x, 600, v.z), Vector3(v.x, -60, v.z)); q.collision_mask = 1
	var h = space.intersect_ray(q)
	var gy = h.position.y if not h.is_empty() else 12.0
	# a point inside a building: stand on the street level below its roof instead
	if not h.is_empty() and h.normal.y > 0.9 and gy > 40.0 and v.y < 20.0: gy = 14.0
	return Vector3(v.x, gy + v.y, v.z)

func _road_near(v: Vector3) -> Vector3:
	var best = v; var bd = 1e12
	for r in main.city.man.get("roads", []):
		for q in r.pts:
			var d = Vector2(float(q[0]) - v.x, -float(q[1]) - v.z).length_squared()
			if d < bd: bd = d; best = Vector3(float(q[0]), 0, -float(q[1]))
	return best
