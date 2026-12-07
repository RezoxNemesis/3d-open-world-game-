// Building walls of Lumen City. Every wall comes from the real map with UVs in metres (u along the wall, v height above the
// street), so floors line up across a whole block. Windows, rooms behind them, storefronts, spandrels and masonry are drawn here.
// style: 0 glass curtain wall, 1 stone (pre-war), 2 brick walk-up, 3 concrete. COLOR = tint (rgb) + seed (a).
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform int style = 1;
uniform float floor_h = 3.6;
uniform float bay_w = 1.8;
uniform float night = 0.0;          // 0 day .. 1 night (lit rooms)
uniform float wet = 0.0;
uniform sampler2D wall_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wall_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wall_tex_scale = 0.5;    // repeats per metre
uniform vec3 frame_color : source_color = vec3(0.12, 0.13, 0.14);
uniform float kit_near = 0.0;        // 1: the facade kit puts real windows near the camera, so paint none there
uniform vec2 kit_fade = vec2(262.0, 318.0);
uniform float kit_maxv = 45.0;      // the kit stops here (tall walls keep painted windows higher up)

varying vec3 v_world;
varying vec3 v_wnorm;

float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float h31(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnorm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

// a room behind the glass: back wall, side walls, floor and ceiling, seen through a window cell (interior mapping)
vec3 room(vec2 f, vec3 vt, float seed, float lit, out float emis) {
	// f: 0..1 across the window; vt: view ray in the wall's frame (x along, y up, z into the building)
	vec3 o = vec3(f, 0.0); vec3 d = normalize(vt);
	float depth = 1.2 + 0.8 * seed;
	vec3 tb = (vec3(step(0.0, d.x), step(0.0, d.y), 1.0) - o) / max(abs(d), vec3(1e-4)) * sign(max(abs(d), vec3(1e-4)));
	tb = (vec3(d.x > 0.0 ? 1.0 : 0.0, d.y > 0.0 ? 1.0 : 0.0, depth) - o) / d;
	float t = min(min(tb.x, tb.y), tb.z); vec3 p = o + d * t;
	vec3 wallc = mix(vec3(0.62, 0.6, 0.56), vec3(0.75, 0.7, 0.62), seed);
	vec3 c;
	if (t == tb.z) {   // back wall, with a picture or shelves
		c = wallc * 0.8;
		float shelf = step(0.25, p.x) * step(p.x, 0.75) * step(0.3, p.y) * step(p.y, 0.62) * step(0.5, fract(seed * 7.3));
		c = mix(c, vec3(0.25, 0.18, 0.12) * (0.7 + 0.6 * h21(vec2(floor(p.x * 9.0), seed))), shelf);
	} else if (t == tb.y) {
		c = d.y > 0.0 ? vec3(0.85, 0.84, 0.8) : mix(vec3(0.32, 0.22, 0.15), vec3(0.4, 0.38, 0.36), step(0.5, seed));   // ceiling / floor
	} else c = wallc * 0.65;
	float fall = 1.0 - clamp(p.z / (depth * 1.3), 0.0, 0.75);
	vec3 lamp = mix(vec3(1.0, 0.78, 0.52), vec3(0.85, 0.92, 1.0), step(0.72, fract(seed * 13.1)));
	emis = lit;
	return c * fall * mix(vec3(0.16), lamp * 1.25, lit);
}

void fragment() {
	vec2 uv = UV;                         // metres
	float seed = COLOR.a;
	vec3 tint = COLOR.rgb;
	// the wall's own frame from the world position and the UVs
	vec3 n = normalize(v_wnorm);
	vec3 along = normalize(vec3(n.z, 0.0, -n.x));
	vec3 dpx = dFdx(v_world), dpy = dFdy(v_world); vec2 dux = dFdx(uv), duy = dFdy(uv);
	vec3 tg = dpx * duy.y - dpy * dux.y; if (dot(tg, along) < 0.0) along = -along;
	vec3 viewW = normalize(v_world - CAMERA_POSITION_WORLD);
	vec3 vt = vec3(dot(viewW, along), dot(viewW, vec3(0, 1, 0)), dot(viewW, -n));

	float fh = floor_h, bw = bay_w;
	float flr = floor(uv.y / fh);
	float shopH = (style == 2) ? 3.8 : 4.6;
	bool ground_floor = uv.y < shopH && uv.y > -0.5;
	vec2 cell = vec2(floor(uv.x / bw), flr);
	vec2 f = vec2(fract(uv.x / bw), fract(uv.y / fh));
	float rs = h31(vec3(cell, seed * 97.0));
	float lit = step(0.72, h31(vec3(cell * vec2(0.5, 1.0), seed * 13.0 + 3.0))) * night;
	float px = length(fwidth(uv / vec2(bw, fh)));          // how big a window is on screen (far away: average it out)

	vec2 jt = vec2(0.0);     // curtain-wall panels are never perfectly flat: each one tilts a hair, so reflections break up panel by panel
	vec3 alb; float rough = 0.8; float metal = 0.0; vec3 em = vec3(0.0); float spec = 0.5;
	vec3 wall_t = texture(wall_albedo, uv * wall_tex_scale).rgb;
	vec3 wall = tint * mix(vec3(1.0), wall_t * 2.0, 0.55);
	float win = 0.0, frame = 0.0, sill = 0.0;
	if (ground_floor) {
		// storefront: big glass between piers, a sign band, a kick plate
		float sb = 6.0 + 4.0 * h21(vec2(floor(uv.x / 7.0), seed));
		float fx = fract(uv.x / sb);
		float pier = step(fx, 0.06) + step(0.94, fx);
		float sign_ = step(shopH - 1.0, uv.y);
		float kick = step(uv.y, 0.5);
		win = (1.0 - pier) * (1.0 - sign_) * (1.0 - kick);
		frame = (1.0 - pier) * (step(abs(fract(fx * 3.0) - 0.5), 0.012) + step(abs(uv.y - (shopH - 1.05)), 0.04)) * win;
		vec3 signc = mix(vec3(0.08, 0.1, 0.12), vec3(0.55, 0.12, 0.1), step(0.5, h21(vec2(floor(uv.x / sb), seed + 1.0))));
		alb = mix(wall, signc, sign_ * (1.0 - pier));
		if (sign_ * (1.0 - pier) > 0.5) em = signc * 0.6 * night * step(0.4, h21(vec2(floor(uv.x / sb), seed + 4.0)));
		lit = mix(0.25, 1.0, night) * step(0.15, h21(vec2(floor(uv.x / sb), seed + 9.0)));
		f = vec2(fract(uv.x / (sb / 3.0)), clamp((uv.y - 0.5) / (shopH - 1.5), 0.0, 1.0));
	} else if (style == 0) {
		// glass curtain wall: full-height glass, thin mullions, dark spandrel at each slab
		float mul = step(f.x, 0.035) + step(0.965, f.x);
		float span = step(f.y, 0.16);
		win = (1.0 - mul) * (1.0 - span);
		frame = mul;
		alb = mix(tint * 0.35, frame_color, mul);
		alb = mix(alb, tint * 0.22, span);
		rough = 0.35; metal = 0.4;
		jt = (vec2(h31(vec3(cell, seed * 31.0)), h31(vec3(cell.yx, seed * 17.0 + 5.0))) - 0.5) * 0.035;
		tint *= 0.9 + 0.2 * h31(vec3(cell * vec2(1.0, 0.25), seed));   // panels from different batches
	} else {
		// masonry: punched windows with sills and lintels; brick walls get the brick picture
		float ww = style == 2 ? 0.46 : style == 1 ? 0.52 : 0.6, wh = style == 3 ? 0.5 : 0.56;
		float x0 = 0.5 - ww * 0.5, y0 = 0.28;
		win = step(x0, f.x) * step(f.x, 1.0 - x0) * step(y0, f.y) * step(f.y, y0 + wh);
		float fw = 0.045;
		frame = win * (1.0 - step(x0 + fw * ww, f.x) * step(f.x, 1.0 - x0 - fw * ww) * step(y0 + fw, f.y) * step(f.y, y0 + wh - fw));
		frame += win * step(abs(f.y - (y0 + wh * 0.55)), 0.012);         // sash
		sill = step(x0 - 0.04, f.x) * step(f.x, 1.0 - x0 + 0.04) * step(y0 - 0.045, f.y) * step(f.y, y0) ;
		float lint = (style == 1) ? step(x0 - 0.03, f.x) * step(f.x, 1.0 - x0 + 0.03) * step(y0 + wh, f.y) * step(f.y, y0 + wh + 0.06) : 0.0;
		// near the camera the kit's modules stand where these windows are: leave the plain wall
		float rowb = flr * fh + y0 * fh;
		float kn = kit_near * (1.0 - smoothstep(kit_fade.x, kit_fade.y, length(v_world - CAMERA_POSITION_WORLD))) * step(shopH, rowb) * step(rowb + wh * fh, kit_maxv);
		if (kn > 0.0) { float keep = step(kn, h21(SCREEN_UV * 731.0 + seed) * 0.999 + 0.0005); win *= keep; frame *= keep; sill *= keep; lint *= keep; }
		alb = wall;
		alb = mix(alb, tint * 1.15 + 0.08, max(sill, lint));
		// belt course every few floors on stone
		if (style == 1) alb = mix(alb, tint * 1.12, step(abs(f.y - 0.02), 0.025) * step(0.5, fract(flr / 3.0 + 0.17)));
		// weathering: darker near the ground and streaks under sills
		alb *= 0.82 + 0.18 * vnoise(uv * vec2(0.6, 0.15) + seed * 10.0);
		alb *= mix(1.0, 0.85, step(x0, f.x) * step(f.x, 1.0 - x0) * step(f.y, y0) * (1.0 - f.y / y0) * 0.8);
		rough = style == 2 ? 0.88 : 0.8;
	}
	// glass with a room behind it
	if (win > 0.5 && frame < 0.5) {
		float e;
		vec2 wf = ground_floor ? f : (style == 0 ? vec2(f.x, (f.y - 0.16) / 0.84) : vec2((f.x - 0.25) / 0.5, (f.y - 0.28) / 0.56));
		vec3 inside = room(clamp(wf, 0.0, 1.0), vt, rs, lit, e);
		float blind = step(0.6, rs) * step(wf.y, 0.15 + 0.7 * fract(rs * 7.0)) * (1.0 - step(0.5, lit)) * (ground_floor ? 0.0 : 1.0);
		inside = mix(inside, vec3(0.75, 0.72, 0.66) * 0.5, blind * 0.0);
		vec3 glass_t = style == 0 ? tint * 0.2 : vec3(0.08, 0.09, 0.1);
		// reflective glass: the room shows only when looked at square-on (or lit at night)
		float facing = clamp(-dot(viewW, n), 0.0, 1.0);
		float see = style == 0 ? mix(0.08, 0.35, facing) : 0.35;
		alb = mix(glass_t, inside, see + 0.4 * lit);
		em = max(em, inside * lit * 1.4 + inside * 0.25 * (1.0 - night) * float(ground_floor));
		rough = style == 0 ? 0.03 : 0.06; metal = style == 0 ? 0.85 : 0.2; spec = 0.75;
		// far away a window becomes its average: no shimmer
		alb = mix(alb, mix(tint * 0.3, vec3(0.6, 0.5, 0.35), lit * 0.5), clamp(px * 0.6 - 0.2, 0.0, 0.8));
	} else if (frame > 0.5) {
		alb = style == 0 ? frame_color : mix(vec3(0.85, 0.84, 0.8), frame_color, step(0.5, fract(seed * 5.0))); rough = 0.5; metal = 0.3;
	}
	if (wet > 0.0) { alb *= 1.0 - 0.3 * wet; rough = mix(rough, 0.1, wet * 0.7); }
	ALBEDO = alb;
	ROUGHNESS = rough;
	METALLIC = metal;
	SPECULAR = spec;
	EMISSION = em;
	if (style == 0 && !ground_floor) {
		vec3 nw = normalize(n + along * jt.x + vec3(0.0, 1.0, 0.0) * jt.y);
		NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	}
	if (!(win > 0.5) && style != 0) NORMAL_MAP = texture(wall_normal, uv * wall_tex_scale).rgb;
}
