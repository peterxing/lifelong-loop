// The whole network over the island: a ribbon for every line, a bead for every station, and a dot for every train that's running.
import * as THREE from 'three';
import { hex } from './build.js';

const { hypot, max, min, floor } = Math;

const LINE = {
  vertex: `
attribute vec4 way;
uniform vec2 uSize;
uniform float uWide;
varying vec2 vU;
varying float vCover;
void main() {
	vec4 a = projectionMatrix * viewMatrix * vec4(position, 1.0), b = projectionMatrix * viewMatrix * vec4(position + way.xyz * 30.0, 1.0);
	float side = way.w > 0.0 ? 1.0 : -1.0;
	vec2 d = (b.xy / max(b.w, 0.1) - a.xy / max(a.w, 0.1)) * uSize;
	d = length(d) > 1e-5 ? normalize(d) : vec2(1.0, 0.0);
	a.xy += vec2(-d.y, d.x) * side * uWide / uSize * a.w;
	gl_Position = a;
	vU = vec2(abs(way.w) - 1.0, side);
	vCover = uv.x;
}`,
  fragment: `
uniform vec3 uColour;
uniform float uShow;
varying vec2 vU;
varying float vCover;
void main() {
	float e = abs(vU.y), edge = smoothstep(0.62, 0.72, e);
	vec3 col = mix(uColour, vec3(0.96, 0.96, 0.92), edge);
	// underground it's drawn with gaps
	float dash = mix(1.0, smoothstep(0.02, 0.08, abs(fract(vU.x / 150.0) - 0.5) - 0.14), vCover);
	col = mix(uColour * 0.45, col, dash);
	gl_FragColor = vec4(col, uShow * smoothstep(1.0, 0.9, e));
}`,
};
const DOT = {
  vertex: `
attribute vec4 look;
uniform float uRatio;
varying vec4 vL;
void main() {
	vL = look;
	gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0);
	gl_PointSize = look.w * uRatio;
}`,
  station: `
varying vec4 vL;
void main() {
	float r = length(gl_PointCoord - 0.5) * 2.0;
	if (r > 1.0) discard;
	gl_FragColor = vec4(mix(vec3(0.98, 0.97, 0.93), vL.rgb, smoothstep(0.52, 0.62, r)), smoothstep(1.0, 0.88, r));
}`,
  train: `
varying vec4 vL;
void main() {
	vec2 q = abs(gl_PointCoord - 0.5) * 2.0;
	float r = max(q.x, q.y);
	if (r > 0.95) discard;
	gl_FragColor = vec4(mix(vL.rgb, vec3(1.0), smoothstep(0.55, 0.66, r)), 1.0);
}`,
};

