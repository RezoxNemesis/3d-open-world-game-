extends Node
# Sound of the city. Real field recordings (Freesound, CC0, list in game_data/sfx/credits.json) for the air of Manhattan,
# rain, sirens, horns, footsteps and guns; the car the player drives gets its engine synthesised live from its rpm and throttle
# (firing pulses of a six-cylinder, exhaust burble, intake roar), so it follows every gear change exactly.
var main
var sfx = {}                  # key -> [AudioStream]
var amb_day: AudioStreamPlayer
var amb_night: AudioStreamPlayer
var amb_rain: AudioStreamPlayer
var steps: AudioStreamPlayer3D
var pool3d = []
var rain = 0.0
var traffic_snd = []        # engine loops riding on the nearest traffic cars
var traffic_t = 0.0
var skid: AudioStreamPlayer3D

# engine synth
var eng_player: AudioStreamPlayer3D
var eng_gen: AudioStreamGenerator
var eng_pb: AudioStreamGeneratorPlayback
var car = null
const SR = 22050.0
var ph = 0.0; var lp1 = 0.0; var lp2 = 0.0; var rum = 0.0
var rpm_s = 900.0; var thr_s = 0.0
var wlp1 = 0.0; var wlp2 = 0.0; var swell_ph = 0.0     # water rushing past a boat's hull

func setup(m, dir: String) -> void:
	main = m
	if DirAccess.dir_exists_absolute(dir):
		for f in DirAccess.get_files_at(dir):
			if not (f.ends_with(".ogg") or f.ends_with(".wav")): continue
			var key = f.get_basename(); key = key.substr(0, key.rfind("_"))
			var st = AudioStreamOggVorbis.load_from_file(dir + "/" + f) if f.ends_with(".ogg") else AudioStreamWAV.load_from_file(dir + "/" + f)
			if st == null: continue
			if not sfx.has(key): sfx[key] = []
			sfx[key].append(st)
	amb_day = _loop("amb_city", -8.0); amb_night = _loop("amb_night", -60.0); amb_rain = _loop("rain" if sfx.has("rain") else "rain2", -60.0)
	steps = AudioStreamPlayer3D.new(); steps.unit_size = 4.0; steps.max_polyphony = 3; add_child(steps)
	for i in 12:
		var p = AudioStreamPlayer3D.new(); p.unit_size = 12.0; p.max_distance = 600.0; add_child(p); pool3d.append(p)
	eng_gen = AudioStreamGenerator.new(); eng_gen.mix_rate = SR; eng_gen.buffer_length = 0.12
	eng_player = AudioStreamPlayer3D.new(); eng_player.stream = eng_gen; eng_player.unit_size = 8.0; eng_player.volume_db = -4.0; add_child(eng_player)

func _loop(key: String, db: float) -> AudioStreamPlayer:
	if not sfx.has(key): return null
	var p = AudioStreamPlayer.new(); var st = sfx[key][0]
	if st is AudioStreamOggVorbis: st.loop = true
	p.stream = st; p.volume_db = db; p.autoplay = true; add_child(p); p.play(randf() * 20.0)
	return p

func has(key: String) -> bool: return sfx.has(key)

func play_at(key: String, pos: Vector3, db := 0.0, pitch := 1.0, var_ := 0.08) -> void:
	if not sfx.has(key): return
	var best = pool3d[0]
	for p in pool3d:
		if not p.playing: best = p; break
	best.stream = sfx[key][randi() % sfx[key].size()]
	best.global_position = pos; best.volume_db = db; best.pitch_scale = pitch * randf_range(1.0 - var_, 1.0 + var_); best.play()

func footstep(pos: Vector3, running: bool) -> void:
	var key = "step_run" if running and sfx.has("step_run") else "step_concrete"
	if not sfx.has(key): return
	# single steps cut out of the recordings by tools/audio/sfx_prep.py
	steps.stream = sfx[key][randi() % sfx[key].size()]; steps.global_position = pos
	steps.volume_db = -4.0 if running else -9.0; steps.pitch_scale = randf_range(0.93, 1.07); steps.play()

func _process(dt: float) -> void:
	if main == null: return
	var night = 0.0
	if main.has_method("night_k"): night = main.night_k()
	if amb_day: amb_day.volume_db = linear_to_db(max(0.001, (1.0 - night * 0.6) * (1.0 - rain * 0.5) * 0.55))
	if amb_night: amb_night.volume_db = linear_to_db(max(0.001, night * 0.5))
	if amb_rain: amb_rain.volume_db = linear_to_db(max(0.001, rain * 0.8))
	# a siren somewhere in the city now and then, a horn on the avenue
	if randf() < dt / 45.0: play_at("siren", main.city.focus + Vector3(randf_range(-300, 300), 20, randf_range(-300, 300)), 4.0, 1.0, 0.03)
	if randf() < dt / 9.0: play_at("horn", main.city.focus + Vector3(randf_range(-80, 80), 1, randf_range(-80, 80)), -2.0, 1.0, 0.1)
	_engine()
	_traffic(dt)

