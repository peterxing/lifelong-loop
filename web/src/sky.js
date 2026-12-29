// The time of day and the weather: where the sun really stands over Singapore in late December, and what that does to the light.
import * as THREE from 'three';
import { U, make } from './shaders.js';

const { min, max, sin, cos, asin, atan2, tan, PI, exp } = Math, rad = PI / 180;
const mix = (a, b, t) => a + (b - a) * t, ramp = (a, b, x) => { const t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// The same few colours at four heights of the sun, in degrees. Everything in between is blended.
const KEYS = [
  { at: -11, sun: [0, 0, 0], up: [0.040, 0.054, 0.100], down: [0.030, 0.028, 0.032], zenith: [0.005, 0.009, 0.024], horizon: [0.024, 0.030, 0.056], warm: [0.040, 0.034, 0.052], halo: [0, 0, 0], expose: 1.75 },
  { at: -3, sun: [0, 0, 0], up: [0.130, 0.145, 0.240], down: [0.075, 0.062, 0.066], zenith: [0.030, 0.050, 0.140], horizon: [0.190, 0.165, 0.250], warm: [0.850, 0.350, 0.170], halo: [0.40, 0.14, 0.04], expose: 1.35 },
  { at: 6, sun: [2.7, 1.46, 0.70], up: [0.300, 0.330, 0.450], down: [0.200, 0.150, 0.110], zenith: [0.070, 0.135, 0.310], horizon: [0.440, 0.410, 0.460], warm: [1.250, 0.680, 0.330], halo: [1.00, 0.48, 0.17], expose: 1.05 },
  { at: 30, sun: [2.90, 2.56, 2.10], up: [0.350, 0.440, 0.600], down: [0.225, 0.195, 0.145], zenith: [0.022, 0.088, 0.315], horizon: [0.250, 0.390, 0.590], warm: [0.340, 0.430, 0.560], halo: [0.36, 0.31, 0.22], expose: 0.98 },
];
const DULL = { up: [0.470, 0.510, 0.570], down: [0.210, 0.205, 0.195], zenith: [0.270, 0.310, 0.365], horizon: [0.450, 0.485, 0.530], warm: [0.480, 0.490, 0.510] };

export class Sky {
  constructor(scene) {
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), make.sky());
    this.dome.frustumCulled = false;
    this.dome.renderOrder = 40;
    scene.add(this.dome);
    Object.assign(this, { hour: 9, wet: 0, grey: 0, wetGoal: 0, greyGoal: 0, speed: 1, exposure: 1, sunny: 1, stamp: 0, deep: new THREE.Vector3() });
    this.rain = this.makeRain();
    scene.add(this.rain);
    this.apply();
  }

  setHour(h) { this.hour = (h + 24) % 24; this.apply(); }

  /** clear, cloudy or rain, over some seconds. */
  setWeather(kind, seconds = 0) {
    this.wetGoal = kind === 'rain' ? 1 : 0;
    this.greyGoal = kind === 'rain' ? 1 : kind === 'cloudy' ? 0.55 : 0;
    this.speed = seconds > 0 ? 1 / seconds : 1000;
    if (!seconds) { this.wet = this.wetGoal; this.grey = this.greyGoal; this.apply(); }
  }

  /** How strongly lamps should shine: at night, at dusk, and a little under heavy cloud. */
  get lamps() { return max(U.uDusk.value, this.grey * 0.35); }

  apply() {
    const lat = 1.352 * rad, dec = -23.3 * rad, ha = (this.hour - 13.08) * 15 * rad;
    const el = asin(min(1, max(-1, sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(ha)))), az = atan2(-sin(ha), tan(dec) * cos(lat) - sin(lat) * cos(ha)), deg = el / rad, grey = this.grey;
    U.uSun.value.set(cos(el) * sin(az), sin(el), -cos(el) * cos(az)).normalize();
    let i = 0;
    while (i < 2 && deg > KEYS[i + 1].at) i++;
    const a = KEYS[i], b = KEYS[i + 1], t = min(1, max(0, (deg - a.at) / (b.at - a.at))), s = t * t * (3 - 2 * t);
    const night = 1 - ramp(-7, 5, deg), day = 1 - night, of = (k) => a[k].map((v, j) => { const c = mix(v, b[k][j], s); return DULL[k] ? mix(c, DULL[k][j] * max(day, 0.05) * mix(0.55, 1, ramp(4, 30, deg)), grey * 0.85) : c; });
    const set = (u, c) => u.value.set(...c);
    set(U.uAmbUp, of('up')); set(U.uAmbDown, of('down')); set(U.uZenith, of('zenith')); set(U.uHorizon, of('horizon')); set(U.uWarm, of('warm'));
    U.uHalo.value.set(...of('halo')).multiplyScalar(1 - grey * 0.9);
    this.sunny = ramp(-1, 4, deg) * mix(1, 0.10, grey);
    U.uSunCol.value.set(...of('sun')).multiplyScalar(this.sunny);
    U.uMoonCol.value.set(0.050, 0.064, 0.100).multiplyScalar(night * mix(1, 0.4, grey));
    U.uNight.value = max(night, grey * 0.10 * day);
    U.uDusk.value = 1 - ramp(1, 14, deg);
    U.uWet.value = this.wet;
    U.uWind.value = mix(0.55, 1.3, grey);
    U.uCover.value = mix(0.16, 1, grey);
    U.uFog.value.set(mix(0.00011, 0.00075, grey * grey) * mix(1.35, 1, ramp(5, 30, deg)), 0.0022, 30, 0.96);
    this.exposure = mix(a.expose, b.expose, s) * mix(1, 1.12, grey);
    this.deg = deg;
    this.stamp++;
  }

  makeRain() {
    const n = 1400, pos = new Float32Array(n * 6), end = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      const p = [Math.random() * 36 - 18, Math.random() * 18, Math.random() * 36 - 18];
      pos.set(p, i * 6); pos.set(p, i * 6 + 3);
      end[i * 2 + 1] = 1;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('end', new THREE.BufferAttribute(end, 1));
    const m = new THREE.ShaderMaterial({
      uniforms: { uTime: U.uTime, uWet: U.uWet, uAmbUp: U.uAmbUp, uNight: U.uNight, uAt: { value: new THREE.Vector3() } }, transparent: true, depthWrite: false,
      vertexShader: 'attribute float end; uniform float uTime; uniform vec3 uAt; varying float a; void main() { vec3 p = position; float v = 13.0 + fract(p.x * 7.3) * 5.0; p.x -= uAt.x; p.z -= uAt.z; p.y -= uTime * v + uAt.y; p = vec3(mod(p.x, 36.0) - 18.0, mod(p.y, 18.0) - 6.0, mod(p.z, 36.0) - 18.0); p.y += end * 0.55; p.x += end * 0.05; a = 0.32 * (1.0 - end) * smoothstep(1.0, 4.0, length(p)); gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * p, 1.0); }',
      fragmentShader: 'uniform float uWet, uNight; uniform vec3 uAmbUp; varying float a; void main() { gl_FragColor = vec4(uAmbUp * 1.3 + 0.10 * uNight, a * uWet); }',
    });
    const r = new THREE.LineSegments(g, m);
    r.frustumCulled = false;
    r.renderOrder = 70;
    r.visible = false;
    return r;
  }

  /** Turns the outdoors down for somewhere underground: no sun, and an even light from the lamps. k: how far, 0 to 1. */
  sink(k) {
    const to = (u, x, y, z) => u.value.lerp(this.deep.set(x, y, z), k);
    to(U.uAmbUp, 0.66, 0.65, 0.61); to(U.uAmbDown, 0.47, 0.45, 0.41); to(U.uZenith, 0.20, 0.20, 0.19); to(U.uHorizon, 0.24, 0.24, 0.23); to(U.uWarm, 0.24, 0.24, 0.23); to(U.uHalo, 0, 0, 0); to(U.uSunCol, 0, 0, 0); to(U.uMoonCol, 0, 0, 0);
    U.uNight.value = mix(U.uNight.value, 0.55, k); U.uDusk.value = mix(U.uDusk.value, 1, k); U.uWet.value *= 1 - k;
    U.uFog.value.x *= 1 - k;
  }

  update(dt, eye) {
    U.uTime.value += dt;
    this.rain.visible = this.wet > 0.02;
    this.rain.material.uniforms.uAt.value.set(eye.x % 36, eye.y % 18, eye.z % 36);
    if (this.wet !== this.wetGoal || this.grey !== this.greyGoal) {
      const step = dt * this.speed, to = (v, g) => (v < g ? min(g, v + step) : max(g, v - step));
      this.wet = to(this.wet, this.wetGoal);
      this.grey = to(this.grey, this.greyGoal);
      this.apply();
    }
  }
}
