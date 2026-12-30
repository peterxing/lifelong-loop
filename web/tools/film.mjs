// Films the promo video from the real game. Time only moves when asked, one frame at a time, so it's smooth however long a frame takes to draw.
//   node tools/film.mjs shoot <wide|tall> [scene ...] [--draft[=8]]   the footage, without words. A draft is a few small stills of each scene.
//   node tools/film.mjs words <wide|tall> [--draft]                    the captions, on a clear background
//   node tools/film.mjs cut <wide|tall>                                joins the scenes, the words and the music (py tools/audio/promo.py)
//   node tools/film.mjs cover <wide|tall>                              the picture people see before they press play
// Needs the dev server (npm run dev) and Microsoft Edge. Everything goes in ..\_ll-cache\film beside the project.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import ffmpeg from 'ffmpeg-static';
import { chromium } from 'playwright-core';
import { BEAT, COVER, FORMATS, FPS, SCENES, SHARED, TOTAL, cover, words } from './film-script.mjs';

const [what, format = 'wide', ...rest] = process.argv.slice(2), names = rest.filter((a) => !a.startsWith('--')), draft = rest.find((a) => a.startsWith('--draft'));
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..'), OUT = join(ROOT, '..', '_ll-cache', 'film', format), F = FORMATS[format], URL_ = 'http://localhost:5731/';
if (!F || !['shoot', 'words', 'cut', 'cover'].includes(what)) { console.log('node tools/film.mjs <shoot|words|cut|cover> <wide|tall> [scene ...] [--draft]'); process.exit(1); }
mkdirSync(OUT, { recursive: true });
const frameOf = (beat) => Math.round(beat * BEAT * FPS), still = draft ? Number(draft.split('=')[1] ?? 6) : 0;

