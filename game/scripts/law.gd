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
var gun_tpl: Node3D
var warned_t = 0.0
var callers = []           # {w, t, ev}
const SEV = {"gunshot": 1.0, "assault": 1.0, "carjack": 1.2, "hit_and_run": 1.5, "murder": 2.2, "attack_police": 3.0, "kill_police": 4.0, "trespass": 0.5, "vandalism": 0.6, "break_in": 0.9}

func setup(m, data_dir: String) -> void:
	main = m
	# the officers: the men's MakeHuman body in an NYPD navy uniform, with that body's own baked clips
	# (an OREZ Forge officer, forge_officer.glb, is used as he is when present: real uniform, same bone names)
	var forge = FileAccess.file_exists(data_dir + "/npcs/forge_officer.glb")
	var p = data_dir + ("/npcs/forge_officer.glb" if forge else "/npcs/npc_10.glb")
	if FileAccess.file_exists(p):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(p, st) == OK:
			officer_tpl = doc.generate_scene(st)
			if not forge: _uniform(officer_tpl)
			var own = main.peds._find_anim(officer_tpl) if main.peds else null
			if own and own.get_animation_library_list().size() > 0 and own.get_animation_list().size() > 2:
				officer_lib = own.get_animation_library(own.get_animation_library_list()[0]).duplicate(true)
				for an in officer_lib.get_animation_list():
					if an in ["walk", "run", "idle", "idle2", "look", "dash"]: officer_lib.get_animation(an).loop_mode = Animation.LOOP_LINEAR
				own.get_parent().remove_child(own); own.free()
	if officer_lib == null and main.peds and main.peds.libs.has("m"): officer_lib = main.peds.libs["m"].lib
	var gp = data_dir + "/weapons/pistol.glb"
	if FileAccess.file_exists(gp):
		var d2 = GLTFDocument.new(); var s2 = GLTFState.new()
		if d2.append_from_file(gp, s2) == OK: gun_tpl = d2.generate_scene(s2)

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
# How they decide (every frame, per officer):
#  - Only a reported or seen crime brings them. A minor one (a punch, trespass, a broken door) and Vikas unarmed: they come
#    to ARREST him - guns holstered, run up, and if he stands still next to them for a moment he is cuffed (BUSTED).
#  - A gun in his hand, shots fired, a killing, an attack on police, or 2+ stars: it is LETHAL. They shout a warning first,
#    take cover behind their car if he is close, close in to about 18 m if he is far, and the two partners take turns: one
#    fires while the other moves. They do not shoot with a civilian in the line of fire, they do not shoot at a moving car
#    below 3 stars (crossfire on a city street), and they reload after 15 rounds.
#  - Lost sight of him: they walk to where he was last seen and look around.
#  - Hit but not down: they flinch and stop shooting for a moment.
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
		n.global_position = car_body.global_position + b.x * side * 1.3
		var gun: Node3D
		if gun_tpl: gun = gun_tpl.duplicate()
		else:
			gun = MeshInstance3D.new(); var bm = BoxMesh.new(); bm.size = Vector3(0.035, 0.12, 0.19); gun.mesh = bm
		n.add_child(gun); gun.visible = false
		var ik = null
		var sk = body.find_children("*", "Skeleton3D", true, false)
		if sk.size():
			ik = preload("res://scripts/aim_ik.gd").new(); sk[0].add_child(ik)
		officers.append({"node": n, "ap": ap, "state": "arrive", "cover": Vector3.ZERO, "t": 0.0, "fire_t": randf_range(0.8, 1.6), "car": car_body,
			"hp": 60.0, "dead": false, "gun": gun, "y": n.global_position.y, "ik": ik, "aim_w": 0.0, "mag": 15, "reload": 0.0, "flinch": 0.0,
			"role": int(side > 0.0), "near_t": 0.0, "look": 0.0})

func lethal() -> bool:
	if main.wanted >= 2: return true
	if main.player.weapon and main.player.weapon.drawn and main.player.in_vehicle == null: return true
	for ev in events:
		if ev.t < 60.0 and ev.type in ["gunshot", "murder", "attack_police", "kill_police"]: return true
	return false

