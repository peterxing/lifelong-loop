// The drawn parts of the interface: the ten weeks of a loop, and the map of the island.
import { crisp } from './kit.js';
import { wellbeing, WEEKS } from './sim.js';
import { stages, overseas } from './story.js';
import { BASE } from './world.js';

const { min, max, hypot } = Math, clamp = (v, lo, hi) => min(hi, max(lo, v)), mix = (a, b, t) => a + (b - a) * t;
const INK = '#12312b', SOFT = '#566a62', PAPER = '#fbf4e4', GREEN = '#0f7c66', DEEP = '#0b2f29', YELLOW = '#ffc53d', CORAL = '#e4694a', FIELD = '#f2e8cf', AMBER = '#c98a08';
const blend = (a, b, t) => { const p = (h, i) => parseInt(h.slice(1 + i * 2, 3 + i * 2), 16); return `rgb(${[0, 1, 2].map((i) => Math.round(mix(p(a, i), p(b, i), t))).join()})`; };
const box = (g, x, y, w, h, r, fill) => { g.fillStyle = fill; g.beginPath(); g.roundRect(x, y, max(0, w), h, r); g.fill(); };
const dot = (g, x, y, r, fill) => { g.fillStyle = fill; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
const words = (g, t, x, y, px, fill = INK, weight = 400, align = 'left') => { g.font = `${weight} ${px}px Lexend, sans-serif`; g.fillStyle = fill; g.textAlign = align; g.textBaseline = 'top'; g.fillText(t, x, y); };
const track = (g, p, stroke, w, dash = []) => { if (p.length < 2) return; g.strokeStyle = stroke; g.lineWidth = w; g.lineJoin = g.lineCap = 'round'; g.setLineDash(dash); g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); g.setLineDash([]); };
/** A little plane seen from above. */
const plane = (g, x, y, fill) => { g.save(); g.translate(x, y); g.rotate(0.7); g.fillStyle = fill; g.beginPath(); for (const [i, [a, b]] of [[0, -8], [1.5, -5.5], [1.5, -2], [8, 2.4], [8, 4.2], [1.5, 2.4], [1.2, 5.4], [3.6, 7.2], [3.6, 8.4], [0, 7.4]].entries()) i ? g.lineTo(a, b) : g.moveTo(a, b); for (const [a, b] of [[-3.6, 8.4], [-3.6, 7.2], [-1.2, 5.4], [-1.5, 2.4], [-8, 4.2], [-8, 2.4], [-1.5, -2], [-1.5, -5.5]]) g.lineTo(a, b); g.closePath(); g.fill(); g.restore(); };

/** Every person as a dot (further right knows more, higher up is doing better), and the lines they leave behind. */
export class SimView {
  constructor(canvas, game) { Object.assign(this, { canvas, game, dots: [], who: null }); }

