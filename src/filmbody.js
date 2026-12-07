// Film-quality bodies: the characters made in Blender for the owner's films (MakeHuman / MPFB bodies with sculpted faces,
// their own clothes, hair and skin), converted for the game by tools/forge (baked textures, hair as ribbons, one .glb).
// A film body does not replace the animation system. The hero's Rocketbox avatar (avatars.js) keeps doing all the moving
// (mocap walk and run, every procedural pose, weapon holds) as an unseen "driver"; each frame the film body copies the
// driver's bones through a rest-pose alignment, the same way the driver copies the procedural skeleton.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { assetURL } from './textures.js';

// our bone -> [driver bone (3ds Max biped), film bone (MakeHuman default rig; GLTFLoader drops the dots from the names)]
const PAIR = {
  hips: ['Bip01_Pelvis', 'root'], spine: ['Bip01_Spine', 'spine05'], chest: ['Bip01_Spine2', 'spine02'], neck: ['Bip01_Neck', 'neck01'], head: ['Bip01_Head', 'head'],
  shL: ['Bip01_L_Clavicle', 'clavicleL'], armL: ['Bip01_L_UpperArm', 'upperarm01L'], foreL: ['Bip01_L_Forearm', 'lowerarm01L'], handL: ['Bip01_L_Hand', 'wristL'],
  shR: ['Bip01_R_Clavicle', 'clavicleR'], armR: ['Bip01_R_UpperArm', 'upperarm01R'], foreR: ['Bip01_R_Forearm', 'lowerarm01R'], handR: ['Bip01_R_Hand', 'wristR'],
  thighL: ['Bip01_L_Thigh', 'upperleg01L'], shinL: ['Bip01_L_Calf', 'lowerleg01L'], footL: ['Bip01_L_Foot', 'footL'],
  thighR: ['Bip01_R_Thigh', 'upperleg01R'], shinR: ['Bip01_R_Calf', 'lowerleg01R'], footR: ['Bip01_R_Foot', 'footR'],
};
const CHILD = { armL: 'foreL', foreL: 'handL', armR: 'foreR', foreR: 'handR', thighL: 'shinL', shinL: 'footL', thighR: 'shinR', shinR: 'footR', shL: 'armL', shR: 'armR' };
const ORDER = ['hips', 'spine', 'chest', 'neck', 'head', 'shL', 'armL', 'foreL', 'handL', 'shR', 'armR', 'foreR', 'handR', 'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR'];
const cache = new Map();
export function loadFilmBody(name) {
  if (!cache.has(name)) cache.set(name, new Promise((ok, no) => new GLTFLoader().load(assetURL(`assets/avatars/${name}/model.glb`), (g) => ok(g.scene), undefined, no)));
  return cache.get(name);
}
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();