/** Takes over the page's clock. Runs before anything else on it. */
function clock() {
  const raf = requestAnimationFrame.bind(window), now = performance.now.bind(performance), film = (window.film = { on: false, clock: 0, q: new Map(), n: 0, anims: new Map(), t: 0, share: 0 });
  let seed = 20261228;
  Math.random = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  window.requestAnimationFrame = (f) => { if (!film.on) return raf(f); film.q.set(++film.n, f); return -film.n; };
  performance.now = () => (film.on ? film.clock : now());
  film.shown = () => new Promise((r) => raf(() => raf(r)));
  film.hold = async () => { film.clock = now(); film.on = true; await film.shown(); };
  film.step = (ms) => {
    film.clock += ms;
    const all = [...film.q.values()];
    film.q.clear();
    for (const f of all) f(film.clock);
    for (const a of document.getAnimations()) { if (!film.anims.has(a)) { a.pause(); film.anims.set(a, film.clock - ms); } a.currentTime = Math.min(film.clock - film.anims.get(a), a.effect.getComputedTiming().endTime); }
  };
  film.ready = async () => { for (let k = 0; k < 3000; k++) { await film.shown(); if (window.game && !game.waiting && !game.middle && game.fade < 0.01) return; } throw new Error('the game never got ready'); };
  film.settled = () => { const n = game.near(), c = game.city, r = Math.min(film.reach ?? engine.q.reach, engine.q.reach); return !c.jobs.length && !game.pending && c.ready(n.x, n.y, r) >= 1 && c.marksReady(n.x, n.y, r); };
  /** After a cut: let the streets arrive and the light meter settle, without time passing. */
  film.settle = async () => {
    for (let k = 0; k < 900 && !film.settled(); k++) { film.step(0); await film.shown(); }
    game.city.skyAt.time = -9;  // the plain stand-ins for far-off towers are only sorted out twice a second, and no time is passing
    film.step(0);
    for (let k = 0; k < 14; k++) engine.frame(0, game.near(), true);
  };
  film.next = async (k, count, ms, late = 0) => {
    film.t = k * ms / 1000 + late + 0.0166; film.share = k / Math.max(1, count - 1); film.k = k;  // late: cuts fall between frames, so a scene's first frame isn't quite its first moment. Half a frame on top, so everything rounds the same way
    film.each?.(film.t, film.share);
    film.step(ms);
    if (film.cutting) { film.cutting = false; await film.settle(); film.step(0); }
    for (let i = 0; i < 300 && !film.settled(); i++) { await film.shown(); film.step(0); }
    await film.shown();
  };
  /** Our own camera: film.cam = () => ({ at, to, fov }), in map metres, with fov across the picture. */
  film.direct = () => {
    const was = game.frame.bind(game), near = game.near.bind(game);
    engine.adapt = () => {};
    game.updateTitle = () => {};
    game.near = () => film.near?.() ?? near();
    game.frame = (dt, I) => {
      if (!film.cam) {
        was(dt, I);
        if (film.shift) { engine.shift = film.shift; engine.see(game.view.at, game.view.look, game.view.fov); }  // slide the picture over, to leave room for words
        return;
      }
      const { at, to, fov, roll = 0 } = film.cam(), v = to.map((c, i) => c - at[i]), n = Math.hypot(...v);
      game.view = { at, look: v.map((c) => c / n), fov };
      engine.shift = film.shift ?? 0;
      engine.see(at, game.view.look, fov, roll);
      if (film.way === undefined) game.city.clearWay(false);
    };
  };
  Object.assign(film, {
    mix: (a, b, t) => (Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * t) : a + (b - a) * t),
    ease: (t, a = 0, b = 1) => { const x = Math.min(1, Math.max(0, (t - a) / (b - a))); return x * x * x * (x * (6 * x - 15) + 10); },
    /** A smooth path through points: [[time, ...values], ...]. */
    path(points, t) {
      const n = points.length;
      if (t <= points[0][0]) return points[0].slice(1);
      if (t >= points[n - 1][0]) return points[n - 1].slice(1);
      let i = 0;
      while (t > points[i + 1][0]) i++;
      const p = points[i], q = points[i + 1], h = q[0] - p[0], u = (t - p[0]) / h, slope = (k, j) => (k === 0 || k === n - 1 ? 0 : (points[k + 1][j] - points[k - 1][j]) / (points[k + 1][0] - points[k - 1][0]));
      return p.slice(1).map((v, j) => { const m0 = slope(i, j + 1) * h, m1 = slope(i + 1, j + 1) * h; return (2 * u ** 3 - 3 * u * u + 1) * v + (u ** 3 - 2 * u * u + u) * m0 + (3 * u * u - 2 * u ** 3) * q[j + 1] + (u ** 3 - u * u) * m1; });
    },
    /** Points along a road's lane, from where the bus is, so it can drive itself. */
    lane(x, y, dir, metres, lane = 0) {
      const w = game.world, out = [[x, y]];
      let d = dir;
      for (let far = 0; far < metres; far += 5) {
        const h = w.nearestRoad(x + d[0] * 5, y + d[1] * 5, 3, 16, game.bus.z), along = h ? h.dir[0] * d[0] + h.dir[1] * d[1] : 0;
        if (!h || Math.abs(along) < 0.8) { x += d[0] * 5; y += d[1] * 5; } else {
          const on = along >= 0, s = w.laneSide(h.road, lane, on), l = [-h.dir[1], h.dir[0]];
          x = h.x + l[0] * s; y = h.y + l[1] * s;
          d = on ? h.dir : [-h.dir[0], -h.dir[1]];
        }
        out.push([x, y]);
      }
      return out;
    },
  });
}