func _civilian_in_line(a: Vector3, b: Vector3) -> bool:
	if main.peds == null: return false
	var d = b - a; var L = d.length()
	if L < 0.1: return false
	d /= L
	for w in main.peds.walkers:
		if w.get("dead", false): continue
		var p: Vector3 = w.node.global_position + Vector3(0, 1.1, 0)
		var t = (p - a).dot(d)
		if t > 0.5 and t < L - 0.5 and (a + d * t).distance_to(p) < 1.2: return true
	return false

func _officers(dt: float, pp: Vector3) -> void:
	if officers.is_empty(): return
	var space = get_viewport().world_3d.direct_space_state
	var deadly = lethal()
	var phase = int(Time.get_ticks_msec() / 4000) % 2          # partners swap moving / covering every 4 s
	warned_t -= dt
	var pl = main.player
	for i in range(officers.size() - 1, -1, -1):
		var o = officers[i]; var n: Node3D = o.node
		if o.dead:
			o.t += dt
			if o.t > 25.0: n.queue_free(); officers.remove_at(i)
			continue
		if main.wanted == 0 or n.global_position.distance_to(pp) > 220.0:
			o.t += dt
			o.gun.visible = false
			if o.ap.has_animation("idle") and o.ap.current_animation != "idle": o.ap.play("idle", 0.3)
			if o.t > 6.0: n.queue_free(); officers.remove_at(i)
			continue
		o.t = 0.0
		o.flinch = max(0.0, o.flinch - dt)
		if o.reload > 0.0:
			o.reload -= dt
			if o.reload <= 0.0: o.mag = 15
		var to_p = pp - n.global_position; to_p.y = 0
		var dist = to_p.length()
		var eye = n.global_position + Vector3(0, 1.55, 0)
		var sees = dist < 70.0 and _los(eye, pp + Vector3(0, 1.2, 0))
		if sees: seen_t = 0.0; last_seen = pp
		var cover_ok = is_instance_valid(o.car)
		if cover_ok:
			var away = (o.car.global_position - pp); away.y = 0
			o.cover = o.car.global_position + away.normalized() * 1.7 + o.car.global_transform.basis.x * (0.8 if o.role == 0 else -0.8)
		# where to go
		var goal: Vector3 = n.global_position
		var aiming = false
		if not sees:
			goal = last_seen; o.state = "search"
		elif not deadly:
			o.state = "arrest"; goal = pp
		else:
			aiming = true
			if dist < 25.0 and cover_ok: o.state = "cover"; goal = o.cover
			elif dist > 18.0 and o.role != phase: o.state = "advance"; goal = pp - to_p.normalized() * 16.0
			else: o.state = "hold"
			if warned_t <= 0.0 and main.hud and main.hud.has_method("flash_message"):
				main.hud.flash_message("NYPD!  DROP THE WEAPON!" if pl.weapon and pl.weapon.drawn else "NYPD!  GET ON THE GROUND!", Color(0.5, 0.7, 1.0)); warned_t = 25.0
		var mv = goal - n.global_position; mv.y = 0
		var spd = 0.0
		var stop_at = 1.4 if o.state == "arrest" else 0.6
		if mv.length() > stop_at and o.flinch <= 0.0:
			if o.state == "search": spd = 1.6 if mv.length() < 10.0 else 3.4
			elif aiming: spd = 2.0 if mv.length() < 6.0 else 3.8          # moving with the gun up is slower
			else: spd = 4.2 if mv.length() > 3.0 else 1.5
			n.global_position += mv.normalized() * min(spd * dt, mv.length())
		# feet on the ground
		var q = PhysicsRayQueryParameters3D.create(n.global_position + Vector3(0, 1.5, 0), n.global_position + Vector3(0, -3, 0)); q.collision_mask = 1
		var h = space.intersect_ray(q)
		if not h.is_empty(): o.y = lerp(o.y, h.position.y, min(1.0, dt * 10.0)); n.global_position.y = o.y
		# searching: stop now and then and look around
		if o.state == "search" and mv.length() < 2.0:
			o.look += dt
			n.rotate_y(sin(o.look * 0.9) * dt * 0.8)
		else:
			var face = to_p if (sees and (aiming or o.state == "arrest")) else mv
			if face.length() > 0.1:
				var want = Basis.looking_at(-face.normalized(), Vector3.UP)
				n.global_basis = n.global_basis.slerp(want, clamp(dt * 8.0, 0.0, 1.0)).orthonormalized()
		var clip = "run" if spd > 2.5 else ("walk" if spd > 0.1 else "idle")
		if o.ap.has_animation(clip) and o.ap.current_animation != clip: o.ap.play(clip, 0.25)
		if o.ap.current_animation == "walk": o.ap.speed_scale = clamp(spd / 1.2, 0.6, 1.6)
		else: o.ap.speed_scale = 1.0
		# the gun: holstered for an arrest, up in both hands toward him when it is lethal
		o.aim_w = move_toward(o.aim_w, 1.0 if aiming and sees else 0.0, dt * 3.0)
		var gun: Node3D = o.gun
		var fwd = n.global_transform.basis.z * -1.0
		var right = n.global_transform.basis.x * -1.0
		var sh = n.global_position + Vector3(0, 1.42, 0) + right * 0.17
		var target = (pl.in_vehicle.global_position + Vector3(0, 0.8, 0)) if pl.in_vehicle else pp + Vector3(0, 1.2, 0)
		var aim = (target - sh).normalized() if o.aim_w > 0.5 else (fwd + Vector3.DOWN * 0.9).normalized()
		gun.visible = aiming or o.aim_w > 0.05
		var g = sh + aim * 0.48 - right * 0.06 - Vector3(0, 0.03, 0)
		if o.aim_w < 0.5: g = n.global_position + Vector3(0, 1.0, 0) + fwd * 0.25 + right * 0.18
		gun.global_transform = Transform3D(Basis.looking_at(-aim, Vector3.UP), g)
		if o.ik:
			o.ik.weight = o.aim_w; o.ik.aim_dir = aim; o.ik.gun_fwd = aim; o.ik.grip = g - Vector3(0, 0.03, 0)
			o.ik.support = g - Vector3(0, 0.06, 0) - right * 0.035
		# arrest: next to him and he isn't running -> cuffs
		if o.state == "arrest" and dist < 1.9 and pl.in_vehicle == null and pl.velocity.length() < 1.5:
			o.near_t += dt
			if o.near_t > 1.6: main._busted(); return
		else: o.near_t = max(0.0, o.near_t - dt)
		# fire
		o.fire_t -= dt
		if not aiming or not sees or o.flinch > 0.0 or o.reload > 0.0 or o.aim_w < 0.8: continue
		if pl.in_vehicle and main.wanted < 3 and pl.in_vehicle.linear_velocity.length() > 3.0: continue
		if o.state == "advance" and dist > 30.0: continue
		if o.fire_t <= 0.0 and dist < 60.0:
			o.fire_t = randf_range(0.45, 1.2)
			var muzzle = gun.global_transform * Vector3(0, 0.03, 0.17)
			if _civilian_in_line(muzzle, target): o.fire_t = 0.4; continue
			o.mag -= 1
			if o.mag <= 0: o.reload = 2.2
			_officer_shot(o, muzzle, target, dist)

