"""Every short sound in Lifelong Loop: buttons, the bus, footsteps, rewards and voices. The airport's are in flight.py.

Anything with a pitch uses notes from D major pentatonic (D E F# A B), which fits every piece of music in
the game. All of these are mono, so the game can place them in the world.
"""
import numpy as np
from scipy import signal

import instruments as I
import voices
from dsp import SR, curve, db, drift, fades, filt, limit, loudest, make_ir, moving_delay, noise, put, rng_for, secs, times, true_peak_db, write
from instruments import TAU, hz, modal, puff, wave

D4, E4, F4, G4, A4, B4, D5, E5, F5, A5, B5, D6, E6, F6, A6, B6, D7 = 62, 64, 66, 67, 69, 71, 74, 76, 78, 81, 83, 86, 88, 90, 93, 95, 98  # F is F sharp


# ---------------------------------------------------------------- helpers

def mix(seconds, *layers):
    """Lay sounds on a mono timeline. layers: (start s, sound, gain). Anything that runs off the end is faded, not cut."""
    out = np.zeros(secs(seconds))
    for at, x, g in layers:
        x = np.asarray(x) * g
        left = len(out) - int(round(at * SR))
        if len(x) > left:
            x = fades(x[:max(left, 1)].copy(), 0, min(0.4, left / SR * 0.6))
        put(out, at * SR, x, False)
    return out


def snip(x, seconds, fade=0.12):
    """The first part of a longer sound, let down gently."""
    return fades(np.array(x[:secs(seconds)], float), 0, fade)


def room(x, wet=-16.0, rt=0.35, seed="small", hi=6500.0, extra=None):
    """A little air round a dry sound."""
    ir = make_ir((rt, rt, rt * 0.75, rt * 0.4), predelay=0.004, build=0.003, width=0.0, hi=hi, early=0.8, seed=seed)[:, 0]
    x = np.concatenate([x, np.zeros(secs(extra if extra is not None else rt * 0.9))])
    return x + signal.oaconvolve(x, ir)[:len(x)] * db(wet)


