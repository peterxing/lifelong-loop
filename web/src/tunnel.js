// What's outside the windows underground: a round tunnel of concrete rings, cables, and lamps going by.
// Only a few hundred metres exist at a time, laid ahead of the train and taken up behind it.
import * as THREE from 'three';
import { Build, hex } from './build.js';
import { U } from './shaders.js';

const { PI, sin, cos, floor, ceil, max } = Math;
const CHUNK = 48, STEP = 4, RADIUS = 2.9, MIDDLE = 1.72, BED = -0.42;
export const HALL = 7;                                  // a station's hall reaches this far past each end of its trains

const VERTEX = `
attribute vec2 way;
varying vec3 vR;
varying vec2 vU;
void main() {
	vU = way;
	vec4 seen = modelViewMatrix * vec4(position, 1.0);
	vR = seen.xyz;
	gl_Position = projectionMatrix * seen;
}`;
// way.x: metres along the line. way.y: metres round the wall from the bed on the right, over the top; below zero for the bed itself.
const FRAGMENT = `
uniform sampler2D uNoise;
uniform vec3 uTrain;
varying vec3 vR;
varying vec2 vU;
const float ROUND = 13.0;
float band(float x, float at, float half_) { return smoothstep(half_ + 0.02, half_, abs(x - at)); }
void main() {
	float s = vU.x, a = vU.y, dist = length(vR);
	vec3 n = texture2D(uNoise, vec2(s / 9.0, a / 9.0)).rgb, base;
	float lamp = (fract(s / 11.0) - 0.5) * 11.0, arc = a - 9.4, lamp2 = (fract(s / 11.0 + 0.5) - 0.5) * 11.0, arc2 = a - 4.3;
	if (a < 0.0) {
		float o = -a - 2.2;                                   // metres left of the middle of the track
		base = vec3(0.20, 0.195, 0.185) * (0.75 + 0.5 * n.r);
		base = mix(base, vec3(0.30, 0.29, 0.27), band(abs(o), 0.72, 0.28));
		base = mix(base, vec3(0.52, 0.50, 0.48), band(abs(o), 0.72, 0.045) * 0.9);
		base = mix(base, vec3(0.50, 0.46, 0.34), band(o, 1.5, 0.09));
		arc = 5.0 - o; arc2 = 5.0 + o;
	} else {
		float ring = fract(s / 1.4), key = fract(a / 2.6 + floor(s / 1.4) * 0.5);
		base = vec3(0.36, 0.355, 0.335) * (0.72 + 0.5 * n.g);
		base *= mix(1.0, 0.45, 1.0 - smoothstep(0.0, 0.03, min(ring, 1.0 - ring)));
		base *= mix(1.0, 0.62, 1.0 - smoothstep(0.0, 0.02, min(key, 1.0 - key)));
		float bolts = smoothstep(0.10, 0.05, length(vec2((ring - 0.5) * 1.4 - 0.45 * sign(ring - 0.5), (fract(a / 1.3) - 0.5) * 1.3)));
		base *= 1.0 - 0.55 * bolts;
		// cables on one side, a walkway and its rail on the other
		for (int i = 0; i < 4; i++) base = mix(base, i == 1 ? vec3(0.32, 0.08, 0.05) : vec3(0.05, 0.05, 0.055), band(a, 2.9 + float(i) * 0.22, 0.055));
		base = mix(base, vec3(0.42, 0.41, 0.38), band(a, 11.3, 0.16));
		base = mix(base, vec3(0.60, 0.50, 0.16), band(a, 10.25, 0.035));
	}
	float near = 1.0 / (1.0 + 0.55 * (lamp * lamp + arc * arc)) + 1.0 / (1.0 + 0.55 * (lamp2 * lamp2 + arc2 * arc2));
	vec3 col = base * (vec3(0.020, 0.022, 0.026) + vec3(1.0, 0.86, 0.66) * near * 2.1);
	// light from the train's own windows
	float beside = smoothstep(-3.0, 1.0, s - uTrain.x) * smoothstep(-3.0, 1.0, uTrain.y - s);
	col += base * vec3(0.95, 0.97, 1.0) * beside * 0.17 * (a < 0.0 ? 0.35 : smoothstep(0.0, 2.6, a) * smoothstep(13.0, 10.4, a));
	// and from its headlamps
	float ahead = s - uTrain.y;
	col += base * vec3(1.0, 0.93, 0.80) * uTrain.z * smoothstep(-0.5, 4.0, ahead) * exp(-max(ahead, 0.0) * 0.035) * 0.55;
	if (a > 0.0) col += vec3(1.0, 0.90, 0.72) * (band(a, 9.4, 0.10) * step(abs(lamp), 0.62) + band(a, 4.3, 0.10) * step(abs(lamp2), 0.62)) * 2.4;
	col *= exp(-dist * 0.0065);
	gl_FragColor = vec4(col, 1.0);
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`;

// The way out into the open, seen from inside: a bright shape that fills the frame as the train reaches it.
const GLARE = `
uniform vec3 uHorizon, uSunCol;
varying vec3 vR;
varying vec2 vU;
void main() {
	vec3 day = uHorizon * 2.6 + uSunCol * 0.35 + 0.02;
	float low = smoothstep(-0.2, 1.4, vU.y);
	gl_FragColor = vec4(mix(day * vec3(0.42, 0.46, 0.36), day, low), 1.0);
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`;

