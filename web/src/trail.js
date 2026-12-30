// The way ahead for a bike that's keeping to a path: where its wheels should go, a metre at a time, and how fast it can take each bend.
// The network in paths.js says where a path leads. This puts it on the path as it's drawn, a little to the left, and clear of walls and trees.
const { min, max, abs, hypot, sqrt, acos, atan2, floor, ceil } = Math;
const AHEAD = 46, BEHIND = 14, LEFT = 0.45, ROOM = 4.4, ROUND = [1, 4, 7, 11, 14, 15, 14, 11, 7, 4, 1], WIDE = 5, EASY = 3.2, SLOW = 1.7;  // how far to look, how far to go round things, how wide to round a corner, and how hard a rider leans and brakes

export class Trail {
  constructor(paths, game) { Object.assign(this, { paths, game, on: false, chosen: false, raw: [], line: [], fast: [], at: 0, s: 0, gap: 0, dot: 1, end: false, tip: null, z: 0 }); }

  off() { this.on = false; }

  /** Keep to the path the bike is on, or find one. push: how far the player is turning the handlebars, left is below 0. steering: they are, or were a moment ago. False: there's no path here. */
  follow(b, push, steering) {
    const F = b.dir;
    if (this.on) {
      this.move(b.x, b.y, F);
      if (steering ? this.gap > 2.2 || this.dot < 0.2 : this.gap > 8) this.off();
    }
    if (!this.on || steering) {
      const p = this.paths.along(b.x, b.y, F, steering ? 2.6 : 3.6);
      if (p && (!this.on || (!this.chosen && p.line !== this.near?.line && p.score > this.dot - this.gap * 0.15 + 0.12))) { this.begin(p, b, F); this.chosen = false; }
    }
    if (!steering) this.chosen = false; else if (this.on && !this.chosen && abs(push) > 0.25) this.chosen = this.turn(push > 0 ? -1 : 1);
    if (this.on) this.grow();
    if (this.on && this.end && (this.line.length < 5 || (!this.shut && this.s > this.line.length + 1))) this.off();  // it's behind us now
    return this.on;
  }

  /** Steering towards a path that branches off just ahead? Then that's the one to take. side: 1 left, -1 right. */
  turn(side) {
    const R = this.raw;
    if (R.length < 3) return false;
    for (let i = max(0, this.at - 2); i < min(R.length, this.at + 14); i++) {
      const p = R[i], n = R[min(R.length - 1, i + 6)], a = R[min(R.length - 2, i + 5)], ux = n.px - a.px, uy = n.py - a.py, q = p.h && this.paths.branch(p.px, p.py, p.d, side, atan2(p.d[0] * uy - p.d[1] * ux, p.d[0] * ux + p.d[1] * uy), p.h.line);
      if (!q || q.line === n.h.line) continue;
      R.length = i + 1; this.line.length = min(this.line.length, max(1, i + 1 - WIDE)); this.fast.length = this.line.length;
      Object.assign(this, { end: false, shut: false, tip: q, z: p.z, over: 0, hold: 0 });
      return true;
    }
    return false;
  }

  begin(p, b, F) {
    Object.assign(this, { on: true, end: false, shut: false, raw: [], line: [], fast: [], at: 0, s: 0, gap: 0, dot: 1, over: 0, hold: 0, z: b.z, tip: { ...p, way: p.dir[0] * F[0] + p.dir[1] * F[1] >= 0 ? 1 : -1 } });
    this.add(p.x, p.y, p.dir.map((v) => v * this.tip.way), this.tip, true);
    this.grow();
    this.move(b.x, b.y, F);
  }

  /** Where the bike is along it, looking only a few metres either way, so that a path that doubles back isn't confusing. */
  move(x, y, F) {
    const L = this.line, d2 = (i) => (L[i].x - x) ** 2 + (L[i].y - y) ** 2;
    let i = min(this.at, L.length - 1);
    for (let k = 1; k < 5 && i + k < L.length; k++) if (d2(i + k) < d2(i)) { i += k; k = 0; }
    for (let k = 1; k < 3 && i - k >= 0; k++) if (d2(i - k) < d2(i)) { i -= k; k = 0; }
    this.at = i;
    const a = L[max(0, i - 1)], c = L[min(L.length - 1, i + 1)], l = hypot(c.x - a.x, c.y - a.y) || 1, tx = (c.x - a.x) / l, ty = (c.y - a.y) / l, dx = x - L[i].x, dy = y - L[i].y;
    this.s = i + dx * tx + dy * ty;
    this.gap = i === 0 || i === L.length - 1 ? hypot(dx, dy) : abs(dy * tx - dx * ty);
    this.dot = F[0] * tx + F[1] * ty;
    this.near = L[i].h;
    if (i > BEHIND * 2) { const n = i - BEHIND; for (const l of [this.raw, this.line, this.fast]) l.splice(0, n); this.at -= n; this.s -= n; }
  }

