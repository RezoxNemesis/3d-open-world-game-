extends Node3D
# Vikas's pistol. Right mouse aims over the shoulder, left mouse fires (also from the hip, which raises the gun first),
# R reloads, 1 draws / holsters. Every shot is a ray from the centre of the screen, checked again from the muzzle so walls
# in between stop it; it leaves a hole, sparks or dust, a tracer, a muzzle flash, an ejected brass case, recoil and sound.
var player
var cam_rig
var main
var gun: Node3D
var slide: Node3D
var slide_base = Vector3.ZERO
var arsenal = {}            # name -> {node, info, slide, slide_base, ammo, reserve}
var current = ""
var info = {"mag": 17, "rpm": 420, "damage": 34, "muzzle": [0, -0.156, 0.028], "eject": [0.012, -0.038, 0.042]}
var ik
var drawn = false
var aiming = false
var weight = 0.0
var ammo = 17
var reserve = 85
var cool = 0.0
var reloading = 0.0
var spread = 0.0
var hit_marker = 0.0
var flash: OmniLight3D
var flash_q: MeshInstance3D
var flash_t = 0.0
var holes = []; var hole_i = 0
var hole_tex: ImageTexture
var shells = []; var shell_i = 0
var tracers = []
var sparks = []; var spark_i = 0
var shot_snd: AudioStreamWAV
var snd: AudioStreamPlayer3D
const RELOAD_T = 1.7

func setup(p, rig, m, data_dir: String) -> void:
	player = p; cam_rig = rig; main = m
	for wname in ["pistol", "rifle"]:
		var node = Node3D.new(); add_child(node); node.visible = false
		var winfo = {"mag": 17, "rpm": 420, "damage": 34, "auto": false}
		var sl = null
		var gp = data_dir + "/weapons/" + wname + ".glb"
		if not FileAccess.file_exists(gp): continue
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(gp, st) == OK:
			var sc = doc.generate_scene(st); node.add_child(sc)
			sl = sc.find_child("PistolSlide", true, false)
		if FileAccess.file_exists(data_dir + "/weapons/" + wname + ".json"):
			var j = JSON.parse_string(FileAccess.get_file_as_string(data_dir + "/weapons/" + wname + ".json"))
			for k in j: winfo[k] = j[k]
		arsenal[wname] = {"node": node, "info": winfo, "slide": sl, "slide_base": sl.position if sl else Vector3.ZERO,
			"ammo": int(winfo.mag), "reserve": int(winfo.mag) * (5 if wname == "pistol" else 4)}
	_select("pistol")
	# the aim pose runs on the hero's skeleton after the clip
	var sk = _find_skel(player.model) if player.model else null
	if sk:
		ik = preload("res://scripts/aim_ik.gd").new(); sk.add_child(ik)
	# muzzle flash: a short warm light and a star of hot gas
	flash = OmniLight3D.new(); flash.light_color = Color(1.0, 0.72, 0.38); flash.omni_range = 7.0; flash.light_energy = 0.0; flash.shadow_enabled = false; add_child(flash)
	flash_q = MeshInstance3D.new(); var qm = QuadMesh.new(); qm.size = Vector2(0.22, 0.22); flash_q.mesh = qm
	var fm = StandardMaterial3D.new(); fm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; fm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; fm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED; fm.albedo_texture = _flash_tex(); fm.albedo_color = Color(1.0, 0.8, 0.5)
	flash_q.material_override = fm; flash_q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; flash_q.visible = false; add_child(flash_q)
	hole_tex = _hole_tex()
	for i in 80:
		var d = Decal.new(); d.size = Vector3(0.09, 0.12, 0.09); d.texture_albedo = hole_tex; d.visible = false; d.cull_mask = 1
		d.upper_fade = 0.2; d.lower_fade = 0.2; add_child(d); d.top_level = true; holes.append(d)
	var brass = StandardMaterial3D.new(); brass.albedo_color = Color(0.78, 0.6, 0.28); brass.metallic = 1.0; brass.roughness = 0.3
	var cm = CylinderMesh.new(); cm.top_radius = 0.0048; cm.bottom_radius = 0.0048; cm.height = 0.019; cm.radial_segments = 8; cm.material = brass
	for i in 14:
		var rb = RigidBody3D.new(); rb.collision_layer = 0; rb.collision_mask = 1; rb.mass = 0.01; rb.continuous_cd = true
		var cs = CollisionShape3D.new(); var sh = CylinderShape3D.new(); sh.radius = 0.005; sh.height = 0.02; cs.shape = sh; rb.add_child(cs)
		var mi = MeshInstance3D.new(); mi.mesh = cm; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; rb.add_child(mi)
		rb.top_level = true; rb.freeze = true; rb.visible = false; add_child(rb); shells.append(rb)
	var tm = StandardMaterial3D.new(); tm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; tm.albedo_color = Color(1.0, 0.85, 0.55); tm.emission_enabled = true
	tm.emission = Color(1.0, 0.75, 0.4); tm.emission_energy_multiplier = 6.0; tm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	for i in 6:
		var t = MeshInstance3D.new(); var bm = BoxMesh.new(); bm.size = Vector3(0.012, 0.012, 1.0); t.mesh = bm; t.material_override = tm.duplicate()
		t.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; t.top_level = true; t.visible = false; add_child(t); tracers.append([t, 0.0])
	for i in 8:
		var pp = GPUParticles3D.new(); pp.one_shot = true; pp.emitting = false; pp.amount = 18; pp.lifetime = 0.45; pp.explosiveness = 1.0; pp.top_level = true
		var pm = ParticleProcessMaterial.new(); pm.direction = Vector3(0, 0, 1); pm.spread = 50.0; pm.initial_velocity_min = 2.0; pm.initial_velocity_max = 7.0
		pm.gravity = Vector3(0, -9.8, 0); pm.scale_min = 0.5; pm.scale_max = 1.2; pp.process_material = pm
		var sm = QuadMesh.new(); sm.size = Vector2(0.012, 0.03)
		var smat = StandardMaterial3D.new(); smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; smat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		smat.albedo_color = Color(1.0, 0.8, 0.45); smat.emission_enabled = true; smat.emission = Color(1.0, 0.6, 0.2); smat.emission_energy_multiplier = 5.0; sm.material = smat
		pp.draw_pass_1 = sm; add_child(pp); sparks.append(pp)
	snd = AudioStreamPlayer3D.new(); snd.unit_size = 30.0; snd.max_polyphony = 4; add_child(snd)
	shot_snd = _synth_shot()

