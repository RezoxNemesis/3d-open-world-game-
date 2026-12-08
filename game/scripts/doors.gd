extends Node3D
# Street doors of the walk-in buildings (city.json props.door: [x, y, z, heading, width, locked]).
# No "press F": an unlocked door swings open in front of Vikas and closes behind him. A locked one stays shut
# (he can lean on it and rattle it) until it is broken: kicks and punches, bullets, or a car driven into it. A broken
# door bursts inward, the noise is a crime, and a resident may run out of the lobby and call 911.
var main
var city
var items = []
var built = {}          # index -> door dict
var broken = {}         # index -> true (stays broken while the game runs)
var entered = {}        # index -> true once Vikas has gone into that lobby
const NEAR = 140.0
var wood: StandardMaterial3D
var glass: StandardMaterial3D
var brass: StandardMaterial3D
var msg_t = 0.0

class Leaf extends AnimatableBody3D:
	var door
	func bullet_hit(_p: Vector3, _n: Vector3, dmg: float) -> void:
		if door and door.owner_node: door.owner_node.damage(door, dmg * 0.6, "shot")
	func ram(dv: float, vel: Vector3) -> void:
		if door and door.owner_node: door.owner_node.damage(door, dv * 14.0, "car", vel)

var grid = {}
func setup(m, c) -> void:
	main = m; city = c
	items = city.man.props.get("door", [])
	for i in items.size():
		var ck = Vector2i(int(floor(float(items[i][0]) / 200.0)), int(floor(-float(items[i][1]) / 200.0)))
		if not grid.has(ck): grid[ck] = []
		grid[ck].append(i)
	wood = StandardMaterial3D.new(); wood.albedo_color = Color(0.13, 0.07, 0.04); wood.roughness = 0.45
	glass = StandardMaterial3D.new(); glass.albedo_color = Color(0.25, 0.32, 0.33, 0.35); glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.roughness = 0.05; glass.metallic = 0.2
	brass = StandardMaterial3D.new(); brass.albedo_color = Color(0.75, 0.6, 0.3); brass.metallic = 1.0; brass.roughness = 0.3

var scan_t = 0.0
func _process(dt: float) -> void:
	if city == null: return
	msg_t -= dt
	scan_t -= dt
	if scan_t <= 0.0:
		scan_t = 0.5
		var f: Vector3 = city.anchor
		var near = built.keys()
		var cx = int(floor(f.x / 200.0)); var cz = int(floor(f.z / 200.0))
		for gx in range(cx - 2, cx + 3):
			for gz in range(cz - 2, cz + 3):
				near.append_array(grid.get(Vector2i(gx, gz), []))
		for i in near:
			var it = items[i]
			var d = Vector2(float(it[0]) - f.x, -float(it[1]) - f.z).length()
			if d < NEAR and not built.has(i): built[i] = _build(i, it)
			elif d > NEAR + 30.0 and built.has(i): built[i].root.queue_free(); built.erase(i)
	var p = main.player
	if p == null: return
	var pp: Vector3 = p.global_position
	for i in built:
		var dr = built[i]
		var lp: Vector3 = dr.root.global_transform.affine_inverse() * pp       # door space: +Z into the lobby
		var near = abs(lp.x) < 1.6 and lp.z > -2.6 and lp.z < 2.4 and abs(lp.y) < 2.0 and p.in_vehicle == null
		if dr.state == "broken": pass
		elif not dr.locked:
			var want = 1.0 if near else 0.0
			dr.open = move_toward(dr.open, want, dt * (2.6 if want > dr.open else 1.1))
			_pose(dr)
		elif near and abs(lp.x) < 0.9 and lp.z > -0.9 and lp.z < 0.0:
			# leaning on a locked door: it rattles and he is told how to get in
			dr.rattle = 0.15
			if msg_t <= 0.0 and main.hud and main.hud.has_method("flash_message"):
				main.hud.flash_message("LOCKED  -  kick it in, or shoot the lock", Color(1, 0.85, 0.5)); msg_t = 6.0
		if dr.rattle > 0.0:
			dr.rattle -= dt; dr.open = 0.02 * sin(dr.rattle * 90.0); _pose(dr)
		# walking into the lobby
		if not entered.has(i) and lp.z > 1.2 and lp.z < 6.0 and abs(lp.x) < 2.2 and abs(lp.y) < 2.0:
			entered[i] = true
			_resident(dr)

