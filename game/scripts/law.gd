extends Node
# Crime, witnesses and the police.
# Nothing happens by magic: a crime is an event at a place and time. People who see or hear it react (run, cower, freeze,
# film it on their phone) and some of them call 911 a few seconds later; officers who see it themselves react at once.
# Only a reported or seen crime brings the police. The dispatcher sends cruisers to where it happened; they search there,
# and only chase Vikas once an officer actually sees him. If they lose him they search the last place he was seen, widen
# the search, and finally give up. Officers get out near him, take cover behind their car and shoot back.
var main
var events = []            # {type, pos, t, sev, reported}
var heat = 0.0             # 0..5 continuous; main.wanted = ceil
var last_seen = Vector3.ZERO
var seen_t = 999.0         # seconds since an officer last saw him
var search_r = 60.0
var officers = []          # {node, ap, state, cover, t, fire_t, car, hp, dead}
var officer_tpl: Node3D
var officer_lib: AnimationLibrary
var callers = []           # {w, t, ev}
const SEV = {"gunshot": 1.0, "assault": 1.0, "carjack": 1.2, "hit_and_run": 1.5, "murder": 2.2, "attack_police": 3.0, "kill_police": 4.0, "trespass": 0.5, "vandalism": 0.6, "break_in": 0.9}

func setup(m, data_dir: String) -> void:
	main = m
	# the officers: the men's MakeHuman body in an NYPD navy uniform
	var p = data_dir + "/npcs/npc_10.glb"
	if FileAccess.file_exists(p):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(p, st) == OK:
			officer_tpl = doc.generate_scene(st); _uniform(officer_tpl)
	if main.peds and main.peds.libs.has("m"): officer_lib = main.peds.libs["m"].lib
	elif main.player.anim: officer_lib = main.player.anim.get_animation_library("")

func _uniform(n) -> void:
	if n is MeshInstance3D:
		for i in n.mesh.get_surface_count():
			var mt = n.mesh.surface_get_material(i)
			if mt is StandardMaterial3D:
				var nm = String(mt.resource_name).to_lower()
				if not ("body" in nm or "skin" in nm or "eye" in nm or "hair" in nm or "brow" in nm or "lash" in nm or "teeth" in nm or "afro" in nm or "high-poly" in nm):
					var u = mt.duplicate(); u.albedo_color = Color(0.08, 0.1, 0.2) if not "shoe" in nm else Color(0.02, 0.02, 0.02); u.albedo_texture = null
					u.roughness = 0.75; n.set_surface_override_material(i, u)
	for c in n.get_children(): _uniform(c)

# ---------------------------------------------------------------- crimes
func crime(type: String, pos: Vector3) -> void:
	var ev = {"type": type, "pos": pos, "t": 0.0, "sev": SEV.get(type, 1.0), "reported": false}
	events.append(ev)
	if events.size() > 30: events.pop_front()
	var loud = type in ["gunshot", "murder", "kill_police", "hit_and_run", "break_in"]
	# witnesses: anyone close enough to see it, or to hear a gunshot
	if main.peds:
		for w in main.peds.walkers:
			if w.get("dead", false): continue
			var d = w.node.global_position.distance_to(pos)
			var sees = d < 35.0 and _los(w.node.global_position + Vector3(0, 1.6, 0), pos + Vector3(0, 1.2, 0))
			if not (sees or (loud and d < 90.0)): continue
			main.peds.react(w, pos, type)
			if sees and randf() < (0.35 if d < 15.0 else 0.2) and callers.size() < 4:
				callers.append({"w": w, "t": randf_range(3.0, 9.0), "ev": ev})
	# police who see it themselves
	if _police_sees(pos): _report(ev, true)

func _report(ev, by_officer := false) -> void:
	if ev.reported: return
	ev.reported = true
	heat = min(5.0, max(heat, ev.sev) + (0.5 if heat >= ev.sev else 0.0))
	if by_officer: seen_t = 0.0; last_seen = main.player.global_position
	else:
		# a 911 call gives the place of the crime, not where he is now
		last_seen = ev.pos; seen_t = 15.0; search_r = 50.0

func _los(a: Vector3, b: Vector3) -> bool:
	var q = PhysicsRayQueryParameters3D.create(a, b); q.collision_mask = 1
	return get_viewport().world_3d.direct_space_state.intersect_ray(q).is_empty()

