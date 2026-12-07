// River water (Hudson, East River): moving normals, depth colour from the river bed, sky and city reflected (screen-space + sky).
shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_back, specular_schlick_ggx;
uniform vec3 deep : source_color = vec3(0.02, 0.07, 0.085);
uniform vec3 shallow : source_color = vec3(0.07, 0.16, 0.16);
uniform sampler2D normal_a : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear_mipmap;
uniform float wind = 1.0;
uniform float wave_amp = 1.0;     // 1 calm harbour .. 2.5 storm
uniform vec3 focus = vec3(0.0);
uniform bool is_far = false;     // the big plane leaves a hole where the near patch is
uniform vec3 patch_center = vec3(0.0);   // waves only near the camera, flat far away (the far plane is coarse)
varying vec3 w;
varying float crest;
// Gerstner waves: points move in circles, so crests sharpen and troughs flatten like real water
vec3 gerstner(vec2 p, vec2 dir, float wl, float a, float t, inout vec3 tan_x, inout vec3 tan_z) {
	float k = 6.2831 / wl; float c = sqrt(9.8 / k); vec2 d = normalize(dir);
	float f = k * (dot(d, p) - c * t); float q = 0.6 / (k * a * 4.0 + 0.001);
	tan_x += vec3(-q * d.x * d.x * a * k * sin(f), d.x * a * k * cos(f), -q * d.x * d.y * a * k * sin(f));
	tan_z += vec3(-q * d.x * d.y * a * k * sin(f), d.y * a * k * cos(f), -q * d.y * d.y * a * k * sin(f));
	return vec3(q * a * d.x * cos(f), a * sin(f), q * a * d.y * cos(f));
}
void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float near = 1.0 - smoothstep(250.0, 600.0, length(w.xz - focus.xz));
	vec3 tx = vec3(1, 0, 0), tz = vec3(0, 0, 1);
	vec3 d = vec3(0.0);
	d += gerstner(w.xz, vec2(1.0, 0.3), 23.0, 0.16 * wave_amp, TIME, tx, tz);
	d += gerstner(w.xz, vec2(0.6, 1.0), 11.0, 0.08 * wave_amp, TIME, tx, tz);
	d += gerstner(w.xz, vec2(-0.7, 0.5), 6.5, 0.045 * wave_amp, TIME, tx, tz);
	d += gerstner(w.xz, vec2(0.2, -1.0), 3.7, 0.022 * wave_amp, TIME, tx, tz);
	VERTEX += d * near;
	crest = clamp(d.y / (0.25 * wave_amp) , 0.0, 1.0) * near;
	vec3 nrm = normalize(cross(tz, tx));
	NORMAL = normalize(mix(vec3(0, 1, 0), nrm, near));
	w += d * near;
}
void fragment() {
	if (is_far && abs(w.x - patch_center.x) < 598.0 && abs(w.z - patch_center.z) < 598.0) discard;
	float t = TIME;
	vec2 p = w.xz;
	vec3 n1 = texture(normal_a, p * 0.035 + vec2(t * 0.012, t * 0.008) * wind).rgb;
	vec3 n2 = texture(normal_a, p * 0.11 + vec2(-t * 0.02, t * 0.025) * wind).rgb;
	vec3 n3 = texture(normal_a, p * 0.006 + vec2(t * 0.002, -t * 0.003)).rgb;
	NORMAL_MAP = normalize(n1 * 0.45 + n2 * 0.35 + n3 * 0.2);
	NORMAL_MAP_DEPTH = 0.55;
	float z = texture(depth_tex, SCREEN_UV).r;
	vec4 up = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0); up.xyz /= up.w;
	float depth = clamp((VERTEX.z - up.z) * 0.25, 0.0, 1.0);
	// foam: along the sea walls and piers (shallow screen depth) and on the highest crests
	float shore = 1.0 - smoothstep(0.0, 0.6, (VERTEX.z - up.z));
	float fnoise = texture(normal_a, p * 0.25 + vec2(t * 0.05, 0.0)).r;
	float foam = clamp(shore * 1.4 * smoothstep(0.35, 0.7, fnoise) + smoothstep(0.75, 1.0, crest) * 0.6 * smoothstep(0.45, 0.6, fnoise), 0.0, 1.0);
	ALBEDO = mix(mix(shallow, deep, depth), vec3(0.85, 0.88, 0.9), foam);
	ROUGHNESS = mix(0.06, 0.7, foam);
	METALLIC = 0.0;
	SPECULAR = 0.6;
	ALPHA = max(mix(0.55, 0.97, depth), foam);
}