func _build(i: int, it) -> Dictionary:
	var root = Node3D.new(); add_child(root)
	var h = deg_to_rad(float(it[3]))
	# local -Z faces the street; the door leaves sit in the frame 0.15 m in from the facade line
	root.global_transform = Transform3D(Basis(Vector3.UP, -h), Vector3(float(it[0]), float(it[2]), -float(it[1])))
	var w = float(it[4]) * 0.5
	var dr = {"i": i, "root": root, "locked": int(it[5]) == 1 and not broken.has(i), "open": 0.0, "hp": 100.0, "rattle": 0.0,
		"state": "broken" if broken.has(i) else "ok", "leaves": [], "w": w, "owner_node": self}
	_decor(root)
	if dr.state == "broken": return dr
	for side in [-1, 1]:
		var hinge = Node3D.new(); root.add_child(hinge); hinge.position = Vector3(side * w, 0.0, 0.17)
		var leaf = Leaf.new(); leaf.door = dr; leaf.sync_to_physics = true; leaf.collision_layer = 1; hinge.add_child(leaf)
		var lw = w - 0.02
		var cx = -side * lw * 0.5
		var cs = CollisionShape3D.new(); var bs = BoxShape3D.new(); bs.size = Vector3(lw, 2.66, 0.06); cs.shape = bs
		cs.position = Vector3(cx, 1.34, 0); leaf.add_child(cs)
		# a panelled lower half, a glazed upper half with a wooden frame, a brass push bar
		_box(leaf, Vector3(lw, 1.15, 0.06), Vector3(cx, 0.6, 0), wood)
		_box(leaf, Vector3(lw, 0.12, 0.06), Vector3(cx, 2.6, 0), wood)
		_box(leaf, Vector3(0.1, 1.36, 0.06), Vector3(cx - side * (lw * 0.5 - 0.05), 1.86, 0), wood)
		_box(leaf, Vector3(0.1, 1.36, 0.06), Vector3(cx + side * (lw * 0.5 - 0.05), 1.86, 0), wood)
		_box(leaf, Vector3(lw - 0.2, 1.36, 0.015), Vector3(cx, 1.86, 0), glass)
		_box(leaf, Vector3(lw * 0.6, 0.12, 0.04), Vector3(cx, 0.55, -0.04), wood.duplicate())
		_box(leaf, Vector3(lw * 0.55, 0.035, 0.035), Vector3(cx, 1.05, -0.06), brass)
		_box(leaf, Vector3(0.035, 0.32, 0.035), Vector3(-side * (lw - 0.12), 1.12, 0.05), brass)
		dr.leaves.append({"hinge": hinge, "leaf": leaf, "side": side})
	_pose(dr)
	return dr

# the entrance and the hall as in the reference board: a lantern either side of the door, and a glass globe lighting the
# lobby (lit by night, a soft fill by day)
var lamp_glass: StandardMaterial3D
var stone: StandardMaterial3D
var wains: StandardMaterial3D
func _decor(root: Node3D) -> void:
	if lamp_glass == null:
		lamp_glass = StandardMaterial3D.new(); lamp_glass.albedo_color = Color(1.0, 0.9, 0.7); lamp_glass.emission_enabled = true
		lamp_glass.emission = Color(1.0, 0.78, 0.45); lamp_glass.emission_energy_multiplier = 2.5
	for sx in [-1.25, 1.25]:
		_box(root, Vector3(0.18, 0.3, 0.18), Vector3(sx, 2.05, -0.14), lamp_glass)
		_box(root, Vector3(0.22, 0.04, 0.22), Vector3(sx, 2.22, -0.14), brass)
		_box(root, Vector3(0.05, 0.05, 0.16), Vector3(sx, 2.0, -0.05), brass)
	# stone door surround: two pilasters and an entablature with a cornice, as on a tenement entrance
	if stone == null:
		stone = StandardMaterial3D.new(); stone.albedo_color = Color(1.25, 1.2, 1.1); stone.roughness = 0.85
		var t = main.city._tex("k_stone_d.jpg") if main.city.has_method("_tex") else null
		if t: stone.albedo_texture = t; stone.uv1_triplanar = true; stone.uv1_scale = Vector3(0.8, 0.8, 0.8)
		wains = StandardMaterial3D.new(); wains.albedo_color = Color(0.2, 0.12, 0.07); wains.roughness = 0.4
	for sx in [-1, 1]:
		_box(root, Vector3(0.32, 3.0, 0.14), Vector3(sx * 1.12, 1.5, -0.07), stone)
		_box(root, Vector3(0.4, 0.22, 0.2), Vector3(sx * 1.12, 0.11, -0.1), stone)
	_box(root, Vector3(2.7, 0.36, 0.16), Vector3(0, 3.18, -0.08), stone)
	_box(root, Vector3(2.9, 0.1, 0.3), Vector3(0, 3.41, -0.15), stone)
	# lobby: dark wood wainscot along both walls
	for sx in [-1, 1]:
		_box(root, Vector3(0.03, 1.0, 5.6), Vector3(sx * 2.18, 0.5, 3.3), wains)
		_box(root, Vector3(0.05, 0.06, 5.6), Vector3(sx * 2.17, 1.02, 3.3), wains)
	var globe = MeshInstance3D.new(); var sm = SphereMesh.new(); sm.radius = 0.18; sm.height = 0.36; globe.mesh = sm
	globe.material_override = lamp_glass; globe.position = Vector3(0, 2.75, 3.2); root.add_child(globe)
	_box(root, Vector3(0.02, 0.35, 0.02), Vector3(0, 3.0, 3.2), brass)
	var L = OmniLight3D.new(); L.position = Vector3(0, 2.6, 3.2); L.light_color = Color(1.0, 0.82, 0.6); L.light_energy = 1.4
	L.omni_range = 7.0; L.shadow_enabled = false; L.distance_fade_enabled = true; L.distance_fade_begin = 40.0; L.distance_fade_length = 15.0
	root.add_child(L)

