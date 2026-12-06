// Procedural vehicle models (fictional brands). Each model -> merged geometry with vertex colours and
// attributes aPaint (body paint mask) + aEmit (1 headlight, 2 tail light), plus wheel placement for player cars.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CAR_MODELS } from './carmodels.js';

const lin = (h) => [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255].map((c) => Math.pow(c, 2.2));
function finish(g, col, paint = 0, emit = 0) {
  if (g.index) g = g.toNonIndexed();
  for (const k of Object.keys(g.attributes)) if (!['position', 'normal'].includes(k)) g.deleteAttribute(k);
  const n = g.attributes.position.count, c = lin(col), C = new Float32Array(n * 3), P = new Float32Array(n), E = new Float32Array(n);
  for (let i = 0; i < n; i++) { C[i * 3] = c[0]; C[i * 3 + 1] = c[1]; C[i * 3 + 2] = c[2]; P[i] = paint; E[i] = emit; }
  g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setAttribute('aPaint', new THREE.BufferAttribute(P, 1)); g.setAttribute('aEmit', new THREE.BufferAttribute(E, 1));
  return g;
}
const tr = (g, x, y, z, rx = 0, ry = 0, rz = 0) => { g.rotateX(rx); g.rotateY(ry); g.rotateZ(rz); g.translate(x, y, z); return g; };
function prism(pts, width, bevel = 0.05, curveSegs = 2) {
  const sh = new THREE.Shape(); pts.forEach(([z, y], i) => (i ? sh.lineTo(z, y) : sh.moveTo(z, y)));
  const g = new THREE.ExtrudeGeometry(sh, { depth: width - bevel * 2, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: curveSegs, curveSegments: 4 });
  g.translate(0, 0, -(width - bevel * 2) / 2); g.rotateY(-Math.PI / 2); // shape x -> world z
  return g;
}
function shapeBody(P) {
  const { L, ground: g0, noseY, hoodY, ws, rf, rr, rw, roofY, deckY, tailY, r, zf, zr, nr = 0.25 } = P;
  const pts = [[L / 2 - nr, g0], [L / 2, g0 + 0.18], [L / 2, noseY - 0.06], [L / 2 - nr * 0.6, noseY], [ws + 0.35, hoodY - 0.03], [ws, hoodY], [rw, deckY], [-L / 2 + 0.25, deckY - 0.02], [-L / 2, tailY], [-L / 2, g0 + 0.18], [-L / 2 + 0.22, g0]];
  // bottom with wheel arches, rear -> front
  for (const zc of [zr, zf]) { const ar = r + 0.07, yc = Math.max(g0, r * 0.95); pts.push([zc - ar, g0]); for (let k = 0; k <= 10; k++) { const a = Math.PI - (k / 10) * Math.PI; pts.push([zc + Math.cos(a) * ar, yc + Math.sin(a) * ar]); } pts.push([zc + ar, g0]); }
  return pts;
}
// generic road car: a lofted body (rounded cross-sections along the length) with glass, pillars, lights, grille and
// door seams painted per face, plus mirrors, handles, number plates and exhausts. aEmit: 1 head, 2 tail, 3/4 lightbar, 5 glass, 6 chrome
function carModel(P, low = false) {
  const parts = [];
  const { L, W, ground: g0, noseY, hoodY, ws, rf, rr, rw, roofY, deckY, tailY, r, zf, zr } = P;
  const nr = P.nr ?? 0.25, H2 = W / 2;
  // ---- top profile (front -> rear) and bottom line with wheel arches
  const tp = [[L / 2, noseY - 0.1], [L / 2 - nr * 0.6, noseY], [ws + 0.35, hoodY - 0.03], [ws, hoodY], [rf, roofY], [rr, roofY], [rw, deckY], [-L / 2 + 0.25, deckY - 0.02], [-L / 2, tailY]];
  const topAt = (z) => { for (let i = 0; i < tp.length - 1; i++) { const [z0, y0] = tp[i], [z1, y1] = tp[i + 1]; if (z <= z0 && z >= z1) { const t = (z0 - z) / Math.max(1e-6, z0 - z1), s = (i === 3 || i === 5) ? t : t * t * (3 - 2 * t); return y0 + (y1 - y0) * s; } } return tailY; };
  const beltAt = (z) => Math.min(topAt(z), z > ws ? hoodY : z < rw ? deckY : hoodY + (deckY - hoodY) * (ws - z) / Math.max(0.01, ws - rw));
  const ar = r + 0.07, ayc = Math.max(g0, r * 0.95);
  const botAt = (z) => { let b = g0 + 0.02; for (const zc of [zf, zr]) { const d = z - zc; if (Math.abs(d) < ar) b = Math.max(b, ayc + Math.sqrt(ar * ar - d * d) - 0.02); } return b; };
  const halfW = (z) => { const zz = Math.abs(z) / (L / 2); return H2 * (1 - Math.pow(Math.max(0, zz - 0.62) / 0.38, 2) * (P.round ?? 0.12) * 1.4 - (zz > 0.985 ? 0.05 : 0)); };
  // stations: dense near ends, pillars and door seams for crisp edges
  const seams = [ws - 0.32, (rf + rr) / 2 - 0.12, rw + 0.12];
  const NZ = low ? 14 : 46; let zs = []; for (let k = 0; k <= NZ; k++) zs.push(-L / 2 + (L * k) / NZ);
  for (const z of [ws, ws - 0.07, rw, rw + 0.07, rf, rr, ...(P.bpillar ? [(rf + rr) / 2 - 0.06, (rf + rr) / 2 + 0.03] : []), ...(low ? [] : seams.flatMap((z) => [z - 0.006, z + 0.006])), zf - ar, zf + ar, zr - ar, zr + ar]) if (z > -L / 2 && z < L / 2) zs.push(z);
  zs = [...new Set(zs.map((z) => Math.round(z * 1000) / 1000))].sort((a, b) => a - b);
  // cross-section loop (x, y) for a station: bottom centre -> right side -> roof -> left side
  const section = (z) => {
    const w = halfW(z), top = topAt(z), bot = Math.min(botAt(z), top - 0.12), belt = Math.max(bot + 0.08, Math.min(beltAt(z), top - 0.02)), rb = Math.min(0.1, (belt - bot) * 0.3);
    const cabin = top - belt > 0.06, wt = cabin ? w * (P.tumble ?? 0.8) : w * 0.97, rt = Math.min(0.13, (top - belt) * 0.5 + 0.04);
    const half = [[0, bot], [w * 0.55, bot], [w - rb, bot + 0.005], [w - rb * 0.3, bot + rb * 0.4], [w, bot + rb], [w * 1.012, bot + (belt - bot) * 0.45], [w * 1.018, belt - 0.05], [w * 0.995, belt - 0.005], [w * 0.985, belt + 0.004]];
    // always 4 points here so every station has the same vertex count (cabin or not)
    if (cabin) half.push([w * 0.975, belt + 0.03], [wt + (w - wt) * 0.25, top - rt * 0.9], [wt - rt * 0.35, top - rt * 0.15], [wt - rt, top]);
    else { const h = Math.max(0.004, top - belt); half.push([w * 0.975, belt + h * 0.3], [w * 0.94, belt + h * 0.65], [w * 0.88, top - 0.004], [w * 0.75, top]); }
    half.push([wt * 0.4, top + 0.012], [0, top + 0.016]);
    const loop = half.slice(); for (let i = half.length - 2; i > 0; i--) loop.push([-half[i][0], half[i][1]]);
    return { loop, belt, top, bot, cabin };
  };
  const S = zs.map(section), n = S[0].loop.length;
  const pos = [], idx = [];
  zs.forEach((z, si) => { for (const [x, y] of S[si].loop) pos.push(x, y, z); });
  for (let si = 0; si < zs.length - 1; si++) for (let k = 0; k < n; k++) { const a = si * n + k, b = si * n + (k + 1) % n, c = a + n, d = b + n; idx.push(a, b, c, b, d, c); }
  // end caps
  for (const [si, dir] of [[0, -1], [zs.length - 1, 1]]) { const ci = pos.length / 3; const s = S[si]; pos.push(0, (s.bot + s.top) / 2, zs[si] + dir * 0.004); for (let k = 0; k < n; k++) { const a = si * n + k, b = si * n + (k + 1) % n; if (dir > 0) idx.push(ci, a, b); else idx.push(ci, b, a); } }
  let body = new THREE.BufferGeometry(); body.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); body.setIndex(idx); body.computeVertexNormals(); body = body.toNonIndexed();
  // per-face classification -> colour / paint / emit
  const bp = body.attributes.position, nf = bp.count / 3, C = new Float32Array(bp.count * 3), PA = new Float32Array(bp.count), EM = new Float32Array(bp.count);
  const dark = lin(0x0c0c0c), glass = lin(0x0e1418), head = lin(0xfff6e0), tail = lin(0xd01010), grille = lin(P.grille ?? 0x121212), white = [1, 1, 1];
  for (let f = 0; f < nf; f++) {
    // classify by quad (both triangles of a body panel together), so glass and trim edges run straight instead of in saw teeth
    const f0 = (f & ~1) * 3, nq = Math.min(6, nf * 3 - f0); let cx = 0, cy = 0, cz = 0; for (let k = 0; k < nq; k++) { cx += bp.getX(f0 + k) / nq; cy += bp.getY(f0 + k) / nq; cz += bp.getZ(f0 + k) / nq; }
    const ax = Math.abs(cx), belt = beltAt(cz), top = topAt(cz), w = halfW(cz);
    let col = white, paint = 1, emit = 0;
    // the roof panel (faces that look up, between the windscreen header and the rear header) is body, not glass
    const ax1 = bp.getX(f * 3 + 1) - bp.getX(f * 3), ay1 = bp.getY(f * 3 + 1) - bp.getY(f * 3), az1 = bp.getZ(f * 3 + 1) - bp.getZ(f * 3), ax2 = bp.getX(f * 3 + 2) - bp.getX(f * 3), ay2 = bp.getY(f * 3 + 2) - bp.getY(f * 3), az2 = bp.getZ(f * 3 + 2) - bp.getZ(f * 3);
    const fnx = ay1 * az2 - az1 * ay2, fny = az1 * ax2 - ax1 * az2, fnz = ax1 * ay2 - ay1 * ax2, roofFace = cz < rf + 0.03 && cz > rr - 0.03 && Math.abs(fny) > 0.72 * Math.hypot(fnx, fny, fnz) && cy > belt + 0.1;
    const inCabinZ = cz < ws - 0.02 && cz > rw + 0.02 && top - belt > 0.06;
    const pillar = (cz > ws - 0.075 && cz < ws) || (cz < rw + 0.075 && cz > rw) || (P.bpillar && cz > (rf + rr) / 2 - 0.06 && cz < (rf + rr) / 2 + 0.03);
    if (inCabinZ && cy > belt + 0.02 && cy < top - 0.035 && !pillar && !roofFace) { col = glass; paint = 0; emit = 5; }
    else if (inCabinZ && cy > belt + 0.02 && cy < top - 0.035 && pillar && !P.bodyPillars) { col = dark; paint = 0; }
    if (cz > ws && cy > hoodY - 0.02 && cz < ws + 0.05) { col = glass; paint = 0; emit = 5; } // wiper cowl
    if (seams.some((s) => Math.abs(cz - s) < 0.006) && cy < belt - 0.01 && cy > botAt(cz) + 0.04) { col = dark; paint = 0; }
    // front: headlights + grille, rear: tail lights
    const front = cz > L / 2 - 0.16, rear = cz < -L / 2 + 0.14;
    if (front && ax < W * (P.grilleW ?? 0.2) && cy > g0 + 0.16 && cy < noseY - 0.12) { col = grille; paint = 0; }
    if (front && cy < g0 + 0.15) { col = lin(P.bumper ?? 0x1a1a1a); paint = 0; }
    if (rear && cy < g0 + 0.15) { col = lin(P.bumper ?? 0x1a1a1a); paint = 0; }
    if (cy < botAt(cz) + 0.03 && ax < w * 0.7) { col = dark; paint = 0; } // underbody
    // police livery: blue band with a red pinstripe along the sides, blue bonnet stripe
    if (P.livery && paint === 1) {
      const band = belt - cy;
      if (ax > w * 0.85 && band > 0.12 && band < 0.3) { col = lin(0x0d47a1); paint = 0; }
      if (ax > w * 0.85 && band > 0.3 && band < 0.34) { col = lin(0xc62828); paint = 0; }
      if (cz > ws + 0.1 && ax < 0.12 && cy > noseY) { col = lin(0x0d47a1); paint = 0; }
    }
    for (let k = 0; k < 3; k++) { const i = f * 3 + k; C.set(col, i * 3); PA[i] = paint; EM[i] = emit; }
  }
  body.setAttribute('color', new THREE.BufferAttribute(C, 3)); body.setAttribute('aPaint', new THREE.BufferAttribute(PA, 1)); body.setAttribute('aEmit', new THREE.BufferAttribute(EM, 1));
  parts.push(body);
  if (low) { for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.BoxGeometry(0.36, 0.06, 0.1), sx * W * 0.32, topAt(L / 2 - nr * 0.35) - 0.035, L / 2 - nr * 0.35), 0xfff6e0, 0, 1)); parts.push(finish(tr(new THREE.BoxGeometry(0.4, 0.07, 0.06), sx * W * 0.31, tailY - 0.1, -L / 2 + 0.01), 0xd01010, 0, 2)); } if (P.lightbar) { parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.1, 0.22), -0.28, roofY + 0.08, rf - 0.25), 0xe53935, 0, 3)); parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.1, 0.22), 0.28, roofY + 0.08, rf - 0.25), 0x1e88e5, 0, 4)); } return { parts, wheels: [[P.track, r, zf], [-P.track, r, zf], [P.track, r, zr], [-P.track, r, zr]], r, rimCol: P.rim ?? 0xb0b4b8, low: true }; }
  // ---- lamps: lens pieces set into the nose and tail, tilted to follow the bodywork
  const noseSlope = Math.atan2(hoodY - noseY, (L / 2 - nr * 0.6) - (ws + 0.35));
  for (const sx of [-1, 1]) {
    const hx = sx * W * (P.lampX ?? 0.32), hz = L / 2 - nr * 0.35, hy = topAt(hz) - 0.035;
    const lens = new THREE.BoxGeometry(P.lampW ?? 0.36, 0.055, 0.2); lens.rotateX(-noseSlope * 0.9); lens.rotateY(-sx * 0.18); lens.translate(hx, hy, hz);
    parts.push(finish(lens, 0xfff6e0, 0, 1));
    const drl = new THREE.BoxGeometry((P.lampW ?? 0.36) * 0.9, 0.018, 0.04); drl.rotateY(-sx * 0.18); drl.translate(hx, hy - 0.06, L / 2 - 0.02); parts.push(finish(drl, 0xfffaf0, 0, 1));
    const tz = -L / 2 + 0.01, ty = tailY - 0.1, tl = new THREE.BoxGeometry(P.tailW ?? 0.42, 0.075, 0.06); tl.rotateY(sx * 0.12); tl.translate(sx * W * 0.31, ty, tz); parts.push(finish(tl, 0xd01010, 0, 2));
  }
  if (P.tailBar) { parts.push(finish(tr(new THREE.BoxGeometry(W * 0.62, 0.025, 0.04), 0, tailY - 0.1, -L / 2 + 0.005), 0xd01010, 0, 2)); }
  // ---- details
  const mirZ = ws - 0.1, mirY = beltAt(mirZ) + 0.05, plateC = lin(0xf2f2f2);
  for (const sx of [-1, 1]) {
    parts.push(finish(tr(new THREE.BoxGeometry(0.16, 0.1, 0.12), sx * (halfW(mirZ) + 0.1), mirY, mirZ), 0xffffff, 1));
    parts.push(finish(tr(new THREE.BoxGeometry(0.02, 0.08, 0.1), sx * (halfW(mirZ) + 0.18), mirY, mirZ - 0.01), 0x0e1418, 0, 5));
    for (const hz of [seams[0] - 0.22, seams[1] - 0.22]) if (hz > rw + 0.1) parts.push(finish(tr(new THREE.BoxGeometry(0.02, 0.025, 0.14), sx * (halfW(hz) * 1.012 + 0.01), beltAt(hz) - 0.09, hz), 0xc8c8c8, 0, 6));
  }
  // number plates (white, black characters), exhaust tips
  const plate = (z, y, dir) => { parts.push(finish(tr(new THREE.BoxGeometry(0.52, 0.12, 0.012), 0, y, z), 0xf2f2f2)); for (let k = 0; k < 7; k++) parts.push(finish(tr(new THREE.BoxGeometry(0.035, 0.07, 0.006), -0.18 + k * 0.06, y, z + dir * 0.008), 0x111111)); };
  plate(L / 2 + 0.005, g0 + 0.24, 1); plate(-L / 2 - 0.005, g0 + 0.3, -1);
  for (const sx of (P.quadExhaust ? [-0.2, -0.32, 0.2, 0.32] : [-0.32])) parts.push(finish(tr(new THREE.CylinderGeometry(0.045, 0.05, 0.16, 10, 1, true), sx * (W / 2) / 0.9, g0 + 0.12, -L / 2 - 0.02, Math.PI / 2), 0xd0d0d0, 0, 6));
  if (P.spoiler) { parts.push(finish(tr(new THREE.BoxGeometry(W * 0.86, 0.04, 0.32), 0, deckY + 0.28, -L / 2 + 0.25), 0x111111)); for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.05, 0.28, 0.1), sx * W * 0.33, deckY + 0.13, -L / 2 + 0.3), 0x111111)); }
  if (P.intake) for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.03, 0.16, 0.55), sx * (halfW(-0.6) * 1.01), (botAt(-0.6) + beltAt(-0.6)) / 2, -0.6), 0x0a0a0a));
  if (P.chrome) { parts.push(finish(tr(new THREE.BoxGeometry(W * 0.95, 0.06, 0.06), 0, g0 + 0.27, L / 2 + 0.02), 0xdedede, 0, 6)); parts.push(finish(tr(new THREE.BoxGeometry(W * 0.95, 0.06, 0.06), 0, g0 + 0.27, -L / 2 - 0.02), 0xdedede, 0, 6)); }
  if (P.taxi) { parts.push(finish(tr(new THREE.BoxGeometry(0.46, 0.13, 0.16), 0, roofY + 0.085, (rf + rr) / 2 + 0.1), 0xfff3b0, 0, 1)); parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.03, 0.2), 0, roofY + 0.015, (rf + rr) / 2 + 0.1), 0x1a1a1a)); }
  if (P.lightbar) { parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.1, 0.22), -0.28, roofY + 0.08, rf - 0.25), 0xe53935, 0, 3)); parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.1, 0.22), 0.28, roofY + 0.08, rf - 0.25), 0x1e88e5, 0, 4)); parts.push(finish(tr(new THREE.BoxGeometry(1.2, 0.05, 0.28), 0, roofY + 0.03, rf - 0.25), 0x222222)); }
  if (P.rack) { for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.04, 0.05, (rf - rr) * 0.9), sx * halfW(0) * 0.62, roofY + 0.06, (rf + rr) / 2), 0x222222)); }
  if (P.spare) parts.push(finish(tr(new THREE.CylinderGeometry(r, r, 0.25, 16), 0, deckY - 0.1, -L / 2 - 0.12, Math.PI / 2), 0x111111));
  return { parts, wheels: [[P.track, r, zf], [-P.track, r, zf], [P.track, r, zr], [-P.track, r, zr]], r, rimCol: P.rim ?? 0xb0b4b8, caliper: P.caliper };
}
// wheel: lathed tyre with rounded sidewalls, spoked rim with lip, brake disc (+ caliper on sports cars)
function wheelGeo(r, w, rimCol, segs = 18, caliper = null, low = false) {
  if (low) { const t = tr(new THREE.CylinderGeometry(r, r, w, 8, 1), 0, 0, 0, 0, 0, Math.PI / 2); const h = tr(new THREE.CylinderGeometry(r * 0.6, r * 0.6, w + 0.02, 8, 1), 0, 0, 0, 0, 0, Math.PI / 2); return mergeGeometries([finish(t, 0x141414), finish(h, rimCol, 0, 6)]); }
  if (w < 0.07) {
    // bicycle wheel: a thin tyre on an alloy rim, a hub and wire spokes
    const P2 = [finish(new THREE.TorusGeometry(r - w / 2, w / 2, 8, 28).rotateY(Math.PI / 2), 0x141414), finish(new THREE.TorusGeometry(r - w - 0.006, 0.011, 6, 28).rotateY(Math.PI / 2), rimCol, 0, 6)];
    P2.push(finish(new THREE.CylinderGeometry(0.022, 0.022, 0.09, 8).rotateZ(Math.PI / 2), 0x8a8a8a));
    for (let k = 0; k < 14; k++) { const a = (k / 14) * Math.PI * 2, sx = k % 2 ? 0.03 : -0.03, R2 = r - w - 0.01; P2.push(tube([sx, 0, 0], [0, Math.sin(a) * R2, Math.cos(a) * R2], 0.0035, 0xcfcfcf)); }
    return mergeGeometries(P2);
  }
  const prof = [[r * 0.62, -w / 2], [r * 0.9, -w / 2 - 0.006], [r * 0.98, -w / 2 + 0.02], [r, -w / 2 + 0.05], [r, w / 2 - 0.05], [r * 0.98, w / 2 - 0.02], [r * 0.9, w / 2 + 0.006], [r * 0.62, w / 2]];
  const tire = new THREE.LatheGeometry(prof.map(([x, y]) => new THREE.Vector2(x, y)), segs); tire.rotateZ(Math.PI / 2);
  const parts = [finish(tire, 0x141414)];
  const lip = new THREE.CylinderGeometry(r * 0.64, r * 0.64, w * 0.9, segs, 1, true); lip.rotateZ(Math.PI / 2); parts.push(finish(lip, rimCol, 0, 6));
  for (const sx of [-1, 1]) {
    const face = new THREE.CircleGeometry(r * 0.22, 12); face.rotateY(sx * Math.PI / 2); face.translate(sx * w * 0.36, 0, 0); parts.push(finish(face, rimCol, 0, 6));
    const disc = new THREE.CylinderGeometry(r * 0.5, r * 0.5, 0.02, 16); disc.rotateZ(Math.PI / 2); disc.translate(sx * w * 0.12, 0, 0); parts.push(finish(disc, 0x6a6a6a));
    for (let k = 0; k < 6; k++) { const sp = new THREE.BoxGeometry(0.035, r * 0.46, 0.045); sp.translate(0, r * 0.38, 0); sp.rotateX((k / 6) * Math.PI * 2); sp.translate(sx * w * 0.36, 0, 0); parts.push(finish(sp, rimCol, 0, 6)); }
    if (caliper) { const c = new THREE.BoxGeometry(0.05, r * 0.32, r * 0.22); c.translate(sx * w * 0.2, r * 0.32, -r * 0.18); parts.push(finish(c, caliper)); }
  }
  return mergeGeometries(parts);
}
// ---- special models ----
function autoRickshaw() {
  const parts = [];
  parts.push(finish(prism([[1.25, 0.25], [1.32, 0.8], [1.1, 1.0], [0.8, 1.05], [0.6, 0.95], [-1.1, 0.95], [-1.25, 0.8], [-1.25, 0.3], [-0.95, 0.25], [-0.5, 0.3], [0.9, 0.25]], 1.3, 0.06), 0xffffff, 1));
  parts.push(finish(prism([[0.85, 1.05], [0.75, 1.75], [-1.2, 1.75], [-1.25, 1.0], [0.6, 0.95]], 1.34, 0.08), 0x101010));
  parts.push(finish(tr(new THREE.BoxGeometry(1.2, 0.5, 0.05), 0, 1.35, 0.82, -0.25), 0x1a2128));
  parts.push(finish(tr(new THREE.BoxGeometry(1.1, 0.35, 0.9), 0, 0.95, -0.55), 0x3e2723));
  parts.push(finish(tr(new THREE.BoxGeometry(0.22, 0.12, 0.08), 0, 0.85, 1.32), 0xfff6e0, 0, 1));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.15, 0.08, 0.05), sx * 0.5, 0.6, -1.26), 0xd01010, 0, 2));
  return { parts, wheels: [[0, 0.22, 1.0], [0.6, 0.22, -0.85], [-0.6, 0.22, -0.85]], r: 0.22, rimCol: 0x9e9e9e };
}
function bus(state) {
  const parts = [], L = 10.5, W = 2.5, H = 3.1;
  parts.push(finish(tr(new THREE.BoxGeometry(W, H - 0.45, L), 0, 0.45 + (H - 0.45) / 2, 0), 0xffffff, 1));
  parts.push(finish(tr(new THREE.BoxGeometry(W + 0.02, 0.9, L - 1.2), 0, 2.05, -0.3), 0x1a2128));
  parts.push(finish(tr(new THREE.BoxGeometry(W - 0.1, 1.2, 0.05), 0, 2.0, L / 2 + 0.01), 0x1a2128));
  parts.push(finish(tr(new THREE.BoxGeometry(W + 0.03, 0.18, L), 0, 1.35, 0), state ? 0xf5f5f5 : 0x1565c0));
  for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.BoxGeometry(0.3, 0.2, 0.06), sx * 0.9, 0.85, L / 2 + 0.01), 0xfff6e0, 0, 1)); parts.push(finish(tr(new THREE.BoxGeometry(0.3, 0.2, 0.06), sx * 0.9, 0.85, -L / 2 - 0.01), 0xd01010, 0, 2)); }
  return { parts, wheels: [[1.05, 0.5, 3.4], [-1.05, 0.5, 3.4], [1.05, 0.5, -3.3], [-1.05, 0.5, -3.3]], r: 0.5, rimCol: 0x777777 };
}
function truck() {
  const parts = [], W = 2.4;
  parts.push(finish(tr(new THREE.BoxGeometry(W, 1.7, 2.0), 0, 1.45, 3.0), 0xffffff, 1));
  parts.push(finish(tr(new THREE.BoxGeometry(W - 0.2, 0.7, 0.05), 0, 1.95, 4.01), 0x1a2128));
  parts.push(finish(tr(new THREE.BoxGeometry(W, 0.6, 2.0), 0, 2.55, 3.0), 0xffc107));
  parts.push(finish(tr(new THREE.BoxGeometry(W + 0.1, 2.3, 5.4), 0, 1.95, -0.9), 0xe65100));
  for (let k = 0; k < 5; k++) parts.push(finish(tr(new THREE.BoxGeometry(W + 0.12, 0.25, 5.42), 0, 1.0 + k * 0.45, -0.9), [0x2e7d32, 0xffeb3b, 0xd81b60, 0x1e88e5, 0xffffff][k]));
  parts.push(finish(tr(new THREE.BoxGeometry(W, 0.4, 7.8), 0, 0.6, 0.6), 0x222222));
  for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.BoxGeometry(0.3, 0.2, 0.06), sx * 0.85, 1.0, 4.01), 0xfff6e0, 0, 1)); parts.push(finish(tr(new THREE.BoxGeometry(0.3, 0.2, 0.06), sx * 0.9, 0.9, -3.62), 0xd01010, 0, 2)); }
  return { parts, wheels: [[1.05, 0.5, 3.1], [-1.05, 0.5, 3.1], [1.05, 0.5, -1.9], [-1.05, 0.5, -1.9], [1.05, 0.5, -3.0], [-1.05, 0.5, -3.0]], r: 0.5, rimCol: 0x777777 };
}
function scooter() {
  const parts = [];
  parts.push(finish(prism([[0.75, 0.35], [0.8, 1.0], [0.62, 1.05], [0.45, 0.45], [-0.2, 0.45], [-0.25, 0.7], [-0.75, 0.75], [-0.85, 0.45], [-0.6, 0.3]], 0.42, 0.05), 0xffffff, 1));
  parts.push(finish(tr(new THREE.BoxGeometry(0.7, 0.05, 0.05), 0, 1.08, 0.66), 0x222222));
  parts.push(finish(tr(new THREE.BoxGeometry(0.34, 0.12, 0.6), 0, 0.82, -0.45), 0x1a1a1a));
  parts.push(finish(tr(new THREE.BoxGeometry(0.14, 0.1, 0.06), 0, 0.95, 0.8), 0xfff6e0, 0, 1));
  // rider (simple)
  parts.push(finish(tr(new THREE.CylinderGeometry(0.17, 0.2, 0.62, 8), 0, 1.25, -0.4, 0.25), 0x1e88e5, 1));
  parts.push(finish(tr(new THREE.SphereGeometry(0.15, 10, 8), 0, 1.72, -0.28), 0x212121));
  for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.CylinderGeometry(0.06, 0.06, 0.55, 6), sx * 0.13, 0.95, -0.1, 1.3), 0x263238)); parts.push(finish(tr(new THREE.CylinderGeometry(0.045, 0.045, 0.55, 6), sx * 0.2, 1.3, 0.12, -1.0, 0, sx * 0.3), 0x8d5524)); }
  return { parts, wheels: [[0, 0.24, 0.62], [0, 0.24, -0.62]], r: 0.24, rimCol: 0x999999, narrow: true };
}

