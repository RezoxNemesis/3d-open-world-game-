extends Node3D
# People on the sidewalks: MakeHuman New Yorkers (Blender, MPFB) walking along both sides of every street near the player, with
# the hero's motion capture, their own pace, stopping now and then, turning at corners.
var city
var people = []           # Node3D scenes, one per kind (templates)
var people_lo = []        # the same people at a quarter of the triangles, for beyond 18 m
var anim_lib: AnimationLibrary
var walkers = []
var MAX = 70
const RADIUS = 150.0
var segs = []
var grid = {}             # 50 m cell -> [[segment, point index]] so spawning only looks near the camera
const CELL = 50.0

func setup(c, data_dir: String, hero_anim: AnimationPlayer) -> void:
	city = c
	if hero_anim: anim_lib = hero_anim.get_animation_library("")
	var meta_p = data_dir + "/npcs/npcs.json"
	if not FileAccess.file_exists(meta_p): return
	for m in JSON.parse_string(FileAccess.get_file_as_string(meta_p)):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(data_dir + "/npcs/" + m.file, st) == OK:
			var sc = doc.generate_scene(st); _materials(sc); people.append(sc)
			var lo = null
			var lf = data_dir + "/npcs/" + String(m.file).replace(".glb", "_lo.glb")
			if FileAccess.file_exists(lf):
				var d2 = GLTFDocument.new(); var s2 = GLTFState.new()
				if d2.append_from_file(lf, s2) == OK: lo = d2.generate_scene(s2); _materials(lo)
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

func _materials(n):
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var m = n.mesh.surface_get_material(i)
			if m is StandardMaterial3D:
				var nm = String(m.resource_name).to_lower()
				if "hair" in nm or "eyebrow" in nm or "eyelash" in nm:
					m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; m.alpha_scissor_threshold = 0.35; m.cull_mode = BaseMaterial3D.CULL_DISABLED
	for c in n.get_children(): _materials(c)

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
		_vis(hi, 0.0, 18.0 if people_lo[k] else 0.0)
		if people_lo[k]:
			var lo = people_lo[k].duplicate(); p.add_child(lo); _vis(lo, 18.0, 0.0)
		var gy = _ground(a)
		if gy != null: a.y = gy
		var aps = []
		for c in p.get_children():
			var ap = AnimationPlayer.new(); c.add_child(ap); aps.append(ap)
			if anim_lib: ap.root_node = NodePath(".."); ap.add_animation_library("", anim_lib); ap.play("walk"); ap.seek(randf() * 1.2, true)
		var ap = aps[0]
		var spd = randf_range(1.05, 1.55)
		for x in aps: x.speed_scale = spd / 1.17
		walkers.append({"node": p, "anim": ap, "aps": aps, "gy": a.y, "y": a.y, "gt": randf() * 0.5, "seg": s, "i": i, "k": 0.0, "dir": 1 if randf() < 0.5 else -1, "side": side, "speed": spd, "off": s.w * 0.5 + randf_range(1.4, 3.2), "pause": 0.0})
		return

func _physics_process(dt):
	for _k in 3:
		if walkers.size() < MAX: _spawn()
	var f = city.focus
	for wi in range(walkers.size() - 1, -1, -1):
		var w = walkers[wi]; var s = w.seg; var P = s.pts
		if w.get("scared", 0.0) > 0.0:
			w.scared -= dt
			if w.scared <= 0.0:
				w.speed = randf_range(1.05, 1.55)
				for x in w.aps: x.play("walk", 0.5); x.speed_scale = w.speed / 1.17
		if w.pause > 0.0:
			w.pause -= dt
			if w.pause <= 0.0:
				for x in w.aps: x.play("walk", 0.4)
			continue
		var a = P[w.i]; var b = P[w.i + 1]; var L = max(0.01, a.distance_to(b))
		w.k += w.speed * dt / L * w.dir
		if w.k > 1.0 or w.k < 0.0:
			w.i += w.dir; w.k = 0.0 if w.dir > 0 else 1.0
			if w.i < 0 or w.i >= P.size() - 1:
				w.dir = -w.dir; w.i = clamp(w.i, 0, P.size() - 2); w.side = -w.side   # turn round the corner onto the other side
			if randf() < 0.04:
				w.pause = randf_range(2.0, 6.0)
				for x in w.aps: x.play("idle", 0.4)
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
		if Vector2(pos.x - f.x, pos.z - f.z).length() > RADIUS + 60.0:
			w.node.queue_free(); walkers.remove_at(wi)

func _vis(n, begin: float, end: float):
	if n is GeometryInstance3D:
		n.visibility_range_begin = begin; n.visibility_range_end = end
		n.visibility_range_begin_margin = 1.0 if begin > 0.0 else 0.0; n.visibility_range_end_margin = 1.0 if end > 0.0 else 0.0
		n.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		if begin > 0.0: n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for c in n.get_children(): _vis(c, begin, end)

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
