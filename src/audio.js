// Audio: synthesized SFX, ambient beds, generative raga soundtrack, TTS voices.
import { TextToSpeech } from '@capacitor-community/text-to-speech';
import { clamp, lerp } from './util.js';

export const audio = { ctx: null, on: false, musicVol: 0.55, sfxVol: 0.9, voiceOn: true, mood: 'title', subtitle: null };
let ctx, master, musicBus, sfxBus, ambBus, noiseBuf, plucks = new Map(), drums = {};
const R = Math.random;

export function initAudio() {
  if (ctx) { if (ctx.state === 'suspended') ctx.resume(); return; }
  try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return; }
  audio.ctx = ctx; audio.on = true;
  const comp = ctx.createDynamicsCompressor(); comp.threshold.value = -14; comp.ratio.value = 4; comp.connect(ctx.destination);
  master = ctx.createGain(); master.gain.value = 0.9; master.connect(comp);
  musicBus = ctx.createGain(); musicBus.gain.value = audio.musicVol; musicBus.connect(master);
  sfxBus = ctx.createGain(); sfxBus.gain.value = audio.sfxVol; sfxBus.connect(master);
  ambBus = ctx.createGain(); ambBus.gain.value = 0.7; ambBus.connect(sfxBus);
  // reverb for music
  const rev = ctx.createConvolver(), len = ctx.sampleRate * 2.4, ir = ctx.createBuffer(2, len, ctx.sampleRate);
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (R() * 2 - 1) * Math.pow(1 - i / len, 3); }
  rev.buffer = ir; const rg = ctx.createGain(); rg.gain.value = 0.32; rev.connect(rg); rg.connect(master);
  audio.rev = rev;
  noiseBuf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate); const nd = noiseBuf.getChannelData(0); for (let i = 0; i < nd.length; i++) nd[i] = R() * 2 - 1;
  buildDrums();
  initAmbience();
  musicStart();
  if ('speechSynthesis' in window) { speechSynthesis.getVoices(); speechSynthesis.onvoiceschanged = () => {}; }
}
export function setVolumes(m, s) { audio.musicVol = m; audio.sfxVol = s; if (musicBus) { musicBus.gain.value = m; sfxBus.gain.value = s; } }

// ---------- sample synthesis ----------
function ks(freq, dur = 1.8, bright = 0.5, buzz = 0.25) {
  const sr = ctx.sampleRate, n = Math.floor(sr * dur), buf = ctx.createBuffer(1, n, sr), d = buf.getChannelData(0);
  const N = Math.max(2, Math.round(sr / freq)), line = new Float32Array(N);
  for (let i = 0; i < N; i++) line[i] = (R() * 2 - 1) * (i < N * bright ? 1 : 0.4);
  let p = 0, last = 0;
  for (let i = 0; i < n; i++) {
    const v = line[p], nx = line[(p + 1) % N];
    let o = 0.5 * (v + nx) * 0.996;
    o += buzz * 0.02 * Math.sign(o) * Math.min(1, Math.abs(o) * 8); // jawari buzz
    line[p] = o; p = (p + 1) % N;
    last = last * 0.2 + v * 0.8; d[i] = last * Math.min(1, i / 40);
  }
  return buf;
}
function pluck(freq) { const k = Math.round(freq * 4); if (!plucks.has(k)) plucks.set(k, ks(freq)); return plucks.get(k); }
function makeBuf(dur, fn) { const sr = ctx.sampleRate, n = Math.floor(sr * dur), b = ctx.createBuffer(1, n, sr), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = fn(i / sr, i); return b; }
function buildDrums() {
  drums.dha = makeBuf(0.7, (t) => { const f = 70 + 90 * Math.exp(-t * 18); return (Math.sin(2 * Math.PI * f * t) * Math.exp(-t * 6) + (R() * 2 - 1) * Math.exp(-t * 60) * 0.3) * 0.9; });
  drums.na = makeBuf(0.5, (t) => (Math.sin(2 * Math.PI * 520 * t) * 0.7 + Math.sin(2 * Math.PI * 1310 * t) * 0.3) * Math.exp(-t * 14) * 0.6 + (R() * 2 - 1) * Math.exp(-t * 90) * 0.25);
  drums.tin = makeBuf(0.4, (t) => Math.sin(2 * Math.PI * 690 * t) * Math.exp(-t * 22) * 0.5);
  drums.ge = makeBuf(0.8, (t) => { const f = 95 + 50 * Math.sin(t * 9); return Math.sin(2 * Math.PI * f * t) * Math.exp(-t * 4) * 0.8; });
  drums.dhol = makeBuf(0.6, (t) => { const f = 55 + 120 * Math.exp(-t * 25); return Math.tanh(Math.sin(2 * Math.PI * f * t) * 2.5) * Math.exp(-t * 7) * 0.9; });
  drums.dholHi = makeBuf(0.25, (t) => ((R() * 2 - 1) * 0.6 + Math.sin(2 * Math.PI * 330 * t) * 0.5) * Math.exp(-t * 28));
  drums.kick = makeBuf(0.5, (t) => Math.sin(2 * Math.PI * (45 + 120 * Math.exp(-t * 30)) * t) * Math.exp(-t * 7));
  drums.snare = makeBuf(0.3, (t) => ((R() * 2 - 1) * 0.8 + Math.sin(2 * Math.PI * 190 * t) * 0.3) * Math.exp(-t * 18) * 0.6);
  drums.hat = makeBuf(0.08, (t) => (R() * 2 - 1) * Math.exp(-t * 70) * 0.35);
}
function playBuf(buf, when, gain, bus, rate = 1, toRev = 0) {
  const s = ctx.createBufferSource(); s.buffer = buf; s.playbackRate.value = rate;
  const g = ctx.createGain(); g.gain.value = gain; s.connect(g); g.connect(bus);
  if (toRev) { const r = ctx.createGain(); r.gain.value = toRev; g.connect(r); r.connect(audio.rev); }
  s.start(when); return s;
}

