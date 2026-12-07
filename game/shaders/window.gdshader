// A window of the facade kit, up close. The quad sits on the wall plane; behind it this shader traces the masonry reveal
// (the sides, head and inner sill of the opening), the painted sash with its rails and muntins, glass that reflects the sky,
// curtains or blinds, and the room behind (interior mapping) - lit at night in some flats.
// INSTANCE_CUSTOM.r: per-window seed.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform int style = 2;                  // 1 stone, 2 brick, 3 concrete
uniform vec2 size = vec2(1.0, 1.8);     // the opening, metres
uniform float reveal = 0.13;            // depth of the opening to the sash
uniform vec3 reveal_col : source_color = vec3(0.42, 0.24, 0.18);
uniform vec3 frame_col : source_color = vec3(0.88, 0.87, 0.83);
uniform float night = 0.0;
uniform float wet = 0.0;
uniform sampler2D reveal_tex : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 v_world;
varying float v_seed;
varying vec3 v_along;
varying vec3 v_out;

float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_seed = INSTANCE_CUSTOM.r;
	v_along = normalize(MODEL_MATRIX[0].xyz);
	v_out = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

vec3 room(vec2 f, vec3 d, float seed, float lit) {
	// f: 0..1 on the glass; d: ray in window units (x across, y up, z into the room)
	vec3 o = vec3(f, 0.0);
	float depth = 2.2 + 1.6 * seed;
	vec3 tb = (vec3(d.x > 0.0 ? 1.6 : -0.6, d.y > 0.0 ? 1.25 : -0.45, depth) - o) / d;
	float t = min(min(tb.x, tb.y), tb.z); vec3 p = o + d * t;
	vec3 wallc = mix(vec3(0.66, 0.63, 0.57), vec3(0.78, 0.74, 0.66), h11(seed * 31.0));
	vec3 c;
	if (t == tb.z) {
		c = wallc * 0.85;
		float art = step(0.2, p.x) * step(p.x, 0.7) * step(0.45, p.y) * step(p.y, 0.8) * step(0.45, h11(seed * 7.0));
		c = mix(c, vec3(0.2, 0.25, 0.3) + 0.4 * vec3(h11(seed * 3.0), h11(seed * 5.0), h11(seed * 9.0)), art);
		float sofa = step(p.y, 0.05) * step(0.5, h11(seed * 11.0));
		c = mix(c, vec3(0.25, 0.2, 0.18), sofa);
	} else if (t == tb.y) c = d.y > 0.0 ? vec3(0.86, 0.85, 0.82) : mix(vec3(0.36, 0.24, 0.15), vec3(0.45, 0.42, 0.4), step(0.5, seed));
	else c = wallc * 0.7;
	float fall = 1.0 - clamp(p.z / (depth * 1.4), 0.0, 0.7);
	vec3 lamp = mix(vec3(1.0, 0.76, 0.5), vec3(0.86, 0.92, 1.0), step(0.75, h11(seed * 13.0)));
	return c * fall * mix(vec3(0.2), lamp * 1.3, lit);
}

void fragment() {
	float seed = v_seed;
	vec3 n = normalize(v_out); vec3 al = normalize(v_along); vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 V = normalize(v_world - CAMERA_POSITION_WORLD);
	vec3 vt = vec3(dot(V, al), dot(V, up), dot(V, -n));
	vt.z = max(vt.z, 0.02);
	vec2 o = vec2(UV.x * size.x, (1.0 - UV.y) * size.y);
	// the reveal: a box size.x by size.y by `reveal` behind the glass line
	float tx = vt.x > 0.0 ? (size.x - o.x) / vt.x : -o.x / min(vt.x, -1e-4);
	float ty = vt.y > 0.0 ? (size.y - o.y) / vt.y : -o.y / min(vt.y, -1e-4);
	float tz = reveal / vt.z;
	float t = min(min(tx, ty), tz);
	vec3 p = vec3(o, 0.0) + vt * t;
	vec3 alb; float rough = 0.85; float spec = 0.4; vec3 em = vec3(0.0); vec3 nw = n;
	float lit = step(0.68, h11(seed * 17.0 + 1.0)) * night;
	if (t < tz) {
		// masonry of the reveal, darker deeper in
		float dk = p.z / reveal;
		vec2 tuv = (t == tx) ? vec2(p.z, p.y) : vec2(p.x, p.z);
		alb = reveal_col * mix(vec3(1.0), texture(reveal_tex, tuv * 0.6).rgb * 1.8, 0.5) * mix(1.0, 0.55, dk);
		if (t == ty && vt.y > 0.0) alb *= 0.6;                  // the head (soffit) is in shade
		nw = (t == tx) ? (vt.x > 0.0 ? -al : al) : (vt.y > 0.0 ? -up : up);
		em = alb * lit * 0.06;
	} else {
		// the sash plane
		vec2 q = p.xy;
		float fw = style == 3 ? 0.04 : 0.065;
		float fr = step(q.x, fw) + step(size.x - fw, q.x) + step(q.y, fw) + step(size.y - fw, q.y);
		float meet = style == 3 ? step(abs(q.y - size.y * 0.22), 0.022) : step(abs(q.y - size.y * 0.5), 0.035);
		float mun = (style == 1) ? step(abs(q.x - size.x * 0.5), 0.016) : 0.0;
		if (style == 2 && h11(seed * 41.0) > 0.7) mun = step(abs(q.x - size.x * 0.5), 0.014);
		if (fr + meet + mun > 0.5) {
			alb = mix(frame_col, vec3(0.1, 0.1, 0.11), step(0.8, h11(seed * 23.0)));
			rough = 0.45; spec = 0.5;
		} else {
			vec2 f = q / size;
			vec3 d = normalize(vec3(vt.x / size.x, vt.y / size.y, vt.z / size.x));
			vec3 inside = room(f, d, seed, lit);
			// curtains, blinds or nothing
			float cs = h11(seed * 53.0);
			if (cs < 0.35) {
				float open_ = 0.18 + 0.25 * h11(seed * 61.0);
				float cur = 1.0 - step(open_, f.x) * step(f.x, 1.0 - open_);
				vec3 cc = mix(vec3(0.78, 0.74, 0.66), vec3(0.45, 0.2, 0.18), step(0.6, h11(seed * 71.0)));
				inside = mix(inside, cc * (0.55 + 0.45 * sin(f.x * 70.0) * 0.3) * mix(0.35, 1.25, lit), cur);
			} else if (cs < 0.6) {
				float down = 0.25 + 0.6 * h11(seed * 67.0);
				float bl = step(1.0 - down, f.y) * (0.85 + 0.15 * step(0.5, fract(f.y * size.y * 22.0)));
				inside = mix(inside, vec3(0.82, 0.8, 0.74) * mix(0.45, 1.3, lit), step(1.0 - down, f.y) * bl);
			}
			float facing = clamp(dot(-V, n), 0.0, 1.0);
			vec3 glass = vec3(0.04, 0.05, 0.055);
			alb = mix(glass, inside, 0.18 + 0.32 * facing + 0.45 * lit);
			em = inside * lit * 1.1;
			rough = 0.04; spec = 0.85;
		}
	}
	if (wet > 0.0) rough = mix(rough, 0.08, wet * 0.6);
	ALBEDO = alb;
	ROUGHNESS = rough;
	SPECULAR = spec;
	EMISSION = em;
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
}
