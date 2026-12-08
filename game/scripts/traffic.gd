extends Node3D
const CarParts = preload("res://scripts/car_parts.gd")
# Traffic: cars drive the real street network in their lanes (right-hand, one-way avenues as mapped), keep their distance, stop
# for red lights at signal junctions, and are solid (the player's car can hit them). Only cars near the player exist.
var city
var segs = []            # [{a, b, pts:PackedVector3Array, len, cum:[], w, lanes, oneway, axis}]
var seg_grid = {}
var out_of = {}          # node -> [seg index, dir] that leave it
var cars = []
var body_scene: Node3D
var wheel_scene: Node3D
var info = {}
var models = []
var obstacles = []
var vdir = ""          # positions traffic must not drive through, refreshed every frame
var MAX = 46
const RADIUS = 380.0
var cols = [Color(0.95, 0.72, 0.05), Color(0.95, 0.72, 0.05), Color(0.95, 0.72, 0.05), Color(0.05, 0.05, 0.06), Color(0.85, 0.86, 0.88), Color(0.55, 0.05, 0.05), Color(0.12, 0.2, 0.38), Color(0.3, 0.32, 0.34)]

func setup(c, dir: String) -> void:
	city = c; vdir = dir
	# the fleet: yellow cabs most of all (it is Manhattan), SUVs, delivery vans and the odd classic
	for mk in [["taxi", 0.36], ["sedan", 0.16], ["suv", 0.14], ["van", 0.09], ["box_truck", 0.07], ["bus", 0.04], ["fire_truck", 0.015], ["classic", 0.10], ["police", 0.06]]:
		if not FileAccess.file_exists(dir + "/" + mk[0] + ".json"): continue
		var inf = JSON.parse_string(FileAccess.get_file_as_string(dir + "/" + mk[0] + ".json"))
		var bsc = _glb(dir + "/" + mk[0] + "_body.glb"); var wsc = _glb(dir + "/" + mk[0] + "_wheel.glb")
		if bsc and inf.has("parts"):
			# Forge cars: doors / bonnet / boot / cabin ride along closed; the body template carries them
			var hold = Node3D.new(); hold.add_child(bsc); CarParts.attach(hold, dir, inf); bsc = hold
		if bsc and wsc: models.append({"name": mk[0], "w": mk[1], "info": inf, "body": bsc, "wheel": wsc})
	if models.is_empty(): return
	info = models[0].info; body_scene = models[0].body; wheel_scene = models[0].wheel
	for r in city.man.get("roads", []):
		var P = PackedVector3Array()
		for q in r.pts: P.append(Vector3(float(q[0]), float(q[2]), -float(q[1])))
		var cum = [0.0]
		for i in range(1, P.size()): cum.append(cum[-1] + P[i].distance_to(P[i - 1]))
		var d = P[-1] - P[0]
		segs.append({"a": r.a, "b": r.b, "pts": P, "len": cum[-1], "cum": cum, "w": float(r.w), "lanes": int(r.lanes), "oneway": bool(r.oneway), "axis": int(round(fposmod(atan2(d.x, d.z), PI) / (PI / 2.0))) % 2})
	# segments by 200 m cell (by their middle), so spawning near the player stays quick on a city ten times Midtown
	for i in segs.size():
		var m_ = segs[i].pts[segs[i].pts.size() / 2]
		seg_grid.get_or_add(Vector2i(floori(m_.x / 200.0), floori(m_.z / 200.0)), []).append(i)
	for i in segs.size():
		var s = segs[i]
		out_of.get_or_add(s.a, []).append([i, 1])
		if not s.oneway: out_of.get_or_add(s.b, []).append([i, -1])

func _glb(p):
	if not FileAccess.file_exists(p): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return null
	return doc.generate_scene(st)

func _point(s, dist: float, dir: int, lane: int):
	# position on a segment at a distance along the driving direction, offset into the lane
	var d = dist if dir == 1 else s.len - dist
	d = clamp(d, 0.0, s.len)
	var cum = s.cum; var i = 1
	while i < cum.size() - 1 and cum[i] < d: i += 1
	var a = s.pts[i - 1]; var b = s.pts[i]; var k = (d - cum[i - 1]) / max(0.001, cum[i] - cum[i - 1])
	var p = a.lerp(b, k); var t = (b - a).normalized() * dir
	var right = Vector3(-t.z, 0, t.x) * -1.0
	var usable = s.w - (4.8 if s.w > 10.0 else 0.0)
	var n = max(1, s.lanes if s.oneway else max(1, s.lanes / 2))
	var lw = usable / (n if s.oneway else n * 2)
	var off = (-usable / 2.0 + lw * (lane + 0.5)) if s.oneway else (lw * (lane + 0.5))
	return [p + right * off, t]