  draw(dt) {
    const fit = crisp(this.canvas);
    if (!fit) return;
    const [g, W, H] = fit, S = this.game.sim, unit = this.game.what?.group.unit ?? 'people', L = S.lines, narrow = W < 640, text = clamp(W / 72, 12, 16), k = min(1, dt * 3.2);
    if (this.who !== S.with) { this.who = S.with; this.dots = S.with.map((p) => [this.know(p), wellbeing(p)]); }
    S.with.forEach((p, i) => { const d = this.dots[i]; d[0] += (this.know(p) - d[0]) * k; d[1] += (wellbeing(p) - d[1]) * k; });

    // left (or on top): the people
    const w = narrow ? W : W * 0.46, h = narrow ? H * 0.50 : H, T = text * 1.9, B = h - text * (narrow ? 1.5 : 1.8);
    words(g, `The ${S.with.length} ${unit}`, 0, 0, text * 1.15, INK, 600);
    box(g, 0, T, w, B - T, 12, FIELD);
    const X = (v) => 14 + (w - 28) * clamp((v - 0.08) / 0.82, 0, 1), Y = (v) => B - 14 - (B - T - 28) * clamp((v - 0.10) / 0.78, 0, 1), base = L.without.at(-1);
    track(g, [[X(base), T + 8], [X(base), B - 8]], 'rgba(86,106,98,.55)', 2, [6, 7]);
    words(g, 'without the agent', X(base) + 7, T + 7, text * 0.82, SOFT);
    S.with.forEach((p, i) => {
      const [m, v] = this.dots[i], x = X(m), y = Y(v), q = clamp((v - 0.38) / 0.34, 0, 1);
      if (p.flagged) dot(g, x, y, 12, p.helped ? 'rgba(44,143,168,.35)' : 'rgba(228,105,74,.30)');
      dot(g, x, y, 8, PAPER);
      dot(g, x, y, 6.2, q < 0.5 ? blend(CORAL, YELLOW, q * 2) : blend(YELLOW, GREEN, q * 2 - 1));
    });
    const under = B + text * 0.35;
    words(g, 'knows less', 2, under, text * 0.85, SOFT);
    words(g, 'knows more', w - 2, under, text * 0.85, SOFT, 400, 'right');
    if (w > 420) words(g, 'higher and greener = doing better', w / 2, under, text * 0.85, SOFT, 400, 'center');

    // right (or below): the lines
    const x0 = narrow ? 0 : w + 28, y0 = narrow ? h + text * 0.6 : 0, rw = W - x0, rh = H - y0 - text * 1.6, half = rh - text * 7.4, a = rw * 0.60, b = rw * 0.63;
    const chart = (x, y, cw, ch, name, on, off, thinks, lo, hi) => {
      words(g, name, x, y, text, INK, 600);
      const ty = y + text * 1.6, th = ch - text * 1.6, at = (v, i) => [x + 10 + (cw - 20) * i / WEEKS, ty + th - 9 - (th - 18) * clamp((v - lo) / (hi - lo), 0, 1)];
      box(g, x, ty, cw, th, 10, FIELD);
      track(g, off.map(at), 'rgba(86,106,98,.8)', 2.2, [6, 5]);
      if (thinks) track(g, thinks.map(at), AMBER, 2.2);
      const p = on.map(at);
      track(g, p, GREEN, 4);
      if (p.length) dot(g, ...p.at(-1), 5.5, GREEN);
    };
    const from = L.without[0] ?? 0.3;
    chart(x0, y0, a, rh, 'What they know', L.with, L.without, L.believed, from - 0.13, from + 0.17);
    chart(x0 + b, y0, rw - b, half, "How they're doing", L.wellWith, L.wellWithout, null, 0.15, 0.72);
    const ty = y0 + half + text * 0.9;
    words(g, narrow ? 'Trust' : 'Trust in the agent', x0 + b, ty, text, INK, 600);
    box(g, x0 + b, ty + text * 1.6, rw - b, text, text / 2, '#e6dabb');
    box(g, x0 + b, ty + text * 1.6, max(text, (rw - b) * S.trust), text, text / 2, S.trust > 0.55 ? GREEN : S.trust > 0.38 ? YELLOW : CORAL);
    words(g, 'Hours given back', x0 + b, ty + text * 3.1, text, INK, 600);
    const back = S.week ? (S.hoursNow > 0 ? '+' : '') + S.hoursNow.toFixed(1).replace('-', '−') : '0';
    g.font = `400 ${text * 1.9}px "Young Serif", serif`; g.fillStyle = S.hoursNow >= 0 ? GREEN : '#b8462a'; g.textAlign = 'left';
    g.fillText(back, x0 + b, ty + text * 4.4);
    words(g, 'a week', x0 + b + g.measureText(back).width + 7, ty + text * 5.3, text * 0.9, SOFT);
    const ky = H - text * 1.05, key = (x, label, stroke, w2, dash) => { track(g, [[x, ky + text * 0.5], [x + 20, ky + text * 0.5]], stroke, w2, dash); words(g, label, x + 27, ky, text * 0.85, SOFT); return x + 27 + g.measureText(label).width + 16; };
    let kx = key(x0, 'with the agent', GREEN, 4);
    kx = key(kx, 'without it', 'rgba(86,106,98,.8)', 2.2, [6, 5]);
    key(kx, narrow ? 'agent thinks' : 'what the agent thinks', AMBER, 2.2);
  }

  know(p) { return p.knows.reduce((s, v) => s + v, 0) / p.knows.length; }

  /** The same thing in words, for anyone who can't see the picture. */
  says() {
    const S = this.game.sim, L = S.lines, pc = (v) => Math.round(v * 100);
    return `Week ${S.week} of ${WEEKS}. They know ${pc(L.with.at(-1))} percent with the agent and ${pc(L.without.at(-1))} percent without it. The agent thinks they know ${pc(L.believed.at(-1))}. Wellbeing is ${pc(L.wellWith.at(-1))} out of 100, and trust in the agent is ${pc(S.trust)} percent.`;
  }
}

// ------------------------------------------------------------------ the map
const pictures = new Map();
function tile(name, ready) {
  if (!pictures.has(name)) { const i = new Image(); i.onload = ready; i.onerror = () => setTimeout(() => { pictures.delete(name); ready(); }, 1500); i.src = `${BASE}map/${name}.webp`; pictures.set(name, i); }
  const i = pictures.get(name);
  return i.complete && i.naturalWidth ? i : null;
}