func _box(parent: Node3D, size: Vector3, pos: Vector3, m: Material) -> void:
	var mi = MeshInstance3D.new(); var bm = BoxMesh.new(); bm.size = size; mi.mesh = bm; mi.material_override = m
	mi.position = pos; parent.add_child(mi)

func _pose(dr) -> void:
	var a = ease(clamp(dr.open, 0.0, 1.0), -1.6) * deg_to_rad(95.0)
	for L in dr.leaves:
		# turn the body itself (an AnimatableBody follows its own transform into physics, not its parent's)
		L.leaf.rotation.y = a * float(L.side) if dr.open >= 0.0 else dr.open * float(L.side)

# blows from Vikas: player.gd calls this from the punch and kick
func melee(from: Vector3, fwd: Vector3, reach: float, kick: bool) -> bool:
	for i in built:
		var dr = built[i]
		if dr.state != "ok": continue
		var c: Vector3 = dr.root.global_transform * Vector3(0, 1.0, 0.17)
		var rel = c - from; rel.y = 0
		if rel.length() < reach + 0.5 and rel.normalized().dot(fwd) > 0.4:
			if dr.locked: damage(dr, 34.0 if kick else 12.0, "kick", fwd)
			else: dr.open = 1.0; _pose(dr)
			return true
	return false

func damage(dr, n: float, how: String, dir := Vector3.ZERO) -> void:
	if dr.state != "ok": return
	if not dr.locked:
		dr.open = 1.0; _pose(dr); return
	dr.hp -= n
	dr.rattle = 0.25
	var au = get_tree().get_first_node_in_group("audio")
	var c: Vector3 = dr.root.global_transform * Vector3(0, 1.2, 0.17)
	if au: au.play_at("impact", c, 4.0, 0.55)
	if dr.hp > 0.0: return
	# the door gives: both leaves tear off and fly into the lobby
	dr.state = "broken"; broken[dr.i] = true; dr.locked = false
	var into: Vector3 = dr.root.global_transform.basis.z
	if dir != Vector3.ZERO: into = (into + dir.normalized() * 0.4).normalized()
	for L in dr.leaves:
		var xf: Transform3D = L.leaf.global_transform
		var rb = RigidBody3D.new(); rb.mass = 25.0; rb.collision_layer = 1; rb.collision_mask = 1
		dr.root.add_child(rb); rb.global_transform = xf
		for ch in L.leaf.get_children():
			ch.reparent(rb, true)
		rb.apply_central_impulse((into * (4.0 if how != "car" else 9.0) + Vector3.UP * 1.5) * rb.mass)
		rb.apply_torque_impulse(Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * 12.0)
		L.hinge.queue_free()
	dr.leaves = []
	if au: au.play_at("crash", c, 6.0, 0.8, 0.1)
	var rig = get_tree().get_first_node_in_group("cam_rig")
	if rig and main.player.global_position.distance_to(c) < 6.0: rig.kick(0.03, randf_range(-0.02, 0.02))
	if main.has_method("crime"): main.crime("break_in", c)

func _resident(dr) -> void:
	# someone was in the lobby. After a break-in they run out and call it in; through an open door they may just leave.
	var c: Vector3 = dr.root.global_transform * Vector3(0, 0, -2.0)
	var pp: Vector3 = main.player.global_position
	var bad = dr.state == "broken" or main.wanted > 0
	if randf() > (0.75 if bad else 0.25): return
	if main.peds == null or not main.peds.has_method("spawn_fleeing"): return
	var nb = main.peds.walkers.size()
	main.peds.spawn_fleeing(c, pp)
	if not bad: return
	if main.has_method("crime"): main.crime("trespass", pp)
	if main.law and main.peds.walkers.size() > nb and main.law.events.size():
		main.law.callers.append({"w": main.peds.walkers[-1], "t": randf_range(4.0, 8.0), "ev": main.law.events[-1]})