func green(node: String, axis: int) -> bool:
	var ph = fmod(Time.get_ticks_msec() / 1000.0 + float(hash(node) % 30), 60.0)
	return (ph < 27.0) == (axis == 0)

func _spawn() -> void:
	if segs.is_empty() or body_scene == null: return
	var f = city.focus
	for tries in 12:
		var cx = floori((f.x + randf_range(-RADIUS, RADIUS)) / 200.0); var cz = floori((f.z + randf_range(-RADIUS, RADIUS)) / 200.0)
		var cell = seg_grid.get(Vector2i(cx, cz), [])
		if cell.is_empty(): continue
		var i = cell[randi() % cell.size()]; var s = segs[i]
		var mid = s.pts[s.pts.size() / 2]
		var dd = Vector2(mid.x - f.x, mid.z - f.z).length()
		if dd > RADIUS or dd < 60.0: continue
		var dir = 1 if s.oneway or randf() < 0.5 else -1
		var n = max(1, s.lanes if s.oneway else max(1, s.lanes / 2))
		var md = _pick()
		var car = {"model": md.name, "col": Color(), "pursue": false, "seg": i, "dir": dir, "dist": randf() * s.len, "lane": randi() % n, "v": 8.0, "node": null}
		var body = AnimatableBody3D.new(); body.sync_to_physics = false; body.collision_layer = 4; body.collision_mask = 0
		var m = md.body.duplicate(); body.add_child(m)
		var col = Color(0.98, 0.72, 0.02) if md.name == "taxi" else (Color(0.95, 0.95, 0.96) if md.name == "police" else cols[randi() % cols.size()])
		_paint(m, col)
		var minfo = md.info
		car.col = col
		# solid box the size of the model (Forge cars say how big they are; box trucks are long)
		var bl = float(minfo.get("length", 4.6)); var bw = clamp(float(minfo.get("width", 1.9)), 1.6, 2.5); var bh = clamp(float(minfo.get("height", 1.5)) * 0.8, 1.1, 3.0)
		var bs = BoxShape3D.new(); bs.size = Vector3(bw, bh, bl); var cs = CollisionShape3D.new(); cs.shape = bs; cs.position.y = bh * 0.5 + 0.15; body.add_child(cs)
		car.len = bl
		# lamps (Forge cars): head and tail glow after dark, brake lamps when slowing
		var lm = {}; CarParts.light_mats(m, lm); car.lm = lm; car.lamp = -1.0
		car.wheels = []
		for k in minfo.wheels:
			var wp = minfo.wheels[k]; var w = md.wheel.duplicate(); body.add_child(w)
			w.position = Vector3(float(wp[0]), float(wp[2]), -float(wp[1]))
			if (minfo.wheel_side == "left") != (float(wp[0]) < 0.0): w.rotate_y(PI)
			car.wheels.append(w)
		if md.name == "police": car.police = _police_lights(body); car.lights_always = randf() < 0.3
		add_child(body); car.body = body; cars.append(car)
		return

func _pick():
	var wl = int(get_parent().get("wanted")) if get_parent().get("wanted") != null else 0
	if wl > 0 and randf() < 0.12 * wl:
		for md in models:
			if md.name == "police": return md
	var tot = 0.0
	for md in models: tot += md.w
	var r = randf() * tot; var acc = 0.0
	for md in models:
		acc += md.w
		if r <= acc: return md
	return models[-1]

func _paint(n, col):
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m = n.mesh.surface_get_material(i)
			if m is StandardMaterial3D and String(m.resource_name).begins_with("Paint"):
				var mm = m.duplicate(); mm.albedo_color = col; mm.metallic = 0.5; mm.roughness = 0.3; mm.clearcoat_enabled = true; mm.clearcoat = 1.0
				n.set_surface_override_material(i, mm)
			elif m is StandardMaterial3D and ("Glass" in String(m.resource_name)):
				var g = m.duplicate(); g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; g.albedo_color = Color(0.05, 0.07, 0.08, 0.5); g.roughness = 0.02
				n.set_surface_override_material(i, g)
	for c in n.get_children(): _paint(c, col)