export class Net {
  constructor(game, rail) {
    Object.assign(this, { game, rail, root: new THREE.Group(), size: { value: new THREE.Vector2(1, 1) }, ratio: { value: 1 }, lines: {}, line: null, chosen: null });
    this.root.visible = false;
    game.engine.scene.add(this.root);
    const over = { transparent: true, depthTest: false, depthWrite: false, fog: false };
    for (const l of Object.values(rail.lines)) {
      const parts = this.trace(l), pos = [], way = [], cover = [], idx = [];
      for (const p of parts) {
        let along = 0;
        p.forEach((q, i) => {
          const a = p[max(0, i - 1)], b = p[min(p.length - 1, i + 1)], d = hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) || 1;
          if (i) along += hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]);
          for (const s of [1, -1]) { pos.push(q[0], q[2], -q[1]); way.push((b[0] - a[0]) / d, (b[2] - a[2]) / d, -(b[1] - a[1]) / d, s * (1 + along)); cover.push(q[3], 0); }
          if (i) { const k = pos.length / 3; idx.push(k - 4, k - 3, k - 2, k - 3, k - 1, k - 2); }
        });
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
      g.setAttribute('way', new THREE.BufferAttribute(new Float32Array(way), 4));
      g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(cover), 2));
      g.setIndex(idx);
      const c = new THREE.Color(l.color).convertSRGBToLinear(), m = new THREE.Mesh(g, new THREE.ShaderMaterial({ ...over, side: THREE.DoubleSide, uniforms: { uSize: this.size, uWide: { value: 5 }, uColour: { value: new THREE.Vector3(...hex(l.color).map((v) => v / 255)) }, uShow: { value: 1 } }, vertexShader: LINE.vertex, fragmentShader: LINE.fragment }));
      m.frustumCulled = false;
      m.renderOrder = 80;
      m.userData = { c, parts };
      this.lines[l.id] = m;
      this.root.add(m);
    }
    const dots = (n, frag, order) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
      g.setAttribute('look', new THREE.BufferAttribute(new Float32Array(n * 4), 4));
      const p = new THREE.Points(g, new THREE.ShaderMaterial({ ...over, uniforms: { uRatio: this.ratio }, vertexShader: DOT.vertex, fragmentShader: frag }));
      p.frustumCulled = false;
      p.renderOrder = order;
      this.root.add(p);
      return p;
    };
    this.beads = dots(rail.stations.length, DOT.station, 82);
    this.trains = dots(rail.services.reduce((n, v) => n + v.trains, 0) + 1, DOT.train, 83);
    rail.stations.forEach((s) => this.beads.geometry.attributes.position.setXYZ(s.i, s.x, this.high(s.x, s.y, s.stops[0]), -s.y));
    this.pick(null);
  }

  /** Where a line is drawn at a spot: just over the tracks, or over the ground above them. */
  high(x, y, q) { const g = this.game.world.ground(x, y); return max(g, q?.up ? this.rail.at(q.service, q.d).z : g) + 9; }

  /** One path for each stretch of a line, however many services run over it. */
  trace(line) {
    const seen = new Set(), key = (x, y) => `${floor(x / 60)},${floor(y / 60)}`, parts = [];
    for (const v of line.services) {
      let p = [];
      const mine = [], end = () => { if (p.length > 2) parts.push(p); p = []; };
      for (let d = 0; ; d += 45) {
        const q = this.rail.at(v, min(d, v.length - 0.01)), k = key(q.x, q.y), gx = floor(q.x / 60), gy = floor(q.y / 60);
        let old = false;
        for (let a = -1; a <= 1 && !old; a++) for (let b = -1; b <= 1 && !old; b++) old = seen.has(`${gx + a},${gy + b}`);
        mine.push(k);
        const g = this.game.world.ground(q.x, q.y), e = [q.x, q.y, max(q.z, g) + 7, q.cover ? 1 : 0];
        if (old) { if (p.length) { p.push(e); end(); } this.last = e; } else { if (!p.length && this.last) p.push(this.last); p.push(e); this.last = null; }
        if (d >= v.length) break;
      }
      end();
      this.last = null;
      for (const k of mine) seen.add(k);
    }
    return parts;
  }

  /** Brings one line forward, and one station. */
  pick(line, station = null) {
    this.line = line; this.chosen = station;
    for (const [id, m] of Object.entries(this.lines)) { const on = !line || id === line.id; m.material.uniforms.uShow.value = on ? 1 : 0.30; m.material.uniforms.uWide.value = on ? (line ? 8.5 : 5.5) : 4; m.renderOrder = on ? 81 : 80; }
    const L = this.beads.geometry.attributes.look;
    for (const s of this.rail.stations) {
      const lines = [...new Set(s.stops.map((q) => q.service.line))], on = !line || lines.includes(line), me = s === station, c = me ? [1, 0.77, 0.24] : hex((line && on ? line : lines[0]).color).map((v) => v / 255);
      L.setXYZW(s.i, ...c, me ? 25 : !on ? 0 : line ? (lines.length > 1 ? 17 : 13) : lines.length > 1 ? 11 : 8);
    }
    L.needsUpdate = true;
  }

  show(on) { this.root.visible = on; }

  /** mine: the player's own train, drawn bigger: where it is, and its line. */
  update(clock, mine = null) {
    if (!this.root.visible) return;
    this.size.value.set(innerWidth, innerHeight);
    this.ratio.value = this.game.engine.renderer.getPixelRatio();
    const P = this.trains.geometry.attributes.position, L = this.trains.geometry.attributes.look, R = this.rail, o = {};
    let n = 0;
    const put = (v, d, px, c) => { R.at(v, d, o); P.setXYZ(n, o.x, max(o.z, o.g) + 11, -o.y); L.setXYZW(n++, ...c, px); };
    for (const v of R.services) {
      if (this.line && v.line !== this.line) continue;
      const c = hex(v.line.color).map((x) => x / 255 * 0.8);
      for (const [d] of R.running(v, clock)) put(v, d, 9, c);
    }
    if (mine) put(mine.v, mine.d, 20, [1, 0.45, 0.30]);
    this.trains.geometry.setDrawRange(0, n);
    P.needsUpdate = L.needsUpdate = true;
  }
}
