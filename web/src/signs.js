// Everything written on the railway: station names, which way to go, and the line maps over the doors. Drawn once, then hung up.
// No operator's logo or lettering is copied: these are the game's own signs.
import * as THREE from 'three';
import { make, forget } from './shaders.js';

const FONT = '"Lexend", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", "Noto Sans Tamil", "Nirmala UI", "Tamil Sangam MN", sans-serif';
const { min, max } = Math;
export const DARK = '#14201f', PALE = '#f6f4ec';

function sheet(w, h, draw, power = 1.15) {
  const c = document.createElement('canvas'), g = c.getContext('2d');
  c.width = w; c.height = h;
  g.textBaseline = 'middle';
  draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  t.flipY = false;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  const mat = make.screen(t, power);
  return { mat, w, h, c, t, redraw() { g.clearRect(0, 0, w, h); draw(g, w, h); t.needsUpdate = true; }, dispose() { t.dispose(); forget(mat); } };
}

/** Words at most so wide, in the biggest size up to px. Returns how wide they came out. */
function words(g, text, x, y, px, wide, fill, { weight = 600, align = 'left' } = {}) {
  do g.font = `${weight} ${px}px ${FONT}`; while (g.measureText(text).width > wide && (px -= 2) > 10);
  g.fillStyle = fill;
  g.textAlign = align;
  g.fillText(text, x, y);
  return g.measureText(text).width;
}

/** A station's codes, each on its line's colour, joined in one capsule. Returns where they end. */
export function codes(g, list, colourOf, x, y, h) {
  g.font = `600 ${h * 0.56}px ${FONT}`;
  const wide = list.map((c) => max(h * 1.55, g.measureText(c).width + h * 0.55)), all = wide.reduce((a, b) => a + b, 0);
  g.save();
  g.beginPath(); g.roundRect(x, y - h / 2, all, h, h / 2); g.clip();
  let at = x;
  list.forEach((c, i) => { g.fillStyle = colourOf(c); g.fillRect(at, y - h / 2, wide[i] + 1, h); g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(c, at + wide[i] / 2, y + h * 0.04); at += wide[i]; });
  g.restore();
  return x + all;
}

/** The big board with a station's name, in the languages it's written in here. */
export const nameBoard = (st, line, colourOf) => sheet(2048, 256, (g, w, h) => {
  g.fillStyle = PALE; g.fillRect(0, 0, w, h);
  g.fillStyle = line.color; g.fillRect(0, h - 26, w, 26);
  const x = codes(g, st.codes, colourOf, 50, h * 0.42, 104) + 46, end = words(g, st.name, x, h * 0.43, 128, 900, DARK) + x + 60;
  words(g, st.zh, end, h * 0.43, 92, 330, DARK, { weight: 500 });
  if (st.ta) words(g, st.ta, w - 50, h * 0.44, 74, w - end - 420, DARK, { weight: 500, align: 'right' });
}, 1);

/** Which way the trains at a platform go: an arrow, the platform's letter, the end of the line and the next stop. */
export const wayBoard = (stop, next, arrow) => sheet(1024, 256, (g, w, h) => {
  const L = stop.service.line, left = arrow < 0, letter = /^[A-Z]$/.test(stop.letter) ? stop.letter : '';
  g.fillStyle = DARK; g.fillRect(0, 0, w, h);
  g.fillStyle = L.color; g.fillRect(0, 0, w, 22);
  g.save();
  g.translate(left ? 100 : w - 100, h * 0.54); g.scale(arrow, 1);
  g.strokeStyle = PALE; g.lineWidth = 17; g.lineCap = g.lineJoin = 'round';
  g.beginPath(); g.moveTo(-46, 0); g.lineTo(46, 0); g.moveTo(8, -40); g.lineTo(48, 0); g.lineTo(8, 40); g.stroke();
  g.restore();
  let x = left ? 190 : 50;
  if (letter) { g.fillStyle = '#ffc53d'; g.beginPath(); g.roundRect(x, h * 0.29, 116, 128, 20); g.fill(); words(g, letter, x + 58, h * 0.555, 96, 100, DARK, { align: 'center' }); x += 148; }
  words(g, `to ${stop.service.sign}`, x, h * 0.42, 70, (left ? w - 40 : w - 190) - x, PALE);
  words(g, `Next stop: ${next.station.name}`, x, h * 0.74, 44, (left ? w - 40 : w - 190) - x, 'rgba(246,244,236,.78)', { weight: 400 });
}, 1.05);