func _police_sees(pos: Vector3) -> bool:
	if main.traffic and "cars" in main.traffic:
		for c in main.traffic.cars:
			if c.has("police") and is_instance_valid(c.body):
				var cp = c.body.global_position + Vector3(0, 1.4, 0)
				if cp.distance_to(pos) < 55.0 and _los(cp, pos + Vector3(0, 1.2, 0)): return true
	for o in officers:
		if not o.dead and o.node.global_position.distance_to(pos) < 60.0 and _los(o.node.global_position + Vector3(0, 1.6, 0), pos + Vector3(0, 1.2, 0)): return true
	return false

# ---------------------------------------------------------------- every frame
var look_t = 0.0
func _physics_process(dt: float) -> void:
	if main == null or main.player == null: return
	for ev in events: ev.t += dt
	for i in range(callers.size() - 1, -1, -1):
		var c = callers[i]
		if c.w.get("dead", false): callers.remove_at(i); continue
		c.t -= dt
		if c.t <= 0.0:
			_report(c.ev); callers.remove_at(i)
	var pp: Vector3 = main.player.in_vehicle.global_position if main.player.in_vehicle else main.player.global_position
	if main.inside: pp = Vector3(1e6, 0, 1e6)          # nobody sees him in the lab
	seen_t += dt
	look_t -= dt
	if heat > 0.0 and look_t <= 0.0:
		look_t = 0.4
		if _police_sees(pp): seen_t = 0.0; last_seen = pp; search_r = 40.0
	# wanted level: fades only while no officer sees him; faster at low heat
	if heat > 0.0 and seen_t > 6.0:
		heat = max(0.0, heat - dt * (0.06 if seen_t < 30.0 else 0.12))
		search_r = min(400.0, search_r + dt * 6.0)
	main.wanted = int(ceil(heat - 0.001)) if heat > 0.01 else 0
	_officers(dt, pp)

# where cruisers should go: straight at him if he was just seen, otherwise to the search area
func target_for_police() -> Vector3:
	if seen_t < 3.0: return last_seen
	var a = Time.get_ticks_msec() * 0.0002
	return last_seen + Vector3(cos(a), 0, sin(a)) * min(search_r, 120.0)

func knows_where() -> bool: return seen_t < 8.0

# ---------------------------------------------------------------- officers on foot
func cruiser_arrived(car_body: Node3D) -> void:
	# two officers get out when a chasing cruiser stops near him
	if officer_tpl == null or officers.size() >= 8: return
	if car_body.has_meta("unloaded"): return
	car_body.set_meta("unloaded", true)
	for side in [-1.0, 1.0]:
		var n = Node3D.new(); main.add_child(n)
		var body = officer_tpl.duplicate(); n.add_child(body)
		var ap = AnimationPlayer.new(); body.add_child(ap)
		if officer_lib: ap.root_node = NodePath(".."); ap.add_animation_library("", officer_lib); ap.play("idle")
		var b: Basis = car_body.global_transform.basis
		n.global_position = car_body.global_position + b.x * side * 1.3 + Vector3(0, 0.0, 0)
		var gun = MeshInstance3D.new(); var bm = BoxMesh.new(); bm.size = Vector3(0.035, 0.12, 0.19); gun.mesh = bm
		var gm = StandardMaterial3D.new(); gm.albedo_color = Color(0.03, 0.03, 0.03); gm.metallic = 0.6; gun.material_override = gm; n.add_child(gun)
		officers.append({"node": n, "ap": ap, "state": "cover", "cover": Vector3.ZERO, "t": 0.0, "fire_t": randf_range(1.0, 2.0), "car": car_body, "hp": 60.0, "dead": false, "gun": gun, "y": n.global_position.y})