// ---------- generative music ----------
const RAGA = { bilawal: [0, 2, 4, 5, 7, 9, 11], yaman: [0, 2, 4, 6, 7, 9, 11], bhairav: [0, 1, 4, 5, 7, 8, 11], malkauns: [0, 3, 5, 8, 10], kafi: [0, 2, 3, 5, 7, 9, 10], bhairavi: [0, 1, 3, 5, 7, 8, 10], desh: [0, 2, 5, 7, 9, 11], todi: [0, 1, 3, 6, 7, 8, 11] };
const SA = 146.83;
const MOODS = {
  title: { raga: 'yaman', bpm: 72, perc: 'tabla', lead: 'sitar', density: 0.5, drone: 1, pad: 0.3 },
  day: { raga: 'bilawal', bpm: 92, perc: 'tabla', lead: 'sitar', density: 0.55, drone: 0.8, pad: 0 },
  morning: { raga: 'bhairav', bpm: 76, perc: 'tabla', lead: 'flute', density: 0.45, drone: 1, pad: 0 },
  evening: { raga: 'yaman', bpm: 84, perc: 'tabla', lead: 'flute', density: 0.5, drone: 1, pad: 0.25 },
  night: { raga: 'malkauns', bpm: 60, perc: null, lead: 'flute', density: 0.3, drone: 0.9, pad: 0.6 },
  jungle: { raga: 'desh', bpm: 64, perc: null, lead: 'flute', density: 0.28, drone: 0.7, pad: 0.4 },
  drive: { raga: 'kafi', bpm: 112, perc: 'electro', lead: 'sitar', density: 0.6, drone: 0.3, pad: 0.5, bass: 1 },
  fly: { raga: 'yaman', bpm: 100, perc: 'electro', lead: 'flute', density: 0.45, drone: 0.4, pad: 0.8, bass: 1 },
  combat: { raga: 'kafi', bpm: 138, perc: 'dhol', lead: 'sitar', density: 0.7, drone: 0.5, pad: 0.6, bass: 1 },
  boss: { raga: 'bhairavi', bpm: 120, perc: 'dhol', lead: 'flute', density: 0.6, drone: 0.8, pad: 1, bass: 1 },
  rift: { raga: 'todi', bpm: 104, perc: 'dhol', lead: 'flute', density: 0.5, drone: 1, pad: 1, bass: 1 },
  strip: { raga: 'kafi', bpm: 104, perc: 'electro', lead: 'sitar', density: 0.5, drone: 0.3, pad: 0.6, bass: 1 },
  interior: { raga: 'desh', bpm: 70, perc: 'tabla', lead: 'sitar', density: 0.35, drone: 0.6, pad: 0 },
};
const M = { step: 0, next: 0, deg: 0, phrase: [], cur: null, drone: null, pad: null };
function freqOf(deg, raga, oct = 0) { const sc = RAGA[raga], n = sc.length, o = Math.floor(deg / n), i = ((deg % n) + n) % n; return SA * Math.pow(2, (sc[i] + 12 * (o + oct)) / 12); }
function musicStart() {
  M.next = ctx.currentTime + 0.3; M.cur = MOODS.title;
  // drone: tanpura-like sustained saws
  const dg = ctx.createGain(); dg.gain.value = 0; dg.connect(musicBus);
  const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 900; lp.Q.value = 3; lp.connect(dg);
  const lfo = ctx.createOscillator(), lg = ctx.createGain(); lfo.frequency.value = 0.13; lg.gain.value = 500; lfo.connect(lg); lg.connect(lp.frequency); lfo.start();
  for (const [f, v] of [[SA / 2, 0.18], [SA * 0.75, 0.12], [SA, 0.14], [SA * 1.003, 0.1]]) { const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f; const g = ctx.createGain(); g.gain.value = v * 0.18; o.connect(g); g.connect(lp); o.start(); }
  M.drone = dg;
  const pg = ctx.createGain(); pg.gain.value = 0; const plp = ctx.createBiquadFilter(); plp.type = 'lowpass'; plp.frequency.value = 1400; plp.connect(pg); pg.connect(musicBus); const pr = ctx.createGain(); pr.gain.value = 0.5; pg.connect(pr); pr.connect(audio.rev);
  M.padOsc = [];
  for (let k = 0; k < 6; k++) { const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = SA; o.detune.value = (k - 2.5) * 7; const g = ctx.createGain(); g.gain.value = 0.035; o.connect(g); g.connect(plp); o.start(); M.padOsc.push(o); }
  M.pad = pg;
  setInterval(schedule, 60);
}
// ---------- recorded score ----------
// Four studio tracks made for the game (assets/music, see CREDITS there) carry the city: each mood maps to one of them and the
// tracks cross-fade. Where a mood has no track (the jungle, interiors) or a file fails to load, the generative music above plays.
const TRACK_OF = { title: 'night', day: 'day', morning: 'day', evening: 'night', night: 'night', strip: 'strip', drive: 'strip', fly: 'strip', combat: 'action', boss: 'action', rift: 'action' };
const REC = { on: null, tr: {} };
function recTrack(name) {
  if (REC.tr[name]) return REC.tr[name];
  const t = REC.tr[name] = { el: null, g: null, ok: false };
  try {
    const el = new Audio((window.__DD_ASSETS && window.__DD_ASSETS[`assets/music/${name}.ogg`]) || `assets/music/${name}.ogg`); el.loop = true; el.preload = 'auto'; el.crossOrigin = 'anonymous';
    const g = ctx.createGain(); g.gain.value = 0; ctx.createMediaElementSource(el).connect(g); g.connect(musicBus);
    el.addEventListener('canplaythrough', () => { t.ok = true; if (REC.on === name) recPlay(name); }, { once: true });
    el.addEventListener('error', () => { t.ok = false; t.dead = true; if (REC.on === name) REC.on = null; });
    t.el = el; t.g = g;
  } catch (e) { t.dead = true; }
  return t;
}
function recPlay(name) {
  const now = ctx.currentTime;
  for (const k in REC.tr) { const t = REC.tr[k]; if (!t.g) continue; const on = k === name && t.ok;
    t.g.gain.cancelScheduledValues(now); t.g.gain.setTargetAtTime(on ? 0.85 : 0, now, on ? 0.9 : 0.6);
    if (on) { const pr = t.el.play(); if (pr && pr.catch) pr.catch(() => {}); } else if (t.el && !t.el.paused) { clearTimeout(t.stopT); t.stopT = setTimeout(() => { if (REC.on !== k) t.el.pause(); }, 3500); } }
}
export function musicPlaying() { const t = REC.on && REC.tr[REC.on]; return !!(t && t.ok && !t.dead); }
export function setMood(name) {
  if (!ctx || !MOODS[name] || audio.mood === name) return;
  audio.mood = name; M.cur = MOODS[name]; M.deg = 0; M.phrase = [];
  const tr = TRACK_OF[name] || null; if (tr === REC.on) return;
  REC.on = tr; if (tr) { const t = recTrack(tr); if (t.dead) REC.on = null; } recPlay(REC.on);
}
function flute(f, t, dur, gain) {
  const o = ctx.createOscillator(), o2 = ctx.createOscillator(), g = ctx.createGain(), vib = ctx.createOscillator(), vg = ctx.createGain();
  o.type = 'sine'; o2.type = 'triangle'; o.frequency.value = f * 2; o2.frequency.value = f * 2;
  vib.frequency.value = 5.2; vg.gain.value = f * 0.012; vib.connect(vg); vg.connect(o.frequency); vg.connect(o2.frequency);
  const g2 = ctx.createGain(); g2.gain.value = 0.25; o2.connect(g2); g2.connect(g); o.connect(g);
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + 0.08); g.gain.setValueAtTime(gain * 0.85, t + dur * 0.7); g.gain.linearRampToValueAtTime(0, t + dur);
  if (R() < 0.3) o.frequency.setValueAtTime(f * 2 * 0.944, t), o.frequency.exponentialRampToValueAtTime(f * 2, t + 0.12);
  const rg = ctx.createGain(); rg.gain.value = 0.6; g.connect(musicBus); g.connect(rg); rg.connect(audio.rev);
  for (const x of [o, o2, vib]) { x.start(t); x.stop(t + dur + 0.05); }
}
function bass(f, t, dur, gain) {
  const o = ctx.createOscillator(), lp = ctx.createBiquadFilter(), g = ctx.createGain(); o.type = 'sawtooth'; o.frequency.value = f / 2;
  lp.type = 'lowpass'; lp.frequency.setValueAtTime(900, t); lp.frequency.exponentialRampToValueAtTime(180, t + dur);
  g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  o.connect(lp); lp.connect(g); g.connect(musicBus); o.start(t); o.stop(t + dur + 0.02);
}
const TEENTAAL = ['dha', 'dha', 'tin', 'dha', 'dha', 'dha', 'tin', 'dha', 'dha', 'tin', 'tin', 'na', 'na', 'dha', 'dha', 'ge'];
function schedule() {
  if (!ctx || ctx.state !== 'running') return;
  const mood = M.cur, spb = 60 / mood.bpm / 2; // eighth notes
  const now = ctx.currentTime;
  // a recorded track is playing: the generative band rests
  if (musicPlaying()) { M.drone.gain.setTargetAtTime(0, now, 0.8); M.pad.gain.setTargetAtTime(0, now, 0.8); M.next = now + 0.3; return; }
  M.drone.gain.setTargetAtTime(mood.drone * 0.5, now, 1.5);
  M.pad.gain.setTargetAtTime(mood.pad * 0.5, now, 2);
  while (M.next < now + 0.25) {
    const t = M.next, s = M.step;
    // percussion
    if (mood.perc === 'tabla' && s % 2 === 0) { const b = TEENTAAL[(s / 2) % 16]; playBuf(drums[b], t, 0.42, musicBus, 1 + (R() - 0.5) * 0.02); if (R() < 0.18) playBuf(drums.na, t + spb, 0.2, musicBus); }
    if (mood.perc === 'dhol') { if (s % 4 === 0) playBuf(drums.dhol, t, 0.7, musicBus); if (s % 4 === 2 || s % 8 === 7) playBuf(drums.dholHi, t, 0.5, musicBus); if (s % 2 === 1 && R() < 0.4) playBuf(drums.dholHi, t, 0.25, musicBus); }
    if (mood.perc === 'electro') { if (s % 4 === 0) playBuf(drums.kick, t, 0.75, musicBus); if (s % 8 === 4) playBuf(drums.snare, t, 0.5, musicBus, 1, 0.2); playBuf(drums.hat, t, s % 2 ? 0.25 : 0.4, musicBus); if (s % 16 === 14) playBuf(drums.na, t, 0.3, musicBus); }
    if (mood.bass && s % 2 === 0) { const pat = [0, 0, 4, 0, 5, 0, 3, 2]; bass(freqOf(pat[(s / 2) % 8], mood.raga, -1), t, spb * 1.8, 0.22); }
    // melody
    if (!M.phrase.length) {
      const L = 6 + Math.floor(R() * 6); let d = M.deg; const ph = [];
      for (let i = 0; i < L; i++) { d += Math.round((R() - 0.5) * 3.2); d = clamp(d, -2, 9); ph.push(R() < 0.18 ? null : d); }
      if (R() < 0.5) ph.push(...ph.slice(0, 3)); ph.push(0, null, null);
      M.phrase = ph; M.deg = d;
    }
    if (R() < mood.density + 0.25) {
      const d = M.phrase.shift();
      if (d !== null && d !== undefined) {
        const f = freqOf(d, mood.raga, 1);
        if (mood.lead === 'sitar') { playBuf(pluck(f), t, 0.36, musicBus, 1, 0.35); if (R() < 0.25) playBuf(pluck(f * 2), t + spb * 0.5, 0.15, musicBus, 1, 0.3); }
        else flute(f / 2, t, spb * (1.5 + R() * 2), 0.11);
      }
    }
    if (s % 32 === 0) { const root = freqOf([0, 3, 4, 0][(s / 32) % 4], mood.raga, -1); M.padOsc.forEach((o, k) => o.frequency.setTargetAtTime(root * [1, 1, 1.5, 1.5, 2, 2][k], t, 0.5)); }
    if (s % 16 === 0 && mood.drone > 0.5) playBuf(pluck(SA / 2), t, 0.12, musicBus, 1, 0.4);
    M.step++; M.next += spb * (s % 2 === 0 ? 1.04 : 0.96);
  }
}

