extends Node3D
# People on the sidewalks: MakeHuman New Yorkers (Blender, MPFB) walking along both sides of every street near the player, with
# the hero's motion capture, their own pace, stopping now and then, turning at corners.
var city
var people = []           # Node3D scenes, one per kind (templates)
var people_lo = []
var no_lo = false        # the same people at a quarter of the triangles, for beyond 18 m
var anim_lib: AnimationLibrary
var libs = {}              # gender -> {lib, walk_speed}: women move with women's motion capture, men with men's
var genders = []
var own_libs = []          # each person's own motion (baked on their own skeleton by tools/chars/bake_npcs.sh)
var own_walk = 1.17
var walkers = []
var MAX = 55
const RADIUS = 150.0
var segs = []
var grid = {}             # 50 m cell -> [[segment, point index]] so spawning only looks near the camera
const CELL = 50.0

func setup(c, data_dir: String, hero_anim: AnimationPlayer) -> void:
	city = c
	var off = get_parent().get("off")
	if hero_anim and not "pedanim" in off: anim_lib = hero_anim.get_animation_library("")
	if "pedlo" in off: no_lo = true
	var meta_p = data_dir + "/npcs/npcs.json"
	if not FileAccess.file_exists(meta_p): return
	for g in ["f", "m"]:
		var lp = data_dir + "/npcs/anim_" + g + ".glb"
		if FileAccess.file_exists(lp) and not "pedlib" in off:
			var dl = GLTFDocument.new(); var sl = GLTFState.new()
			if dl.append_from_file(lp, sl) == OK:
				var scn = dl.generate_scene(sl); var apl = _find_anim(scn)
				if apl:
					var lib: AnimationLibrary = apl.get_animation_library("")
					for an in lib.get_animation_list():
						if an in ["walk", "run", "idle", "idle2", "phone", "look", "wave", "walk_slow"]: lib.get_animation(an).loop_mode = Animation.LOOP_LINEAR
					var spd = 1.17
					var cj = lp.replace(".glb", "_clips.json")
					if FileAccess.file_exists(cj):
						var cm = JSON.parse_string(FileAccess.get_file_as_string(cj))
						if cm.has("walk"): spd = max(0.5, float(cm.walk.speed))
					libs[g] = {"lib": lib.duplicate(true), "walk": spd}
				scn.free()
	for m in JSON.parse_string(FileAccess.get_file_as_string(meta_p)):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(data_dir + "/npcs/" + m.file, st) == OK:
			var shared = {}
			var sc = doc.generate_scene(st); _materials(sc, shared); people.append(sc); genders.append(String(m.get("gender", "m")))
			var own = _find_anim(sc)
			if own and own.get_animation_library_list().size() > 0 and own.get_animation_list().size() > 2:
				var olib: AnimationLibrary = own.get_animation_library(own.get_animation_library_list()[0]).duplicate(true)
				for an in olib.get_animation_list():
					if an in ["walk", "run", "idle", "idle2", "phone", "look", "wave", "dash"]: olib.get_animation(an).loop_mode = Animation.LOOP_LINEAR
				own_libs.append(olib)
				own.get_parent().remove_child(own); own.free()
			else: own_libs.append(null)
			var lo = null
			var lf = data_dir + "/npcs/" + String(m.file).replace(".glb", "_lo.glb")
			if FileAccess.file_exists(lf) and not no_lo:
				var d2 = GLTFDocument.new(); var s2 = GLTFState.new()
				if d2.append_from_file(lf, s2) == OK:
					lo = d2.generate_scene(s2); _materials(lo, shared)
					var own2 = _find_anim(lo)
					if own2 and own2.get_animation_list().size() > 2:
						var l2: AnimationLibrary = own2.get_animation_library(own2.get_animation_library_list()[0]).duplicate(true)
						for an in l2.get_animation_list():
							if an in ["walk", "run", "idle", "idle2", "phone", "look", "wave", "dash"]: l2.get_animation(an).loop_mode = Animation.LOOP_LINEAR
						lo.set_meta("lib", l2); own2.get_parent().remove_child(own2); own2.free()
			people_lo.append(lo)
	for r in city.man.get("roads", []):
		if r.k == "service": continue
		var P = PackedVector3Array()
		for q in r.pts: P.append(Vector3(float(q[0]), float(q[2]) + 0.15, -float(q[1])))
		if P.size() >= 2:
			var sg = {"pts": P, "w": float(r.w), "a": r.a, "b": r.b}; segs.append(sg)
			for i in P.size() - 1:
				var ck = Vector2i(floori(P[i].x / CELL), floori(P[i].z / CELL))
				if not grid.has(ck): grid[ck] = []
				grid[ck].append([sg, i])

