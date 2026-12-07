// DOM user interface: title, loading, HUD, minimap, big map (fast travel), menus, touch controls.
import { requestRefresh } from './perf.js';
import { UPSCALE_NAMES } from './upscale.js';
import { touchApi, input } from './input.js';
import { audio } from './audio.js';

const $ = (tag, attrs = {}, parent) => { const e = document.createElement(tag); for (const k in attrs) { if (k === 'text') e.textContent = attrs[k]; else if (k === 'html') e.innerHTML = attrs[k]; else if (k === 'style') e.style.cssText = attrs[k]; else e.setAttribute(k, attrs[k]); } if (parent) parent.appendChild(e); return e; };
const TIPS = ['Chai is how Vikas unwinds: make a cup at any stall or home kitchen to heal and stay relaxed for a while.', 'Hold WEB in the air to swing between buildings and trees.', 'Climb any wall: run into it and keep pushing, or jump onto it.', 'Jump off the Lumen Spire and open your parachute with CHUTE.', 'Bosses are marked ☠ on the map — tap one on the map, or use Menu → Bosses → FIGHT.', 'Palm Estates is full of mansions you can walk into.', 'Kaala Naag sleeps beneath Naag Sarovar on the plateau…', 'Fighter jets wait at Lumen International Airport. Missiles lock on to big targets.', 'Horses graze on Palm Shore beach and at the Jungle Camp.', 'Monsoon brings storms; winter brings fog and mustard fields.'];
// the keys for each activity (keyboard and mouse). A third entry is a condition: the row shows only when it is true.
const GUIDES = {
  foot: ['ON FOOT', [['W A S D', 'Move'], ['Mouse', 'Look around'], ['Shift', 'Sprint (tap: dodge roll)'], ['Space', 'Jump · hold in the air to glide'], ['LMB', 'Punch / fire (hold)'], ['RMB', 'Aim'], ['R', 'Reload (gun in hand)'], ['Tab', 'Next weapon (1 2 3 4 pick)'], ['E', 'Kick'], ['R', 'Web swing', 'web'], ['F', 'Enter car / talk / use'], ['M', 'Map'], ['Esc', 'Menu']]],
  car: ['DRIVING', [['W', 'Accelerate'], ['S', 'Brake, then reverse'], ['A D', 'Steer'], ['Space', 'Handbrake: hold in a turn to drift'], ['Shift', 'Nitro boost', 'nitro'], ['B', 'Brake only (no reverse)'], ['H', 'Horn'], ['V', 'Change view'], ['F', 'Get out']]],
  bike: ['RIDING', [['W', 'Accelerate'], ['S', 'Brake, then reverse'], ['A D', 'Steer (the bike leans by itself)'], ['Space', 'Rear brake: slide the back wheel'], ['Shift', 'Nitro boost', 'nitro'], ['H', 'Horn'], ['F', 'Get off']]],
  boat: ['BOAT', [['W S', 'Throttle forward / back'], ['A D', 'Steer'], ['F', 'Leave the boat']]],
  heli: ['HELICOPTER', [['Space', 'Climb'], ['C / Shift', 'Descend'], ['W A S D', 'Fly forward, back, sideways'], ['Z Y', 'Turn left / right'], ['LMB', 'Guns'], ['F', 'Get out (on the ground)']]],
  plane: ['AIRCRAFT', [['Space', 'Throttle up'], ['C', 'Throttle down (air brake)'], ['W S', 'Nose down / up'], ['A D', 'Roll left / right'], ['Z Y', 'Rudder'], ['Shift', 'Afterburner at full throttle', 'fighter'], ['LMB', 'Guns', 'fighter'], ['E', 'Missile', 'fighter'], ['F', 'Get out (on the ground)']]],
  horse: ['HORSE', [['W A S D', 'Ride'], ['Shift', 'Gallop'], ['Space', 'Jump'], ['F', 'Dismount']]],
  swing: ['WEB SWING', [['R', 'Hold to swing · let go to launch'], ['W A S D', 'Steer the swing'], ['Space', 'Let go and jump higher'], ['Shift', 'Pull in: swing faster']]],
  fly: ['FLYING', [['W A S D', 'Fly'], ['Space', 'Up'], ['C', 'Down'], ['Shift', 'Fast'], ['F', 'Land']]],
  swim: ['SWIMMING', [['W A S D', 'Swim'], ['C', 'Dive'], ['Space', 'Surface'], ['Shift', 'Fast stroke']]],
};
export class HUD {
  constructor(game) {
    this.game = game; this.root = $('div', { id: 'hud', class: 'ui' }, document.body); this.root.style.display = 'none';
    const tl = $('div', { id: 'topl' }, this.root);
    this.ports = ['Vikas', 'Mira · friend', 'Arjun · friend'].map((n, i) => { const p = $('div', { class: 'port' + (i === 0 ? ' on' : ' friend') }, tl); $('b', { text: n.toUpperCase() }, p); const hp = $('div', { class: 'hp' }, p); const bar = $('div', {}, hp); const ar = $('div', { class: 'hp ar' }, p); const abar = $('div', { style: 'width:0%' }, ar); return { p, bar, abar }; });
    const tr = $('div', { id: 'topr' }, this.root);
    this.clock = $('div', { id: 'clock' }, tr); this.season = $('div', { id: 'season' }, tr); this.money = $('div', { id: 'money' }, tr); this.starsEl = $('div', { id: 'stars' }, tr); this.weapon = $('div', { id: 'weapon' }, tr);
    this.mm = $('div', { id: 'minimap' }, this.root); this.mmc = $('canvas', { width: 256, height: 256 }, this.mm); this.mmx = this.mmc.getContext('2d');
    this.mm.onclick = () => this.openMap();
    const mb = $('div', { id: 'mapbtn', text: 'MAP' }, this.root); mb.onclick = () => this.openMap();
    this.promptEl = $('div', { id: 'prompt' }, this.root); this.promptEl.onclick = () => { touchApi.down('interact'); setTimeout(() => touchApi.up('interact'), 80); };
    this.obj = $('div', { id: 'objective' }, this.root); this.sub = $('div', { id: 'subtitle' }, this.root); this.toastEl = $('div', { id: 'toast' }, this.root);
    this.speedo = $('div', { id: 'speedo' }, this.root); this.cross = $('div', { id: 'cross' }, this.root); this.cross.innerHTML = '<i class="d"></i><i class="l"></i><i class="r"></i><i class="t"></i><i class="b"></i><b></b><u></u><s>RELOADING</s>'; this.hitEl = this.cross.querySelector('b'); this.relEl = this.cross.querySelector('u'); this.relTx = this.cross.querySelector('s');
    // controls guide: a card of the keys for what you are doing now (on foot, driving, flying, swinging ...). It appears
    // whenever that changes and fades after a while; K pins it open or hides it.
    this.guideEl = $('div', { id: 'guide' }, this.root); this.guideHint = $('div', { id: 'guidehint', html: '<kbd>K</kbd>controls' }, this.root);
    this.guideMode = ''; this.guideT = 0; this.guidePin = false; try { this.guidePin = localStorage.getItem('lumencity.guide') === '1'; } catch (e) {}
    addEventListener('keydown', (e) => { if (e.code === 'KeyK' && !(e.target && e.target.tagName === 'INPUT')) { const open = this.guidePin || this.guideT > 0; this.guidePin = !open; this.guideT = 0; this.guideSig = ''; try { localStorage.setItem('lumencity.guide', this.guidePin ? '1' : '0'); } catch (err) {} } });
    this.bossEl = $('div', { id: 'boss', html: '<span></span><div class="hp"><div></div></div>' }, this.root);
    this.fps = $('div', { id: 'fps' }, this.root);
    const pb = $('div', { id: 'pausebtn', text: '❚❚' }, this.root); pb.onclick = () => this.openMenu();
    this.flash = $('div', { id: 'flash' }, document.body);
    this.buildTouch(); this.buildMenu(); this.buildMap(); this.buildHelp();
    this.mmT = 0; this.toastT = 0;
  }
  // ---------- title & loading ----------
  title(opts, onPlay) {
    // The start screen: a living night skyline behind a side menu. Arrow keys / W S move, Enter picks; everything also works by mouse and touch.
    const t = $('div', { id: 'title' }, document.body);
    const cv = $('canvas', { id: 'titlebg' }, t), g = cv.getContext('2d');
    const rnd = (a) => { const v = Math.sin(a * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };
    let alive = true, W = 0, H = 0;
    const size = () => { const d = Math.min(2, devicePixelRatio || 1); W = cv.width = Math.round(innerWidth * d); H = cv.height = Math.round(innerHeight * d); };
    size(); addEventListener('resize', size);
    const layers = [0, 1, 2].map((L) => { const out = []; let x = -0.02; while (x < 1.02) { const w = 0.012 + rnd(x * 91 + L * 7) * (0.03 - L * 0.006), h = (0.1 + rnd(x * 57 + L * 13) ** 1.6 * (0.42 - L * 0.07)) * (1 - L * 0.12) * (0.55 + 0.9 * Math.exp(-(((x - 0.62) / 0.3) ** 2))); out.push({ x, w, h, s: rnd(x * 33 + L), spire: rnd(x * 71 + L * 3) > 0.8 }); x += w + 0.002 + rnd(x * 19 + L) * 0.006; } return out; });
    const draw = (ms) => {
      if (!alive) return; const T = ms / 1000, hz = H * 0.66;
      const sky = g.createLinearGradient(0, 0, 0, hz); sky.addColorStop(0, '#03050d'); sky.addColorStop(0.55, '#0b1730'); sky.addColorStop(0.85, '#2a2350'); sky.addColorStop(1, '#6a3a5a');
      g.fillStyle = sky; g.fillRect(0, 0, W, hz + 2);
      for (let i = 0; i < 140; i++) { const x = rnd(i * 3.1) * W, y = rnd(i * 7.7) ** 1.5 * hz * 0.8; g.globalAlpha = (0.25 + 0.6 * rnd(i * 1.3)) * (0.7 + 0.3 * Math.sin(T * (0.5 + rnd(i)) + i)); g.fillStyle = '#fff'; g.fillRect(x, y, 1.5, 1.5); }
      g.globalAlpha = 1;
      { const mx = W * 0.9, my = hz * 0.2, mr = H * 0.045; const mg = g.createRadialGradient(mx, my, mr * 0.9, mx, my, mr * 6); mg.addColorStop(0, '#cfe0ff40'); mg.addColorStop(1, '#cfe0ff00'); g.fillStyle = mg; g.fillRect(mx - mr * 6, my - mr * 6, mr * 12, mr * 12); g.fillStyle = '#eef3ff'; g.beginPath(); g.arc(mx, my, mr, 0, 7); g.fill(); }
      for (let k = 0; k < 2; k++) { const bx = W * (0.58 + k * 0.16), a = -1.57 + Math.sin(T * 0.3 + k * 2.1) * 0.5; const lg = g.createLinearGradient(bx, hz, bx + Math.cos(a) * H, hz + Math.sin(a) * H); lg.addColorStop(0, '#bfe6ff30'); lg.addColorStop(1, '#bfe6ff00'); g.fillStyle = lg; g.beginPath(); g.moveTo(bx, hz); g.lineTo(bx + Math.cos(a - 0.035) * H, hz + Math.sin(a - 0.035) * H); g.lineTo(bx + Math.cos(a + 0.035) * H, hz + Math.sin(a + 0.035) * H); g.fill(); }
      for (let L = 2; L >= 0; L--) {
        const base = ['#0a0f1c', '#101a30', '#1b2748'][L];
        for (const b of layers[L]) {
          const x = b.x * W, w = b.w * W, h = b.h * H, y = hz - h;
          g.fillStyle = base; g.fillRect(x, y, w + 1, h + 2);
          if (b.spire) { g.fillRect(x + w * 0.46, y - h * 0.16, Math.max(1.5, w * 0.08), h * 0.16); if (Math.sin(T * 2 + b.s * 30) > 0.2) { g.fillStyle = '#ff3b30'; g.fillRect(x + w * 0.44, y - h * 0.17, Math.max(2, w * 0.12), Math.max(2, w * 0.12)); } }
          const cw = Math.max(3, W * 0.0036), ch = cw * 1.5, cols = Math.floor((w - cw) / (cw * 1.7)), rows = Math.floor((h - ch) / (ch * 1.6));
          for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const v = rnd(b.s * 91 + r * 13.7 + c * 7.3); if (v < 0.52 + L * 0.12) continue; const on = rnd(b.s * 17 + r * 3.1 + c * 5.9 + Math.floor(T * 0.12 + v * 9)) > 0.25; if (!on) continue;
            g.globalAlpha = (0.5 + 0.5 * v) * (L === 0 ? 1 : 0.6); g.fillStyle = v > 0.93 ? '#7fe3ff' : v > 0.86 ? '#ff7ad9' : '#ffd79a'; g.fillRect(x + cw * 0.8 + c * cw * 1.7, y + ch * 0.9 + r * ch * 1.6, cw, ch); }
          g.globalAlpha = 1;
          if (L === 0 && b.s > 0.72) { const hue = ['#00e5ff', '#ff3da5', '#ffb300'][Math.floor(b.s * 30) % 3]; g.fillStyle = hue; g.globalAlpha = 0.75 + 0.25 * Math.sin(T * 3 + b.s * 40); g.fillRect(x, y, w, Math.max(2, H * 0.004)); g.globalAlpha = 1; }
        }
      }
      // the bay: the skyline mirrored and broken by slow ripples
      const wg = g.createLinearGradient(0, hz, 0, H); wg.addColorStop(0, '#141a33'); wg.addColorStop(1, '#03040a'); g.fillStyle = wg; g.fillRect(0, hz, W, H - hz);
      for (let i = 0; i < 90; i++) { const x = rnd(i * 9.1) * W, y = hz + (rnd(i * 4.3) ** 1.4) * (H - hz), len = W * (0.01 + rnd(i * 2.2) * 0.05) * (1 + (y - hz) / (H - hz) * 2); g.globalAlpha = 0.1 + 0.25 * (0.5 + 0.5 * Math.sin(T * (0.6 + rnd(i * 5)) + i)); g.fillStyle = ['#ffd79a', '#7fe3ff', '#ff7ad9', '#ffffff'][i % 4]; g.fillRect(x + Math.sin(T * 0.5 + i) * 6, y, len, Math.max(1, H * 0.0016)); }
      g.globalAlpha = 1;
      const vg = g.createLinearGradient(0, 0, W * 0.62, 0); vg.addColorStop(0, '#02040bf2'); vg.addColorStop(0.55, '#02040b99'); vg.addColorStop(1, '#02040b00'); g.fillStyle = vg; g.fillRect(0, 0, W, H);
      requestAnimationFrame(draw);
    };
    requestAnimationFrame(draw);
    const col = $('div', { class: 'tcol' }, t);
    $('div', { class: 'tkick', text: 'AN OPEN-WORLD STORY' }, col);
    const h1 = $('h1', {}, col); h1.innerHTML = 'LUMEN<span>CITY</span>';
    $('div', { class: 'ttag', text: 'Eight million lights. One of them is yours.' }, col);
    // who is playing: the saved game in one line
    let sv = null; try { sv = JSON.parse(localStorage.getItem('lumencity.save') || 'null'); } catch (e) {}
    const card = $('div', { class: 'tcard' }, col);
    $('div', { class: 'tav', text: 'V' }, card);
    const ci = $('div', {}, card); $('b', { text: 'VIKAS' }, ci);
    $('small', { text: sv ? `$ ${Math.floor(sv.money || 0).toLocaleString('en-US')} · ${(sv.done || []).length} missions done · welcome back` : 'New in town · no saved game yet' }, ci);
    const menu = $('div', { class: 'tmenu' }, col), items = [];
    const item = (label, fn, sub) => { const b = $('button', { class: 'titem' }, menu); $('span', { text: label }, b); if (sub) $('small', { text: sub }, b); b.onclick = fn; b.onmouseenter = () => sel(items.indexOf(b)); items.push(b); return b; };
    let cur = 0; const sel = (i) => { cur = (i + items.length) % items.length; items.forEach((b, k) => b.classList.toggle('on', k === cur)); };
    const go = () => { alive = false; removeEventListener('resize', size); removeEventListener('keydown', key); t.remove(); onPlay(opts); };
    if (opts.hasSave) item('CONTINUE', go, 'Pick up where you left off');
    item(opts.hasSave ? 'NEW GAME' : 'START', () => { if (opts.hasSave) opts.newGame = true; go(); }, opts.hasSave ? 'Start the story again' : 'Begin your story in Lumen City');
    const panel = $('div', { class: 'tpanel' }, col); let open = '';
    const chips = (row, list, curK, cb) => { const els = list.map(([k, label]) => { const b = $('button', { class: 'btn alt' + (k === curK ? ' on' : ''), text: label }, row); b.onclick = () => { els.forEach((e) => e.classList.remove('on')); b.classList.add('on'); cb(k); }; return b; }); };
    const show = (name, build) => { panel.innerHTML = ''; if (open === name) { open = ''; panel.style.display = 'none'; return; } open = name; panel.style.display = 'block'; build(); };
    item('GRAPHICS', () => show('gfx', () => { $('div', { class: 'lbl', text: 'QUALITY' }, panel); chips($('div', { class: 'row' }, panel), [['low', 'Low'], ['mobile', 'Mobile'], ['high', 'High'], ['ultra', 'Ultra']], opts.preset, (k) => (opts.preset = k));
      $('div', { class: 'lbl', text: 'PEOPLE IN THE CITY' }, panel); chips($('div', { class: 'row' }, panel), [[50000, '50,000'], [100000, '100,000'], [200000, '200,000'], [300000, '300,000']], opts.crowd, (k) => (opts.crowd = k)); }), 'Quality and crowd size');
    item('CONTROLS', () => this.showHelp(true), 'Keys, mouse and touch');
    if (opts.platformLabel === 'Desktop') item('QUIT', () => window.close(), 'Back to the desktop');
    sel(0);
    const key = (e) => { if (!alive || document.getElementById('help')) return; if (e.code === 'ArrowDown' || e.code === 'KeyS') sel(cur + 1); else if (e.code === 'ArrowUp' || e.code === 'KeyW') sel(cur - 1); else if (e.code === 'Enter' || e.code === 'Space') items[cur].click(); };
    addEventListener('keydown', key);
    $('div', { class: 'foot', text: `v${opts.version} · ${opts.platformLabel} · ↑ ↓ choose · Enter select` }, t);
    this.titleEl = t;
  }