// ---- bicycle: a diamond frame of thin tubes, drop saddle, flat bars. rider = the traffic cyclist ----
function tube(a, b, r, col, paint = 0) {
  const d = new THREE.Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]), g = new THREE.CylinderGeometry(r, r, d.length(), 7);
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize())); g.translate((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2);
  return finish(g, col, paint);
}
function cycle() {
  const parts = [], R = 0.34, bb = [0, 0.3, -0.08], seat = [0, 0.86, -0.3], head = [0, 0.9, 0.42], headLo = [0, 0.66, 0.5], fr = [0, R, 0.56], rr = [0, R, -0.52];
  parts.push(tube(bb, seat, 0.02, 0xffffff, 1), tube(seat, head, 0.02, 0xffffff, 1), tube(bb, headLo, 0.024, 0xffffff, 1), tube(head, headLo, 0.022, 0xffffff, 1));
  for (const sx of [-1, 1]) { const o = sx * 0.05; parts.push(tube([o, bb[1], bb[2]], [o, rr[1], rr[2]], 0.012, 0xffffff, 1), tube([o * 0.5, seat[1] - 0.04, seat[2]], [o, rr[1], rr[2]], 0.011, 0xffffff, 1), tube([o * 0.6, headLo[1], headLo[2]], [o, fr[1], fr[2]], 0.013, 0x2a2a2a)); }
  parts.push(tube(seat, [0, 0.98, -0.33], 0.014, 0xbdbdbd), finish(tr(new THREE.BoxGeometry(0.15, 0.04, 0.27), 0, 1.0, -0.34), 0x151515));
  parts.push(tube(head, [0, 1.02, 0.4], 0.014, 0xbdbdbd), tube([-0.27, 1.03, 0.38], [0.27, 1.03, 0.38], 0.013, 0x1a1a1a));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.CylinderGeometry(0.018, 0.018, 0.11, 6), sx * 0.24, 1.03, 0.38, 0, 0, Math.PI / 2), 0x111111));
  // chainring, cranks, pedals
  parts.push(finish(tr(new THREE.CylinderGeometry(0.09, 0.09, 0.008, 14), 0.05, 0.3, -0.08, 0, 0, Math.PI / 2), 0x9e9e9e));
  parts.push(tube([-0.09, 0.3, -0.08], [-0.09, 0.14, -0.02], 0.009, 0x9e9e9e), tube([0.09, 0.3, -0.08], [0.09, 0.46, -0.14], 0.009, 0x9e9e9e));
  parts.push(finish(tr(new THREE.BoxGeometry(0.09, 0.02, 0.06), -0.14, 0.14, -0.02), 0x111111), finish(tr(new THREE.BoxGeometry(0.09, 0.02, 0.06), 0.14, 0.46, -0.14), 0x111111));
  parts.push(finish(tr(new THREE.BoxGeometry(0.03, 0.03, 0.02), 0, 0.82, -0.47), 0xb71c1c, 0, 2));
  const rider = [];
  rider.push(finish(tr(new THREE.CylinderGeometry(0.15, 0.17, 0.56, 8), 0, 1.3, -0.14, 0.62), 0x1e88e5, 1), finish(tr(new THREE.SphereGeometry(0.125, 10, 8), 0, 1.66, 0.12), 0xc68642), finish(tr(new THREE.SphereGeometry(0.14, 10, 6, 0, 6.3, 0, 1.6), 0, 1.69, 0.11), 0xfdd835));
  for (const sx of [-1, 1]) { rider.push(tube([sx * 0.09, 1.02, -0.3], [sx * 0.13, 0.62, -0.02], 0.06, 0x263238), tube([sx * 0.13, 0.62, -0.02], [sx * 0.14, sx < 0 ? 0.17 : 0.49, sx < 0 ? -0.02 : -0.14], 0.045, 0xc68642), tube([sx * 0.17, 1.5, -0.02], [sx * 0.24, 1.06, 0.36], 0.04, 0xc68642)); }
  return { parts, rider, wheels: [fr, rr], r: R, rimCol: 0xcfcfcf, narrow: true, tyreW: 0.045 };
}