# Materials: the far version uses the very same materials as the near one (one set of textures in video memory per person),
# and every texture is at most 1024 px (tools/chars/npc_shrink.py does it in the files; this is the safety net). Without this, twelve people's 4K textures loaded twice
# overflowed the graphics card's memory and the whole game dropped to 4 fps.
const TEX_PROPS = ["albedo_texture", "normal_texture", "roughness_texture", "metallic_texture", "ao_texture", "emission_texture", "orm_texture"]
func _materials(n, shared: Dictionary):
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m = n.mesh.surface_get_material(i)
			if m == null: continue
			var key = String(m.resource_name)
			if shared.has(key):
				n.mesh.surface_set_material(i, shared[key]); continue
			if m is StandardMaterial3D:
				var nm = key.to_lower()
				if "hair" in nm or "eyebrow" in nm or "eyelash" in nm:
					m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; m.alpha_scissor_threshold = 0.35; m.cull_mode = BaseMaterial3D.CULL_DISABLED
				for pr in TEX_PROPS:
					var t = m.get(pr)
					if t is Texture2D: m.set(pr, _shrink(t, pr == "normal_texture"))
			shared[key] = m
	for c in n.get_children(): _materials(c, shared)

var _tex_done = {}
func _shrink(t: Texture2D, normal: bool) -> Texture2D:
	var key = t.get_rid().get_id()          # not the texture itself: holding it would keep the full-size original alive
	if _tex_done.has(key): return _tex_done[key]
	var img: Image = t.get_image()
	if img == null: return t
	if img.is_compressed(): img.decompress()
	var w = img.get_width(); var h = img.get_height()
	if max(w, h) > 1024:
		var k = 1024.0 / max(w, h); img.resize(int(w * k), int(h * k), Image.INTERPOLATE_LANCZOS)
	img.generate_mipmaps()
	var nt = ImageTexture.create_from_image(img)
	_tex_done[key] = nt
	return nt

func _find_anim(n):
	if n is AnimationPlayer: return n
	for c in n.get_children():
		var r = _find_anim(c)
		if r: return r
	return null

func _spawn():
	if people.is_empty() or segs.is_empty(): return
	var f = city.focus
	for t in 10:
		var ang = randf() * TAU; var rr = sqrt(randf()) * RADIUS
		var ck = Vector2i(floori((f.x + cos(ang) * rr) / CELL), floori((f.z + sin(ang) * rr) / CELL))
		if not grid.has(ck): continue
		var e = grid[ck][randi() % grid[ck].size()]
		var s = e[0]; var i: int = e[1]
		var a = s.pts[i]; var b = s.pts[i + 1]
		var d = Vector2(a.x - f.x, a.z - f.z).length()
		if d > RADIUS or d < 10.0: continue
		if d > 60.0 and randf() < 0.55: continue     # a bit more often close by, where people are actually seen
		var side = 1.0 if randf() < 0.5 else -1.0
		var k = randi() % people.size()
		var p = Node3D.new(); add_child(p)
		var hi = people[k].duplicate(); p.add_child(hi)
		var lo = people_lo[k].duplicate() if people_lo[k] else null
		var gy = _ground(a)
		if gy != null: a.y = gy
		var aps = []
		for c in [hi, lo]:
			if c == null: continue
			var ap = AnimationPlayer.new(); c.add_child(ap); aps.append(ap)
			ap.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
			var L = own_libs[k] if own_libs[k] else (libs[genders[k]].lib if libs.has(genders[k]) else anim_lib)
			if c == lo and people_lo[k].has_meta("lib"): L = people_lo[k].get_meta("lib")
			if L: ap.root_node = NodePath(".."); ap.add_animation_library("", L); ap.play("walk"); ap.seek(randf() * 1.2, true)
		var ap = aps[0]
		var spd = randf_range(1.05, 1.55)
		var ws = (0.86 if genders[k] == "f" else 1.2) if own_libs[k] else (libs[genders[k]].walk if libs.has(genders[k]) else 1.17)
		for x in aps: x.speed_scale = spd / ws
		walkers.append({"node": p, "anim": ap, "aps": aps, "hi": hi, "lo": lo, "cur": 0, "acc": randf() * 0.1, "gy": a.y, "y": a.y, "gt": randf() * 0.5, "seg": s, "i": i, "k": 0.0, "dir": 1 if randf() < 0.5 else -1, "side": side, "speed": spd, "ws": ws, "female": genders[k] == "f", "off": s.w * 0.5 + randf_range(1.4, 3.2), "pause": 0.0})
		return