func set_car(v) -> void:
	car = v
	if car: eng_player.reparent(car, false); eng_player.position = Vector3(0, 0.6, 1.4); eng_player.play(); eng_pb = eng_player.get_stream_playback()
	else:
		eng_player.stop(); eng_pb = null
		if car == null and eng_player.get_parent() != self: eng_player.reparent(self, false)

func _engine() -> void:
	if eng_pb == null or car == null or not is_instance_valid(car): return
	# tyres: squeal when the wheels lose grip
	if skid == null and sfx.has("tyre_skid"):
		skid = AudioStreamPlayer3D.new(); var st = sfx["tyre_skid"][0].duplicate()
		if st is AudioStreamWAV: st.loop_mode = AudioStreamWAV.LOOP_FORWARD; st.loop_end = int(st.get_length() * st.mix_rate)
		skid.stream = st; skid.unit_size = 10.0; add_child(skid)
	if skid:
		var grip = 1.0
		for w in car.wheels: grip = min(grip, w.get_skidinfo())
		var k = clamp((1.0 - grip) * 1.6, 0.0, 1.0) * clamp(car.linear_velocity.length() / 8.0, 0.0, 1.0)
		if k > 0.05:
			if not skid.playing: skid.play()
			skid.global_position = car.global_position; skid.volume_db = linear_to_db(k)
		elif skid.playing: skid.stop()
	var n = eng_pb.get_frames_available()
	if n <= 0: return
	var target_rpm: float = car.rpm
	var thr: float = car.throttle
	var boat = car.is_in_group("boats")
	var wspd = clampf(absf(car.v) / 19.0, 0.0, 1.0) if boat else 0.0
	var buf = PackedVector2Array(); buf.resize(n)
	for i in n:
		rpm_s += (target_rpm - rpm_s) * 0.0009
		thr_s += (thr - thr_s) * 0.0006
		var f = rpm_s / 20.0                               # six cylinders, four strokes: three firings per revolution
		ph += f / SR
		if ph >= 1.0: ph -= 1.0; rum = randf_range(0.85, 1.15)   # every firing a little different
		# a firing pulse: sharp attack, quick decay, plus its half-order (uneven exhaust)
		var pulse = exp(-ph * (9.0 + 5.0 * thr_s)) * rum - 0.18
		var half = sin(TAU * ph * 0.5) * 0.25
		var noise = randf_range(-1.0, 1.0) * (0.05 + 0.25 * thr_s * rpm_s / 6500.0)
		var x = pulse + half + noise
		# exhaust pipe: two one-pole low-passes, brighter with throttle and revs
		var a = clamp(0.06 + 0.18 * thr_s + rpm_s / 6500.0 * 0.15, 0.02, 0.6)
		lp1 += (x - lp1) * a; lp2 += (lp1 - lp2) * a
		var s = lp2 * (0.55 + 0.45 * thr_s) * 0.9
		if boat:
			# the hull on the water: low rumbling wash that swells with the waves and hisses with speed
			swell_ph += 1.0 / (SR * 5.5)
			if swell_ph > 1.0: swell_ph -= 1.0
			var wn = randf_range(-1.0, 1.0)
			wlp1 += (wn - wlp1) * (0.02 + 0.10 * wspd); wlp2 += (wlp1 - wlp2) * (0.05 + 0.2 * wspd)
			var slap = 0.55 + 0.45 * sin(TAU * swell_ph) * sin(TAU * swell_ph * 2.7 + 1.0)
			s = s * 0.75 + (wlp2 * 2.2 + (wlp1 - wlp2) * wspd * 1.4) * (0.25 + 0.75 * wspd) * slap
		buf[i] = Vector2(s, s)
	eng_pb.push_buffer(buf)

func _traffic(dt: float) -> void:
	if not sfx.has("engine_idle") or main.traffic == null or not ("cars" in main.traffic): return
	if traffic_snd.is_empty():
		for i in 5:
			var p = AudioStreamPlayer3D.new(); var st = sfx["engine_idle"][i % sfx["engine_idle"].size()].duplicate()
			if st is AudioStreamOggVorbis: st.loop = true
			p.stream = st; p.unit_size = 5.0; p.max_distance = 70.0; p.volume_db = -6.0; add_child(p); p.play(randf() * 5.0)
			traffic_snd.append([p, null])
	traffic_t -= dt
	if traffic_t <= 0.0:
		traffic_t = 0.5
		var cam = get_viewport().get_camera_3d()
		if cam == null: return
		var near = []
		for c in main.traffic.cars:
			if c.get("body") and is_instance_valid(c.body): near.append([c.body.global_position.distance_squared_to(cam.global_position), c])
		near.sort_custom(func(a, b): return a[0] < b[0])
		for i in traffic_snd.size(): traffic_snd[i][1] = near[i][1] if i < near.size() else null
	for e in traffic_snd:
		var p: AudioStreamPlayer3D = e[0]; var c = e[1]
		if c == null or not is_instance_valid(c.body): p.volume_db = -80.0; continue
		p.global_position = c.body.global_position + Vector3(0, 0.5, 0)
		var v = float(c.get("v", 0.0))
		p.pitch_scale = clamp(0.8 + v / 14.0, 0.7, 2.2); p.volume_db = lerp(-12.0, -3.0, clamp(v / 15.0, 0.0, 1.0))
