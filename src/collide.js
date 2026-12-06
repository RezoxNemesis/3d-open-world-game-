// Solid vehicles. Everything that walks is pushed out of every car, bike, boat and aircraft body (an oriented box),
// and a driven vehicle is stopped by parked ones. Before this, people and cars passed straight through each other.
const BIKES = { scooter: 1, cycle: 1, thunder: 1, shera220: 1, vayurr: 1, policebike: 1 };
// half width / half length of the solid body
export function bodyBox(v) {
  if (v.kind === 'heli') return [1.25, 4.2];
  if (v.kind === 'jet') return [1.3, (v.len || 16) / 2];
  if (v.spec && v.spec.bike) return [0.34, (v.len || 2) / 2];
  return [(v.wid || 1.8) / 2, (v.len || 4.2) / 2];
}
// push a circle (x, z, r) out of a box at (bx, bz) turned by yaw; writes into out {x, z, nx, nz}; returns true on contact
export function boxPush(x, z, r, bx, bz, yaw, hw, hl, out) {
  const dx = x - bx, dz = z - bz, s = Math.sin(yaw), c = Math.cos(yaw), lx = dx * c - dz * s, lz = dx * s + dz * c;
  const px = lx < -hw ? -hw : lx > hw ? hw : lx, pz = lz < -hl ? -hl : lz > hl ? hl : lz; let ex = lx - px, ez = lz - pz, d = Math.hypot(ex, ez), push;
  if (d >= r) return false;
  if (d < 1e-5) { const a = hw - Math.abs(lx), b = hl - Math.abs(lz); if (a < b) { ex = lx < 0 ? -1 : 1; ez = 0; push = a + r; } else { ex = 0; ez = lz < 0 ? -1 : 1; push = b + r; } }
  else { ex /= d; ez /= d; push = r - d; }
  const nx = ex * c + ez * s, nz = -ex * s + ez * c;
  out.x = x + nx * push; out.z = z + nz * push; out.nx = nx; out.nz = nz; return true;
}
const O = { x: 0, z: 0, nx: 0, nz: 0 };
// a walker against every vehicle near it (parked, driven and traffic)
export function walkerVsVehicles(game, ch) {
  const p = ch.pos, r = ch.radius || 0.35; let hit = false;
  for (const v of game.vehicles) {
    if (v === ch.vehicle || v.dead) continue; const dx = p.x - v.pos.x, dz = p.z - v.pos.z; if (dx * dx + dz * dz > 144) continue;
    if (p.y > v.pos.y + (v.kind === 'car' ? 1.15 : 1.6) || p.y + 1.7 < v.pos.y) continue;
    const [hw, hl] = bodyBox(v);
    if (boxPush(p.x, p.z, r, v.pos.x, v.pos.z, v.yaw, hw, hl, O)) { p.x = O.x; p.z = O.z; const vn = ch.vel.x * O.nx + ch.vel.z * O.nz; if (vn < 0) { ch.vel.x -= O.nx * vn; ch.vel.z -= O.nz * vn; } hit = true; }
  }
  if (game.traffic) for (const c of game.traffic.cars) {
    if (!c.alive) continue; const dx = p.x - c.x, dz = p.z - c.z; if (dx > 5 || dx < -5 || dz > 5 || dz < -5) continue; if (p.y > c.y + 1.15 || p.y + 1.7 < c.y) continue;
    const bike = BIKES[c.key], hw = bike ? 0.34 : c.key === 'bus' || c.key === 'truck' ? 1.25 : 0.9, hl = bike ? 1.0 : c.key === 'bus' ? 5.2 : c.key === 'truck' ? 3.6 : 2.15;
    if (boxPush(p.x, p.z, r, c.x, c.z, c.yaw, hw, hl, O)) { p.x = O.x; p.z = O.z; hit = true; }
  }
  return hit;
}
// a driven vehicle against the other vehicles in the world: three circles down its length against their boxes.
// Returns the impact speed (m/s) so the caller can add damage, sound and sparks.
export function vehicleVsVehicles(game, v) {
  const [hw, hl] = bodyBox(v), s = Math.sin(v.yaw), c = Math.cos(v.yaw), rr = hw; let imp = 0;
  for (const o of game.vehicles) {
    if (o === v || o.dead || o.airborne) continue; const dx = o.pos.x - v.pos.x, dz = o.pos.z - v.pos.z, reach = hl + (o.len || 4) / 2 + 1; if (dx * dx + dz * dz > reach * reach) continue;
    if (Math.abs(o.pos.y - v.pos.y) > 1.6) continue;
    const [ow, ol] = bodyBox(o);
    for (const k of [1, 0, -1]) {
      const cx = v.pos.x + s * (hl - rr) * k, cz = v.pos.z + c * (hl - rr) * k;
      if (!boxPush(cx, cz, rr, o.pos.x, o.pos.z, o.yaw, ow, ol, O)) continue;
      v.pos.x += O.x - cx; v.pos.z += O.z - cz;
      const vn = v.vel.x * O.nx + v.vel.z * O.nz;
      if (vn < 0) { v.vel.x -= O.nx * vn * 1.15; v.vel.z -= O.nz * vn * 1.15; imp = Math.max(imp, -vn);
        // the parked car is shoved: it takes part of the hit and rolls to a stop on its own
        if (!o.driver && -vn > 2 && o.kind === 'car') { o.vel.x -= O.nx * vn * 0.45; o.vel.z -= O.nz * vn * 0.45; o.speed = o.speed || 0.01; } }
    }
  }
  return imp;
}