// ---- motorbikes: classic thumper, street bike, superbike, police patrol bike ----
// parts = the bike itself (player-ridden); rider = a traffic rider merged only into the traffic geometry
function bikeRider(sport, helmetCol, shirtCol) {
  const R = [], lean = sport ? 0.75 : 0.28, hy = sport ? 1.32 : 1.5, hz = sport ? 0.05 : -0.12;
  R.push(finish(tr(new THREE.CylinderGeometry(0.15, 0.17, 0.62, 10), 0, hy - 0.42, hz - 0.28, lean), shirtCol, 1));
  R.push(finish(tr(new THREE.SphereGeometry(0.155, 12, 10), 0, hy, hz), helmetCol));
  R.push(finish(tr(new THREE.SphereGeometry(0.16, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.55).scale(1, 0.6, 1), 0, hy - 0.02, hz + 0.05, -0.6), 0x1a2128, 0, 5));
  for (const sx of [-1, 1]) {
    R.push(finish(tr(new THREE.CylinderGeometry(0.05, 0.045, 0.5, 6), sx * 0.2, hy - 0.42, hz + 0.08, sport ? -1.15 : -0.95, 0, sx * 0.25), shirtCol, 1));
    R.push(finish(tr(new THREE.CylinderGeometry(0.07, 0.06, 0.48, 6), sx * 0.15, 0.78, -0.12, sport ? 1.0 : 1.35, 0, 0), 0x263238));
    R.push(finish(tr(new THREE.CylinderGeometry(0.055, 0.05, 0.45, 6), sx * 0.17, 0.5, 0.1, sport ? 0.35 : 0.1, 0, 0), 0x263238));
    R.push(finish(tr(new THREE.BoxGeometry(0.1, 0.08, 0.24), sx * 0.17, 0.3, 0.16), 0x111111));
  }
  return R;
}
function bikeModel(type) {
  const P = [], sport = type === 'vayurr', police = type === 'policebike', classic = type === 'thunder', r = sport ? 0.31 : 0.33, zf = sport ? 0.72 : 0.7, zr = sport ? -0.68 : -0.72;
  const chrome = 0xd8dde3, black = 0x15171a;
  // forks + headstock + bars + mirrors + headlight
  for (const sx of [-1, 1]) P.push(finish(tr(new THREE.CylinderGeometry(0.028, 0.028, 0.86, 8), sx * 0.08, r + 0.4, zf - 0.13, -0.42), sport ? 0xd4a017 : chrome, 0, 6));
  P.push(finish(tr(new THREE.CylinderGeometry(0.014, 0.014, sport ? 0.58 : 0.74, 6), 0, sport ? 0.98 : 1.12, zf - 0.33, 0, 0, Math.PI / 2), black));
  for (const sx of [-1, 1]) { P.push(finish(tr(new THREE.CylinderGeometry(0.02, 0.02, 0.11, 8), sx * (sport ? 0.29 : 0.37), sport ? 0.98 : 1.12, zf - 0.33, 0, 0, Math.PI / 2), 0x222222)); if (!sport) { P.push(finish(tr(new THREE.CylinderGeometry(0.006, 0.006, 0.2, 4), sx * 0.27, 1.22, zf - 0.33, 0, 0, -sx * 0.35), black)); P.push(finish(tr(new THREE.CylinderGeometry(0.045, 0.045, 0.012, 12), sx * 0.31, 1.31, zf - 0.33, Math.PI / 2), black)); } }
  if (sport) {
    // fairing + windscreen + belly pan + raised tail: the superbike silhouette
    P.push(finish(prism([[1.0, 0.64], [1.05, 0.84], [0.9, 1.04], [0.66, 1.12], [0.5, 0.98], [0.62, 0.66]], 0.34, 0.06), 0xffffff, 1));
    P.push(finish(tr(new THREE.SphereGeometry(0.2, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2).scale(0.9, 0.5, 1.2), 0, 1.13, 0.68, -0.85), 0x1a2128, 0, 5));
    for (const sx of [-1, 1]) P.push(finish(tr(new THREE.BoxGeometry(0.07, 0.035, 0.03), sx * 0.08, 0.93, 1.03), 0xfff6e0, 0, 1));
    P.push(finish(prism([[0.5, 0.32], [0.46, 0.6], [-0.1, 0.58], [-0.14, 0.34]], 0.26, 0.04), 0x222222));
    for (const sx of [-1, 1]) P.push(finish(prism([[0.62, 0.66], [0.5, 0.92], [0.05, 0.86], [0.0, 0.62], [0.3, 0.46]], 0.03, 0.01), 0xffffff, 1).translate(sx * 0.15, 0, 0));
    P.push(finish(prism([[0.4, 0.9], [0.44, 1.0], [0.12, 1.06], [-0.15, 0.95], [-0.1, 0.84]], 0.3, 0.06), 0xffffff, 1));
    P.push(finish(prism([[-0.15, 0.86], [-0.3, 0.94], [-0.85, 1.12], [-0.88, 1.05], [-0.55, 0.86]], 0.22, 0.04), 0xffffff, 1));
    P.push(finish(tr(new THREE.BoxGeometry(0.12, 0.04, 0.03), 0, 1.08, -0.9), 0xff2a1a, 0, 2));
    P.push(finish(prism([[0.05, 0.95], [-0.45, 1.0], [-0.5, 0.93], [0.0, 0.88]], 0.22, 0.03), black));
    P.push(finish(tr(new THREE.CylinderGeometry(0.055, 0.045, 0.45, 10), 0.14, 0.55, -0.62, -1.1), 0x3a3a3a, 0, 6));
  } else {
    // round headlamp, teardrop tank, sprung seat, side panels, upright engine with fins, long exhaust
    P.push(finish(tr(new THREE.CylinderGeometry(0.11, 0.1, 0.12, 16), 0, 1.0, zf - 0.12, Math.PI / 2), chrome, 0, 6));
    P.push(finish(tr(new THREE.CircleGeometry(0.09, 16), 0, 1.0, zf - 0.055), 0xfff6e0, 0, 1));
    P.push(finish(tr(new THREE.SphereGeometry(0.2, 16, 10).scale(0.85, 0.62, 1.55), 0, 0.98, 0.12), 0xffffff, 1));
    if (classic) P.push(finish(tr(new THREE.TorusGeometry(0.09, 0.012, 6, 16), 0.17, 0.99, 0.12, 0, Math.PI / 2), chrome, 0, 6));
    P.push(finish(prism([[0.0, 0.82], [-0.05, 0.92], [-0.62, 0.9], [-0.66, 0.8]], 0.3, 0.05), classic ? 0x3b2a1e : black));
    for (const sx of [-1, 1]) P.push(finish(tr(new THREE.BoxGeometry(0.03, 0.18, 0.24), sx * 0.13, 0.7, -0.18), 0xffffff, 1));
    P.push(finish(tr(new THREE.BoxGeometry(0.22, 0.26, 0.3), 0, 0.44, 0.08), 0x8a8f96, 0, 6));
    for (let k = 0; k < 6; k++) P.push(finish(tr(new THREE.BoxGeometry(0.26 - k * 0.01, 0.018, 0.2), 0, 0.6 + k * 0.035, 0.12, -0.25), 0x9aa0a6, 0, 6));
    P.push(finish(tr(new THREE.CylinderGeometry(0.035, 0.035, 0.95, 10), 0.13, 0.3, -0.35, Math.PI / 2 + 0.06), chrome, 0, 6));
    P.push(finish(tr(new THREE.CylinderGeometry(0.05, 0.035, 0.3, 10), 0.13, 0.33, -0.92, Math.PI / 2 + 0.06), chrome, 0, 6));
    P.push(finish(tr(new THREE.CylinderGeometry(r + 0.03, r + 0.03, 0.14, 16, 1, true, -0.4, 2.4), 0, r, zf, 0, 0, Math.PI / 2), 0xffffff, 1));
    P.push(finish(tr(new THREE.CylinderGeometry(r + 0.04, r + 0.04, 0.15, 16, 1, true, -1.6, 2.6), 0, r, zr, 0, 0, Math.PI / 2), 0xffffff, 1));
    P.push(finish(tr(new THREE.BoxGeometry(0.1, 0.05, 0.03), 0, 0.78, -0.95), 0xff2a1a, 0, 2));
    P.push(finish(tr(new THREE.BoxGeometry(0.17, 0.11, 0.01), 0, 0.68, -0.97), 0xf5f5f5));
  }
  // frame, swingarm, rear shocks, chain, pegs
  P.push(finish(tr(new THREE.CylinderGeometry(0.025, 0.025, 0.8, 6), 0, 0.62, 0.2, 1.0), black));
  for (const sx of [-1, 1]) { P.push(finish(tr(new THREE.CylinderGeometry(0.022, 0.022, 0.6, 6), sx * 0.1, 0.36, -0.42, Math.PI / 2 - 0.1), black)); P.push(finish(tr(new THREE.CylinderGeometry(0.022, 0.03, 0.36, 8), sx * 0.11, 0.55, -0.55, 0.3), sport ? 0xd4a017 : chrome, 0, 6)); P.push(finish(tr(new THREE.CylinderGeometry(0.012, 0.012, 0.16, 6), sx * 0.2, 0.36, -0.05, 0, 0, Math.PI / 2), 0x666666)); }
  if (police) {
    P.push(finish(tr(new THREE.BoxGeometry(0.34, 0.05, 0.06), 0, 1.33, -0.82), 0xff1a1a, 0, 3));
    P.push(finish(tr(new THREE.BoxGeometry(0.34, 0.05, 0.06), 0, 1.33, -0.75), 0x1a5aff, 0, 4));
    P.push(finish(tr(new THREE.CylinderGeometry(0.012, 0.012, 0.45, 5), 0, 1.1, -0.79), black));
    for (const sx of [-1, 1]) P.push(finish(tr(new THREE.BoxGeometry(0.2, 0.34, 0.42), sx * 0.22, 0.62, -0.62), 0xffffff, 1));
    for (const sx of [-1, 1]) P.push(finish(tr(new THREE.BoxGeometry(0.205, 0.07, 0.425), sx * 0.22, 0.66, -0.62), 0x1a3d8f));
  }
  return { parts: P, rider: bikeRider(sport, sport ? 0xd32f2f : police ? 0xffffff : 0x222222, police ? 0xb39a6b : [0x1e88e5, 0x6d4c41, 0x2e7d32, 0x37474f][type.length % 4]), wheels: [[0, r, zf], [0, r, zr]], r, rimCol: sport ? 0x222222 : 0x888888, narrow: true, bike: true };
}
// ---- spec table ----
export const CARS = {
  rakshas: { name: 'Vayu Rakshas', cls: 'Hypercar', top: 105, acc: 15, grip: 1.25, nitro: true, mass: 1.5, sound: 'super', paints: [0xff6a00, 0x9bff00, 0xffd400, 0xffffff],
    P: { L: 4.7, W: 2.05, ground: 0.12, noseY: 0.5, hoodY: 0.76, ws: 0.95, rf: 0.1, rr: -0.6, rw: -1.5, roofY: 1.17, deckY: 0.93, tailY: 0.93, r: 0.36, zf: 1.45, zr: -1.5, track: 0.86, nr: 0.35, spoiler: true, intake: true, round: 0.18, tumble: 0.7, caliper: 0xd32f2f, quadExhaust: true, rim: 0x2a2a2a, grilleW: 0.28, lampW: 0.42, tailBar: true } },
  agni: { name: 'Agni GT', cls: 'Supercar', top: 95, acc: 13, grip: 1.2, nitro: true, mass: 1.5, sound: 'super', paints: [0xd01020, 0xfafafa, 0x111111, 0xffd600],
    P: { L: 4.6, W: 1.98, ground: 0.13, noseY: 0.56, hoodY: 0.82, ws: 0.6, rf: -0.12, rr: -0.8, rw: -1.6, roofY: 1.23, deckY: 0.96, tailY: 0.98, r: 0.35, zf: 1.4, zr: -1.4, track: 0.84, nr: 0.4, round: 0.2, tumble: 0.72, caliper: 0xffc107, quadExhaust: true, grilleW: 0.26, lampW: 0.4 } },
  shera: { name: 'Shera S9', cls: 'Sports', top: 88, acc: 12, grip: 1.15, nitro: true, mass: 1.4, sound: 'super', paints: [0x0b4fb3, 0x9e9e9e, 0x1b5e20, 0xfafafa, 0xe8b800],
    P: { seat: [-0.37, 0.36, -0.42], L: 4.72, W: 1.88, ground: 0.15, noseY: 0.64, hoodY: 0.93, ws: 0.92, rf: 0.15, rr: -0.6, rw: -1.72, roofY: 1.385, deckY: 0.99, tailY: 0.93, r: 0.345, zf: 1.42, zr: -1.43, track: 0.775, nr: 0.3, round: 0.22, tumble: 0.76, caliper: 0xd32f2f, quadExhaust: true } },
  gajraj: { name: 'Gajraj G6', cls: 'Luxury 4x4', top: 72, acc: 9.5, grip: 1.1, nitro: false, mass: 2.4, sound: 'car', paints: [0x0b0b0b, 0xf2f2f2, 0x4b5320, 0x8e9196, 0x5b0f12],
    P: { seat: [-0.4, 0.8, -0.3], L: 4.66, W: 1.98, ground: 0.46, noseY: 1.17, hoodY: 1.26, ws: 0.62, rf: 0.3, rr: -0.56, rw: -2.2, roofY: 1.97, deckY: 1.9, tailY: 1.88, r: 0.43, zf: 1.45, zr: -1.44, track: 0.81, nr: 0.05, bpillar: true, spare: true, rack: true, round: 0.03 } },
  bison: { name: 'Bison 69', cls: 'Classic Muscle', top: 78, acc: 11, grip: 0.95, nitro: false, mass: 1.7, sound: 'super', paints: [0x7a0a0a, 0x111111, 0xf2efe6, 0x0d47a1, 0x2e4d2a],
    P: { seat: [-0.37, 0.34, -0.3], L: 4.62, W: 1.8, ground: 0.19, noseY: 0.8, hoodY: 0.88, ws: 0.62, rf: 0.05, rr: -0.55, rw: -1.6, roofY: 1.295, deckY: 0.98, tailY: 0.9, r: 0.335, zf: 1.45, zr: -1.29, track: 0.76, nr: 0.12, chrome: true, round: 0.05 } },
  amba: { name: 'Royal Amba', cls: 'Classic', top: 42, acc: 5, grip: 0.85, nitro: false, mass: 1.6, sound: 'car', paints: [0xf5f5f5, 0x212121, 0x8d6e63, 0x1b5e20, 0xb71c1c],
    P: { L: 4.35, W: 1.66, ground: 0.22, noseY: 0.92, hoodY: 1.0, ws: 0.65, rf: 0.25, rr: -0.95, rw: -1.25, roofY: 1.58, deckY: 0.98, tailY: 0.92, r: 0.34, zf: 1.35, zr: -1.3, track: 0.7, nr: 0.3, chrome: true, bpillar: true, round: 0.3, grille: 0xdedede } },
  regent: { name: 'Sterling Regent', cls: 'Premium', top: 80, acc: 9, grip: 1.05, nitro: false, mass: 1.9, sound: 'car', paints: [0x0d0d0d, 0xb0bec5, 0xeceff1, 0x1a237e],
    P: { L: 5.15, W: 1.95, ground: 0.17, noseY: 0.78, hoodY: 0.98, ws: 0.9, rf: 0.3, rr: -1.15, rw: -1.75, roofY: 1.47, deckY: 1.03, tailY: 1.0, r: 0.36, zf: 1.65, zr: -1.55, track: 0.83, nr: 0.3, chrome: true, bpillar: true, round: 0.18, grille: 0xcfd8dc } },
  kaveri: { name: 'Kaveri SUV', cls: 'SUV', top: 58, acc: 7, grip: 1.0, nitro: false, mass: 2.1, sound: 'car', paints: [0xffffff, 0x424242, 0xb71c1c, 0x0d47a1],
    P: { L: 4.6, W: 1.9, ground: 0.3, noseY: 1.08, hoodY: 1.2, ws: 1.15, rf: 0.6, rr: -2.1, rw: -2.2, roofY: 1.82, deckY: 1.25, tailY: 1.22, r: 0.4, zf: 1.4, zr: -1.4, track: 0.82, nr: 0.15, bpillar: true, rack: true, round: 0.1 } },
  jeep: { name: 'Kesari 4x4', cls: 'Off-road', top: 50, acc: 8, grip: 1.15, nitro: false, mass: 1.8, sound: 'car', paints: [0x556b2f, 0xd84315, 0x000000, 0xf9a825],
    P: { L: 3.95, W: 1.82, ground: 0.38, noseY: 1.15, hoodY: 1.2, ws: 0.75, rf: 0.6, rr: -1.6, rw: -1.75, roofY: 1.9, deckY: 1.22, tailY: 1.2, r: 0.42, zf: 1.25, zr: -1.2, track: 0.8, nr: 0.05, spare: true, rack: true, round: 0.04 } },
  police: { name: 'Lumen City Police SUV', cls: 'Police', top: 62, acc: 8, grip: 1.05, nitro: false, mass: 2.0, sound: 'car', paints: [0xfafafa],
    P: { L: 4.6, W: 1.9, ground: 0.3, noseY: 1.08, hoodY: 1.2, ws: 1.15, rf: 0.6, rr: -2.1, rw: -2.2, roofY: 1.82, deckY: 1.25, tailY: 1.22, r: 0.4, zf: 1.4, zr: -1.4, track: 0.82, nr: 0.15, bpillar: true, lightbar: true, round: 0.1, livery: 'police' } },
  chhota: { name: 'Chhota Hatch', cls: 'Hatchback', top: 45, acc: 6, grip: 0.95, nitro: false, mass: 1.0, sound: 'car', paints: [0xffffff, 0xd32f2f, 0x9e9e9e, 0x1976d2, 0xfbc02d, 0x6d4c41, 0x2e7d32],
    P: { L: 3.65, W: 1.62, ground: 0.17, noseY: 0.82, hoodY: 0.98, ws: 0.95, rf: 0.45, rr: -1.4, rw: -1.75, roofY: 1.52, deckY: 1.05, tailY: 1.05, r: 0.3, zf: 1.15, zr: -1.15, track: 0.7, nr: 0.25, bpillar: true, round: 0.2 } },
  sedan: { name: 'Sahara Sedan', cls: 'Sedan', top: 52, acc: 7, grip: 1.0, nitro: false, mass: 1.2, sound: 'car', paints: [0xffffff, 0xc0c0c0, 0x8b0000, 0x0d47a1, 0x424242, 0x795548],
    P: { L: 4.3, W: 1.72, ground: 0.16, noseY: 0.78, hoodY: 0.96, ws: 0.85, rf: 0.25, rr: -0.95, rw: -1.45, roofY: 1.46, deckY: 1.0, tailY: 0.98, r: 0.31, zf: 1.35, zr: -1.3, track: 0.74, nr: 0.3, bpillar: true, round: 0.18 } },
};
const SPECIAL = {
  auto: { name: 'Auto-rickshaw', cls: 'Auto', top: 18, acc: 3, grip: 0.9, mass: 0.6, sound: 'auto', paints: [0x2e7d32, 0xfdd835], build: autoRickshaw },
  bus: { name: 'State Bus', cls: 'Bus', top: 24, acc: 2.5, grip: 0.8, mass: 6, sound: 'car', paints: [0xc62828, 0x1565c0, 0xef6c00], build: () => bus(0) },
  truck: { name: 'Goods Truck', cls: 'Truck', top: 26, acc: 2.5, grip: 0.8, mass: 7, sound: 'car', paints: [0xffffff], build: truck },
  taxi: { name: 'Lumen Yellow Cab', cls: 'Taxi', top: 54, acc: 7.5, grip: 1.0, nitro: false, mass: 1.25, sound: 'car', paints: [0xf7b500],
    P: { L: 4.3, W: 1.72, ground: 0.16, noseY: 0.78, hoodY: 0.96, ws: 0.85, rf: 0.25, rr: -0.95, rw: -1.45, roofY: 1.46, deckY: 1.0, tailY: 0.98, r: 0.31, zf: 1.35, zr: -1.3, track: 0.74, nr: 0.3, bpillar: true, round: 0.18, taxi: true } },
  cycle: { name: 'City Bicycle', cls: 'Bicycle', top: 11, acc: 3.2, grip: 1.0, mass: 0.12, quiet: true, bike: true, paints: [0xd32f2f, 0x1565c0, 0x111111, 0x2e7d32, 0xf5f5f5], build: cycle },
  scooter: { name: 'Chetak Scooter', cls: 'Scooter', top: 24, acc: 5, grip: 0.9, mass: 0.3, sound: 'auto', paints: [0x1e88e5, 0xfafafa, 0xd32f2f, 0x43a047, 0x212121], build: scooter },
  thunder: { name: 'Amba Thunder 350', cls: 'Classic bike', top: 36, acc: 7, grip: 1.05, mass: 0.4, sound: 'bike', bike: true, paints: [0x111111, 0x6d1b1b, 0x1b3d2f, 0x0d2a4a, 0xbfa76a], build: () => bikeModel('thunder') },
  shera220: { name: 'Shera 220', cls: 'Street bike', top: 40, acc: 8.5, grip: 1.05, mass: 0.35, sound: 'bike', bike: true, paints: [0x111111, 0xc62828, 0x1565c0, 0xf5f5f5, 0xff6f00], build: () => bikeModel('shera220') },
  vayurr: { name: 'Vayu RR 1000', cls: 'Superbike', top: 82, acc: 15, grip: 1.15, mass: 0.45, sound: 'bike', bike: true, nitro: true, paints: [0x00c853, 0xd50000, 0x111111, 0x1565c0, 0xfafafa], build: () => bikeModel('vayurr') },
  policebike: { name: 'Police Interceptor Bike', cls: 'Police bike', top: 46, acc: 9.5, grip: 1.1, mass: 0.4, sound: 'bike', bike: true, paints: [0xffffff], build: () => bikeModel('policebike') },
};
Object.assign(CARS, SPECIAL);
const cache = new Map();
export function vehicleGeometry(key) {
  if (cache.has(key)) return cache.get(key);
  const bm = CAR_MODELS[key];
  if (bm) { const res = { body: bm.body, wheel: bm.wheel, wheels: bm.wheels, r: bm.r, len: bm.len, wid: bm.wid, all: bm.all, low: bm.low, mirrorLeft: true }; cache.set(key, res); return res; }
  const spec = CARS[key], m = spec.build ? spec.build() : carModel(spec.P);
  const wg = wheelGeo(m.r, m.tyreW || (m.narrow ? 0.12 : 0.26), m.rimCol, 14, m.caliper);
  const statics = [...m.parts, ...(m.rider || [])];
  for (const [x, r, z] of m.wheels) { const w = wg.clone(); w.translate(x, r, z); statics.push(w); }
  let lowAll = null;
  if (spec.P) { const ml = carModel(spec.P, true), wl = wheelGeo(ml.r, 0.26, ml.rimCol, 8, null, true), st = [...ml.parts]; for (const [x, r, z] of ml.wheels) { const w = wl.clone(); w.translate(x, r, z); st.push(w); } lowAll = mergeGeometries(st); }
  const res = { low: lowAll, all: mergeGeometries(statics), body: mergeGeometries(m.parts), wheel: wheelGeo(m.r, m.tyreW || (m.narrow ? 0.12 : 0.26), m.rimCol, 22, m.caliper), wheels: m.wheels, r: m.r, len: spec.P ? spec.P.L : key === 'bus' ? 10.5 : key === 'truck' ? 7.8 : key === 'scooter' ? 1.8 : spec.bike ? 2.1 : 2.6, wid: spec.P ? spec.P.W : key === 'scooter' ? 0.7 : spec.bike ? 0.75 : key === 'auto' ? 1.4 : 2.5 };
  cache.set(key, res); return res;
}