func _physics_process(dt: float) -> void:
	if segs.is_empty(): return
	if cars.size() < MAX: _spawn()
	var f = city.focus
	_gather_obstacles()
	for ci in range(cars.size() - 1, -1, -1):
		var c = cars[ci]; var s = segs[c.seg]
		var pos = c.body.global_position
		if Vector2(pos.x - f.x, pos.z - f.z).length() > RADIUS + 120.0:
			c.body.queue_free(); cars.remove_at(ci); continue
		var want = (13.0 if s.w > 14.0 else 9.0) + float(hash(c.body.get_instance_id()) % 5)
		var main_ = get_parent()
		# police respond to where the law thinks he is: straight at him when seen, the search area when not
		var target: Vector3 = main_.law.target_for_police() if main_.law else pos
		c.pursue = c.has("police") and int(main_.wanted) > 0 and pos.distance_to(target) < 500.0
		if c.pursue:
			var dd = pos.distance_to(target)
			want = 21.0 if dd > 30.0 else max(0.0, (dd - 9.0) * 0.8)
			if dd < 22.0 and main_.law.knows_where() and c.v < 2.0: main_.law.cruiser_arrived(c.body)
		var remain = s.len - c.dist
		var end_node = s.b if c.dir == 1 else s.a
		# red light at the end of this block
		if not c.pursue and city.man.junctions.has(end_node) and not green(end_node, s.axis) and remain < s.w * 0.5 + 12.0:
			want = 0.0 if remain < s.w * 0.5 + 5.0 else min(want, (remain - s.w * 0.5 - 5.0) * 0.8)
		# the car in front (same segment, same direction, same lane)
		for o in cars:
			if o == c or o.seg != c.seg or o.dir != c.dir or o.lane != c.lane: continue
			var gap = o.dist - c.dist
			var keep = (o.get("len", 4.6) + c.get("len", 4.6)) * 0.5 + 1.4     # bumper to bumper plus a car-length's grace for trucks
			if gap > 0.0 and gap < keep + 8.0: want = min(want, max(0.0, (gap - keep) * 1.2))
		# anything solid ahead that is not traffic: the player, his car, people crossing, a parked car
		var fwd3: Vector3 = c.body.global_transform.basis.z
		for ob in obstacles:
			var rel: Vector3 = ob - pos; var ahead = rel.dot(fwd3)
			if ahead > 1.5 and ahead < 18.0 and abs(rel.dot(c.body.global_transform.basis.x)) < 1.6 and abs(rel.y) < 3.0:
				want = min(want, max(0.0, (ahead - 5.5) * 1.1))
				if ahead < 9.0 and c.v > 2.0 and randf() < dt * 0.8: _honk(pos)
		c.v = move_toward(c.v, want, (6.0 if want < c.v else 2.5) * dt)
		c.dist += c.v * dt
		if c.dist >= s.len:
			var nxt = out_of.get(end_node, [])
			var opts = []
			for o in nxt:
				if o[0] != c.seg: opts.append(o)
			if opts.is_empty(): c.body.queue_free(); cars.remove_at(ci); continue
			var pick = opts[randi() % opts.size()]
			if c.pursue:
				# chasing: take the street that ends nearest the player
				var bd = 1e12
				for o in opts:
					var so = segs[o[0]]; var endp: Vector3 = so.pts[-1] if o[1] == 1 else so.pts[0]
					var dd = endp.distance_squared_to(target)
					if dd < bd: bd = dd; pick = o
			c.dist -= s.len; c.seg = pick[0]; c.dir = pick[1]; s = segs[c.seg]
			var n = max(1, s.lanes if s.oneway else max(1, s.lanes / 2)); c.lane = min(c.lane, n - 1)
		var pt = _point(s, c.dist, c.dir, c.lane)
		var p: Vector3 = pt[0]; var t: Vector3 = pt[1]
		var tf = Transform3D(Basis.looking_at(-t, Vector3.UP), p)
		c.body.global_transform = c.body.global_transform.interpolate_with(tf, 1.0 - exp(-10.0 * dt)) if c.body.global_position.distance_to(p) < 5.0 else tf
		for w in c.wheels: w.rotate_object_local(Vector3.RIGHT, c.v * dt / 0.31)

# the model templates were never in the scene: free them when the game closes (leaks here crashed the exit)
func _exit_tree() -> void:
	for md in models:
		for k in ["body", "wheel"]:
			if md[k] and is_instance_valid(md[k]) and not md[k].is_inside_tree(): md[k].free()
	models.clear()

# police: the light bar's red and blue halves flash in turns, with two coloured lights washing the street
func _police_lights(body: Node3D) -> Array:
	var r = OmniLight3D.new(); r.light_color = Color(1.0, 0.1, 0.1); r.omni_range = 9.0; r.position = Vector3(-0.4, 2.1, -0.2); body.add_child(r)
	var b = OmniLight3D.new(); b.light_color = Color(0.15, 0.3, 1.0); b.omni_range = 9.0; b.position = Vector3(0.4, 2.1, -0.2); body.add_child(b)
	return [r, b]

