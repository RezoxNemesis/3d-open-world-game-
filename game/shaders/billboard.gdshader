// Times Square screens: bright LED panels with moving, made-up adverts (no real brands): big colour fields, a product shape,
// lines of "text", scrolling tickers, and the LED grid you see up close.
shader_type spatial;
render_mode unshaded, cull_back;
uniform float seed = 0.0;
uniform vec2 size = vec2(12.0, 8.0);
uniform float bright = 3.0;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed * 91.7) * 43758.5453); }
vec3 pal(float t) { return 0.5 + 0.5 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + t)); }
void fragment() {
	vec2 uv = UV; uv.y = 1.0 - uv.y;
	float t = TIME * 0.12 + seed * 10.0;
	float slot = floor(t); float f = fract(t);
	vec3 c1 = pal(h(vec2(slot, 1.0))); vec3 c2 = pal(h(vec2(slot, 2.0)) + 0.4);
	int kind = int(h(vec2(slot, 3.0)) * 4.0);
	vec3 col = mix(c1, c2, uv.y);
	if (kind == 0) {        // product on a gradient
		vec2 q = (uv - vec2(0.68, 0.5)) * vec2(size.x / size.y, 1.0);
		float bottle = step(length(q * vec2(2.2, 0.9)), 0.32);
		col = mix(col * 0.6, vec3(0.95), bottle);
	} else if (kind == 1) { // big diagonal bands, moving
		col = mix(c1, c2, step(0.5, fract((uv.x + uv.y) * 3.0 - TIME * 0.4)));
	} else if (kind == 2) { // a face-sized circle and a headline
		col = mix(c2 * 0.3, c1, smoothstep(0.42, 0.4, length((uv - vec2(0.3, 0.55)) * vec2(size.x / size.y, 1.0))));
	} else {                // ticker
		col = vec3(0.02, 0.02, 0.05); float row = floor(uv.y * 4.0);
		float scroll = fract(uv.x * size.x / 3.0 + TIME * (0.3 + 0.2 * h(vec2(row, 5.0))));
		col = mix(col, c1, step(0.35, h(vec2(floor(scroll * 9.0), row))) * step(0.2, fract(uv.y * 4.0)) * step(fract(uv.y * 4.0), 0.8));
	}
	// headline "text": blocks of letter shapes
	vec2 tl = uv * vec2(size.x * 1.6, 6.0);
	float line = step(0.15, uv.y) * step(uv.y, 0.32);
	float glyph = step(0.3, h(floor(tl * vec2(1.0, 1.0)) + slot)) * step(0.12, fract(tl.x)) * line * step(uv.x, 0.6) * step(0.06, uv.x);
	col = mix(col, vec3(1.0), glyph * float(kind != 3));
	// transition wipe between adverts
	col *= smoothstep(0.0, 0.04, f) * smoothstep(1.0, 0.96, f) * 0.85 + 0.15;
	// LED pixels and a dark bezel
	vec2 px = fract(UV * size * 18.0);
	col *= 0.75 + 0.25 * step(0.2, px.x) * step(0.2, px.y);
	float edge = step(0.01, UV.x) * step(UV.x, 0.99) * step(0.015, UV.y) * step(UV.y, 0.985);
	ALBEDO = col * edge * bright;
}
