// The screens for riding a bike: along one of the story's ten rides, or anywhere on the island.
import { button, h, icon, link, pill } from './kit.js';
import { GROUND, VIEWS } from './cycle.js';
import { profile } from './profile.js';
import { sound } from './sound.js';
import * as story from './story.js';

const { max, round, hypot } = Math;
const far = (m) => (m > 950 ? `${(m / 1000).toFixed(1)} km` : `${max(0, round(m / 10) * 10)} m`), spent = (t) => (t < 60 ? `${round(t)} s` : t < 3600 ? `${Math.floor(t / 60)} min` : `${Math.floor(t / 3600)} h ${Math.floor(t / 60) % 60} min`);

export const bikeScreens = {
  /** How fast, how fast you may go here, and what you're riding on. */
  bikeSpeed() {
    const c = this.game.cycle, limit = h('span.limit', { role: 'img' }), box = h('section.card.speed.dark', h('p.big', this.text('b', () => String(round(Math.abs(c.kmh)))), h('span', 'km/h'), limit), this.text('p', () => GROUND[c.kind].name));
    this.bind(() => c.limit, (v) => { limit.hidden = !v; limit.textContent = v; limit.setAttribute('aria-label', `up to ${v} kilometres an hour here`); });
    this.bind(() => !!c.limit && c.kmh > c.limit + 1.5, (over) => box.classList.toggle('toofast', over));
    return box;
  },

  /** One thing at a time to do next: stop and look, ring, park, scan. */
  bikeHints() {
    const c = this.game.cycle, touch = this.input.touch, on = (k, e) => this.show(e, () => c.hint === k), key = (k) => !touch && h('kbd', k);
    return [
      on('gate', h('p.prompt', 'Road ahead. Stop and look.', key('S'))), on('go', h('p.ahead', 'The cars are waiting for you. Off you go.')),
      on('bell', touch ? h('p.prompt', "Someone's in front. Ring the bell.") : h('p.prompt', "Someone's in front. Ring the bell.", key('H'))),
      on('box', this.text('p.ahead', () => (c.left > 3 ? `Park in the yellow box, ${far(max(10, c.left))} ahead` : 'Park in the yellow box'))),
      on('end', h('p.ahead', 'This path ends here. Turn round, or choose another.')),
      on('scan', button('Scan the code', { icon: 'scan', kind: 'go', big: true, key: touch ? '' : 'F', auto: true }, () => c.scan())),
    ];
  },

  bikeKeys() {
    const c = this.game.cycle, keys = [['W', 'Pedal'], ['S', 'Brake'], ['A D', 'Steer'], ['H', 'Bell'], ['C', 'View'], ['Shift', 'Hurry']];
    return this.input.touch ? null : this.show(h('p.keys', { 'aria-hidden': 'true' }, keys.map(([k, t]) => h('span', h('kbd', k), t))), () => c.kmh < 2 || (c.tale ? c.s < 150 : c.trip?.d < 150));
  },

  bikePedals() {
    const I = this.input, hold = (label, cls, key) => {
      const b = h(`button.pedal.${cls}`, { type: 'button' }, label), off = () => { I.held[key] = 0; b.classList.remove('down'); };
      b.addEventListener('pointerdown', (e) => { e.preventDefault(); b.setPointerCapture(e.pointerId); I.held[key] = 1; b.classList.add('down'); sound.wake(); });
      for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, off);
      b.addEventListener('contextmenu', (e) => e.preventDefault());
      return b;
    }, ring = h('button.pedal.ring', { type: 'button', 'aria-label': 'Ring the bell' }, icon('bell'));
    ring.addEventListener('pointerdown', (e) => { e.preventDefault(); sound.wake(); I.press('h'); });
    ring.addEventListener('click', (e) => { if (!e.detail) I.press('h'); });
    this.bind(() => this.game.cycle.hint === 'bell', (v) => ring.classList.toggle('now', v));
    return h('div.touchpad', this.stick('Steer', true), h('div.side', button('', { icon: 'camera', kind: 'glass', tip: 'Change the view' }, () => I.press('c')), ring), h('div.pedals', hold('Brake', 'brake', 'brake'), hold('Go', 'go', 'gas')));
  },

  // ---------------------------------------------------------------- the journey, by bike
  bikeRide() {
    const g = this.game, c = g.cycle, t = c.tale, s = g.stage, bar = h('span');
    this.bind(() => round(Math.min(1, max(0, c.s / c.total)) * 200), (v) => { bar.style.width = `${v / 2}%`; });
    return h(`div.screen.ride.bike${c.cam ? '' : '.eyes'}`,
      h('section.card.where.dark', h('p.over', pill('LL', 'green'), `Stop ${story.stageIndex(s.id) + 1} of ${story.stages.length}`), h('h2', { 'data-say': '' }, s.name), h('p.place', `By bike ${t.T.path}`), h('div.bar', bar), this.text('p.strong', () => (t.done ? "We're here" : `${far(c.left)} to go`))),
      this.corner(true), this.bikeSpeed(), this.mini(), this.bikeKeys(),
      h('div.low', this.show(h('div.said', this.text('b', () => story.nameOf(c.by || 'kaki')), this.text('p', () => c.said)), () => c.said), this.bikeHints()),
      !this.input.touch && this.bikeView(), this.input.touch && this.bikePedals());
  },

  bikeView() { const c = this.game.cycle, b = button('View', { icon: 'camera', kind: 'glass.viewpick', key: 'C', tip: 'Change the view' }, () => c.nextView()), name = b.querySelector('span'); this.bind(() => c.cam, (v) => { name.textContent = VIEWS[v]; }); return b; },

  // ---------------------------------------------------------------- anywhere you like
  bikeRoam() {
    const g = this.game, c = g.cycle, T = c.trip, touch = this.input.touch, W = g.world,     title = h('h2', { 'data-say': '' }), fact = h('p.tale'), source = h('p'), tells = h('p'), from = h('p.small');
    this.bind(() => T.path || W.streetName(...c.at) || W.placeName(...c.at), (v) => { title.textContent = v; });
        this.bind(() => T.fact, (f) => { fact.hidden = source.hidden = !f; if (f) { fact.textContent = tells.textContent = f.card; source.replaceChildren(link(f.source, f.url)); from.replaceChildren(link(f.source, f.url)); } });
        const kaki = this.show(h('div.said', h('b', story.nameOf('kaki')), tells, from), () => T.fact && T.tell > 0 && !c.hint);  // for screens with no room for it on the card
    const learn = this.text('p.beside', () => (T.place ? `${T.side}: ${T.place.n}` : T.seen.size ? `${T.seen.size} ${T.seen.size === 1 ? 'place' : 'places'} to learn passed so far` : ''));
    const list = this.pathList(), choose = button('Choose a path', { icon: 'route', kind: 'glass', small: true, wide: true }, () => list.open(!this.choosing));
    const s = h(`div.screen.roam.bike${c.cam ? '' : '.eyes'}${this.choosing ? '.choosing' : ''}`,
      h('section.card.where.dark.trip', h('p.over', icon('bike'), this.text('span', () => `${far(T.d)}  ·  ${spent(T.t)}`)), title, fact, source, learn, choose), list,
      this.corner(false), this.bikeSpeed(), this.mini(), this.bikeKeys(), h('div.low', this.bikeHints(), kaki), !touch && this.bikeView(), this.howBar('cycle'),
      touch && this.bikePedals());
    list.open = (on) => { this.choosing = on; list.classList.toggle('open', on); s.classList.toggle('choosing', on); if (on) { list.fill(); if (!touch) list.querySelector('input').focus({ preventScroll: true }); } else if (!touch) choose.focus({ preventScroll: true }); };
    return s;
  },

  /** The island's named paths, to start a ride from. */
  pathList() {
    const g = this.game, c = g.cycle, results = h('ul.results.scroll'), input = h('input.find', { type: 'search', placeholder: 'Name of a path or park', 'aria-label': 'Find a path', autocomplete: 'off', enterKeyHint: 'search' }), orders = [['near', 'Nearest'], ['long', 'Longest'], ['new', 'New to you']];
    let order = 'near';
    const box = h(`section.card.finder.paths${this.choosing ? '.open' : ''}`, { onkeydown: (e) => { if (e.key === 'Escape') { e.stopPropagation(); box.open(false); } } }, h('h2', 'Where shall we ride?'), h('div.search', icon('search'), input), h('div.chips', orders.map(([k, n]) => button(n, { small: true, on: k === order }, (e) => { order = k; for (const b of e.currentTarget.parentElement.children) b.classList.toggle('on', b === e.currentTarget); fill(); }))), results, button('Close', { icon: 'close', small: true }, () => box.open(false)));
    const fill = box.fill = () => {
      const [x, y] = c.at, been = profile.data.paths ?? [], want = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean), some = c.list.filter((p) => want.every((q) => p.n.toLowerCase().includes(q)) && (order !== 'new' || !been.includes(p.n))).map((p) => [hypot(p.x - x, p.y - y), p]).sort((a, b) => (order === 'long' ? b[1].km - a[1].km : a[0] - b[0]));
      results.replaceChildren(h('li.count', { role: 'status' }, some.length ? `${been.length} of ${c.list.length} paths ridden` : 'Nothing by that name. Try part of it.'), ...some.map(([d, p]) => h('li', h('button', { type: 'button', onclick: () => { sound.play('ui_click', 0.7); box.open(false); g.rideFrom(p); } }, h('b', p.n, been.includes(p.n) && icon('ticked')), h('small', `${p.km} km long, ${d < 950 ? far(d) : `${round(d / 1000)} km`} away`)))));
    };
    input.addEventListener('input', fill);
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { input.blur(); results.querySelector('button')?.click(); } });
    if (this.choosing) fill();
    return box;
  },
};