// ---------- SFX ----------
function noise(t, dur, f0, f1, gain, type = 'bandpass', q = 1, bus = sfxBus) {
  const s = ctx.createBufferSource(); s.buffer = noiseBuf; const f = ctx.createBiquadFilter(); f.type = type; f.Q.value = q;
  f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
  const g = ctx.createGain(); g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  s.connect(f); f.connect(g); g.connect(bus); s.start(t, R()); s.stop(t + dur + 0.05);
}
function tone(t, dur, f0, f1, gain, type = 'sine') {
  const o = ctx.createOscillator(); o.type = type; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
  const g = ctx.createGain(); g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur); o.connect(g); g.connect(sfxBus); o.start(t); o.stop(t + dur + 0.05);
}
export function sfx(name, vol = 1, dist = 0) {
  if (!ctx || ctx.state !== 'running') return;
  const v = vol * clamp(1 - dist / 220, 0, 1); if (v <= 0.01) return;
  const t = ctx.currentTime;
  switch (name) {
    case 'step': noise(t, 0.08, 900, 300, 0.12 * v, 'lowpass'); break;
    case 'punch': tone(t, 0.12, 160, 50, 0.7 * v); noise(t, 0.06, 2500, 400, 0.4 * v); break;
    case 'whoosh': noise(t, 0.22, 600, 2400, 0.18 * v, 'bandpass', 2); break;
    // gunshots in layers: the crack (a few ms of bright noise), the body (a falling band of noise), the thump (a falling sine),
    // the mechanism (the action cycling) and the report rolling off the buildings; far away only the thump and the tail are left
    case 'pistol': { const nr = clamp(1 - dist / 60, 0, 1), p = 1 + (R() - 0.5) * 0.06;
      noise(t, 0.012, 7000, 5000, 1.1 * v * nr, 'highpass'); noise(t, 0.11, 2600 * p, 260, 1.0 * v, 'lowpass'); tone(t, 0.09, 190 * p, 48, 0.85 * v);
      noise(t + 0.03, 0.03, 3800, 2600, 0.16 * v * nr, 'bandpass', 5); noise(t + 0.02, 0.5, 900, 140, 0.16 * v, 'lowpass'); noise(t + 0.09, 0.7, 420, 90, 0.07 * v, 'lowpass'); break; }
    case 'rifle': { const nr = clamp(1 - dist / 70, 0, 1), p = 1 + (R() - 0.5) * 0.08;
      noise(t, 0.01, 8000, 5500, 1.0 * v * nr, 'highpass'); noise(t, 0.085, 3400 * p, 320, 0.95 * v, 'lowpass'); tone(t, 0.075, 150 * p, 42, 0.95 * v); tone(t, 0.03, 420 * p, 120, 0.3 * v, 'triangle');
      noise(t + 0.028, 0.025, 4200, 3000, 0.14 * v * nr, 'bandpass', 6); noise(t + 0.02, 0.45, 800, 120, 0.14 * v, 'lowpass'); noise(t + 0.1, 0.8, 380, 80, 0.06 * v, 'lowpass'); break; }
    case 'dry': noise(t, 0.018, 3500, 2500, 0.35 * v, 'bandpass', 6); tone(t, 0.02, 1400, 900, 0.08 * v, 'square'); break;
    case 'magout': noise(t, 0.03, 2600, 1400, 0.3 * v, 'bandpass', 4); tone(t, 0.03, 520, 300, 0.1 * v, 'triangle'); noise(t + 0.09, 0.05, 900, 500, 0.14 * v, 'bandpass', 2); break;
    case 'magin': noise(t, 0.022, 1800, 900, 0.34 * v, 'bandpass', 3); tone(t, 0.035, 300, 170, 0.22 * v, 'triangle'); noise(t + 0.045, 0.02, 3600, 2400, 0.3 * v, 'bandpass', 6); break;
    case 'bolt': noise(t, 0.02, 3000, 2200, 0.32 * v, 'bandpass', 5); noise(t + 0.075, 0.028, 2300, 1300, 0.42 * v, 'bandpass', 4); tone(t + 0.075, 0.03, 380, 200, 0.16 * v, 'triangle'); break;
    case 'ricochet': { const f = 2200 + R() * 2600; tone(t, 0.22 + R() * 0.15, f, f * 0.35, 0.07 * v, 'sine'); noise(t, 0.03, 5000, 3000, 0.22 * v, 'highpass'); break; }
    case 'cannon': noise(t, 0.09, 5000, 600, 0.5 * v, 'lowpass'); break;
    case 'boom': noise(t, 1.6, 600, 30, 1.2 * v, 'lowpass'); tone(t, 1.0, 70, 25, 0.9 * v); break;
    case 'thunder': noise(t, 3.5, 300, 30, 1.0 * v, 'lowpass'); noise(t + 0.15, 2.5, 900, 60, 0.4 * v, 'lowpass'); break;
    case 'splash': noise(t, 0.6, 2000, 300, 0.5 * v, 'bandpass', 0.7); break;
    case 'web': noise(t, 0.12, 4000, 1200, 0.25 * v, 'highpass'); tone(t, 0.08, 1800, 900, 0.08 * v, 'triangle'); break;
    case 'hit': tone(t, 0.09, 900, 200, 0.18 * v, 'square'); break;
    case 'crash': noise(t, 0.5, 1800, 200, 0.9 * v, 'lowpass'); tone(t, 0.3, 120, 40, 0.5 * v); break;
    case 'horn': tone(t, 0.4, 440, 438, 0.25 * v, 'square'); tone(t, 0.4, 554, 552, 0.2 * v, 'square'); break;
    case 'roar': noise(t, 2.6, 180, 60, 1.2 * v, 'lowpass', 4); tone(t, 2.4, 55, 35, 0.8 * v, 'sawtooth'); break;
    case 'hiss': noise(t, 1.4, 6000, 2500, 0.5 * v, 'highpass'); break;
    case 'pour': noise(t, 1.5, 1200, 800, 0.15 * v, 'bandpass', 3); break;
    case 'coin': tone(t, 0.08, 1320, 1320, 0.2 * v, 'square'); tone(t + 0.08, 0.2, 1760, 1760, 0.2 * v, 'square'); break;
    case 'ui': tone(t, 0.05, 880, 1200, 0.12 * v, 'triangle'); break;
    case 'mission': [0, 4, 7, 12].forEach((k, i) => tone(t + i * 0.12, 0.5, 440 * Math.pow(2, k / 12), 440 * Math.pow(2, k / 12), 0.18 * v, 'triangle')); break;
    case 'neigh': tone(t, 0.9, 700, 350, 0.25 * v, 'sawtooth'); break;
    case 'moo': tone(t, 1.2, 140, 110, 0.35 * v, 'sawtooth'); break;
    case 'bark': noise(t, 0.12, 900, 500, 0.5 * v, 'bandpass', 4); tone(t, 0.12, 420, 300, 0.3 * v, 'sawtooth'); break;
    case 'trumpet': tone(t, 1.3, 330, 520, 0.4 * v, 'sawtooth'); break;
    case 'hoof': noise(t, 0.05, 600, 200, 0.3 * v, 'lowpass'); break;
    case 'missile': noise(t, 1.0, 900, 3000, 0.4 * v, 'bandpass'); break;
    case 'rift': noise(t, 3.2, 90, 900, 1.1 * v, 'lowpass', 3); tone(t, 3.0, 38, 110, 0.9 * v, 'sawtooth'); tone(t + 0.4, 2.4, 1400, 240, 0.12 * v, 'triangle'); break;
    case 'riftclose': tone(t, 1.1, 320, 30, 0.8 * v, 'sawtooth'); noise(t, 0.9, 3200, 80, 0.8 * v, 'lowpass', 2); tone(t + 0.9, 0.5, 60, 28, 1.0 * v); break;
    case 'shade': tone(t, 0.7, 520, 150, 0.22 * v, 'sawtooth'); noise(t, 0.6, 2600, 700, 0.25 * v, 'bandpass', 6); break;
    case 'choice': [0, 7, 12].forEach((k, i) => tone(t + i * 0.09, 0.6, 330 * Math.pow(2, k / 12), 330 * Math.pow(2, k / 12), 0.14 * v, 'sine')); break;
    case 'screech': noise(t, 0.34, 1900, 1400, 0.13 * v, 'bandpass', 6); noise(t, 0.34, 950, 800, 0.06 * v, 'bandpass', 4); break;
    case 'door': tone(t, 0.25, 180, 120, 0.3 * v, 'triangle'); noise(t, 0.2, 400, 200, 0.2 * v, 'lowpass'); break;
  }
}