// ---- aircraft & boat ----
// smooth fuselage rings from a few key stations [z, half width, bottom y, top y]: Catmull-Rom between them, superellipse sections
function fusRings(KEY, NK = 20) {
  const cr = (p0, p1, p2, p3, t) => 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t);
  const ST = [];
  for (let i = 0; i < KEY.length - 1; i++) for (let j = 0; j < (i === KEY.length - 2 ? 5 : 4); j++) { const t = j / 4, K = (n) => KEY[Math.max(0, Math.min(KEY.length - 1, n))]; ST.push([0, 1, 2, 3].map((c) => (c === 0 ? KEY[i][0] + (KEY[i + 1][0] - KEY[i][0]) * t : Math.max(0.05, cr(K(i - 1)[c], K(i)[c], K(i + 1)[c], K(i + 2)[c], t))))); }
  const ring = (st) => { const [z, w, y0, y1] = st, m = (y0 + y1) / 2, h = (y1 - y0) / 2, pts = []; for (let k = 0; k <= NK; k++) { const a = -Math.PI / 2 + (k / NK) * Math.PI * 2, c = Math.cos(a), sn = Math.sin(a); pts.push([w * Math.sign(c) * Math.abs(c) ** 0.75, m + h * Math.sign(sn) * Math.abs(sn) ** 0.8, z]); } return pts; };
  return ST.map(ring);
}
export function heliGeometry() {
  // a light twin helicopter: one smooth lofted fuselage (cabin into tail boom), glass nose, engine cowl, fin and skids
  const parts = [];
  const KEY = [[3.35, 0.12, 1.3, 1.5], [3.0, 0.62, 0.95, 1.95], [2.3, 1.0, 0.68, 2.4], [1.3, 1.16, 0.56, 2.66], [0.2, 1.18, 0.55, 2.74], [-0.9, 1.08, 0.66, 2.7], [-1.8, 0.78, 1.0, 2.58], [-2.5, 0.42, 1.55, 2.44], [-3.2, 0.24, 1.9, 2.36], [-4.6, 0.17, 2.0, 2.32], [-6.0, 0.12, 2.06, 2.28]];
  const R = fusRings(KEY, 20), NK = 20, gz = R.findIndex((r) => r[0][2] < 0.75), arc = (rows, k0, k1) => rows.map((r) => r.slice(k0, k1 + 1));
  // belly in dark blue, upper body in the paint colour, the whole nose above the belt in glass
  parts.push(finish(loft(arc(R, 0, 4)), 0x16263f), finish(loft(arc(R, 16, NK)), 0x16263f));
  parts.push(finish(loft(arc(R.slice(gz), 4, 16)), 0xffffff, 1), finish(loft(arc(R.slice(0, gz + 1), 6, 14)), 0x10181f, 0, 5), finish(loft(arc(R.slice(0, gz + 1), 4, 6)), 0xffffff, 1), finish(loft(arc(R.slice(0, gz + 1), 14, 16)), 0xffffff, 1));
  // windscreen centre post, door frames, side windows behind the doors
  parts.push(tube([0, R[0][10][1], 3.33], [0, 2.66, 1.3], 0.03, 0xffffff, 1));
  for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.BoxGeometry(0.03, 0.62, 0.9), sx * 1.13, 2.02, -0.25), 0x10181f, 0, 5)); parts.push(finish(tr(new THREE.BoxGeometry(0.035, 1.5, 0.05), sx * 1.15, 1.6, 0.74), 0xffffff, 1)); parts.push(finish(tr(new THREE.BoxGeometry(0.04, 0.05, 2.6), sx * 1.17, 1.32, 0.3), 0xff6f00)); }
  // engine cowl and exhausts, rotor mast and hub
  parts.push(finish(tr(new THREE.SphereGeometry(1, 16, 10).scale(0.72, 0.42, 1.7), 0, 2.72, -0.75), 0xffffff, 1));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.CylinderGeometry(0.11, 0.13, 0.5, 10).rotateX(Math.PI / 2), sx * 0.42, 2.78, -2.1), 0x2a2a2a));
  parts.push(finish(tr(new THREE.CylinderGeometry(0.09, 0.13, 0.55, 10), 0, 3.15, 0.3), 0x3a3a3a), finish(tr(new THREE.CylinderGeometry(0.2, 0.2, 0.12, 12), 0, 3.4, 0.3), 0x555555));
  // tail: swept fin, horizontal stabiliser with end plates, tail-rotor gearbox, skid
  const fin = new THREE.BufferGeometry(); fin.setAttribute('position', new THREE.Float32BufferAttribute([0, 2.2, -5.2, 0, 3.5, -6.3, 0, 3.5, -5.9, 0, 2.2, -5.2, 0, 2.2, -6.15, 0, 3.5, -6.3, 0, 2.2, -5.2, 0, 3.5, -5.9, 0, 3.5, -6.3, 0, 2.2, -5.2, 0, 3.5, -6.3, 0, 2.2, -6.15, 0, 2.05, -5.3, 0, 1.35, -6.0, 0, 2.05, -6.1, 0, 2.05, -5.3, 0, 2.05, -6.1, 0, 1.35, -6.0], 3)); fin.computeVertexNormals();
  parts.push(finish(fin, 0xff6f00));
  parts.push(finish(tr(new THREE.BoxGeometry(2.3, 0.06, 0.5), 0, 2.2, -4.7), 0xffffff, 1));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.05, 0.6, 0.55), sx * 1.15, 2.25, -4.72), 0xff6f00));
  parts.push(finish(tr(new THREE.CylinderGeometry(0.1, 0.1, 0.3, 8).rotateZ(Math.PI / 2), 0.1, 2.85, -5.8), 0x3a3a3a));
  // skids: two long tubes turned up at the front, on two bowed cross tubes
  for (const sx of [-1, 1]) { parts.push(tube([sx * 1.22, 0.1, -1.9], [sx * 1.22, 0.1, 2.2], 0.06, 0x8a8f96), tube([sx * 1.22, 0.1, 2.2], [sx * 1.22, 0.34, 2.75], 0.06, 0x8a8f96)); for (const z of [-0.9, 1.5]) parts.push(tube([sx * 1.22, 0.1, z], [sx * 0.7, 0.62, z], 0.05, 0x2b2b2b), tube([sx * 0.7, 0.62, z], [0, 0.7, z], 0.05, 0x2b2b2b)); }
  // lights: landing lamp under the nose, red/green on the stabiliser tips, white tail, red beacon
  parts.push(finish(tr(new THREE.SphereGeometry(0.1, 8, 6), 0, 0.98, 2.95), 0xfff6e0, 0, 1), finish(tr(new THREE.SphereGeometry(0.05, 6, 5), 0, 3.55, -6.1), 0xff2a2a, 0, 2));
  const rotor = mergeGeometries([0, 1, 2, 3].map((k) => finish(tr(new THREE.BoxGeometry(0.32, 0.05, 11), 0, 0, 0, 0, (k * Math.PI) / 2), 0x222222)));
  const tail = mergeGeometries([0, 1].map((k) => finish(tr(new THREE.BoxGeometry(0.06, 1.8, 0.18), 0, 0, 0, (k * Math.PI) / 2), 0x222222)));
  return { body: mergeGeometries(parts), rotor, tail, rotorY: 3.4, tailPos: [0.18, 2.85, -5.8] };
}
export function jetGeometry(fighter) {
  const parts = [];
  if (fighter) {
    // one lofted fuselage from the radar nose to the nozzle, a bubble canopy, a chin intake and a dark exhaust
    const FR = fusRings([[8.3, 0.05, 1.8, 1.9], [7.3, 0.27, 1.62, 2.08], [5.7, 0.52, 1.44, 2.28], [4.1, 0.7, 1.3, 2.42], [2.0, 0.86, 1.22, 2.5], [0, 0.96, 1.2, 2.52], [-2.6, 0.95, 1.25, 2.5], [-5.0, 0.8, 1.35, 2.45], [-6.6, 0.62, 1.46, 2.38], [-7.1, 0.56, 1.5, 2.34]]);
    parts.push(finish(loft(FR), 0xffffff, 1));
    parts.push(finish(loft(FR.slice(0, 5).map((r) => r.slice(7, 14))), 0x55606a));   // grey radome cap over the nose top
    parts.push(finish(tr(new THREE.SphereGeometry(1, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2).scale(0.5, 0.62, 1.75), 0, 2.32, 3.75), 0x1c2a36, 0, 5));
    parts.push(finish(tr(new THREE.BoxGeometry(0.05, 0.05, 1.0), 0, 2.95, 3.3, 0.12), 0x30363c));
    parts.push(finish(tr(new THREE.BoxGeometry(1.15, 0.5, 3.4), 0, 1.12, 2.0), 0xffffff, 1), finish(tr(new THREE.BoxGeometry(1.0, 0.38, 0.06), 0, 1.12, 3.72), 0x0a0a0a));
    parts.push(finish(tr(new THREE.CylinderGeometry(0.6, 0.5, 0.9, 16, 1, true).rotateX(Math.PI / 2), 0, 1.92, -7.5), 0x2a2a2a), finish(tr(new THREE.CircleGeometry(0.48, 16).rotateY(Math.PI), 0, 1.92, -7.3), 0xff8a3a, 0, 2));
    const wing = new THREE.BufferGeometry(); wing.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 3.5, 5.6, 0, -2.6, 0, 0, -4.6, 0, 0, 3.5, 0, 0, -4.6, -5.6, 0, -2.6], 3)); wing.computeVertexNormals();
    parts.push(finish(tr(new THREE.BufferGeometry().copy(wing), 0, 1.75, -0.8), 0xffffff, 1)); parts.push(finish(tr(wing.clone().scale(1, -1, 1), 0, 1.73, -0.8), 0xffffff, 1));
    // swept fin and all-moving tailplanes: flat panels drawn on both faces
    const panel = (pts) => { const v = []; for (const [a, b, c] of [[0, 1, 2], [0, 2, 3], [0, 2, 1], [0, 3, 2]]) v.push(...pts[a], ...pts[b], ...pts[c]); const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); g.computeVertexNormals(); return g; };
    parts.push(finish(panel([[0, 2.42, -3.7], [0, 2.42, -6.9], [0, 4.75, -7.35], [0, 4.75, -6.35]]), 0xffffff, 1));
    for (const sx of [-1, 1]) parts.push(finish(panel([[sx * 0.6, 1.85, -5.2], [sx * 0.6, 1.85, -7.0], [sx * 3.0, 1.8, -7.45], [sx * 3.0, 1.8, -6.6]]), 0xffffff, 1));
    for (const [x, z] of [[0, 4.5], [1.6, -1.6], [-1.6, -1.6]]) parts.push(finish(tr(new THREE.CylinderGeometry(0.27, 0.27, 0.16, 12).rotateZ(Math.PI / 2), x, 0.27, z), 0x151515));
    for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.CylinderGeometry(0.12, 0.12, 2.6, 8).rotateX(Math.PI / 2), sx * 3.6, 1.55, -1.2), 0xbdbdbd));
    for (const [x, z] of [[0, 4.5], [1.6, -1.6], [-1.6, -1.6]]) parts.push(finish(tr(new THREE.CylinderGeometry(0.06, 0.06, 1.3, 6), x, 0.9, z), 0x444444));
    parts.push(finish(tr(new THREE.BoxGeometry(5.0, 0.06, 0.5), 0, 1.92, -1.0), 0xff9933)); parts.push(finish(tr(new THREE.BoxGeometry(5.0, 0.065, 0.5), 0, 1.93, -1.5), 0x138808));
  } else {
    const fus = new THREE.CylinderGeometry(1.05, 0.7, 13, 16); fus.rotateX(Math.PI / 2); parts.push(finish(tr(fus, 0, 2.2, 0), 0xffffff, 1));
    parts.push(finish(tr(new THREE.SphereGeometry(1.05, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 1, 2.2).rotateX(Math.PI / 2), 0, 2.2, 6.5), 0xffffff, 1));
    parts.push(finish(tr(new THREE.BoxGeometry(0.9, 0.35, 0.05), 0, 2.75, 7.6, -0.6), 0x1a2128));
    for (let k = 0; k < 7; k++) for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.03, 0.32, 0.38), sx * 1.04, 2.45, 3.5 - k * 1.1), 0x1a2128));
    const wing = new THREE.BoxGeometry(15, 0.16, 2.4); const wp = wing.attributes.position; for (let i = 0; i < wp.count; i++) wp.setZ(i, wp.getZ(i) - Math.abs(wp.getX(i)) * 0.18); wing.computeVertexNormals();
    parts.push(finish(tr(wing, 0, 1.6, 0.4), 0xffffff, 1));
    parts.push(finish(tr(new THREE.BoxGeometry(0.15, 2.8, 2.2), 0, 3.6, -6.0, 0.35), 0x0d47a1));
    parts.push(finish(tr(new THREE.BoxGeometry(5.0, 0.12, 1.4), 0, 4.9, -6.6), 0xffffff, 1));
    for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.CylinderGeometry(0.42, 0.42, 2.4, 12).rotateX(Math.PI / 2), sx * 1.6, 2.7, -4.4), 0xcfd8dc));
    parts.push(finish(tr(new THREE.BoxGeometry(2.12, 0.2, 13), 0, 1.9, 0), 0x0d47a1));
    for (const [x, z] of [[0, 5.2], [1.4, -0.4], [-1.4, -0.4]]) parts.push(finish(tr(new THREE.CylinderGeometry(0.07, 0.07, 1.5, 6), x, 0.9, z), 0x444444));
  }
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.SphereGeometry(0.12, 6, 4), sx * (fighter ? 5.2 : 7.4), 1.7, fighter ? -2.4 : -0.9), sx > 0 ? 0x00ff44 : 0xff2222, 0, 1));
  return mergeGeometries(parts);
}
// The Marlin 28: a deep-V sports boat. The hull is lofted through stations from the transom to a flared bow (chine, keel and
// gunwale each on their own curve), with a teak foredeck, a sunken cockpit (helm with a wheel, two bucket seats, a stern bench),
// a wrap-round windscreen, a stainless bow rail, twin outboards and a swim platform.
function loft(rows, flip = false) {
  // rows: stations, each an array of [x, y, z] points; quads between neighbouring stations
  const pos = [];
  for (let i = 0; i < rows.length - 1; i++) for (let k = 0; k < rows[i].length - 1; k++) {
    const a = rows[i][k], b = rows[i][k + 1], c = rows[i + 1][k + 1], d = rows[i + 1][k];
    if (flip) pos.push(...a, ...c, ...b, ...a, ...d, ...c); else pos.push(...a, ...b, ...c, ...a, ...c, ...d);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals(); return g;
}
export function boatGeometry() {
  const parts = [], N = 22, z0 = -2.9, z1 = 3.5;
  const st = (i) => { const u = i / N, z = z0 + (z1 - z0) * u, bow = Math.max(0, (u - 0.55) / 0.45);
    const b = 1.12 * (1 - bow ** 2.3) * (0.93 + 0.07 * Math.min(1, u * 5)) + 0.02, gy = 0.98 + 0.42 * bow ** 1.8, ky = -0.18 + 0.75 * bow ** 3.2, cy = 0.2 + 0.5 * bow ** 2.4;
    return { z, b, gy, ky, cy }; };
  const S = []; for (let i = 0; i <= N; i++) S.push(st(i));
  // hull skin: gunwale, a rounded topside, the chine, down to the keel, and back up the other side
  parts.push(finish(loft(S.map((s) => [[-s.b, s.gy, s.z], [-s.b * 1.02, (s.gy + s.cy) / 2 + 0.06, s.z], [-s.b * 0.9, s.cy, s.z], [-s.b * 0.45, (s.cy + s.ky) / 2 - 0.03, s.z], [0, s.ky, s.z], [s.b * 0.45, (s.cy + s.ky) / 2 - 0.03, s.z], [s.b * 0.9, s.cy, s.z], [s.b * 1.02, (s.gy + s.cy) / 2 + 0.06, s.z], [s.b, s.gy, s.z]])), 0xffffff, 1));
  // boot stripe along the chine, transom, rub rail
  parts.push(finish(loft(S.map((s) => [[-s.b * 1.025, (s.gy + s.cy) / 2 + 0.02, s.z], [-s.b * 0.915, s.cy - 0.005, s.z]]).concat()), 0x10141a));
  parts.push(finish(loft(S.map((s) => [[s.b * 0.915, s.cy - 0.005, s.z], [s.b * 1.025, (s.gy + s.cy) / 2 + 0.02, s.z]])), 0x10141a));
  { const s = S[0]; parts.push(finish(loft([[[-s.b, s.gy, s.z], [-s.b * 0.9, s.cy, s.z], [0, s.ky, s.z]], [[s.b, s.gy, s.z], [s.b * 0.9, s.cy, s.z], [0, s.ky, s.z]]], true), 0xffffff, 1)); }
  // decks: the foredeck in teak from the windscreen forward, side decks and the aft deck round the cockpit
  const CK = { z0: -2.0, z1: 0.9, hw: 0.82, floor: 0.4 };
  parts.push(finish(loft(S.filter((s) => s.z >= CK.z1 - 0.01).map((s) => [[-s.b, s.gy, s.z], [-s.b * 0.5, s.gy + 0.07, s.z], [0, s.gy + 0.09, s.z], [s.b * 0.5, s.gy + 0.07, s.z], [s.b, s.gy, s.z]]), true), 0x9c6b3f));
  for (const sx of [-1, 1]) parts.push(finish(loft(S.filter((s) => s.z <= CK.z1 + 0.3 && s.z >= CK.z0 - 0.01).map((s) => [[sx * s.b, s.gy, s.z], [sx * CK.hw, s.gy + 0.02, s.z]]), sx < 0), 0xf2f0ea));
  parts.push(finish(loft(S.filter((s) => s.z <= CK.z0 + 0.3).map((s) => [[-s.b, s.gy, s.z], [0, s.gy + 0.02, s.z], [s.b, s.gy, s.z]]), true), 0xf2f0ea));
  // cockpit: floor, coamings, helm console and wheel, seats
  parts.push(finish(tr(new THREE.BoxGeometry(CK.hw * 2, 0.05, CK.z1 - CK.z0), 0, CK.floor, (CK.z0 + CK.z1) / 2), 0x8a6a4a));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.BoxGeometry(0.04, 0.62, CK.z1 - CK.z0), sx * CK.hw, CK.floor + 0.3, (CK.z0 + CK.z1) / 2), 0xe9e6de));
  parts.push(finish(tr(new THREE.BoxGeometry(CK.hw * 2, 0.62, 0.04), 0, CK.floor + 0.3, CK.z0), 0xe9e6de)); parts.push(finish(tr(new THREE.BoxGeometry(CK.hw * 2, 0.62, 0.04), 0, CK.floor + 0.3, CK.z1), 0xe9e6de));
  parts.push(finish(tr(new THREE.BoxGeometry(0.7, 0.5, 0.3), -0.4, CK.floor + 0.42, 0.7, -0.25), 0x1c2026));                       // helm console
  parts.push(finish(tr(new THREE.TorusGeometry(0.17, 0.018, 8, 22), -0.4, CK.floor + 0.62, 0.5, -0.5), 0x111111));
  parts.push(finish(tr(new THREE.BoxGeometry(0.06, 0.16, 0.04), -0.08, CK.floor + 0.72, 0.6, -0.4), 0xc9ccd2));                 // throttle
  for (const sx of [-1, 1]) { parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.12, 0.5), sx * 0.4, CK.floor + 0.36, -0.05), 0xf4ead8)); parts.push(finish(tr(new THREE.BoxGeometry(0.5, 0.6, 0.12), sx * 0.4, CK.floor + 0.66, -0.3, 0.14), 0xf4ead8)); parts.push(finish(tr(new THREE.CylinderGeometry(0.05, 0.07, 0.3, 8), sx * 0.4, CK.floor + 0.16, -0.08), 0xc9ccd2)); }
  parts.push(finish(tr(new THREE.BoxGeometry(CK.hw * 2 - 0.1, 0.14, 0.5), 0, CK.floor + 0.3, CK.z0 + 0.3), 0xf4ead8)); parts.push(finish(tr(new THREE.BoxGeometry(CK.hw * 2 - 0.1, 0.5, 0.12), 0, CK.floor + 0.55, CK.z0 + 0.09, -0.1), 0xf4ead8));
  // wrap-round windscreen: five raked panes in a dark tint with a stainless top rail
  { const gyw = 1.02; for (let k = 0; k < 5; k++) { const a = (k - 2) * 0.42, w = 0.5, x = Math.sin(a) * 0.86, z = CK.z1 + 0.12 + Math.cos(a) * 0.3 - 0.3; const pane = new THREE.BoxGeometry(w, 0.46, 0.02); pane.rotateX(-0.55); pane.rotateY(a); pane.translate(x, gyw + 0.26, z); parts.push(finish(pane, 0x16242e)); const rail = new THREE.BoxGeometry(w + 0.02, 0.025, 0.03); rail.rotateX(-0.55); rail.rotateY(a); rail.translate(x, gyw + 0.26 + 0.2, z - 0.125); parts.push(finish(rail, 0xc9ccd2)); } }
  // bow rail: a stainless tube on stanchions round the foredeck
  { const pts = []; for (let i = N; i >= Math.round(N * 0.6); i--) pts.push(new THREE.Vector3(-S[i].b * 0.93, S[i].gy + 0.34, S[i].z)); for (let i = Math.round(N * 0.6); i <= N; i++) pts.push(new THREE.Vector3(S[i].b * 0.93, S[i].gy + 0.34, S[i].z));
    parts.push(finish(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 0.016, 6, false), 0xd6dadf));
    for (let i = Math.round(N * 0.62); i < N; i += 2) for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.CylinderGeometry(0.012, 0.012, 0.34, 5), sx * S[i].b * 0.93, S[i].gy + 0.17, S[i].z), 0xd6dadf)); }
  // stern: swim platform, twin outboards (cowl, leg, propeller hub), a navigation light on a short mast
  parts.push(finish(tr(new THREE.BoxGeometry(1.9, 0.06, 0.55), 0, 0.42, z0 - 0.25), 0x9c6b3f));
  for (const sx of [-0.42, 0.42]) { parts.push(finish(tr(new THREE.BoxGeometry(0.34, 0.5, 0.52), sx, 1.02, z0 - 0.2, 0.12), 0x15171a)); parts.push(finish(tr(new THREE.BoxGeometry(0.36, 0.06, 0.54), sx, 0.9, z0 - 0.2, 0.12), 0xc62828)); parts.push(finish(tr(new THREE.BoxGeometry(0.12, 0.95, 0.2), sx, 0.3, z0 - 0.25), 0x2a2d31)); parts.push(finish(tr(new THREE.CylinderGeometry(0.07, 0.03, 0.3, 8).rotateX(Math.PI / 2), sx, -0.14, z0 - 0.3), 0x2a2d31)); }
  parts.push(finish(tr(new THREE.CylinderGeometry(0.015, 0.015, 0.7, 5), 0, 1.75, CK.z0 - 0.3), 0xd6dadf)); parts.push(finish(tr(new THREE.SphereGeometry(0.05, 8, 6), 0, 2.12, CK.z0 - 0.3), 0xffffff, 0, 1));
  for (const sx of [-1, 1]) parts.push(finish(tr(new THREE.SphereGeometry(0.04, 6, 4), sx * 0.5, S[N - 3].gy + 0.12, S[N - 3].z), sx > 0 ? 0x00ff44 : 0xff2222, 0, 1));
  return mergeGeometries(parts);
}
