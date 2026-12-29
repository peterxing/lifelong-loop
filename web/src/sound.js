// Music, places and small sounds. Browsers only allow sound after a tap or a key, so wake() is called on the first one.
import levels from '../../Content/Data/audio.json';
import { profile } from './profile.js';
import { get } from './world.js';

const volume = Object.fromEntries(levels.map((a) => [a.name, a.volume])), { min, max, random } = Math;

class Sound {
  constructor() {
    Object.assign(this, { ctx: null, shelf: new Map(), tracks: [], music: '', place: '', layer: null, duckNow: 1, duckGoal: 1, duckSpeed: 2, around: 1, aroundNow: 1, last: new Map(), hidden: false });  // around: how much of the place is heard, such as a station from inside a train
    this.ext = document.createElement('audio').canPlayType('audio/webm; codecs="opus"') ? 'webm' : 'm4a';
  }

  wake() {
    if (!this.ctx) {
      const Context = window.AudioContext ?? window.webkitAudioContext;
      if (!Context) return;
      this.ctx = new Context();
      this.out = this.ctx.createDynamicsCompressor();
      this.out.threshold.value = -8;
      this.out.connect(this.ctx.destination);
      const { music, place } = this;
      this.music = this.place = '';
      this.setMusic(music);
      this.setPlace(place);
      for (const n of ['ui_click', 'ui_open', 'ui_close', 'notice_ping']) this.get(n);
    }
    if (this.ctx.state === 'suspended' && !this.hidden) this.ctx.resume();
  }

  /** Quiet while the tab is in the background. */
  hide(on) { this.hidden = on; if (this.ctx) on ? this.ctx.suspend() : this.ctx.resume(); }

  get(name) {
    if (!this.shelf.has(name)) {
      this.shelf.set(name, (async () => this.ctx.decodeAudioData(await get(`sound/${name}.${this.ext}`, 'arrayBuffer')))().catch((e) => { console.warn('sound', name, e.message); this.shelf.delete(name); return null; }));
    }
    return this.shelf.get(name);
  }

  async play(name, vol = 1, rate = 1) {
    if (!this.ctx || this.hidden || this.ctx.state !== 'running') return;
    const b = await this.get(name);
    if (!b) return;
    const s = this.ctx.createBufferSource(), g = this.ctx.createGain();
    s.buffer = b;
    s.playbackRate.value = rate;
    g.gain.value = vol * (volume[name] ?? 1) * profile.data.effects;
    s.connect(g).connect(this.out);
    s.start();
  }

  /** The little sounds people make instead of words. */
  blip([voice, pitch]) { this.play(`blip_${voice}_${String(Math.floor(random() * 12)).padStart(2, '0')}`, 0.5, pitch * (0.94 + random() * 0.12)); }

  async start(name, { fade = 1.5, vol = 1, music = false, goal = 1, when = 0 } = {}) {
    const t = { name, music, base: vol * (volume[name] ?? 1), v: 0, goal, speed: fade > 0 ? 1 / fade : 100, stop: false };
    this.tracks.push(t);
    const b = await this.get(name);
    if (!b || t.stop) { t.dead = true; return t; }
    t.node = this.ctx.createBufferSource();
    t.node.buffer = b;
    t.node.loop = true;
    t.gain = this.ctx.createGain();
    t.gain.gain.value = 0;
    t.node.connect(t.gain).connect(this.out);
    t.node.start(when);
    return t;
  }

  fadeOut(which, fade) { for (const t of this.tracks) if (which(t) && !t.stop) { t.goal = 0; t.stop = true; t.speed = fade > 0 ? 1 / fade : 100; } }

  setMusic(name, fade = 1.5) {
    if (name === this.music) return;
    this.music = name;
    this.layer = null;
    if (!this.ctx) return;
    this.fadeOut((t) => t.music, fade);
    if (name) this.start(name, { fade, music: true });
  }

  setPlace(name, fade = 2, vol = 1) {
    if (name === this.place) return;
    this.place = name;
    if (!this.ctx) return;
    this.fadeOut((t) => !t.music, fade);
    if (name) this.start(name, { fade, vol });
  }

  /** Four parts of one tune, joining in as the weeks go by. */
  async layers(on, level = 0) {
    if (!this.ctx) return;
    if (on && !this.layer) {
      this.setMusic('', 0.8);
      this.music = 'layers';
      const names = [1, 2, 3, 4].map((i) => `mus_loop_sim_${i}`), mine = this.layer = { level, parts: [] };
      await Promise.all(names.map((n) => this.get(n)));
      if (this.layer !== mine) return;
      const when = this.ctx.currentTime + 0.05;
      mine.parts = await Promise.all(names.map((n) => this.start(n, { fade: 1.4, music: true, goal: 0, when })));
    }
    if (on) { this.layer.level = level; } else { this.setMusic('', 1.2); this.layer = null; }
  }

  duck(to, seconds) { this.duckGoal = to; this.duckSpeed = 1 / max(seconds, 0.05); }

  /** A sound that runs for as long as something does, such as the engine: returns a way to set its volume and speed. */
  loop(name) {
    let node, gain, asked = false;
    return (vol, rate = 1) => {
      if (!this.ctx) return;
      if (!asked && vol > 0.01) {
        asked = true;
        this.get(name).then((b) => {
          if (!b) return;
          node = this.ctx.createBufferSource(); gain = this.ctx.createGain();
          node.buffer = b; node.loop = true; gain.gain.value = 0;
          node.connect(gain).connect(this.out);
          node.start();
        });
      }
      if (!gain) return;
      gain.gain.setTargetAtTime(vol * (volume[name] ?? 1) * profile.data.effects, this.ctx.currentTime, 0.06);
      node.playbackRate.setTargetAtTime(rate, this.ctx.currentTime, 0.1);
    };
  }

  update(dt) {
    if (!this.ctx) return;
    const to = (v, g, s) => (v < g ? min(g, v + s) : max(g, v - s));
    this.duckNow = to(this.duckNow, this.duckGoal, dt * this.duckSpeed);
    this.aroundNow = to(this.aroundNow, this.around, dt * 0.9);
    this.layer?.parts.forEach((t, i) => { t.goal = min(1, max(0, this.layer.level - i)); });
    for (const t of this.tracks) {
      t.v = to(t.v, t.goal, dt * t.speed);
      if (t.gain) t.gain.gain.value = t.v * t.base * (t.music ? profile.data.music * this.duckNow : profile.data.effects * this.aroundNow);
      if (t.stop && t.v <= 0.001) { t.node?.stop(); t.gain?.disconnect(); t.dead = true; }
    }
    if (this.tracks.some((t) => t.dead)) {
      this.tracks = this.tracks.filter((t) => !t.dead);
      // Long pieces take a lot of memory once unpacked, so keep only the ones that are playing.
      for (const n of this.shelf.keys()) if (/^(mus|amb)_/.test(n) && n !== this.music && n !== this.place && !(this.layer && n.includes('loop_sim')) && !this.tracks.some((t) => t.name === n)) this.shelf.delete(n);
    }
  }
}

export const sound = new Sound();