var t_us = 0.0; var spawn_us = 0.0; var n_spawned = 0
func _physics_process(dt):
	if city == null: return
	var t0 = Time.get_ticks_usec()
	for _k in 3:
		if walkers.size() < MAX:
			var s0 = Time.get_ticks_usec(); var nb = walkers.size(); _spawn()
			if walkers.size() > nb: n_spawned += 1
			spawn_us = lerp(spawn_us, float(Time.get_ticks_usec() - s0), 0.05)
	var f = city.focus
	var cam = get_viewport().get_camera_3d()
	var cam_p = cam.global_position if cam else f
	# the player's car: anyone it hits at speed is knocked down
	var main_ = get_parent()
	var car = main_.player.in_vehicle if main_ and main_.player else null
	if car and car.linear_velocity.length() > 4.0:
		for w in walkers:
			if w.get("dead", false): continue
			var rel: Vector3 = w.node.global_position - car.global_position
			if abs(rel.y) < 2.0 and Vector2(rel.x, rel.z).length() < 2.3:
				kill(w, car.linear_velocity.normalized())
				if main_.has_method("crime"): main_.crime("hit_and_run", w.node.global_position)
				var au = get_tree().get_first_node_in_group("audio")
				if au: au.play_at("crash", w.node.global_position, -4.0, 1.3)
	for wi in range(walkers.size() - 1, -1, -1):
		var w = walkers[wi]; var s = w.seg; var P = s.pts
		if w.get("dead", false):
			if w.fall_t < 1.0:
				w.fall_t = min(1.0, w.fall_t + dt / 0.55); var e = w.fall_t * w.fall_t
				w.node.global_transform = Transform3D(Basis(w.fall_axis, e * PI * 0.48) * w.fall_start.basis, w.fall_start.origin + Vector3(0, -0.1 * e, 0) + w.fall_dir * 0.35 * e)
			continue
		if w.get("scared", 0.0) > 0.0:
			w.scared -= dt
			if w.scared <= 0.0:
				w.speed = randf_range(1.05, 1.55)
				for x in w.aps: x.play("walk", 0.5); x.speed_scale = w.speed / w.ws
		if w.pause > 0.0:
			w.pause -= dt
			if w.pause <= 0.0 and w.has("after_pause_flee"):
				_flee(w, w.after_pause_flee); w.erase("after_pause_flee")
			elif w.pause <= 0.0:
				for x in w.aps: x.play("walk", 0.4); x.speed_scale = w.speed / w.ws
			continue
		var a = P[w.i]; var b = P[w.i + 1]; var L = max(0.01, a.distance_to(b))
		w.k += w.speed * dt / L * w.dir
		if w.k > 1.0 or w.k < 0.0:
			w.i += w.dir; w.k = 0.0 if w.dir > 0 else 1.0
			if w.i < 0 or w.i >= P.size() - 1:
				w.dir = -w.dir; w.i = clamp(w.i, 0, P.size() - 2); w.side = -w.side   # turn round the corner onto the other side
			if randf() < 0.05:
				# a New Yorker stops: on the phone, looking around, a wave, or just standing
				w.pause = randf_range(3.0, 9.0)
				var g = ["phone", "look", "idle2", "idle", "wave", "phone"][randi() % 6]
				for x in w.aps: x.play(g if x.has_animation(g) else "idle", 0.4); x.speed_scale = 1.0
			a = P[w.i]; b = P[w.i + 1]
		var p = a.lerp(b, clamp(w.k, 0.0, 1.0)); var t = (b - a).normalized() * w.dir
		var right = Vector3(-t.z, 0, t.x) * -1.0
		var pos = p + right * w.off * w.side * float(w.dir)
		# feet on the real ground under them (kerbs, slopes, plazas), checked a few times a second
		w.gt -= dt
		if w.gt <= 0.0:
			w.gt = 0.3; var g = _ground(pos)
			if g != null: w.gy = g
		w.y = lerp(w.y, w.gy, clamp(dt * 12.0, 0.0, 1.0)); pos.y = w.y
		w.node.global_position = pos
		w.node.look_at(pos - t, Vector3.UP)
		_detail(w, pos.distance_to(cam_p), dt)
		if Vector2(pos.x - f.x, pos.z - f.z).length() > RADIUS + 60.0:
			for v in [w.hi, w.lo]:
				if v != null and not v.is_inside_tree(): v.queue_free()
			w.node.queue_free(); walkers.remove_at(wi)
	t_us = lerp(t_us, float(Time.get_ticks_usec() - t0), 0.05)

