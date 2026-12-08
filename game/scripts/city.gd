extends Node3D
# The city: tiles of real New York (built in Blender from map data), loaded once at start, with collision near the player,
# materials by name, the rivers, and street props (trees, lamps, signals, water towers...) as instanced meshes.

var data_dir = ""
var quality = "ultra"
var man = {}
var tiles = {}            # key -> {node, body, pos}
var focus = Vector3.ZERO
var water_mat: ShaderMaterial
var water_near: MeshInstance3D
var water_far_mat: ShaderMaterial
var anchor = Vector3.ZERO      # the player: its ground always keeps collision even when the camera (focus) is elsewhere
var mats = {}
var facade_mats = []
var loading = 0
var loaded = 0
var target = 0               # tiles in the first ring (the city is "ready" when they are in)
var ready_all = false
var STREAM_R := 1900.0        # tiles whose centre is nearer than this are loaded (main.gd's video memory guard lowers it)
var UNLOAD_R := 2400.0        # and dropped again past this (the gap stops tiles flickering in and out)
const MAX_PENDING := 3
var stream_t = 0.0
var coll_t = 0.0
const GROUND := ["Lot", "Asphalt", "Sidewalk", "Grass", "Path", "Curb", "Riverbed", "Paint"]
const SOLID := ["Lot", "Asphalt", "Sidewalk", "Grass", "Path", "Curb", "Riverbed", "Roof", "Trim", "Facade_Glass", "Facade_Stone", "Facade_Brick", "Facade_Concrete", "Interior", "IntFloor", "Landing", "Ramp"]
const COLLIDE_R := 650.0

func setup(dir: String, q: String) -> void:
	data_dir = dir; quality = q
	man = JSON.parse_string(FileAccess.get_file_as_string(data_dir + "/city.json"))
	_materials()
	_kit_setup()
	_water()
	# full New York is ten times Midtown: tiles stream in around the player (STREAM_R) and out again (UNLOAD_R);
	# beyond that every tile shows its far skyline (one light mesh per tile, all loaded at start)
	for t in man.tiles:
		var key = "%d_%d" % [int(t.i), int(t.j)]
		tiles[key] = {"node": null, "body": null, "far": null, "state": "idle", "pos": Vector3(t.x, 0, -t.y), "center": Vector3(t.x + 250.0, 0, -t.y - 250.0)}
	var start = get_parent().get("spawn_at") if get_parent() and get_parent().get("spawn_at") != null else Vector3.ZERO
	focus = start; anchor = start
	for key in tiles:
		if _tile_dist(tiles[key]) < STREAM_R:
			_queue_tile(key); target += 1
		var fp = data_dir + "/tiles/far_%s.glb" % key
		if FileAccess.file_exists(fp): WorkerThreadPool.add_task(_load_far.bind(key, fp))
	var off = get_parent().get("off") if get_parent() else []
	if not "props" in off: _props()
	_landmarks()
	# beyond the map: the real land around the harbour with low city blocks (tools/city/surroundings.py)
	if FileAccess.file_exists(data_dir + "/surroundings.glb"):
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(data_dir + "/surroundings.glb", st) == OK:
			var sur: Node3D = doc.generate_scene(st); add_child(sur)
			for mi in _meshes(sur):
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.material_override = _vcol_mat()
	# the bridges over the rivers (tools/city/bridges.py): raised decks that can be driven and walked
	if FileAccess.file_exists(data_dir + "/bridges.glb"):
		var bdoc = GLTFDocument.new(); var bst = GLTFState.new()
		if bdoc.append_from_file(data_dir + "/bridges.glb", bst) == OK:
			var br: Node3D = bdoc.generate_scene(bst); add_child(br)
			for mi in _meshes(br):
				mi.material_override = _vcol_mat()
				var body = StaticBody3D.new(); var cs = CollisionShape3D.new(); cs.shape = mi.mesh.create_trimesh_shape()
				body.add_child(cs); mi.add_child(body)
	if not "billboards" in off: _billboards()

var _tex_cache := {}
func _tex(name: String, srgb := true) -> Texture2D:
	if _tex_cache.has(name): return _tex_cache[name]
	var t = _tex_load(name)
	_tex_cache[name] = t
	return t

func _tex_load(name: String) -> Texture2D:
	var p = data_dir + "/tex/" + name
	if not FileAccess.file_exists(p): return null
	var img = Image.load_from_file(p)
	if img == null: return null
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

func _std(alb: String, nrm: String, scale: float, tint := Color.WHITE, rough := 0.85) -> StandardMaterial3D:
	var m = StandardMaterial3D.new()
	m.albedo_texture = _tex(alb); m.albedo_color = tint; m.roughness = rough
	var n = _tex(nrm, false)
	if n: m.normal_enabled = true; m.normal_texture = n; m.normal_scale = 1.0
	m.uv1_scale = Vector3(scale, scale, scale)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m