func _find_skel(n):
	if n is Skeleton3D: return n
	for c in n.get_children():
		var r = _find_skel(c)
		if r: return r
	return null

func _physics_process(dt: float) -> void:
	if player == null: return
	if player.in_vehicle:
		aiming = false; drawn = false; gun.visible = false; weight = 0.0
		if ik: ik.weight = 0.0
		return
	if Input.is_action_just_pressed("weapon_toggle"): _switch("pistol")
	if Input.is_action_just_pressed("weapon_2"): _switch("rifle")
	aiming = Input.is_action_pressed("aim") and not player.frozen
	var firing = Input.is_action_pressed("attack") and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if not bool(info.get("auto", false)) and not Input.is_action_just_pressed("attack"): firing = firing and cool < -0.25
	if aiming: drawn = true             # left click alone with no gun out is a punch (player.gd)
	if not drawn: firing = false
	if Input.is_action_just_pressed("reload") and ammo < int(info.mag) and reserve > 0 and reloading <= 0.0: _start_reload()
	var want = 1.0 if (aiming or firing or cool > -0.6) and drawn else 0.0
	if reloading > 0.0:
		reloading -= dt; want = 0.35
		if reloading <= 0.0:
			var n = min(int(info.mag) - ammo, reserve); ammo += n; reserve -= n
	weight = move_toward(weight, want, dt * (7.0 if want > weight else 3.0))
	cool -= dt
	spread = move_toward(spread, (0.004 if aiming else 0.014) + player.speed * 0.004, dt * 0.06)
	gun.visible = drawn
	_place_gun()
	if firing and drawn and weight > 0.8 and cool <= 0.0 and reloading <= 0.0:
		if ammo > 0: _fire()
		elif Input.is_action_just_pressed("attack"):
			_click()
			if reserve > 0: _start_reload()
	# effects decay
	flash_t -= dt
	flash.light_energy = max(0.0, flash_t) * 60.0; flash_q.visible = flash_t > 0.0
	for t in tracers:
		if t[1] > 0.0:
			t[1] -= dt; t[0].visible = t[1] > 0.0
			t[0].material_override.albedo_color.a = clamp(t[1] / 0.05, 0.0, 1.0)
	if slide: slide.position = slide.position.lerp(slide_base, 1.0 - exp(-30.0 * dt))
	hit_marker = max(0.0, hit_marker - dt)

func _aim_ray() -> Array:
	var cam: Camera3D = get_viewport().get_camera_3d()
	var o = cam.global_position; var d = -cam.global_transform.basis.z
	return [o, d]