# near: the full person, animated every frame; far: the quarter-detail person, its animation stepped 10-20 times a second.
# Only one of the two is ever in the scene, so the other costs nothing.
func _detail(w, d: float, dt: float) -> void:
	if w.lo != null:
		var want = 0 if d < 16.0 else (1 if d > 20.0 else w.cur)
		if want != w.cur:
			var old = w.hi if w.cur == 0 else w.lo; var nw = w.hi if want == 0 else w.lo
			var t = w.aps[w.cur].current_animation_position
			w.node.remove_child(old); w.node.add_child(nw)
			var ap: AnimationPlayer = w.aps[want]
			if w.aps[w.cur].current_animation != "": ap.play(w.aps[w.cur].current_animation); ap.seek(t, true)
			w.cur = want
	var rate = 0.0 if d < 25.0 else (1.0 / 20.0 if d < 70.0 else 1.0 / 10.0)
	w.acc += dt
	if w.acc >= rate:
		w.aps[w.cur].advance(w.acc); w.acc = 0.0

func _ground(v: Vector3):
	var space = get_world_3d().direct_space_state
	var q = PhysicsRayQueryParameters3D.create(Vector3(v.x, v.y + 2.5, v.z), Vector3(v.x, v.y - 4.0, v.z)); q.collision_mask = 1
	var h = space.intersect_ray(q)
	return null if h.is_empty() else h.position.y

# gunfire: everyone near the shot (or the bullet's path) runs away from the shooter for a while
func panic(hit: Vector3, from: Vector3) -> void:
	for w in walkers:
		var p: Vector3 = w.node.global_position
		var near = min(p.distance_to(from), p.distance_to(hit))
		if near > 70.0: continue
		var away = (p - from); away.y = 0
		var t = (w.seg.pts[min(w.i + 1, w.seg.pts.size() - 1)] - w.seg.pts[w.i]).normalized()
		w.dir = 1 if t.dot(away) >= 0.0 else -1
		w.speed = randf_range(4.2, 5.6); w.pause = 0.0; w.scared = 12.0
		for x in w.aps: x.play("run", 0.2); x.speed_scale = w.speed / 3.34

# templates and the detail level that is out of the scene are not in the tree: free them ourselves when the game closes
func _exit_tree() -> void:
	for w in walkers:
		for v in [w.hi, w.lo]:
			if v != null and is_instance_valid(v) and not v.is_inside_tree(): v.free()
	walkers.clear()
	for t in people + people_lo:
		if t != null and is_instance_valid(t): t.free()
	people.clear(); people_lo.clear()

# bullets: a person is a 0.3 m wide upright capsule from the feet to 1.8 m. Returns {walker, dist, point} or {}.
func ray_hit(o: Vector3, d: Vector3, max_d: float) -> Dictionary:
	var best = {}; var bd = max_d
	for w in walkers:
		if w.get("dead", false): continue
		var p: Vector3 = w.node.global_position
		var to = p - o; var t = to.dot(d)
		if t < 0.0 or t > bd: continue
		# closest approach between the ray and the person's vertical axis
		var q = o + d * t
		var flat = Vector2(q.x - p.x, q.z - p.z).length()
		if flat < 0.3 and q.y > p.y and q.y < p.y + 1.8: bd = t; best = {"w": w, "dist": t, "point": q}
	return best