func _materials() -> void:
	mats["Asphalt"] = _std("asphalt_d.jpg", "asphalt_n.jpg", 0.22, Color(0.82, 0.82, 0.84), 0.92)
	var sw = ShaderMaterial.new(); sw.shader = load("res://shaders/sidewalk.gdshader"); sw.set_shader_parameter("tex", _tex("plaster_d.jpg")); sw.set_shader_parameter("ntex", _tex("plaster_n.jpg", false)); mats["Sidewalk"] = sw
	mats["Grass"] = _std("grass_d.jpg", "grass_n.jpg", 0.35, Color(0.6, 0.82, 0.5), 0.95)      # greener: from the air the far mips read as straw
	mats["Path"] = _std("ground_d.jpg", "ground_n.jpg", 0.4, Color(0.74, 0.72, 0.68), 0.95)
	mats["Curb"] = _std("plaster_d.jpg", "plaster_n.jpg", 1.0, Color(0.52, 0.51, 0.5), 0.85)
	mats["Lot"] = _std("cracked_d.jpg", "cracked_n.jpg", 0.15, Color(0.6, 0.6, 0.6), 0.95)      # New York's open ground is paved: lots, piers, yards
	mats["Riverbed"] = _std("soil_d.jpg", "soil_n.jpg", 0.1, Color(0.4, 0.36, 0.3), 1.0)
	var paint = StandardMaterial3D.new(); paint.albedo_color = Color(0.86, 0.85, 0.8); paint.roughness = 0.7
	paint.render_priority = 1; mats["Paint"] = paint
	var roof = _std("cracked_d.jpg", "cracked_n.jpg", 0.3, Color(0.55, 0.55, 0.56), 0.95); roof.vertex_color_use_as_albedo = true; mats["Roof"] = roof
	var iw = _std("plaster_d.jpg", "plaster_n.jpg", 0.45, Color(0.93, 0.9, 0.84), 0.9); iw.vertex_color_use_as_albedo = true; mats["Interior"] = iw
	# lobby floor: the black-and-white checkerboard tile of a tenement hall (reference board, panel 2)
	var ck = Image.create(64, 64, false, Image.FORMAT_RGB8)
	for yy in 64:
		for xx in 64:
			var w_ = ((xx / 32) + (yy / 32)) % 2 == 0
			var n_ = randf_range(-0.03, 0.03)
			var cc = Color(0.86 + n_, 0.85 + n_, 0.82 + n_) if w_ else Color(0.08 + n_, 0.08 + n_, 0.09 + n_)
			if xx % 32 == 0 or yy % 32 == 0: cc = Color(0.45, 0.44, 0.42)
			ck.set_pixel(xx, yy, cc)
	ck.generate_mipmaps()
	var ifl = StandardMaterial3D.new(); ifl.albedo_texture = ImageTexture.create_from_image(ck); ifl.roughness = 0.25
	ifl.uv1_scale = Vector3(1.0 / 0.6, 1.0 / 0.6, 1.0); ifl.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mats["IntFloor"] = ifl
	var stc = _std("stained_d.jpg", "stained_n.jpg", 0.6, Color(0.7, 0.69, 0.66), 0.88); var stc2 = stc.duplicate(); stc2.cull_mode = BaseMaterial3D.CULL_DISABLED; mats["Stairs"] = stc2; mats["Landing"] = stc
	var rmp = StandardMaterial3D.new(); mats["Ramp"] = rmp
	var trim = _std("plaster_d.jpg", "plaster_n.jpg", 0.5, Color(1, 1, 1), 0.8); trim.vertex_color_use_as_albedo = true; mats["Trim"] = trim
	var sh = load("res://shaders/facade.gdshader")
	var defs = {"Facade_Glass": [0, 3.9, 1.5, "plaster_d.jpg", "plaster_n.jpg"], "Facade_Stone": [1, 3.6, 1.9, "k_stone_d.jpg", "k_stone_n.jpg"],
		"Facade_Brick": [2, 3.2, 2.2, "brick_d.jpg", "brick_n.jpg"], "Facade_Concrete": [3, 3.5, 2.5, "k_precast_d.jpg", "k_precast_n.jpg"]}
	for k in defs:
		var d = defs[k]; var m = ShaderMaterial.new(); m.shader = sh
		m.set_shader_parameter("style", d[0]); m.set_shader_parameter("floor_h", d[1]); m.set_shader_parameter("bay_w", d[2])
		var wa = _tex(d[3])
		if wa == null: wa = _tex("plaster_d.jpg")
		var wn = _tex(d[4], false)
		if wn == null: wn = _tex("plaster_n.jpg", false)
		m.set_shader_parameter("wall_albedo", wa); m.set_shader_parameter("wall_normal", wn)
		m.set_shader_parameter("wall_tex_scale", [0.25, 0.42, 0.5, 0.33][d[0]])
		mats[k] = m; facade_mats.append(m)

func set_night(n: float) -> void:
	night_k = n
	for L in bb_lights: L.light_energy = 3.0 * n; L.visible = n > 0.1
	for m in facade_mats: m.set_shader_parameter("night", n)
	if mats.has("Lamp"): mats["Lamp"].emission_energy_multiplier = n * 6.0

