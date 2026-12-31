// Every screen: the title, the drive, the talk, the five steps of a loop, the passport and the explorer.
// The words match the Unreal game's. Panels (guide, map, settings and so on) are in panels.js.
import * as THREE from 'three';
import { MapView, SimView } from './draw.js';
import { button, choice, clock, dial, h, icon, kindName, link, niceDate, pick, pill, row, signed, stars } from './kit.js';
import { panels } from './panels.js';
import { profile } from './profile.js';
import { airScreens } from './screens-air.js';
import { bikeScreens } from './screens-bike.js';
import { railScreens } from './screens-mrt.js';
import { WEEKS } from './sim.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { min, max, abs, round, sin } = Math, clamp = (v, lo, hi) => min(hi, max(lo, v));
const PICKS = [['What it looks at', 'eye'], ['What it does', 'touch'], ['Who decides', 'hands']];
const FIX = { mirage: 'Give hints before answers, and ask them to try it alone', trust: "Keep less data, show what's kept, and ask people what they'd change", waiting: 'Make time for a person to talk to everyone it flagged', struggling: 'Take one step back, so practice is within reach', coasting: 'Make the practice a little harder', forgetting: 'Bring older ideas back more often' };
const tenths = (v) => `${round(v * 10)} in 10`;
const DIALS = [
  { key: 'challenge', name: 'How hard the practice is', pic: 'tune', why: 'Too easy is dull. Too hard is stressful.', low: 0.60, high: 0.96, says: (c) => (c < 0.69 ? 'Hard' : c < 0.87 ? 'A stretch' : 'Easy') + `: right about ${tenths(c)}` },
  { key: 'spacing', name: 'How often old ideas come back', pic: 'replay', why: 'Meeting an idea again after a gap makes it last.', low: 0, high: 0.8, says: (s) => (s < 0.08 ? 'Never: always something new' : s < 0.6 ? `${round(s * 10)} of every 10 go back to old ideas` : `${round(s * 10)} of every 10: mostly going back`) },
  { key: 'checkIns', name: 'Chats with a person', pic: 'hands', why: "They help people who are stuck or low, but they take someone's time.", low: 0, high: 3, step: 0.05, says: (c) => (c < 0.25 ? 'None planned' : c < 1.5 ? 'About one a week, for those who need it' : c < 2.5 ? 'About two a week, for those who need it' : 'About three a week. That takes real time') },
];
export const KINDS = [['preschool', 'Preschools'], ['primary', 'Primary'], ['secondary', 'Secondary'], ['jc', 'JC and MI'], ['sped', 'Special education'], ['polytechnic', 'Polytechnics'], ['ite', 'ITE'], ['university', 'Universities'], ['adult', 'Adult learning'], ['library', 'Libraries'], ['town', 'Towns']];
export const kindLabel = (k) => KINDS.find(([id]) => id === k)?.[1] ?? '';
const GO = { bus: 'bus', mrt: 'train', bike: 'bike' };

export class Screens {
  constructor(root, game, input) {
    Object.assign(this, { game, input, live: [], last: '', lastPanel: '', guideStage: '', guideFor: '', findKind: 'preschool', findText: '', chosen: null, saidToasts: '' });
    root.append(this.shade = h('div.shade', { 'aria-hidden': 'true' }), this.host = h('div.host'), this.toasts = h('div.toasts', { role: 'status', 'aria-live': 'polite' }), this.panelHost = h('div.panels'), this.curtain = this.makeCurtain(), this.quiet = h('div.unseen', { 'aria-live': 'polite' }));
  }

  makeCurtain() {
    this.bar = h('span');
    this.share = h('p', { role: 'status' });
    return h('div.curtain', h('div.wait', h('h1', 'Lifelong Loop'), this.share, h('div.bar', this.bar)));
  }

  /** Runs every frame and writes to the page only when something changed. */
  bind(get, put) { let was; this.live.push(() => { const v = get(); if (v !== was) { was = v; put(v); } }); }
  text(tag, get) { const e = h(tag); this.bind(get, (v) => { e.textContent = v; }); return e; }
  show(e, get) { this.bind(() => !!get(), (v) => { e.hidden = !v; }); return e; }

  key() {
    const g = this.game;
    return [g.mode, g.stageId, g.room, g.mode === 'design' ? `${g.slot}${g.picks}` : '', g.mode === 'notice' && g.noticePick, g.mode === 'recall' && g.recallPick, g.travel, g.mode === 'walk' ? g.roomsDone : '', g.mode === 'explore' && this.chosen?.n, this.input.touch, g.metro?.scene, g.cycle?.scene, g.pilot?.scene, g.arrivals?.scene, /title|explore/.test(g.mode) && `${!!g.rail}${!!g.cycle?.rides}${!!g.planes}`].join('|');
  }

