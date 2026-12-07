// Sky over New York: physically-inspired day gradient with haze at the horizon, sun disk and glow, dusk colours, a moon and
// stars at night, faint city glow on the horizon after dark.
shader_type sky;
uniform float night = 0.0;
uniform float dusk = 0.0;
uniform float cloud = 0.0;          // 0 clear .. 1 storm overcast
uniform vec3 day_top : source_color = vec3(0.23, 0.42, 0.78);
uniform vec3 day_hor : source_color = vec3(0.66, 0.76, 0.88);
uniform vec3 dusk_hor : source_color = vec3(0.98, 0.52, 0.24);
uniform vec3 night_top : source_color = vec3(0.004, 0.008, 0.025);
uniform vec3 night_hor : source_color = vec3(0.05, 0.045, 0.07);
float h(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
void sky() {
	vec3 d = EYEDIR; float up = clamp(d.y, -0.2, 1.0);
	float hz = pow(1.0 - clamp(up, 0.0, 1.0), 4.0);
	vec3 day = mix(day_top, day_hor, hz);
	vec3 sd = LIGHT0_DIRECTION;
	float sa = max(dot(d, sd), 0.0);
	vec3 duskc = mix(day, dusk_hor, hz * (0.4 + 0.6 * pow(sa, 3.0)));
	vec3 col = mix(day, duskc, dusk);
	vec3 nt = mix(night_top, night_hor, hz) + vec3(0.09, 0.06, 0.04) * pow(1.0 - clamp(up, 0.0, 1.0), 12.0);   // city glow
	col = mix(col, nt, night);
	if (LIGHT0_ENABLED) {
		col += LIGHT0_COLOR * LIGHT0_ENERGY * (pow(sa, 900.0) * 40.0 + pow(sa, 12.0) * 0.25 * (1.0 - night));
	}
	// cloud deck: soft grey layers drifting, thicker toward the horizon; hides the sun disc and the stars
	vec2 cp = d.xz / max(d.y, 0.06) * 0.35;
	float n = 0.0, a = 0.5; vec2 q = cp;
	for (int i = 0; i < 5; i++) { n += a * (h(vec3(floor(q), 1.0)) * 0.5 + 0.5 * h(vec3(floor(q + 0.5), 2.0))); q *= 2.03; a *= 0.5; }
	vec3 grey = mix(vec3(0.55, 0.57, 0.6), vec3(0.3, 0.32, 0.35), n) * (1.0 - night * 0.93);
	float cov = clamp(cloud * (0.75 + 0.5 * n), 0.0, 1.0);
	col = mix(col, grey, cov * clamp(up * 3.0 + 0.4, 0.0, 1.0));
	// stars and the moon
	vec3 sp = floor(d * 420.0);
	float st = step(0.9975, h(sp)) * clamp(up * 4.0, 0.0, 1.0) * night * (1.0 - cloud);
	col += vec3(st) * (0.6 + 0.8 * h(sp + 1.0));
	vec3 md = normalize(vec3(-0.45, 0.55, 0.7));
	col += (1.0 - cloud) * vec3(0.9, 0.92, 1.0) * smoothstep(0.9993, 0.9996, dot(d, md)) * night * 3.0 + vec3(0.2, 0.25, 0.35) * pow(max(dot(d, md), 0.0), 60.0) * night;
	if (d.y < 0.0) col = mix(col, vec3(0.12, 0.13, 0.14) * (1.0 - night * 0.9), clamp(-d.y * 6.0, 0.0, 1.0));
	COLOR = col;
}