export class Tunnel {
  constructor(game, rail) {
    Object.assign(this, { game, rail, service: null, chunks: new Map(), root: new THREE.Group() });
    this.mat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { uNoise: U.uNoise, uTrain: { value: new THREE.Vector3() }, uGain: U.uGain }, vertexShader: VERTEX, fragmentShader: FRAGMENT });
    // The sky's colours as they were outside: underground the shared ones are turned down.
    this.day = { uHorizon: { value: new THREE.Vector3() }, uSunCol: { value: new THREE.Vector3() } };
    this.glare = new THREE.ShaderMaterial({ uniforms: { ...this.day, uGain: U.uGain }, vertexShader: VERTEX, fragmentShader: GLARE, side: THREE.DoubleSide });
    game.engine.scene.add(this.root);
  }

  /** One small piece of each material, for having them made ready before they're needed. */
  sample() {
    const g = new THREE.Group(), e = new THREE.BufferGeometry();
    e.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3));
    e.setAttribute('way', new THREE.BufferAttribute(new Float32Array(6), 2));
    g.add(new THREE.Mesh(e, this.mat), new THREE.Mesh(e, this.glare));
    return g;
  }

  /** Is this spot inside a tunnel, and not in a station? */
  bored(v, s) {
    if (!this.rail.at(v, s, this.tmp ??= {}).cover) return false;
    const d = this.rail.wrap(v, s), H = v.half + HALL;
    return !v.stops.some((q) => !q.up && Math.abs(q.d - d) < H - 0.01 || (v.loop && !q.up && v.length - Math.abs(q.d - d) < H - 0.01));
  }

  build(v, k) {
    const R = this.rail, g = new THREE.Group(), pos = [], way = [], idx = [], o0 = R.at(v, (k + 0.5) * CHUNK), O = [o0.x, o0.y, o0.z];
    // break the stretch where stations and daylight begin
    const cuts = [k * CHUNK];
    for (let s = k * CHUNK + 1; s <= (k + 1) * CHUNK; s++) if (this.bored(v, s - 0.5) !== this.bored(v, s - 1.5)) cuts.push(s - 1);
    cuts.push((k + 1) * CHUNK);
    const wall = [], n = 18, from = -Math.asin((MIDDLE - BED) / RADIUS), sweep = PI - 2 * from;
    for (let i = 0; i <= n; i++) { const a = from + sweep * i / n; wall.push([-cos(a) * RADIUS, MIDDLE + sin(a) * RADIUS, i / n * 13]); }
    const half = Math.sqrt(RADIUS ** 2 - (MIDDLE - BED) ** 2), bed = [[half, BED, -(2.2 + half)], [-half, BED, -(2.2 - half)]];
    for (let c = 0; c + 1 < cuts.length; c++) {
      const a = cuts[c], b = cuts[c + 1];
      if (b - a < 0.5 || !this.bored(v, (a + b) / 2)) continue;
      const m = max(1, ceil((b - a) / STEP));
      for (const row of [wall, bed]) {
        const base = pos.length / 3, w = row.length;
        for (let i = 0; i <= m; i++) {
          const s = a + (b - a) * i / m, q = R.at(v, s);
          for (const [o, h, u] of row) { pos.push(q.x - q.dy * o - O[0], q.z + h - O[2], -(q.y + q.dx * o - O[1])); way.push(s, u); }
          if (i) for (let j = 0; j + 1 < w; j++) { const p = base + (i - 1) * w + j; idx.push(p, p + w, p + w + 1, p, p + w + 1, p + 1); }
        }
      }
      for (const [s, dir] of [[a, -1], [b, 1]]) {
        if (R.at(v, s + dir * 3).cover) continue;
        const q = R.at(v, s), P = (o, h) => [q.x - q.dy * o - O[0], q.y + q.dx * o - O[1], q.z + h - O[2]], G = new Build(), r = [P(-3.2, -0.6), P(3.2, -0.6), P(3.2, 5.2), P(-3.2, 5.2)];
        G.quad(...r, hex('FFFFFF'));
        const e = G.done();
        e.setAttribute('way', new THREE.BufferAttribute(new Float32Array([0, 0, 0, 0, 0, 1, 0, 1]), 2));
        g.add(new THREE.Mesh(e, this.glare));
      }
    }
    if (idx.length) {
      const e = new THREE.BufferGeometry();
      e.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
      e.setAttribute('way', new THREE.BufferAttribute(new Float32Array(way), 2));
      e.setIndex(idx);
      e.computeBoundingSphere();
      const mesh = new THREE.Mesh(e, this.mat);
      mesh.renderOrder = 8;
      g.add(mesh);
    }
    g.position.set(O[0], O[2], -O[1]);
    this.root.add(g);
    return g;
  }

  /** Keeps the tunnel there around a train whose middle is at d, on the stretch where the camera could see it. */
  update(v, d, half, lit, show) {
    this.root.visible = show;
    if (v !== this.service) { this.clear(); this.service = v; }
    if (!v) return;
    this.mat.uniforms.uTrain.value.set(d - half, d + half, lit);
    const a = floor((d - half - 90) / CHUNK), b = floor((d + half + 200) / CHUNK);
    for (const [k, g] of this.chunks) if (k < a - 1 || k > b + 1) { g.traverse((m) => m.geometry?.dispose()); this.root.remove(g); this.chunks.delete(k); }
    // One a frame is plenty, the ones the train is in first.
    const want = [];
    for (let k = a; k <= b; k++) if (!this.chunks.has(k) && (v.loop || (k + 1) * CHUNK > 0 && k * CHUNK < v.length)) want.push(k);
    want.sort((p, q) => Math.abs(p * CHUNK + 24 - d) - Math.abs(q * CHUNK + 24 - d));
    for (const k of want.slice(0, this.chunks.size ? 1 : 99)) this.chunks.set(k, this.build(v, k));
  }

  clear() { for (const g of this.chunks.values()) { g.traverse((m) => m.geometry?.dispose()); this.root.remove(g); } this.chunks.clear(); }
}
