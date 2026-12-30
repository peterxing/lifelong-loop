// Other people's cars, buses and bikes: they keep left, keep their distance, and stop for red lights and for you.
import * as THREE from 'three';
import { model } from './assets.js';
import { NEAR, facing } from './city.js';
import { turnTo } from './people.js';
import { unit } from './world.js';

const { min, max, abs, hypot, random, sqrt, floor, cos, sin, PI } = Math;
const KINDS = [['Car_A', 4.2], ['Car_B', 4.7], ['Taxi', 4.7], ['Car_C', 4.6], ['Car_D', 3.9], ['Car_B', 4.7], ['Van', 4.9], ['CityBus', 12], ['Car_A', 4.2], ['Lorry', 7], ['Motorbike', 2.1], ['Taxi', 4.7]];
const limit = (rank) => (rank >= 8 ? 22 : rank >= 5 ? 13.9 : 11.1);

export class Traffic {
  constructor(game) {
    this.game = game;
    this.cars = [];
    this.focus = [0, 0];
    this.big = null;
    this.bike = null;       // the player on a bike: x, y, direction and speed
    this.crossing = null;   // points across a road that someone is about to cross
    this.group = new THREE.Group();
    game.engine.scene.add(this.group);
  }

  setCount(n) {
    while (this.cars.length > n) this.cars.pop().mesh.removeFromParent();
    while (this.cars.length < n) {
      const [kind, long] = KINDS[this.cars.length % KINDS.length], c = { long, mesh: new THREE.Group(), want: 8.5 + random() * 5, edge: null, x: 0, y: 0, dir: [1, 0], turn: 0, speed: 0, fresh: true };
      c.mesh.visible = false;
      this.group.add(c.mesh);
      model('vehicles/' + kind, true).then((m) => {
        const b = new THREE.Mesh(m.body, this.game.city.mats.model);
        b.layers.enable(NEAR);
        c.mesh.add(b);
        if (m.glass) c.mesh.add(new THREE.Mesh(m.glass, this.game.city.mats.glass));
      }).catch((e) => console.warn('car', kind, e));
      this.cars.push(c);
    }
  }

  /** Puts a car on a road near the action: anywhere at the start, later only out of sight. */
  drop(c) {
    const w = this.game.world, anywhere = c.fresh;
    for (let k = 0; k < 4; k++) {
      const a = random() * 2 * PI, r = anywhere ? 40 + random() * 290 : 190 + random() * 150, h = w.nearestRoad(this.focus[0] + cos(a) * r, this.focus[1] + sin(a) * r, 3, 50);
      if (!h || h.road.covered || h.road.len < 12) continue;
      const e = h.road, forward = e.oneWay || random() < 0.5, lane = floor(random() * max(1, e.oneWay ? e.lanes : floor(e.lanes / 2))), p = w.onEdge(e, h.along, w.laneSide(e, lane, forward));
      if (this.big && hypot(p.x - this.big[0], p.y - this.big[1]) < 30) continue;
      if (this.bike && hypot(p.x - this.bike[0], p.y - this.bike[1]) < 24) continue;
      if (this.crossing?.some(([x, y]) => hypot(p.x - x, p.y - y) < 16)) continue;
      if (this.cars.some((o) => o !== c && o.edge && hypot(o.x - p.x, o.y - p.y) < 13.5)) continue;
      Object.assign(c, { edge: e, forward, along: h.along, lane, speed: 7, x: p.x, y: p.y, dir: forward ? p.dir : [-p.dir[0], -p.dir[1]], fresh: false });
      c.turn = facing(...c.dir);
      return true;
    }
    c.edge = null;
    return false;
  }

  next(c) {
    const w = this.game.world, node = c.forward ? c.edge.b : c.edge.a;
    let best = null, score = -10;
    for (const [cell, i] of w.nodes.get(node) ?? []) {
      if (cell === c.edge.c && i === c.edge.e) continue;
      const e = w.edge(cell, i), forward = e.a === node;
      if ((!forward && e.oneWay) || e.rank < 3 || e.covered) continue;
      const L = cell.line, p = (forward ? e.first : e.first + e.num - 1) * 3, q = (forward ? e.first + 1 : e.first + e.num - 2) * 3, d = unit(L[q] - L[p], L[q + 1] - L[p + 1]), along = c.dir[0] * d[0] + c.dir[1] * d[1];
      if (along < -0.6) continue;
      const s = along + (e.name && e.name === c.edge.name ? 0.5 : 0) + random() * 1.1;
      if (s > score) { score = s; best = [e, forward]; }
    }
    return best;
  }