# shot: the body drops - knees give, it twists and falls to the side it was hit from, then lies still
func kill(w, from_dir: Vector3) -> void:
	w.dead = true; w.pause = 1e9; w.speed = 0.0
	for x in w.aps: x.pause()
	var n: Node3D = w.node
	var axis = Vector3(from_dir.z, 0, -from_dir.x).normalized()
	if axis.length() < 0.1: axis = Vector3.RIGHT
	w.fall_t = 0.0; w.fall_axis = axis; w.fall_start = n.global_transform; w.fall_dir = from_dir
	get_tree().create_timer(30.0).timeout.connect(_remove_dead.bind(w))
	# everyone around runs
	panic(n.global_position, n.global_position - from_dir * 10.0)

func _remove_dead(w) -> void:
	if not walkers.has(w) or not w.get("dead", false): return
	walkers.erase(w)
	for v in [w.hi, w.lo]:
		if v != null and is_instance_valid(v) and not v.is_inside_tree(): v.queue_free()
	if is_instance_valid(w.node): w.node.queue_free()

# a witness: most run from it, some freeze and cower first, a few stop to stare (and some of those call 911 - see law.gd)
func react(w, pos: Vector3, type: String) -> void:
	if w.get("dead", false): return
	var r = randf()
	if r < 0.65:
		_flee(w, pos)
	elif r < 0.85:
		w.pause = randf_range(1.5, 3.5); w.scared = 10.0; w.after_pause_flee = pos
		for x in w.aps: x.play("idle2" if x.has_animation("idle2") else "idle", 0.15); x.speed_scale = 1.6
	else:
		w.pause = randf_range(3.0, 7.0)
		for x in w.aps: x.play("phone" if x.has_animation("phone") else "look", 0.3); x.speed_scale = 1.0

func _flee(w, from: Vector3) -> void:
	var p: Vector3 = w.node.global_position
	var away = (p - from); away.y = 0
	var t = (w.seg.pts[min(w.i + 1, w.seg.pts.size() - 1)] - w.seg.pts[w.i]).normalized()
	w.dir = 1 if t.dot(away) >= 0.0 else -1
	w.speed = randf_range(3.8, 5.4); w.pause = 0.0; w.scared = 12.0
	for x in w.aps:
		var c = "dash" if x.has_animation("dash") else "run"
		x.play(c, 0.2); x.speed_scale = w.speed / 3.3

# punched: down on the ground, a few seconds, back on their feet and away (unless hit again)
func knock_down(w, dir: Vector3) -> void:
	if w.get("dead", false): return
	kill(w, dir)
	w.knocked = true
	get_tree().create_timer(randf_range(4.0, 7.0)).timeout.connect(_get_up.bind(w))

func _get_up(w) -> void:
	if not walkers.has(w) or not w.get("knocked", false) or not is_instance_valid(w.node): return
	w.knocked = false; w.dead = false
	w.node.global_transform = Transform3D(w.fall_start.basis, w.fall_start.origin)
	for x in w.aps: x.play()
	_flee(w, w.node.global_position - w.fall_dir * 5.0)

# someone thrown out of their car: a person appears at the door and runs from it
func spawn_fleeing(at: Vector3, from: Vector3) -> void:
	if people.is_empty(): return
	var nb = walkers.size()
	for t in 20:
		_spawn()
		if walkers.size() > nb: break
	if walkers.size() == nb: return
	var w = walkers[-1]
	# put them on the nearest street segment point to the door
	var best_d = 1e9
	var ck = Vector2i(floori(at.x / CELL), floori(at.z / CELL))
	for dx in [-1, 0, 1]:
		for dz in [-1, 0, 1]:
			var key = Vector2i(ck.x + dx, ck.y + dz)
			if not grid.has(key): continue
			for e in grid[key]:
				var d = e[0].pts[e[1]].distance_to(at)
				if d < best_d: best_d = d; w.seg = e[0]; w.i = e[1]; w.k = 0.0
	w.off = 1.0; w.y = at.y; w.gy = at.y
	w.node.global_position = at
	_flee(w, from)