func _water() -> void:
	var b: Array = man.bounds
	var w = PlaneMesh.new(); w.size = Vector2(float(b[2]) - float(b[0]) + 6000.0, float(b[3]) - float(b[1]) + 6000.0); w.subdivide_width = 120; w.subdivide_depth = 80
	var m = ShaderMaterial.new(); m.shader = load("res://shaders/water.gdshader")
	var nt = NoiseTexture2D.new(); nt.width = 512; nt.height = 512; nt.seamless = true; nt.as_normal_map = true; nt.bump_strength = 6.0
	var fn = FastNoiseLite.new(); fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; fn.frequency = 0.02; fn.fractal_octaves = 4; nt.noise = fn
	m.set_shader_parameter("normal_a", nt)
	var mi = MeshInstance3D.new(); mi.mesh = w; mi.material_override = m; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = Vector3((float(b[0]) + float(b[2])) * 0.5, 0.0, -(float(b[1]) + float(b[3])) * 0.5); add_child(mi)
	water_mat = m
	# a finely divided patch that follows the camera carries the waves (the big plane is too coarse for them)
	var near = PlaneMesh.new(); near.size = Vector2(1200, 1200); near.subdivide_width = 240; near.subdivide_depth = 240
	water_far_mat = m.duplicate(); water_far_mat.set_shader_parameter("is_far", true); mi.material_override = water_far_mat
	water_near = MeshInstance3D.new(); water_near.mesh = near; water_near.material_override = m; water_near.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water_near.position.y = 0.02; add_child(water_near)

# landmarks (OREZ Forge models: Empire State, Chrysler, One WTC, Statue of Liberty, Flatiron, Brooklyn Bridge towers):
# always loaded, they are the skyline seen from everywhere
var landmark_nodes = []
func _landmarks() -> void:
	for l in man.get("landmarks", []):
		var p = data_dir + "/props/" + String(l.name) + ".glb"
		if not FileAccess.file_exists(p): continue
		var doc = GLTFDocument.new(); var st = GLTFState.new()
		if doc.append_from_file(p, st) != OK: continue
		var n: Node3D = doc.generate_scene(st)
		n.position = Vector3(float(l.x), float(l.z), -float(l.y))
		n.rotation.y = -deg_to_rad(float(l.heading))
		add_child(n); landmark_nodes.append(n)
		var body = StaticBody3D.new(); n.add_child(body)
		for mi in _meshes(n):
			var sh = (mi as MeshInstance3D).mesh.create_convex_shape(true, true)
			if sh: var cs = CollisionShape3D.new(); cs.shape = sh; body.add_child(cs); cs.global_transform = (mi as Node3D).global_transform

func _tile_dist(t: Dictionary) -> float:
	return min(Vector2(t.center.x - focus.x, t.center.z - focus.z).length(), Vector2(t.center.x - anchor.x, t.center.z - anchor.z).length())

func _queue_tile(key: String) -> void:
	var t = tiles[key]
	t.state = "pending"; loading += 1
	WorkerThreadPool.add_task(_load_tile.bind(key, data_dir + "/tiles/tile_%s.glb" % key, t.pos))

func _load_far(key: String, path: String) -> void:
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	var scene: Node = null
	if doc.append_from_file(path, st) == OK: scene = doc.generate_scene(st)
	call_deferred("_far_ready", key, scene)

var far_mat: StandardMaterial3D
# plain blocks coloured per vertex (far skyline, the land around): the glb's own material leaves them white
var _vcm: StandardMaterial3D = null
func _vcol_mat() -> StandardMaterial3D:
	if _vcm == null:
		_vcm = StandardMaterial3D.new(); _vcm.vertex_color_use_as_albedo = true; _vcm.vertex_color_is_srgb = false
		_vcm.albedo_color = Color(0.92, 0.92, 0.94); _vcm.roughness = 0.92
	return _vcm

func _far_ready(key: String, scene: Node) -> void:
	if scene == null: return
	var t = tiles[key]
	if far_mat == null:
		far_mat = _vcol_mat()
	scene.position = t.pos
	for mi in _meshes(scene):
		mi.material_override = far_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(scene); t.far = scene
	scene.visible = t.node == null

# streaming: called a few times a second
func _stream() -> void:
	var pending = 0
	for key in tiles: if tiles[key].state == "pending": pending += 1
	var want = []
	for key in tiles:
		var t = tiles[key]
		var d = _tile_dist(t)
		if t.state == "idle" and d < STREAM_R: want.append([d, key])
		elif t.state == "loaded" and d > UNLOAD_R:
			if t.body != null: t.body.queue_free(); t.body = null
			if t.node != null: t.node.queue_free(); t.node = null
			t.state = "idle"; loaded -= 1
			if t.far != null: t.far.visible = true
	want.sort_custom(func(a, b): return a[0] < b[0])
	for w in want:
		if pending >= MAX_PENDING: break
		_queue_tile(w[1]); pending += 1

func _load_tile(key: String, path: String, pos: Vector3) -> void:
	# everything heavy happens here, on a worker thread, on nodes not yet in the scene: the mesh file, materials,
	# the facade kit, the street props, the occluder and the collision shapes. The main thread only adds the result
	# (one tile per frame), so streaming never stalls the game.
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	var err = doc.append_from_file(path, st)
	var scene: Node = null
	if err == OK:
		scene = doc.generate_scene(st)
		_prepare_tile(key, scene, pos)
	_ready_mutex.lock(); _ready_q.append([key, scene]); _ready_mutex.unlock()