def glide(points, n):
    """A curve through (seconds, value) points, smooth at the corners."""
    t, v = zip(*points)
    y = np.interp(times(n), t, v)
    k = min(n // 8, secs(0.012)) | 1
    return np.convolve(np.pad(y, k // 2, mode="edge"), np.hanning(k + 2)[1:-1] / np.hanning(k + 2).sum(), "valid")[:n]


def bands_of_air(n, rng, moves):
    """Noise whose colour moves: moves is a list of (centre Hz, octaves wide, [(s, level) ...])."""
    out = np.zeros(n)
    for fc, wide, pts in moves:
        x = noise(n, lambda f, fc=fc, wide=wide: np.exp(-0.5 * (np.log2(np.maximum(f, 1) / fc) / wide) ** 2), rng)
        out += x * glide(pts, n)
    return out


def loop_tones(n, parts, rng):
    """Steady tones that fit a loop exactly. parts: (Hz, level)."""
    t = np.arange(n) / n
    out = np.zeros(n)
    for f, a in parts:
        out += a * np.sin(TAU * (max(1, round(f * n / SR)) * t + rng.random()))
    return out


# ---------------------------------------------------------------- buttons

def ui_hover(r):
    return modal(hz(D6), [(1, 1, 0.05), (2.0, 0.2, 0.03), (0.5, 0.25, 0.045)], secs(0.075), 0.003) + 0.05 * puff(secs(0.075), 1500, 5000, 0.008, r)


def ui_click(r):
    n = secs(0.16)
    return modal(hz(D5), [(1, 1, 0.13), (1.5, 0.45, 0.10), (3.9, 0.12, 0.03)], n, 0.0012) + 0.22 * puff(n, 600, 3200, 0.012, r)


def ui_back(r):
    a = modal(1, [(hz(A5), 1, 0.10), (2 * hz(A5), 0.12, 0.05)], secs(0.14), 0.0015)
    b = modal(1, [(hz(E5), 1, 0.14), (2 * hz(E5), 0.12, 0.06)], secs(0.18), 0.0015)
    return mix(0.25, (0, a, 0.8), (0.055, b, 1.0), (0, puff(secs(0.05), 600, 2600, 0.012, r), 0.12))


def ui_open(r):
    n = secs(0.46)
    air = bands_of_air(n, r, [(700, 0.5, [(0, 0), (0.06, 1), (0.2, 0)]), (1400, 0.5, [(0.03, 0), (0.12, 1), (0.28, 0)]), (2800, 0.5, [(0.08, 0), (0.18, 0.7), (0.36, 0)])])
    return room(mix(0.46, *[(i * 0.048, snip(I.kalimba(m, 0.2, 0.55 + 0.1 * i, r), 0.40, 0.25), 0.7) for i, m in enumerate((D5, A5, D6))], (0, air, 0.035)), -20, 0.3)


def ui_close(r):
    n = secs(0.42)
    air = bands_of_air(n, r, [(2600, 0.5, [(0, 0), (0.05, 0.7), (0.16, 0)]), (1300, 0.5, [(0.03, 0), (0.11, 1), (0.24, 0)]), (650, 0.5, [(0.08, 0), (0.18, 1), (0.34, 0)])])
    return room(mix(0.42, *[(i * 0.046, snip(I.kalimba(m, 0.2, 0.7 - 0.12 * i, r), 0.34, 0.2), 0.7) for i, m in enumerate((D6, A5, D5))], (0, air, 0.035)), -20, 0.25)


def ui_tab(r):
    n = secs(0.12)
    return modal(1, [(hz(E5), 1, 0.08), (hz(B5), 0.5, 0.06)], n, 0.0015) + 0.14 * puff(n, 800, 3000, 0.01, r)


def ui_type(r, k):
    n = secs(0.07)
    f = (310, 345, 285)[k]
    return modal(1, [(f, 0.7, 0.028), (f * 2.7, 0.35, 0.018), (f * 5.1, 0.12, 0.010)], n, 0.0008) + 0.35 * puff(n, 1200, 4200, 0.011 + 0.002 * k, r, 0.001)


def ui_error(r):
    """Two soft bumps and a small 'mm-mm': not that one."""
    a, b = snip(I.marimba(59, 0.2, 0.55, r), 0.24, 0.10), snip(I.marimba(57, 0.3, 0.5, r), 0.34, 0.16)
    hum = [voices.say("teen", "m", "m", t, 0.13, r, f0=f, effort=0.2) for t, f in (((0.5, 0.5, 0), hz(47) * 1.0), ((0, 0, -1), hz(45)))]
    return filt(mix(0.52, (0, a, 1), (0.15, b, 1), (0.005, hum[0], 0.10), (0.155, hum[1], 0.10)), [("lp", 2600)])


def ui_toggle(r):
    a = modal(hz(D5), [(1, 0.8, 0.05), (2.7, 0.2, 0.02)], secs(0.07), 0.001) + 0.3 * puff(secs(0.07), 1000, 4000, 0.008, r)
    b = modal(hz(A5), [(1, 1, 0.09), (2.0, 0.15, 0.05)], secs(0.13), 0.001) + 0.18 * puff(secs(0.13), 1000, 4000, 0.008, r)
    return mix(0.19, (0, a, 0.8), (0.045, b, 1))


# ---------------------------------------------------------------- the bus

def bell_bus(r):
    """Ding. A brass dome, a plunger, and the inside of a bus around it.

    The main note is D. Its partials are tuned so that one strike already holds a D major chord, and each
    is really a pair a hair apart, which gives the slow glow after the strike.
    """
    n = secs(4.2)
    ding = I.bus_bell(hz(D6), 4.2, 1.0, r, tick=0.0)
    strike = 0.13 * puff(n, 2500, 6000, 0.006, r) + 0.16 * puff(n, 350, 1300, 0.012, r) + modal(1, [(233, 0.10, 0.06), (541, 0.06, 0.04)], n)
    plunger = 0.05 * puff(secs(0.05), 700, 2800, 0.009, r)
    x = mix(4.2, (0, plunger, 1), (0.016, ding + strike, 1))
    return room(filt(x, [("high", 5200, -2.0)]), -17, 0.55, "bus", extra=0.0)


def door_open(r):
    """Hiss, a soft slide, and a rubbery stop."""
    n = secs(1.55)
    air = bands_of_air(n, r, [(2600, 0.7, [(0, 0), (0.012, 1), (0.10, 0.55), (0.34, 0.06), (1.05, 0.03), (1.12, 0.22), (1.40, 0)]),
                              (5200, 0.5, [(0, 0), (0.008, 0.7), (0.08, 0.30), (0.26, 0.0)]), (900, 0.7, [(0.02, 0), (0.12, 0.30), (0.5, 0.10), (1.0, 0.10), (1.15, 0)])])
    slide = noise(n, curve([(60, -8), (140, 0), (320, -6), (900, -22), (4000, -44)]), r) * glide([(0.10, 0), (0.28, 1), (0.85, 0.8), (1.06, 0)], n)
    motor = sum(a * wave(np.cumsum(glide([(0, 82 * k), (0.4, 104 * k), (1.0, 88 * k)], n)) / SR) for k, a in ((1, 1), (2, 0.5), (3, 0.25), (4, 0.12))) * glide([(0.12, 0), (0.3, 1), (0.9, 0.8), (1.05, 0)], n)
    stop = modal(1, [(92, 1, 0.14), (171, 0.6, 0.10), (330, 0.25, 0.05)], secs(0.3), 0.003) + 0.25 * puff(secs(0.3), 200, 1500, 0.04, r)
    return mix(1.6, (0, air, 0.36), (0, slide, 0.085), (0, motor, 0.06), (0.02, modal(1, [(210, 1, 0.04), (640, 0.4, 0.025)], secs(0.1)), 0.18), (1.04, stop, 0.80), (1.095, stop, 0.42))


def door_close(r):
    """A short breath, the slide, two rubber edges meeting, and the lock."""
    n = secs(1.7)
    air = bands_of_air(n, r, [(2300, 0.7, [(0, 0), (0.015, 0.7), (0.12, 0.25), (0.3, 0.04), (1.02, 0.03), (1.07, 0.9), (1.20, 0.35), (1.5, 0)]),
                              (4800, 0.5, [(0, 0), (0.01, 0.4), (0.09, 0.0), (1.05, 0), (1.07, 0.55), (1.18, 0.12), (1.32, 0)]), (850, 0.7, [(0.05, 0), (0.2, 0.2), (0.9, 0.14), (1.0, 0)])])
    slide = noise(n, curve([(60, -8), (140, 0), (320, -6), (900, -22), (4000, -44)]), r) * glide([(0.08, 0), (0.25, 0.9), (0.82, 1), (0.95, 0)], n)
    motor = sum(a * wave(np.cumsum(glide([(0, 90 * k), (0.4, 106 * k), (0.95, 80 * k)], n)) / SR) for k, a in ((1, 1), (2, 0.5), (3, 0.25), (4, 0.12))) * glide([(0.1, 0), (0.28, 1), (0.8, 0.8), (0.96, 0)], n)
    meet = modal(1, [(74, 1, 0.17), (128, 0.8, 0.13), (243, 0.35, 0.07), (410, 0.18, 0.04)], secs(0.35), 0.003) + 0.35 * puff(secs(0.35), 250, 1700, 0.035, r)
    lock = modal(1, [(430, 0.6, 0.03), (1130, 0.4, 0.02), (2050, 0.15, 0.012)], secs(0.08)) + 0.3 * puff(secs(0.08), 900, 3600, 0.01, r)
    return mix(1.7, (0, air, 0.30), (0, slide, 0.08), (0, motor, 0.055), (0.95, meet, 0.62), (0.985, meet, 0.30), (1.13, lock, 0.20))


def horn(r):
    """Beep-beep! A major third, the friendliest interval a horn can have."""
    def toot(seconds):
        n = secs(seconds)
        t = times(n)
        y = 0
        for f, a in ((hz(D4), 1.0), (hz(F4), 0.85)):
            ph = np.cumsum(f * (1 - 0.025 * np.exp(-t / 0.012))) / SR
            tab = I.table(np.arange(1, 24) ** -0.85 * I.lowpass(1500, 1.2)(np.arange(1, 24) * f))
            y = y + a * I.read(tab, ph)
        return fades(y * (0.9 + 0.1 * np.exp(-t / 0.05)), 0.010, 0.045)
    return room(filt(mix(0.62, (0, toot(0.13), 1), (0.205, toot(0.27), 1)), [("hp", 180), ("peak", 700, 2, 1)]), -15, 0.6, "street")


def engine(n, r, rev, parts, bed, whine=()):
    """A steady engine for pitch-shifting: every tone fits the loop a whole number of times."""
    f0 = round(rev * n / SR) * SR / n
    y = loop_tones(n, [(f0 * k, a) for k, a in parts], r)
    y = y / np.sqrt(np.mean(y ** 2))
    beat = 1 + 0.30 * np.sin(TAU * (round(f0 * 3 * n / SR) * np.arange(n) / n))
    air = noise(n, curve(bed), r, loop=True)
    y = y * (1 + 0.05 * drift(n, 1.2, r, loop=True)) + 0.30 * air * beat * (1 + 0.06 * drift(n, 1.5, r, loop=True))
    if whine:
        w = np.zeros(n)
        for f, a in whine:
            k = round(f * n / SR)
            w += a * np.sin(TAU * (k * np.arange(n) / n + r.random()) + 0.5 * drift(n, 2.0, r, loop=True))
        y = y + w
    return y


def engine_idle_loop(r):
    parts = [(1.5, 0.35), (3, 1.0), (4.5, 0.42), (6, 0.62), (7.5, 0.22), (9, 0.34), (10.5, 0.14), (12, 0.22), (15, 0.13), (18, 0.10), (21, 0.06), (24, 0.05), (30, 0.03)]
    return engine(6 * SR, r, 12.0, parts, [(40, -12), (90, 0), (220, -5), (600, -13), (1500, -20), (4000, -32), (12000, -55)], [(312, 0.07), (624, 0.03)])


def engine_run_loop(r):
    parts = [(1.5, 0.25), (3, 1.0), (4.5, 0.35), (6, 0.70), (7.5, 0.20), (9, 0.40), (12, 0.26), (15, 0.15), (18, 0.10), (21, 0.06), (24, 0.04)]
    return engine(6 * SR, r, 21.5, parts, [(40, -10), (90, -1), (250, 0), (700, -6), (1500, -14), (4000, -28), (12000, -52)], [(430, 0.24), (645, 0.08), (860, 0.07), (1290, 0.018)])


def brake_air(r):
    n = secs(0.95)
    x = bands_of_air(n, r, [(6000, 0.5, [(0, 0), (0.006, 1), (0.10, 0.5), (0.35, 0.12), (0.6, 0)]), (3200, 0.6, [(0, 0), (0.008, 0.9), (0.2, 0.6), (0.62, 0.18), (0.8, 0)]),
                            (1600, 0.6, [(0, 0), (0.012, 0.4), (0.3, 0.35), (0.7, 0.12), (0.88, 0)])])
    tail = puff(secs(0.1), 1200, 5000, 0.035, r)
    return mix(0.95, (0, x, 0.35), (0.78, tail, 0.22), (0, modal(1, [(180, 0.5, 0.05), (420, 0.3, 0.03)], secs(0.1)), 0.3))


def indicator_loop(r):
    """Tick, tock: a relay behind the dashboard. 83 beats a minute."""
    n = 69120
    out = np.zeros(n)
    for k in range(4):
        f = (1.0, 0.80)[k % 2] * (1 + 0.004 * r.normal())
        c = modal(f, [(1040, 0.6, 0.026), (1980, 0.35, 0.016), (3150, 0.10, 0.009), (320, 0.45, 0.030)], secs(0.09), 0.0007) + 0.22 * puff(secs(0.09), 900, 3800, 0.008, r)
        put(out, k * n / 4 + 480, c * (1.0, 0.85)[k % 2], True)
    return out


def tap_card(r):
    def tone(m, seconds):
        n = secs(seconds)
        t = times(n)
        return fades(np.sin(TAU * hz(m) * t) + 0.10 * np.sin(TAU * 3 * hz(m) * t) + 0.12 * np.sin(TAU * 2 * hz(m) * t), 0.005, 0.030)
    return mix(0.24, (0, tone(B5, 0.075), 0.9), (0.088, tone(E6, 0.125), 1.0))


# ---------------------------------------------------------------- the bike

def bell_dome(r, level, life=1.0):
    """One tap on a small brass dome. A, a fifth above the bus bell, so the two ring well together."""
    n, f = secs(1.5 * min(life, 1) + 0.05), hz(A6)
    y = modal(f, [(0.5, 0.05, 0.10 * life), (1, 0.80, 0.95 * life), (1.0027, 0.45, 1.15 * life), (2.31, 0.30, 0.50 * life), (2.318, 0.16, 0.44 * life), (4.02, 0.09, 0.20 * life)], n, 0.0009)
    return (y + 0.16 * puff(n, 1500, 5200, 0.005, r)) * level


def bike_bell(r):
    """Tring-tring! The thumb goes down, a little wheel spins a hammer round inside the dome, and the lever springs back."""
    out = np.zeros(secs(2.1))
    for start, hits, gap in ((0.012, 9, 0.030), (0.40, 11, 0.027)):
        for i in range(hits):
            put(out, (start + i * gap * (1 + 0.035 * i) + 0.0012 * r.normal()) * SR, bell_dome(r, (1.0, 0.7)[i % 2] * (1 - 0.045 * i) * r.uniform(0.9, 1.05), 1.0 if i == hits - 1 else 0.42), False)
    lever = modal(1, [(720, 0.5, 0.018), (1580, 0.3, 0.012)], secs(0.06)) + 0.4 * puff(secs(0.06), 900, 3600, 0.008, r)
    return room(filt(mix(2.1, (0, fades(out, 0, 0.5), 1), (0.0, lever, 0.20), (0.385, lever, 0.14)), [("high", 5600, -3.0)]), -19, 0.45, "outdoors", extra=0.1)


def bike_bell_stuck(r):
    """The same bell when it won't: a rusty creak from the lever, a click, and a dome with a thumb on it."""
    n = secs(0.20)
    t = times(n)
    creak = np.sin(TAU * np.cumsum(glide([(0, 610), (0.09, 830), (0.19, 760)], n)) / SR) * np.clip(np.sin(TAU * np.cumsum(glide([(0, 38), (0.19, 66)], n)) / SR), 0, 1) ** 2 * glide([(0.01, 0), (0.05, 1), (0.15, 0.7), (0.19, 0)], n)
    creak = filt(creak + 0.12 * noise(n, curve([(400, -20), (1500, 0), (4000, -10)]), r) * glide([(0.01, 0), (0.05, 1), (0.18, 0)], n), [("hp", 380), ("lp", 3600)])
    tock = modal(1, [(310, 0.7, 0.035), (890, 0.4, 0.022), (1760, 0.5, 0.060), (4060, 0.10, 0.018)], secs(0.16), 0.0010) + 0.30 * puff(secs(0.16), 700, 3200, 0.010, r)
    return room(mix(0.62, (0, creak, 0.34), (0.185, tock, 1.0), (0.325, tock, 0.38)), -20, 0.3, "outdoors", extra=0.05)


def bike_roll_loop(r):
    """Tyres on a path, and a well-oiled chain. Made to be pitched with speed, from 0.7 to 1.3."""
    n = 7 * SR
    tyre = noise(n, curve([(60, -20), (140, -7), (320, 0), (700, -3), (1500, -11), (3200, -21), (7000, -38), (14000, -56)]), r, loop=True) * (1 + 0.12 * drift(n, 2.2, r, loop=True))
    grit = noise(n, curve([(900, -26), (2200, -6), (3600, 0), (6000, -7), (11000, -24)]), r, loop=True) * np.clip(0.55 + 0.5 * drift(n, 11.0, r, loop=True), 0.05, 2.4)
    turn = 1 + 0.10 * np.sin(TAU * (21 * np.arange(n) / n)) + 0.05 * np.sin(TAU * (42 * np.arange(n) / n + 0.3))  # three turns of the wheel a second
    chain = noise(n, curve([(700, -24), (1500, -4), (2100, 0), (2900, -6), (5000, -26)]), r, loop=True) * np.clip(np.sin(TAU * (7 * 26 * np.arange(n) / n)), 0, 1) ** 3
    return tyre * turn + 0.10 * grit + 0.055 * chain


def bike_tick_loop(r):
    """Freewheeling: two little pawls clicking over a ring of teeth. Pitched with speed, from 0.25 to 1.7."""
    n = 2 * SR
    out = np.zeros(n)
    for k in range(84):
        f = (1.0, 0.93)[k % 2] * (1 + 0.012 * r.normal())
        c = modal(f, [(1420, 0.55, 0.012), (2650, 0.46, 0.009), (4300, 0.12, 0.006), (620, 0.28, 0.016)], secs(0.03), 0.0018) + 0.18 * puff(secs(0.03), 1500, 4600, 0.006, r, 0.0018)
        put(out, (k + 0.35 * (k % 2) * 0.12 + 0.012 * r.normal()) * n / 84 + 200, c * (1.0, 0.72)[k % 2] * (1 + 0.14 * np.sin(TAU * k / 14)) * r.uniform(0.86, 1.08), True)
    return out


def bike_brake(r):
    """Rubber on a rim: a breath of friction and the ghost of a squeak, and it's stopped."""
    n = secs(0.62)
    rub = noise(n, curve([(200, -16), (600, -2), (1300, 0), (2600, -8), (6000, -26)]), r) * glide([(0, 0), (0.05, 0.9), (0.30, 1), (0.50, 0.35), (0.60, 0)], n) * (1 + 0.25 * drift(n, 26, r))
    f = glide([(0, 1080), (0.14, 1190), (0.40, 1120), (0.60, 960)], n)
    ph = np.cumsum(f) / SR
    squeak = (np.sin(TAU * ph + 0.5 * drift(n, 40, r)) + 0.35 * np.sin(TAU * 2 * ph) + 0.12 * np.sin(TAU * 3 * ph)) * glide([(0.05, 0), (0.16, 0.6), (0.34, 1), (0.48, 0.3), (0.57, 0)], n) * (1 + 0.30 * drift(n, 60, r))
    return mix(0.62, (0, rub, 0.30), (0, squeak, 0.13))


def bike_stand(r):
    """The kickstand: a push, the spring, and a foot of metal meeting the path."""
    ping = modal(1, [(980, 0.5, 0.10), (1690, 0.4, 0.075), (2930, 0.2, 0.045), (4380, 0.08, 0.03)], secs(0.2), 0.0008) + 0.30 * puff(secs(0.2), 1200, 4600, 0.010, r)
    t = times(secs(0.17))
    spring = np.sin(TAU * np.cumsum(420 + 260 * t / 0.17) / SR) * np.exp(-t / 0.05) * (1 + 0.7 * np.sin(TAU * 64 * t))
    foot = modal(1, [(168, 1, 0.075), (322, 0.6, 0.055), (760, 0.35, 0.05), (1540, 0.16, 0.035)], secs(0.24), 0.0015) + 0.40 * puff(secs(0.24), 350, 2400, 0.026, r)
    return room(mix(0.60, (0.0, puff(secs(0.05), 400, 2200, 0.016, r), 0.25), (0.035, ping, 0.42), (0.05, spring, 0.13), (0.205, foot, 1.0), (0.262, foot, 0.32)), -21, 0.3, "outdoors", extra=0.05)


# ---------------------------------------------------------------- moving about

def step(r, k):
    """A soft shoe on pavement: heel, roll, toe, and a few grains of grit."""
    n = secs(0.26)
    f = r.uniform(96, 132)
    t = times(n)
    heel = np.sin(TAU * np.cumsum(f + 55 * np.exp(-t / 0.012)) / SR) * np.exp(-6.908 * t / 0.075)
    pat = puff(n, 220, r.uniform(1100, 1700), 0.040, r, 0.0015)
    grit = np.zeros(n)
    for _ in range(int(r.integers(7, 14))):
        at = secs(abs(r.normal(0.035, 0.03)))
        g = puff(secs(0.012), 1600, 4600, 0.006, r, 0.001) * r.uniform(0.2, 1)
        grit[at:at + len(g)] += g[:n - at]
    toe_at = r.uniform(0.060, 0.085)
    toe = puff(secs(0.1), 260, 1500, 0.032, r, 0.0015)
    return mix(0.26, (0, fades(heel, 0.002, 0.02), 0.42), (0, pat, 0.72), (toe_at, toe, r.uniform(0.30, 0.46)), (0, grit, 0.16))


def whoosh_soft(r):
    n = secs(0.62)
    path = [(320, 0.04, 0.16), (520, 0.10, 0.22), (900, 0.16, 0.28), (1500, 0.22, 0.33), (1000, 0.32, 0.42), (560, 0.40, 0.54)]
    return bands_of_air(n, r, [(f, 0.42, [(max(0, a - 0.10), 0), (a + 0.04, 1), (b, 0.55), (min(0.61, b + 0.12), 0)]) for f, a, b in path])


def splash_small(r):
    """Plop: a bubble closing, a skirt of spray, and the drops coming back down."""
    n = secs(0.95)

    def bubble(f0, f1, life):
        m = secs(life * 1.6)
        t = times(m)
        return fades(np.sin(TAU * np.cumsum(f0 + (f1 - f0) * (1 - np.exp(-t / (life * 0.4)))) / SR) * np.exp(-6.908 * t / life), 0.002, 0.01)
    spray = noise(n, curve([(400, -18), (1200, -4), (2600, 0), (6000, -7), (12000, -24)]), r) * glide([(0.03, 0), (0.055, 1), (0.13, 0.35), (0.35, 0.06), (0.6, 0)], n)
    drops = [(0.20 + 0.5 * r.random() ** 0.8, bubble(r.uniform(900, 1900), r.uniform(1500, 2900), r.uniform(0.02, 0.05)), r.uniform(0.05, 0.18)) for _ in range(9)]
    return mix(0.95, (0.0, bubble(240, 330, 0.09), 0.5), (0.035, bubble(420, 980, 0.13), 1.0), (0.09, bubble(620, 1300, 0.08), 0.4), (0, spray, 0.16), *drops)


def page_turn(r):
    n = secs(0.62)
    x = noise(n, curve([(300, -20), (900, -6), (2200, 0), (5000, -4), (9000, -12), (16000, -28)]), r) * glide([(0.0, 0), (0.05, 0.4), (0.18, 0.9), (0.30, 0.5), (0.40, 0.15), (0.45, 0)], n)
    flutter = np.clip(1 + 0.42 * drift(n, 34, r) + 0.22 * drift(n, 11, r), 0.15, 2.2)
    crackle = np.zeros(n)
    for _ in range(46):
        at = secs(float(np.clip(r.beta(2, 2) * 0.44, 0, 0.5)))
        g = puff(secs(0.010), 1300, 6000, 0.004, r) * r.uniform(0.1, 1)
        crackle[at:at + len(g)] += g[:n - at]
    flap = puff(secs(0.12), 180, 1500, 0.05, r)
    return mix(0.62, (0, x * flutter, 0.16), (0, crackle, 0.16), (0.42, flap, 0.30))


def camera(r):
    n = secs(0.36)

    def click(low, g):
        return modal(1, [(low, 0.8, 0.035), (low * 2.9, 0.4, 0.022), (low * 6.1, 0.18, 0.012)], secs(0.09), 0.0008) * g + 0.5 * puff(secs(0.09), 1400, 5200, 0.011, r) * g
    t = times(n)
    whirr = np.sin(TAU * np.cumsum(glide([(0.10, 620), (0.22, 900)], n)) / SR) * glide([(0.09, 0), (0.12, 1), (0.21, 0.8), (0.24, 0)], n) * (1 + 0.6 * np.sin(TAU * 71 * t))
    return mix(0.36, (0.004, click(265, 1.0), 1), (0.078, click(205, 0.9), 1), (0, whirr, 0.035), (0.235, click(330, 0.35), 1))


def train_pass(r):
    """A train going by on the viaduct. The pitch really falls as it passes: the sound travels a changing distance."""
    seconds = 7.5
    n = secs(seconds)
    t = times(n)
    v, near, mid = 19.0, 14.0, 3.5
    dist = np.sqrt((v * (t - mid)) ** 2 + near ** 2)
    rumble = noise(n, curve([(30, -10), (60, 0), (150, -2), (400, -12), (1200, -30), (6000, -60)]), r)
    roar = noise(n, curve([(150, -16), (400, -3), (900, 0), (1800, -6), (3500, -18), (8000, -40)]), r) * (1 + 0.16 * drift(n, 9, r))
    motor = sum(a * np.sin(TAU * f * t + r.random() * 6 + 0.4 * drift(n, 3, r)) for f, a in ((412, 1.0), (824, 0.35), (618, 0.30), (1236, 0.10)))
    clacks = np.zeros(n)
    for car in range(7):
        for axle in (0.0, 0.13, 0.62, 0.75):
            at = 0.55 + car * 1.02 + axle
            c = modal(1, [(118, 1, 0.09), (236, 0.6, 0.06), (570, 0.35, 0.035), (1210, 0.12, 0.02)], secs(0.14), 0.002) + 0.3 * puff(secs(0.14), 300, 2200, 0.025, r)
            if secs(at) < n:
                put(clacks, at * SR, c, False)
    src = (0.8 * rumble + 0.7 * roar + 0.24 * motor + 1.6 * clacks).astype(np.float32)
    y = moving_delay(src, (dist - near + 1) / 343 * SR, False)
    level = (near / dist) ** 1.25 * glide([(0, 0.0), (0.7, 0.5), (1.6, 1), (5.6, 1), (6.6, 0.45), (7.45, 0)], n)
    dull = filt(y, [("lp", 900)])
    k = np.clip((near / dist) ** 1.1, 0, 1)
    return (dull * (1 - k) + y * k) * level


def train_doors(r):
    """Two soft notes, then a pair of doors sliding on electric motors and coming to rest."""
    def note(m, seconds):
        n = secs(seconds)
        return fades(modal(hz(m), [(1, 1, 1.25 * seconds), (2.0, 0.16, 0.6 * seconds), (3.9, 0.05, 0.2 * seconds)], n, 0.008), 0.002, 0.12)
    n = secs(1.75)
    t = times(n)
    lift = glide([(0, 128), (0.22, 214), (1.05, 222), (1.40, 118)], n)
    motor = sum(a * wave(k * np.cumsum(lift) / SR + r.random()) for k, a in ((1, 1), (2, 0.55), (3, 0.30), (5, 0.12), (7, 0.05))) * (1 + 0.10 * np.sin(TAU * 23 * t))
    move = glide([(0.02, 0), (0.20, 1), (1.10, 0.85), (1.42, 0)], n)
    slide = noise(n, curve([(60, -10), (150, 0), (420, -5), (1100, -16), (3500, -30), (9000, -50)]), r) * move
    air = bands_of_air(n, r, [(2400, 0.7, [(0, 0), (0.02, 0.6), (0.16, 0.12), (1.36, 0.05), (1.42, 0.5), (1.62, 0)])])
    rest = modal(1, [(86, 1, 0.13), (158, 0.6, 0.09), (312, 0.2, 0.05)], secs(0.3), 0.004) + 0.2 * puff(secs(0.3), 200, 1400, 0.04, r)
    chime = mix(1.3, (0, note(A5, 0.9), 0.8), (0.17, note(D6, 1.1), 1.0))
    return room(mix(2.3, (0, chime, 0.40), (0.34, slide, 0.060), (0.34, motor * move, 0.085), (0.34, air, 0.085), (1.74, rest, 0.60), (1.785, rest, 0.30)), -15, 0.5, "platform", extra=0.1)


def train_run_loop(r):
    """Inside a train as it rolls: wheels on rails, the motors under the floor, and now and then a joint.

    Made to be pitched with speed, from 0.55 to 1.3, so the joints come closer together as the train goes faster.
    """
    n = 8 * SR
    roll = noise(n, curve([(35, -12), (70, -2), (130, 0), (300, -5), (700, -13), (1600, -22), (4000, -36), (10000, -58)]), r, loop=True) * (1 + 0.10 * drift(n, 3.0, r, loop=True))
    hiss = noise(n, curve([(500, -30), (1300, -6), (2400, 0), (4200, -8), (8000, -24), (14000, -44)]), r, loop=True) * (1 + 0.12 * drift(n, 0.8, r, loop=True))
    whine = np.zeros(n)
    for f, a in ((236, 1.0), (472, 0.55), (708, 0.30), (944, 0.10), (354, 0.20)):
        whine += a * np.sin(TAU * (round(f * n / SR) * np.arange(n) / n + r.random()) + 0.25 * drift(n, 1.2, r, loop=True))
    joints = np.zeros(n)
    for k in range(3):
        for axle, g in ((0.0, 1.0), (0.135, 0.8), (0.78, 0.7), (0.915, 0.55)):
            c = modal(1, [(62, 1, 0.34), (98, 0.8, 0.26), (196, 0.6, 0.17), (430, 0.26, 0.08)], secs(0.42), 0.005) + 0.30 * puff(secs(0.42), 250, 1500, 0.05, r)
            put(joints, (0.6 + k * 8 / 3 + axle + 0.004 * r.normal()) * SR, c * g, True)
    return 0.46 * roll + 0.045 * hiss + 0.24 * whine + 1.05 * joints


def train_tunnel_loop(r):
    """What a tunnel adds: the air has nowhere to go, so it roars, close and dark."""
    n = 9 * SR
    x = noise(n, curve([(30, -9), (65, -1), (120, 0), (210, -2), (420, -8), (900, -14), (1900, -24), (4500, -42), (10000, -64)]), r, loop=True)
    rings = noise(n, curve([(160, -20), (330, -3), (520, 0), (800, -6), (1500, -22), (4000, -48)]), r, loop=True)
    beat = 1 + 0.16 * np.sin(TAU * (round(6.5 * n / SR) * np.arange(n) / n))  # the joints between the rings of the tunnel, going by
    return (x * (1 + 0.22 * drift(n, 0.7, r, loop=True)) + 0.40 * rings * beat * (1 + 0.25 * drift(n, 1.6, r, loop=True)))


def thunder_far(r):
    n = secs(7.0)
    out = np.zeros(n)
    for at, a, life in ((0.15, 1.0, 1.0), (0.75, 0.8, 1.5), (1.7, 0.95, 1.8), (2.9, 0.5, 2.2), (3.9, 0.32, 2.4)):
        x = noise(n, curve([(22, -8), (45, 0), (90, -3), (200, -14), (600, -32), (2000, -60)]), r)
        out += a * x * glide([(at, 0), (at + 0.16, 1), (at + life * 0.4, 0.5), (min(6.95, at + life), 0.12), (min(6.98, at + life * 1.8), 0)], n)
    crack = noise(n, curve([(90, -10), (220, 0), (600, -10), (1800, -34), (6000, -60)]), r) * glide([(0.1, 0), (0.2, 0.7), (0.5, 0.2), (1.8, 0.4), (2.4, 0.08), (4, 0)], n)
    return fades((out + 0.35 * crack) * (1 + 0.25 * drift(n, 5, r)), 0.02, 1.2)


# ---------------------------------------------------------------- Kaki, cards and the loop

def notice_ping(r):
    """Kaki spots something: a small 'oh?' and a glint."""
    chirp = snip(voices.kaki(4), 0.2, 0.06)
    glint = snip(I.glock(F6, 0.5, 0.55, r), 0.95, 0.5) + 0.4 * snip(I.glock(A6, 0.5, 0.4, r), 0.95, 0.5)
    x = mix(1.15, (0, chirp / np.abs(chirp).max(), 0.55), (0.155, glint, 0.55))
    return room(x + 0.30 * np.roll(np.concatenate([x[:-secs(0.14)], np.zeros(secs(0.14))]), secs(0.14)), -18, 0.7, "glint", extra=0.1)


def card_pick(r):
    flick = mix(0.12, *[(0.006 * i + 0.002 * r.random(), puff(secs(0.04), 900, 4600, 0.009 + 0.002 * i, r, 0.0012), 0.5 + 0.2 * i) for i in range(4)])
    return mix(0.34, (0, flick, 0.42), (0.022, snip(I.kalimba(A5, 0.12, 0.5, r), 0.3, 0.2), 0.42))


def card_place(r):
    pat = modal(1, [(148, 1, 0.07), (262, 0.6, 0.05), (505, 0.25, 0.03)], secs(0.14), 0.002) + 0.5 * puff(secs(0.14), 500, 2800, 0.028, r)
    return mix(0.40, (0, pat, 0.75), (0.004, snip(I.kalimba(D5, 0.12, 0.45, r), 0.36, 0.24), 0.32))


def loop_tick(r):
    n = secs(0.09)
    return modal(1, [(hz(A5), 0.8, 0.045), (hz(A5) * 1.51, 0.3, 0.03), (hz(A5) * 2.6, 0.15, 0.018)], n, 0.0009) + 0.10 * puff(n, 1000, 4000, 0.006, r)


def loop_adjust(r):
    """Turning the dial: four clicks that climb the first notes of the theme."""
    lay = []
    for i, m in enumerate((D5, E5, F5, A5)):
        c = modal(hz(m), [(1, 1, 0.09 + 0.05 * (i == 3)), (2.0, 0.12, 0.05), (4.1, 0.08, 0.02)], secs(0.2), 0.0015) + 0.20 * puff(secs(0.2), 900, 3400, 0.009, r, 0.0012)
        lay.append((0.0 + i * 0.062, c, 0.6 + 0.13 * i))
    return mix(0.42, *lay)


def star(r, k):
    """The three stars are the first three notes of the theme: do, re, and then a mi that opens into the whole chord."""
    m = (D6, E6, F6)[k]
    lay = [(0, I.glock(m, 1, 0.7, r), 0.8), (0.004, I.music_box(m, 1, 0.6, r), 0.4), (0.0, I.kalimba(m - 12, 1, 0.6, r), 0.45), (0, puff(secs(0.05), 2500, 7000, 0.012, r), 0.04)]
    if k == 1:
        lay += [(0.05, I.glock(B6, 1, 0.3, r), 0.35)]
    if k == 2:
        lay += [(0.0, I.gender(D5, 1, 0.6, r), 0.35), (0.01, I.kalimba(A5, 1, 0.5, r), 0.4)]
        lay += [(0.085 + 0.055 * i, I.glock(x, 1, 0.45 + 0.05 * i, r), 0.42) for i, x in enumerate((A6, D7))]
        lay += [(0.0, I.epiano(x, 1.3, 0.45, r), 0.16) for x in (D4, A4, D5, F5)]
    return room(mix((1.5, 1.6, 2.5)[k], *lay), -14, 0.9, "stars", extra=0.2)


def success(r):
    """The theme's first reach, quickly, and a chord to stand on."""
    lay = [(i * 0.092, I.kalimba(m, 0.4, 0.6 + 0.06 * i, r), 0.55) for i, m in enumerate((D5, E5, F5, A5))]
    lay += [(i * 0.092, I.glock(m + 12, 0.4, 0.5, r), 0.28) for i, m in enumerate((D5, E5, F5, A5))]
    lay += [(0.40, I.glock(D7, 1, 0.5, r), 0.30), (0.385, I.kalimba(D6, 1, 0.7, r), 0.55), (0.385, I.gender(D5, 1, 0.5, r), 0.28)]
    lay += [(0.385 + 0.008 * i, I.epiano(m, 0.9, 0.55, r), 0.20) for i, m in enumerate((D4, F4, A4, E5))]
    return room(mix(1.9, *lay), -15, 0.8, "stars", extra=0.2)


def gentle_fail(r):
    """Three steps down that stop on a question instead of an ending: have another go."""
    lay = [(0.0, I.marimba(F5 - 12, 0.4, 0.55, r), 0.6), (0.17, I.marimba(E5 - 12, 0.4, 0.5, r), 0.6), (0.40, I.marimba(B4 - 12, 0.8, 0.5, r), 0.7)]
    lay += [(0.0, I.epiano(F5 - 12, 0.16, 0.35, r), 0.22), (0.17, I.epiano(E5 - 12, 0.2, 0.33, r), 0.22)]
    lay += [(0.40 + 0.012 * i, I.epiano(m, 0.75, 0.32, r), 0.17) for i, m in enumerate((57, 59, 64))]
    return room(filt(mix(1.5, *lay), [("lp", 3800)]), -16, 0.6, "stars", extra=0.1)


# ---------------------------------------------------------------- people and places

def cheer_small(r):
    claps = [(float(r.uniform(0.25, 1.65)), I.clap(float(r.uniform(0.4, 0.9)), r), 0.9) for _ in range(17)]
    return room(mix(2.1, (0, voices.cheer(r), 0.16), *claps), -13, 0.7, "street", extra=0.2)


def school_bell(r):
    """An old brass ringer, heard from down the corridor: a little hammer going fourteen times a second."""
    n = secs(2.6)
    out = np.zeros(n)

    def hit(level, ring):
        parts = [(0.5, 0.18, 0.5 * ring), (1, 0.75, 0.42 * ring), (2.36, 0.34, 0.30 * ring), (3.93, 0.13, 0.18 * ring), (5.7, 0.05, 0.09)]
        y = sum(modal(hz(F6) * k, [(1, a, t)], secs(1.6 * min(ring, 1)), 0.0008 + 0.0006 * r.random()) for k, a, t in parts)
        return (y + 0.30 * puff(len(y), 700, 3200, 0.010, r)) * level

    for i in range(22):
        put(out, (0.01 + i * 0.071 + 0.0025 * r.normal()) * SR, hit((1.0, 0.72)[i % 2] * r.uniform(0.85, 1.05), 0.55), False)
    put(out, (0.01 + 22 * 0.071) * SR, hit(0.95, 1.9)[:n - secs(1.58)], False)
    return room(filt(fades(out, 0, 0.5), [("lp", 5000, 0, 0.6), ("peak", 3500, -3, 1.0)]), -13, 1.0, "corridor", extra=0.25)


# ---------------------------------------------------------------- making them all

LOUD = {  # loudest 400 ms, LUFS
    "ui_hover": -36, "ui_click": -28, "ui_back": -28, "ui_open": -26, "ui_close": -27, "ui_tab": -30, "ui_type": -36, "ui_error": -26, "ui_toggle": -29,
    "bell_bus": -17, "door": -22, "horn": -20, "engine": -23, "brake_air": -24, "indicator": -32, "tap_card": -25, "step": -31, "whoosh": -26, "notice_ping": -21,
    "card": -28, "loop_tick": -33, "loop_adjust": -26, "star_1": -21, "star_2": -20.5, "star_3": -18.5, "success": -19, "gentle_fail": -21, "page_turn": -28, "camera": -26,
    "train_pass": -20, "train_doors": -25, "train_run": -25, "train_tunnel": -25, "thunder_far": -22, "splash": -25, "cheer_small": -20, "school_bell": -21, "blip": -23,
    "bike_bell": -20, "bike_bell_stuck": -27, "bike_roll": -27, "bike_tick": -31, "bike_brake": -29, "bike_stand": -26,
    "jet_cabin": -25, "jet_engine": -23, "jet_pass": -25, "wheels_down": -23, "wheels_touch": -21, "runway_roll": -25, "thrust_reverse": -21,
    "cabin_chime": -24, "papi_good": -31, "gate_open": -25, "belt": -28, "case_down": -25}


def finish(name, x, loop=False):
    """Trim, level, keep the true peak under control, and save."""
    want = next(v for k, v in sorted(LOUD.items(), key=lambda kv: -len(kv[0])) if name.startswith(k))
    x = np.asarray(x, np.float64)
    if not loop:
        x = filt(x, [("hp", 35)])
        live = np.where(np.abs(x) > np.abs(x).max() * db(-62))[0]
        x = x[:min(len(x), live[-1] + secs(0.02))]
        fades(x, 0.0008, min(0.05, len(x) / SR * 0.2))
    x = (x - x.mean() * loop).astype(np.float32)
    gain = want - loudest(x)
    for _ in range(3):
        y, _ = limit(x * np.float32(db(gain)), loop, -2.0, look=0.002)
        gain += want - loudest(y)
    if not loop:
        fades(y, 0.0004, 0.004)
        w = np.hanning(len(y)).astype(np.float32)
        y -= w * (y.sum() / w.sum())  # no offset, and still silent at both ends
    write(name, y, loop)
    return f"{name}: {len(y) / SR:.2f} s, {loudest(y):.1f} LUFS, peak {true_peak_db(y, loop):.1f}"


def make(name):
    r = rng_for("effect", name)
    if name.startswith("blip_kaki"):
        return voices.kaki(int(name[-2:]))
    if name.startswith("blip_"):
        _, who, i = name.split("_")
        return voices.blip(who, int(i))
    for stem, fn in (("ui_type_", ui_type), ("step_", step), ("star_", star)):
        if name.startswith(stem):
            return fn(r, int(name[-1]) - 1)
    if name in globals():
        return globals()[name](r)
    import flight  # it borrows the helpers above, so it can only be fetched once they exist
    return getattr(flight, name)(r)


def render(names):
    said = [finish(n, make(n), n.endswith("_loop")) for n in names]
    print("\n".join(s for s in said if not s.startswith("blip")), flush=True)
    print(f"{len(said)} short sounds", flush=True)