const launch = () => chromium.launch({ channel: 'msedge', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', '--force-color-profile=srgb', '--hide-scrollbars'] });
/** Pictures in, a film out. */
function reel(file, args, input = ['-f', 'image2pipe', '-c:v', 'png', '-r', String(FPS), '-i', '-']) {
  const p = spawn(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', ...input, ...args, file], { stdio: ['pipe', 'inherit', 'inherit'] }), done = new Promise((r, j) => p.on('close', (c) => (c ? j(new Error(`ffmpeg ${c}`)) : r())));
  return { add: (b) => new Promise((r) => (p.stdin.write(b) ? r() : p.stdin.once('drain', r))), end: () => { p.stdin.end(); return done; } };
}

if (what === 'shoot') {
  for (const s of SCENES.filter((x) => !names.length || names.includes(x.name))) {
    const browser = await launch(), scale = still ? F.scale * 0.6 : F.scale, page = await browser.newPage({ viewport: { width: F.w, height: F.h }, deviceScaleFactor: scale });
    page.on('pageerror', (e) => console.log('  !', String(e.stack).slice(0, 400)));
    page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|THREE\./.test(m.text())) console.log('  ?', m.text().slice(0, 200)); });
    await page.addInitScript(clock);
    await page.goto(`${URL_}?test&nosave&q=3`);
    await page.evaluate(async ([sharp, touch, text]) => { await film.ready(); film.direct(); engine.ratio = sharp; engine.resize(); if (touch) input.touch = true; document.documentElement.style.setProperty('--text', text); }, [still ? scale : scale * F.sharp, format === 'tall', F.text]);
    await page.addStyleTag({ content: `.corner, .toasts, .keys, .curtain, .shade { display: none !important; } ${s.ui ? '' : '#ui, #ui * { visibility: hidden !important; }'} ${s.css?.[format] ?? s.css ?? ''}` });
    await page.evaluate((all) => { film.scenes = Object.fromEntries(Object.entries(all).map(([k, code]) => [k, (0, eval)(`(${code})`)])); }, Object.fromEntries(Object.entries(SHARED).map(([k, f]) => [k, String(f)])));
    const t0 = Date.now(), first = frameOf(s.from), count = frameOf(s.to) - first;
    if (still) for (const f of readdirSync(OUT)) if (f.startsWith(`draft-${s.name}-`)) rmSync(join(OUT, f));
    await page.evaluate(s.begin, format === 'tall');
    await page.evaluate(async (early) => { await film.hold(); film.t = film.share = 0; film.each?.(0, 0); await film.settle(); for (let k = 0; k < early; k++) await film.next(0, 2, 1000 / 30); }, (s.before ?? 0) * FPS);
    const cdp = await page.context().newCDPSession(page), late = first / FPS - s.from * BEAT, step = (k) => page.evaluate(([a, b, c, d]) => film.next(a, b, c, d), [k, count, 1000 / FPS, late]), shot = async () => Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false })).data, 'base64');
    if (still) {
      // Every frame still happens, because the game's own movement builds up, but only a few are kept.
      const keep = new Set(Array.from({ length: still }, (_, i) => Math.round(i / Math.max(1, still - 1) * (count - 1))));
      for (let k = 0, j = 0; k < count; k++) { await step(k); if (keep.has(k)) writeFileSync(join(OUT, `draft-${s.name}-${j++}@${first + k}.png`), await shot()); }
    } else {
      const r = reel(join(OUT, `${s.name}.mp4`), ['-c:v', 'libx264', '-crf', '11', '-preset', 'fast', '-pix_fmt', 'yuv444p', '-r', String(FPS)]);
      for (let k = 0; k < count; k++) { await step(k); await r.add(await shot()); }
      await r.end();
    }
    console.log(`${s.name}: ${count} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    await browser.close();
  }
}

if (what === 'words') {
  const browser = await launch(), page = await browser.newPage({ viewport: { width: F.w, height: F.h }, deviceScaleFactor: F.scale });
  page.on('pageerror', (e) => console.log('  !', String(e.stack).slice(0, 400)));
  await page.route('**/blank.html', (r) => r.fulfill({ contentType: 'text/html', body: '<!doctype html><title>Words</title>' }));  // on the dev server's address, so the fonts load
  await page.goto(`${URL_}blank.html`);
  await page.evaluate(words, [format, BEAT, URL_]);
  await page.evaluate(() => document.fonts.ready);
  const cdp = await page.context().newCDPSession(page), all = frameOf(TOTAL);
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  const shot = async (k) => { await page.evaluate((t) => { draw(t); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); }, k / FPS); return Buffer.from((await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false })).data, 'base64'); };
  if (still) {
    // Over the draft stills, to see how they sit.
    for (const f of readdirSync(OUT).filter((x) => /^draft-.*@\d+\.png$/.test(x))) {
      await page.evaluate((src) => { document.documentElement.style.background = `url(${src}) 0 0 / 100% 100%`; }, `data:image/png;base64,${readFileSync(join(OUT, f)).toString('base64')}`);
      writeFileSync(join(OUT, f.replace('draft-', 'with-').replace(/@\d+/, '')), await shot(Number(f.match(/@(\d+)/)[1])));
    }
    await browser.close();
    process.exit(0);
  }
  const t0 = Date.now(), r = reel(join(OUT, 'words.mov'), ['-c:v', 'png', '-pix_fmt', 'rgba']);
  for (let k = 0; k < all; k++) await r.add(await shot(k));
  await r.end();
  console.log(`words: ${all} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  await browser.close();
}