var _ready_q = []
var _ready_mutex := Mutex.new()
func _prepare_tile(key: String, scene: Node3D, pos: Vector3) -> void:
	scene.position = pos
	var shapes = []
	for mi in _meshes(scene):
		var kind: String = String(mi.name).split("_", true, 2)[-1] if String(mi.name).count("_") >= 2 else String(mi.name)
		for k in mats:
			if String(mi.name).ends_with(k): kind = k
		if mats.has(kind): mi.material_override = mats[kind]
		mi.set_meta("kind", kind)
		if kind in GROUND and kind != "Curb": mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if kind == "Paint": mi.visibility_range_end = 900.0; mi.visibility_range_end_margin = 100.0; mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		if kind == "Curb": mi.visibility_range_end = 700.0; mi.visibility_range_end_margin = 80.0
		if kind == "Ramp": mi.visible = false
		if kind == "Trim": mi.visibility_range_end = 2500.0; mi.visibility_range_end_margin = 200.0
		if kind != "Paint" and kind in SOLID:
			var shape: ConcavePolygonShape3D = mi.mesh.create_trimesh_shape()
			if shape:
				shape.backface_collision = kind in GROUND or kind in ["Interior", "IntFloor", "Landing", "Ramp"]
				shapes.append([shape, mi.transform, kind])
	scene.set_meta("shapes", shapes)
	_occluder(scene)
	_tile_facade(key, scene)
	_tile_props(key, scene, pos)

func _tile_ready(key: String, scene: Node) -> void:
	loading -= 1
	var t = tiles[key]
	if scene == null: push_warning("tile %s failed" % key); t.state = "failed"; _check_all(); return
	if _tile_dist(t) > UNLOAD_R:          # the player moved on while it loaded
		scene.free(); t.state = "idle"; _check_all(); return
	loaded += 1; t.state = "loaded"
	if t.far != null: t.far.visible = false
	add_child(scene); t.node = scene
	_check_all()

func _occluder(scene: Node3D) -> void:
	var V = PackedVector3Array(); var I = PackedInt32Array()
	for mi in _meshes(scene):
		var k = mi.get_meta("kind", "")
		if not String(k).begins_with("Facade"): continue
		var arr = mi.mesh.surface_get_arrays(0)
		var base = V.size(); V.append_array(arr[Mesh.ARRAY_VERTEX])
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		for x in idx: I.append(x + base)
	if V.is_empty(): return
	var occ = ArrayOccluder3D.new(); occ.set_arrays(V, I)
	var oi = OccluderInstance3D.new(); oi.occluder = occ; scene.add_child(oi)

func _check_all() -> void:
	if not ready_all and loaded >= target: ready_all = true; print("CITY READY %d tiles (of %d)" % [loaded, tiles.size()])

func _meshes(n: Node) -> Array:
	var out = []
	if n is MeshInstance3D: out.append(n)
	for c in n.get_children(): out += _meshes(c)
	return out

var pool = []
var night_k = 0.0
var pool_t = 0.0
func _update_pool(dt):
	pool_t -= dt
	if pool_t > 0.0: return
	pool_t = 0.5
	if pool.is_empty():
		for i in 28:
			var L = OmniLight3D.new(); L.omni_range = 24.0; L.light_color = Color(1.0, 0.78, 0.5); L.shadow_enabled = false; L.light_energy = 0.0; L.omni_attenuation = 1.2; add_child(L); pool.append(L)
	if night_k < 0.05:
		for L in pool: L.visible = false
		return
	var near = []
	for it in man.props.lamp:
		var p = Vector3(float(it[0]), float(it[2]), -float(it[1]))
		var d = p.distance_squared_to(focus)
		if d < 120.0 * 120.0: near.append([d, it])
	near.sort_custom(func(a, b): return a[0] < b[0])
	for i in pool.size():
		var L = pool[i]
		if i < near.size():
			var it = near[i][1]; var h = deg_to_rad(float(it[3])); var arm = Vector3(sin(h), 0, -cos(h))
			L.global_position = Vector3(float(it[0]), float(it[2]) + 9.3, -float(it[1])) + arm * 2.0; L.visible = true; L.light_energy = 5.5 * night_k
		else: L.visible = false

var probe: ReflectionProbe
var probe_at = Vector3(1e9, 0, 0)
func _update_probe():
	# city reflections in glass and wet streets: one box probe around the player, refreshed when he has moved on
	if probe == null:
		probe = ReflectionProbe.new(); probe.size = Vector3(700, 400, 700); probe.update_mode = ReflectionProbe.UPDATE_ONCE; probe.box_projection = false
		probe.max_distance = 1500.0; probe.intensity = 1.0; probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED; add_child(probe)
	if probe_at.distance_to(focus) > 160.0:
		probe_at = focus; probe.global_position = focus + Vector3(0, 30, 0); probe.update_mode = ReflectionProbe.UPDATE_ONCE
		probe.size = probe.size + Vector3(0.001, 0, 0)        # any change makes it render again

func _process(_d: float) -> void:
	_ready_mutex.lock(); var item = _ready_q.pop_front() if not _ready_q.is_empty() else null; _ready_mutex.unlock()
	if item != null: _tile_ready(item[0], item[1])
	var cam = get_viewport().get_camera_3d()
	if water_near and cam:
		# snap to a 5 m grid so the waves do not swim with the camera
		water_near.global_position = Vector3(snappedf(cam.global_position.x, 5.0), 0.02, snappedf(cam.global_position.z, 5.0))
		water_mat.set_shader_parameter("focus", cam.global_position)
		water_far_mat.set_shader_parameter("patch_center", water_near.global_position)