export class FilmBody {
  // scene: the loaded .glb; driver: a calibrated Avatar; height: the hero's height in metres (to the top of the head, hair not counted)
  constructor(scene, driver, height = 1.78) {
    this.obj = scene; this.driver = driver; this.ok = false;
    const bones = this.bones = {}; let bodyMesh = null;
    scene.traverse((o) => {
      if (o.isBone) bones[o.name] = o;
      if (!o.isMesh) return;
      o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
      const m = o.material, n = m.name || '';
      if (/_ALPHA$/.test(n)) { m.transparent = false; m.alphaTest = /Hair/.test(n) ? 0.3 : 0.42; m.side = THREE.DoubleSide; m.depthWrite = true; m.alphaToCoverage = true; if (/Hair/.test(n)) { m.roughness = 0.6; m.shadowSide = THREE.DoubleSide; } }
      if (/Skin/.test(n)) { bodyMesh = o;
        // a touch of warmth where light would travel under the skin (the game has no subsurface pass)
        m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vec3(0.05, 0.018, 0.012);'); }; }
      for (const k of ['map', 'normalMap', 'roughnessMap']) if (m[k]) m[k].anisotropy = 4;
    });
    if (!bodyMesh || !ORDER.every((b) => bones[PAIR[b][1]] && driver.bones[PAIR[b][0]])) return;
    // the body without its hair, scaled to the hero's height, feet on the ground
    // (top = the skin's highest point, the crown; bottom = the lowest point of anything he wears: the skin under the shoes is cut away)
    scene.updateMatrixWorld(true); let top = -1e9, bot = 1e9;
    scene.traverse((o) => { if (!o.isMesh) return; o.geometry.computeBoundingBox(); const b = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld); bot = Math.min(bot, b.min.y); if (o === bodyMesh) top = b.max.y; });
    const k = height / (top - bot);
    scene.scale.multiplyScalar(k); scene.position.y -= bot * k;
    this.calibrate();
  }
  calibrate() {
    const D = this.driver, root = D.h.root, db = (b) => D.bones[PAIR[b][0]], fb = (b) => this.bones[PAIR[b][1]];
    root.add(this.obj); root.updateMatrixWorld(true);
    // the driver stands in its own rest pose here (calibrate() and attachMocap() leave it there): match every limb to it, direction by direction
    const q = Q(), pq = Q();
    for (const b of ORDER) {
      const c = CHILD[b]; if (!c) continue;
      const sd = db(c).getWorldPosition(V()).sub(db(b).getWorldPosition(V())).normalize(), td = fb(c).getWorldPosition(V()).sub(fb(b).getWorldPosition(V())).normalize();
      if (b === 'shL' || b === 'shR') continue;                 // shoulders keep the film body's own set
      const nw = q.setFromUnitVectors(td, sd).clone().multiply(fb(b).getWorldQuaternion(Q()));
      fb(b).parent.getWorldQuaternion(pq); fb(b).quaternion.copy(pq.invert().multiply(nw)); fb(b).updateMatrixWorld(true);
    }
    const rootInv = root.getWorldQuaternion(Q()).invert();
    this.d0 = {}; this.f0 = {};
    for (const b of ORDER) { this.d0[b] = rootInv.clone().multiply(db(b).getWorldQuaternion(Q())).invert(); this.f0[b] = rootInv.clone().multiply(fb(b).getWorldQuaternion(Q())); }
    this.dPel = root.worldToLocal(db('hips').getWorldPosition(V())); this.fPel = root.worldToLocal(fb('hips').getWorldPosition(V()));
    this.legK = this.fPel.y / Math.max(0.1, this.dPel.y);
    // feet: how high the lower foot stands at rest, on both skeletons (follow() keeps the film body's feet where the driver's are)
    const low = (B, l, r) => Math.min(root.worldToLocal(B[l].getWorldPosition(V())).y, root.worldToLocal(B[r].getWorldPosition(V())).y);
    this.low = low; this.dFoot = low(D.bones, 'Bip01_L_Foot', 'Bip01_R_Foot'); this.fFoot = low(this.bones, 'footL', 'footR');
    // fingers: MakeHuman's rest hand is flat. Each finger joint gets the axis it curls about (towards the palm, the side the thumb is on),
    // kept in the joint's own frame, so follow() can close the hand: relaxed when empty, a grip around a weapon.
    this.fingers = [];
    for (const side of ['L', 'R']) {
      const B = this.bones, wr = B['wrist' + side], th = B['finger1-3' + side], k2 = B['finger2-1' + side], k3 = B['finger3-1' + side], k5 = B['finger5-1' + side]; if (!wr || !th || !k2 || !k3 || !k5) continue;
      const w0 = wr.getWorldPosition(V()), nrm = k3.getWorldPosition(V()).sub(w0).cross(k5.getWorldPosition(V()).sub(k2.getWorldPosition(V()))).normalize();
      if (nrm.dot(th.getWorldPosition(V()).sub(w0)) < 0) nrm.negate();
      for (let f = 2; f <= 5; f++) for (let j = 1; j <= 3; j++) {
        const b = B[`finger${f}-${j}${side}`], c = b && b.children.find((x) => x.isBone); if (!b) continue;
        const dir = c ? c.getWorldPosition(V()).sub(b.getWorldPosition(V())).normalize() : nrm.clone().cross(new THREE.Vector3(0, 1, 0)).normalize();
        const ax = dir.clone().cross(nrm).normalize().applyQuaternion(b.getWorldQuaternion(Q()).invert());
        this.fingers.push({ b, rest: b.quaternion.clone(), ax, side, j, f });
      }
    }
    this.gripR = 0; this.gripL = 0;
    // the driver's own body is no longer drawn; its skeleton (and what it carries) lives on
    D.obj.traverse((o) => { if (o.isMesh) { o.visible = false; o.castShadow = false; } });
    this.ok = true; this.follow();
  }
  // per frame, after the driver has its final pose (mocap, procedural pose, weapon hold)
  // gripR / gripL: 0 = empty hand (fingers relaxed), 1 = closed around a grip
  follow(gripR = 0, gripL = 0, dt = 1 / 60) {
    if (!this.ok) return;
    const D = this.driver, root = D.h.root; this.obj.visible = D.obj.visible; if (!this.obj.visible) return;
    root.updateMatrixWorld(true);
    const rootInv = root.getWorldQuaternion(Q()).invert(), q = Q(), pq = Q(), v = V();
    for (const b of ORDER) {
      const d = D.bones[PAIR[b][0]], f = this.bones[PAIR[b][1]];
      if (b === 'hips') {   // where the hips are: the driver's hip travel from rest, in the film body's own leg length
        const p = root.worldToLocal(d.getWorldPosition(v)).sub(this.dPel).multiplyScalar(this.legK).add(this.fPel);
        f.parent.worldToLocal(root.localToWorld(p)); f.position.copy(p);
      }
      const now = rootInv.clone().multiply(d.getWorldQuaternion(q)).multiply(this.d0[b]).multiply(this.f0[b]);
      f.parent.getWorldQuaternion(pq); f.quaternion.copy(rootInv.clone().multiply(pq).invert().multiply(now)); f.updateMatrixWorld(true);
    }
    // feet on the ground exactly as the driver's are (the two bodies have different legs)
    { const dy = (this.low(D.bones, 'Bip01_L_Foot', 'Bip01_R_Foot') - this.dFoot) - (this.low(this.bones, 'footL', 'footR') - this.fFoot);
      if (Math.abs(dy) > 1e-4) { const h = this.bones.root, p = root.worldToLocal(h.getWorldPosition(v)); p.y += dy; h.parent.worldToLocal(root.localToWorld(p)); h.position.copy(p); } }
    // hands
    const k = 1 - Math.exp(-14 * dt); this.gripR += (gripR - this.gripR) * k; this.gripL += (gripL - this.gripL) * k;
    for (const F of this.fingers) {
      const g = F.side === 'R' ? this.gripR : this.gripL, little = (F.f - 2) * 0.05;
      const ang = (F.j === 1 ? 0.24 + little : F.j === 2 ? 0.34 + little : 0.22) * (1 - g) + (F.j === 1 ? 0.95 : F.j === 2 ? 1.25 : 0.7) * g;
      F.b.quaternion.copy(F.rest).multiply(q.setFromAxisAngle(F.ax, ang));
    }
  }
}