func _place_gun() -> void:
	var r = _aim_ray(); var cam_o: Vector3 = r[0]; var cam_d: Vector3 = r[1]
	# the right shoulder from the body's own facing, not from the (already IK-bent) skeleton: reading the bent pose back
	# fed each frame's correction into the next and could twist him sideways
	var pf = Vector3(sin(player.yaw), 0, cos(player.yaw)); var pr = Vector3(-pf.z, 0, pf.x)
	var sh = player.global_position + Vector3(0, 1.42, 0) + pr * 0.17
	# what the crosshair is on, so the gun converges on it
	var target = cam_o + cam_d * 60.0
	var hit = _ray(cam_o + cam_d * 1.0, cam_o + cam_d * 400.0)
	if not hit.is_empty(): target = hit.position
	var fwd = (target - sh).normalized()
	var face = Vector3(fwd.x, 0, fwd.z).normalized()
	var left = Vector3.UP.cross(face).normalized()
	var g = sh + fwd * 0.62 + left * 0.09 + Vector3(0, 0.03, 0)      # arm out at shoulder height, gun just right of the eye line
	if current == "rifle": g = sh + fwd * 0.27 + left * 0.06 + Vector3(0, -0.06, 0)   # stock in the shoulder, cheek on the gun
	var basis = Basis.looking_at(-fwd, Vector3.UP)
	# idle carry: low ready, pointed at the ground ahead
	if weight < 0.999:
		var hip = player.global_position + Vector3(0, 1.0, 0) + face * 0.25 - left * 0.18
		var down = (face + Vector3.DOWN * 1.4).normalized()
		g = hip.lerp(g, weight); basis = Basis.looking_at(-down, Vector3.UP).slerp(basis, weight)
	gun.global_transform = Transform3D(basis, g)
	if ik:
		ik.weight = clamp(weight * 1.2, 0.0, 1.0) if drawn else 0.0
		ik.aim_dir = fwd; ik.gun_fwd = basis.z; ik.grip = g - basis.y * 0.03
		ik.support = g - basis.y * 0.06 + basis.x * 0.035 + basis.z * 0.015
		if current == "rifle":
			var sp: Array = info.get("support", [0, 0.012, 0.22]); ik.support = gun.global_transform * Vector3(sp[0], sp[1] - 0.03, sp[2])