  loading(show) {
    if (!this.loadEl) { this.loadEl = $('div', { id: 'loading' }, document.body); $('div', { class: 'msg' }, this.loadEl); $('div', { class: 'bar', html: '<div></div>' }, this.loadEl); $('div', { class: 'tip' }, this.loadEl); }
    this.loadEl.style.display = show ? 'flex' : 'none';
    if (show) this.loadEl.querySelector('.tip').textContent = 'TIP: ' + TIPS[Math.floor(Math.random() * TIPS.length)];
  }
  progress(msg, p) { if (!this.loadEl) return; this.loadEl.querySelector('.msg').textContent = msg; this.loadEl.querySelector('.bar div').style.width = Math.round(p * 100) + '%'; }
  show() { this.root.style.display = 'block'; }
  // ---------- touch controls ----------
  buildTouch() {
    const T = this.touch = $('div', { id: 'touch', class: 'ui' }, document.body);
    const stick = $('div', { id: 'stick', html: '<div></div>' }, T), knob = stick.firstChild;
    let sid = null, cx = 0, cy = 0; const R = 60;
    const move = (x, y) => { let dx = x - cx, dy = y - cy; const l = Math.hypot(dx, dy); if (l > R) { dx *= R / l; dy *= R / l; } knob.style.transform = `translate(${dx}px,${dy}px)`; touchApi.stick(dx / R, -dy / R); };
    stick.addEventListener('touchstart', (e) => { const t = e.changedTouches[0]; sid = t.identifier; const r = stick.getBoundingClientRect(); cx = r.left + r.width / 2; cy = r.top + r.height / 2; move(t.clientX, t.clientY); e.preventDefault(); e.stopPropagation(); }, { passive: false });
    stick.addEventListener('touchmove', (e) => { for (const t of e.changedTouches) if (t.identifier === sid) move(t.clientX, t.clientY); e.preventDefault(); e.stopPropagation(); }, { passive: false });
    const end = (e) => { for (const t of e.changedTouches) if (t.identifier === sid) { sid = null; knob.style.transform = ''; touchApi.stick(0, 0); } };
    stick.addEventListener('touchend', end); stick.addEventListener('touchcancel', end);
    // buttons: [id, label, action, right, bottom, big, toggle]
    const B = [
      ['atk', 'PUNCH', 'attack', 30, 40, 1], ['jump', 'JUMP', 'jump', 30, 140], ['kick', 'KICK', 'kick', 130, 30], ['sprint', 'SPRINT', 'sprint', 112, 118, 0, 1], ['web', 'WEB', 'web', 200, 70],
      ['aim', 'AIM', 'aim', 210, 160, 0, 1], ['roll', 'ROLL', 'roll', 285, 30], ['act', 'F', 'interact', 30, 225], ['gun', 'GUN', 'weapon', 200, 245],
      ['ctr', 'COUNTER', 'counter', 120, 250, 1], ['chute', 'CHUTE', 'chute', 290, 120], ['dive', 'DIVE ▼', 'down', 120, 40], ['up', 'UP ▲', 'jump', 30, 140], ['down', 'DOWN ▼', 'down', 120, 40], ['fire', 'FIRE', 'attack', 30, 40, 1], ['missile', 'MISSILE', 'kick', 130, 30], ['boost', 'BOOST', 'sprint', 112, 118],
      ['gas', 'GAS', 'gas', 30, 40, 1], ['brk', 'BRAKE', 'brake', 138, 32, 1], ['hand', 'DRIFT', 'jump', 30, 150], ['nitro', 'NITRO', 'sprint', 122, 140], ['exit', 'EXIT', 'interact', 30, 235], ['horn', 'HORN', 'horn', 214, 150], ['gallop', 'GALLOP', 'sprint', 30, 40, 1], ['cam', 'CAM', 'camera', 200, 245],
    ];
    this.tb = {};
    for (const [id, label, act, r, b, big, toggle] of B) {
      const el = $('div', { class: 'tb' + (big ? ' big' : '') + ' hide', text: label }, T); el.style.right = `calc(${r}px + env(safe-area-inset-right))`; el.style.bottom = b + 'px';
      el.addEventListener('touchstart', (e) => { e.preventDefault(); e.stopPropagation(); if (toggle) { touchApi.toggle(act); el.classList.toggle('on', input.held.has(act)); } else { touchApi.down(act); el.classList.add('on'); } }, { passive: false });
      el.addEventListener('touchend', (e) => { e.preventDefault(); if (!toggle) { touchApi.up(act); el.classList.remove('on'); } }, { passive: false });
      el.addEventListener('touchcancel', () => { if (!toggle) { touchApi.up(act); el.classList.remove('on'); } });
      this.tb[id] = el;
    }
    this.modeSets = {
      foot: ['atk', 'jump', 'kick', 'sprint', 'web', 'aim', 'roll', 'gun'], air: ['atk', 'jump', 'web', 'chute', 'gun'], fly: ['up', 'down', 'atk', 'boost', 'gun'], glide: ['chute', 'web'], chute: ['down'],
      swim: ['jump', 'sprint', 'dive'], dive: ['up', 'down', 'sprint'], car: ['gas', 'brk', 'hand', 'nitro', 'exit', 'horn', 'cam'], heli: ['up', 'down', 'fire', 'exit', 'cam'], plane: ['up', 'down', 'exit', 'boost', 'cam'], jet: ['up', 'down', 'fire', 'missile', 'boost', 'exit', 'cam'],
      horse: ['gallop', 'jump', 'exit', 'cam'], boat: ['gas', 'brk', 'exit', 'horn', 'cam'], busy: [], climb: ['jump', 'web', 'sprint'],
    };
    this.curMode = '';
  }
  showTouch(on) { this.touch.style.display = on ? 'block' : 'none'; this.touchOn = on; }
  // mode: foot | car | bike | boat | heli | plane | jet | horse | swing | air | fly | glide | chute | swim | dive | climb | busy
  guide(mode, o = {}) {
    if (this.touchOn) { this.guideEl.style.display = this.guideHint.style.display = 'none'; return; }     // touch buttons carry their own labels
    const G = GUIDES[mode] || GUIDES[{ air: 'foot', busy: 'foot', climb: 'foot', glide: 'foot', chute: 'foot', dive: 'swim', jet: 'plane' }[mode]] || GUIDES.foot;
    const sig = G[0] + (o.nitro ? 'n' : '') + (o.fighter ? 'f' : '') + (o.web ? 'w' : '');
    if (sig !== this.guideSig) {
      if (G[0] !== this.guideMode) { this.guideMode = G[0]; this.guideT = G[0] === 'ON FOOT' ? 14 : 18; }       // a new activity: show its keys for a while
      this.guideSig = sig;
      const rows = G[1].filter((r) => !r[2] || o[r[2]]);
      this.guideEl.innerHTML = `<h4>${G[0]}</h4>` + rows.map(([k, t]) => `<div class="r"><span class="k">${k.split(' ').map((x) => x === '/' || x === '+' ? x : `<kbd>${x}</kbd>`).join('')}</span><span>${t}</span></div>`).join('') + '<div class="f"><kbd>K</kbd> hide / pin this card</div>';
    }
    if (this.guideT > 0) this.guideT -= o.dt || 0;
    const show = this.guidePin || this.guideT > 0;
    this.guideEl.style.display = show ? 'block' : 'none'; this.guideEl.style.opacity = this.guidePin || this.guideT > 1.2 ? 1 : Math.max(0, this.guideT / 1.2);
    this.guideHint.style.display = show ? 'none' : 'block';
  }
  setMode(mode, canAct, canCounter) {
    const pl = this.game.player, tool = pl && this.game.toolOf ? this.game.toolOf(pl) : null;
    const key = mode + (canAct ? '+' : '') + (canCounter ? 'C' : '') + (tool ? tool.id : '');
    if (key === this.curMode) return; this.curMode = key;
    const set = new Set(this.modeSets[mode] || []); if (canAct) set.add('act'); if (canCounter) set.add('ctr');
    for (const id in this.tb) this.tb[id].classList.toggle('hide', !set.has(id));
    this.tb.atk.textContent = !tool ? 'PUNCH' : tool.id === 'pistol' || tool.id === 'rifle' ? 'FIRE' : tool.id === 'web' ? 'WEB' : tool.id === 'flash' ? 'FLASH' : tool.id === 'slam' ? 'SLAM' : tool.id === 'fly' ? (pl.state === 'fly' ? 'LAND' : 'FLY') : 'PUNCH';
  }
  // ---------- per-frame HUD ----------
  update(dt, s) {
    const g = this.game;
    g.heroes.forEach((h, i) => { this.ports[i].bar.style.width = Math.max(0, (h.hp / h.maxHp) * 100) + '%'; this.ports[i].abar.style.width = Math.min(100, h.armor) + '%'; this.ports[i].p.classList.toggle('on', h === g.player); });
    const hr = Math.floor(s.hour), mn = Math.floor((s.hour % 1) * 60);
    this.clock.textContent = `${hr % 12 === 0 ? 12 : hr % 12}:${String(mn).padStart(2, '0')} ${hr < 12 ? 'AM' : 'PM'}`;
    this.season.textContent = s.season + (s.rain > 0.2 ? ' · Rain' : '');
    this.money.textContent = '$ ' + Math.floor(s.money).toLocaleString('en-US');
    const p = g.player, W = s.weaponName;
    this.weapon.textContent = W ? W : '';
    if (s.speed !== null) { this.speedo.style.display = 'block'; this.speedo.innerHTML = `${Math.round(s.speed)}<small>${s.speedUnit}</small>`; } else this.speedo.style.display = 'none';
    this.cross.style.display = s.aim ? 'block' : 'none';
    if (s.aim) {
      // the sights: the gap opens from the hip and under sustained fire; an X marks a hit (yellow: head, red: down); a ring fills while reloading
      this.cross.style.setProperty('--g', (4 + (s.aimed ? 0 : 5) + s.bloom * 15).toFixed(1) + 'px');
      const hm = s.hitMark; if (hm && hm.t > 0) { hm.t -= dt; this.hitEl.style.opacity = Math.min(1, hm.t / 0.09).toFixed(2); this.hitEl.style.color = hm.kill ? '#ff5a4d' : hm.head ? '#ffd84d' : '#fff'; } else if (this.hitEl.style.opacity !== '0') this.hitEl.style.opacity = '0';
      const rl = s.reload >= 0; this.relEl.style.display = this.relTx.style.display = rl ? 'block' : 'none';
      if (rl) this.relEl.style.background = `conic-gradient(#fff ${(s.reload * 100).toFixed(0)}%, rgba(255,255,255,.2) 0)`;
    }
    if (s.prompt) { this.promptEl.style.display = 'block'; this.promptEl.textContent = (this.touchOn ? 'Tap F: ' : '[F] ') + s.prompt; } else this.promptEl.style.display = 'none';
    if (s.objective) { this.obj.style.display = 'block'; this.obj.textContent = s.objective; } else this.obj.style.display = 'none';
    const st = audio.subtitle; if (st && performance.now() - st.t < 9000) { this.sub.style.display = 'block'; this.sub.innerHTML = `<b>${st.who}:</b> ${st.text}`; } else this.sub.style.display = 'none';
    if (this.toastT > 0) { this.toastT -= dt; if (this.toastT <= 0) this.toastEl.style.display = 'none'; }
    this.fps.textContent = s.fpsOn ? `${Math.round(s.fps)} fps` + (s.res ? ` · ${s.res}% res` : '') : '';
    this.mmT -= dt; if (this.mmT <= 0) { this.mmT = 1 / 15; this.drawMinimap(s); }
  }
  hurtFlash(a) { this.flash.style.opacity = a; setTimeout(() => (this.flash.style.opacity = 0), 120); }
  toast(text, t = 3, color = '#ffd54f') { this.toastEl.style.display = 'block'; this.toastEl.style.color = color; this.toastEl.innerHTML = text; this.toastT = t; }
  stars(n) { this.starsEl.textContent = '★'.repeat(n) + '☆'.repeat(Math.max(0, 5 - n)); this.starsEl.style.display = n ? 'block' : 'none'; }
  photoUI(on) {
    if (!this.photoEl) { this.photoEl = $('div', { id: 'photoui' }, document.body); this.photoEl.innerHTML = '<span>PHOTO MODE · move: WASD / stick · look: drag · up: Space · fast: Shift</span><button class="btn">EXIT</button>'; this.photoEl.querySelector('button').onclick = () => this.game.stopPhoto(); }
    this.photoEl.style.display = on ? 'flex' : 'none';
  }
  // freeflow combat feedback: running combo count + popups (COUNTER!, FINISHER!, TAKEDOWN)
  combo(n) {
    if (!this.comboEl) { this.comboEl = $('div', { id: 'combo' }, document.body); }
    const el = this.comboEl; if (n < 2) { el.classList.remove('on'); return; }
    el.innerHTML = `<b>${n}</b><span>HIT COMBO</span>`; el.classList.add('on'); el.classList.remove('bump'); void el.offsetWidth; el.classList.add('bump');
  }
  pop(text, color) {
    const el = $('div', { class: 'fpop', text }, document.body); el.style.color = color || '#fff';
    setTimeout(() => el.remove(), 1100);
  }
  cinematic(title, sub, dur) {
    if (!this.cineEl) { this.cineEl = $('div', { id: 'cine' }, document.body); this.cineEl.innerHTML = '<div class="bar t"></div><div class="bar b"></div><div class="card"><h1></h1><p></p></div>'; }
    const el = this.cineEl; el.querySelector('h1').textContent = title; el.querySelector('p').textContent = sub || ''; el.classList.add('on'); document.body.classList.add('cine');
    clearTimeout(this.cineT); this.cineT = setTimeout(() => { el.classList.remove('on'); document.body.classList.remove('cine'); }, (dur || 5) * 1000);
  }
  boss(name, frac) { if (name) { this.bossEl.style.display = 'block'; this.bossEl.querySelector('span').textContent = name; } if (frac !== undefined) this.bossEl.querySelector('.hp div').style.width = frac * 100 + '%'; if (frac <= 0) setTimeout(() => (this.bossEl.style.display = 'none'), 3000); }
  drawMinimap(s) {
    const c = this.mmx, W = 256, g = this.game, mc = g.world.mapCanvas; if (!mc) return;
    const P = g.playerPos(), scale = mc.width / (2 * 10000), zoom = s.mmZoom || 2.6;
    c.save(); c.fillStyle = '#1b4f6e'; c.fillRect(0, 0, W, W);
    c.translate(W / 2, W / 2); c.rotate(-(g.rig.yaw + Math.PI)); c.scale(zoom, zoom);
    c.drawImage(mc, -(P.x + 10000) * scale, -(P.z + 10000) * scale);
    const dot = (x, z, col, r = 3) => { c.fillStyle = col; c.beginPath(); c.arc((x - P.x) * scale, (z - P.z) * scale, r / zoom, 0, 7); c.fill(); };
    for (const m of s.markers) dot(m.x, m.z, m.color || '#ffd54f', 6);
    for (const e of s.enemies) dot(e.x, e.z, e.team === 'police' ? '#42a5f5' : '#ff5252', 3);
    for (const h of g.heroes) if (h !== g.player) dot(h.pos.x, h.pos.z, '#69f0ae', 4);
    if (s.serpent) dot(s.serpent.x, s.serpent.z, '#d500f9', 9);
    c.restore();
    // boss arenas: always shown; when far away they sit on the rim pointing the way
    const rot = -(g.rig.yaw + Math.PI);
    for (const m of s.markers) if (m.boss) {
      let dx = (m.x - P.x) * scale * zoom, dz = (m.z - P.z) * scale * zoom; const x0 = dx * Math.cos(rot) - dz * Math.sin(rot), z0 = dx * Math.sin(rot) + dz * Math.cos(rot); const L = Math.hypot(x0, z0), k = L > 104 ? 104 / L : 1;
      const X = W / 2 + x0 * k, Y = W / 2 + z0 * k; c.fillStyle = m.color; c.strokeStyle = '#000'; c.lineWidth = 3; c.beginPath(); c.arc(X, Y, 11, 0, 7); c.fill(); c.stroke();
      c.fillStyle = '#fff'; c.font = 'bold 14px sans-serif'; c.textAlign = 'center'; c.fillText('☠', X, Y + 5); c.textAlign = 'left';
    }
    c.fillStyle = '#fff'; c.beginPath(); c.moveTo(W / 2, W / 2 - 11); c.lineTo(W / 2 - 7, W / 2 + 8); c.lineTo(W / 2 + 7, W / 2 + 8); c.closePath(); c.fill();
    const na = -(g.rig.yaw + Math.PI); c.fillStyle = '#ff5252'; c.font = 'bold 20px sans-serif'; c.fillText('N', W / 2 + Math.sin(-na) * 108 - 7, W / 2 - Math.cos(-na) * 108 + 7);
  }
  // ---------- big map + fast travel ----------
  buildMap() {
    const m = this.mapEl = $('div', { id: 'map' }, document.body);
    this.mapC = $('canvas', { width: 1024, height: 1024 }, m); $('div', { class: 'hint', text: 'Tap a place to fast-travel · tap outside to close' }, m);
    m.onclick = (e) => { if (e.target === m) this.closeMap(); };
    this.mapC.onclick = (e) => {
      const r = this.mapC.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * 20000 - 10000, z = ((e.clientY - r.top) / r.height) * 20000 - 10000;
      let best = null, bd = 450; for (const L of this.game.world.labels) { const d = Math.hypot(L.x - x, L.z - z); if (d < bd) { bd = d; best = L; } }
      if (best) { this.closeMap(); this.game.fastTravel(best); }
    };
  }
  openMap() {
    const g = this.game, c = this.mapC.getContext('2d'); g.paused = true;
    c.drawImage(g.world.mapCanvas, 0, 0, 1024, 1024);
    const k = 1024 / 20000, X = (x) => (x + 10000) * k, Z = (z) => (z + 10000) * k;
    c.font = 'bold 15px sans-serif'; c.textAlign = 'center';
    for (const L of g.world.labels) { if (L.boss) continue; c.fillStyle = '#ffd54f'; c.beginPath(); c.arc(X(L.x), Z(L.z), 5, 0, 7); c.fill(); c.fillStyle = '#000a'; c.fillText(L.name, X(L.x) + 1, Z(L.z) - 9); c.fillStyle = '#fff'; c.fillText(L.name, X(L.x), Z(L.z) - 10); }
    const P = g.playerPos(); c.fillStyle = '#00e5ff'; c.beginPath(); c.arc(X(P.x), Z(P.z), 9, 0, 7); c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 3; c.stroke();
    for (const mk of g.markers()) {
      if (mk.boss) { c.fillStyle = mk.color; c.beginPath(); c.arc(X(mk.x), Z(mk.z), 16, 0, 7); c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 3; c.stroke(); c.fillStyle = '#fff'; c.font = 'bold 18px sans-serif'; c.fillText('☠', X(mk.x), Z(mk.z) + 6); c.font = 'bold 15px sans-serif'; c.fillStyle = '#000a'; c.fillText('BOSS: ' + mk.boss, X(mk.x) + 1, Z(mk.z) - 21); c.fillStyle = mk.color; c.fillText('BOSS: ' + mk.boss, X(mk.x), Z(mk.z) - 22); }
      else if (mk.mission) { c.fillStyle = '#ffca28'; c.beginPath(); c.arc(X(mk.x), Z(mk.z), 11, 0, 7); c.fill(); c.strokeStyle = '#000'; c.lineWidth = 2; c.stroke(); c.fillStyle = '#000'; c.font = 'bold 13px sans-serif'; c.fillText('M', X(mk.x) - 5, Z(mk.z) + 5); c.font = 'bold 12px sans-serif'; c.fillStyle = '#000a'; c.fillText(mk.mission, X(mk.x) + 14, Z(mk.z) + 5); c.fillStyle = '#ffe082'; c.fillText(mk.mission, X(mk.x) + 13, Z(mk.z) + 4); }
      else { c.fillStyle = mk.color || '#ffeb3b'; c.fillRect(X(mk.x) - 7, Z(mk.z) - 7, 14, 14); }
    }
    this.mapEl.style.display = 'flex';
  }
  closeMap() { this.mapEl.style.display = 'none'; this.game.paused = false; }
  // ---------- menu ----------
  buildMenu() {
    const m = this.menuEl = $('div', { id: 'menu' }, document.body), p = $('div', { class: 'panel' }, m);
    $('h3', { text: 'PAUSED' }, p);
    this.menuBody = $('div', {}, p);
    const row = $('div', { class: 'row', style: 'display:flex;flex-wrap:wrap;gap:6px;margin-top:12px' }, p);
    const btn = (t, f) => { const b = $('button', { class: 'btn alt', text: t }, row); b.onclick = f; return b; };
    btn('RESUME', () => this.closeMenu()); btn('MAP', () => { this.closeMenu(); this.openMap(); }); btn('SAVE', () => { this.game.save(); this.toast('Game saved', 1.5, '#9dff8a'); }); btn('CONTROLS', () => this.showHelp(true)); btn('QUIT TO TITLE', () => location.reload());
  }
  openMenu() {
    const g = this.game; g.paused = true; this.menuEl.style.display = 'flex'; if (document.exitPointerLock) document.exitPointerLock();
    const b = this.menuBody; b.innerHTML = '';
    const sec = (t) => $('div', { class: 'lbl', text: t, style: 'margin:14px 0 4px;opacity:.7;letter-spacing:.2em;font-size:12px' }, b);
    sec('MISSIONS');
    for (const ms of g.missions.list) { const r = $('div', { class: 'setrow' }, b), dn = g.missions.done.has(ms.id);
      if (g.missions.locked(ms)) { $('span', { text: `🔒 ${ms.name} — complete ${ms.needs} missions to unlock`, style: 'opacity:.55' }, r); continue; }
      $('span', { text: (dn ? '✔ ' : '') + ms.name + ' — ' + ms.desc }, r); const go = $('button', { class: 'btn alt', text: dn ? 'REPLAY' : 'START' }, r); go.onclick = () => { this.closeMenu(); g.missions.start(ms.id); }; }
    { const r = $('div', { class: 'setrow' }, b); const ph = $('button', { class: 'btn', text: '📷 PHOTO MODE' }, r); ph.onclick = () => g.startPhoto(); }
    sec('BOSSES');
    for (const bs of g.bosses || []) {
      const r = $('div', { class: 'setrow' }, b), pw = { flash: 'Flash Speed', slam: 'Thunder Slam', flight: 'Flight' }[bs.reward || 'flash'];
      $('span', { text: `${bs.defeated ? '✔ ' : '☠ '}${bs.name} — reward: ${pw}${g.powersUnlocked.has(bs.reward || 'flash') ? ' (unlocked)' : ''}` }, r);
      const go = $('button', { class: 'btn alt', text: bs.active ? 'FIGHTING' : bs.defeated ? 'REMATCH' : 'FIGHT' }, r); go.onclick = () => { if (bs.active) return; this.closeMenu(); g.fightBoss(bs); };
    }
    sec('WORLD');
    const set = (label, opts, cur, cb) => { const r = $('div', { class: 'setrow' }, b); $('span', { text: label }, r); const o = $('div', { class: 'opts' }, r); const els = opts.map(([k, t]) => { const e = $('button', { class: 'btn alt' + (k === cur ? ' on' : ''), text: t }, o); e.onclick = () => { els.forEach((x) => x.classList.remove('on')); e.classList.add('on'); cb(k); }; return e; }); };
    set('Season', [['summer', 'Summer'], ['monsoon', 'Monsoon'], ['postmonsoon', 'Post-monsoon'], ['winter', 'Winter']], g.weather.season, (k) => g.weather.setSeason(k));
    set('Weather', [['clear', 'Clear'], ['rain', 'Rain / storm']], g.weather.targetRain > 0 ? 'rain' : 'clear', (k) => { g.weather.targetRain = k === 'rain' ? 0.9 : 0; g.weather.timer = 300; });
    set('Time', [[6, 'Dawn'], [11, 'Day'], [16.5, 'Afternoon'], [18.2, 'Sunset'], [22, 'Night']], null, (k) => (g.sky.hour = k));
    set('Day speed', [[0, 'Frozen'], [30, 'Slow'], [60, 'Normal'], [240, 'Fast']], g.timeScale, (k) => (g.timeScale = k));
    sec('PERFORMANCE');
    const gv = g.gov;
    if (gv) {
      set('Frame rate', [[30, '30'], [45, '45'], [60, '60'], [90, '90'], [120, 'Max']], gv.cap, (k) => { gv.cap = k; requestRefresh(k); try { localStorage.setItem('lumencity.fps', String(k)); } catch (e) {} });
      set('Auto resolution', [[true, 'On'], [false, 'Off']], gv.enabled, (k) => { gv.enabled = k; if (!k && gv.scale !== 1) { gv.scale = 1; gv.onScale(1); } try { localStorage.setItem('lumencity.drs', k ? '1' : '0'); } catch (e) {} });
    }
    { const r = $('div', { class: 'setrow' }, b); $('span', { text: 'Stress test — measures real fps on this device (1 minute)' }, r); const go = $('button', { class: 'btn', text: 'RUN' }, r); go.onclick = () => g.startBenchmark(); }
    if (g.gpu && g.gpu.renderer) $('div', { class: 'lbl', text: `GPU: ${g.gpu.renderer}`, style: 'font-size:11px;opacity:.55;margin:4px 0;text-transform:none;letter-spacing:0' }, b);
    sec('GRAPHICS (restarts)');
    set('Preset', [['low', 'Low'], ['mobile', 'Mobile'], ['high', 'High'], ['ultra', 'Ultra']], g.presetKey, (k) => g.applyPreset(k));
    set('Upscaling (FSR)', UPSCALE_NAMES.concat(g.q.desktop ? [['native', 'Native']] : []), g.upMode || 'off', (k) => g.applyUpscale(k));
    set('Crowd', [[50000, '50K'], [100000, '1 Lakh'], [200000, '2 Lakh'], [300000, '3 Lakh']], g.q.crowd, (k) => g.applyCrowd(k));
    sec('AUDIO & CONTROLS');
    set('Music', [[0, 'Off'], [0.3, 'Low'], [0.55, 'Med'], [0.9, 'High']], audio.musicVol, (k) => g.setMusic(k));
    set('Voices', [[true, 'On'], [false, 'Off']], audio.voiceOn, (k) => (audio.voiceOn = k));
    set('Look speed', [[0.6, 'Slow'], [1, 'Normal'], [1.6, 'Fast']], input.sens, (k) => (input.sens = k));
    set('Invert Y', [[false, 'Off'], [true, 'On']], input.invertY, (k) => (input.invertY = k));
    set('FPS counter', [[false, 'Off'], [true, 'On']], g.fpsOn, (k) => (g.fpsOn = k));
  }
  closeMenu() { this.menuEl.style.display = 'none'; this.game.paused = false; }
  buildHelp() {
    const h = this.helpEl = $('div', { id: 'help' }, document.body), p = $('div', { class: 'panel' }, h);
    p.innerHTML = `<h3>CONTROLS</h3>
    <p><b>Phone:</b> left stick moves, drag the right side to look. Buttons change with what you're doing (on foot, driving, flying, riding, swimming). F appears when you can interact.</p>
    <p><b>Desktop — on foot:</b> <kbd>WASD</kbd>/<kbd>Arrows</kbd> move · <b>roll the mouse wheel forward</b> to walk · <b>move the mouse</b> to turn · <b>hold Left mouse + drag</b> to look around freely · <b>Left click</b> punch / shoot / use the selected power · with a gun: <b>hold Left mouse</b> to fire (from the hip, where the sights point) · <b>Right mouse</b> aims for a tight group · <kbd>R</kbd> or <kbd>Q</kbd> reloads · <kbd>Tab</kbd> next weapon or power (Fists, Pistol, Rifle, Web Shooter + unlocked powers) · <kbd>Shift</kbd> sprint (tap = dodge roll, Shift + click = kick) · <kbd>Space</kbd> jump / double-jump flip / in the air: wingsuit, again: parachute · <kbd>Enter</kbd> enter vehicles and buildings, ride, make chai, talk · <kbd>Esc</kbd> menu · <kbd>M</kbd> map</p>
    <p><b>Fighting (freeflow):</b> click to strike — Vikas locks onto the enemy you push toward and lunges in (jab → cross → hook → elbow → uppercut) · every 6th hit becomes a <b>finisher</b> (spinning kick or ground slam, slow motion) · when a red <b>!</b> ring flashes over an enemy, <b>right-click</b> (phone: <b>COUNTER</b>) to counter · tap <kbd>Shift</kbd> into an attack for a <b>perfect dodge</b> · hold right mouse to block · click a knocked-down enemy for a takedown.</p>
    <p><b>Web Shooter:</b> select it with <kbd>Tab</kbd>, then Left click to zip up and swing (hold to keep swinging). <b>Powers</b> (beat the bosses to unlock): <b>Flash Speed</b> (click to run like lightning), <b>Thunder Slam</b> (click: leap and smash), <b>Flight</b> (click to take off · <kbd>Space</kbd> climb · <kbd>Shift</kbd> boost · steer with the mouse · click again to drop).</p>
    <p><b>Cars:</b> <kbd>W</kbd>/<kbd>S</kbd> gas/brake · <kbd>A</kbd>/<kbd>D</kbd> steer · <kbd>Space</kbd> handbrake drift · <kbd>Shift</kbd> nitro · Left click horn · <kbd>Enter</kbd> exit.<br>
    <b>Helicopter:</b> <kbd>WASD</kbd> fly · <kbd>Space</kbd> up · <kbd>Shift</kbd> down · Left mouse guns.<br>
    <b>Jets:</b> <kbd>W</kbd>/<kbd>S</kbd> pitch · <kbd>A</kbd>/<kbd>D</kbd> roll · <kbd>←</kbd>/<kbd>→</kbd> rudder · <kbd>↑</kbd>/<kbd>Space</kbd> throttle up · <kbd>↓</kbd> throttle down · <kbd>Shift</kbd> afterburner · Left mouse cannon · Right click missile · <kbd>Enter</kbd> eject (parachute!).<br>
    <b>Horse:</b> <kbd>WASD</kbd> · <kbd>Shift</kbd> tap repeatedly to gallop · <kbd>Space</kbd> jump · <kbd>Enter</kbd> dismount.<br>
    <b>Motorbikes:</b> like cars — <kbd>W</kbd>/<kbd>S</kbd>, <kbd>A</kbd>/<kbd>D</kbd> to lean into turns, <kbd>Shift</kbd> nitro on the superbike.<br>
    <b>Swimming &amp; diving:</b> look down with the mouse and swim forward to dive · steer with the mouse · <kbd>Shift</kbd> swim fast · <kbd>Space</kbd> swim up · watch your AIR · <kbd>Enter</kbd> opens sunken treasure chests (10 at Palm Reef and the São Jerónimo wreck).</p>
    <p><b>Things to do:</b> story missions (menu), street fights, gang hideout at Ironside Docks, enter any building, make chai, explore caves, climb the 260 m Sky Tower and skydive, ride horses along Palm Shore beach, fly a fighter jet over the Halcyon Sea, find the serpent of Naag Sarovar.</p>
    <button class="btn" id="helpclose">GOT IT</button>`;
    p.querySelector('#helpclose').onclick = () => this.showHelp(false);
  }
  showHelp(on) { this.helpEl.style.display = on ? 'flex' : 'none'; }
}