func _physics_process(_d: float) -> void:
	_update_pool(_d)
	if ready_all: _update_probe()
	stream_t -= _d
	if stream_t <= 0.0: stream_t = 0.4; _stream()
	# collision only near the player: tiles within COLLIDE_R get a static body (shapes made while loading)
	coll_t -= _d
	if coll_t > 0.0: return
	coll_t = 0.2
	for key in tiles:
		var t = tiles[key]
		if t.node == null: continue
		var near = Vector2(t.center.x - focus.x, t.center.z - focus.z).length() < COLLIDE_R + 360.0 or Vector2(t.center.x - anchor.x, t.center.z - anchor.z).length() < 760.0
		if near and t.body == null: t.body = _collider(t.node)
		elif not near and t.body != null: t.body.queue_free(); t.body = null

func _collider(scene: Node3D) -> StaticBody3D:
	var body = StaticBody3D.new(); body.name = "Collision"
	for sh in scene.get_meta("shapes", []):          # built on the loading thread
		var cs = CollisionShape3D.new(); cs.shape = sh[0]; cs.transform = sh[1]; body.add_child(cs)
		body.set_meta("k_" + sh[2], true)
	scene.add_child(body)
	return body

# ------------------------------------------------------------------ props
func _prop_mesh(file: String) -> Mesh:
	var p = data_dir + "/props/" + file
	if not FileAccess.file_exists(p): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return null
	var sc = doc.generate_scene(st)
	var ms = _meshes(sc)
	var mesh: Mesh = ms[0].mesh if ms.size() else null
	if ms.size() > 1:
		# a Forge model in parts (a tree's trunk and leaves): one mesh with every part's surfaces, placed as in the file
		var am = ArrayMesh.new()
		for mi in ms:
			var xf: Transform3D = _rel_xf(mi, sc)
			for si in mi.mesh.get_surface_count():
				var arr = mi.mesh.surface_get_arrays(si)
				var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
				for k in vs.size(): vs[k] = xf * vs[k]
				arr[Mesh.ARRAY_VERTEX] = vs
				if arr[Mesh.ARRAY_NORMAL] != null:
					var ns: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
					for k in ns.size(): ns[k] = (xf.basis * ns[k]).normalized()
					arr[Mesh.ARRAY_NORMAL] = ns
				arr[Mesh.ARRAY_TANGENT] = null
				am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
				am.surface_set_material(am.get_surface_count() - 1, mi.mesh.surface_get_material(si))
		mesh = am
	if mesh: _wind(mesh)
	sc.free()
	return mesh

func _rel_xf(n: Node, root: Node) -> Transform3D:
	var t = Transform3D.IDENTITY
	var c = n
	while c != null and c != root:
		if c is Node3D: t = (c as Node3D).transform * t
		c = c.get_parent()
	return t

# Forge trees: the leaves (material ForgeLeaves_*) sway in the wind, more toward their tips; the trunk stays still
const FORGE_LEAF_SHADER = """
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap;
uniform vec4 albedo : source_color = vec4(1.0);
uniform float sway = 0.06;
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float h = clamp(VERTEX.y / 8.0, 0.0, 1.0);
	float t = TIME * 1.3 + w.x * 0.21 + w.z * 0.17;
	VERTEX.x += sin(t) * sway * h * h;
	VERTEX.z += cos(t * 0.83) * sway * h * h * 0.8;
}
void fragment() {
	vec4 c = texture(albedo_tex, UV) * albedo;
	// the leaf cards' dark cut edges: a firmer cut, smoothed by alpha-to-coverage, a little light through the leaves,
	// and normals bent toward the sky so a crown shades as one soft mass instead of facets
	ALBEDO = c.rgb * 1.08; ROUGHNESS = 0.85; SPECULAR = 0.2;
	BACKLIGHT = c.rgb * 0.45;
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, 0.55));
	ALPHA = c.a; ALPHA_SCISSOR_THRESHOLD = 0.55;
	ALPHA_ANTIALIASING_EDGE = 0.25; ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo_tex, 0));
}
"""
var _forge_leaf_shader: Shader = null
func _wind(mesh: Mesh) -> void:
	if not (mesh is ArrayMesh): return
	for si in mesh.get_surface_count():
		var m = mesh.surface_get_material(si)
		if m is StandardMaterial3D and String(m.resource_name).begins_with("ForgeLeaves"):
			if _forge_leaf_shader == null: _forge_leaf_shader = Shader.new(); _forge_leaf_shader.code = FORGE_LEAF_SHADER
			var sm = ShaderMaterial.new(); sm.shader = _forge_leaf_shader
			sm.set_shader_parameter("albedo_tex", (m as StandardMaterial3D).albedo_texture)
			sm.set_shader_parameter("albedo", (m as StandardMaterial3D).albedo_color)
			(mesh as ArrayMesh).surface_set_material(si, sm)