/** The map over the doors: the last stop, this one and the next few, as beads on the line. at: the stop's number. moving: on the way to it. */
export function stripMap(rail, colourOf) {
  let stop = null, moving = false;
  const s = sheet(2048, 192, (g, w, h) => {
    g.fillStyle = '#0d1615'; g.fillRect(0, 0, w, h);
    if (!stop) return;
    const v = stop.service, all = v.stops, n = all.length, first = v.loop ? stop.k - 2 : max(0, min(stop.k - 2, n - 8)), list = Array.from({ length: v.loop ? 8 : min(8, n) }, (_, i) => first + i).map((k) => (v.loop ? all[((k % n) + n) % n] : all[k])).filter(Boolean), x = (i) => 130 + i * (w - 260) / max(1, list.length - 1), here = list.indexOf(stop), y = 128;
    g.lineWidth = 16; g.lineCap = 'round';
    for (let i = 0; i + 1 < list.length; i++) { g.strokeStyle = i < here ? '#46534f' : v.line.color; g.beginPath(); g.moveTo(x(i), y); g.lineTo(x(i + 1), y); g.stroke(); }
    list.forEach((q, i) => {
      const now = i === here, done = i < here;
      g.fillStyle = now ? '#ffc53d' : done ? '#6b7773' : '#fff'; g.beginPath(); g.arc(x(i), y, now ? 25 : 17, 0, 7); g.fill();
      if (!now) { g.fillStyle = '#0d1615'; g.beginPath(); g.arc(x(i), y, 9, 0, 7); g.fill(); }
      words(g, q.station.name, x(i), 58, now ? 42 : 32, 236, now ? '#ffc53d' : done ? '#7d8985' : '#f6f4ec', { align: 'center', weight: now ? 600 : 400 });
      const other = rail.changes(q.station, v.line);
      other.slice(0, 3).forEach((l, j) => { g.fillStyle = l.color; g.beginPath(); g.arc(x(i) + (j - (min(3, other.length) - 1) / 2) * 24, 172, 9, 0, 7); g.fill(); });
    });
    words(g, moving ? 'Next' : 'Now at', 18, 24, 26, 120, 'rgba(255,197,61,.9)', { weight: 500 });
  }, 1.25);
  s.set = (q, going) => { if (q === stop && going === moving) return; stop = q; moving = going; s.redraw(); };
  return s;
}

/** The board that says when the next train comes. */
export function clockBoard(stop, colourOf) {
  let text = '';
  const s = sheet(768, 160, (g, w, h) => {
    g.fillStyle = '#0a0f0e'; g.fillRect(0, 0, w, h);
    codes(g, [stop.code], colourOf, 26, h * 0.32, 52);
    words(g, stop.service.sign, 190, h * 0.33, 46, w - 215, PALE, { weight: 500 });
    words(g, text, 26, h * 0.74, 48, w - 50, '#ffb02e', { weight: 500 });
  }, 1.4);
  s.say = (t) => { if (t !== text) { text = t; s.redraw(); } };
  return s;
}

/** Posters for the walls: the game's own, about learning at every age. */
const POSTERS = [
  ['#0f7c66', '#ffc53d', ['Learn.', 'Try.', 'Ask.', 'Try again.'], 'Every loop makes you better'],
  ['#e4694a', '#fbf4e4', ['Never too', 'late to', 'go back', 'to school'], 'Forty-two is a good age to start'],
  ['#3a5fa8', '#ffc53d', ['A helper', 'gives hints', 'before', 'answers'], 'You do the thinking'],
  ['#8672be', '#fbf4e4', ['Tired?', 'Rest is', 'part of', 'learning'], 'Sleep well, remember more'],
  ['#c98a08', '#12312b', ['Talk to', 'someone', 'today'], 'A person, not only an app'],
];
export const poster = (i) => sheet(384, 512, (g, w, h) => {
  const [bg, ink, lines, small] = POSTERS[i % POSTERS.length];
  g.fillStyle = bg; g.fillRect(0, 0, w, h);
  g.strokeStyle = ink; g.globalAlpha = 0.28; g.lineWidth = 26; g.beginPath(); g.arc(w * 0.74, h * 0.80, 92, 0.5, 5.8); g.stroke(); g.globalAlpha = 1;
  lines.forEach((t, k) => words(g, t, 34, 74 + k * 72, 62, w - 60, ink, { weight: 700 }));
  words(g, small, 34, h - 40, 24, w - 60, ink, { weight: 500 });
}, 0.8);

/** Hangs pictures: collects flat boards that share one picture, and makes one mesh of them. Corners: top left, top right, bottom right, bottom left (map metres). */
export class Boards {
  constructor(mat) { Object.assign(this, { mat, pos: [], uv: [], idx: [] }); }
  hang(a, b, c, d, [u0, v0, u1, v1] = [0, 0, 1, 1]) {
    const i = this.pos.length / 3;
    for (const p of [a, b, c, d]) this.pos.push(p[0], p[2], -p[1]);
    this.uv.push(u0, v0, u1, v0, u1, v1, u0, v1);
    this.idx.push(i, i + 2, i + 1, i, i + 3, i + 2);
  }
  done() {
    if (!this.idx.length) return null;
    const g = new THREE.BufferGeometry(), n = this.pos.length / 3;
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(this.pos), 3));
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.577), 3));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(1), 3));
    g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(this.uv), 2));
    g.setIndex(this.idx);
    return new THREE.Mesh(g, this.mat);
  }
}
