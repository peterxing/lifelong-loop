// Small pieces every screen is built from.
import { sound } from './sound.js';

const GLYPHS = { bus: 0xe530, school: 0xe80c, search: 0xe8b6, map: 0xe55b, book: 0xea19, settings: 0xe8b8, close: 0xe5cd, next: 0xe5c8, back: 0xe5c4, check: 0xe5ca, star: 0xe838, star_off: 0xe83a, heart: 0xe87d, mind: 0xea4a, eye: 0xe8f4, touch: 0xe913, person: 0xe7fd, groups: 0xf233, time: 0xe8b5, sun: 0xe430, rain: 0xe798, fly: 0xe539, walk: 0xe536, play: 0xe037, retry: 0xe5d5, tune: 0xe429, bulb: 0xe0f0, open: 0xe89e, child: 0xeb41, science: 0xea4b, work: 0xe8f9, tools: 0xea3d, library: 0xe54b, home: 0xe88a, replay: 0xe042, chat: 0xe0b7, info: 0xe88e, explore: 0xe87a, up: 0xe5d8, down: 0xe5db, shield: 0xe9e0, hands: 0xebcb, loop: 0xe863, skip: 0xe044, place: 0xe55f, train: 0xe570, smile: 0xe813, box: 0xe836, ticked: 0xe86c, cast: 0xefec, door: 0xeffc, horn: 0xe050, camera: 0xe412, menu: 0xe5d2, full: 0xe5d0, small: 0xe5d1, globe: 0xe80b, bike: 0xe52f, bell: 0xe7f4, scan: 0xf206, route: 0xeacd, bolt: 0xea0b, landing: 0xe904, takeoff: 0xe905, luggage: 0xf235, badge: 0xea67 };

/** Builds an element: h('p.note', { onclick }, 'words', otherElement). */
export function h(tag, props, ...inside) {
  const [name, ...classes] = tag.split('.'), e = document.createElement(name || 'div');
  if (classes.length) e.className = classes.join(' ');
  if (props instanceof Node || typeof props !== 'object' || props === null || Array.isArray(props)) { inside.unshift(props); props = {}; }
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') for (const [p, q] of Object.entries(v)) e.style.setProperty(p, q);
    else if (k === 'data') Object.assign(e.dataset, v);
    else if (k in e && k !== 'list' && k !== 'role' && !k.includes('-')) e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...inside.flat(3).filter((c) => c !== undefined && c !== null && c !== false && c !== ''));
  return e;
}

export const icon = (name, more = '') => h(`i.ic${more ? '.' + more : ''}`, { 'aria-hidden': 'true' }, String.fromCodePoint(GLYPHS[name] ?? GLYPHS.info));

/** kind: main (green), go (yellow), plain (outlined) or glass (over the picture). */
export function button(label, { icon: pic, kind = 'plain', key, wide, on, tip, small, big, auto, ...props } = {}, act = () => {}) {
  const b = h(`button.b.${kind}${wide ? '.wide' : ''}${on ? '.on' : ''}${small ? '.small' : ''}${big ? '.big' : ''}${label ? '' : '.round'}`, { type: 'button', title: tip, 'aria-label': label ? undefined : tip, 'aria-pressed': on === undefined ? undefined : String(!!on), ...props }, pic && icon(pic), label && h('span', label), key && h('kbd', key));
  if (auto) b.dataset.auto = '1';
  b.addEventListener('click', (e) => {
    sound.wake();
    sound.play('ui_click', 0.7);
    if (e.detail) b.blur();  // after a mouse or finger, Enter should mean "go on" again
    act(e);
  });
  b.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') sound.play('ui_hover', 0.35); });
  return b;
}

/** One of a few numbered answers. state: '' waiting, picked, right, wrong or quiet. */
export function choice(n, say, state, act) {
  const over = state === 'right' || state === 'wrong' || state === 'quiet';
  const b = h(`button.choice${state ? '.' + state : ''}`, { type: 'button', disabled: over, 'aria-pressed': over ? undefined : String(state === 'picked') }, h('span.n', { 'aria-hidden': 'true' }, state === 'right' ? icon('check') : state === 'wrong' ? icon('close') : String(n)), h('span.say', say), over && state !== 'quiet' && h('span.unseen', state === 'right' ? ' (right)' : ' (your answer, not right)'));
  b.addEventListener('click', act);
  b.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse' && !over) sound.play('ui_hover', 0.35); });
  return b;
}