func _props() -> void:
	var P: Dictionary = man.props
	var defs = {"tree": ["tree_%d.glb", 3], "tree_far": ["tree_far_%d.glb", 3], "lamp": ["lamp.glb", 1], "traffic_light": ["traffic_light.glb", 1], "water_tower": ["water_tower.glb", 1], "hvac": ["hvac_%d.glb", 3], "hydrant": ["hydrant.glb", 1], "awning": ["awning_%d.glb", 3], "litter_bin": ["litter_bin.glb", 1], "bench": ["bench.glb", 1],
		"meter": ["meter.glb", 1], "trash_bags": ["trash_bags_%d.glb", 3], "news_box": ["news_box_%d.glb", 3], "mailbox": ["mailbox.glb", 1], "bike_rack": ["bike_rack.glb", 1],
		"steam_stack": ["steam_stack.glb", 1], "bus_shelter": ["bus_shelter.glb", 1], "shed": ["shed.glb", 1], "hotdog_cart": ["hotdog_cart.glb", 1], "subway_entrance": ["subway_entrance.glb", 1]}
	# food carts (OREZ Forge) stand on the sidewalk beside every sixth bench, facing the street the way the bench does
	if P.has("bench") and not P.has("hotdog_cart") and FileAccess.file_exists(data_dir + "/props/hotdog_cart.glb"):
		var carts = []
		var bl: Array = P["bench"]
		for i in range(3, bl.size(), 6):
			var b = bl[i]; var a = deg_to_rad(float(b[3]))
			carts.append([float(b[0]) + cos(a) * 2.6, float(b[1]) - sin(a) * 2.6, float(b[2]), float(b[3]) + 90.0])     # the cart's sheet 'front' is its long side: turn it along the kerb
		P["hotdog_cart"] = carts
	for kind in defs:
		var src_kind = "tree" if kind == "tree_far" else kind
		if not P.has(src_kind): continue
		var file: String = defs[kind][0]; var nv: int = defs[kind][1]
		for v in range(nv):
			var mesh = _prop_mesh(file % v if "%d" in file else file)
			if mesh == null: continue
			for si in mesh.get_surface_count():
				var sm = mesh.surface_get_material(si)
				if sm is StandardMaterial3D and ("Lamp_Light" in String(sm.resource_name) or "Signal_" in String(sm.resource_name)):
					sm.emission_enabled = true; sm.emission = sm.albedo_color if "Signal" in String(sm.resource_name) else Color(1.0, 0.8, 0.55)
					if "Lamp" in String(sm.resource_name): mats["Lamp"] = sm
				elif sm is StandardMaterial3D and "ALPHA" in String(sm.resource_name):
					sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; sm.alpha_scissor_threshold = 0.4; sm.cull_mode = BaseMaterial3D.CULL_DISABLED
			# street props stream with their tile: bucket every item by the 500 m tile it stands in (built in _tile_props)
			var mk = "%s|%d" % [kind, v]; prop_meshes[mk] = mesh
			for it in P[src_kind]:
				var var_i = 0
				if src_kind == "tree": var_i = int(it[5])
				elif kind == "hvac": var_i = int(it[4])
				elif kind == "awning": var_i = int(it[5])
				elif kind in ["trash_bags", "news_box"]: var_i = int(it[4])
				if var_i != v: continue
				var tk = "%d_%d" % [int(floor((float(it[0]) - float(man.xa)) / float(man.tile))), int(floor((float(it[1]) - float(man.ya)) / float(man.tile)))]
				if not prop_by_tile.has(tk): prop_by_tile[tk] = {}
				if not prop_by_tile[tk].has(mk): prop_by_tile[tk][mk] = []
				prop_by_tile[tk][mk].append(it)
	props_on = true

var prop_meshes = {}
var prop_by_tile = {}
var props_on = false
func _tile_props(key: String, scene: Node3D, pos: Vector3) -> void:
	if not props_on or not prop_by_tile.has(key): return
	var holder = Node3D.new(); holder.name = "Props"; holder.position = -pos; scene.add_child(holder)
	for mk in prop_by_tile[key]:
		var kind: String = mk.split("|")[0]; var v = int(mk.split("|")[1]); var mesh = prop_meshes[mk]
		var src_kind = "tree" if kind == "tree_far" else kind
		var items: Array = prop_by_tile[key][mk]
		if true:
			# one multimesh per 500 m cell so far cells are culled
			var cells = {}
			# small street props (dense Forge meshes) in small cells so the distance cut-off works per block, not per 500 m
			var cs_ = 120.0 if kind in ["hotdog_cart", "hydrant", "litter_bin", "bench", "meter", "trash_bags", "news_box", "mailbox", "bike_rack", "tree"] else 500.0
			for it in items:
				var ck = "%d_%d" % [int(floor((float(it[0]) - float(man.xa)) / cs_)), int(floor((float(it[1]) - float(man.ya)) / cs_))]
				if not cells.has(ck): cells[ck] = []
				cells[ck].append(it)
			for ck in cells:
				var arr: Array = cells[ck]
				var mm = MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh; mm.instance_count = arr.size()
				for i in arr.size():
					var it = arr[i]
					var s = float(it[4]) if src_kind == "tree" else 1.0
					var basis = Basis(Vector3.UP, -deg_to_rad(float(it[3]))).scaled(Vector3(s, s, s))
					if kind == "awning": basis = Basis(Vector3.UP, -deg_to_rad(float(it[3]))) * Basis.from_scale(Vector3(float(it[4]) / 3.0, 1, 1))
					if kind == "shed": basis = Basis(Vector3.UP, -deg_to_rad(float(it[3]))) * Basis.from_scale(Vector3(float(it[4]) / 6.0, 1, 1))
					mm.set_instance_transform(i, Transform3D(basis, Vector3(float(it[0]), float(it[2]), -float(it[1]))))
				var mmi = MultiMeshInstance3D.new(); mmi.multimesh = mm; mmi.name = "%s_%d_%s" % [kind, v, ck]
				if kind == "hydrant": mmi.visibility_range_end = 160.0; mmi.visibility_range_end_margin = 15.0
				# the full tree (OREZ Forge: trunk + swaying leaves) up close, the light tree further out
				if kind == "tree": mmi.visibility_range_end = 140.0; mmi.visibility_range_end_margin = 20.0
				if kind == "tree_far": mmi.visibility_range_begin = 140.0; mmi.visibility_range_begin_margin = 20.0; mmi.visibility_range_end = 2400.0; mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				if kind == "hvac": mmi.visibility_range_end = 900.0
				if kind == "awning": mmi.visibility_range_end = 450.0
				if kind in ["hotdog_cart", "litter_bin", "bench", "meter", "trash_bags", "news_box", "mailbox", "bike_rack"]: mmi.visibility_range_end = 160.0; mmi.visibility_range_end_margin = 15.0
				if kind in ["bus_shelter", "shed", "steam_stack", "subway_entrance"]: mmi.visibility_range_end = 450.0
				if kind == "water_tower": mmi.visibility_range_end = 3000.0
				if kind == "lamp" or kind == "traffic_light": mmi.visibility_range_end = 1200.0
				holder.add_child(mmi)


