// Characters (heroes, companions, enemies share this), parkour, web-swing, combat, camera rig.
import { walkerVsVehicles } from './collide.js';
import { WeaponRig, seatGun } from './aimrig.js';
import { WEAPON_MODELS } from './carmodels.js';
import { vehicleMaterial } from './vehicles.js';
import * as THREE from 'three';
import * as M from './mapdata.js';
import { Human, Pose, blendPose, overlay, UPPER } from './human.js';
import { clamp, lerp, damp, angDiff, dampAngle } from './util.js';
import { burst, setWeb, fx } from './fx.js';
import { sfx } from './audio.js';

export const ATK = {
  jab: { dur: 0.3, hit: 0.45, dmg: 9, range: 1.75, kb: 2, next: 'cross' }, cross: { dur: 0.34, hit: 0.45, dmg: 13, range: 1.85, kb: 3, next: 'hook' },
  hook: { dur: 0.4, hit: 0.5, dmg: 16, range: 1.75, kb: 4, next: 'elbow' }, elbow: { dur: 0.36, hit: 0.5, dmg: 18, range: 1.6, kb: 4, next: 'upper' },
  upper: { dur: 0.5, hit: 0.5, dmg: 24, range: 1.7, kb: 6, down: true, launch: 4, next: 'knee' },
  // martial arts: a driving knee and a spinning backfist close the punch chain, an axe kick closes the kick chain
  knee: { dur: 0.42, hit: 0.5, dmg: 22, range: 1.6, kb: 5, next: 'backfist' }, backfist: { dur: 0.5, hit: 0.55, dmg: 26, range: 1.9, kb: 7, down: true, next: 'jab' },
  axe: { dur: 0.62, hit: 0.64, dmg: 30, range: 2.2, kb: 4, down: true, next: 'kick' },
  kick: { dur: 0.48, hit: 0.5, dmg: 19, range: 2.15, kb: 6, next: 'round' }, round: { dur: 0.6, hit: 0.55, dmg: 28, range: 2.4, kb: 9, down: true, next: 'sweep' },
  sweep: { dur: 0.5, hit: 0.5, dmg: 16, range: 2.4, kb: 3, down: true, aoe: true, next: 'axe' },
  flykick: { dur: 0.55, hit: 0.4, dmg: 32, range: 2.5, kb: 11, down: true },
  // freeflow specials: finishers (every 6th hit of a combo), counters, ground takedowns
  spinkick: { dur: 0.62, hit: 0.55, dmg: 42, range: 2.6, kb: 14, down: true, launch: 5, fin: true },
  tornado: { dur: 0.8, hit: 0.6, dmg: 48, range: 2.7, kb: 15, down: true, aoe: true, launch: 6, fin: true },
  slam: { dur: 0.72, hit: 0.62, dmg: 46, range: 2.6, kb: 7, down: true, aoe: true, launch: 3, fin: true },
  counter: { dur: 0.5, hit: 0.42, dmg: 34, range: 2.4, kb: 10, down: true, launch: 3 },
  stomp: { dur: 0.46, hit: 0.56, dmg: 40, range: 1.9, kb: 0, ground: true },
};
export const WEAPONS = [
  { id: 'fists', name: 'Fists' },
  { id: 'pistol', name: 'Pistol', dmg: 26, rate: 0.2, mag: 14, spread: 0.016, range: 160, sound: 'pistol', reload: 1.35 },
  { id: 'rifle', name: 'Assault Rifle', dmg: 19, rate: 0.09, mag: 32, spread: 0.022, range: 260, sound: 'rifle', reload: 1.9 },
];
// guns: the Blender models once they are loaded (carmodels.js), simple blocks until then
const EARLY = []; let gunMat = null;
function fillGun(g) {
  const kind = g.userData.kind, W = WEAPON_MODELS[kind]; g.clear();
  if (W) { if (!gunMat) gunMat = vehicleMaterial(false, true); const m = new THREE.Mesh(g.userData.lite ? W.lod : W.geo, gunMat); m.castShadow = true; g.add(m); return true; }
  const m = new THREE.MeshStandardMaterial({ color: 0x1b1b1b, metalness: 0.7, roughness: 0.35 });
  if (kind === 'pistol') { g.add(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.035, 0.185).translate(0, 0.032, 0.04), m)); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.11, 0.045).translate(0, -0.05, -0.012), m)); }
  else { g.add(new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.07, 0.6).translate(0, 0.04, 0.2), m)); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.11, 0.045).translate(0, -0.055, -0.012), m)); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.1, 0.2).translate(0, 0.02, -0.2), m)); }
  return false;
}
function gunMesh(kind, lite) { const g = new THREE.Group(); g.userData.kind = kind; g.userData.lite = !!lite; seatGun(g, kind); if (!fillGun(g)) EARLY.push(g); return g; }
// call once the weapon models have loaded: guns built before that get the real model
export function refreshGuns() { for (const g of EARLY.splice(0)) fillGun(g); }
function chuteMesh() {
  const g = new THREE.Group();
  const geo = new THREE.SphereGeometry(5, 16, 6, 0, Math.PI * 2, 0, 0.9); geo.scale(1.25, 0.5, 0.75);
  const col = []; const p = geo.attributes.position; for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)); const s = Math.floor((a + Math.PI) / (Math.PI / 5)) % 2; col.push(...(s ? [1, 0.45, 0.05] : [0.98, 0.95, 0.9])); }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const c = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.8 })); c.position.y = 6.5; c.castShadow = true; g.add(c);
  const lp = []; for (let k = 0; k < 8; k++) { const a = (k / 8) * Math.PI * 2; lp.push(0, 1.45, 0, Math.cos(a) * 5.5, 6.6, Math.sin(a) * 3.4); }
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3)); g.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: 0xdddddd })));
  return g;
}

