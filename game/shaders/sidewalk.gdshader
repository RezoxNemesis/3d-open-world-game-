// New York sidewalk: grey concrete flags (about 1.5 m) with dark joints, stains, gum spots and wear.
shader_type spatial;
uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ntex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wet = 0.0;
varying vec3 w;
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 p = w.xz;
	vec2 cell = floor(p / 1.52); vec2 f = fract(p / 1.52);
	float joint = 1.0 - step(0.018, f.x) * step(f.x, 0.982) * step(0.018, f.y) * step(f.y, 0.982);
	vec3 t = texture(tex, p * 0.31).rgb;
	float tone = 0.88 + 0.18 * h21(cell);
	vec3 c = vec3(0.33, 0.325, 0.315) * tone * (0.75 + 0.5 * dot(t, vec3(0.333)));
	float stain = smoothstep(0.65, 1.0, h21(floor(p * 0.6) + 3.0)) * smoothstep(0.5, 0.0, length(fract(p * 0.6) - 0.5));
	c *= 1.0 - 0.25 * stain;
	float gum = step(0.985, h21(floor(p * 6.0))) * step(length(fract(p * 6.0) - 0.5), 0.22);
	c = mix(c, vec3(0.22), gum * 0.8);
	c = mix(c, vec3(0.2, 0.2, 0.21), joint * 0.8);
	ALBEDO = c * (1.0 - 0.35 * wet);
	ROUGHNESS = mix(0.88, 0.25, wet) - joint * 0.1;
	NORMAL_MAP = texture(ntex, p * 0.31).rgb;
	NORMAL_MAP_DEPTH = 0.6;
}