  move(c, dt) {
    const w = this.game.world;
    if (!c.edge || c.edge.c.gone || hypot(c.x - this.focus[0], c.y - this.focus[1]) > 400) {
      c.mesh.visible = false;
      if ((c.wait = (c.wait ?? 0) - dt) > 0 && !c.fresh) return;
      c.wait = 0.4 + random();
      if (!this.drop(c)) return;
    }
    // Leave room for whatever is in front: another car, the bus, or a red light.
    const [dx, dy] = c.dir;
    let gap = 60;
    for (const o of this.cars) {
      if (o === c || !o.edge) continue;
      const ox = o.x - c.x, oy = o.y - c.y, a = ox * dx + oy * dy;
      if (a > 0 && a < gap && abs(oy * dx - ox * dy) < 1.7 && o.dir[0] * dx + o.dir[1] * dy > -0.3) gap = a - (o.long + c.long) / 2;
    }
    if (this.big) {
      const [bx, by, bd] = this.big;
      for (const k of [-5.5, 0, 5.5]) {
        const ox = bx + bd[0] * k - c.x, oy = by + bd[1] * k - c.y, a = ox * dx + oy * dy;
        if (a > 0 && a < gap + 3 && abs(oy * dx - ox * dy) < 2.5) gap = min(gap, a - c.long / 2 - 2);
      }
    }
    for (const [x, y] of this.crossing ?? []) {
      const ox = x - c.x, oy = y - c.y, a = ox * dx + oy * dy - c.long / 2;
      if (a > 0.5 && a < gap + 2 && abs(oy * dx - ox * dy) < 1.8) gap = min(gap, a - 2);
    }
    // A bike: hang back until there's room, then go round it with space to spare.
    let wide = 0, pass = 99;
    if (this.bike) {
      const [bx, by, bd, bv] = this.bike, ox = bx - c.x, oy = by - c.y, a = ox * dx + oy * dy, o = oy * dx - ox * dy, shift = c.shift ?? 0, same = bd[0] * dx + bd[1] * dy > 0.4;
      if (a > -c.long / 2 - 3 && a < 30 && o > -1 && o < 3.6 && same) {
        wide = min(1.9, max(0, 2.35 - (o - shift)));
        if (o < 1.9 && a > c.long / 2) gap = min(gap, a - c.long / 2 - 1.5);
        pass = bv + 3.2;
      }
    }
    c.shift = (c.shift ?? 0) + max(-0.9 * dt, min(1.3 * dt, wide - (c.shift ?? 0)));
    const [state, far] = this.game.city.signalAhead(c.x + dx * c.long / 2, c.y + dy * c.long / 2, dx, dy, 45);
    if (state === 0 || (state === 1 && far > c.speed * 1.4)) gap = min(gap, far - 1);
    const goal = min(c.want, limit(c.edge.rank), pass, sqrt(max(0, 5.2 * (gap - 2.2))));
    c.speed = goal > c.speed ? min(goal, c.speed + 2 * dt) : max(goal, c.speed - 6 * dt);
    c.along += (c.forward ? 1 : -1) * c.speed * dt;
    if (c.along > c.edge.len || c.along < 0) {
      const over = c.along < 0 ? -c.along : c.along - c.edge.len, n = this.next(c);
      if (!n) { c.edge = null; c.wait = 0; return; }
      [c.edge, c.forward] = n;
      c.along = c.forward ? over : c.edge.len - over;
      c.lane = min(c.lane, max(0, (c.edge.oneWay ? c.edge.lanes : floor(c.edge.lanes / 2)) - 1));
    }
    const p = w.onEdge(c.edge, c.along, w.laneSide(c.edge, c.lane, c.forward) - (c.forward ? 1 : -1) * c.shift), tx = p.x - c.x, ty = p.y - c.y, jump = hypot(tx, ty);
    // Ease across lane shifts and corners instead of snapping.
    const k = jump > 12 ? 1 : min(1, (c.speed * dt + jump * 3 * dt) / max(jump, 0.001));
    c.x += tx * k; c.y += ty * k;
    c.dir = c.forward ? p.dir : [-p.dir[0], -p.dir[1]];
    const most = 1.66 * dt * min(2, max(0.2, c.speed / 5)), t = turnTo(c.turn, facing(...c.dir));
    c.turn += max(-most, min(most, t));
    c.mesh.position.set(c.x, w.ground(c.x, c.y) + p.h + 0.05, -c.y);
    c.mesh.rotation.y = c.turn;
    c.mesh.visible = true;
  }

  update(dt) { for (const c of this.cars) this.move(c, min(dt, 0.1)); }
}
