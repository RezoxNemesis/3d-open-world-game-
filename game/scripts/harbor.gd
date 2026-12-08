extends Node3D
# The harbor: OREZ Forge ferries and tugboats crossing the Hudson, the East River and the Upper Bay on their real
# routes, back and forth, rocking on the swell. Ambient (not drivable); they only exist when their model is installed.

var boats = []
var origin_lat = 40.7580
var origin_lon = -73.9855
var KX = 0.0
var KY = 0.0

# route (lat, lon pairs), model, speed m/s
const ROUTES = [
	[[[40.7013, -74.0130], [40.6930, -74.0440]], "ferry", 7.0],                 # Battery - Liberty Island
	[[[40.7590, -74.0080], [40.7120, -74.0270], [40.7590, -74.0080]], "ferry", 8.0],   # Hudson: Midtown - Paulus Hook
	[[[40.7040, -73.9960], [40.7470, -73.9650], [40.7680, -73.9480]], "tugboat", 4.5], # East River
	[[[40.6950, -74.0150], [40.7300, -74.0220], [40.7800, -74.0010]], "tugboat", 4.0], # Hudson, northbound
	[[[40.6990, -74.0040], [40.6890, -74.0250]], "ferry", 6.0],                 # Governors Island
]

func setup(data_dir: String, man: Dictionary) -> void:
	origin_lat = float(man.origin.lat); origin_lon = float(man.origin.lon)
	var phi = deg_to_rad(origin_lat)
	KY = 111132.92 - 559.82 * cos(2 * phi) + 1.175 * cos(4 * phi)
	KX = 111412.84 * cos(phi) - 93.5 * cos(3 * phi)
	var cache = {}
	for r in ROUTES:
		var file = data_dir + "/props/" + String(r[1]) + ".glb"
		if not FileAccess.file_exists(file): continue
		if not cache.has(file):
			var doc = GLTFDocument.new(); var st = GLTFState.new()
			if doc.append_from_file(file, st) != OK: continue
			cache[file] = doc.generate_scene(st)
		var pts = []
		for ll in r[0]: pts.append(_xz(ll[0], ll[1]))
		var n: Node3D = cache[file].duplicate()
		add_child(n)
		boats.append({"node": n, "pts": pts, "seg": 0, "t": randf(), "dir": 1, "speed": float(r[2]), "phase": randf() * 10.0})
	for k in cache: cache[k].free()

func _xz(lat: float, lon: float) -> Vector3:
	return Vector3((lon - origin_lon) * KX, 0.0, -(lat - origin_lat) * KY)

func _process(dt: float) -> void:
	var now = Time.get_ticks_msec() / 1000.0
	for b in boats:
		var a: Vector3 = b.pts[b.seg]; var c: Vector3 = b.pts[b.seg + 1]
		var L = max(1.0, a.distance_to(c))
		b.t += b.dir * b.speed * dt / L
		if b.t >= 1.0 or b.t <= 0.0:
			if b.dir > 0 and b.seg < b.pts.size() - 2: b.seg += 1; b.t = 0.0
			elif b.dir < 0 and b.seg > 0: b.seg -= 1; b.t = 1.0
			else: b.dir = -b.dir; b.t = clamp(b.t, 0.0, 1.0)
			a = b.pts[b.seg]; c = b.pts[b.seg + 1]
		var p = a.lerp(c, b.t)
		var fwd = (c - a).normalized() * b.dir
		var n: Node3D = b.node
		n.global_position = p + Vector3(0, sin(now * 0.7 + b.phase) * 0.15, 0)
		if fwd.length() > 0.1:
			n.look_at(n.global_position + fwd, Vector3.UP); n.rotate_object_local(Vector3.UP, PI)     # models face +Z
		n.rotate_object_local(Vector3.FORWARD, sin(now * 0.5 + b.phase) * 0.02)

func _exit_tree() -> void:
	boats.clear()