  update(dt) {
    const g = this.game, k = this.key();
    if (k !== this.last) { this.last = k; this.build(); }
    const p = `${g.panel}|${this.guideStage}|${this.guideFor}`;
    if (p !== this.lastPanel) {
      const opening = g.panel && !this.lastPanel.startsWith(g.panel + '|');
      if (opening && !this.lastPanel.split('|')[0]) this.back = document.activeElement;
      this.lastPanel = p;
      this.panelLive = [];
      const was = this.panelHost.querySelector('.scroll.main')?.scrollTop, list = this.panelHost.querySelector('.guide nav'), at = list && [list.scrollLeft, list.scrollTop], e = g.panel ? panels[g.panel](this, g) : null;
      this.panelHost.replaceChildren(...(e ? [e] : []));
      if (e && !opening) e.style.animation = 'none';  // it's already open: only what's inside changes
      this.host.inert = !!g.panel;
      if (e && opening) e.querySelector('[data-first]')?.focus({ preventScroll: true });
      if (!opening && was && this.keepScroll) this.panelHost.querySelector('.scroll.main').scrollTop = was;
      this.keepScroll = false;
      // The guide's list of stages is longer than a small screen: it stays where it was, with the one you're reading in view.
      const stage = this.panelHost.querySelector('.guide nav .on');
      if (stage) { if (at) [stage.parentElement.scrollLeft, stage.parentElement.scrollTop] = at; stage.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
      if (!g.panel) this.back?.focus?.({ preventScroll: true });
      document.body.classList.toggle('paneled', !!g.panel);
    }
    for (const f of this.live) f(dt);
    for (const f of this.panelLive ?? []) f(dt);
    const said = g.toasts.map((t) => t.text).join('|');
    if (said !== this.saidToasts) {
      this.saidToasts = said;
      const old = new Map([...this.toasts.children].map((e) => [e.dataset.text, e]));
      this.toasts.replaceChildren(...g.toasts.map((t) => old.get(t.text) ?? h(`div.toast${t.kaki ? '.kaki' : ''}`, { data: { text: t.text } }, h('span.face', icon(t.kaki ? 'smile' : 'bus')), h('p', t.text))));
    }
    const f = clamp(g.fade, 0, 1), o = f * f * (3 - 2 * f), wait = g.waiting && g.fade > 0.98 && g.waitClock > 0.7;
    if (o !== this.wasFade) { this.wasFade = o; this.curtain.style.opacity = o.toFixed(3); this.curtain.style.visibility = o > 0.002 ? 'visible' : 'hidden'; }
    this.curtain.classList.toggle('waiting', wait);
    this.panelHost.classList.toggle('over', g.mode === 'title');  // the view changes by itself there, and mustn't hide what someone's reading
    if (wait) { const n = Math.floor(g.arriving * 100); if (n !== this.wasShare) { this.wasShare = n; this.share.textContent = `Laying out the streets of Singapore: ${n}%`; this.bar.style.width = `${n}%`; } }
  }

  build() {
    const g = this.game, rail = g.flying ? (g.pilot.phase === 'watch' ? 'airWatch' : g.mode === 'ride' ? 'airRide' : 'airRoam') : g.landed ? 'hall' : g.railed ? (g.mode === 'ride' ? 'railRide' : 'railRoam') : g.biked ? (g.mode === 'ride' ? 'bikeRide' : 'bikeRoam') : g.mode === 'explore' && g.travel === 'mrt' ? 'railMap' : '', now = `${rail}|${g.mode}|${g.room}|${g.stageId}|${g.metro?.phase === 'off'}`, fresh = now !== this.built;
    this.built = now;
    this.live = [];
    const s = this[rail || (g.mode === 'finale' ? 'talk' : g.mode)]();
    // Where the board along the bottom begins, so the camera can keep people above it.
    const board = s.querySelector('.board, .card.wide');
    let look = 0;
    if (board) this.live.push((dt) => { if ((look -= dt) < 0) { look = 0.3; g.boardTop = board.getBoundingClientRect().top / innerHeight; } });
    s.classList.toggle('fresh', fresh);
    this.host.replaceChildren(s);
    document.body.dataset.mode = g.mode;
    document.body.classList.toggle('touch', this.input.touch);
    document.body.classList.toggle('biking', !!g.biked);
    document.body.classList.toggle('flying', !!g.flying);
    const say = s.querySelector('[data-say]');
    if (fresh && say) this.quiet.textContent = say.textContent;
    if (this.after) { const e = s.querySelector(this.after); this.after = ''; e?.focus({ preventScroll: true }); }
  }

  /** After a choice made with the keyboard, the next button gets its attention. */
  chose(e, act, next) { if (!e.detail) this.after = next; else e.currentTarget.blur(); act(); }

  corner(skip) {
    const g = this.game;
    return h('div.corner', skip && button(g.mode !== 'ride' ? 'Skip' : g.landed ? 'Skip' : g.flying ? 'Skip the flight' : g.railed || g.biked ? 'Skip the ride' : 'Skip the drive', { icon: 'skip', kind: 'glass', key: 'K' }, () => (g.mode === 'ride' ? g.skipRide() : g.skipTalk())),
      button('', { icon: 'book', kind: 'glass', tip: 'Onboarding guide' }, () => this.openGuide(g.stageId)), button('', { icon: 'map', kind: 'glass', tip: 'Map (M)' }, () => g.open('map')), button('', { icon: 'menu', kind: 'glass', tip: 'Menu (Esc)' }, () => g.open('pause')));
  }
  openGuide(stage) { if (stage) this.guideStage = stage; this.game.open('guide'); }

  // ---------------------------------------------------------------- title
  /** Between stops you can drive the bus, take the train or ride a bike. The choice is remembered. */
  travelPick() {
    const g = this.game, ways = [['bus', 'Bus', 'bus'], g.rail && ['mrt', 'MRT', 'train'], g.cycle?.rides && ['bike', 'Bike', 'bike']].filter(Boolean);
    return ways.length > 1 && h('div.travel', h('span', 'Between stops, go by'), pick('How to travel between stops', ways, g.by, (v) => { profile.data.by = v; profile.save(); const go = this.host.querySelector('.b.go .ic'); go?.replaceWith(icon(GO[v])); }));
  }

  title() {
    const g = this.game, begun = profile.begun, next = g.nextUp;
    const route = h('ol.route', { 'aria-label': 'The ten stops' }, story.stages.map((s, i) => {
      const got = profile.starsFor(s.id), most = story.scenesFor(s.id).length * 3, done = profile.data.stages[s.id]?.finished;
      return h('li', h(`button.stop${done ? '.done' : ''}`, { type: 'button', 'aria-label': `Go to stop ${i + 1}, ${s.name}. ${got ? `${got} of ${most} stars so far` : s.age}`, onclick: () => { sound.wake(); g.rideTo(s.id); } }, h('span.dot', done && icon('check')), h('b', s.name), h('small', got ? `${got} of ${most} stars` : s.age)));
    }));
    return h('main.screen.title', h('div.lead', h('h1', { 'data-say': '' }, 'Lifelong Loop'), h('p.sub', 'Cross Singapore by bus, MRT or bike, from preschool to coming back as an adult. Stop where learning could go better, and design an AI helper that keeps people in charge.'),
          h('div.menu', button(begun && next ? `Continue to ${next.name}` : begun ? 'Ride again from stop 1' : 'Start the journey', { icon: GO[g.by], kind: 'go', key: 'Enter', wide: true, big: true, auto: true }, () => g.start()), this.travelPick(),
        g.planes && button(profile.data.stages.overseas?.finished ? 'Fly in from overseas again' : 'Coming from overseas? Fly in', { icon: 'landing', kind: 'glass.abroad', wide: true }, () => g.rideTo('overseas')),
        button('Explore the island', { icon: 'explore', kind: 'glass', wide: true }, () => g.explore()), button('Onboarding guide for families', { icon: 'book', kind: 'glass', wide: true }, () => this.openGuide(this.guideStage)),
        h('div.few', button('Settings', { icon: 'settings', kind: 'glass', small: true }, () => g.open('settings')), button('Credits', { icon: 'info', kind: 'glass', small: true }, () => g.open('credits'))))),
    h('div.line', h('span.badge', { 'aria-hidden': 'true' }, 'LL'), route), h('p.credit', 'Map © ', h('a', { href: 'https://www.openstreetmap.org/copyright', target: '_blank', rel: 'noopener' }, 'OpenStreetMap contributors'), '. Building heights, schools and preschools: data.gov.sg. The people and their stories are made up.'));
  }

  // ---------------------------------------------------------------- on the bus
  ride() {
    const g = this.game, s = g.stage, b = g.bus, total = max(1, g.rideStart), touch = this.input.touch, keys = [['W', 'Go'], ['S', 'Brake'], ['A D', 'Steer'], ['F', 'Doors'], ['C', 'View'], ['H', 'Horn']];
    const bar = h('span');
    this.bind(() => round(clamp(1 - g.togo / total, 0, 1) * 200), (v) => { bar.style.width = `${v / 2}%`; });
    const mini = h('canvas.mini', { role: 'img', 'aria-label': 'Map of the way to the stop' }), map = new MapView(mini, g, { mini: true });
    mini.addEventListener('click', () => g.open('map'));
    let clockIt = 0;
    this.live.push((dt) => { if ((clockIt -= dt) < 0) { clockIt = 0.08; map.draw(); } });
    return h('div.screen.ride',
      h('section.card.where.dark', h('p.over', pill('LL', 'green'), story.stopLabel(s.id)), h('h2', { 'data-say': '' }, s.name), h('p.place', s.place), h('div.bar', bar), this.text('p.strong', () => { const m = g.togo; return m > 950 ? `${(m / 1000).toFixed(1)} km to go` : `${max(0, round(m / 10) * 10)} m to go`; })),
      this.corner(true),
      h('section.card.speed.dark', h('p.big', this.text('b', () => String(round(abs(b.kmh)))), h('span', 'km/h')), this.text('p', () => (b.doorsOpen ? 'Doors open' : b.doorsShut ? 'Doors shut' : 'Doors moving')), this.text('p', () => { const n = b.bumps + b.reds; return n ? (n === 1 ? 'One bump or red light' : `${n} bumps or red lights`) : 'A smooth ride so far'; })),
      mini,
      h('div.low',
        this.show(touch ? button('Open the doors', { icon: 'door', kind: 'go', big: true }, () => this.input.press('f')) : h('p.prompt', 'Press F to open the doors'), () => g.atStop && !b.doorsOpen && b.doorGoal < 0.5),
        this.show(this.text('p.ahead', () => `Stop in the yellow box, ${max(1, round(b.remaining))} m ahead`), () => !g.atStop && !g.later && b.remaining < 90 && b.remaining > 1),
        this.show(h('div.said', this.text('b', () => story.nameOf(g.rideBy || 'kaki')), this.text('p', () => g.rideLine)), () => g.rideLine),
        !touch && h('p.keys', { 'aria-hidden': 'true' }, keys.map(([k, t]) => h('span', h('kbd', k), t)))),
      touch && this.pedals());
  }

  /** On a phone or tablet: pedals under the right thumb, steering under the left. */
  pedals() {
    const I = this.input, hold = (label, cls, key, value = 1) => {
      const b = h(`button.pedal.${cls}`, { type: 'button' }, label), on = (e) => { e.preventDefault(); b.setPointerCapture(e.pointerId); I.held[key] = value; b.classList.add('down'); sound.wake(); }, off = () => { I.held[key] = 0; b.classList.remove('down'); };
      b.addEventListener('pointerdown', on);
      for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, off);
      b.addEventListener('contextmenu', (e) => e.preventDefault());
      return b;
    };
    return h('div.touchpad', this.stick('Steer', true), h('div.side', button('', { icon: 'camera', kind: 'glass', tip: 'Change the view' }, () => I.press('c')), button('', { icon: 'horn', kind: 'glass', tip: 'Horn' }, () => I.press('h')), this.game.mode === 'explore' && button('', { icon: 'door', kind: 'glass', tip: 'Doors' }, () => I.press('f'))), h('div.pedals', hold('Brake', 'brake', 'brake'), hold('Go', 'go', 'gas')));
  }

