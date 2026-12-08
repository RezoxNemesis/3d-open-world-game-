extends RefCounted

# OREZ Forge Object Mode cars: doors / bonnet / boot are separate meshes with a hinge (info.parts), the cabin is
# <name>_interior.glb, and light groups are materials named ForgeLight_Head/Brake/IndL/IndR on the body.
# Blender coordinates in the json: (x, y, z) -> game (x, z, -y).

static func glb(p: String) -> Node3D:
	if not FileAccess.file_exists(p): return null
	var doc = GLTFDocument.new(); var st = GLTFState.new()
	if doc.append_from_file(p, st) != OK: return null
	return doc.generate_scene(st)

static func b2g(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[2]), -float(a[1]))

# Adds the interior and every hinged part under `root`, closed. Returns {part_name: {"pivot", "axis", "open"}}.
static func attach(root: Node3D, dir: String, info: Dictionary) -> Dictionary:
	var out = {}
	if info.has("interior"):
		var inn = glb(dir + "/" + String(info.interior))
		if inn: inn.name = "Interior"; root.add_child(inn)
	# parts on parts (a window inside its door) come after the part they ride on
	var order = []
	for k in info.get("parts", {}): if not info.parts[k].has("parent"): order.append(k)
	for k in info.get("parts", {}): if info.parts[k].has("parent"): order.append(k)
	for k in order:
		var p: Dictionary = info.parts[k]
		var mesh: Node3D = null
		if p.has("node"):
			# the part lives inside the body file (shared texture): lift it out onto its hinge
			mesh = root.find_child(String(p.node), true, false)
			if mesh: mesh.get_parent().remove_child(mesh); mesh.transform = Transform3D.IDENTITY
		elif p.has("file"):
			mesh = glb(dir + "/" + String(p.file))
		if mesh == null: continue
		var piv = Node3D.new(); piv.name = "Hinge_" + k; piv.position = b2g(p.hinge)
		var host: Node3D = root
		if p.has("parent") and out.has(String(p.parent)): host = out[String(p.parent)].pivot
		host.add_child(piv); piv.add_child(mesh)
		if p.has("slide"):
			# a sliding part (a door window going down): moves along its slide instead of turning
			out[k] = {"pivot": piv, "base": piv.position, "slide": b2g(p.slide), "t": 0.0, "want": 0.0}
		else:
			out[k] = {"pivot": piv, "axis": b2g(p.axis).normalized(), "open": deg_to_rad(float(p.open_deg)), "t": 0.0, "want": 0.0}
	return out

# eases every part toward its wanted opening (0 closed .. 1 open)
static func animate(parts: Dictionary, dt: float) -> void:
	for k in parts:
		var p = parts[k]
		if absf(p.t - p.want) < 0.001: continue
		p.t = move_toward(p.t, p.want, dt * 1.6)
		var e = p.t * p.t * (3.0 - 2.0 * p.t)
		if p.has("slide"): p.pivot.position = p.base + p.slide * e
		else: p.pivot.transform.basis = Basis(p.axis, p.open * e)

# light materials on a car (duplicated per car so each car switches its own)
static func light_mats(n: Node, out: Dictionary) -> void:
	if n is MeshInstance3D and n.mesh:
		for i in n.mesh.get_surface_count():
			var m = n.get_surface_override_material(i)
			if m == null: m = n.mesh.surface_get_material(i)
			if m is StandardMaterial3D and String(m.resource_name).begins_with("ForgeLight_"):
				var mm: StandardMaterial3D = m.duplicate()
				var kind = String(m.resource_name).substr(11).to_lower()
				mm.emission_enabled = true
				mm.emission = Color(1.0, 0.92, 0.8) if kind == "head" else (Color(1.0, 0.05, 0.02) if kind == "brake" else Color(1.0, 0.55, 0.05))
				mm.emission_energy_multiplier = 0.0
				n.set_surface_override_material(i, mm)
				if not out.has(kind): out[kind] = []
				out[kind].append(mm)
	for c in n.get_children(): light_mats(c, out)

static func set_light(mats: Dictionary, kind: String, energy: float) -> void:
	for m in mats.get(kind, []): m.emission_energy_multiplier = energy
