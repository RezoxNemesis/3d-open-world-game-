extends Node3D
# Fire escapes on the walk-ups: steel platforms at every floor, railings, a ladder up through a hatch between floors, a drop
# ladder to the sidewalk and a gooseneck ladder over the parapet to the roof. Built (with collision) only near the player.
# Ladders are listed for player.gd, which climbs them.
var city
var items = []          # from city.json props.fire_escape
var built = {}          # index -> Node3D
var grid = {}           # Vector2i(200 m cell) -> item indices
var ladders = []        # {a: bottom, b: top, out: Vector3 (away from wall), top_off: Vector3 (where to step off), idx}
var mat: StandardMaterial3D
const NEAR = 200.0

func setup(c) -> void:
	city = c
	items = city.man.props.get("fire_escape", [])
	for i in items.size():                    # a grid so the scan near the player stays small in full New York
		var ck = Vector2i(int(floor(float(items[i][0]) / 200.0)), int(floor(-float(items[i][1]) / 200.0)))
		if not grid.has(ck): grid[ck] = []
		grid[ck].append(i)
	mat = StandardMaterial3D.new(); mat.albedo_color = Color(0.09, 0.1, 0.1); mat.metallic = 0.6; mat.roughness = 0.55

var t = 0.0
func _process(dt: float) -> void:
	t -= dt
	if t > 0.0 or city == null: return
	t = 0.5
	var f: Vector3 = city.anchor
	var near = built.keys()
	var cx = int(floor(f.x / 200.0)); var cz = int(floor(f.z / 200.0))
	for gx in range(cx - 2, cx + 3):
		for gz in range(cz - 2, cz + 3):
			near.append_array(grid.get(Vector2i(gx, gz), []))
	for i in near:
		var it = items[i]
		var p = Vector3(float(it[0]), float(it[2]), -float(it[1]))
		var d = Vector2(p.x - f.x, p.z - f.z).length()
		if d < NEAR and not built.has(i): built[i] = _build(i, it)
		elif d > NEAR + 40.0 and built.has(i):
			built[i].queue_free(); built.erase(i)
			for k in range(ladders.size() - 1, -1, -1):
				if ladders[k].idx == i: ladders.remove_at(k)

