// Lumen City facade for Unreal (port of game/shaders/facade.gdshader). Custom-node body.
// Inputs: UV (metres: u along the wall, v height), VC (rgb tint, a seed), WP (world position, cm), N (world normal),
// Cam (camera position, cm), WallT (wall texture colour), Style, FloorH, BayW, Night.
// Returns albedo; extra outputs Rough, Metal, Emis, Spec.
struct LCF {
	float h21(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
	float h31(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
	float vnoise(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(h21(i), h21(i + float2(1, 0)), f.x), lerp(h21(i + float2(0, 1)), h21(i + float2(1, 1)), f.x), f.y); }
	float3 room(float2 f, float3 vt, float seed, float lit) {
		float3 o = float3(f, 0.0); float3 d = normalize(vt);
		d = float3(abs(d.x) < 1e-4 ? 1e-4 : d.x, abs(d.y) < 1e-4 ? 1e-4 : d.y, max(d.z, 1e-4));
		float depth = 1.2 + 0.8 * seed;
		float3 tb = (float3(d.x > 0.0 ? 1.0 : 0.0, d.y > 0.0 ? 1.0 : 0.0, depth) - o) / d;
		float t = min(min(tb.x, tb.y), tb.z); float3 p = o + d * t;
		float3 wallc = lerp(float3(0.62, 0.6, 0.56), float3(0.75, 0.7, 0.62), seed);
		float3 c;
		if (t == tb.z) {
			c = wallc * 0.8;
			float shelf = step(0.25, p.x) * step(p.x, 0.75) * step(0.3, p.y) * step(p.y, 0.62) * step(0.5, frac(seed * 7.3));
			c = lerp(c, float3(0.25, 0.18, 0.12) * (0.7 + 0.6 * h21(float2(floor(p.x * 9.0), seed))), shelf);
		} else if (t == tb.y) {
			c = d.y > 0.0 ? float3(0.85, 0.84, 0.8) : lerp(float3(0.32, 0.22, 0.15), float3(0.4, 0.38, 0.36), step(0.5, seed));
		} else c = wallc * 0.65;
		float fall = 1.0 - clamp(p.z / (depth * 1.3), 0.0, 0.75);
		// warm tungsten, soft LED, the odd cool office / TV-blue room; brightness varies per room
		float k = frac(seed * 13.1);
		float3 lamp = k < 0.55 ? float3(1.0, 0.66, 0.36) : (k < 0.82 ? float3(1.0, 0.82, 0.6) : (k < 0.94 ? float3(0.8, 0.9, 1.0) : float3(0.45, 0.6, 1.0)));
		lamp *= 0.35 + 0.65 * frac(seed * 5.7);
		// curtains/blinds cover part of many windows
		float blind = step(0.45, frac(seed * 3.3)) * step(1.0 - frac(seed * 9.1) * 0.7, f.y);
		float3 lr = c * fall * lerp(float3(0.16, 0.16, 0.16), lamp * 1.1, lit);
		return lerp(lr, lamp * lit * float3(0.55, 0.42, 0.3) + c * 0.05, blind);
	}
};
LCF L;
int style = (int)round(Style);
float2 uv = UV;
float seed = Seed;
float3 tint = VC;
float3 n = normalize(N);
// Unreal is Z-up: the wall runs along (n.y, -n.x, 0)
float3 along = normalize(float3(n.y, -n.x, 0.0) + float3(1e-5, 0, 0));
float3 dpx = ddx(WP), dpy = ddy(WP); float2 dux = ddx(uv), duy = ddy(uv);
float3 tg = dpx * duy.y - dpy * dux.y; if (dot(tg, along) < 0.0) along = -along;
float3 viewW = normalize(WP - Cam);
float3 vt = float3(dot(viewW, along), dot(viewW, float3(0, 0, 1)), dot(viewW, -n));
float fh = FloorH, bw = BayW;
float flr = floor(uv.y / fh);
float shopH = (style == 2) ? 3.8 : 4.6;
bool ground_floor = uv.y < shopH && uv.y > -0.5;
float2 cell = float2(floor(uv.x / bw), flr);
float2 f = float2(frac(uv.x / bw), frac(uv.y / fh));
float rs = L.h31(float3(cell, seed * 97.0));
float lit = step(0.72, L.h31(float3(cell * float2(0.5, 1.0), seed * 13.0 + 3.0))) * Night;
float px = length(fwidth(uv / float2(bw, fh)));
float3 alb; float rough = 0.8; float metal = 0.0; float3 em = float3(0, 0, 0); float spec = 0.5;
float3 wall = tint * lerp(float3(1, 1, 1), WallT * 2.0, 0.55);
float win = 0.0, frame = 0.0, sill = 0.0;
if (ground_floor) {
	float sb = 6.0 + 4.0 * L.h21(float2(floor(uv.x / 7.0), seed));
	float fx = frac(uv.x / sb);
	float pier = step(fx, 0.06) + step(0.94, fx);
	float sign_ = step(shopH - 1.0, uv.y);
	float kick = step(uv.y, 0.5);
	win = (1.0 - pier) * (1.0 - sign_) * (1.0 - kick);
	frame = (1.0 - pier) * (step(abs(frac(fx * 3.0) - 0.5), 0.012) + step(abs(uv.y - (shopH - 1.05)), 0.04)) * win;
	float3 signc = lerp(float3(0.08, 0.1, 0.12), float3(0.55, 0.12, 0.1), step(0.5, L.h21(float2(floor(uv.x / sb), seed + 1.0))));
	alb = lerp(wall, signc, sign_ * (1.0 - pier));
	if (sign_ * (1.0 - pier) > 0.5) em = signc * 0.6 * Night * step(0.4, L.h21(float2(floor(uv.x / sb), seed + 4.0)));
	lit = lerp(0.25, 1.0, Night) * step(0.15, L.h21(float2(floor(uv.x / sb), seed + 9.0)));
	f = float2(frac(uv.x / (sb / 3.0)), clamp((uv.y - 0.5) / (shopH - 1.5), 0.0, 1.0));
} else if (style == 0) {
	float mul = step(f.x, 0.035) + step(0.965, f.x);
	float span = step(f.y, 0.16);
	win = (1.0 - mul) * (1.0 - span);
	frame = mul;
	alb = lerp(tint * 0.35, float3(0.12, 0.13, 0.14), mul);
	alb = lerp(alb, tint * 0.22, span);
	rough = 0.35; metal = 0.4;
	tint *= 0.9 + 0.2 * L.h31(float3(cell * float2(1.0, 0.25), seed));
} else {
	float ww = style == 2 ? 0.46 : (style == 1 ? 0.52 : 0.6), wh = style == 3 ? 0.5 : 0.56;
	float x0 = 0.5 - ww * 0.5, y0 = 0.28;
	win = step(x0, f.x) * step(f.x, 1.0 - x0) * step(y0, f.y) * step(f.y, y0 + wh);
	float fw = 0.045;
	frame = win * (1.0 - step(x0 + fw * ww, f.x) * step(f.x, 1.0 - x0 - fw * ww) * step(y0 + fw, f.y) * step(f.y, y0 + wh - fw));
	frame += win * step(abs(f.y - (y0 + wh * 0.55)), 0.012);
	sill = step(x0 - 0.04, f.x) * step(f.x, 1.0 - x0 + 0.04) * step(y0 - 0.045, f.y) * step(f.y, y0);
	float lint = (style == 1) ? step(x0 - 0.03, f.x) * step(f.x, 1.0 - x0 + 0.03) * step(y0 + wh, f.y) * step(f.y, y0 + wh + 0.06) : 0.0;
	alb = wall;
	alb = lerp(alb, tint * 1.15 + 0.08, max(sill, lint));
	if (style == 1) alb = lerp(alb, tint * 1.12, step(abs(f.y - 0.02), 0.025) * step(0.5, frac(flr / 3.0 + 0.17)));
	alb *= 0.82 + 0.18 * L.vnoise(uv * float2(0.6, 0.15) + seed * 10.0);
	alb *= lerp(1.0, 0.85, step(x0, f.x) * step(f.x, 1.0 - x0) * step(f.y, y0) * (1.0 - f.y / y0) * 0.8);
	rough = style == 2 ? 0.88 : 0.8;
}
// Mumbai weathering on the walls (not the glass towers): long monsoon streaks running down from sills and the roof
// line, soft grey-green mould patches, a splash band at street level. Each building its own age (some freshly painted).
if ((style != 0 || ground_floor) && win < 0.5 && frame < 0.5) {
	float age = 0.25 + 0.75 * L.h21(float2(seed * 31.0, 7.0));
	float sx = L.vnoise(float2(uv.x * 2.2, seed * 50.0));
	float run = L.vnoise(float2(uv.x * 2.2 + 13.0, uv.y * 0.12 + seed * 9.0));
	float streak = smoothstep(0.55, 0.85, sx) * (0.4 + 0.6 * run);
	float mould = smoothstep(0.5, 0.8, L.vnoise(uv * float2(0.18, 0.3) + seed * 21.0));
	float base = 1.0 - smoothstep(0.0, 1.4, uv.y);
	float g = saturate(age * (0.5 * streak + 0.45 * mould + 0.55 * base));
	alb = lerp(alb, alb * float3(0.46, 0.48, 0.44), g);
	rough = lerp(rough, 0.95, age * mould);
}
if (win > 0.5 && frame < 0.5) {
	float2 wf = ground_floor ? f : (style == 0 ? float2(f.x, (f.y - 0.16) / 0.84) : float2((f.x - 0.25) / 0.5, (f.y - 0.28) / 0.56));
	float3 inside = L.room(clamp(wf, 0.0, 1.0), vt, rs, lit);
	float3 glass_t = style == 0 ? tint * 0.2 : float3(0.08, 0.09, 0.1);
	float facing = clamp(-dot(viewW, n), 0.0, 1.0);
	float see = style == 0 ? lerp(0.08, 0.35, facing) : 0.35;
	alb = lerp(glass_t, inside, see + 0.4 * lit);
	em = max(em, inside * lit * 0.9 + inside * 0.25 * (1.0 - Night) * (ground_floor ? 1.0 : 0.0));
	rough = style == 0 ? 0.03 : 0.06; metal = style == 0 ? 0.85 : 0.2; spec = 0.75;
	alb = lerp(alb, lerp(tint * 0.3, float3(0.6, 0.5, 0.35), lit * 0.5), clamp(px * 0.6 - 0.2, 0.0, 0.8));
} else if (frame > 0.5) {
	alb = style == 0 ? float3(0.12, 0.13, 0.14) : lerp(float3(0.85, 0.84, 0.8), float3(0.12, 0.13, 0.14), step(0.5, frac(seed * 5.0)));
	rough = 0.5; metal = 0.3;
}
Rough = rough; Metal = metal; Emis = em; Spec = spec;
return alb;
