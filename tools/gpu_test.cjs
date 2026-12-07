// Real-GPU test for Lumen City: runs the built game (dist/) in Electron on this machine's graphics card, plays test scenarios,
// saves a picture of each and the in-game stress test's frame rates. The cloud sandbox has no GPU; this is run on the owner's PC.
// Usage (from the repo root, after `npm run build`):
//   npx electron tools/gpu_test.cjs [--quality ultra|high|low] [--only a,b,c] [--out test-out-gpu] [--bench] [--size 1920x1080] [--show]
// Writes <out>/<scenario>.png and <out>/report.json ({ gpu, scenarios: {name: {ms, last}}, bench, errors }).
const { app, BrowserWindow } = require('electron');
const path = require('path'), fs = require('fs');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 && process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : d; };
const has = (k) => process.argv.includes('--' + k);
const Q = arg('quality', 'ultra'), ONLY = arg('only', ''), OUT = path.resolve(arg('out', 'test-out-gpu')), [W, H] = arg('size', '1920x1080').split('x').map(Number);
for (const s of ['ignore-gpu-blocklist', 'enable-gpu-rasterization', 'force_high_performance_gpu', 'disable-renderer-backgrounding', 'disable-background-timer-throttling']) app.commandLine.appendSwitch(s);
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
fs.mkdirSync(OUT, { recursive: true });
const report = { quality: Q, size: [W, H], scenarios: {}, errors: [], started: new Date().toISOString() };
const save = () => fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 1));
app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: W, height: H, useContentSize: true, show: has('show'), backgroundColor: '#000', title: 'Lumen City GPU test',
    webPreferences: { contextIsolation: true, nodeIntegration: false, backgroundThrottling: false, offscreen: !has('show') } });
  // without --show the page is drawn off screen (still on the graphics card): a hidden window gets no animation frames at all
  if (!has('show')) win.webContents.setFrameRate(60);
  const wc = win.webContents, js = (code) => wc.executeJavaScript(code, true);
  wc.on('console-message', (e, level, msg) => { if (level >= 3) report.errors.push(String(msg).slice(0, 300)); });
  wc.on('render-process-gone', (e, d) => { report.errors.push('renderer gone: ' + d.reason); save(); app.exit(2); });
  const t0 = Date.now();
  await win.loadFile(path.join(__dirname, '..', 'dist', 'index.html'), { query: { test: '1', quality: Q, platform: 'desktop' } });
  try {
    for (let i = 0; i < 900; i++) { if (await js('!!(window.__TEST && window.__TEST.ready === true)')) break; await new Promise((r) => setTimeout(r, 500)); }
    report.bootS = +((Date.now() - t0) / 1000).toFixed(1);
    report.gpu = await js(`(() => { const g = window.__TEST.game.renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : g.getParameter(g.RENDERER); })()`);
    let names = await js('window.__TEST.scenarios'); if (ONLY) { const o = ONLY.split(','); names = o.filter((n) => names.includes(n)); }
    // warm the card up first: the first frames after loading still compile programs and would read as 6 fps
    await js(`(() => { const g = window.__TEST.game; for (let i = 0; i < 30; i++) { g.update(1 / 30); g.render(); } g.renderer.getContext().finish(); })()`);
    for (const n of names) {
      try {
        await js('window.__TEST.last = null');
        const r = await js(`window.__TEST.run(${JSON.stringify(n)})`), last = await js('window.__TEST.last');
        // real frame time on this card: 40 frames of the scene as the scenario left it
        const ms = await js(`(() => { const g = window.__TEST.game, gl = g.renderer.getContext(); const a = performance.now(); for (let i = 0; i < 40; i++) g.render(); gl.finish(); return (performance.now() - a) / 40; })()`);
        const img = await wc.capturePage(); fs.writeFileSync(path.join(OUT, n + '.png'), img.toPNG());
        report.scenarios[n] = { ms: r.ms, frameMs: +ms.toFixed(2), fps: Math.round(1000 / ms), last };
      } catch (e) { report.errors.push(n + ': ' + String(e).slice(0, 300)); }
      save();
    }
    if (has('bench')) { try { report.bench = await js('window.__TEST.bench(3, 1/30)'); } catch (e) { report.errors.push('bench: ' + String(e).slice(0, 300)); } }
  } catch (e) { report.errors.push('run: ' + String(e).slice(0, 300)); }
  report.finished = new Date().toISOString(); save(); app.exit(report.errors.length ? 1 : 0);
});