if (what === 'cut') {
  const music = join(ROOT, '..', '_ll-cache', 'film', 'promo.wav'), list = join(OUT, 'scenes.txt'), file = join(OUT, `lifelong-loop-${format}.mp4`);
  const lost = [...SCENES.map((s) => join(OUT, `${s.name}.mp4`)), join(OUT, 'words.mov'), music].filter((f) => !existsSync(f));
  if (lost.length) throw new Error(`Make these first: ${lost.join(', ')}`);
  writeFileSync(list, SCENES.map((s) => `file '${join(OUT, `${s.name}.mp4`).replaceAll('\\', '/')}'`).join('\n'));
  const size = `${F.w * F.scale}x${F.h * F.scale}`, r = spawnSync(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', '-stats', '-f', 'concat', '-safe', '0', '-i', list, '-i', join(OUT, 'words.mov'), '-i', music,
    '-filter_complex', `[0:v][1:v]overlay=format=yuv444:shortest=1,scale=${size.replace('x', ':')}:out_color_matrix=bt709:out_range=tv,format=yuv420p[v]`, '-map', '[v]', '-map', '2:a',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-profile:v', 'high', '-g', String(FPS * 2), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', String(frameOf(TOTAL) / FPS), '-movflags', '+faststart', '-metadata', 'title=Lifelong Loop', '-metadata', 'comment=Map data (c) OpenStreetMap contributors', file], { stdio: 'inherit' });
  rmSync(list, { force: true });
  if (r.status) process.exit(r.status);
  console.log(file);
}

if (what === 'cover') {
  const scene = SCENES.find((s) => s.name === COVER.scene), file = join(OUT, `cover-${format}.jpg`);
  const { stdout } = spawnSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-ss', String((COVER.beat - scene.from) * BEAT), '-i', join(OUT, `${scene.name}.mp4`), '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], { maxBuffer: 1 << 28 });
  const browser = await launch(), page = await browser.newPage({ viewport: { width: F.w, height: F.h }, deviceScaleFactor: F.scale });
  await page.route('**/blank.html', (r) => r.fulfill({ contentType: 'text/html', body: '<!doctype html><title>Cover</title>' }));
  await page.goto(`${URL_}blank.html`);
  await page.evaluate(cover, [format, URL_, `data:image/png;base64,${stdout.toString('base64')}`]);
  await page.evaluate(async () => { await Promise.all([...document.fonts].map((f) => f.load())); });
  await page.screenshot({ path: file, type: 'jpeg', quality: 94 });
  await browser.close();
  console.log(file);
}