func _build(i: int, it) -> Node3D:
	var root = Node3D.new(); add_child(root)
	var h = deg_to_rad(float(it[3]))
	root.global_transform = Transform3D(Basis(Vector3.UP, -h), Vector3(float(it[0]), float(it[2]), -float(it[1])))
	var w = float(it[4]); var floors = int(it[5]); var fh = float(it[6]); var first = float(it[7]); var bh = float(it[8])
	var st = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var body = StaticBody3D.new(); body.collision_layer = 1; root.add_child(body)
	var lx = w * 0.5 - 0.45                          # the hatch and ladder side
	for fl in floors:
		var y = first + fl * fh
		if y > bh - 1.2: break
		# slab in two parts around the hatch, grating thickness 4 cm; depth from the wall (z = +0.75) to z = -0.45
		_box(st, body, Vector3(-w * 0.5, y - 0.04, -0.45), Vector3(lx - 0.35, y, 0.72))
		_box(st, body, Vector3(lx + 0.35, y - 0.04, -0.45), Vector3(w * 0.5, y, 0.72))
		_box(st, body, Vector3(lx - 0.35, y - 0.04, -0.45), Vector3(lx + 0.35, y, -0.05))
		# railings: front and the two ends, a top rail and a mid rail on thin posts
		for ry in [0.5, 0.98]:
			_box(st, body, Vector3(-w * 0.5, y + ry - 0.02, -0.47), Vector3(w * 0.5, y + ry + 0.02, -0.43))
			_box(st, body, Vector3(-w * 0.5 - 0.02, y + ry - 0.02, -0.45), Vector3(-w * 0.5 + 0.02, y + ry + 0.02, 0.72))
			_box(st, body, Vector3(w * 0.5 - 0.02, y + ry - 0.02, -0.45), Vector3(w * 0.5 + 0.02, y + ry + 0.02, 0.72))
		var np = int(w / 0.9)
		for k in np + 1:
			var x = -w * 0.5 + k * w / np
			_box(st, null, Vector3(x - 0.015, y, -0.465), Vector3(x + 0.015, y + 1.0, -0.435))
		# brackets into the wall
		_box(st, null, Vector3(-w * 0.5, y - 0.35, 0.62), Vector3(-w * 0.5 + 0.06, y, 0.72))
		_box(st, null, Vector3(w * 0.5 - 0.06, y - 0.35, 0.62), Vector3(w * 0.5, y, 0.72))
		# ladder up to the next floor through the hatch (or to the roof from the top platform)
		var top = y + fh
		var last = (fl == floors - 1) or (y + fh > bh - 1.2)
		if last:
			# gooseneck over the parapet onto the roof, against the wall
			_ladder(st, Vector3(-w * 0.5 + 0.5, y, 0.55), bh + 1.1 - y)
			ladders.append({"a": root.global_transform * Vector3(-w * 0.5 + 0.5, y, 0.3), "b": root.global_transform * Vector3(-w * 0.5 + 0.5, bh + 0.2, 0.3),
				"step": root.global_transform * Vector3(-w * 0.5 + 0.5, bh + 0.1, 1.6), "idx": i, "wall": root.global_transform.basis.z})
			break
		_ladder(st, Vector3(lx, y, 0.2), fh)
		ladders.append({"a": root.global_transform * Vector3(lx, y, -0.1), "b": root.global_transform * Vector3(lx, top, -0.1),
			"step": root.global_transform * Vector3(lx - 0.8, top + 0.05, 0.2), "idx": i, "wall": root.global_transform.basis.z})
	# drop ladder: from the first platform down to the sidewalk
	_ladder(st, Vector3(-w * 0.5 + 0.45, 0.15, -0.3), first - 0.15)
	ladders.append({"a": root.global_transform * Vector3(-w * 0.5 + 0.45, 0.0, -0.6), "b": root.global_transform * Vector3(-w * 0.5 + 0.45, first, -0.6),
		"step": root.global_transform * Vector3(-w * 0.5 + 1.2, first + 0.05, 0.2), "idx": i, "wall": root.global_transform.basis.z})
	st.generate_normals()
	var mi = MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = mat; root.add_child(mi)
	return root

func _box(st: SurfaceTool, body, a: Vector3, b: Vector3) -> void:
	var c = [Vector3(a.x, a.y, a.z), Vector3(b.x, a.y, a.z), Vector3(b.x, b.y, a.z), Vector3(a.x, b.y, a.z),
		Vector3(a.x, a.y, b.z), Vector3(b.x, a.y, b.z), Vector3(b.x, b.y, b.z), Vector3(a.x, b.y, b.z)]
	for f in [[0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7], [1, 5, 6, 2], [3, 2, 6, 7], [4, 5, 1, 0]]:
		st.add_vertex(c[f[0]]); st.add_vertex(c[f[1]]); st.add_vertex(c[f[2]])
		st.add_vertex(c[f[0]]); st.add_vertex(c[f[2]]); st.add_vertex(c[f[3]])
	if body:
		var cs = CollisionShape3D.new(); var sh = BoxShape3D.new(); sh.size = (b - a).abs() + Vector3(0.001, 0.001, 0.001)
		cs.shape = sh; cs.position = (a + b) * 0.5; body.add_child(cs)

func _ladder(st: SurfaceTool, base: Vector3, height: float) -> void:
	for sx in [-0.22, 0.22]:
		_box(st, null, base + Vector3(sx - 0.02, 0, -0.02), base + Vector3(sx + 0.02, height, 0.02))
	var n = int(height / 0.3)
	for k in range(1, n + 1):
		var y = k * 0.3
		_box(st, null, base + Vector3(-0.22, y - 0.012, -0.012), base + Vector3(0.22, y + 0.012, 0.012))

# the ladder the player could grab: within reach horizontally and between its ends vertically
func ladder_near(p: Vector3):
	for L in ladders:
		var a: Vector3 = L.a; var b: Vector3 = L.b
		if Vector2(p.x - a.x, p.z - a.z).length() < 0.75 and p.y > a.y - 0.6 and p.y < b.y - 0.3: return L
	return null