export class MapView {
  /** mini: a small round-cornered map that follows the player. pickAt: called with map metres when someone clicks. */
  constructor(canvas, game, { mini = false, pickAt = null, dots = () => [] } = {}) {
    Object.assign(this, { canvas, game, mini, pickAt, dots, scale: mini ? 0.40 : 0, mid: [2000, -1000], fingers: new Map(), dirty: true, moved: false });
    if (mini) return;
    canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); this.fingers.set(e.pointerId, [e.offsetX, e.offsetY]); this.moved = this.fingers.size > 1; });
    canvas.addEventListener('pointermove', (e) => {
      const p = this.fingers.get(e.pointerId);
      if (!p) return;
      const all = [...this.fingers.values()], other = all.find((q) => q !== p), dx = e.offsetX - p[0], dy = e.offsetY - p[1];
      if (other) { const a = hypot(p[0] - other[0], p[1] - other[1]), b = hypot(e.offsetX - other[0], e.offsetY - other[1]); this.zoom(b / max(a, 1), other[0], other[1]); this.moved = true; }
      else if (this.moved || hypot(dx, dy) > 5) { this.moved = true; this.mid[0] -= dx / this.scale; this.mid[1] += dy / this.scale; } else return;
      p[0] = e.offsetX; p[1] = e.offsetY;
      this.dirty = true;
    });
    const up = (e) => { const p = this.fingers.get(e.pointerId); this.fingers.delete(e.pointerId); if (p && !this.moved && e.type === 'pointerup') this.pickAt?.(this.toMap(e.offsetX, e.offsetY), this.scale); };
    canvas.addEventListener('pointerup', up);
    canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('wheel', (e) => { e.preventDefault(); this.zoom(e.deltaY < 0 ? 1.25 : 0.8, e.offsetX, e.offsetY); }, { passive: false });
    canvas.addEventListener('keydown', (e) => {
      const step = 90 / this.scale, way = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[e.key];
      if (way) { this.mid[0] += way[0]; this.mid[1] += way[1]; } else if (e.key === '+' || e.key === '=') this.zoom(1.25, this.w / 2, this.h / 2); else if (e.key === '-') this.zoom(0.8, this.w / 2, this.h / 2); else return;
      e.preventDefault(); e.stopPropagation();
      this.dirty = true;
    });
  }

  toScreen(x, y) { return [this.w / 2 + (x - this.mid[0]) * this.scale, this.h / 2 - (y - this.mid[1]) * this.scale]; }
  toMap(x, y) { return [this.mid[0] + (x - this.w / 2) / this.scale, this.mid[1] - (y - this.h / 2) / this.scale]; }
  zoom(by, x, y) { const was = this.toMap(x, y); this.scale = clamp(this.scale * by, this.least, 1.6); const now = this.toMap(x, y); this.mid[0] += was[0] - now[0]; this.mid[1] += was[1] - now[1]; this.dirty = true; }

  draw() {
    const { game, mini } = this, W = game.world, you = game.playerPos, face = game.playerDir;
    if (mini) this.mid = [you[0] + face[0] * 45, you[1] + face[1] * 45];
    else if (!this.dirty && hypot(you[0] - (this.at?.[0] ?? 1e9), you[1] - this.at?.[1]) < 3) return;
    const fit = crisp(this.canvas);
    if (!fit || !W.island) return;
    const [g, w, h] = fit;
    Object.assign(this, { w, h, dirty: false, at: you });
    if (!mini) {
      this.least = min(w / 52000, h / 31000);
      // A tall screen starts closer in, on the ten stops.
      if (!this.scale) { if (h > w) { this.scale = w / 37000; this.mid = [-1500, -2000]; } else this.scale = this.least * 1.06; }
    }
    const s = this.scale, { x0, y0 } = W.island, again = () => { this.dirty = true; };
    g.fillStyle = mini ? '#e4e7cd' : '#3f7f86';
    g.fillRect(0, 0, w, h);
    if (!mini) {
      const [ax, ay] = this.toScreen(x0, y0 + 34000), far = tile('far-small', again);
      if (far) g.drawImage(far, ax, ay, 56000 * s, 34000 * s);
      if (s > 0.045) {
        const [l, t] = this.toMap(0, 0), [r, b] = this.toMap(w, h);
        for (let i = Math.floor((l - x0) / 1000); i <= (r - x0) / 1000; i++) for (let j = Math.floor((b - y0) / 1000); j <= (t - y0) / 1000; j++) {
          const p = W.have.has(`${i}_${j}`) && tile(`g/${i}_${j}`, again);
          if (p) { const [px, py] = this.toScreen(x0 + i * 1000, y0 + j * 1000 + 1000); g.drawImage(p, px, py, 1000 * s + 0.6, 1000 * s + 0.6); }
        }
      }
    }
    if (mini || s > 0.12) this.streets(g, w, h, mini);
    if (game.metro) this.rails(g, w, h, mini);
    if (game.biked) this.cycling(g, w, h, mini);
    if (game.mode === 'ride' && !game.railed) {
      const C = game.biked ? game.cycle : null, R = C ? C.way : game.bus.route, p = [];
      for (let i = C ? C.near : game.bus.near; i < R.length; i += 2) p.push(this.toScreen(...R[i]));
      if (R.length) p.push(this.toScreen(...R.at(-1)));
      track(g, p, GREEN, mini ? 5.5 : 4);
      if (p.length) { dot(g, ...p.at(-1), 8, DEEP); dot(g, ...p.at(-1), 5, YELLOW); }
    }
    if (!mini) {
      for (const [x, y, fill] of this.dots(s)) { const [px, py] = this.toScreen(x, y); if (px > -9 && py > -9 && px < w + 9 && py < h + 9) { dot(g, px, py, s > 0.05 ? 6 : 3.4, DEEP); dot(g, px, py, s > 0.05 ? 4.4 : 2.4, fill); } }
      const all = [...stages, overseas], p = all.map((q) => this.toScreen(...q.at)), taken = p.map(([x, y]) => [x - 13, y - 13, x + 13, y + 13]), px = clamp(w / 70, 12, 15);
      track(g, p.slice(0, stages.length), YELLOW, 3.5);
      all.forEach((q, i) => {
        const [x, y] = p[i], extra = q === overseas;                                        // the one you fly in to isn't on the line of ten
        dot(g, x, y, 12.5, DEEP); dot(g, x, y, 10, extra ? YELLOW : PAPER);
        if (extra) plane(g, x, y, INK); else words(g, String(i + 1), x, y - 7, 13, INK, 600, 'center');
        // The name goes on whichever side has room.
        g.font = `600 ${px}px Lexend, sans-serif`;
        const tw = g.measureText(q.name).width, th = px * 1.2, spots = [[16, -th / 2], [-16 - tw, -th / 2], [-tw / 2, -15 - th], [-tw / 2, 15]];
        const boxes = spots.map(([a, b]) => [x + a, y + b, x + a + tw, y + b + th]), free = (r) => !taken.some((t) => r[0] < t[2] && r[2] > t[0] && r[1] < t[3] && r[3] > t[1]), inside = (r) => r[0] > 4 && r[2] < w - 4;
        const at = boxes.find((r) => free(r) && inside(r)) ?? boxes.find(inside) ?? boxes[0];
        taken.push(at);
        g.lineWidth = 4; g.lineJoin = 'round'; g.strokeStyle = 'rgba(11,47,41,.85)'; g.textAlign = 'left'; g.textBaseline = 'top';
        g.strokeText(q.name, at[0], at[1]);
        words(g, q.name, at[0], at[1], px, PAPER, 600);
      });
    }
    const [cx, cy] = this.toScreen(...you), f = [face[0], -face[1]], r = [-f[1], f[0]];
    if (game.mode !== 'title') { dot(g, cx, cy, 12, PAPER); track(g, [[cx - f[0] * 5 - r[0] * 6, cy - f[1] * 5 - r[1] * 6], [cx + f[0] * 8, cy + f[1] * 8], [cx - f[0] * 5 + r[0] * 6, cy - f[1] * 5 + r[1] * 6]], CORAL, 4); }
  }

  /** While you're on a bike: every cycling path and shared path that's really there. */
  cycling(g, w, h, mini) {
    const P = this.game.cycle.paths, s = this.scale;
    if (!P.lines.length) { P.load().then(() => { this.dirty = true; }).catch(() => {}); return; }
    const [l, t] = this.toMap(-20, -20), [r, b] = this.toMap(w + 20, h + 20);
    g.lineJoin = g.lineCap = 'round'; g.strokeStyle = mini ? '#d0573a' : '#ff8a5c'; g.lineWidth = mini ? 2.6 : clamp(s * 26, 1.1, 3.2); g.globalAlpha = mini ? 0.9 : 0.95;
    g.beginPath();
    for (const { p } of P.inside(l, b, r, t)) for (let i = 0; i < p.length; i += 2) { const q = this.toScreen(p[i], p[i + 1]); i ? g.lineTo(...q) : g.moveTo(...q); }
    g.stroke();
    g.globalAlpha = 1;
  }

  /** The MRT and LRT: faint on the way by bus, bold when you're on it. */
  rails(g, w, h, mini) {
    const { game } = this, M = game.metro, R = game.rail, on = M.on, line = on ? M.line : null, [l, t] = this.toMap(-20, -20), [r, b] = this.toMap(w + 20, h + 20), s = this.scale;
    if (!mini && !on && s < 0.02 && game.mode !== 'explore') return;
    g.lineJoin = g.lineCap = 'round';
    for (const [id, m] of Object.entries(M.net.lines)) {
      const mine = line?.id === id, L = R.lines[id];
      g.strokeStyle = L.color;
      g.globalAlpha = mine ? 1 : on ? 0.35 : mini ? 0.55 : 0.8;
      g.lineWidth = mine ? (mini ? 5 : 5) : mini ? 2.6 : clamp(s * 40, 1.6, 3);
      g.beginPath();
      for (const p of m.userData.parts) {
        let pen = false;
        for (let i = 0; i < p.length; i++) {
          const q = p[i], n = p[i + 1] ?? q, seen = max(q[0], n[0]) > l && min(q[0], n[0]) < r && max(q[1], n[1]) > b && min(q[1], n[1]) < t;
          if (!seen) { if (pen) g.lineTo(...this.toScreen(q[0], q[1])); pen = false; continue; }
          const c = this.toScreen(q[0], q[1]);
          pen ? g.lineTo(...c) : g.moveTo(...c);
          pen = true;
        }
      }
      g.stroke();
    }
    g.globalAlpha = 1;
    if (!mini && s < 0.03) return;
    for (const st of R.stations) {
      if (st.x < l || st.x > r || st.y < b || st.y > t || (line && !st.stops.some((q) => q.service.line === line))) continue;
      const [x, y] = this.toScreen(st.x, st.y), me = on && st === (M.stop?.station ?? M.station);
      dot(g, x, y, me ? 8 : 5, INK); dot(g, x, y, me ? 6 : 3.4, me ? YELLOW : PAPER);
      if (mini && (me || on)) { g.lineWidth = 3.5; g.strokeStyle = 'rgba(251,244,228,.9)'; g.font = `600 11px Lexend, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'top'; g.strokeText(st.name, x, y + 9); words(g, st.name, x, y + 9, 11, INK, 600, 'center'); }
    }
  }

  /** The real outlines, for the squares that are loaded. */
  streets(g, w, h, plain) {
    const [l, t] = this.toMap(0, 0), [r, b] = this.toMap(w, h), s = this.scale;
    for (const c of this.game.world.cells.values()) {
      if (c.x > r + 300 || c.x + 1000 < l - 300 || c.y > t + 300 || c.y + 1000 < b - 300) continue;
      const X = (x) => w / 2 + (c.x + x - this.mid[0]) * s, Y = (y) => h / 2 - (c.y + y - this.mid[1]) * s, O = c.outline;
      g.beginPath();
      for (let k = 0; k < c.blocks.length; k += 2) {
        const a = c.blocks[k] * 2, n = c.blocks[k + 1];
        if (c.x + O[a] < l - 60 || c.x + O[a] > r + 60 || c.y + O[a + 1] < b - 60 || c.y + O[a + 1] > t + 60) continue;
        for (let i = 0; i <= n; i++) { const q = a + i % n * 2; i ? g.lineTo(X(O[q]), Y(O[q + 1])) : g.moveTo(X(O[q]), Y(O[q + 1])); }
      }
      g.fillStyle = plain ? '#d3ccb4' : 'rgba(236,228,206,.92)'; g.fill();
      g.strokeStyle = '#a89f86'; g.lineWidth = 1; g.stroke();
      if (!plain) continue;
      g.lineCap = g.lineJoin = 'round';
      for (const big of [false, true]) {
        for (let e = 0; e < c.n; e++) {
          const q = e * 10, E = c.edges, rank = E[q + 4], P = c.line, a = E[q] * 3;
          if (rank < 2 || rank >= 5 !== big || c.x + P[a] < l - 400 || c.x + P[a] > r + 400 || c.y + P[a + 1] < b - 400 || c.y + P[a + 1] > t + 400) continue;
          g.beginPath();
          for (let i = 0; i < E[q + 1]; i++) i ? g.lineTo(X(P[a + i * 3]), Y(P[a + i * 3 + 1])) : g.moveTo(X(P[a]), Y(P[a + 1]));
          g.strokeStyle = big ? '#fffaf0' : '#ffffff'; g.lineWidth = max(1.5, E[q + 7] / 10 * s * 0.9); g.stroke();
        }
      }
    }
  }
}