var head_pool = []
var head_t = 0.0
func _headlights(dt: float) -> void:
	# at dusk and night the nearest cars light the road ahead (a pool of real spotlights moved between them)
	var main = get_parent()
	var night = main.night_v if "night_v" in main else 0.0
	if head_pool.is_empty():
		for i in 10:
			var sl = SpotLight3D.new(); sl.light_color = Color(1.0, 0.93, 0.8); sl.spot_range = 32.0; sl.spot_angle = 32.0; sl.spot_attenuation = 1.2
			sl.shadow_enabled = false; sl.light_energy = 0.0; add_child(sl); head_pool.append([sl, null])
	head_t -= dt
	if head_t <= 0.0:
		head_t = 0.5
		var cam = get_viewport().get_camera_3d()
		var near = []
		if cam and night > 0.2:
			for c in cars:
				if is_instance_valid(c.body): near.append([c.body.global_position.distance_squared_to(cam.global_position), c])
			near.sort_custom(func(a, b): return a[0] < b[0])
		for i in head_pool.size(): head_pool[i][1] = near[i][1] if i < near.size() else null
	for e in head_pool:
		var sl: SpotLight3D = e[0]; var c = e[1]
		if c == null or not is_instance_valid(c.body): sl.light_energy = 0.0; continue
		var b: Basis = c.body.global_transform.basis
		sl.global_transform = Transform3D(Basis.looking_at(-b.z * -1.0 + Vector3(0, -0.12, 0), Vector3.UP), c.body.global_position + b.z * 2.3 + Vector3(0, 0.75, 0))
		sl.light_energy = 6.0 * clamp(night * 1.5, 0.0, 1.0)

func _process(_dt: float) -> void:
	_headlights(_dt)
	var t = Time.get_ticks_msec() / 1000.0
	var ph = fmod(t * 2.5, 1.0)
	for c in cars:
		if c.has("police") and is_instance_valid(c.body):
			_siren(c)
			if not c.get("pursue", false) and not c.get("lights_always", false):
				c.police[0].light_energy = 0.0; c.police[1].light_energy = 0.0; continue
			c.police[0].light_energy = 4.0 if ph < 0.25 or (ph > 0.5 and ph < 0.62) else 0.0
			c.police[1].light_energy = 4.0 if (ph > 0.25 and ph < 0.5) or ph > 0.75 else 0.0

func _gather_obstacles() -> void:
	obstacles.clear()
	var main = get_parent()
	if main.player:
		obstacles.append(main.player.in_vehicle.global_position if main.player.in_vehicle else main.player.global_position)
	for v in get_tree().get_nodes_in_group("vehicles"):
		if v != (main.player.in_vehicle if main.player else null): obstacles.append(v.global_position)
	if main.peds:
		for w in main.peds.walkers:
			obstacles.append(w.node.global_position)

func _honk(p: Vector3) -> void:
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("horn", p, 0.0, 1.0, 0.1)

func _siren(c) -> void:
	var au = get_tree().get_first_node_in_group("audio")
	if au == null or not au.has("siren"): return
	if c.pursue and not c.has("siren_p"):
		var p = AudioStreamPlayer3D.new(); var st = au.sfx["siren"][0].duplicate()
		if st is AudioStreamWAV: st.loop_mode = AudioStreamWAV.LOOP_FORWARD; st.loop_end = int(st.get_length() * st.mix_rate)
		p.stream = st; p.unit_size = 25.0; p.max_distance = 500.0; p.volume_db = 2.0; c.body.add_child(p); p.play(); c.siren_p = p
	elif not c.pursue and c.has("siren_p"):
		c.siren_p.queue_free(); c.erase("siren_p")

func nearest(p: Vector3, r: float):
	var best = null; var bd = r
	for c in cars:
		if not is_instance_valid(c.body): continue
		var d = c.body.global_position.distance_to(p)
		if d < bd: bd = d; best = c
	return best

# carjacking: the traffic car becomes a real, drivable car exactly where it is; its driver is pulled out and runs
func hijack(c) -> Node:
	var main = get_parent()
	var xf: Transform3D = c.body.global_transform
	var v = VehicleBody3D.new(); v.set_script(preload("res://scripts/vehicle.gd")); main.add_child(v); v.add_to_group("vehicles")
	v.build(vdir, c.model, c.col)
	v.global_transform = Transform3D(xf.basis, xf.origin + Vector3(0, 0.15, 0))
	v.linear_velocity = xf.basis.z * c.v * 0.5
	var door = xf.origin - xf.basis.x * 1.4
	if c.has("siren_p") and is_instance_valid(c.siren_p): c.siren_p.queue_free()
	c.body.queue_free(); cars.erase(c)
	if main.peds: main.peds.spawn_fleeing(door, xf.origin)
	if main.law: main.law.crime("carjack" if c.model != "police" else "attack_police", door)
	return v

