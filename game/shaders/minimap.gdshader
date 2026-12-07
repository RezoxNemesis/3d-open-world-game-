// Round minimap: the city map turned with the camera, a soft rim, roads and buildings from the real data.
shader_type canvas_item;
uniform sampler2D map : source_color, filter_linear_mipmap;
uniform vec2 center = vec2(0.5);      // player in map UV
uniform float radius = 0.02;          // map UV width shown from centre to rim
uniform float rot = 0.0;
uniform float aspect = 1.7;           // map width / height
uniform float full = 0.0;             // 1 = whole map, square, no rotation
void fragment() {
	vec2 p = UV - 0.5;
	if (full > 0.5) { COLOR = texture(map, UV); COLOR.a = 0.94; }
	else {
		float r = length(p);
		float c = cos(rot), s = sin(rot);
		vec2 q = vec2(c * p.x - s * p.y, s * p.x + c * p.y);
		vec2 uv = center + q * 2.0 * radius * vec2(1.0, aspect);
		vec3 col = texture(map, uv).rgb;
		if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) col = vec3(0.07, 0.16, 0.23);
		col = mix(col, vec3(0.95), smoothstep(0.47, 0.49, r) * (1.0 - smoothstep(0.495, 0.5, r)));
		COLOR = vec4(col, (1.0 - smoothstep(0.49, 0.5, r)) * 0.92);
	}
}