  /** A thumb stick. flat: only left and right count. */
  stick(label, flat = false) {
    const I = this.input, knob = h('span.knob'), pad = h(`div.stick${flat ? '.flat' : ''}`, { role: 'application', 'aria-label': label }, knob, h('small', label)), set = (x, y) => { I.stick = [x, flat ? 0 : -y]; knob.style.transform = `translate(${x * 2.1}rem, ${flat ? 0 : y * 2.1}rem)`; };
    let id = null;
    const move = (e) => { const r = pad.getBoundingClientRect(), k = r.width / 2, x = (e.clientX - r.left - k) / k, y = (e.clientY - r.top - r.height / 2) / k, d = max(1, Math.hypot(x, y)); set(x / d, y / d); };
    pad.addEventListener('pointerdown', (e) => { e.preventDefault(); id = e.pointerId; pad.setPointerCapture(id); sound.wake(); move(e); });
    pad.addEventListener('pointermove', (e) => { if (e.pointerId === id) move(e); });
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) pad.addEventListener(n, () => { id = null; set(0, 0); });
    return pad;
  }

  // ---------------------------------------------------------------- talking
  talk() {
    const g = this.game, words = h('p.words', { 'aria-hidden': 'true' }), rest = h('span.later'), typed = h('span'), name = h('span.name'), box = h('button.card.speech', { type: 'button', data: { auto: '1' }, 'aria-label': 'Next line' }, name, words, this.show(h('span.go', { 'aria-hidden': 'true' }, this.input.touch ? 'Tap' : 'Space', icon('next')), () => g.lineDone));
    words.append(typed, rest);
    // The whole line is laid out from the start, so words don't jump to the next row while they're being typed.
    this.bind(() => `${g.lineAt}|${g.shown}`, () => { const l = g.line; typed.textContent = l ? l.say.slice(0, g.shown) : ''; rest.textContent = l ? l.say.slice(g.shown) : ''; });
    this.bind(() => g.line, (l) => { name.textContent = l ? story.nameOf(l.by) : ''; name.dataset.by = l?.by ?? ''; if (l) this.quiet.textContent = `${story.nameOf(l.by)}: ${l.say}`; });
    box.addEventListener('click', (e) => { if (e.detail) box.blur(); g.nextLine(); });
    return h('div.screen.talk', this.corner(true), box);
  }

  // ---------------------------------------------------------------- on the plaza
  walk() {
    const g = this.game, s = g.stage, got = profile.data.stages[s.id]?.stars ?? {}, done = g.roomsDone, touch = this.input.touch;
    const list = h('ul.rooms', g.rooms.map((r, i) => h('li', h('button', { type: 'button', onclick: () => { sound.play('ui_click', 0.7); g.openRoom(i); } }, icon(r.what.id in got ? 'ticked' : 'box', r.what.id in got ? 'on' : ''), h('span', r.what.title), r.what.id in got ? stars(got[r.what.id]) : pill(kindName(r.what.kind), r.what.kind)))));
    const marks = g.rooms.map((r, i) => {
      const e = h(`button.mark${r.what.id in got ? '.done' : ''}`, { type: 'button', tabIndex: -1, 'aria-hidden': 'true', onclick: (x) => { x.currentTarget.blur(); g.openRoom(i); } }, h(`span.disc.${r.what.kind}`, icon(r.what.id in got ? 'check' : r.what.kind === 'teaching' ? 'cast' : r.what.kind === 'wellbeing' ? 'heart' : 'bulb')), h('b')), name = e.querySelector('b');
      return { e, name, near: null };
    });
    const v = new THREE.Vector3(), cam = g.engine.camera;
    this.live.push(() => {
      const W = innerWidth, H = innerHeight, side = [0, 0], card = this.host.querySelector('.where')?.getBoundingClientRect();
      g.rooms.forEach((r, i) => {
        const m = marks[i], near = g.nearRoom === i;
        if (m.near !== near) { m.near = near; m.name.textContent = near ? r.what.title : kindName(r.what.kind); m.e.classList.toggle('near', near); m.w = 0; }
        m.w ||= m.e.offsetWidth;
        v.set(r.mid[0], r.base + 3.7, -r.mid[1]).applyMatrix4(cam.matrixWorldInverse);
        const ahead = v.z < -0.5, x0 = v.x;
        v.applyMatrix4(cam.projectionMatrix);
        let x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H;
        // Rooms out of view keep a marker at that side of the screen, pointing the way.
        const edge = ahead && x > 40 && x < W - 40 ? 0 : x0 > 0 ? 1 : -1;
        if (edge) { x = edge > 0 ? W - m.w / 2 - 26 : m.w / 2 + 26; y = max(H * 0.50, edge < 0 && card ? card.bottom + 54 : 0) + 50 * side[edge > 0 ? 1 : 0]++; } else {
          y -= 26 + 3 * sin(performance.now() / 500 + i);
          x = clamp(x, m.w / 2 + 8, W - m.w / 2 - 8);
          if (card && x - m.w / 2 < card.right + 8 && y - 40 < card.bottom + 8) y = card.bottom + 50;
          y = max(y, x + m.w / 2 > W - 200 ? 112 : 54);  // below the edge of the window, and the buttons in the corner
        }
        m.e.dataset.edge = String(edge);
        m.e.style.transform = `translate(${(x - m.w / 2).toFixed(1)}px, ${(y - 40).toFixed(1)}px)`;
      });
    });
    return h('div.screen.walk', marks.map((m) => m.e),
      h('section.card.where.dark', h('p.over.yellow', `${story.stopLabel(s.id, false)}  ·  ${s.name}  ·  ${s.age}`), h('h2', { 'data-say': '' }, s.title), h('p', s.place), list), this.corner(false),
      h('div.low', this.show(button('Step closer and listen', { icon: 'chat', kind: 'go', key: touch ? '' : 'E', big: true, auto: true }, () => g.openRoom(g.nearRoom)), () => g.nearRoom >= 0)),
      done > 0 && h('div.leave', button(done === g.rooms.length ? { mrt: 'Back to the MRT', bike: 'Back to the bike' }[g.by] ?? 'Back to the bus' : 'Leave early', { icon: GO[g.by], kind: done === g.rooms.length ? 'go' : 'glass', key: touch ? '' : 'B', big: done === g.rooms.length }, () => g.leaveStage())),
      touch ? h('div.touchpad', this.stick('Walk')) : h('p.keys.walkkeys', { 'aria-hidden': 'true' }, 'Walk with W A S D. Shift to run. Hold the mouse button to look round. Or click a room.'));
  }

  // ---------------------------------------------------------------- a loop, step by step
  steps(at) { return h('ol.steps', { 'aria-label': `Step ${at + 1} of 5` }, ['Notice', 'Design', 'Run', 'Check', 'Result'].map((n, i) => h(`li${i < at ? '.done' : i === at ? '.now' : ''}`, { 'aria-current': i === at ? 'step' : undefined }, h('span'), n))); }

  side(...inside) { return h('div.screen.side', this.corner(false), h('section.card.board.scroll', ...inside)); }

  kaki() { const g = this.game; return this.show(h('div.kaki', { 'aria-live': 'polite' }, h('span.face', icon('smile')), h('div', h('b', 'Kaki'), this.text('p', () => g.kakiSays))), () => g.kakiSays); }

  notice() {
    const g = this.game, o = g.what, n = g.noticePick, over = n >= 0;
    return this.side(this.steps(0), h('h2', { 'data-say': '' }, o.title), h('p.ask', o.notice.ask),
      h('div.choices', o.notice.options.map((q, i) => choice(i + 1, q.say, !over ? '' : q.good ? 'right' : n === i ? 'wrong' : 'quiet', (e) => this.chose(e, () => g.chooseNotice(i), '.forward')))),
      over && [this.kaki(), h('div.end', button('Design an agent to help', { icon: 'next', kind: 'main.forward', key: 'Enter', auto: true }, () => g.afterNotice()))]);
  }

  design() {
    const g = this.game, o = g.what, s = g.slot;
    return this.side(this.steps(1), h('h2', { 'data-say': '' }, 'Design the agent'),
      h('div.tabs', PICKS.map(([name, pic], i) => button(name, { icon: g.picks[i] >= 0 && i !== s ? 'check' : pic, on: i === s, small: true, disabled: i > 0 && g.picks[i - 1] < 0 }, () => g.goSlot(i)))), h('p.ask', o.picks[s].ask),
      h('div.choices', o.picks[s].options.map((q, i) => choice(i + 1, q.say, g.picks[s] === i ? 'picked' : '', (e) => this.chose(e, () => g.choosePick(s, i), '.forward')))), this.kaki(),
      h('div.end', { style: g.picks[s] < 0 ? { visibility: 'hidden' } : {} }, button(s < 2 ? 'Next' : 'Set the dials', { icon: 'next', kind: 'main.forward', key: 'Enter', auto: true }, () => g.pickDone())));
  }

  dialsRows() { const g = this.game; return DIALS.map((d) => dial(d.name, { ...d, value: g.dials[d.key] }, (v) => { g.dials[d.key] = v; })); }

  dials() {
    const g = this.game, o = g.what;
    return this.side(this.steps(1), h('h2', { 'data-say': '' }, 'Set the dials'), h('div.plan', PICKS.map(([, pic], i) => o.picks[i].options[g.picks[i]] && row(pic, o.picks[i].options[g.picks[i]].say))), h('div.dials', this.dialsRows()),
      h('p.note', "They're set to a sensible start. Change them if you think this group needs something different."), h('div.end', button('Run it for ten weeks', { icon: 'play', kind: 'go.forward', key: 'Enter', auto: true }, () => g.runLoop())));
  }

  sims() {
    const c = h('canvas.sim', { role: 'img' }), v = new SimView(c, this.game);
    this.live.push((dt) => v.draw(dt));
    this.bind(() => this.game.sim.week, () => { c.setAttribute('aria-label', v.says()); });
    return c;
  }

  loop() {
    const g = this.game, names = ['Sense', 'Understand', 'Act', 'Check', 'Adjust'], notes = ['what someone just did', 'what they know so far', 'choose the next step', 'did it help?', 'change the plan'], parts = names.map((n, i) => h('li', { title: notes[i] }, n));
    this.bind(() => Math.floor(max(0, g.weekClock) / 1.15 % 1 * 5), (k) => parts.forEach((p, i) => p.classList.toggle('on', i === k)));
    return h('div.screen.bottom', this.corner(false), h('section.card.wide', h('div.top', this.text('h2', () => `Week ${g.sim.week} of ${WEEKS}`), h('ol.ring', { 'aria-label': 'The adaptive loop' }, parts, h('li.again', icon('loop')))), this.sims()));
  }

  check() {
    const g = this.game, c = g.halfWay, fix = FIX[c.worst], unit = g.what.group.unit ?? 'people', fact = (pic, text, bad) => row(pic, text, bad ? 'bad' : '');
    return h('div.screen.bottom', this.corner(false), h('section.card.wide.two.scroll', h('div.see', this.steps(3), this.sims()), h('div.tell', h('h2', { 'data-say': '' }, 'Half-way check'), h('p.note', 'You ask everyone, and give a short paper quiz.'),
      h('div.facts',
        fact('mind', abs(c.mirage) < 0.05 ? 'What the agent thinks they know matches the quiz' : c.mirage > 0 ? `The agent thinks they know ${round(c.mirage * 100)} points more than the quiz shows` : `They know ${round(-c.mirage * 100)} points more than the agent thinks`, c.mirage > 0.12),
        fact('heart', c.waiting ? `${c.waiting} flagged, but nobody has talked to them yet` : 'Nobody it flagged is still waiting for a chat', c.waiting > 1),
        fact('tune', c.struggling + c.coasting ? `Too hard for ${c.struggling}, too easy for ${c.coasting} of the ${unit}` : 'The practice is about right for everyone', c.struggling > 3),
        fact('shield', `${round(c.trust * 10)} in 10 would trust it with their work`, c.trust < 0.45)), this.kaki(),
      fix ? [button('Adjust the agent', { icon: 'loop', kind: 'go.forward', key: 'Enter', wide: true, auto: true }, () => g.adjustLoop(true)), h('p.note', `${fix}.`), button('Leave it as it is', { wide: true, small: true }, () => g.adjustLoop(false))] : button('Carry on', { icon: 'play', kind: 'main.forward', key: 'Enter', wide: true, auto: true }, () => g.adjustLoop(false)))));
  }

  result() {
    const g = this.game, o = g.what, r = g.outcome, teach = o.goal === 'teaching', well = o.goal === 'wellbeing', star = (on, head, note) => h('div.starrow', icon(on ? 'star' : 'star_off', on ? 'on' : ''), h('div', h('b', head, h('span.unseen', on ? ' (star earned)' : ' (no star)')), h('p', note)));
    const number = (v, label, col) => h('div', h(`b${col > 0 ? '.good' : col < 0 ? '.bad' : ''}`, v), h('span', label)), sign = (v, zero) => (v > zero ? 1 : v < -zero ? -1 : 0);
    return this.side(this.steps(4), h('h2', { 'data-say': '' }, r.stars === 3 ? 'It worked, for everyone' : r.stars === 2 ? 'Better, with something to fix' : r.stars === 1 ? 'Not quite there' : 'This one did harm'), h('p.tale', r.stars >= 2 ? o.win : o.lose),
      star(r.goal, teach ? 'Time given back' : well ? 'People are doing better' : 'They learned more, and kept it', teach ? `${r.hours.toFixed(1).replace('-', '−')} hours a week. The aim was 1.5.` : well ? `${signed(r.wellbeing)} points for wellbeing. The aim was 2.` : `${signed(r.points)} points, still there two weeks later. The aim was 2.5.`),
      star(r.noHarm, 'Nobody paid for it', r.noHarm ? 'Learning, wellbeing and workload all held up.' : r.points <= -0.5 ? 'They learned less than they would have without it.' : r.wellbeing <= -1 ? 'People felt worse than they would have without it.' : 'It cost more hours than it saved.'),
      star(r.together, 'Everyone came along', r.trust < 0.66 ? `Only ${round(r.trust * 10)} in 10 trust it.` : r.gap >= 3 ? 'Those already ahead gained the most.' : `${round(r.trust * 10)} in 10 trust it, and nobody was left behind.`),
      h('div.numbers', number(signed(r.points), 'points learned', sign(r.points, 0.4)), number(signed(r.hours), 'hours a week', sign(r.hours, 0.2)), number(signed(r.wellbeing), 'wellbeing points', sign(r.wellbeing, 0.4)), number(`${round(r.trust * 100)}%`, 'trust', r.trust >= 0.66 ? 1 : -1)), h('p.small', 'Compared with the same group without an agent, in a simulation.'),
      // Say which choice held it back, so a second try is a better one.
      r.stars < 3 && PICKS.map(([, pic], i) => { const q = o.picks[i].options[g.picks[i]]; return q && !q.good && row(pic, q.why, 'coral'); }),
      h('div.proof', h('b', 'What the research says'), h('p', o.proof.text), h('p', link(o.proof.source, o.proof.url)), row('shield', o.safety, 'soft')),
      h('div.end', r.stars < 3 && button('Try another design', { icon: 'retry', key: 'R' }, () => g.retryLoop()), button('Done here', { icon: 'check', kind: 'main.forward', key: 'Enter', auto: true }, () => g.closeLoop())));
  }

  recall() {
    const g = this.game, q = g.stage.recall, n = g.recallPick, over = n >= 0;
    return h('div.screen.middle', h('section.card.scroll.mid', row('replay', 'Before we go, one question from earlier', 'soft'), h('h2', { 'data-say': '' }, q.ask), h('div.choices', q.options.map((o, i) => choice(i + 1, o.say, !over ? '' : o.good ? 'right' : n === i ? 'wrong' : 'quiet', (e) => this.chose(e, () => g.answerRecall(i), '.forward')))),
      over ? [this.kaki(), h('div.end', button('Stamp my passport', { icon: 'next', kind: 'main.forward', key: 'Enter', auto: true }, () => g.afterRecall()))] : h('p.note', 'Remembering something after a break is what makes it stick. It works on captains too.')));
  }

  stamp() {
    const g = this.game, s = g.stage, most = story.scenesFor(s.id).length * 3, got = profile.starsFor(s.id), driven = profile.data.stages[s.id]?.ride ?? 0, G = story.guide.stages.find((x) => x.id === s.id), next = story.nextStop(s.id), heard = g.cycle?.heard?.id === s.id && g.cycle.heard;
    const told = heard && h('article.fact.heard', h('b', 'What Kaki told you on the ride'), h('p', heard.card), h('p', link(heard.source, heard.url))), low = matchMedia('(max-height: 520px)').matches;  // a phone on its side has no room for it under the stamp
    return h('div.screen.middle', h(`section.card.scroll.passport${told && !low ? '.told' : ''}`, h('div.page', h('h2', { 'data-say': '' }, 'Learning passport'), h('div.seal', h('b', story.stopLabel(s.id, false).toUpperCase()), h('strong', s.name), h('span', s.age), h('em', `${got} of ${most} stars`)), driven > 0 && h('p.note', `and ${driven} of 3 for getting here`), h('p', h('b', `${profile.totalStars()} stars in all`)), next && this.travelPick(),
      !low && told),
      h('div.page', h('h2', 'If this stop is next for your family'), G?.facts.filter((f) => !story.past(f)).slice(0, 3).map((f) => h('article.fact', h('b', f.title), h('p', f.text), h('p', link(f.source, f.url)))), h('p.small', `Checked on ${niceDate(story.guide.asOf)}. Dates and fees change, so follow the link before you decide.`), low && told,
            h('div.end', button('Open the full guide', { icon: 'book' }, () => this.openGuide(s.id)), button(next ? `Next stop: ${next.name}` : 'Back to where it began', { icon: next ? GO[g.by] : 'bus', kind: 'go.forward', key: 'Enter', auto: true }, () => g.afterStamp())))));
  }

  // ---------------------------------------------------------------- exploring
  /** Along the bottom: ways to get about, the time of day and the weather. */
  howBar(t) {
    const g = this.game, touch = this.input.touch, ways = [['fly', 'Above', '1', 'explore'], ['drive', 'Drive', '2', 'bus'], ['walk', 'Walk', '3', 'walk'], ...(g.rail ? [['mrt', 'MRT', '4', 'train']] : []), ...(g.cycle?.rides ? [['cycle', 'Cycle', '5', 'bike']] : []), ...(g.planes ? [['plane', 'Plane', '6', 'fly']] : [])];
    const rain = button('Rain', { icon: 'rain', kind: 'glass', small: true, on: g.sky.wetGoal > 0 }, () => { const on = g.sky.wetGoal === 0; g.sky.setWeather(on ? 'rain' : 'clear', 3); sound.setPlace(on ? 'amb_rain' : 'amb_estate_day'); rain.classList.toggle('on', on); rain.setAttribute('aria-pressed', String(on)); });
    return h('div.how.card.dark', h('div.pick', ways.map(([k, n, key, pic]) => button(n, { icon: pic, kind: 'glass', on: t === k, small: true, key: touch ? '' : key }, () => g.setTravel(k)))), h('div.sky', icon('sun'), dial('Time of day', { low: 5.5, high: 22, value: g.sky.hour, says: clock, step: 0.05, hideLabel: true }, (v) => g.sky.setHour(v)), this.text('span.now', () => clock(g.sky.hour)), rain));
  }

  explore() {
    const g = this.game, W = g.world, touch = this.input.touch, t = g.travel, results = h('ul.results.scroll'), input = h('input.find', { type: 'search', placeholder: 'School, preschool, campus or town', 'aria-label': 'Find a place to learn', value: this.findText, autocomplete: 'off', enterKeyHint: 'search' });
    let filled = [1e9, 0];
    const fill = () => {
      const you = g.playerPos, want = this.findText.toLowerCase().split(/\s+/).filter(Boolean), whole = this.findText.toLowerCase();
      filled = you;
      const found = W.places.filter((p) => { if (!want.length) return p.s === this.findKind; const all = `${p.n} ${p.t ?? ''} ${p.o ?? ''}`.toLowerCase(); return want.every((q) => all.includes(q)); })
        .map((p) => { const d = Math.hypot(p.x - you[0], p.y - you[1]); return [d - (want.length && p.n.toLowerCase().startsWith(whole) ? 1e6 : 0) - (want.length && p.s !== 'preschool' ? 1e5 : 0), d, p]; }).sort((a, b) => a[0] - b[0]);
      this.found = found.map((f) => f[2]);
      results.replaceChildren(h('li.count', { role: 'status' }, !found.length ? 'Nothing by that name. Try part of it, or a town.' : found.length > 40 ? `${found.length.toLocaleString('en-SG')} found. The nearest 40:` : `${found.length} found, nearest first`), ...found.slice(0, 40).map(([, d, p]) => h('li', h(`button${this.chosen === p ? '.on' : ''}`, { type: 'button', onclick: () => { sound.play('ui_click', 0.7); this.chosen = p; this.finding = false; g.flyTo(p.x, p.y); } }, h('b', p.n), h('small', [kindLabel(p.s), p.t, d < 950 ? `${round(d / 10) * 10} m` : `${(d / 1000).toFixed(1)} km`].filter(Boolean).join(', '))))));
    };
    input.addEventListener('input', () => { this.findText = input.value.trim(); fill(); chips.forEach(([b, k]) => b.classList.toggle('on', !this.findText && k === this.findKind)); });
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { input.blur(); results.querySelector('button')?.click(); } });
    const have = new Set(W.places.map((p) => p.s)), chips = KINDS.filter(([k]) => have.has(k)).map(([k, n]) => { const b = button(n, { small: true, on: !this.findText && k === this.findKind }, () => { this.findKind = k; this.findText = input.value = ''; chips.forEach(([c, q]) => { c.classList.toggle('on', q === k); c.setAttribute('aria-pressed', String(q === k)); }); fill(); }); return [b, k]; });
    fill();
    this.live.push(() => { const you = g.playerPos; if (Math.hypot(you[0] - filled[0], you[1] - filled[1]) > 700 && !results.matches(':hover') && !g.fly) fill(); });
    const mini = h('canvas.mini', { role: 'img', 'aria-label': 'Map of where you are' }), map = new MapView(mini, g, { mini: true });
    mini.addEventListener('click', () => g.open('map'));
    let wait = 0;
    this.live.push((dt) => { if ((wait -= dt) < 0) { wait = 0.1; map.draw(); } });
    const p = (!g.tall && innerHeight > 520) || t === 'fly' ? this.chosen : null, stage = p && (p.s === 'sped' ? 'primary' : p.s),     web = p?.w && (p.w.startsWith('http') ? p.w.replace('http://', 'https://') : `https://${p.w}`);
        const finder = h(`section.card.finder${this.finding ? '.open' : ''}`, h('h2', { 'data-say': '' }, 'Find a place to learn'), h('div.search', icon('search'), input), h('div.chips', chips.map(([b]) => b)), results);
    const toggle = button('Find a place', { icon: 'search', kind: 'glass.finds' }, () => { this.finding = finder.classList.toggle('open'); if (this.finding) this.chosen = this.chosen; });
    return h(`div.screen.roam.${t}`, finder, toggle, this.corner(false), h('p.here', { 'aria-live': 'off' }, this.text('span', () => { const n = W.placeName(...g.playerPos); return t === 'fly' ? `${n}  ·  ${round(g.altitude / 5) * 5} m up` : t === 'drive' ? `${W.streetName(...g.playerPos) || n}  ·  ${round(abs(g.bus.kmh))} km/h` : W.streetName(...g.playerPos) || n; })), mini,
      p && h('section.card.found', button('', { icon: 'close', tip: 'Close', small: true, kind: 'plain.x' }, () => { this.chosen = null; }), pill(kindLabel(p.s), 'green'), h('h3', p.n), p.o && row('groups', p.o), p.t && row('place', p.t), p.m && row('train', p.m), web && h('p', link('Its website', web)), story.guide.stages.some((x) => x.id === stage) && button('How to join', { icon: 'book', kind: 'main', wide: true }, () => this.openGuide(stage))),
      h('div.low', this.howBar(t),
        !touch && h('p.keys', { 'aria-hidden': 'true' }, t === 'fly' ? 'W A S D to fly, E and Q for up and down, Shift for faster. Hold the mouse to look round.' : t === 'drive' ? 'W to go, S to brake or reverse, A and D to steer, F for the doors, C for the view.' : 'W A S D to walk, Shift to run. Hold the mouse to look round.')),
      touch && (t === 'drive' ? this.pedals() : h('div.touchpad', this.stick(t === 'fly' ? 'Fly' : 'Walk'), t === 'fly' && h('div.lift', this.holder('up', 'up', 'Up'), this.holder('down', 'down', 'Down')))));
  }

  holder(key, pic, tip) {
    const b = button('', { icon: pic, kind: 'glass', tip }), I = this.input, off = () => { I.held[key] = 0; };
    b.addEventListener('pointerdown', (e) => { b.setPointerCapture(e.pointerId); I.held[key] = 1; });
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, off);
    return b;
  }
}
Object.assign(Screens.prototype, railScreens, bikeScreens, airScreens);
