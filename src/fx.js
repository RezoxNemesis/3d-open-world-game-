// Particles, explosions, tracers, web lines, rain.
import * as THREE from 'three';
import { U } from './shaders.js';

const MAXP = 6000;
export const fx = { shake: 0, flashes: [] };
let geo, pts, P, life, maxLife, vel, kind, size0, col0, cursor = 0, scene;
export function initFx(sc, opts = {}) {
  initWebMark(sc);
  initSkids(sc);
  initTracers(sc);
  scene = sc;
  geo = new THREE.BufferGeometry();
  P = new Float32Array(MAXP * 3); life = new Float32Array(MAXP); maxLife = new Float32Array(MAXP); vel = new Float32Array(MAXP * 3); kind = new Uint8Array(MAXP);
  size0 = new Float32Array(MAXP); col0 = new Float32Array(MAXP * 3);
  const aSize = new Float32Array(MAXP), aCol = new Float32Array(MAXP * 4);
  geo.setAttribute('position', new THREE.BufferAttribute(P, 3)); geo.setAttribute('aSize', new THREE.BufferAttribute(aSize, 1)); geo.setAttribute('aCol', new THREE.BufferAttribute(aCol, 4));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { uScale: { value: 600 } },
    vertexShader: `attribute float aSize; attribute vec4 aCol; varying vec4 vC; uniform float uScale;
      void main(){ vC = aCol; vec4 mv = modelViewMatrix*vec4(position,1.); gl_PointSize = aSize*uScale/max(-mv.z,0.1); gl_Position = projectionMatrix*mv; if (aCol.a <= 0.001) gl_Position = vec4(2.,2.,2.,1.); }`,
    fragmentShader: `varying vec4 vC; void main(){ vec2 d = gl_PointCoord-0.5; float r = length(d); if (r > 0.5) discard; float a = smoothstep(0.5, 0.0, r); gl_FragColor = vec4(vC.rgb, vC.a*a);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
  });
  pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 5; sc.add(pts);
  fx.mat = mat;
  fx.pool = [new THREE.PointLight(0xffa040, 0, 80, 2), new THREE.PointLight(0xffa040, 0, 80, 2)]; fx.pi = 0;
  for (const L of fx.pool) { L.position.set(0, -3000, 0); sc.add(L); }
  // the gun's own light (a third, short-range lamp that is dark except for the instant of a shot)
  if (opts.muzzleLight) { fx.muzzleL = new THREE.PointLight(0xffb060, 0, 9, 2); fx.muzzleL.position.set(0, -3000, 0); sc.add(fx.muzzleL); }
}
// kinds: 0 spark, 1 smoke, 2 fire, 3 splash, 4 dust, 5 steam, 6 blood-ish hit puff (dark red mist), 7 leaf, 8 debris
export function emit(k, x, y, z, vx, vy, vz, l, sz, r, g, b) {
  const i = cursor; cursor = (cursor + 1) % MAXP;
  P[i * 3] = x; P[i * 3 + 1] = y; P[i * 3 + 2] = z; vel[i * 3] = vx; vel[i * 3 + 1] = vy; vel[i * 3 + 2] = vz;
  life[i] = l; maxLife[i] = l; kind[i] = k; size0[i] = sz; col0[i * 3] = r; col0[i * 3 + 1] = g; col0[i * 3 + 2] = b;
}
const rnd = (a) => (Math.random() - 0.5) * a;
export function burst(type, x, y, z, n = 10, scale = 1) {
  for (let k = 0; k < n; k++) {
    switch (type) {
      case 'spark': emit(0, x, y, z, rnd(8) * scale, Math.random() * 5 * scale, rnd(8) * scale, 0.25 + Math.random() * 0.3, 0.12, 4, 2.6, 1.2); break;
      case 'hit': emit(6, x, y, z, rnd(2), Math.random() * 1.5, rnd(2), 0.25, 0.14, 0.45, 0.06, 0.05); break;
      case 'dust': emit(4, x + rnd(0.6), y, z + rnd(0.6), rnd(2) * scale, Math.random() * 1.2, rnd(2) * scale, 0.8 + Math.random() * 0.6, 0.6 * scale, 0.62, 0.56, 0.46); break;
      case 'splash': emit(3, x + rnd(1) * scale, y, z + rnd(1) * scale, rnd(3) * scale, 2 + Math.random() * 4 * scale, rnd(3) * scale, 0.7, 0.35 * scale, 0.85, 0.92, 1.0); break;
      case 'smoke': emit(1, x + rnd(1) * scale, y, z + rnd(1) * scale, rnd(1), 1.5 + Math.random() * 2, rnd(1), 2.5 + Math.random() * 2, 2.2 * scale, 0.25, 0.25, 0.25); break;
      case 'fire': emit(2, x + rnd(1.5) * scale, y, z + rnd(1.5) * scale, rnd(2), 2 + Math.random() * 3, rnd(2), 0.6 + Math.random() * 0.5, 1.6 * scale, 3.5, 1.4, 0.3); break;
      case 'steam': emit(5, x + rnd(0.1), y, z + rnd(0.1), rnd(0.2), 0.4 + Math.random() * 0.3, rnd(0.2), 1.6, 0.18, 0.9, 0.9, 0.9); break;
      case 'leaf': emit(7, x + rnd(4), y, z + rnd(4), rnd(1), -0.5, rnd(1), 3, 0.2, 0.3, 0.5, 0.1); break;
      case 'debris': emit(8, x, y, z, rnd(16) * scale, 4 + Math.random() * 10 * scale, rnd(16) * scale, 1.5 + Math.random(), 0.35, 0.15, 0.13, 0.12); break;
      case 'muzzle': emit(0, x, y, z, 0, 0, 0, 0.05, 0.6, 6, 4, 1.5); break;
      case 'venom': emit(2, x + rnd(2), y, z + rnd(2), rnd(3), Math.random() * 2, rnd(3), 1.0, 2.2, 0.4, 2.2, 0.3); break;
    }
  }
}
export function explosion(x, y, z, big = 1) {
  burst('fire', x, y + 1, z, 40 * big, 1.6 * big); burst('smoke', x, y + 2, z, 30 * big, 2 * big); burst('debris', x, y + 1, z, 25 * big, big); burst('spark', x, y + 1, z, 30, 2);
  const L = fx.pool[fx.pi++ % fx.pool.length]; L.intensity = 4000 * big; L.distance = 80 * big; L.position.set(x, y + 3, z); fx.flashes.push({ L, t: 0.6 });
  fx.shake = Math.max(fx.shake, 0.8 * big);
}
// tracers
// ---- tyre marks: a ring buffer of dark quads laid on the road behind sliding wheels ----
const SK = { n: 700, cur: 0, mesh: null, pos: null };
function initSkids(sc) {
  SK.pos = new Float32Array(SK.n * 18);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(SK.pos, 3).setUsage(THREE.DynamicDrawUsage));
  SK.mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0x050505, transparent: true, opacity: 0.42, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  SK.mesh.frustumCulled = false; SK.mesh.renderOrder = 1; sc.add(SK.mesh);
}
// one strip segment from a to b (world points on the ground), w wide
export function skidMark(ax, ay, az, bx, by, bz, w = 0.2) {
  if (!SK.mesh) return;
  let dx = bx - ax, dz = bz - az; const l = Math.hypot(dx, dz); if (l < 0.02 || l > 3) return; dx /= l; dz /= l;
  const nx = dz * w / 2, nz = -dx * w / 2, o = SK.cur * 18, p = SK.pos, y0 = ay + 0.025, y1 = by + 0.025;
  p.set([ax - nx, y0, az - nz, ax + nx, y0, az + nz, bx + nx, y1, bz + nz, ax - nx, y0, az - nz, bx + nx, y1, bz + nz, bx - nx, y1, bz - nz], o);
  SK.cur = (SK.cur + 1) % SK.n; SK.mesh.geometry.attributes.position.needsUpdate = true;
}
// ---- bullets you can see: a pool of bright streaks that fly from the muzzle to where the shot lands ----
// (the old tracer was a one-pixel line that lived 60 ms: at night, in rain, nobody could tell the gun had fired)
const TR = { n: 32, list: [], cur: 0, speed: 380 };
function initTracers(sc) {
  const g = new THREE.CylinderGeometry(1, 1, 1, 5, 1, true).translate(0, 0.5, 0).rotateX(Math.PI / 2);   // unit streak along +Z
  const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(7.5, 5.0, 2.0), transparent: true, opacity: 0.95, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
  for (let i = 0; i < TR.n; i++) { const m = new THREE.Mesh(g, mat); m.visible = false; m.frustumCulled = false; m.renderOrder = 7; sc.add(m); TR.list.push({ m, a: new THREE.Vector3(), d: new THREE.Vector3(), len: 0, t: 0, on: false }); }
}
export function tracer(a, b) {
  if (!TR.list.length) return;
  const T = TR.list[TR.cur]; TR.cur = (TR.cur + 1) % TR.n;
  T.a.copy(a); T.d.copy(b).sub(a); T.len = T.d.length(); if (T.len < 0.05) return; T.d.multiplyScalar(1 / T.len); T.t = 0; T.on = true;
}
function updTracers(dt, cam) {
  for (const T of TR.list) {
    if (!T.on) continue;
    const head = Math.min(T.len, 1.5 + TR.speed * T.t), tail = Math.max(0, head - Math.min(16, 3 + T.len * 0.12)); T.t += dt;
    if (head >= T.len && T.t > T.len / TR.speed + 0.05) { T.on = false; T.m.visible = false; continue; }
    const m = T.m; m.visible = true; m.position.copy(T.a).addScaledVector(T.d, tail); m.lookAt(T.a.x + T.d.x * (head + 1), T.a.y + T.d.y * (head + 1), T.a.z + T.d.z * (head + 1));
    // thick enough to cover a pixel and a half wherever it is on screen
    const r = Math.max(0.011, (cam ? cam.distanceTo(m.position) : 10) * 0.0011); m.scale.set(r, r, Math.max(0.3, head - tail));
  }
}
// the flash at the muzzle: a hot core, a tongue of flame along the barrel, sparks, a wisp of smoke, and a light on what is near
export function muzzleFlash(p, d, big = 1) {
  emit(0, p.x + d.x * 0.08, p.y + d.y * 0.08, p.z + d.z * 0.08, 0, 0, 0, 0.055, 0.5 * big, 9, 6, 2.2);
  emit(0, p.x + d.x * 0.3, p.y + d.y * 0.3, p.z + d.z * 0.3, d.x * 6, d.y * 6, d.z * 6, 0.045, 0.34 * big, 8, 4.4, 1.3);
  emit(0, p.x + d.x * 0.55, p.y + d.y * 0.55, p.z + d.z * 0.55, d.x * 9, d.y * 9, d.z * 9, 0.035, 0.2 * big, 7, 3.2, 0.9);
  for (let i = 0; i < 3; i++) emit(0, p.x, p.y, p.z, d.x * (14 + Math.random() * 16) + rnd(5), d.y * 20 + rnd(5), d.z * (14 + Math.random() * 16) + rnd(5), 0.09 + Math.random() * 0.08, 0.035, 6, 3.4, 1.2);
  emit(1, p.x + d.x * 0.25, p.y + d.y * 0.25, p.z + d.z * 0.25, d.x * 1.6 + rnd(0.3), 0.5, d.z * 1.6 + rnd(0.3), 0.5, 0.16, 0.5, 0.5, 0.5);
  if (fx.muzzleL) { const L = fx.muzzleL; L.position.set(p.x + d.x * 0.4, p.y + 0.12, p.z + d.z * 0.4); L.intensity = 9 * big; fx.muzzleT = 0.06; }
}
// a spent case thrown to the shooter's right
export function shellCase(p, right) { emit(8, p.x, p.y, p.z, right.x * (2.2 + Math.random()) + rnd(0.6), 1.6 + Math.random() * 1.2, right.z * (2.2 + Math.random()) + rnd(0.6), 0.7, 0.035, 1.5, 1.1, 0.35); }
// what a bullet does to what it hits: kind = 'stone' (walls, road), 'metal' (cars), 'flesh', 'water', 'earth'
export function impact(p, n, kind = 'stone') {
  const x = p.x, y = p.y, z = p.z, nx = n ? n.x : 0, ny = n ? n.y : 1, nz = n ? n.z : 0;
  if (kind === 'metal') { for (let i = 0; i < 9; i++) emit(0, x, y, z, nx * 7 + rnd(9), ny * 7 + Math.random() * 4, nz * 7 + rnd(9), 0.12 + Math.random() * 0.25, 0.05, 7, 4.5, 1.6); emit(0, x, y, z, 0, 0, 0, 0.05, 0.3, 8, 6, 3); }
  else if (kind === 'flesh') { for (let i = 0; i < 5; i++) emit(6, x, y, z, nx * 1.5 + rnd(2.2), Math.random() * 1.6, nz * 1.5 + rnd(2.2), 0.28, 0.13, 0.45, 0.06, 0.05); }
  else if (kind === 'water') { for (let i = 0; i < 6; i++) emit(3, x + rnd(0.2), y, z + rnd(0.2), rnd(1.4), 2.5 + Math.random() * 3, rnd(1.4), 0.5, 0.16, 0.85, 0.92, 1.0); }
  else {
    const c = kind === 'earth' ? [0.45, 0.36, 0.26] : [0.62, 0.6, 0.57];
    for (let i = 0; i < 4; i++) emit(4, x + nx * 0.05, y + ny * 0.05, z + nz * 0.05, nx * 2.2 + rnd(1.6), ny * 2.2 + 0.6 + Math.random(), nz * 2.2 + rnd(1.6), 0.55 + Math.random() * 0.4, 0.22, c[0], c[1], c[2]);
    for (let i = 0; i < 4; i++) emit(8, x, y, z, nx * 4 + rnd(5), ny * 4 + 1 + Math.random() * 3, nz * 4 + rnd(5), 0.5 + Math.random() * 0.4, 0.04, c[0] * 0.6, c[1] * 0.6, c[2] * 0.6);
    if (kind === 'stone') for (let i = 0; i < 3; i++) emit(0, x, y, z, nx * 5 + rnd(7), ny * 5 + Math.random() * 3, nz * 5 + rnd(7), 0.1 + Math.random() * 0.15, 0.04, 6, 4, 1.6);
  }
}
// where the web would attach: a small ring on the wall the player is aiming at (shown only when a web can be fired)
let webMark;
export function initWebMark(sc) { webMark = new THREE.Mesh(new THREE.RingGeometry(0.28, 0.4, 20), new THREE.MeshBasicMaterial({ color: 0x7fe3ff, transparent: true, opacity: 0.85, depthTest: false, side: THREE.DoubleSide })); webMark.renderOrder = 20; webMark.visible = false; webMark.frustumCulled = false; sc.add(webMark); }
export function setWebMark(p, cam) { if (!webMark) return; if (!p) { webMark.visible = false; return; } webMark.visible = true; webMark.position.copy(p); webMark.quaternion.copy(cam.quaternion); const s = Math.max(1, cam.position.distanceTo(p) / 22); webMark.scale.setScalar(s); }
// web line (single reusable)
let webLine;
export function setWeb(a, b) {
  if (!webLine) {
    webLine = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1, 5, 1, true).translate(0, 0.5, 0).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xf5f5f5 }));
    scene.add(webLine);
  }
  if (!a) { webLine.visible = false; return; }
  webLine.visible = true; webLine.position.copy(a); webLine.lookAt(b); webLine.scale.set(1, 1, a.distanceTo(b));
}
export function updateFx(dt, camPos) {
  const aSize = geo.attributes.aSize.array, aCol = geo.attributes.aCol.array;
  for (let i = 0; i < MAXP; i++) {
    if (life[i] <= 0) { aCol[i * 4 + 3] = 0; continue; }
    life[i] -= dt; const t = 1 - life[i] / maxLife[i], k = kind[i];
    let g = -9.8, drag = 0.5;
    if (k === 1 || k === 5) { g = 0.6; drag = 1.2; } else if (k === 2) { g = 2.5; drag = 1.5; } else if (k === 4) { g = 0.2; drag = 2; } else if (k === 6) { g = -1; drag = 3; } else if (k === 7) { g = -0.6; drag = 1; }
    vel[i * 3 + 1] += g * dt; const df = Math.exp(-drag * dt);
    vel[i * 3] *= df; vel[i * 3 + 1] *= k === 0 || k === 3 || k === 8 ? 1 : df; vel[i * 3 + 2] *= df;
    P[i * 3] += vel[i * 3] * dt; P[i * 3 + 1] += vel[i * 3 + 1] * dt; P[i * 3 + 2] += vel[i * 3 + 2] * dt;
    let sz = size0[i], a = 1 - t;
    if (k === 1) { sz *= 1 + t * 3; a = (1 - t) * 0.55 * Math.min(1, t * 6); } else if (k === 2) { sz *= 1 + t; a = (1 - t); } else if (k === 5) { sz *= 1 + t * 4; a = (1 - t) * 0.4; } else if (k === 4) { sz *= 1 + t * 2; a = (1 - t) * 0.5; } else if (k === 6) { sz *= 1 + t * 2; a = (1 - t) * 0.6; }
    const amb = k === 2 || k === 0 ? 1 : 0.4 + 0.6 * (1 - U.uNight.value * 0.8);
    aSize[i] = sz; aCol[i * 4] = col0[i * 3] * (k === 1 ? amb : 1) * (k === 2 ? 1 - t * 0.6 : 1); aCol[i * 4 + 1] = col0[i * 3 + 1] * (k === 1 ? amb : 1) * (k === 2 ? 1 - t * 0.7 : 1); aCol[i * 4 + 2] = col0[i * 3 + 2] * (k === 1 ? amb : 1); aCol[i * 4 + 3] = a;
  }
  geo.attributes.position.needsUpdate = true; geo.attributes.aSize.needsUpdate = true; geo.attributes.aCol.needsUpdate = true;
  updTracers(dt, camPos);
  if (fx.muzzleL && fx.muzzleL.intensity > 0) { fx.muzzleT -= dt; if (fx.muzzleT <= 0) { fx.muzzleL.intensity = 0; fx.muzzleL.position.set(0, -3000, 0); } else fx.muzzleL.intensity *= Math.exp(-28 * dt); }
  for (let i = fx.flashes.length - 1; i >= 0; i--) { const f = fx.flashes[i]; f.t -= dt; f.L.intensity *= Math.exp(-6 * dt); if (f.t <= 0) { f.L.intensity = 0; f.L.position.set(0, -3000, 0); fx.flashes.splice(i, 1); } }
  fx.shake = Math.max(0, fx.shake - dt * 1.5);
}

// ---------- rain (camera-following streaks) ----------
let rain;
export function initRain(sc, count) {
  const g = new THREE.BufferGeometry(), n = count, p = new Float32Array(n * 6), seed = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { const x = (Math.random() - 0.5) * 60, y = Math.random() * 40, z = (Math.random() - 0.5) * 60; p.set([x, y, z, x, y, z], i * 6); seed[i * 2] = Math.random(); seed[i * 2 + 1] = 1; }
  const top = new Float32Array(n * 2); for (let i = 0; i < n; i++) { top[i * 2] = 0; top[i * 2 + 1] = 1; }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('aTop', new THREE.BufferAttribute(top, 1));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { uTime: U.uTime, uCam: { value: new THREE.Vector3() }, uRain: U.uRain, uWind: { value: new THREE.Vector2(3, 1) } },
    vertexShader: `attribute float aTop; uniform float uTime; uniform vec3 uCam; uniform vec2 uWind; varying float vA;
      void main(){ vec3 p = position; float sp = 22.;
        p.y = mod(p.y - uTime*sp, 40.) - 12.;
        p.xz += uWind * (p.y*0.04);
        p.x = mod(p.x - uCam.x + 30., 60.) - 30. + uCam.x; p.z = mod(p.z - uCam.z + 30., 60.) - 30. + uCam.z; p.y += uCam.y;
        p += aTop*vec3(uWind.x*0.03, 0.9, uWind.y*0.03);
        vA = 0.35; gl_Position = projectionMatrix*viewMatrix*vec4(p,1.); }`,
    fragmentShader: `uniform float uRain; varying float vA; void main(){ gl_FragColor = vec4(0.75,0.8,0.88, vA*uRain); }`,
  });
  rain = new THREE.LineSegments(g, mat); rain.frustumCulled = false; rain.renderOrder = 6; sc.add(rain);
  return rain;
}
export function updateRain(cam) { if (rain) { rain.material.uniforms.uCam.value.copy(cam); rain.visible = U.uRain.value > 0.01; } }