func _billboards() -> void:
	var sh = load("res://shaders/billboard.gdshader")
	for it in man.props.get("billboard", []):
		var w = float(it[4]); var h = float(it[5])
		var q = QuadMesh.new(); q.size = Vector2(w, h)
		var m = ShaderMaterial.new(); m.shader = sh; m.set_shader_parameter("seed", float(it[6])); m.set_shader_parameter("size", Vector2(w, h))
		var mi = MeshInstance3D.new(); mi.mesh = q; mi.material_override = m; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var hd = deg_to_rad(float(it[3])); var n = Vector3(sin(hd), 0, -cos(hd))
		mi.position = Vector3(float(it[0]), float(it[2]) + h * 0.5, -float(it[1])) + n * 0.05
		mi.look_at_from_position(mi.position, mi.position - n, Vector3.UP)
		add_child(mi)
		var L = OmniLight3D.new(); L.light_color = Color(0.9, 0.8, 1.0); L.light_energy = 0.0; L.omni_range = w * 1.2
		L.position = mi.position + n * 3.0; L.set_meta("bb", true); add_child(L); bb_lights.append(L)

var bb_lights = []
func spawn_point() -> Vector3:
	# Times Square (the map's origin), on the sidewalk / roadway, found by a ray once tiles exist; until then a safe height
	return Vector3(0, 30, 0)

# ------------------------------------------------------------------ facade kit (tools/city/facade_kit.py)
# Real sills, lintels, arches, architraves, pediments, cornices, belt courses and window air conditioners near the camera,
# and windows with a deep reveal, a painted sash, glass, curtains and a room behind (shaders/window.gdshader). Far away the
# facade shader still paints the windows; the two cross-fade around 260-320 m.
var kit = {}
const KIT_NAMES = ["win_brick_0", "win_brick_1", "win_brick_2", "win_stone_0", "win_stone_1", "win_concrete_0", "ac_unit", "cornice_0", "cornice_1", "belt_0", "belt_1"]
const KIT_CHUNK = 100.0

func _glb_mesh(path: String) -> Mesh:
	if not FileAccess.file_exists(path): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(path, st) != OK: return null
	var sc = doc.generate_scene(st)
	var ms = _meshes(sc)
	var mesh: Mesh = ms[0].mesh if ms.size() else null
	sc.free()
	return mesh

func _kit_tex(base: String, fallback: String, srgb := true) -> Texture2D:
	var t = _tex(base)
	return t if t else _tex(fallback, srgb)

func _kit_std(base: String, fb: String, tint: Color, rough: float, metal := 0.0, scale := 1.0) -> StandardMaterial3D:
	var m = StandardMaterial3D.new()
	m.albedo_texture = _kit_tex(base + "_d.jpg", fb + "_d.jpg"); m.albedo_color = tint; m.roughness = rough; m.metallic = metal
	var n = _kit_tex(base + "_n.jpg", fb + "_n.jpg", false)
	if n: m.normal_enabled = true; m.normal_texture = n
	m.uv1_scale = Vector3(scale, scale, scale)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return m

