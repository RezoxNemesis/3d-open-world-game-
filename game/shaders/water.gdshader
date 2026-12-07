// River water (Hudson, East River): moving normals, depth colour from the river bed, sky and city reflected (screen-space + sky).
shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_back, specular_schlick_ggx;
uniform vec3 deep : source_color = vec3(0.02, 0.07, 0.085);
uniform vec3 shallow : source_color = vec3(0.07, 0.16, 0.16);
uniform sampler2D normal_a : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture, filter_linear_mipmap;
uniform float wind = 1.0;
varying vec3 w;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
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
	ALBEDO = mix(shallow, deep, depth);
	ROUGHNESS = 0.06;
	METALLIC = 0.0;
	SPECULAR = 0.6;
	ALPHA = mix(0.55, 0.97, depth);
}
