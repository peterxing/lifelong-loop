// The screens for flying: the story's landing, the arrivals hall, and planes to watch or fly for yourself.
import { button, choice, h, icon, link, pill, row } from './kit.js';
import { VIEWS } from './pilot.js';
import { flightTime } from './planes.js';
import { profile } from './profile.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { max, min, round, abs } = Math;
const far = (m) => (m > 950 ? `${(m / 1000).toFixed(1)} km` : `${max(0, round(m / 10) * 10)} m`), thousands = (n) => n.toLocaleString('en-SG');

export const airScreens = {
  /** How fast and how high, and the four lights beside the runway that say if you're on the right path. */
  airSpeed() {
    const f = this.game.pilot, dots = [0, 1, 2, 3].map(() => h('i')), says = h('p'), lights = h('div.papi', { role: 'img' }, dots);
    this.bind(() => f.papi.map((v) => (v > 0.5 ? 1 : 0)).join(''), (v) => { dots.forEach((d, i) => d.classList.toggle('red', v[i] === '0')); const n = [...v].filter((c) => c === '1').length; says.textContent = n > 3 ? 'Too high' : n === 3 ? 'A little high' : n === 2 ? 'Just right' : n === 1 ? 'A little low' : 'Too low'; lights.setAttribute('aria-label', says.textContent); });
    const path = this.show(h('div.path', lights, says), () => f.mine && !f.p.ground && f.end && (f.tale || f.lined) && f.from(f.end).togo < 7600 && f.from(f.end).togo > 60);
    return h('section.card.speed.dark', h('p.big', this.text('b', () => String(round(f.kmh / 2) * 2)), h('span', 'km/h')), this.text('p', () => (f.high < 1 ? 'On the ground' : `${thousands(round(f.high / (f.high > 100 ? 10 : 1)) * (f.high > 100 ? 10 : 1))} m up`)), path);
  },

  /** The way to the runway from above, drawn like the screen in the cockpit. */
  airMap() {
    const c = h('canvas.mini.chart', { role: 'img', 'aria-label': 'Map of the runways and the other planes' }), f = this.game.pilot;
    let wait = 0;
    this.live.push((dt) => { if ((wait -= dt) > 0) return; wait = 0.1; f.chart(c); });
    c.addEventListener('click', () => this.game.open('map'));
    return c;
  },

  /** One thing at a time to do next. */
  airHints() {
    const f = this.game.pilot, touch = this.input.touch, on = (k, e) => this.show(e, () => f.hint === k), key = (k) => !touch && h('kbd', k), ask = (k, say, ...keys) => on(k, h('p.prompt', say, keys.map(key)));
    return [
      on('gear', touch ? button('Put the wheels down', { icon: 'down', kind: 'go', big: true }, () => f.gear()) : h('p.prompt', 'Put the wheels down', key('F'))),
      ask('flare', touch ? 'Hold the stick up to lift the nose' : 'Hold the nose up', 'W'), ask('brake', touch ? 'Hold Brake' : 'Now brake', 'S'),
      ask('left', 'The runway is over to the left', 'A'), ask('right', 'The runway is over to the right', 'D'), ask('high', 'A little high. Nose down', 'S'), ask('low', 'A little low. Nose up', 'W'),
      ask('go', touch ? 'Hold Go to start rolling' : 'Hold to start rolling', 'W'), on('faster', h('p.ahead', 'Keep going. She needs a lot of runway.')), on('lift', h('p.ahead', touch ? 'Up she comes. Now fly with the stick.' : 'Up she comes. W for up, S for down.')),
      on('again', button('Take off again', { icon: 'takeoff', kind: 'go', big: true, key: touch ? '' : 'Enter', auto: true }, () => this.game.takeOff(f.end?.n ?? '02L', f.kind))),
    ];
  },

  airKeys() {
    const f = this.game.pilot, keys = [['W', 'Nose up'], ['S', 'Nose down'], ['A D', 'Turn'], ['F', 'Wheels'], ['C', 'View'], ...(f.tale ? [] : [['Shift', 'Faster']])];
    return this.input.touch ? null : this.show(h('p.keys', { 'aria-hidden': 'true' }, keys.map(([k, t]) => h('span', h('kbd', k), t))), () => !f.drive && !f.p?.ground && (f.trip ? f.trip.t < 90 : f.clock < 40) && !f.hint);
  },

  airPad() {
    const f = this.game.pilot, I = this.input, hold = (label, cls, key) => {
      const b = h(`button.pedal.${cls}`, { type: 'button' }, label), off = () => { I.held[key] = 0; b.classList.remove('down'); };
      b.addEventListener('pointerdown', (e) => { e.preventDefault(); b.setPointerCapture(e.pointerId); I.held[key] = 1; b.classList.add('down'); sound.wake(); });
      for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, off);
      b.addEventListener('contextmenu', (e) => e.preventDefault());
      return b;
    };
    return this.show(h('div.touchpad', this.stick('Fly'), h('div.side', button('', { icon: 'camera', kind: 'glass', tip: 'Change the view' }, () => I.press('c')), !f.tale && this.show(button('', { icon: 'down', kind: 'glass', tip: 'Wheels' }, () => f.gear()), () => !f.p?.ground)),
      this.show(h('div.pedals', hold('Brake', 'brake', 'brake'), !f.tale && hold('Go', 'go', 'gas')), () => f.p?.ground)), () => !f.drive);
  },
  airView() { const f = this.game.pilot, b = button('View', { icon: 'camera', kind: 'glass.viewpick', key: 'C', tip: 'Change the view' }, () => f.nextView()), name = b.querySelector('span'); this.bind(() => f.cam, (v) => { name.textContent = VIEWS[v] ?? 'View'; }); return this.show(b, () => f.phase !== 'stand'); },
  airSaid() { const f = this.game.pilot; return this.show(h('div.said', this.text('b', () => story.nameOf(f.by || 'kaki')), this.text('p', () => f.said)), () => f.said); },

  // ---------------------------------------------------------------- the story: down into Changi
  airRide() {
    const g = this.game, f = g.pilot, W = story.flightWords, bar = h('span');
    this.bind(() => round(min(1, max(0, 1 - (f.drive ? 0 : max(0, f.from(f.end).togo)) / 9000)) * 200), (v) => { bar.style.width = `${v / 2}%`; });
    return this.within(h('div.screen.ride.air',
      h('section.card.where.dark', h('p.over', icon('landing'), story.stopLabel('overseas')), h('h2', { 'data-say': '' }, g.stage.name), h('p.place', `${W.name}, from ${W.from}`), h('div.bar', bar), this.text('p.strong', () => (f.drive || f.p?.ground ? 'Welcome to Singapore' : `${far(max(0, f.from(f.end).togo))} to the runway`))),
      this.corner(true), this.airSpeed(), this.airMap(), h('div.low', this.airSaid(), this.airHints(), this.airKeys()), !this.input.touch && this.airView(), this.input.touch && this.airPad()));
  },

  /** In the cockpit the dials say how fast, how high and which way, so the corners don't have to. In a window seat the screen in front says enough. */
  within(root) { this.bind(() => this.game.pilot.cam, (v) => { root.classList.toggle('inside', v === 1); root.classList.toggle('seated', v === 2); }); return root; },

  // ---------------------------------------------------------------- your own plane, anywhere
  airRoam() {
    const g = this.game, f = g.pilot, touch = this.input.touch, T = f.trip;
    const back = button('Back to the flights', { icon: 'landing', kind: 'glass', small: true, wide: true }, () => g.fadeThrough(() => { f.see(); g.jump = true; }));
    return this.within(h('div.screen.roam.air',
      h('section.card.where.dark.trip', h('p.over', icon('fly'), this.text('span', () => (f.lined && !f.p.ground ? `Runway ${f.end.n}, ${far(max(0, f.from(f.end).togo))} ahead` : `${far(T.d)} flown`))), this.text('h2', () => (f.p.ground ? `${f.end?.runway.home ? 'Changi' : 'Seletar'}, runway ${f.end?.n ?? ''}` : f.over ?? '')),
        this.text('p.beside', () => (f.p.ground ? (T.landed ? `${T.landed} ${T.landed === 1 ? 'landing' : 'landings'} today` : 'Loop Air, ready when you are') : f.lined && f.p.gearGoal > 0.5 ? "I've got the runway in sight. I'll help you line up." : f.lined ? 'Wheels down, and I can help you land.' : 'To land, point at a runway and put the wheels down.')), back),
      this.corner(false), this.airSpeed(), this.airMap(),       h('div.low', this.airHints(), this.airKeys()), !touch && this.airView(), this.howBar('plane'), touch && this.airPad()));
  },

  // ---------------------------------------------------------------- the flight board
  airWatch() {
    const g = this.game, f = g.pilot, P = g.planes, w = f.watch, touch = this.input.touch, list = h('ul.results.departures.scroll');
    let next = 0;
    this.live.push((dt) => {
      if ((next -= dt) > 0) return;
      next = 1;
      const B = P.board(), key = B.map((b) => b.f.stand + b.say).join('|');
      if (key === list.key || list.matches(':focus-within')) return;
      list.key = key;
      list.replaceChildren(...B.map((b) => h('li', h(`button${b.f === w ? '.on' : ''}`, { type: 'button', onclick: () => { sound.play('ui_click', 0.7); this.finding = false; f.see(b.f); } }, icon(b.in ? 'landing' : 'takeoff'), h('b', b.f.city), h('span', b.f.name), h('small', b.say)))));
    });
    const board = h(`section.card.finder.flights${this.finding ? '.open' : ''}`, h('h2', { 'data-say': '' }, 'Changi Airport'), h('p.note', "Made-up flights, but the cities are real, and so is how far they are."), list), toggle = button('Flights', { icon: 'landing', kind: 'glass.finds' }, () => { this.finding = board.classList.toggle('open'); });
    return h('div.screen.roam.air.watch', board, toggle, this.corner(false),
      h('section.card.found.flight.dark', h('p.over', pill(w.airline, 'green'), this.text('span', () => P.says(w).say)), h('h3', `${w.name}, ${w.city}`), h('p', `${thousands(w.km)} km from here: ${flightTime(w.km)} in the air`), this.text('p', () => `${round(f.kmh / 5) * 5} km/h  ·  ${f.high < 1 ? 'on the ground' : `${thousands(round(f.high / 10) * 10)} m up`}`),
        h('div.pair', button('', { icon: 'back', kind: 'glass', small: true, tip: 'The one before (Q)' }, () => f.next(-1)), button('', { icon: 'camera', kind: 'glass', small: true, tip: 'From the tower (C)' }, () => f.nextView()), button('', { icon: 'next', kind: 'glass', small: true, tip: 'The one after (E)' }, () => f.next(1)))),
      h('div.low', button('Take off yourself', { icon: 'takeoff', kind: 'go', big: true, key: touch ? '' : 'Enter', auto: true }, () => g.takeOff()), this.howBar('plane'), !touch && h('p.keys', { 'aria-hidden': 'true' }, 'Q and E for the next plane, C for the control tower. Hold the mouse to look round, and scroll to come closer.')));
  },

  // ---------------------------------------------------------------- the arrivals hall
  hall() {
    const g = this.game, A = g.arrivals, S = A.step, touch = this.input.touch, asks = A.asking && S?.ask, over = A.picked >= 0;
    const said = h('p.words', { 'aria-hidden': 'true' }), name = h('span.name'), box = h('button.card.speech', { type: 'button', data: { auto: '1' }, 'aria-label': 'Next line' }, name, said, h('span.go', { 'aria-hidden': 'true' }, touch ? 'Tap' : 'Space', icon('next')));
    this.bind(() => A.line, (l) => { box.hidden = !l; if (!l) return; name.textContent = story.nameOf(l.by); name.dataset.by = l.by; said.textContent = l.say; this.quiet.textContent = `${story.nameOf(l.by)}: ${l.say}`; });
    box.addEventListener('click', (e) => { if (e.detail) box.blur(); A.go(); });
    const board = asks && h('section.card.board.scroll.halls', h('p.over', icon(S.pic), S.name), h('h2', { 'data-say': '' }, asks.say), h('div.choices', asks.options.map((o, i) => choice(i + 1, o.say, !over ? '' : o.right ? 'right' : A.picked === i ? 'wrong' : 'quiet', (e) => this.chose(e, () => A.answer(i), '.forward')))),
      over && [h('div.kaki', { 'aria-live': 'polite' }, h('span.face', icon('smile')), h('div', h('b', 'Kaki'), h('p', asks.options[A.picked].why))), S.fact && row('info', S.fact.text, 'soft'), h('div.end', S.fact && h('p.small', link(S.fact.source, S.fact.url)), button(asks.next ?? 'Go on', { icon: 'next', kind: 'main.forward', key: 'Enter', auto: true }, () => A.go()))]);
    const ways = [['mrt', 'By MRT', 'train', A.words.ways.mrt, g.rail?.rides.overseas], ['bus', 'By bus', 'bus', A.words.ways.bus, true], ['bike', 'By bike', 'bike', A.words.ways.bike, g.cycle?.rides?.overseas]].filter((w) => w[4]);
    const go = S?.id === 'ways' && !A.line && h('section.card.board.halls.go', h('p.over', icon('route'), S.name), h('h2', { 'data-say': '' }, 'How shall we take them?'), h('div.ways', ways.map(([k, n, pic, say], i) => h('button.way', { type: 'button', onclick: () => { sound.play('ui_click', 0.7); A.choose(k); } }, icon(pic), h('b', n), h('span', say), !touch && h('kbd', String(i + 1))))));
    return h(`div.screen.hall${board || go ? '.side' : '.talk'}`, this.corner(true), board, go, box);
  },
};