func _officers(dt: float, pp: Vector3) -> void:
	var space = get_viewport().world_3d.direct_space_state
	for i in range(officers.size() - 1, -1, -1):
		var o = officers[i]; var n: Node3D = o.node
		if o.dead:
			o.t += dt
			if o.t > 25.0: n.queue_free(); officers.remove_at(i)
			continue
		if main.wanted == 0 or n.global_position.distance_to(pp) > 220.0:
			o.t += dt
			if o.t > 6.0: n.queue_free(); officers.remove_at(i)
			continue
		var to_p = pp - n.global_position; to_p.y = 0
		var sees = to_p.length() < 70.0 and _los(n.global_position + Vector3(0, 1.5, 0), pp + Vector3(0, 1.2, 0))
		if sees: seen_t = 0.0; last_seen = pp
		# cover: the side of their car away from him
		if is_instance_valid(o.car):
			var away = (o.car.global_position - pp); away.y = 0
			o.cover = o.car.global_position + away.normalized() * 1.7 + o.car.global_transform.basis.x * (0.8 if i % 2 == 0 else -0.8)
		var goal: Vector3 = o.cover if (sees or not is_instance_valid(o.car)) else last_seen
		if not is_instance_valid(o.car): goal = last_seen
		var mv = goal - n.global_position; mv.y = 0
		var spd = 0.0
		if mv.length() > 0.6:
			spd = 3.6 if mv.length() > 4.0 else 1.4
			n.global_position += mv.normalized() * spd * dt
		# feet on the ground
		var q = PhysicsRayQueryParameters3D.create(n.global_position + Vector3(0, 1.5, 0), n.global_position + Vector3(0, -3, 0)); q.collision_mask = 1
		var h = space.intersect_ray(q)
		if not h.is_empty(): o.y = lerp(o.y, h.position.y, min(1.0, dt * 10.0)); n.global_position.y = o.y
		var face = to_p if sees else mv
		if face.length() > 0.1: n.look_at(n.global_position - face.normalized(), Vector3.UP)
		var clip = "run" if spd > 2.0 else ("walk" if spd > 0.1 else "idle")
		if o.ap.has_animation(clip) and o.ap.current_animation != clip: o.ap.play(clip, 0.25)
		# the gun in the right hand, held out toward him
		var fwd = -n.global_transform.basis.z
		var gun: MeshInstance3D = o.gun
		gun.global_position = n.global_position + Vector3(0, 1.38, 0) + fwd * 0.55 + n.global_transform.basis.x * -0.15
		gun.look_at(gun.global_position + (pp + Vector3(0, 1.2, 0) - gun.global_position).normalized(), Vector3.UP)
		# fire: only with a clear line, in bursts, less accurate at range or at a moving target
		o.fire_t -= dt
		if sees and o.fire_t <= 0.0 and to_p.length() < 60.0:
			o.fire_t = randf_range(0.5, 1.3)
			_officer_shot(o, gun.global_position, pp, to_p.length())

func _officer_shot(o, from: Vector3, pp: Vector3, dist: float) -> void:
	var au = main.get_tree().get_first_node_in_group("audio")
	if au: au.play_at("pistol", from, 4.0, 1.05, 0.06)
	var mv = main.player.velocity.length() if not main.player.in_vehicle else main.player.in_vehicle.linear_velocity.length()
	var p_hit = clamp(0.5 - dist * 0.007 - mv * 0.04, 0.06, 0.5)
	if randf() < p_hit:
		main.player.damage(randf_range(7.0, 13.0), from)
	else:
		# a miss strikes something near him
		var miss = pp + Vector3(randf_range(-1.5, 1.5), randf_range(0.2, 2.0), randf_range(-1.5, 1.5))
		var w = main.player.weapon
		if w:
			var q = PhysicsRayQueryParameters3D.create(from, from + (miss - from).normalized() * 120.0); q.collision_mask = 1 | 4
			var h = get_viewport().world_3d.direct_space_state.intersect_ray(q)
			w._tracer(from, h.position if not h.is_empty() else miss)
			if not h.is_empty(): w._impact(h)

# bullets from the player: officers are 0.3 m capsules like everyone else
func ray_hit(o: Vector3, d: Vector3, max_d: float) -> Dictionary:
	var best = {}; var bd = max_d
	for of in officers:
		if of.dead: continue
		var p: Vector3 = of.node.global_position
		var t = (p - o).dot(d)
		if t < 0.0 or t > bd: continue
		var q = o + d * t
		if Vector2(q.x - p.x, q.z - p.z).length() < 0.32 and q.y > p.y and q.y < p.y + 1.85: bd = t; best = {"o": of, "dist": t, "point": q}
	return best

func hit_officer(of, dmg: float, dir: Vector3) -> void:
	of.hp -= dmg
	crime("attack_police", of.node.global_position)
	if of.hp <= 0.0:
		of.dead = true; of.t = 0.0; of.ap.pause(); of.gun.visible = false
		var n: Node3D = of.node
		n.global_transform = Transform3D(Basis(Vector3(dir.z, 0, -dir.x).normalized(), PI * 0.48) * n.global_transform.basis, n.global_position + Vector3(0, 0.15, 0))
		crime("kill_police", n.global_position)

func clear_all() -> void:
	heat = 0.0; main.wanted = 0; seen_t = 999.0; callers.clear()
	for o in officers: o.node.queue_free()
	officers.clear()

func _exit_tree() -> void:
	if officer_tpl and is_instance_valid(officer_tpl) and not officer_tpl.is_inside_tree(): officer_tpl.free()
