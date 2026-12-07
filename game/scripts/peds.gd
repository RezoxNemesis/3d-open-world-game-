extends Node3D
# People on the sidewalks: MakeHuman New Yorkers (Blender, MPFB) walking along both sides of every street near the player, with
# the hero's motion capture, their own pace, stopping now and then, turning at corners.
var city
var people = []           # Node3D scenes, one per kind (templates)
var anim_lib: AnimationLibrary
var walkers = []
var MAX = 36
const RADIUS = 170.0
var segs = []

func setup(c, data_dir: String, hero_anim: AnimationPlayer) -> void:
	city = c
	if hero_anim: anim_lib = hero_anim.get_animation_library("")
	var meta_p = data_dir + "/npcs/npcs.json"
	if not FileAccess.file_exists(meta_p): return
	for m in JSON.parse_string(FileAccess.get_file_as_string(meta_p)):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(data_dir + "/npcs/" + m.file, st) == OK:
			var sc = doc.generate_scene(st); _materials(sc); people.append(sc)
	for r in city.man.get("roads", []):
		if r.k == "service": continue
		var P = PackedVector3Array()
		for q in r.pts: P.append(Vector3(float(q[0]), float(q[2]) + 0.15, -float(q[1])))
		if P.size() >= 2: segs.append({"pts": P, "w": float(r.w), "a": r.a, "b": r.b})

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
		var s = segs[randi() % segs.size()]
		var i = randi() % (s.pts.size() - 1)
		var a = s.pts[i]; var b = s.pts[i + 1]
		if Vector2(a.x - f.x, a.z - f.z).length() > RADIUS or Vector2(a.x - f.x, a.z - f.z).length() < 25.0: continue
		var side = 1.0 if randf() < 0.5 else -1.0
		var p = people[randi() % people.size()].duplicate()
		add_child(p)
		var ap = AnimationPlayer.new(); p.add_child(ap)
		if anim_lib: ap.root_node = NodePath(".."); ap.add_animation_library("", anim_lib); ap.play("walk"); ap.seek(randf() * 1.2, true)
		var spd = randf_range(1.05, 1.55)
		ap.speed_scale = spd / 1.17
		walkers.append({"node": p, "anim": ap, "seg": s, "i": i, "k": 0.0, "dir": 1 if randf() < 0.5 else -1, "side": side, "speed": spd, "off": s.w * 0.5 + randf_range(1.4, 3.2), "pause": 0.0})
		return

func _physics_process(dt):
	if walkers.size() < MAX: _spawn()
	var f = city.focus
	for wi in range(walkers.size() - 1, -1, -1):
		var w = walkers[wi]; var s = w.seg; var P = s.pts
		if w.pause > 0.0:
			w.pause -= dt
			if w.pause <= 0.0: w.anim.play("walk", 0.4)
			continue
		var a = P[w.i]; var b = P[w.i + 1]; var L = max(0.01, a.distance_to(b))
		w.k += w.speed * dt / L * w.dir
		if w.k > 1.0 or w.k < 0.0:
			w.i += w.dir; w.k = 0.0 if w.dir > 0 else 1.0
			if w.i < 0 or w.i >= P.size() - 1:
				w.dir = -w.dir; w.i = clamp(w.i, 0, P.size() - 2); w.side = -w.side   # turn round the corner onto the other side
			if randf() < 0.04: w.pause = randf_range(2.0, 6.0); w.anim.play("idle", 0.4)
			a = P[w.i]; b = P[w.i + 1]
		var p = a.lerp(b, clamp(w.k, 0.0, 1.0)); var t = (b - a).normalized() * w.dir
		var right = Vector3(-t.z, 0, t.x) * -1.0
		var pos = p + right * w.off * w.side * float(w.dir)
		w.node.global_position = pos
		w.node.look_at(pos - t, Vector3.UP)
		if Vector2(pos.x - f.x, pos.z - f.z).length() > RADIUS + 60.0:
			w.node.queue_free(); walkers.remove_at(wi)