func _kit_setup() -> void:
	var dir = data_dir + "/facade"
	if not DirAccess.dir_exists_absolute(dir): return
	var KM = {
		"Stone_Lt": _kit_std("k_stone", "plaster", Color(0.95, 0.92, 0.85), 0.82, 0.0, 0.9),
		"Stone_Brown": _kit_std("k_brown", "plaster", Color(0.62, 0.44, 0.36), 0.85, 0.0, 0.9),
		"Brick_Arch": _kit_std("k_brick", "brick", Color(0.95, 0.9, 0.88), 0.88, 0.0, 1.0),
		"Metal_Paint": _kit_std("k_metal", "plaster", Color(0.22, 0.23, 0.23), 0.45, 0.5, 1.0),
		"Cornice_Metal": _kit_std("k_metal", "plaster", Color(0.78, 0.76, 0.7), 0.55, 0.3, 0.6),
		"Precast": _kit_std("k_precast", "stained", Color(0.9, 0.89, 0.86), 0.85, 0.0, 0.8),
		"AC_Body": _kit_std("k_metal", "plaster", Color(0.9, 0.88, 0.82), 0.5, 0.2, 2.0),
		"AC_Grille": _kit_std("k_metal", "plaster", Color(0.14, 0.14, 0.14), 0.6, 0.4, 4.0)}
	var sh = load("res://shaders/window.gdshader")
	var WIN = {}
	# style: [shader style, opening size, reveal depth, reveal colour, reveal picture, sash colour]
	var wdef = {"brick": [2, Vector2(0.46 * 2.2, 0.56 * 3.2), 0.14, Color(0.5, 0.3, 0.24), "k_brick", Color(0.9, 0.89, 0.85)],
		"stone": [1, Vector2(0.52 * 1.9, 0.56 * 3.6), 0.12, Color(0.72, 0.68, 0.6), "k_stone", Color(0.16, 0.18, 0.16)],
		"concrete": [3, Vector2(0.6 * 2.5, 0.5 * 3.5), 0.08, Color(0.62, 0.61, 0.58), "k_precast", Color(0.55, 0.56, 0.57)]}
	for st in wdef:
		var d = wdef[st]; var m = ShaderMaterial.new(); m.shader = sh
		m.set_shader_parameter("style", d[0]); m.set_shader_parameter("size", d[1]); m.set_shader_parameter("reveal", d[2])
		m.set_shader_parameter("reveal_col", d[3]); m.set_shader_parameter("reveal_tex", _kit_tex(d[4] + "_d.jpg", "brick_d.jpg")); m.set_shader_parameter("frame_col", d[5])
		WIN[st] = m; facade_mats.append(m)
	for nm in KIT_NAMES:
		var mesh = _glb_mesh(dir + "/" + nm + ".glb")
		if mesh == null: continue
		var st = nm.split("_")[1] if nm.begins_with("win_") else ""
		for si in mesh.get_surface_count():
			var sm = mesh.surface_get_material(si)
			var mn = String(sm.resource_name) if sm else ""
			if mn.begins_with("WinGlass") and WIN.has(st): mesh.surface_set_material(si, WIN[st])
			else:
				for k in KM:
					if mn.begins_with(k): mesh.surface_set_material(si, KM[k])
		kit[nm] = mesh
	for m in facade_mats:
		if m.shader != sh: m.set_shader_parameter("kit_near", 1.0 if not kit.is_empty() else 0.0)

func _tile_facade(key: String, scene: Node3D) -> void:
	var p = data_dir + "/tiles/tile_%s_fac.bin" % key
	if kit.is_empty() or not FileAccess.file_exists(p): return
	var f = FileAccess.open(p, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "FAC1": return
	var nk = f.get_32()
	for _k in nk:
		var nl = f.get_32(); var nm = f.get_buffer(nl).get_string_from_ascii(); var cnt = f.get_32()
		var arr: PackedFloat32Array = f.get_buffer(cnt * 24).to_float32_array()
		if cnt == 0 or not kit.has(nm): continue
		# chunks of 100 m so visibility ranges and culling work per neighbourhood, not per tile
		var chunks = {}
		for i in cnt:
			var b = i * 6
			var ck = Vector2i(floori(arr[b] / KIT_CHUNK), floori(arr[b + 2] / KIT_CHUNK))
			if not chunks.has(ck): chunks[ck] = PackedInt32Array()
			chunks[ck].append(b)
		var vr = 290.0; var vm = 30.0; var shadow = false
		if nm == "ac_unit": vr = 170.0; vm = 20.0; shadow = true
		elif nm.begins_with("cornice"): vr = 1100.0; vm = 100.0; shadow = true
		elif nm.begins_with("belt"): vr = 420.0; vm = 40.0
		for ck in chunks:
			var idx: PackedInt32Array = chunks[ck]
			var c = Vector3((ck.x + 0.5) * KIT_CHUNK, 0.0, (ck.y + 0.5) * KIT_CHUNK)
			var mm = MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = kit[nm]
			mm.instance_count = idx.size()
			# fill the instance buffer in one go: 12 floats of transform (3x4, rows) + 4 of custom data per instance
			var buf = PackedFloat32Array(); buf.resize(idx.size() * 16)
			for j in idx.size():
				var b = idx[j]; var o = j * 16
				var cy = cos(arr[b + 3]); var sy = sin(arr[b + 3]); var sx = arr[b + 4]
				# Basis(UP, a) * scale(sx,1,1): x column = (cos a, 0, -sin a) * sx, y = (0,1,0), z = (sin a, 0, cos a)
				buf[o] = cy * sx; buf[o + 1] = 0.0; buf[o + 2] = sy; buf[o + 3] = arr[b] - c.x
				buf[o + 4] = 0.0; buf[o + 5] = 1.0; buf[o + 6] = 0.0; buf[o + 7] = arr[b + 1]
				buf[o + 8] = -sy * sx; buf[o + 9] = 0.0; buf[o + 10] = cy; buf[o + 11] = arr[b + 2] - c.z
				buf[o + 12] = arr[b + 5]; buf[o + 13] = 0.0; buf[o + 14] = 0.0; buf[o + 15] = 0.0
			mm.buffer = buf
			var mmi = MultiMeshInstance3D.new(); mmi.multimesh = mm; mmi.name = "kit_%s_%d_%d" % [nm, ck.x, ck.y]
			mmi.visibility_range_end = vr; mmi.visibility_range_end_margin = vm; mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
			if not shadow: mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			scene.add_child(mmi); mmi.position = c - scene.position