// ---------- loops (engines, ambience) ----------
class Loop {
  constructor(kind) {
    this.kind = kind; this.g = ctx.createGain(); this.g.gain.value = 0; this.g.connect(kind === 'amb' ? ambBus : sfxBus); this.nodes = [];
  }
}
export function engineLoop(type) {
  if (!ctx) return null;
  const L = new Loop('sfx');
  const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1200; lp.connect(L.g);
  if (type === 'heli') {
    const s = ctx.createBufferSource(); s.buffer = noiseBuf; s.loop = true; const bp = ctx.createBiquadFilter(); bp.type = 'lowpass'; bp.frequency.value = 400; s.connect(bp);
    const am = ctx.createGain(); bp.connect(am); am.connect(lp); const lfo = ctx.createOscillator(); lfo.frequency.value = 18; const lg = ctx.createGain(); lg.gain.value = 0.8; lfo.connect(lg); lg.connect(am.gain); s.start(); lfo.start();
    L.nodes = [s, lfo]; L.rate = lfo.frequency;
  } else if (type === 'jet') {
    const s = ctx.createBufferSource(); s.buffer = noiseBuf; s.loop = true; const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 900; bp.Q.value = 0.6; s.connect(bp); bp.connect(lp);
    const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = 300; const og = ctx.createGain(); og.gain.value = 0.05; o.connect(og); og.connect(lp); s.start(); o.start();
    L.nodes = [s, o]; L.osc = o; L.bp = bp;
  } else {
    // piston engine: the firing note (saw), a sub-octave for body, a rough fifth above it, exhaust noise chopped at the
    // firing rate, and a separate bed of tyre and wind noise that rises with road speed. The filter opens with revs and throttle.
    const o1 = ctx.createOscillator(), o2 = ctx.createOscillator(), o3 = ctx.createOscillator(); o1.type = 'sawtooth'; o2.type = 'square'; o3.type = 'sawtooth';
    const g1 = ctx.createGain(); g1.gain.value = 0.5; const g2 = ctx.createGain(); g2.gain.value = 0.32; const g3 = ctx.createGain(); g3.gain.value = 0.12;
    o1.connect(g1); g1.connect(lp); o2.connect(g2); g2.connect(lp); o3.connect(g3); g3.connect(lp);
    const ex = ctx.createBufferSource(); ex.buffer = noiseBuf; ex.loop = true; const exf = ctx.createBiquadFilter(); exf.type = 'bandpass'; exf.frequency.value = 320; exf.Q.value = 0.8;
    const exg = ctx.createGain(); exg.gain.value = 0; const am = ctx.createGain(); am.gain.value = 0.5; o1.connect(am); am.connect(exg.gain); ex.connect(exf); exf.connect(exg); exg.connect(lp);
    const rd = ctx.createBufferSource(); rd.buffer = noiseBuf; rd.loop = true; const rdf = ctx.createBiquadFilter(); rdf.type = 'lowpass'; rdf.frequency.value = 500; const rdg = ctx.createGain(); rdg.gain.value = 0; rd.connect(rdf); rdf.connect(rdg); rdg.connect(L.g);
    o1.start(); o2.start(); o3.start(); ex.start(); rd.start();
    L.nodes = [o1, o2, o3, ex, rd]; L.osc = o1; L.osc2 = o2; L.osc3 = o3; L.exg = exg; L.rdg = rdg; L.rdf = rdf;
  }
  L.lp = lp; L.type = type; return L;
}
export function updateEngine(L, rpm, load, vol, speedK = 0) {
  if (!L) return; const t = ctx.currentTime;
  L.g.gain.setTargetAtTime(vol, t, 0.05);
  if (L.type === 'heli') L.rate.setTargetAtTime(10 + rpm * 14, t, 0.1);
  else if (L.type === 'jet') { L.osc.frequency.setTargetAtTime(200 + rpm * 900, t, 0.1); L.bp.frequency.setTargetAtTime(500 + rpm * 2500, t, 0.1); }
  else {
    // firing frequency: idle to red line for the engine type; the tone brightens with revs and with an open throttle
    const f = (L.type === 'auto' ? 34 : L.type === 'super' ? 46 : L.type === 'bike' ? 30 : 27) + rpm * (L.type === 'super' ? 250 : L.type === 'bike' ? 210 : L.type === 'auto' ? 110 : 150);
    L.osc.frequency.setTargetAtTime(f, t, 0.045); L.osc2.frequency.setTargetAtTime(f * 0.5, t, 0.045); if (L.osc3) L.osc3.frequency.setTargetAtTime(f * 1.502, t, 0.045);
    L.lp.frequency.setTargetAtTime(420 + rpm * 1900 + load * 1300, t, 0.08);
    if (L.exg) L.exg.gain.setTargetAtTime(0.25 + load * 0.5, t, 0.08);
    if (L.rdg) { const sk = clamp(speedK, 0, 1.6); L.rdg.gain.setTargetAtTime(vol > 0 ? sk * 0.5 : 0, t, 0.2); L.rdf.frequency.setTargetAtTime(350 + sk * 900, t, 0.3); }
    L.g.gain.setTargetAtTime(vol * (0.55 + 0.45 * load + 0.15 * rpm), t, 0.05);
  }
}
// police siren: a wailing two-oscillator tone swept by a slow LFO (one shared voice for the whole pursuit)
export function sirenLoop() {
  if (!ctx) return null;
  const L = new Loop('sfx'), o = ctx.createOscillator(), o2 = ctx.createOscillator(), lfo = ctx.createOscillator(), lg = ctx.createGain(), lg2 = ctx.createGain(), bp = ctx.createBiquadFilter(), mix = ctx.createGain();
  o.type = 'sawtooth'; o2.type = 'triangle'; o.frequency.value = 760; o2.frequency.value = 765 * 1.5; lfo.frequency.value = 0.42; lg.gain.value = 330; lg2.gain.value = 495;
  lfo.connect(lg); lg.connect(o.frequency); lfo.connect(lg2); lg2.connect(o2.frequency);
  bp.type = 'bandpass'; bp.frequency.value = 1100; bp.Q.value = 0.8; mix.gain.value = 0.18; o.connect(bp); o2.connect(bp); bp.connect(mix); mix.connect(L.g);
  o.start(); o2.start(); lfo.start(); L.nodes = [o, o2, lfo]; L.type = 'siren'; return L;
}
export function updateSiren(L, vol) { if (!L) return; L.g.gain.setTargetAtTime(vol, ctx.currentTime, 0.15); }
export function stopLoop(L) { if (!L) return; L.g.gain.setTargetAtTime(0, ctx.currentTime, 0.1); setTimeout(() => { for (const n of L.nodes) try { n.stop(); } catch (e) {} L.g.disconnect(); }, 600); }
const amb = {};
function initAmbience() {
  const mk = (type, f, q) => { const s = ctx.createBufferSource(); s.buffer = noiseBuf; s.loop = true; const fl = ctx.createBiquadFilter(); fl.type = type; fl.frequency.value = f; fl.Q.value = q; const g = ctx.createGain(); g.gain.value = 0; s.connect(fl); fl.connect(g); g.connect(ambBus); s.start(); return { g, fl }; };
  amb.ocean = mk('lowpass', 500, 0.7); amb.wind = mk('bandpass', 700, 0.5); amb.rain = mk('highpass', 2500, 0.3); amb.crowd = mk('bandpass', 900, 1.5); amb.falls = mk('lowpass', 800, 0.5); amb.traffic = mk('lowpass', 250, 0.8);
  amb.t = 0;
}
export function updateAmbience(dt, s) {
  if (!ctx || !amb.ocean) return;
  const t = ctx.currentTime; amb.t += dt;
  const wave = 0.55 + 0.45 * Math.sin(amb.t * 0.7) * Math.sin(amb.t * 0.23);
  amb.ocean.g.gain.setTargetAtTime(s.ocean * 0.35 * wave, t, 0.3);
  amb.wind.g.gain.setTargetAtTime(s.wind * 0.4, t, 0.2); amb.wind.fl.frequency.setTargetAtTime(400 + s.wind * 1400, t, 0.3);
  amb.rain.g.gain.setTargetAtTime(s.rain * 0.3, t, 0.5);
  amb.crowd.g.gain.setTargetAtTime(s.crowd * 0.12 * (0.7 + 0.3 * Math.sin(amb.t * 1.7)), t, 0.4);
  amb.falls.g.gain.setTargetAtTime(s.falls * 0.6, t, 0.3);
  amb.traffic.g.gain.setTargetAtTime(s.traffic * 0.18, t, 0.5);
  // birds by day, crickets at night
  if (s.birds > 0 && R() < dt * 1.5 * s.birds) { const f = 2500 + R() * 2500; tone(t, 0.08, f, f * 1.3, 0.04 * s.birds, 'sine'); tone(t + 0.1, 0.06, f * 1.1, f * 0.9, 0.03 * s.birds, 'sine'); }
  if (s.crickets > 0 && R() < dt * 3 * s.crickets) { for (let k = 0; k < 3; k++) tone(t + k * 0.05, 0.03, 4800, 4700, 0.015 * s.crickets, 'square'); }
  if (s.horns > 0 && R() < dt * 0.15 * s.horns) sfx('horn', 0.25);
}

