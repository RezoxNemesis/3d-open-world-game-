// First-person view from the driver's seat. One cockpit is built at load (so its materials compile with everything else) and
// is moved into whichever vehicle you are driving when you switch to the inside view (V): dashboard with a hooded instrument
// cluster (live speed, revs, fuel, gear), a steering wheel that turns with the front wheels and the driver's hands on it, a centre
// screen, pillars, roof lining, door tops and a mirror. Boats get a helm, aircraft a panel and a stick. Bikes show their own bars.
import * as THREE from 'three';
import { clamp, damp } from './util.js';

const V3 = THREE.Vector3;
const std = (color, rough = 0.8, metal = 0) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal });
function box(parent, mat, w, h, d, x, y, z, rx = 0, ry = 0, rz = 0) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); m.rotation.set(rx, ry, rz); parent.add(m); return m; }

export class Cockpit {
  constructor(scene) {
    this.root = new THREE.Group(); this.root.visible = false; scene.add(this.root); this.scene = scene; this.v = null;
    this.look = { yaw: 0, pitch: 0, idle: 0 }; this.gaugeT = 0; this.wheelA = 0;
    const soft = std(0x2c2e33, 0.92), trim = std(0x4a4d54, 0.55, 0.3), stitch = std(0x5a4030, 0.85), chrome = std(0xc9ccd2, 0.2, 1), skin = std(0x8d5a3c, 0.7), sleeve = std(0x15171a, 0.9);
    this.mats = [soft, trim, stitch, chrome, skin, sleeve];
    // --- dashboard (built around the origin = the driver's hip point; x across, y up, z forward)
    const D = this.dash = new THREE.Group(); this.root.add(D);
    this.dashTop = box(D, soft, 1.6, 0.16, 0.5, 0, 0.42, 0.82, -0.12);
    this.dashFace = box(D, trim, 1.6, 0.3, 0.06, 0, 0.26, 0.6, 0.18);
    this.hood = box(D, soft, 0.42, 0.05, 0.26, 0, 0.56, 0.66, -0.2);
    // the instrument cluster: a small canvas redrawn a few times a second
    const cv = this.cv = document.createElement('canvas'); cv.width = 512; cv.height = 192; this.g = cv.getContext('2d');
    this.tex = new THREE.CanvasTexture(cv); this.tex.colorSpace = THREE.SRGBColorSpace;
    this.cluster = new THREE.Mesh(new THREE.PlaneGeometry(0.38, 0.1425), new THREE.MeshBasicMaterial({ map: this.tex, toneMapped: false }));
    this.cluster.position.set(0, 0.475, 0.555); this.cluster.rotation.set(0.2, Math.PI, 0); D.add(this.cluster);
    // centre screen
    const sc = document.createElement('canvas'); sc.width = 256; sc.height = 160; const sg = sc.getContext('2d');
    sg.fillStyle = '#060b14'; sg.fillRect(0, 0, 256, 160); sg.strokeStyle = '#1e3a5a'; sg.lineWidth = 2; for (let i = 0; i < 9; i++) { sg.beginPath(); sg.moveTo(0, 18 + i * 17); sg.lineTo(256, 10 + i * 19); sg.stroke(); sg.beginPath(); sg.moveTo(20 + i * 30, 0); sg.lineTo(8 + i * 31, 160); sg.stroke(); }
    sg.strokeStyle = '#ffd79a'; sg.lineWidth = 5; sg.beginPath(); sg.moveTo(128, 150); sg.lineTo(128, 90); sg.lineTo(190, 60); sg.lineTo(190, 14); sg.stroke(); sg.fillStyle = '#7fe3ff'; sg.beginPath(); sg.moveTo(128, 136); sg.lineTo(119, 154); sg.lineTo(137, 154); sg.fill();
    sg.fillStyle = '#fff'; sg.font = '700 15px system-ui'; sg.fillText('LUMEN NAV', 10, 20);
    const st = new THREE.CanvasTexture(sc); st.colorSpace = THREE.SRGBColorSpace;
    this.screen = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.15), new THREE.MeshBasicMaterial({ map: st, toneMapped: false })); this.screen.rotation.set(0.25, Math.PI, 0); D.add(this.screen);
    this.screenBezel = box(D, soft, 0.27, 0.18, 0.02, 0, 0, 0, 0.25);
    this.vents = [box(D, chrome, 0.16, 0.05, 0.02, 0, 0, 0, 0.18), box(D, chrome, 0.16, 0.05, 0.02, 0, 0, 0, 0.18)];
    // --- steering wheel (group origin = hub, axis = local z towards the driver)
    const W = this.wheel = new THREE.Group(); this.root.add(W);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.175, 0.017, 10, 36), soft); W.add(rim);
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.06, 0.04, 20), trim); hub.rotation.x = Math.PI / 2; W.add(hub);
    box(W, trim, 0.34, 0.026, 0.02, 0, 0, -0.005); box(W, trim, 0.026, 0.17, 0.02, 0, -0.09, -0.005);
    box(W, chrome, 0.05, 0.05, 0.012, 0, 0, 0.022);
    // the driver's hands at ten and two (sleeve, wrist, a fist round the rim)
    this.hands = [-1, 1].map((s) => { const h = new THREE.Group(); W.add(h); h.position.set(s * 0.152, 0.088, 0.012);
      const fist = new THREE.Mesh(new THREE.SphereGeometry(0.043, 14, 10), skin); fist.scale.set(1.05, 0.9, 0.8); h.add(fist);
      const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.012, 0.04, 4, 8), skin); thumb.position.set(-s * 0.03, 0.02, 0.03); thumb.rotation.z = s * 0.7; h.add(thumb);
      const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.046, 0.42, 12), sleeve); arm.geometry.translate(0, -0.21, 0); arm.rotation.set(-1.25, 0, s * 0.22); arm.position.set(s * 0.012, -0.012, 0.03); h.add(arm);
      const cuff = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.03, 12), skin); cuff.rotation.copy(arm.rotation); cuff.position.copy(arm.position); h.add(cuff);
      return h; });
    this.column = box(this.root, soft, 0.07, 0.07, 0.3, 0, 0, 0);
    // --- the cabin round you
    const C = this.cabin = new THREE.Group(); this.root.add(C);
    this.pillars = [-1, 1].map(() => box(C, soft, 0.07, 0.75, 0.09, 0, 0, 0));
    this.header = box(C, soft, 1.5, 0.05, 0.14, 0, 0, 0);
    this.roof = box(C, std(0x2b2c2f, 0.95), 1.5, 0.03, 1.6, 0, 0, 0);
    this.doors = [-1, 1].map(() => box(C, trim, 0.06, 0.34, 1.5, 0, 0, 0));
    this.sills = [-1, 1].map(() => box(C, stitch, 0.09, 0.04, 1.3, 0, 0, 0));
    this.mirror = box(C, std(0x101216, 0.3, 0.6), 0.2, 0.06, 0.03, 0, 0, 0);
    // the bonnet seen over the dash, in the car's own paint (the car's outside model is not drawn from the inside: its cabin is a dark shell)
    this.hoodMat = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.28, metalness: 0.55, clearcoat: 1, clearcoatRoughness: 0.08 });
    { const g = new THREE.BoxGeometry(1, 1, 1, 6, 1, 6), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i); p.setY(i, p.getY(i) - (x * x) * 0.5 - Math.max(0, z) ** 2 * 0.9); p.setX(i, x * (1 - Math.max(0, z) * 0.35)); } g.computeVertexNormals(); this.bonnet = new THREE.Mesh(g, this.hoodMat); this.root.add(this.bonnet); }
    this.root.traverse((o) => { if (o.isMesh) { o.frustumCulled = false; o.userData.noAO = true; } });
  }
  // fit the cockpit to a vehicle: everything is placed from the driver's seat and the body's own measurements
  fit(v) {
    const s = v.seat, P = v.spec && v.spec.P, car = v.kind === 'car', bike = car && v.spec.bike, air = v.kind === 'heli' || v.kind === 'plane', boat = v.kind === 'boat';
    this.kind = bike ? 'bike' : air ? 'air' : boat ? 'boat' : 'car';
    const W = P ? P.W : Math.min(v.wid || 1.8, 2.4), hw = W / 2 - 0.1, sx = s.x; let roofY = P ? P.roofY - 0.06 : s.y + 1.02;
    this.eye = bike ? new V3(0, s.y + 0.72, s.z + 0.12) : new V3(sx, Math.min(s.y + 0.72, roofY - 0.13), s.z + 0.27);   // ahead of the model's own head rest
    const show = (o, on) => { o.visible = on; };
    roofY = this.eye.y + 0.3;   // head room is the same in every car, so the windscreen always frames the road
    if (bike) this.hideOuter = false, this.bonnet.visible = false;
    show(this.dash, !bike); show(this.wheel, !bike); show(this.column, !bike); show(this.cabin, car && !bike || air);
    if (bike) return;
    const dz = this.eye.z + 0.1, dy = this.eye.y - 0.74;   // dash origin: hung from the eye line, so every car frames the same
    this.dash.position.set(0, dy, dz);
    const dw = boat ? 1.5 : air ? 1.7 : W - 0.16;
    this.dashTop.scale.x = dw / 1.6; this.dashFace.scale.x = dw / 1.6;
    this.hood.position.x = sx; this.cluster.position.x = sx;
    const cxm = air ? sx : boat ? sx + 0.42 : 0;
    this.screen.position.set(cxm + (air ? 0.4 : 0), 0.3, 0.585); this.screenBezel.position.set(this.screen.position.x, 0.3, 0.6);
    this.vents[0].position.set(-hw + 0.14, 0.33, 0.58); this.vents[1].position.set(hw - 0.14, 0.33, 0.58);
    // wheel: tilted towards the driver; a helm on boats stands more upright; aircraft keep a small yoke
    this.wheelPos = new V3(sx, dy + 0.44, dz + 0.42); this.wheelTilt = boat ? -0.25 : -0.42;
    this.wheel.scale.setScalar(air ? 0.8 : boat ? 1.1 : 1);
    this.column.position.set(sx, dy + 0.4, dz + 0.56); this.column.rotation.x = 0.42;
    // cabin
    const py = dy + 0.5, pz = dz + 0.86;
    this.pillars.forEach((p, i) => { const k = i ? 1 : -1; p.position.set(k * (hw + 0.02), (py + roofY) / 2 + 0.02, pz - 0.2); p.scale.y = (roofY - py + 0.1) / 0.75 * 1.2; p.rotation.set(0.55, 0, -k * 0.12); });
    this.header.position.set(0, roofY, dz + 0.42); this.header.scale.x = W / 1.5;
    this.roof.position.set(0, roofY + 0.03, dz - 0.35); this.roof.scale.x = W / 1.5;
    this.doors.forEach((d, i) => { const k = i ? 1 : -1; d.position.set(k * (hw + 0.07), dy + 0.25, dz + 0.05); });
    this.sills.forEach((d, i) => { const k = i ? 1 : -1; d.position.set(k * (hw + 0.04), dy + 0.43, dz + 0.05); });
    this.mirror.position.set(0, roofY - 0.1, dz + 0.4);
    // bonnet: from the foot of the windscreen to the nose
    const nose = (v.len || 4.4) / 2, b0 = dz + 1.02, bl = Math.max(0.5, nose - b0), hy = P && P.hoodY ? P.hoodY : dy + 0.5;
    this.bonnet.visible = car || air; this.bonnet.position.set(0, Math.min(hy, this.eye.y - 0.2) - 0.07, b0 + bl / 2); this.bonnet.scale.set(air ? 1.2 : W - 0.05, 0.16, bl);
    this.hoodMat.color.copy(v.tint || new THREE.Color(0x888888));
    this.hideOuter = car || air;
    show(this.roof, !boat && !(P && P.open)); show(this.header, !boat); this.pillars.forEach((p) => show(p, !boat)); show(this.mirror, car);
  }
  enter(v) { if (this.v === v) return; this.leave(); this.v = v; this.fit(v); // hide only the vehicle's own meshes, and remember exactly which: people sitting in it are children of v.obj too, and a driver who has
    // already stepped out when leave() runs must not be left on the hidden layer (that made the hero invisible after a first-person drive)
    this.hid = []; if (this.hideOuter) for (const c of v.obj.children) { if (c.userData.character || c.isBone || c.isSkinnedMesh) continue; c.traverse((m) => { m.layers.set(1); this.hid.push(m); }); } v.obj.add(this.root); this.root.visible = true; this.look.yaw = this.look.pitch = 0; this.gaugeT = 1; }
  leave() { if (!this.v) return; this.v.obj.remove(this.root); for (const m of this.hid || []) m.layers.set(0); this.hid = []; this.scene.add(this.root); this.root.visible = false; this.v = null; }
  // per frame: wheel, gauges and the camera (returns the field of view to use)
  update(dt, cam, look, night) {
    const v = this.v; if (!v) return 62;
    // look around with the mouse; the view settles forward again after a moment
    const L = this.look; L.idle = Math.abs(look.x) + Math.abs(look.y) > 0.0005 ? 0 : L.idle + dt;
    L.yaw = clamp(L.yaw - look.x, -2.3, 2.3); L.pitch = clamp(L.pitch + look.y, -0.7, 0.6);
    if (L.idle > 1.6) { L.yaw = damp(L.yaw, 0, 2.5, dt); L.pitch = damp(L.pitch, 0, 2.5, dt); }
    if (this.kind !== 'bike') {
      const steer = v.kind === 'car' || v.kind === 'boat' ? (v.steer || 0) : 0;
      this.wheelA = damp(this.wheelA, -steer * (v.kind === 'boat' ? 3 : 7.5), 14, dt);
      this.wheel.position.copy(this.wheelPos); this.wheel.rotation.set(this.wheelTilt, Math.PI, 0); this.wheel.rotateZ(this.wheelA);
      // hands stay on the rim through small turns and shuffle back towards ten and two on big ones
      this.hands.forEach((h) => { h.visible = true; });
      if ((this.gaugeT += dt) > 0.12) { this.gaugeT = 0; this.drawGauges(v, night); }
    }
    v.obj.updateMatrixWorld(true);
    // a little life: the head sways against the turn and nods under braking
    const lat = clamp((v.steer || 0) * Math.abs(v.speed || 0) * 0.004, -0.05, 0.05);
    cam.position.copy(v.obj.localToWorld(this.eye.clone().add(new V3(lat, 0, 0))));
    const q = new THREE.Quaternion(); v.obj.getWorldQuaternion(q);
    cam.quaternion.copy(q).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(-L.pitch * 0.9, Math.PI + L.yaw, 0, 'YXZ')));
    return 74 + clamp(Math.abs(v.speed || 0) / 7, 0, 10);
  }
  drawGauges(v, night) {
    const g = this.g, W = 512, H = 192, top = (v.spec && v.spec.top) || 60, sp = Math.abs(v.speed || 0), kmh = Math.round(sp * 3.6);
    g.fillStyle = '#05070b'; g.fillRect(0, 0, W, H);
    const dial = (cx, val, max, label, col, unit) => {
      g.lineWidth = 7; g.strokeStyle = '#1b2230'; g.beginPath(); g.arc(cx, 104, 74, Math.PI * 0.8, Math.PI * 2.2); g.stroke();
      g.strokeStyle = col; g.beginPath(); g.arc(cx, 104, 74, Math.PI * 0.8, Math.PI * (0.8 + 1.4 * clamp(val / max, 0, 1))); g.stroke();
      g.fillStyle = '#8fa3bf'; g.font = '600 12px system-ui'; g.textAlign = 'center';
      for (let i = 0; i <= 6; i++) { const a = Math.PI * (0.8 + 1.4 * i / 6); g.fillText(String(Math.round(max * i / 6)), cx + Math.cos(a) * 54, 108 + Math.sin(a) * 54); }
      const a = Math.PI * (0.8 + 1.4 * clamp(val / max, 0, 1)); g.strokeStyle = '#ff5a4d'; g.lineWidth = 3; g.beginPath(); g.moveTo(cx, 104); g.lineTo(cx + Math.cos(a) * 66, 104 + Math.sin(a) * 66); g.stroke();
      g.fillStyle = '#e9eef6'; g.font = '800 24px system-ui'; g.fillText(label, cx, 150); g.fillStyle = '#8fa3bf'; g.font = '600 11px system-ui'; g.fillText(unit, cx, 166);
    };
    const maxK = Math.ceil(top * 3.6 / 60) * 60 + 60, gears = 6, gk = clamp(sp / top, 0, 0.999) * gears, gear = v.speed < -0.5 ? 'R' : sp < 0.3 ? 'N' : String(Math.floor(gk) + 1), rev = sp < 0.3 ? 0.9 : 1.6 + (gk % 1) * 5.2;
    dial(112, kmh, maxK, String(kmh), '#7fe3ff', 'km/h'); dial(400, rev, 8, rev.toFixed(1), '#ffd79a', 'x1000 rpm');
    g.fillStyle = '#e9eef6'; g.font = '900 54px system-ui'; g.textAlign = 'center'; g.fillText(gear, 256, 112);
    g.font = '600 12px system-ui'; g.fillStyle = '#8fa3bf'; g.fillText('GEAR', 256, 132);
    g.fillStyle = '#1b2230'; g.fillRect(206, 150, 100, 8); g.fillStyle = v.nitro > 0.2 ? '#7dff9a' : '#ffb347'; g.fillRect(206, 150, 100 * clamp(v.nitro ?? 0.7, 0, 1), 8); g.fillStyle = '#8fa3bf'; g.fillText(v.nitro !== undefined ? 'NITRO' : 'FUEL', 256, 174);
    if (night > 0.4) { g.fillStyle = '#69f0ae'; g.fillText('LIGHTS', 256, 30); }
    this.tex.needsUpdate = true;
  }
}