export class Character {
  constructor(game, look, opts = {}) {
    this.game = game; this.look = look; this.name = opts.name || 'NPC'; this.team = opts.team || 'civ';
    this.h = new Human(look, opts.detail ?? 1); this.obj = this.h.root; this.obj.userData.character = true; game.scene.add(this.obj);
    this.pos = new THREE.Vector3(opts.x || 0, 0, opts.z || 0); this.pos.y = M.groundAt(this.pos.x, this.pos.z) ;
    this.vel = new THREE.Vector3(); this.yaw = opts.yaw || 0; this.state = 'ground'; this.t = 0; this.clock = 0; this.ph = 0; this.spd = 0;
    this.maxHp = opts.hp || 100; this.hp = this.maxHp; this.armor = 0;
    this.runSpeed = opts.runSpeed || 5.2; this.sprintSpeed = opts.sprintSpeed || 7.6; this.jumpV = opts.jumpV || 7; this.climbSpeed = opts.climbSpeed || 3.4;
    this.powers = opts.powers ?? false; this.weapon = 0; this.ammo = { pistol: 126, rifle: 256 }; this.clip = { pistol: 14, rifle: 32 };
    this.atk = null; this.combo = null; this.comboT = 0; this.stun = 0; this.inv = 0; this.flipT = -1; this.usedFlip = false; this.landT = 0;
    this.vehicle = null; this.mount = null; this.anchor = null; this.ropeL = 0; this.webCd = 0; this.wall = null; this.busy = null;
    this.guns = { pistol: gunMesh('pistol', opts.team !== 'hero' && !opts.hero), rifle: gunMesh('rifle', opts.team !== 'hero' && !opts.hero) };
    this.chute = chuteMesh(); this.chute.visible = false; this.obj.add(this.chute);
    if (opts.launcher) { this.gad = [launcherCuff(), launcherCuff()]; for (const g of this.gad) game.scene.add(g); }
    this.lastStep = 0; this.dmgMul = opts.dmgMul || 1; this.radius = 0.35;
    this.sync();
  }
  get alive() { return this.state !== 'dead'; }
  forward() { return new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw)); }
  sync() {
    this.obj.position.copy(this.pos);
    if (this.state === 'dive') { const pt = this.divePitch || 0; this.obj.rotation.set(-pt * 0.85, this.yaw, 0, 'YXZ'); this.obj.position.y += 0.75 + 0.5 * Math.sin(Math.abs(pt)); } else this.obj.rotation.set(0, this.yaw, 0, 'YXZ');
    const want = this.weapon === 1 ? this.guns.pistol : this.weapon === 2 ? this.guns.rifle : null;
    if (this.h.held !== want) this.h.hold(want);
  }
  setVisible(v) { this.obj.visible = v; }
  // ---------------- collision ----------------
  collide() {
    let wall = null; const r = this.radius;
    for (const ci of M.collidersNear(this.pos.x, this.pos.z)) {
      const c = M.colliders[ci];
      if (this.pos.y > c.y1 - 0.45 || this.pos.y + 1.75 < c.y0) continue;
      const px = clamp(this.pos.x, c.x0, c.x1), pz = clamp(this.pos.z, c.z0, c.z1);
      let dx = this.pos.x - px, dz = this.pos.z - pz, d = Math.hypot(dx, dz);
      if (d >= r) continue;
      if (d < 1e-5) { const l = this.pos.x - c.x0, rr = c.x1 - this.pos.x, b = this.pos.z - c.z0, f = c.z1 - this.pos.z, m = Math.min(l, rr, b, f); dx = m === l ? -1 : m === rr ? 1 : 0; dz = m === b ? -1 : m === f ? 1 : 0; this.pos.x += dx * (m + r); this.pos.z += dz * (m + r); }
      else { dx /= d; dz /= d; this.pos.x += dx * (r - d); this.pos.z += dz * (r - d); }
      const vn = this.vel.x * dx + this.vel.z * dz; if (vn < 0) { this.vel.x -= dx * vn; this.vel.z -= dz * vn; }
      if (!c.tree || this.powers) wall = { nx: dx, nz: dz, c };
    }
    if (this.game.vehicles && !(this.game.interior && this.game.interior.active)) walkerVsVehicles(this.game, this);
    if (this.game.interior && this.game.interior.active) this.game.interior.collide(this);
    this.pos.x = clamp(this.pos.x, -M.HALF + 2, M.HALF - 2); this.pos.z = clamp(this.pos.z, -M.HALF + 2, M.HALF - 2);
    return wall;
  }
  groundY() { return this.game.interior && this.game.interior.active ? this.game.interior.floorY : M.groundAt(this.pos.x, this.pos.z, this.pos.y, 0.7); }
  waterY() { return this.game.interior && this.game.interior.active ? -1e9 : M.waterLevelAt(this.pos.x, this.pos.z); }
  // ---------------- damage ----------------
  damage(n, from, kb = 0, down = false) {
    if (!this.alive || this.inv > 0 || this.state === 'seated') return;
    if (this.blocking && from && this.forward().dot(new THREE.Vector3().subVectors(from.pos, this.pos).normalize()) > 0.2) { n *= 0.2; kb *= 0.3; down = false; sfx('hit', 0.5); }
    if (this.armor > 0) { const a = Math.min(this.armor, n * 0.7); this.armor -= a; n -= a; }
    this.hp -= n; this.lastHit = this.game.time; this.atk = null; this.lunge = 0;
    if (this === this.game.player && this.game.combo && this.game.combo.n > 0) { this.game.combo.n = 0; this.game.hud.combo && this.game.hud.combo(0); }
    if (from) { const d = new THREE.Vector3().subVectors(this.pos, from.pos); d.y = 0; d.normalize(); this.vel.addScaledVector(d, kb); if (this.state === 'ground' && (down || kb > 5)) { this.vel.y = 2.5; } }
    burst('hit', this.pos.x, this.pos.y + 1.3, this.pos.z, 4);
    if (this.hp <= 0) { this.hp = 0; this.die(); return; }
    if (down) { this.state = 'down'; this.t = 0; this.downT = 1.6; } else this.stun = 0.35;
    this.game.onCharacterHurt(this, from);
  }
  die() {
    this.state = 'dead'; this.t = 0; this.atk = null; this.anchor = null; this.chute.visible = false;
    if (this.vehicle) this.game.ejectFrom(this.vehicle, true);
    this.game.onCharacterDied(this);
  }
  revive(x, z) { this.hp = this.maxHp; this.state = 'ground'; this.pos.set(x, M.groundAt(x, z), z); this.vel.set(0, 0, 0); this.stun = 0; this.inv = 2; this.setVisible(true); }
  // ---------------- main update ----------------
  update(dt, c) {
    this.t += dt; this.clock += dt; this.webChain = this.state === 'web' ? 1.5 : Math.max(0, (this.webChain || 0) - dt); this.inv = Math.max(0, this.inv - dt); this.stun = Math.max(0, this.stun - dt); this.webCd = Math.max(0, this.webCd - dt); this.comboT = Math.max(0, this.comboT - dt);
    if (this.state === 'seated') { this.chute.visible = false; this.animate(dt, c); return; }
    const g = this.groundY(), wl = this.waterY();
    if (this.state === 'dead') { this.vel.multiplyScalar(Math.exp(-4 * dt)); this.pos.addScaledVector(this.vel, dt); this.pos.y = Math.max(g, this.pos.y + this.vel.y * dt); this.animate(dt, c); this.sync(); return; }
    if (this.busy) { this.busy.t += dt; if (this.busy.t > this.busy.dur) { const b = this.busy; this.busy = null; b.done && b.done(); } this.vel.set(0, 0, 0); this.animate(dt, c); this.sync(); return; }
    const canAct = this.stun <= 0 && this.state !== 'down';
    if (this.state === 'dive') { this.breath = (this.breath ?? 45) - dt; if (this.breath < 0) { this.breath = 0; this.drownT = (this.drownT || 0) + dt; if (this.drownT > 0.5) { this.drownT = 0; this.damage(6, null); } } }
    else this.breath = Math.min(45, (this.breath ?? 45) + dt * 9);
    // --- desired horizontal velocity ---
    const mv = c.move || new THREE.Vector3(), mag = Math.min(1, mv.length());
    let want = 0;
    if (canAct && mag > 0.05) want = (c.sprint ? this.sprintSpeed : c.walk ? 1.45 : mag > 0.62 ? this.runSpeed : mag < 0.35 ? 0.9 + mag * 2.2 : 2.25 + (mag - 0.35) * 3.4) * (this.atk ? 0.15 : 1) * (c.aim ? 0.55 : 1);
    // Flash Speed power: lightning-fast running with an afterimage trail
    if (this.flash > 0) { this.flash -= dt; want *= 4.2; if (want > 1 && Math.random() < 0.8) burst('spark', this.pos.x, this.pos.y + 0.6 + Math.random() * 1.0, this.pos.z, 2, 0.6); if (this.flash <= 0) this.game.onPowerEnd && this.game.onPowerEnd(this, 'flash'); }
    const dir = mag > 0.05 ? mv.clone().normalize() : this.forward();
    switch (this.state) {
      case 'ground': {
        const k = this.atk ? 3 : 12;
        this.inDir = mag > 0.05 ? dir.clone() : null;
        if (this.lunge > 0) { this.lunge -= dt; const tg = this.atk && this.atk.tgt; if (tg && Math.hypot(tg.pos.x - this.pos.x, tg.pos.z - this.pos.z) < 1.25) { this.lunge = 0; this.vel.multiplyScalar(0.2); } }
        else { this.vel.x = damp(this.vel.x, dir.x * want, k, dt); this.vel.z = damp(this.vel.z, dir.z * want, k, dt); }
        if (c.aim || c.face) this.yaw = dampAngle(this.yaw, c.faceYaw ?? c.camYaw, 16, dt);
        else if (mag > 0.05 && !this.atk) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 11, dt);
        this.pos.x += this.vel.x * dt; this.pos.z += this.vel.z * dt;
        const wall = this.collide(); this.wall = wall;
        const ng = this.groundY();
        if (ng < this.pos.y - 0.75) { this.state = 'air'; this.vel.y = 0; this.usedFlip = false; }
        else this.pos.y = ng;
        if (this.pos.y < wl - 1.25) { this.toSwim(wl); break; }
        if (canAct && c.jump) {
          if (wall && this.tryMantle(wall)) break;
          if (wall && this.powers && this.wallTop(wall) - this.pos.y > 2.0) { this.startClimb(wall); break; }
          this.vel.y = this.jumpV * (c.sprint && this.powers ? 1.45 : 1); this.state = 'air'; this.usedFlip = false; this.airT = 0; sfx('whoosh', 0.4);
          if (mag > 0.3) { this.vel.x += dir.x * 1.5; this.vel.z += dir.z * 1.5; }
        }
        if (canAct && c.sprint && wall && mag > 0.5 && this.powers && this.wallTop(wall) - this.pos.y > 2.0 && dir.x * -wall.nx + dir.z * -wall.nz > 0.6) this.startClimb(wall);
        if (canAct && (c.webPress || c.web && this.webChain > 0) && this.powers && this.webCd <= 0) { this.vel.y = this.jumpV * 1.35; this.state = 'air'; this.usedFlip = false; this.airT = 0; this.webAuto = 0.22; sfx('whoosh', 0.5); break; }
        if (canAct && c.roll && this.landT <= 0) { this.state = 'roll'; this.t = 0; this.inv = 0.5; this.vel.x = dir.x * 9; this.vel.z = dir.z * 9; this.yaw = Math.atan2(dir.x, dir.z); if (this === this.game.player && this.game.counterTarget && this.game.counterTarget(this)) { this.game.slowmo(0.6, 0.3); this.game.hud.pop && this.game.hud.pop('PERFECT DODGE', '#80deea'); this.inv = 0.9; } }
        this.landT = Math.max(0, this.landT - dt);
        const sp = Math.hypot(this.vel.x, this.vel.z);
        if (sp > 1 && this.t - this.lastStep > 2.2 / Math.max(sp, 1)) { this.lastStep = this.t; if (this === this.game.player) sfx('step', clamp(sp / 8, 0.3, 1)); if (sp > 7 && Math.random() < 0.3) burst('dust', this.pos.x, this.pos.y + 0.05, this.pos.z, 1, 0.5); }
        break;
      }
      case 'air': {
        this.airT = (this.airT || 0) + dt;
        const ac = this.powers ? 9 : 4;
        this.vel.x += (dir.x * want - this.vel.x) * Math.min(1, ac * dt * 0.3); this.vel.z += (dir.z * want - this.vel.z) * Math.min(1, ac * dt * 0.3);
        this.vel.y -= 21 * dt;
        if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 5, dt);
        this.pos.addScaledVector(this.vel, dt);
        const wall = this.collide();
        if (this.flipT >= 0) { this.flipT += dt / 0.6; if (this.flipT >= 1) this.flipT = -1; }
        if (canAct && c.jump && !this.usedFlip && this.powers && !wall) { this.usedFlip = true; this.vel.y = Math.max(this.vel.y, 6.5); this.flipT = 0; sfx('whoosh', 0.6); }
        else if (canAct && wall && (c.jump || (c.sprint && mag > 0.5)) && this.powers && this.wallTop(wall) - this.pos.y > 1.2 && this.airT > 0.1) { if (!this.tryMantle(wall)) this.startClimb(wall); break; }
        else if (canAct && wall && c.jump && this.tryMantle(wall)) break;
        if (canAct && c.attack && !this.atk && this.vel.y < 3) this.startAttack('flykick');
        if (this.webAuto > 0) { this.webAuto -= dt; if (this.webAuto <= 0 && this.powers && this.startWeb({ ...c, web: true, webPress: true })) break; }
        if (canAct && (c.web || c.webPress) && this.powers && this.webCd <= 0 && this.startWeb(c)) break;
        const ng = this.groundY();
        if (canAct && c.chute && this.pos.y - ng > 18) { this.state = 'glide'; this.t = 0; sfx('whoosh', 0.8); break; }
        if (this.pos.y < wl - 0.4 && wl > ng + 1.3) { const fast = this.vel.y < -11 && wl > ng + 4.5; this.toSwim(wl); burst('splash', this.pos.x, wl, this.pos.z, fast ? 60 : 20, fast ? 2.5 : 1.2); sfx('splash'); if (fast) { this.state = 'dive'; this.pos.y = wl - 2; this.vel.set(this.vel.x * 0.3, -Math.min(9, 2 + Math.abs(this.vel.y) * 0.25), this.vel.z * 0.3); this.plunge = 1.2; } break; }
        if (this.pos.y <= ng) this.land(ng);
        break;
      }
      case 'climb': this.updClimb(dt, c, dir, mag); break;
      case 'mantle': case 'vault': {
        this.t += 0; this.mt += dt / this.mdur; const k = Math.min(1, this.mt);
        this.pos.lerpVectors(this.mFrom, this.mTo, k); this.pos.y = lerp(this.mFrom.y, this.mTo.y, Math.min(1, k * 1.6)) + Math.sin(k * Math.PI) * 0.3;
        if (k >= 1) { this.state = 'ground'; this.vel.set(0, 0, 0); this.pos.copy(this.mTo); }
        break;
      }
      case 'roll': {
        this.t2 = (this.t2 || 0) + dt; this.vel.multiplyScalar(Math.exp(-1.5 * dt)); this.pos.x += this.vel.x * dt; this.pos.z += this.vel.z * dt; this.collide(); this.pos.y = this.groundY();
        if (this.t2 > 0.62) { this.t2 = 0; this.state = 'ground'; }
        break;
      }
      case 'swim': {
        this.vel.x = damp(this.vel.x, dir.x * (want ? (c.sprint ? 3.8 : 2.4) : 0), 3, dt); this.vel.z = damp(this.vel.z, dir.z * (want ? (c.sprint ? 3.8 : 2.4) : 0), 3, dt);
        if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 4, dt);
        this.pos.x += this.vel.x * dt; this.pos.z += this.vel.z * dt; this.collide();
        const wl2 = this.waterY(), ng = this.groundY();
        this.pos.y = damp(this.pos.y, wl2 - 1.25 + Math.sin(this.t * 2) * 0.05, 6, dt);
        if (ng > wl2 - 1.1 || ng > this.pos.y + 0.2) { this.state = 'ground'; this.pos.y = Math.max(ng, this.pos.y); }
        if (canAct && c.jump && ng > wl2 - 2.0) { this.state = 'air'; this.vel.y = 6; }
        if (canAct && wl2 - ng > 3 && (c.down || (mag > 0.3 && c.aimDir && c.aimDir.y < -0.42 && (c.sprint || c.aimDir.y < -0.55)))) { this.state = 'dive'; this.vel.y = -2.2; this.t = 0; sfx('splash', 0.4); burst('splash', this.pos.x, wl2, this.pos.z, 8, 0.8); }
        if (Math.random() < dt * 3 * Math.min(1, Math.hypot(this.vel.x, this.vel.z))) burst('splash', this.pos.x, wl2, this.pos.z, 1, 0.4);
        break;
      }
      case 'dive': {
        // underwater: swim where the camera looks (forward input), Space rises, DOWN sinks, Shift swims fast
        const wl2 = this.waterY(), ng = this.groundY(), speed = c.sprint ? 4.4 : 2.7;
        const aim = c.aimDir || this.forward(), ah = new THREE.Vector3(aim.x, 0, aim.z); if (ah.lengthSq() > 1e-4) ah.normalize();
        const fwd = mag > 0.05 ? dir.dot(ah) : 0;
        const tv = new THREE.Vector3(dir.x * mag * speed, (mag > 0.05 ? aim.y * Math.max(0, fwd) * mag * speed * 1.1 : 0.18) + (c.up ? speed * 0.8 : 0) + (c.down ? -speed * 0.8 : 0), dir.z * mag * speed);
        if (this.plunge > 0) { this.plunge -= dt; tv.y = Math.min(tv.y, this.vel.y * 0.9); }
        this.vel.x = damp(this.vel.x, tv.x, 2.2, dt); this.vel.y = damp(this.vel.y, tv.y, 2.2, dt); this.vel.z = damp(this.vel.z, tv.z, 2.2, dt);
        if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 3, dt);
        this.pos.addScaledVector(this.vel, dt); this.collide();
        if (this.pos.y < ng + 0.35) { this.pos.y = ng + 0.35; this.vel.y = Math.max(this.vel.y, 0); }
        this.divePitch = damp(this.divePitch || 0, Math.atan2(this.vel.y, Math.max(0.6, Math.hypot(this.vel.x, this.vel.z))), 4, dt);
        if (this.pos.y > wl2 - 1.15 && this.vel.y > -0.2 && !(this.plunge > 0)) { this.state = 'swim'; this.divePitch = 0; this.pos.y = wl2 - 1.25; burst('splash', this.pos.x, wl2, this.pos.z, 10, 0.8); if (this.breath < 12) sfx('whoosh', 0.5); }
        if (wl2 - ng < 1.3) { this.state = 'ground'; this.divePitch = 0; }
        break;
      }
      case 'glide': {
        // wing-suit dive: fast forward, steady descent
        const f = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
        this.yaw -= (c.turn ?? 0) * 1.4 * dt; if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 1.6, dt);
        const pitchIn = c.dive || 0;
        this.vel.x = damp(this.vel.x, f.x * (30 + pitchIn * 12), 1.5, dt); this.vel.z = damp(this.vel.z, f.z * (30 + pitchIn * 12), 1.5, dt); this.vel.y = damp(this.vel.y, -11 - pitchIn * 10, 2, dt);
        this.pos.addScaledVector(this.vel, dt); this.collide();
        const ng = this.groundY();
        if (c.chute && this.t > 0.4) { this.state = 'chute'; this.t = 0; this.chute.visible = true; sfx('whoosh', 1); this.vel.y = -2; }
        if (canAct && (c.web || c.webPress) && this.powers && this.webCd <= 0 && this.startWeb(c)) break;
        if (this.pos.y <= ng + 0.2) this.land(ng);
        if (this.pos.y < wl - 0.3) { this.toSwim(wl); }
        break;
      }
      case 'chute': {
        const f = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
        if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 1.2, dt);
        const brake = c.down ? 1 : 0;
        this.vel.x = damp(this.vel.x, f.x * (9 - brake * 5), 1.5, dt); this.vel.z = damp(this.vel.z, f.z * (9 - brake * 5), 1.5, dt); this.vel.y = damp(this.vel.y, -3.4 - brake * 1.5, 2, dt);
        this.pos.addScaledVector(this.vel, dt); this.collide();
        this.chute.rotation.z = damp(this.chute.rotation.z, -(c.turn || 0) * 0.3, 3, dt);
        const ng = this.groundY();
        if (this.pos.y <= ng + 0.05) { this.chute.visible = false; this.land(ng); }
        if (this.pos.y < wl - 0.3) { this.chute.visible = false; this.toSwim(wl); }
        if (c.cutChute) { this.chute.visible = false; this.state = 'air'; }
        break;
      }
      case 'web': this.updWeb(dt, c, dir, mag); break;
      case 'fly': {
        // Flight power: fly where the camera points; Space climbs, Shift boosts, landing is automatic
        const aim = c.aimDir || this.forward(), boost = c.sprint ? 1 : 0;
        const tgt = new THREE.Vector3();
        if (mag > 0.05) { tgt.copy(dir).multiplyScalar(mag); if (c.aimDir) tgt.y = c.aimDir.y * mag * 1.2; }
        if (c.up) tgt.y += 0.8; if (c.down) tgt.y -= 0.8;
        const speed = boost ? 62 : 22;
        this.vel.x = damp(this.vel.x, tgt.x * speed, 2.2, dt); this.vel.y = damp(this.vel.y, tgt.y * speed + Math.sin(this.t * 2) * 0.3, 2.2, dt); this.vel.z = damp(this.vel.z, tgt.z * speed, 2.2, dt);
        if (mag > 0.05) this.yaw = dampAngle(this.yaw, Math.atan2(dir.x, dir.z), 4, dt);
        this.pos.addScaledVector(this.vel, dt); this.collide();
        const ng = this.groundY();
        if (this.pos.y < ng + 0.05) { this.pos.y = ng; if (this.vel.y < -1 && mag < 0.1) { this.state = 'ground'; this.landT = 0.25; } }
        if (this.pos.y < wl - 0.6) this.pos.y = wl - 0.6;
        if (boost && Math.hypot(this.vel.x, this.vel.z) > 30 && Math.random() < 0.6) burst('steam', this.pos.x - this.vel.x * 0.05, this.pos.y + 0.6, this.pos.z - this.vel.z * 0.05, 1, 0.5);
        break;
      }
      case 'slam': {
        // Thunder Slam: dive straight down, shockwave on impact
        this.slamT = (this.slamT || 0) + dt;
        if (this.slamT < 0.35 && this.slamUp) { this.vel.y = 16; } else { this.vel.y = Math.min(this.vel.y - 60 * dt, -38); }
        this.vel.x *= Math.exp(-2 * dt); this.vel.z *= Math.exp(-2 * dt);
        this.pos.addScaledVector(this.vel, dt); this.collide();
        const ng = this.groundY();
        if (this.pos.y <= ng) { this.pos.y = ng; this.state = 'ground'; this.landT = 0.45; this.vel.set(0, 0, 0); this.game.slamImpact && this.game.slamImpact(this); }
        if (this.pos.y < wl - 0.4) { this.toSwim(wl); this.game.slamImpact && this.game.slamImpact(this); }
        break;
      }
      case 'down': {
        this.downT -= dt; this.vel.x *= Math.exp(-5 * dt); this.vel.z *= Math.exp(-5 * dt); this.vel.y -= 20 * dt;
        this.pos.addScaledVector(this.vel, dt); this.collide(); const ng = this.groundY(); if (this.pos.y < ng) { this.pos.y = ng; this.vel.y = 0; }
        if (this.downT <= 0) { this.state = 'ground'; this.inv = 0.6; }
        break;
      }
    }
    // --- combat ---
    this.blocking = canAct && c.aim && this.weapon === 0 && this.state === 'ground';
    if (canAct && c.counter && this.state === 'ground' && this.game.counterTarget) { const ct = this.game.counterTarget(this); if (ct) { this.atk = null; this.startAttack('counter', ct); this.game.onCounter(this, ct); } }
    if (canAct && (this.state === 'ground' || this.state === 'air')) {
      if (c.weaponNext) { this.weapon = (this.weapon + 1) % WEAPONS.length; sfx('ui'); }
      if (c.setWeapon !== undefined) this.weapon = c.setWeapon;
      if (this.weapon === 0 || this.state === 'air') {
        if (c.attack && this.state === 'ground') this.queueAttack(this.combo && this.comboT > 0 ? ATK[this.combo].next || 'jab' : 'jab');
        if (c.kick && this.state === 'ground') this.queueAttack(this.combo === 'kick' && this.comboT > 0 ? 'round' : 'kick');
      } else { if (c.reload) this.startReload(); if (c.fire || c.attack) this.fireGun(c); }
    }
    this.updReload(dt);
    // the group closes again once the trigger is let go
    if (this.bloom > 0) this.bloom = Math.max(0, this.bloom - dt * (this.clock - (this.lastShot ?? -9) > 0.14 ? 2.8 : 0.5));
    if (this.atk) {
      if (!(this.lunge > 0)) this.atk.t += dt; const A = ATK[this.atk.id];
      if (!this.atk.done && this.atk.t >= A.dur * A.hit) { this.atk.done = true; this.game.meleeHit(this, A); }
      if (this.atk.t >= A.dur) { const nx = this.atk.queued; this.combo = this.atk.id; this.comboT = 0.45; this.atk = null; if (nx) this.startAttack(nx); }
    }
    this.animate(dt, c);
    this.chute.visible = this.state === 'chute';
    this.sync();
    // the wrist launchers are placed after the body has moved this frame (placed before it, they trailed a running hero by a frame: 15-30 cm)
    if (this.gad) { this.obj.updateMatrixWorld(true); placeCuffs(this); }
  }
  queueAttack(id) { if (!this.atk) this.startAttack(id); else if (this.atk.t > ATK[this.atk.id].dur * 0.45) this.atk.queued = id; }
  startAttack(id, forced) {
    const g = this.game, isP = this === g.player;
    // freeflow: the player locks onto the foe they push toward (up to 7.5 m) and lunges in to strike
    let tgt = forced || (isP && g.freeflowTarget ? g.freeflowTarget(this, this.inDir) : g.nearestFoe(this, 4.5));
    if (isP && !forced && id !== 'flykick') {
      const downed = g.downedFoe && g.downedFoe(this, 2.4), standing = g.nearestFoe(this, 2.6);
      if (downed && !standing) { id = 'stomp'; tgt = downed; }
      else if (g.combo && g.combo.n >= 5 && g.combo.n % 6 === 5) id = ['spinkick', 'slam', 'tornado'][Math.floor(Math.random() * 3)];
    }
    if (tgt) this.yaw = Math.atan2(tgt.pos.x - this.pos.x, tgt.pos.z - this.pos.z);
    this.atk = { id, t: 0, done: false, tgt }; sfx('whoosh', ATK[id].fin ? 0.9 : 0.5, g.camDist(this.pos));
    if (id === 'flykick') { const f = this.forward(); this.vel.x = f.x * 9; this.vel.z = f.z * 9; }
    else if (tgt) {
      const d = Math.hypot(tgt.pos.x - this.pos.x, tgt.pos.z - this.pos.z), f = this.forward();
      if (d > 1.5) { const sp = isP ? clamp((d - 1.15) / 0.2, 6, 24) : Math.min(6, (d - 1.15) / 0.17); this.vel.x = f.x * sp; this.vel.z = f.z * sp; this.lunge = Math.min(0.4, (d - 1.15) / sp); if (isP && d > 3) burst('dust', this.pos.x, this.pos.y + 0.1, this.pos.z, 4, 0.6); }
    }
    if (isP && ATK[id].fin) g.slowmo && g.slowmo(0.45, 0.35);
  }
  // Weapon timers use this.clock, which never restarts. They used to use this.t, which restarts on every dodge roll, knock-down,
  // glide, dive and parachute: after any of those the gun stayed silent for as long as the game had been running.
  fireGun(c) {
    const W = WEAPONS[this.weapon]; if (this.reloadT > 0 || this.clock < (this.nextShot || 0)) return;
    if (this.clip[W.id] <= 0) {
      if (this.ammo[W.id] > 0) this.startReload();
      // the gun is empty and there is nothing to reload: a dry click and a message (it used to just stop firing without a word)
      else if (this === this.game.player && this.clock > (this.dryT || 0)) { this.dryT = this.clock + 0.6; sfx('dry', 0.7); this.game.hud.toast('Out of ammo · buy more at a gun shop', 2.2, '#ff8a80'); }
      return; }
    this.clip[W.id]--; this.nextShot = this.clock + W.rate; this.lastShot = this.clock;
    this.game.shoot(this, W, c);
    if (this.clip[W.id] <= 0 && this.ammo[W.id] > 0) this.startReload(0.25);     // the last round out: reload on its own
  }
  // a reload takes real time and can be heard: magazine out, magazine in, bolt. The gun drops to low-ready meanwhile.
  startReload(wait = 0) {
    const W = WEAPONS[this.weapon]; if (!W.mag || this.reloadT > 0 || this.clip[W.id] >= W.mag || this.ammo[W.id] <= 0) return;
    this.reloadDur = (W.reload || 1.5) + wait; this.reloadT = this.reloadDur; this.reloadW = this.weapon; this.reloadS = 0;
  }
  updReload(dt) {
    if (!(this.reloadT > 0)) return;
    if (this.weapon !== this.reloadW || this.vehicle || this.mount || !this.alive) { this.reloadT = 0; return; }     // put away: start again next time
    const W = WEAPONS[this.weapon], d = this.game.camDist ? this.game.camDist(this.pos) : 0, k = 1 - (this.reloadT -= dt) / this.reloadDur, w0 = 1 - (W.reload || 1.5) / this.reloadDur;
    const ph = (k - w0) / Math.max(1e-3, 1 - w0);
    if (this.reloadS === 0 && ph > 0.06) { this.reloadS = 1; sfx('magout', 0.8, d); }
    if (this.reloadS === 1 && ph > 0.58) { this.reloadS = 2; sfx('magin', 0.9, d); }
    if (this.reloadS === 2 && ph > 0.86) { this.reloadS = 3; sfx('bolt', 0.9, d); }
    if (this.reloadT <= 0) { const n = Math.min(W.mag - this.clip[W.id], this.ammo[W.id]); this.clip[W.id] += n; this.ammo[W.id] -= n; this.reloadT = 0; this.nextShot = this.clock + 0.05; }
  }
  land(ng) {
    const vy = this.vel.y; this.pos.y = ng; this.vel.y = 0; this.flipT = -1; this.anchor = null; setWeb(null);
    const sp = Math.hypot(this.vel.x, this.vel.z);
    if (vy < -13) {
      if (sp > 4 || this.powers) { this.state = 'roll'; this.t2 = 0; this.inv = 0.4; burst('dust', this.pos.x, this.pos.y, this.pos.z, 8, 1); }
      else { this.state = 'ground'; this.landT = 0.35; }
      if (!this.powers && vy < -17) this.damage((-vy - 17) * 7, null);
      else if (this.powers && vy < -32) this.damage((-vy - 32) * 4, null);
      if (this === this.game.player) { sfx('step', 1); this.game.shake(clamp(-vy / 60, 0, 0.5)); }
    } else this.state = 'ground';
  }
  toSwim(wl) { this.state = 'swim'; this.vel.y = 0; this.pos.y = wl - 1.25; this.anchor = null; setWeb(null); this.chute.visible = false; }
  wallTop(w) { return w.c.y1; }
  tryMantle(w) {
    const top = w.c.y1, h = top - this.pos.y;
    if (h < 0.4 || h > (this.powers ? 2.4 : 1.9) || w.c.noTop) return false;
    const thick = Math.min(w.c.x1 - w.c.x0, w.c.z1 - w.c.z0);
    this.mFrom = this.pos.clone();
    const into = new THREE.Vector3(-w.nx, 0, -w.nz);
    if (thick < 2.2 && h < 1.4) { this.mTo = this.pos.clone().addScaledVector(into, thick + 1.2); this.mTo.y = this.groundYAt(this.mTo, top); this.state = 'vault'; this.mdur = 0.45; }
    else { this.mTo = this.pos.clone().addScaledVector(into, 0.9); this.mTo.y = top; this.state = 'mantle'; this.mdur = 0.5; }
    this.mt = 0; this.yaw = Math.atan2(into.x, into.z); this.vel.set(0, 0, 0); sfx('whoosh', 0.4);
    return true;
  }
  groundYAt(p, y) { return M.groundAt(p.x, p.z, y + 1, 1.5); }
  startClimb(w) { this.state = 'climb'; this.wallN = new THREE.Vector2(w.nx, w.nz); this.wallC = w.c; this.vel.set(0, 0, 0); this.yaw = Math.atan2(-w.nx, -w.nz); this.climbPh = 0; this.anchor = null; setWeb(null); }
  updClimb(dt, c, dir, mag) {
    const n = this.wallN, cc = this.wallC;
    const up = clamp((c.climbUp ?? (mag > 0.05 ? (dir.x * -n.x + dir.z * -n.y) : 0)), -1, 1);
    const side = mag > 0.05 ? (dir.x * -n.y + dir.z * n.x) : 0; // tangent
    const sp = this.climbSpeed * (c.sprint ? 1.5 : 1);
    this.pos.y += up * sp * dt; this.pos.x += -n.y * side * sp * 0.6 * dt; this.pos.z += n.x * side * sp * 0.6 * dt;
    this.climbPh += (Math.abs(up) + Math.abs(side)) * dt * 6;
    // stick to wall surface
    const px = clamp(this.pos.x, cc.x0, cc.x1), pz = clamp(this.pos.z, cc.z0, cc.z1);
    this.pos.x = px + n.x * (this.radius + 0.02); this.pos.z = pz + n.y * (this.radius + 0.02);
    if (this.pos.x < cc.x0 - 0.5 || this.pos.x > cc.x1 + 0.5 || this.pos.z < cc.z0 - 0.5 || this.pos.z > cc.z1 + 0.5) { this.state = 'air'; return; }
    if (this.pos.y > cc.y1 - 1.5 && up > 0) { this.mFrom = this.pos.clone(); this.mTo = this.pos.clone().add(new THREE.Vector3(-n.x * 0.9, 0, -n.y * 0.9)); this.mTo.y = cc.y1; this.state = 'mantle'; this.mt = 0; this.mdur = 0.55; return; }
    const ng = this.groundY(); if (this.pos.y <= ng && up < 0) { this.pos.y = ng; this.state = 'ground'; return; }
    if (c.jump) { this.state = 'air'; this.vel.set(n.x * 6.5, 7.5, n.y * 6.5); this.yaw = Math.atan2(n.x, n.y); this.usedFlip = false; sfx('whoosh', 0.6); }
    if ((c.web || c.webPress) && this.webCd <= 0) { this.state = 'air'; this.vel.set(n.x * 4, 3, n.y * 4); this.startWeb(c); }
  }
  // ---------- web swing ----------
  // Webs attach to real buildings. The anchor is picked ahead of where you are travelling, well above you, and on
  // alternating sides of the line of travel, so a held swing weaves down a street from one side to the other.
  // Aimed web: the line goes where the camera looks. A ray from the eye is marched along the aim until it enters a building;
  // the anchor is that wall, lifted towards the roof so there is an arc to swing on. Returns null when the aim hits nothing.
  aimAnchor(c) {
    if (!c || !c.aimDir) return null;
    const d = c.aimDir, R = Math.max(70, (this.webRange || 48) * 1.5), ox = this.pos.x, oy = this.pos.y + 1.5, oz = this.pos.z;
    for (let t = 6; t <= R; t += 1.5) {
      const x = ox + d.x * t, y = oy + d.y * t, z = oz + d.z * t;
      for (const ci of M.collidersNear(x, z)) {
        const cc = M.colliders[ci]; if (cc.y1 === undefined || cc.tree) continue;
        if (x < cc.x0 || x > cc.x1 || z < cc.z0 || z > cc.z1 || y > cc.y1 || y < cc.y0 - 0.5) continue;
        if (cc.y1 - M.terrainH(x, z) < 4.5) continue;                             // too low to hang from
        const ay = clamp(y + 9, Math.min(cc.y1, this.pos.y + 12), Math.min(cc.y1, this.pos.y + 46));
        const a = new THREE.Vector3(clamp(x, cc.x0, cc.x1), ay, clamp(z, cc.z0, cc.z1));
        a.low = cc.y1 < this.pos.y + 5; return a;
      }
    }
    return null;
  }
  findAnchor(c) {
    // where the player is aiming wins; the automatic pick below only fills in when the aim finds no wall
    const aimed = this.aimAnchor(c); if (aimed) { this.zipNext = !!aimed.low; this.webSide = -(this.webSide || 1); return aimed; }
    const hv = Math.hypot(this.vel.x, this.vel.z);
    const f = hv > 7 ? new THREE.Vector3(this.vel.x / hv, 0, this.vel.z / hv) : c.aimDir ? new THREE.Vector3(c.aimDir.x, 0, c.aimDir.z).normalize() : this.forward();
    if (c.aimDir && hv > 7) { const a = new THREE.Vector3(c.aimDir.x, 0, c.aimDir.z).normalize(); f.lerp(a, 0.45).normalize(); }      // the camera still steers the route
    const side = this.webSide = -(this.webSide || 1), rx = -f.z * side, rz = f.x * side;
    const reach = clamp(20 + hv * 0.5, 20, 38), target = this.pos.clone().addScaledVector(f, reach); target.x += rx * 8; target.z += rz * 8; target.y += 20;
    let best = null, bs = -1e9, zip = null, zs = -1e9;
    for (let gx = -2; gx <= 2; gx++) for (let gz = -2; gz <= 2; gz++) {
      for (const ci of M.collidersNear(target.x + gx * 40, target.z + gz * 40)) {
        const cc = M.colliders[ci]; if (cc.y1 === undefined) continue;
        const ax = clamp(target.x, cc.x0, cc.x1), az = clamp(target.z, cc.z0, cc.z1), ay = Math.min(cc.y1, this.pos.y + 46);
        const d = Math.hypot(ax - this.pos.x, ay - this.pos.y, az - this.pos.z); if (d > 75 || d < 7) continue;
        const ahead = (ax - this.pos.x) * f.x + (az - this.pos.z) * f.z; if (ahead < 4) continue;
        // a roof edge ahead that is too low to swing from can still be zipped to
        if (cc.y1 < this.pos.y + 5) { if (cc.y1 > this.pos.y - 14 && cc.y1 - M.groundAt(ax, az) > 3 && d < (this.webRange || 48)) { const z = ahead - Math.abs(d - (this.webRange || 48) / 2) * 0.6 + (cc.y1 - this.pos.y) * 0.5; if (z > zs) { zs = z; zip = new THREE.Vector3(ax, cc.y1 + 0.3, az); } } continue; }
        const lat = (ax - this.pos.x) * rx + (az - this.pos.z) * rz;
        const s = ahead * 0.9 + (ay - this.pos.y) * 0.7 - Math.abs(d - 34) * 0.5 + clamp(lat, -6, 12) * 0.5;
        if (s > bs) { bs = s; best = new THREE.Vector3(ax, ay, az); }
      }
    }
    this.zipNext = !best && !!zip;
    return best || zip;
  }
  startWeb(c) {
    const a = this.findAnchor(c); if (!a) { if (this === this.game.player && c.webPress && this.t > (this.noWebT || 0)) { this.noWebT = this.t + 1.2; sfx('ui', 0.3); this.game.hud.toast('Nothing in reach to attach to · aim at a building', 1.6, '#cfd8dc'); } return false; }
    const dist = a.distanceTo(this.pos), gy = this.groundY();
    this.anchor = a; this.ropeL = dist; this.state = 'web'; this.webCd = 0.25; this.webT = 0; this.webLow = false; this.zip = this.zipNext; sfx('web', 0.9);
    this.webHand = this.webHand === 'handR' ? 'handL' : 'handR';
    if (this.zip) return true;
    // the rope is reeled in until the bottom of the arc clears the ground by a body length
    this.ropeTarget = clamp(Math.min(dist * 0.9, a.y - gy - 2.8), 5, dist);
    // never start a swing from a standstill: a push along the line of travel
    const hv = Math.hypot(this.vel.x, this.vel.z), f = hv > 3 ? new THREE.Vector3(this.vel.x / hv, 0, this.vel.z / hv) : this.forward();
    const want = Math.max(hv, 13); this.vel.x = f.x * want; this.vel.z = f.z * want; if (this.vel.y < -16) this.vel.y = -16;
    // an aimed web swings towards its anchor: the push turns part-way onto the line to it
    { const tx = a.x - this.pos.x, tz = a.z - this.pos.z, tl = Math.hypot(tx, tz); if (tl > 4) { f.x = f.x * 0.45 + (tx / tl) * 0.55; f.z = f.z * 0.45 + (tz / tl) * 0.55; f.normalize(); this.vel.x = f.x * want; this.vel.z = f.z * want; } }
    this.webDir = f.clone();                                 // the line this swing travels along
    return true;
  }
  updWeb(dt, c, dir, mag) {
    const a = this.anchor; if (!a) { this.state = 'air'; return; }
    this.webT += dt;
    if (this.zip) {
      // web zip: pulled straight to a roof edge, then popped up and over it
      const to = new THREE.Vector3().subVectors(a, this.pos), L = to.length(); to.multiplyScalar(1 / Math.max(L, 1e-3));
      const v = Math.min(34, 16 + this.webT * 60); this.vel.copy(to).multiplyScalar(v); this.pos.addScaledVector(this.vel, dt);
      this.yaw = dampAngle(this.yaw, Math.atan2(to.x, to.z), 10, dt);
      setWeb(this.h.bones[this.webHand || 'handR'].getWorldPosition(new THREE.Vector3()), a);
      if (L < 2.6 || this.webT > 2.5 || !c.web && this.webT > 0.25) { this.anchor = null; setWeb(null); this.state = 'air'; this.usedFlip = false; this.airT = 0.2; this.vel.set(to.x * 15, 9.5, to.z * 15); this.webCd = c.web ? 0.3 : 0.2; sfx('whoosh', 0.6); }
      return;
    }
    this.vel.y -= 22 * dt;
    const rope = new THREE.Vector3().subVectors(this.pos, a), L0 = rope.length() || 1; rope.multiplyScalar(1 / L0);       // anchor -> player
    // steer and pump along the arc only (never along the rope)
    if (mag > 0.05) { const st = new THREE.Vector3(dir.x, 0, dir.z); st.addScaledVector(rope, -st.dot(rope)); this.vel.addScaledVector(st, 11 * dt); }
    const sp = this.vel.length();
    if (sp > 1 && sp < 36 && this.vel.y < 2) this.vel.addScaledVector(this.vel, (c.sprint ? 9 : 5.5) * dt / sp);      // gain speed on the way down, like a real pendulum being worked
    // reel in; faster while the bottom of the arc would still scrape the ground, and tuck up if the ground comes close anyway
    const gNow = this.groundY(), low = a.y - this.ropeL < gNow + 2.8;
    this.ropeL = Math.max(this.ropeTarget, this.ropeL - (low ? 34 : c.sprint ? 22 : 15) * dt);
    if (this.pos.y - gNow < 2.2 && a.y - gNow > 6) this.ropeL = Math.max(4, Math.min(this.ropeL, a.y - gNow - 2.4));
    this.pos.addScaledVector(this.vel, dt);
    const d = new THREE.Vector3().subVectors(this.pos, a), L = d.length();
    if (L > this.ropeL) { d.multiplyScalar(1 / L); this.pos.copy(a).addScaledVector(d, this.ropeL); const vr = this.vel.dot(d); if (vr > 0) this.vel.addScaledVector(d, -vr); }
    const hv = Math.hypot(this.vel.x, this.vel.z); if (hv > 0.5) this.yaw = dampAngle(this.yaw, Math.atan2(this.vel.x, this.vel.z), 8, dt);
    this.collide();
    const hand = this.h.bones[this.webHand || 'handR'].getWorldPosition(new THREE.Vector3()); setWeb(hand, a);
    const ng = this.groundY();
    // where we are on the arc: 0 hanging straight down, 1 level with the anchor
    const up = clamp(1 + d.y / Math.max(L, 1e-3), 0, 2); if (up < 0.25) this.webLow = true;
    const rising = this.vel.y > 1.5;
    // let go: the key is released, or the arc is spent (well up the far side, or the swing has stalled)
    // how far past the anchor we are along the line of travel (in rope lengths), and whether we are still heading that way
    const f0 = this.webDir || this.forward(), past = ((this.pos.x - a.x) * f0.x + (this.pos.z - a.z) * f0.z) / Math.max(this.ropeL, 1);
    const heading = hv > 1 ? (this.vel.x * f0.x + this.vel.z * f0.z) / hv : 1;
    if (this.pos.y < gNow + 1.5) { this.pos.y = gNow + 1.5; if (this.vel.y < 0) this.vel.y *= -0.2; }       // skim the ground, never plough into it
    const spent = this.webLow && rising && (up > 0.62 || sp < 7) || past > 0.62 && this.vel.y > 0 || past > 0.2 && heading < 0.25 || this.pos.y > a.y - 1.2 || this.webT > 3.4;
    if (!c.web || spent || c.jump) {
      this.anchor = null; setWeb(null); this.state = 'air'; this.usedFlip = false; this.airT = 0.2;
      // a release on the way up throws you forward and up; the sweet spot is between a third and two thirds of the way up
      const sweet = this.webLow && rising && up > 0.3 && up < 0.72, k = sweet ? 1.16 : 1.04;
      this.vel.x *= k; this.vel.z *= k; this.vel.y = Math.max(this.vel.y, 0) * (sweet ? 1.12 : 1) + (c.jump ? 8.5 : sweet ? 6.5 : 4.5);
      const vv = this.vel.length(); if (vv > 48) this.vel.multiplyScalar(48 / vv);
      this.webCd = c.web ? 0.34 : 0.2;                      // holding the key: a short float, then the next web goes out
      sfx('whoosh', sweet ? 0.8 : 0.45);
    } else if (this.pos.y <= ng) { this.anchor = null; setWeb(null); this.land(ng); }
  }
  // ---------- animation ----------
  animate(dt, c) {
    const H = this.h; let P;
    const sp = Math.hypot(this.vel.x, this.vel.z);
    if (this.state === 'seated') P = this.seatPose ? this.seatPose(this.t) : Pose.sit(true);
    else if (this.busy) P = this.busy.pose(this.busy.t);
    else switch (this.state) {
      case 'ground': {
        if (this.landT > 0) { P = Pose.land(); break; }
        if (sp < 0.3) P = Pose.idle(this.t, this.pos.x);
        else { const rs = sp < 2.6 ? sp / 2.6 * 0.15 : sp < 6 ? lerp(0.15, 1, (sp - 2.6) / 3.4) : 1 + (sp - 6) / 5; this.ph += dt * (sp < 2.6 ? sp * 2.9 : 7 + sp * 0.75); P = Pose.locomotion(this.ph, rs); }
        if (this.blocking) P = overlay(P, Pose.attack('block', 1), UPPER);
        break;
      }
      case 'air': P = this.flipT >= 0 ? Pose.flip(this.flipT) : Pose.jump(this.vel.y > 0); break;
      case 'climb': P = Pose.climb(this.climbPh); break;
      case 'mantle': P = Pose.mantle(this.mt); break;
      case 'vault': P = Pose.vault(this.mt); break;
      case 'roll': P = Pose.roll(Math.min(1, (this.t2 || 0) / 0.62)); break;
      case 'swim': this.ph += dt * (sp > 0.3 ? 4 : 2); P = Pose.swim(this.ph, sp > 0.5); break;
      case 'dive': { const v3 = this.vel.length(); this.ph += dt * (v3 > 0.4 ? 3.2 + v3 : 1.6); P = Pose.swim(this.ph, v3 > 0.5); break; }
      case 'glide': P = Pose.skydive(this.t); break;
      case 'chute': P = Pose.chute(this.t); break;
      case 'web': { const sw = clamp(this.vel.y / 15, -1, 1); P = Pose.web(this.t, sw, this.webHand === 'handL'); break; }
      case 'fly': P = sp > 4 ? Pose.fly(this.t, sp > 35) : Pose.hover(this.t); break;
      case 'slam': P = Pose.slam(Math.min(1, (this.slamT || 0) / 0.5)); break;
      case 'down': P = Pose.down(Math.min(1, (1.6 - this.downT) * 4)); if (this.downT < 0.5) P = blendPose(P, Pose.idle(0), 1 - this.downT / 0.5); break;
      case 'dead': P = Pose.down(Math.min(1, this.t * 3)); break;
      default: P = Pose.idle(this.t);
    }
    let upper = false;
    if (this.atk && (this.state === 'ground' || this.state === 'air')) { const A = ATK[this.atk.id]; P = Pose.attack(this.atk.id, this.atk.t / A.dur); }
    // guns: the torso takes a stance and the arms are solved onto the weapon (aimrig.js); the rifle is carried at low-ready
    const gunOut = this.weapon > 0 && !!this.h.held && (this.state === 'ground' || this.state === 'air') && !this.atk && !this.busy && this.stun <= 0 && !this.vehicle && !this.mount;
    const aimNow = gunOut && !(this.reloadT > 0.12) && (c && (c.aim || c.fire || c.attack) || this.clock - (this.nextShot || -9) < 1.5);
    const aimDir = c && c.aimDir ? c.aimDir : null, since = this.clock - (this.lastShot ?? -9);
    if (gunOut && (this.weapon === 2 || aimNow)) { P = overlay(P, Pose.gun(this.weapon === 2, aimNow, aimNow && aimDir ? Math.asin(clamp(aimDir.y, -0.9, 0.9)) : 0, since), UPPER); upper = true; }
    if (this.blocking) upper = true;
    if (this.stun > 0) P = blendPose(P, Pose.hit(this.stun / 0.35), 0.6);
    H.apply(P, dt, this.state === 'roll' || this.flipT >= 0 || this.atk ? 26 : this.state === 'dead' ? 8 : 13);
    // tilt body into swings / glide
    if (this.state === 'glide') this.obj.rotation.x = 0;
    if (this.avatar) {
      // mocap locomotion on the ground (walk / jog / run / sprint, idle), procedural for everything else
      const hs = Math.hypot(this.vel.x, this.vel.z), yr = angDelta(this.yaw, this.prevYaw ?? this.yaw) / Math.max(dt, 1e-3); this.prevYaw = this.yaw;
      const walkIn = this.busy && this.busy.walkSpeed > 0;
      const loco = this.state === 'ground' && !this.landT && !this.atk && (!this.busy || walkIn) && this.stun <= 0;
      this.avatar.update({ dt, loco, speed: walkIn ? this.busy.walkSpeed : hs, upper, turn: yr });
    }
    if (this.weapon > 0 || (this.rig && this.rig.k > 0)) {
      if (!this.rig) this.rig = new WeaponRig();
      const S = this.avatar && this.avatar.cal ? this.avatar.rigBones() : this.procRig || (this.procRig = { upR: H.bones.armR, loR: H.bones.foreR, handR: H.bones.handR, upL: H.bones.armL, loL: H.bones.foreL, handL: H.bones.handL });
      if (S) this.rig.update(S, { gun: this.h.held, rifle: this.weapon === 2, held: gunOut, aim: aimNow, yaw: this.yaw, dir: aimDir, since, dt });
    }
    if (this.film) this.film.follow(gunOut ? 1 : 0, gunOut && this.weapon === 2 ? 0.75 : 0, dt);
    if (this.gad) { this.obj.updateMatrixWorld(true); placeCuffs(this); }
  }
  remove() { this.game.scene.remove(this.obj); }
}
// The Arc-Line launcher Vikas built in his lab: a cuff on each wrist. A carbon band, four gas cartridges round it, a ring of
// status light and the nozzle the line leaves from. It is the same all the way round, so it sits right whichever way the arm rolls.
const _ga = new THREE.Vector3(), _gb = new THREE.Vector3();
function launcherCuff() {
  const g = new THREE.Group(), carbon = new THREE.MeshStandardMaterial({ color: 0x17191d, roughness: 0.45, metalness: 0.6 }), steel = new THREE.MeshStandardMaterial({ color: 0xaab2bd, roughness: 0.25, metalness: 1 });
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.047, 0.044, 0.075, 20, 1, true), carbon); band.rotation.x = Math.PI / 2; band.material.side = THREE.DoubleSide; g.add(band);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.048, 0.004, 6, 28), new THREE.MeshBasicMaterial({ color: 0x66e6ff })); ring.position.z = 0.02; g.add(ring); g.userData.ring = ring;
  for (let k = 0; k < 4; k++) { const a = k * Math.PI / 2 + 0.78, c = new THREE.Mesh(new THREE.CylinderGeometry(0.0085, 0.0085, 0.06, 8), steel); c.rotation.x = Math.PI / 2; c.position.set(Math.cos(a) * 0.054, Math.sin(a) * 0.054, -0.004); g.add(c); }
  const noz = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.016, 0.03, 10), steel); noz.rotation.x = Math.PI / 2; noz.position.set(0, -0.05, 0.045); g.add(noz);
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  return g;
}
export function placeCuffs(ch) {
  if (!ch.gad) return; const H = ch.h, FB = ch.film && ch.film.ok ? ch.film.bones : null;   // the launchers sit on the wrists of the body that is drawn
  const S = FB ? { loR: FB.lowerarm01R, handR: FB.wristR, loL: FB.lowerarm01L, handL: FB.wristL } : ch.avatar && ch.avatar.cal ? ch.avatar.rigBones() : { loR: H.bones.foreR, handR: H.bones.handR, loL: H.bones.foreL, handL: H.bones.handL };
  const vis = ch.obj.visible && ch.alive && (!ch.avatar || ch.avatar.obj.visible);
  [[S.loR, S.handR], [S.loL, S.handL]].forEach(([lo, hd], i) => { const g = ch.gad[i]; g.visible = vis; if (!vis || !lo || !hd) return; lo.getWorldPosition(_ga); hd.getWorldPosition(_gb); g.position.lerpVectors(_ga, _gb, 0.86); g.lookAt(_gb);
    const live = ch.state === 'web'; g.userData.ring.material.color.setHex(live ? 0xffffff : 0x66e6ff); g.userData.ring.scale.setScalar(live ? 1.12 : 1); });
}