func _officer_shot(o, from: Vector3, pp: Vector3, dist: float) -> void:
	var au = main.get_tree().get_first_node_in_group("audio")
	if au: au.play_at("pistol", from, 4.0, 1.05, 0.06)
	var w = main.player.weapon
	if w and w.has_method("muzzle_flash_at"): w.muzzle_flash_at(from, o.gun.global_transform.basis.z)
	var pl = main.player
	var mv = pl.velocity.length() if not pl.in_vehicle else pl.in_vehicle.linear_velocity.length()
	var p_hit = clamp(0.5 - dist * 0.007 - mv * 0.04 - (0.15 if o.state == "advance" else 0.0), 0.06, 0.5)
	if randf() < p_hit:
		if pl.in_vehicle and pl.in_vehicle.has_method("bullet_hit"): pl.in_vehicle.bullet_hit(pp, Vector3.UP, 20.0)
		if w: w._tracer(from, pp)
		pl.damage(randf_range(7.0, 13.0) * (0.4 if pl.in_vehicle else 1.0), from)
	else:
		# a miss strikes something near him
		var miss = pp + Vector3(randf_range(-1.5, 1.5), randf_range(-0.8, 1.0), randf_range(-1.5, 1.5))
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
	of.hp -= dmg; of.flinch = 0.7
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