/** A link to another site. The arrow stays on the same line as the last word. */
export function link(label, url) {
  if (!/^https:\/\//.test(url ?? '')) return h('span.link', label);
  const i = label.lastIndexOf(' ') + 1;
  return h('a.link', { href: url, target: '_blank', rel: 'noopener noreferrer', title: url }, label.slice(0, i), h('span.nb', label.slice(i), icon('open')));
}
export const pill = (label, kind = '') => h(`span.pill${kind ? '.' + kind : ''}`, label);
export const row = (name, text, more = '') => h(`p.row${more ? '.' + more : ''}`, icon(name), h('span', text));
export const stars = (n, label = `${n} of 3 stars`) => h('span.stars', { role: 'img', 'aria-label': label }, [0, 1, 2].map((i) => icon(i < n ? 'star' : 'star_off', i < n ? 'on' : '')));

/** A slider with its own words for each value. */
export function dial(label, { low, high, value, says, step = 0.01, why, pic, hideLabel }, set) {
  const out = h('output', says?.(value) ?? ''), input = h('input', { type: 'range', min: String(low), max: String(high), step: String(step), 'aria-label': hideLabel ? label : undefined });
  input.value = String(value);
  const paint = () => { input.style.setProperty('--at', `${(input.value - low) / (high - low) * 100}%`); if (says) { out.textContent = says(+input.value); input.setAttribute('aria-valuetext', out.textContent); } };
  input.addEventListener('input', () => { set(+input.value); paint(); });
  input.addEventListener('pointerdown', () => sound.play('ui_toggle', 0.5));
  paint();
  const e = h('label.dial', !hideLabel && h('span.head', pic && icon(pic), h('b', label)), why && h('span.why', why), input, says && out);
  e.sync = (v) => { if (document.activeElement !== input && Math.abs(input.value - v) > 0.005) { input.value = String(v); paint(); } };
  return e;
}

/** Two or more buttons where exactly one is on. */
export function pick(label, options, value, set) {
  const g = h('div.pick', { role: 'group', 'aria-label': label }), draw = () => g.replaceChildren(...options.map(([v, name, pic]) => button(name, { on: v === value, small: true, icon: pic }, () => { value = v; set(v); draw(); })));
  draw();
  return g;
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** 2026-12-27 as 27 December 2026, 2026-12 as December 2026, and nothing at all when the date isn't known. */
export function niceDate(s) {
  if (!s || s === 'unknown') return '';
  const [y, m, d] = s.split('-');
  return /^\d{4}$/.test(y) && MONTHS[m - 1] ? `${d ? +d + ' ' : ''}${MONTHS[m - 1]} ${y}` : s;
}

export const signed = (v, digits = 1) => { const t = v.toFixed(digits); return (+t > 0 ? '+' : '') + t.replace('-', '−'); };
export const kindName = (k) => (k === 'teaching' ? 'Teaching' : k === 'wellbeing' ? 'Wellbeing' : 'Learning');
export const clock = (t) => { const m = Math.round(t * 12) * 5, hr = Math.floor(m / 60) % 24; return `${hr % 12 || 12}:${String(m % 60).padStart(2, '0')} ${hr < 12 ? 'am' : 'pm'}`; };

/** A canvas as sharp as the screen, sized by its style. Returns its context, width and height in CSS pixels. */
export function crisp(c) {
  const r = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, t = c.clientHeight;
  if (!w || !t) return null;
  if (c.width !== Math.round(w * r) || c.height !== Math.round(t * r)) { c.width = Math.round(w * r); c.height = Math.round(t * r); }
  const g = c.getContext('2d');
  g.setTransform(r, 0, 0, r, 0, 0);
  g.clearRect(0, 0, w, t);
  return [g, w, t];
}