  /** Longer, until it's far enough ahead or the path runs out. */
  grow() {
    while (!this.end && this.raw.length - this.at < AHEAD) {
      const t = this.tip, last = this.raw.at(-1), q = this.paths.on(t, t.dir[0] * t.way, t.dir[1] * t.way, 1);
      if (q.end) { this.end = true; break; }
      const d = q.dir.map((v) => v * q.way), far = hypot(q.x - last.px, q.y - last.py);
      for (let k = 1, n = ceil(far - 0.6); k < n && !this.end; k++) this.add(last.px + (q.x - last.px) * k / n, last.py + (q.y - last.py) * k / n, [(q.x - last.px) / far, (q.y - last.py) / far], q, false);  // across a gap between two paths
      if (!this.end) this.add(q.x, q.y, d, q, true);
      this.tip = q;
    }
    this.smooth();
  }

  /** One more metre. painted: there's a path to be on, not a gap. Round anything in the way, or if there's no way round, that's where the path ends. */
  add(px, py, d, h, painted) {
    const g = this.game, w = g.world, R = this.raw, q = painted ? w.nearestPath(px, py, 2.4, this.z + 0.2) : null, on = q && abs(q.dir[0] * d[0] + q.dir[1] * d[1]) > 0.6, side = on ? min(LEFT, q.half * 0.4) : LEFT;
    const x = (on ? q.x : px) - d[1] * side, y = (on ? q.y : py) + d[0] * side, z = this.z = w.surface(x, y, this.z + 0.1, true), posts = w.trunks(x, y, 7, z);
    const p = { x, y, px, py, h, d, z, bx: x, by: y, posts, over: 0 };
    let over = this.fits(p, 0) ? 0 : null;
    if (over === null) {
      const first = this.hold ? Math.sign(this.over) : 1;
      for (let k = 0.4; k <= ROOM && over === null; k += 0.4) over = this.fits(p, k * first) ? k * first : this.fits(p, -k * first) ? -k * first : null;
      if (over === null) { if (R.length > 2) { this.end = this.shut = true; return; } over = 0; }
    }
    if (over) { this.over = over; this.hold = WIDE; } else if (this.hold > 0 && this.hold-- && this.fits(p, this.over)) over = this.over;  // well past it before coming back
    this.shift(p, over);
    if (over) for (let k = R.length - 1; k >= max(0, this.line.length, R.length - WIDE); k--) if (abs(R[k].over) < abs(over) && this.fits(R[k], over)) this.shift(R[k], over);  // and over to that side before getting there
    R.push(p);
  }

  /** Room for a bike this far to the left of where it would like to be? */
  fits(p, over) {
    const w = this.game.world, x = p.bx - p.d[1] * over, y = p.by + p.d[0] * over;
    return !w.pushOut(x, y, 0.5, p.z + 1)[2] && !w.ramp(x, y, p.z) && !p.posts.some(([tx, ty, wide]) => hypot(x - tx, y - ty) < wide + 0.36) && !(over && this.game.city.water(x, y));
  }
  shift(p, over) { p.over = over; p.x = p.bx - p.d[1] * over; p.y = p.by + p.d[0] * over; }

  /** Corners as a rider takes them, and a safe speed for each. */
  smooth() {
    const R = this.raw, L = this.line, V = this.fast, n = R.length, ready = this.end ? n : max(1, n - WIDE);
    for (let i = max(0, L.length - (this.end ? WIDE : 0)); i < ready; i++) {
      let x = 0, y = 0, sum = 0;
      for (let k = -WIDE; k <= WIDE; k++) { const p = R[min(n - 1, max(0, i + k))], g = ROUND[k + WIDE]; x += p.x * g; y += p.y * g; sum += g; }
      L[i] = { x: x / sum, y: y / sum, h: R[i].h };
    }
    for (let i = max(0, V.length - 3); i < L.length; i++) {
      const a = L[max(0, i - 2)], b = L[i], c = L[min(L.length - 1, i + 2)], ux = b.x - a.x, uy = b.y - a.y, vx = c.x - b.x, vy = c.y - b.y, l = hypot(ux, uy) * hypot(vx, vy);
      const turn = l > 0.05 ? acos(max(-1, min(1, (ux * vx + uy * vy) / l))) : 0;
      V[i] = sqrt(EASY / max(turn / 2, 0.02));
    }
  }

  /** So many metres further on. Past the end of the path, straight ahead. */
  spot(more) {
    const L = this.line, s = max(this.s + more, 0), i = min(floor(s), L.length - 2), t = s - i;
    if (i < 0) return L[0];
    return { x: L[i].x + (L[i + 1].x - L[i].x) * t, y: L[i].y + (L[i + 1].y - L[i].y) * t };
  }

  /** As fast as you can go now and still take every bend ahead, roll gently off the end of the path, or stop before a wall. */
  get top() {
    const V = this.fast;
    let most = 99;
    for (let i = max(0, this.at); i < V.length; i++) most = min(most, sqrt(V[i] ** 2 + 2 * SLOW * max(0, i - this.s - 0.5)));
    return this.end ? min(most, sqrt((this.shut ? 0 : 2.8) + 2 * SLOW * max(0, this.left - 1.4))) : most;
  }
  get left() { return max(0, this.line.length - 1 - this.s); }
}