func _ray(a: Vector3, b: Vector3) -> Dictionary:
	var q = PhysicsRayQueryParameters3D.create(a, b); q.collision_mask = 1 | 4; q.exclude = [player.get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(q)

func _fire() -> void:
	ammo -= 1; cool = 60.0 / float(info.rpm)
	var r = _aim_ray(); var o: Vector3 = r[0]; var d: Vector3 = r[1]
	d = (d + Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * spread).normalized()
	var mz: Array = info.get("muzzle", [0, 0.028, 0.162])
	if current == "pistol": mz = [0, 0.028, 0.162]
	var muzzle = gun.global_transform * Vector3(mz[0], mz[1], mz[2])
	var end = o + d * 800.0
	var hit = _ray(o + d * 0.5, end)
	var hp = end if hit.is_empty() else hit.position
	# the muzzle has to see the point too (a wall right beside the hero takes the bullet)
	var h2 = _ray(muzzle, hp + (hp - muzzle).normalized() * 0.05)
	if not h2.is_empty() and h2.position.distance_to(hp) > 0.3: hit = h2; hp = h2.position
	# officers and people in the line of fire before the wall
	var oh = main.law.ray_hit(o, d, o.distance_to(hp)) if main.law else {}
	if not oh.is_empty():
		hp = oh.point; hit = {}; main.law.hit_officer(oh.o, float(info.damage), d); hit_marker = 0.25; _blood(oh.point, d)
	var ph = main.peds.ray_hit(o, d, o.distance_to(hp)) if main.peds else {}
	if not ph.is_empty():
		hp = ph.point; hit = {}
		main.peds.kill(ph.w, d); hit_marker = 0.25
		if main.has_method("crime"): main.crime("murder", ph.point)
		_blood(ph.point, d)
	if not hit.is_empty(): _impact(hit)
	_tracer(muzzle, hp)
	flash_t = 0.045; flash.global_position = muzzle + gun.global_transform.basis.z * 0.08; flash_q.global_position = flash.global_position
	flash_q.rotation.z = randf() * TAU
	_eject()
	spread += 0.012
	if slide: slide.position = slide_base + Vector3(0, 0, -0.035)          # the slide cycles back (barrel is +Z)
	if current == "rifle": cam_rig.kick(0.009 + randf() * 0.005, randf_range(-0.004, 0.004))
	else: cam_rig.kick(0.018 + randf() * 0.008, randf_range(-0.006, 0.006))
	var au = get_tree().get_first_node_in_group("audio")
	var snd_key = "rifle" if current == "rifle" else "pistol"
	if au and au.has(snd_key): au.play_at(snd_key, muzzle, 6.0, 1.0, 0.05)
	else: snd.stream = shot_snd; snd.global_position = muzzle; snd.pitch_scale = randf_range(0.95, 1.05); snd.play()
	# witnesses and their reactions: law.gd
	if main.has_method("crime"): main.crime("gunshot", muzzle)

# someone else's shot (officers): the same flash at their muzzle
func muzzle_flash_at(p: Vector3, dir: Vector3) -> void:
	flash_t = 0.045; flash.global_position = p + dir * 0.06; flash_q.global_position = flash.global_position
	flash_q.rotation.z = randf() * TAU

func _impact(hit: Dictionary) -> void:
	var n: Vector3 = hit.normal; var p: Vector3 = hit.position
	var col = hit.collider
	var metal = col is AnimatableBody3D or col is VehicleBody3D
	if not metal:
		var dcl: Decal = holes[hole_i]; hole_i = (hole_i + 1) % holes.size()
		dcl.visible = true; dcl.global_position = p; dcl.size = Vector3(0.09, 0.12, 0.09); dcl.modulate = Color(1, 1, 1, 1)
		var up = n; var ref = Vector3.UP if abs(n.y) < 0.9 else Vector3.FORWARD
		var x = ref.cross(up).normalized(); var z = x.cross(up).normalized()
		dcl.global_transform = Transform3D(Basis(x, up, z).rotated(up, randf() * TAU), p)
	var sp: GPUParticles3D = sparks[spark_i]; spark_i = (spark_i + 1) % sparks.size()
	sp.global_position = p + n * 0.02
	sp.global_transform.basis = Basis.looking_at(-n, Vector3.UP if abs(n.y) < 0.9 else Vector3.FORWARD)
	var pm: ParticleProcessMaterial = sp.process_material
	var smat: StandardMaterial3D = sp.draw_pass_1.material
	if metal: smat.albedo_color = Color(1.0, 0.8, 0.45); smat.emission_energy_multiplier = 5.0; pm.gravity = Vector3(0, -9.8, 0)
	else: smat.albedo_color = Color(0.5, 0.47, 0.43); smat.emission_energy_multiplier = 0.0; pm.gravity = Vector3(0, -3.0, 0)
	sp.restart(); sp.emitting = true
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("ricochet" if metal or randf() < 0.25 else "impact", p, -6.0)
	hit_marker = 0.12 if metal else 0.0
	if col and col.has_method("bullet_hit"): col.bullet_hit(p, n, float(info.damage)); hit_marker = 0.2

func _blood(p: Vector3, d: Vector3) -> void:
	var sp: GPUParticles3D = sparks[spark_i]; spark_i = (spark_i + 1) % sparks.size()
	sp.global_position = p; sp.global_transform.basis = Basis.looking_at(-d, Vector3.UP)
	var smat: StandardMaterial3D = sp.draw_pass_1.material
	smat.albedo_color = Color(0.35, 0.02, 0.02); smat.emission_energy_multiplier = 0.0
	(sp.process_material as ParticleProcessMaterial).gravity = Vector3(0, -9.8, 0)
	sp.restart(); sp.emitting = true
	# a stain on the ground under them
	var space = get_world_3d().direct_space_state
	var q = PhysicsRayQueryParameters3D.create(p + Vector3(0, 0.5, 0), p + Vector3(0, -3, 0)); q.collision_mask = 1
	var h = space.intersect_ray(q)
	if h.is_empty(): return
	var dcl: Decal = holes[hole_i]; hole_i = (hole_i + 1) % holes.size()
	dcl.visible = true; dcl.size = Vector3(1.1, 0.4, 1.1); dcl.modulate = Color(0.45, 0.03, 0.03, 0.85)
	dcl.global_transform = Transform3D(Basis(Vector3.UP, randf() * TAU), h.position + d * 0.4)

func _tracer(a: Vector3, b: Vector3) -> void:
	for t in tracers:
		if t[1] <= 0.0:
			var L = a.distance_to(b)
			if L < 2.0: return
			var m: MeshInstance3D = t[0]
			var mid = a.lerp(b, 0.55)
			m.global_transform = Transform3D(Basis.looking_at(b - a, Vector3.UP).scaled(Vector3(1, 1, L * 0.45)), mid)
			t[1] = 0.05; m.visible = true
			return

func _eject() -> void:
	var rb: RigidBody3D = shells[shell_i]; shell_i = (shell_i + 1) % shells.size()
	var gb = gun.global_transform.basis
	rb.global_transform = Transform3D(gb, gun.global_transform * Vector3(-0.012, 0.042, 0.038))
	rb.freeze = false; rb.visible = true; rb.sleeping = false
	rb.linear_velocity = -gb.x * randf_range(2.0, 3.2) + gb.y * randf_range(1.5, 2.5) - gb.z * 0.4 + player.velocity
	rb.angular_velocity = Vector3(randf_range(-20, 20), randf_range(-20, 20), randf_range(-20, 20))

func _start_reload() -> void:
	reloading = RELOAD_T
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("reload", gun.global_position, -2.0)

func _click() -> void:
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("reload", gun.global_position, -12.0, 1.6)

# ---------------------------------------------------------------- textures and sounds made here, no files needed
func _hole_tex() -> ImageTexture:
	var S = 64; var img = Image.create(S, S, false, Image.FORMAT_RGBA8)
	for y in S:
		for x in S:
			var dx = (x - S * 0.5) / (S * 0.5); var dy = (y - S * 0.5) / (S * 0.5)
			var r = sqrt(dx * dx + dy * dy) + (randf() - 0.5) * 0.08
			var a = 0.0; var c = Color(0.04, 0.035, 0.03)
			if r < 0.22: a = 1.0
			elif r < 0.55: a = 0.85 * (1.0 - (r - 0.22) / 0.33); c = Color(0.18, 0.16, 0.14)
			elif r < 0.95 and randf() < 0.08: a = 0.4; c = Color(0.25, 0.23, 0.2)
			img.set_pixel(x, y, Color(c.r, c.g, c.b, a))
	return ImageTexture.create_from_image(img)

func _flash_tex() -> ImageTexture:
	var S = 64; var img = Image.create(S, S, false, Image.FORMAT_RGBA8)
	for y in S:
		for x in S:
			var dx = (x - S * 0.5) / (S * 0.5); var dy = (y - S * 0.5) / (S * 0.5)
			var r = sqrt(dx * dx + dy * dy); var ang = atan2(dy, dx)
			var star = pow(abs(cos(ang * 2.5)), 6.0) * (1.0 - r)
			var a = clamp(exp(-r * r * 9.0) + star * 0.9, 0.0, 1.0)
			img.set_pixel(x, y, Color(1.0, 0.9 - r * 0.3, 0.6 - r * 0.4, a))
	return ImageTexture.create_from_image(img)

func _synth_shot() -> AudioStreamWAV:
	# a 9 mm report: a hard crack, a low thump and a short city-canyon tail
	var sr = 44100; var n = int(sr * 0.9); var data = PackedByteArray(); data.resize(n * 2)
	var lp = 0.0; var lp2 = 0.0
	for i in n:
		var t = float(i) / sr
		var noise = randf_range(-1.0, 1.0)
		var crack = noise * exp(-t * 90.0)
		var thump = sin(TAU * (70.0 + 120.0 * exp(-t * 40.0)) * t) * exp(-t * 18.0) * 0.9
		lp += (noise - lp) * 0.08; lp2 += (lp - lp2) * 0.08
		var tail = lp2 * 3.0 * exp(-t * 5.0) * (1.0 - exp(-t * 60.0))
		var s = clamp((crack + thump + tail) * 0.8, -1.0, 1.0)
		data.encode_s16(i * 2, int(s * 32000))
	var w = AudioStreamWAV.new(); w.format = AudioStreamWAV.FORMAT_16_BITS; w.mix_rate = sr; w.data = data
	return w

func _select(wname: String) -> void:
	if not arsenal.has(wname): return
	if current != "" and arsenal.has(current):
		var a = arsenal[current]; a.ammo = ammo; a.reserve = reserve; a.node.visible = false
	current = wname
	var b = arsenal[wname]
	gun = b.node; info = b.info; slide = b.slide; slide_base = b.slide_base; ammo = b.ammo; reserve = b.reserve
	reloading = 0.0

func _switch(wname: String) -> void:
	# the same key again holsters; another weapon's key swaps to it
	if drawn and current == wname: drawn = false; return
	_select(wname); drawn = true
	var au = get_tree().get_first_node_in_group("audio")
	if au: au.play_at("reload", gun.global_position, -10.0, 1.3)
