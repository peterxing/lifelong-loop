// Keyboard, mouse, gamepad and touch, gathered into what the player wants this frame.
import { sound } from './sound.js';

const { min, max, abs, hypot } = Math, clamp = (v, lo, hi) => min(hi, max(lo, v));
const KEYS = { KeyW: 'up', ArrowUp: 'up', KeyS: 'down', ArrowDown: 'down', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', KeyE: 'e', KeyQ: 'q', ShiftLeft: 'shift', ShiftRight: 'shift', Space: 'space', Enter: 'enter', NumpadEnter: 'enter', Digit1: '1', Digit2: '2', Digit3: '3', Numpad1: '1', Numpad2: '2', Numpad3: '3', Digit4: '4', Numpad4: '4', Digit5: '5', Numpad5: '5', Digit6: '6', Numpad6: '6', KeyF: 'f', KeyH: 'h', KeyC: 'c', KeyK: 'k', KeyB: 'b', KeyR: 'r', KeyM: 'm', KeyP: 'p', Escape: 'esc' };

export class Input {
  constructor(canvas) {
    Object.assign(this, { canvas, down: new Set(), hits: new Set(), move: [0, 0], look: [0, 0], up: 0, zoom: 0, gas: 0, brake: 0, use: false, door: false, horn: false, bell: false, camera: false, fast: false, touch: matchMedia('(pointer: coarse)').matches, stick: [0, 0], held: { gas: 0, brake: 0, up: 0, down: 0 }, turn: [0, 0], wheel: 0, pads: new Map(), pinch: 0, padWas: {}, tap: null, press0: null });
    const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== 'range';
    addEventListener('keydown', (e) => {
      sound.wake();
      if (typing(e) && e.code !== 'Escape') return;
      const k = KEYS[e.code];
      if (!k || e.ctrlKey || e.metaKey || e.altKey) return;
      // Enter and Space press whatever button has the keyboard's attention, unless that's nothing.
      const on = document.activeElement, own = on && on !== document.body && on !== canvas && on.closest?.('button, a, input, summary');
      if ((k === 'enter' || k === 'space') && own && !own.dataset.auto) return;
      if (own?.type === 'range' && ['left', 'right', 'up', 'down'].includes(k) && e.code.startsWith('Arrow')) return;
      if (e.code.startsWith('Arrow') || k === 'space') { if (!e.target.closest?.('.scroll')) e.preventDefault(); }
      if (k === 'enter' && own) e.preventDefault();
      if (!e.repeat) this.hits.add(k);
      this.down.add(k);
    });
    addEventListener('keyup', (e) => { const k = KEYS[e.code]; if (k) this.down.delete(k); });
    addEventListener('blur', () => { this.down.clear(); this.clear(); });
    addEventListener('pointerdown', (e) => { sound.wake(); if (e.pointerType !== 'mouse') this.touch = true; else if (e.pointerType === 'mouse' && !matchMedia('(pointer: coarse)').matches) this.touch = false; }, { capture: true });

    // Drag on the picture to look round; pinch or scroll to move closer.
    canvas.addEventListener('pointerdown', (e) => {
      document.activeElement?.blur?.();
      canvas.setPointerCapture(e.pointerId);
      this.pads.set(e.pointerId, [e.clientX, e.clientY]);
      this.press0 = this.pads.size > 1 ? null : [e.clientX, e.clientY];
      this.pinch = 0;
    });
    canvas.addEventListener('pointermove', (e) => {
      const p = this.pads.get(e.pointerId);
      if (!p) return;
      const dx = e.clientX - p[0], dy = e.clientY - p[1];
      p[0] = e.clientX; p[1] = e.clientY;
      if (this.pads.size === 2) {
        const [a, b] = [...this.pads.values()], d = hypot(a[0] - b[0], a[1] - b[1]);
        if (this.pinch) this.wheel += clamp((d - this.pinch) / 24, -1, 1);
        this.pinch = d;
        return;
      }
      // A mouse turns your head; a finger drags the world.
      const k = e.pointerType === 'mouse' ? 0.20 : -0.26;
      this.turn[0] += dx * k; this.turn[1] += dy * k;
    });
    for (const n of ['pointerup', 'pointercancel']) canvas.addEventListener(n, (e) => {
      this.pads.delete(e.pointerId);
      this.pinch = 0;
      const p = this.press0;  // a press that hardly moved is a tap: somewhere on the picture was picked
      if (n === 'pointerup' && p && hypot(e.clientX - p[0], e.clientY - p[1]) < 7) this.tap = [e.clientX, e.clientY];
      this.press0 = null;
    });
    canvas.addEventListener('wheel', (e) => { e.preventDefault(); this.wheel -= Math.sign(e.deltaY); }, { passive: false });
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  clear() { this.stick = [0, 0]; this.held = { gas: 0, brake: 0, up: 0, down: 0 }; this.pads.clear(); }
  hit(...keys) { return keys.some((k) => this.hits.has(k)); }
  press(k) { this.hits.add(k); }

  /** Reads everything once a frame. While a panel is open only the menu keys count. */
  read(game, dt) {
    const D = this.down, on = (...k) => k.some((q) => D.has(q)), pad = [...navigator.getGamepads?.() ?? []].find((p) => p?.connected && p.mapping === 'standard'), axis = (i) => { const v = pad?.axes[i] ?? 0; return abs(v) > 0.18 ? v : 0; }, button = (i) => pad?.buttons[i]?.value ?? 0;
    if (pad) {
      // A gamepad's buttons behave like the keys they stand for.
      const map = { 0: ['enter', 'e'], 1: ['k', '3'], 2: ['f', '1'], 3: ['c', '2', 'b'], 8: ['m'], 9: ['esc'], 10: ['h'] };
      for (const [i, keys] of Object.entries(map)) { const v = button(i) > 0.5; if (v && !this.padWas[i]) for (const k of keys) this.hits.add(k); this.padWas[i] = v; }
      if (pad.buttons.some((b) => b.pressed)) sound.wake();
    }
    const free = !game.panel;
    this.move = free ? [clamp(on('right') - on('left') + axis(0) + this.stick[0], -1, 1), clamp(on('up') - on('down') - axis(1) + this.stick[1], -1, 1)] : [0, 0];
    this.up = free ? on('e') - on('q') + button(7) - button(6) + this.held.up - this.held.down : 0;
    this.gas = free ? clamp(max(on('up') ? 1 : 0, button(7), this.held.gas), 0, 1) : 0;
    this.brake = free ? clamp(max(on('down') || (on('space') && (game.mode === 'explore' || game.biked || game.flying)) ? 1 : 0, button(6), this.held.brake), 0, 1) : 0;
    this.look = free ? [this.turn[0] + axis(2) * 120 * dt, this.turn[1] + axis(3) * 90 * dt] : [0, 0];
    this.zoom = free ? clamp(this.wheel, -3, 3) : 0;
    this.turn = [0, 0];
    this.wheel = 0;
    this.use = free && this.hit('e', 'enter', 'space');
    this.door = free && this.hit('f');
    this.horn = free && this.hit('h');
    this.bell = free && (this.hit('h') || (this.hit('b') && !this.hit('c')));  // one button of a gamepad is both b and c
    this.camera = free && this.hit('c');
    this.fast = on('shift') || button(4) > 0.5;
    if (free && game.fade < 0.3) this.choose(game);
    if (this.hit('m') && game.mode !== 'title') game.open(game.panel === 'map' ? '' : 'map');
    if (this.hit('esc', 'p') || (game.panel && pad && this.hit('k'))) game.open(game.panel ? '' : game.mode === 'title' ? '' : 'pause');
    this.hits.clear();
  }

  /** Every choice can be made without a mouse: 1, 2, 3 to pick, Enter to go on. */
  choose(game) {
    const n = this.hit('1') ? 0 : this.hit('2') ? 1 : this.hit('3') ? 2 : -1, go = this.hit('enter'), rail = game.railed ? game.metro : null;
    switch (game.mode) {
      case 'title': if (go) game.start(); break;
      case 'ride':
        if (this.hit('k')) game.skipRide();
        else if (game.landed) game.arrivals.press(n, go || this.hit('e', 'space'));
        else if (rail?.tale?.ask) { if (n >= 0) rail.answer(n); else if (go) rail.goOn(); } else if (rail && (go || this.hit('e'))) rail.giveSeat();
        break;
      case 'talk': case 'finale': if (this.hit('k')) game.skipTalk(); break;
      case 'walk': if (this.hit('b')) game.leaveStage(); break;
      case 'notice': if (n >= 0) game.chooseNotice(n); else if (go) game.afterNotice(); break;
      case 'design': if (n >= 0) game.choosePick(game.slot, n); else if (go) game.pickDone(); break;
      case 'dials': if (go) game.runLoop(); break;
      case 'check': if (go) game.adjustLoop(true); break;
      case 'result': if (this.hit('r') && game.outcome.stars < 3) game.retryLoop(); else if (go) game.closeLoop(); break;
      case 'recall': if (n >= 0) game.answerRecall(n); else if (go) game.afterRecall(); break;
      case 'stamp': if (go) game.afterStamp(); break;
      case 'explore':
        // A gamepad's X is both F and 1, and its Y is both C and 2. In a plane they're the wheels and the view.
        if (n >= 0 && !(game.flying && this.hit('f', 'c'))) game.setTravel(['fly', 'drive', 'walk'][n]); else if (this.hit('4')) game.setTravel('mrt'); else if (this.hit('5')) game.setTravel('cycle'); else if (this.hit('6')) game.setTravel('plane');
        else if (game.flying) game.pilot.press(go, this.hit('e'), this.hit('q'), this.hit('r'));
        else if (rail) { if (go || this.hit('e')) rail.phase === 'here' ? rail.board() : rail.getOff(); if (this.hit('f')) rail.faster(); if (this.hit('r')) rail.takeControls(); }
        break;
    }
  }
}