// ---------- voices (TTS) + subtitles ----------
let speaking = false; const queue = [];
const VOICE = { Vikas: { pitch: 0.92, rate: 1.02 }, Mira: { pitch: 1.18, rate: 1.04 }, Arjun: { pitch: 0.8, rate: 0.98 }, Narrator: { pitch: 1, rate: 0.98 }, NPC: { pitch: 1.05, rate: 1.08 }, Gang: { pitch: 0.75, rate: 1.0 }, Naag: { pitch: 0.4, rate: 0.75 } };
export function say(who, text, onDone) { queue.push({ who, text, onDone }); if (!speaking) nextLine(); }
async function nextLine() {
  const l = queue.shift(); if (!l) { speaking = false; audio.subtitle = null; return; }
  speaking = true; audio.subtitle = { who: l.who, text: l.text, t: performance.now() };
  const v = VOICE[l.who] || VOICE.NPC, minT = 1200 + l.text.length * 55;
  const t0 = performance.now();
  const finish = () => { const wait = Math.max(0, minT - (performance.now() - t0)); setTimeout(() => { l.onDone && l.onDone(); nextLine(); }, wait); };
  if (!audio.voiceOn) return finish();
  try {
    await Promise.race([TextToSpeech.speak({ text: l.text, lang: 'en-US', rate: v.rate, pitch: v.pitch, volume: 1.0, category: 'playback' }), new Promise((r) => setTimeout(r, 9000))]);
  } catch (e) { /* no TTS available: subtitles only */ }
  finish();
}
export function stopVoices() { queue.length = 0; try { TextToSpeech.stop(); } catch (e) {} }