function angDelta(a, b) { let d = a - b; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; return d; }
// ---------------- camera rig ----------------
export class CameraRig {
  constructor(cam) { this.cam = cam; this.yaw = Math.PI; this.pitch = 0.18; this.dist = 4.3; this.target = new THREE.Vector3(); this.pos = new THREE.Vector3(); this.idle = 0; this.fov = 62; this.zoom = 1; }
  // recoil: the view climbs at once and most of the climb settles back by itself
  kick(up, side = 0) { this.pitch = clamp(this.pitch - up, -1.25, 1.35); this.yaw += side; this.recP = Math.min(0.12, (this.recP || 0) + up * 0.62); }
  update(dt, look, focus, mode, opts = {}) {
    if (this.recP > 1e-5) { const r = this.recP * (1 - Math.exp(-6.5 * dt)); this.pitch += r; this.recP -= r; }
    const lx = look.x, ly = look.y; this.idle = Math.abs(lx) + Math.abs(ly) > 0.0005 ? 0 : this.idle + dt;
    this.yaw -= lx; this.pitch = clamp(this.pitch + ly, -1.25, 1.35);
    const fd = opts.followDelay ?? 1.0;
    if (opts.followYaw !== undefined && this.idle > fd) this.yaw = dampAngle(this.yaw, opts.followYaw + Math.PI, (opts.followK ?? 2.2) * Math.min(1, (this.idle - fd) * 2 + 0.3), dt);
    if (opts.followPitch !== undefined && this.idle > fd) this.pitch = damp(this.pitch, opts.followPitch, 1.5, dt);
    const cfg = { foot: [4.2, 1.55, 0.42, 62], aim: [2.1, 1.6, 0.62, 48], car: [opts.len ? opts.len * 0.95 + 2.3 : 6.5, 1.65, 0, 62], heli: [17, 3, 0, 62], plane: [opts.len ? opts.len * 1.6 : 26, 3.5, 0, 65], horse: [5.8, 2.3, 0.3, 62], swim: [4.4, 0.6, 0.3, 62], air: [6, 1.4, 0, 70], interior: [4.2, 1.5, 0.3, 66], boat: [10, 2.6, 0, 62] }[mode] || [4.2, 1.5, 0.4, 62];
    this.dist = damp(this.dist, cfg[0] * this.zoom * (opts.zoomK || 1), opts.zoomK ? 9 : 5, dt);
    const fovT = cfg[3] + (opts.speedFov || 0); this.fov = damp(this.fov, fovT, 4, dt);
    if (Math.abs(this.cam.fov - this.fov) > 0.05) { this.cam.fov = this.fov; this.cam.updateProjectionMatrix(); }
    this.target.lerp(new THREE.Vector3(focus.x, focus.y + cfg[1], focus.z), 1 - Math.exp(-(mode === 'plane' || mode === 'car' ? 18 : 14) * dt));
    if (this.target.distanceTo(focus) > 60) this.target.set(focus.x, focus.y + cfg[1], focus.z);
    const cp = Math.cos(this.pitch), dir = new THREE.Vector3(Math.sin(this.yaw) * cp, Math.sin(this.pitch), Math.cos(this.yaw) * cp);
    const right = new THREE.Vector3(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const base = this.target.clone().addScaledVector(right, cfg[2]);
    // collision: march out from target
    let d = this.dist; const step = 0.35;
    if (!opts.noCollide) for (let s = 0.5; s <= this.dist; s += step) {
      const p = base.clone().addScaledVector(dir, s);
      if (p.y < M.terrainH(p.x, p.z) + 0.4 && !opts.interior) { d = Math.max(0.6, s - step); break; }
      let blocked = false;
      for (const ci of M.collidersNear(p.x, p.z)) { const c = M.colliders[ci]; if (c.tree) continue; if (p.x > c.x0 - 0.2 && p.x < c.x1 + 0.2 && p.z > c.z0 - 0.2 && p.z < c.z1 + 0.2 && p.y > c.y0 - 0.2 && p.y < c.y1 + 0.2) { blocked = true; break; } }
      if (opts.interior && opts.interior.blocks(p)) blocked = true;
      if (blocked) { d = Math.max(0.5, s - step); break; }
    }
    this.curD = damp(this.curD ?? d, d, d < (this.curD ?? d) ? 30 : 4, dt);
    this.pos.copy(base).addScaledVector(dir, this.curD);
    const sh = fx.shake; if (sh > 0) this.pos.add(new THREE.Vector3((Math.random() - 0.5) * sh, (Math.random() - 0.5) * sh, (Math.random() - 0.5) * sh));
    this.cam.position.copy(this.pos);
    this.cam.lookAt(base);
    if (opts.roll) this.cam.rotateZ(opts.roll);
  }
  get forward() { const cp = Math.cos(this.pitch); return new THREE.Vector3(-Math.sin(this.yaw) * cp, -Math.sin(this.pitch), -Math.cos(this.yaw) * cp); }
}
