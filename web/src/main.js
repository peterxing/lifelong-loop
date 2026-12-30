// Starts the game in the browser.
import './style.css';
import './mrt.css';
import './bike.css';
import './air.css';
import { Engine } from './engine.js';
import { Game } from './game.js';
import { Input } from './input.js';
import { button, h } from './kit.js';
import { trap } from './panels.js';
import { profile } from './profile.js';
import { Screens } from './screens.js';
import { sound } from './sound.js';
import { guide, newestGuide } from './story.js';

const query = new URLSearchParams(location.search), canvas = document.getElementById('view'), root = document.getElementById('ui'), first = document.getElementById('first');
const facts = newestGuide();  // the family guide is checked every day, so ask for today's
if (query.has('nosave')) profile.keep = false; else profile.load();
document.documentElement.style.setProperty('--text', profile.data.text);
document.body.classList.toggle('calm', profile.data.calm);

/** A link ending in #guide/ite opens the guide at that stage. */
function linked() {
  const [, stage] = location.hash.match(/^#guide\/?(\w*)/) ?? [];
  return stage && !guide.stages.some((s) => s.id === stage) ? '' : stage;
}

/** No 3D here? The guide for families still works. */
function without(why) {
  first?.remove();
  canvas.remove();
  root.replaceChildren();
  const stub = { panel: '', mode: 'title', stageId: '', rooms: [], open(p) { this.panel = p; }, toasts: [], fade: 0, travel: '', world: {}, engine: {}, playerPos: [0, 0] }, ui = new Screens(root, stub, { touch: false });
  ui.curtain.remove();
  const page = h('main.sorry', h('h1', 'Lifelong Loop'), h('p', why), h('p', 'The guide for families works without it: what to know, and what to do, from preschool to coming back as an adult.'), button('Open the guide', { icon: 'book', kind: 'go', big: true }, () => { stub.panel = 'guide'; }), h('p', h('a', { href: 'https://github.com/peterxing/lifelong-loop' }, 'About the game')));
  document.body.insertBefore(page, root);
  ui.build = () => {};
  const tick = () => { ui.update(0); requestAnimationFrame(tick); };
  const at = linked();
  if (at !== undefined) { ui.guideStage = at; stub.panel = 'guide'; }
  addEventListener('keydown', (e) => { if (e.key === 'Escape') stub.panel = ''; });
  trap(root);
  tick();
  facts.then(() => { ui.lastPanel = ''; });
}

async function start() {
  let engine;
  try {
    if (!canvas.getContext || !document.createElement('canvas').getContext('webgl2')) throw new Error('no webgl2');
    engine = new Engine(canvas, query.has('q') ? Number(query.get('q')) : profile.data.quality, profile.data.least);
    engine.onLower = (level) => { profile.data.least = level; profile.save(); };
  } catch (e) {
    console.warn(e);
    return without("This browser can't draw the 3D city. It needs WebGL 2, which newer versions of Chrome, Edge, Firefox and Safari have. If yours does too, check that hardware acceleration is switched on.");
  }
  const input = new Input(canvas), say = first?.querySelector('p'), bar = first?.querySelector('.bar span');
  try {
    await engine.load((v) => { if (bar) bar.style.width = `${4 + v * 40}%`; });
  } catch (e) {
    console.error(e);
    if (say) say.replaceChildren("The map didn't arrive. Check your connection, then ", h('a', { href: location.href, onclick: (x) => { x.preventDefault(); location.reload(); } }, 'try again'), '.');
    return;
  }
  const game = new Game(engine, input), ui = new Screens(root, game, input);
  trap(root);
  sound.setMusic('mus_title');
  game.go('title');
  game.jump = true;
  if (query.has('test')) Object.assign(window, { game, ui, engine, profile, sound, input });

  const stage = linked();
  if (stage !== undefined) { ui.guideStage = stage; game.open('guide'); }
  facts.then(() => { if (game.panel === 'guide') { ui.keepScroll = true; ui.lastPanel = 'guide|'; } });

  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); profile.save(); setTimeout(() => location.reload(), 600); });
  document.addEventListener('visibilitychange', () => { sound.hide(document.hidden); if (document.hidden) { profile.save(); input.down.clear(); input.clear(); } });

  let last = performance.now(), shown = false;
  const tick = (now) => {
    requestAnimationFrame(tick);
    const ms = Math.max(0, now - last), dt = Math.min(0.25, ms / 1000);  // the clock can step back a little, and nothing here can run backwards
    last = now;
    input.read(game, dt);
    game.update(dt);
    // The test robot can ask for several steps a frame, to play the whole journey quickly.
    for (let i = 1; i < (window.hurry ?? 1); i++) { input.read(game, dt); game.update(dt); engine.city.clock += dt; }
    ui.update(dt);
    if (!game.waiting) engine.adapt(ms);  // before drawing: a change of sharpness clears the picture
    engine.frame(dt, game.near(), game.waiting || game.fade > 0.9);
    if (shown) return;
    if (bar) bar.style.width = `${44 + 56 * game.arriving}%`;
    if (!game.waiting) { shown = true; first?.classList.add('gone'); setTimeout(() => first?.remove(), 900); }
  };
  requestAnimationFrame(tick);
}
start();
