"""The air of Singapore, made from nothing: thirteen seamless stereo loops. The airport's two are in flight.py.

    py tools\\audio\\render.py amb_rain       render one place

Steady sounds (traffic, rain, fans) are noise that was made periodic to begin with. Everything that comes
and goes (a koel, a dropped spoon, a bouncing ball) is placed on a circle, so it can ring across the join.
"""
import numpy as np
from scipy import signal

import effects as E
import voices
from dsp import SR, convolve, curve, db, drift, eq, fades, filt, limit, loudness, make_ir, memory_mb, noise, pan, put, rng_for, secs, still_start, times, true_peak_db, write
from instruments import modal, puff, wave


# ---------------------------------------------------------------- the stage

class Scene:
    """A place being built up layer by layer, each at a loudness we choose."""

    def __init__(self, name, seconds, room):
        self.name, self.n = name, seconds * SR
        self.r = rng_for("scene", name)
        self.dry, self.send = np.zeros((self.n, 2), np.float32), np.zeros((self.n, 2), np.float32)
        self.room = make_ir(**room, seed=name)

    def blank(self):
        return np.zeros((self.n, 2), np.float32)

    def bed(self, points, width=0.6, sway=(), depth=0.0):
        """Periodic stereo noise with a chosen colour. sway: (Hz, depth) pairs of slow movement."""
        shape = curve(points)
        m, s = noise(self.n, shape, self.r, True), noise(self.n, shape, self.r, True)
        x = np.stack([m + width * s, m - width * s], 1)
        for rate, d in sway:
            x *= np.clip(1 + d * drift(self.n, rate, self.r, True), 0.05, 3)[:, None]
        return x

    def moments(self, count, gap=0.0):
        """Random times (s) round the loop, at least `gap` seconds apart."""
        out, total = [], self.n / SR
        for _ in range(4000):
            t = float(self.r.uniform(0, total))
            if all(min(abs(t - u), total - abs(t - u)) >= gap for u in out):
                out.append(t)
                if len(out) == count:
                    break
        return sorted(out)

    def scatter(self, make, count, gap=0.0, wide=0.8, quiet=8.0):
        """Place `count` separate sounds at random moments, positions and distances."""
        b = self.blank()
        for t in self.moments(count, gap):
            x = make(self.r)
            put(b, t * SR, pan(np.asarray(x) * db(-self.r.uniform(0, quiet)), self.r.uniform(-wide, wide)), True)
        return b

    def add(self, buf, lufs, send=-60.0, bands=()):
        buf = eq(buf, list(bands), True)
        buf *= np.float32(db(lufs - loudness(buf)))
        self.dry += buf
        if send > -50:
            self.send += buf * np.float32(db(send))

    def finish(self, lufs=-28.0, bands=(), still=False):
        """Reverb, level, save. still: see dsp.still_start."""
        x = self.dry + convolve(self.send, self.room, True)
        x = eq(x, [("hp", 38)] + list(bands), True)
        x -= x.mean(0)
        gain = lufs - loudness(x)
        for _ in range(3):
            y, squeezed = limit(x * np.float32(db(gain)), True, -4.0)
            gain += lufs - loudness(y)
        if still:
            y = still_start(y)
        write(self.name, y, True)
        print(f"{self.name}: {self.n / SR:.0f} s, {loudness(y):.1f} LUFS, peak {true_peak_db(y, True):.1f} dBTP, limiter {squeezed:.1f} dB, {memory_mb()[0]:.0f} MB", flush=True)


OPEN_AIR = dict(rt=(1.3, 1.2, 0.8, 0.35), predelay=0.045, build=0.05, width=0.75, early=0.25, hi=4800)
COURTYARD = dict(rt=(2.0, 1.9, 1.3, 0.6), predelay=0.022, build=0.02, width=0.75, early=0.5, hi=5200)
HALL = dict(rt=(1.5, 1.5, 1.2, 0.6), predelay=0.012, build=0.012, width=0.72, early=0.6, hi=5600)
CABIN = dict(rt=(0.35, 0.35, 0.28, 0.18), predelay=0.004, build=0.004, width=0.6, early=0.7, hi=5500)


# ---------------------------------------------------------------- birds

def tone(pitch, level, partials=((1, 1.0), (2, 0.05), (3, 0.02))):
    """A gliding whistle. pitch and level are lists of (seconds, value)."""
    n = secs(pitch[-1][0])
    f = np.exp(E.glide([(t, np.log(v)) for t, v in pitch], n))
    c = np.cumsum(f) / SR
    return sum(a * wave(k * c) for k, a in partials) * E.glide(level, n)


def koel(r, calls=8):
    """Asian koel: ko-EL, ko-EL, ko-EL... each one higher and more certain than the last."""
    lay, t = [], 0.0
    for i in range(calls):
        b = 800 * 1.043 ** i * (1 + 0.008 * r.normal())
        k = 0.35 + 0.65 * i / (calls - 1)
        ko = tone([(0, 0.92 * b), (0.05, 1.0 * b), (0.10, 0.97 * b)], [(0, 0), (0.02, 0.7), (0.07, 0.6), (0.10, 0)])
        el = tone([(0, 1.08 * b), (0.09, 1.24 * b), (0.24, 1.72 * b), (0.31, 1.80 * b), (0.37, 1.62 * b)], [(0, 0), (0.05, 0.7), (0.18, 1), (0.30, 0.8), (0.37, 0)])
        lay += [(t, ko, 0.55 * k), (t + 0.125, el, k)]
        t += 0.88 - 0.018 * i
    return E.mix(t + 0.3, *lay)


def myna(r):
    """Javan myna: a bossy little speech of whistles, creaks and chips."""
    lay, t = [], 0.0
    for _ in range(int(r.integers(3, 7))):
        kind = r.integers(0, 4)
        if kind == 0:
            f = r.uniform(2500, 3300)
            x = tone([(0, f), (0.06, f * 1.12), (0.17, f * 0.72)], [(0, 0), (0.02, 1), (0.12, 0.7), (0.17, 0)], ((1, 1), (2, 0.12)))
            reps, step = 1, 0.24
        elif kind == 1:
            n = secs(0.13)
            pulses = np.clip(np.sin(2 * np.pi * np.cumsum(np.linspace(105, 78, n)) / SR), 0, 1) ** 6
            x = filt(pulses * r.standard_normal(n) + 0.6 * pulses, [("bp", 2100, 0, 2.2), ("lp", 4500)]) * E.glide([(0, 0), (0.02, 1), (0.10, 0.8), (0.129, 0)], n) * 4
            reps, step = 2, 0.17
        elif kind == 2:
            f = r.uniform(2300, 3000)
            x = tone([(0, f), (0.05, f * 1.4)], [(0, 0), (0.012, 1), (0.035, 0.7), (0.05, 0)], ((1, 1), (2, 0.15)))
            reps, step = int(r.integers(2, 5)), 0.105
        else:
            f = r.uniform(950, 1250)
            x = tone([(0, f * 1.1), (0.05, f * 1.25), (0.14, f * 0.85)], [(0, 0), (0.02, 1), (0.10, 0.8), (0.14, 0)], ((1, 0.5), (2, 1), (3, 0.6), (4, 0.25)))
            reps, step = int(r.integers(1, 3)), 0.19
        for _ in range(reps):
            lay.append((t, x, float(r.uniform(0.5, 1))))
            t += step * r.uniform(0.92, 1.1)
        t += r.uniform(0.02, 0.14)
    return E.mix(t + 0.2, *lay)


def sunbird(r):
    """Olive-backed sunbird: tiny, bright and quick."""
    f = r.uniform(4700, 5600)
    x = tone([(0, f), (0.03, f * 1.22), (0.065, f * 0.95)], [(0, 0), (0.015, 1), (0.045, 0.6), (0.065, 0)], ((1, 1),))
    return E.mix(1.4, *[(i * 0.15 * r.uniform(0.9, 1.1), x, float(r.uniform(0.5, 1))) for i in range(int(r.integers(3, 8)))])


def dove(r):
    """Spotted dove: croo, croo, cru-oo."""
    b = r.uniform(520, 570)

    def coo(seconds, up):
        return tone([(0, b * 0.95), (seconds * 0.4, b * up), (seconds, b * 0.92)], [(0, 0), (0.05, 0.8), (seconds * 0.6, 1), (seconds, 0)], ((1, 1), (2, 0.10), (3, 0.05)))
    return E.mix(2.4, (0, coo(0.22, 1.02), 0.7), (0.36, coo(0.24, 1.03), 0.8), (0.76, coo(0.62, 1.10), 1.0))


def oriole(r):
    """Black-naped oriole: a liquid, fluting phrase."""
    b = r.uniform(1450, 1650)
    a = tone([(0, b), (0.10, b * 1.28), (0.20, b * 1.02)], [(0, 0), (0.03, 0.8), (0.15, 0.8), (0.20, 0)])
    c = tone([(0, b * 1.35), (0.12, b * 1.62), (0.30, b * 1.12), (0.42, b * 1.0)], [(0, 0), (0.05, 1), (0.28, 0.9), (0.42, 0)])
    return E.mix(0.95, (0, a, 0.8), (0.24, c, 1.0))


# ---------------------------------------------------------------- night

def cricket(r, n, carrier, rate, pulses=4):
    """One field cricket for the whole loop: chirps of a few pulses, nearly but not quite regular, with rests."""
    out = np.zeros(n)
    mood = drift(n, 0.13, r, True)
    count = max(1, round(n / SR * rate))
    m = secs(0.017)
    t = times(m)
    for i in range(count):
        at = (i + 0.10 * r.normal()) / count * n
        level = np.clip(0.75 + 0.75 * mood[int(at) % n], 0, 1.3)
        if level < 0.18:
            continue
        for p in range(pulses):
            x = np.sin(2 * np.pi * carrier * (1 - 0.012 * t / t[-1]) * t) * np.sin(np.pi * np.arange(m) / m) ** 1.2 * (0.6 + 0.4 * p / pulses) * level
            put(out, at + p * 0.029 * SR, x, True)
    return out


def gecko(r):
    """House gecko on the ceiling: chik-chak-chak-chak-chak."""
    lay, t = [], 0.0
    f = r.uniform(1900, 2400)
    for i in range(int(r.integers(5, 9))):
        n = secs(0.045)
        x = sum(np.roll(puff(n, f * 0.75, f * 2.0, 0.012, r, 0.0015), secs(0.006 * k)) * (0.8 ** k) for k in range(3))
        lay.append((t, x + modal(1, [(f, 0.8, 0.018), (f * 1.7, 0.3, 0.012)], n), 0.6 + 0.4 * min(1, i / 2)))
        t += 0.205 * r.uniform(0.95, 1.06)
    return E.mix(t + 0.1, *lay)


# ---------------------------------------------------------------- things people do

def ball(r):
    """A basketball a long way off: a dribble, or a drop that dies away."""
    def thump(k):
        n = secs(0.22)
        return (modal(1, [(98, 1, 0.12), (182, 0.5, 0.07), (960, 0.16, 0.10), (1490, 0.05, 0.06)], n, 0.002) + 0.25 * puff(n, 200, 1300, 0.02, r)) * k
    lay, t = [], 0.0
    if r.random() < 0.6:
        gap = r.uniform(0.46, 0.60)
        for _ in range(int(r.integers(5, 12))):
            lay.append((t, thump(r.uniform(0.7, 1)), 1))
            t += gap * r.uniform(0.93, 1.07)
    else:
        gap = 0.62
        while gap > 0.09:
            lay.append((t, thump(min(1, gap / 0.5)), 1))
            t += gap
            gap *= 0.78
    return E.mix(t + 0.3, *lay)


def chair(r):
    """A chair pushed back over a tiled floor."""
    d = r.uniform(0.22, 0.5)
    n = secs(d + 0.08)
    f = E.glide([(0, r.uniform(150, 210)), (d * 0.5, r.uniform(210, 290)), (d, r.uniform(150, 230))], n) * (1 + 0.05 * drift(n, 40, r))
    c = np.cumsum(f) / SR
    buzz = (c - np.floor(c) - 0.5) * (1 + 0.6 * drift(n, 60, r))
    x = filt(buzz + 0.25 * r.standard_normal(n), [("bp", r.uniform(700, 1000), 0, 1.4)]) + 0.5 * filt(buzz, [("bp", r.uniform(1700, 2300), 0, 3.0)])
    x *= E.glide([(0, 0), (0.03, 0.8), (d * 0.7, 1), (d, 0)], n)
    return E.mix(d + 0.4, (0, x, 1.0), (d * 0.95, modal(1, [(140, 0.4, 0.06), (420, 0.25, 0.04)], secs(0.1), 0.002), 0.8))


def plate(r):
    """Melamine on melamine."""
    f = r.uniform(900, 1700)
    n = secs(0.2)
    x = modal(f, [(1, 0.7, 0.07), (1.72, 0.45, 0.05), (2.61, 0.3, 0.035), (3.9, 0.12, 0.02)], n, 0.0008) + 0.3 * puff(n, 700, 3800, 0.012, r)
    return E.mix(0.5, (0, x, 1.0), *([(r.uniform(0.05, 0.13), x, 0.5)] if r.random() < 0.6 else []))


def spoon(r):
    """Cutlery: thin, bright and gone."""
    f = r.uniform(2300, 3400)
    n = secs(0.35)
    return modal(f, [(1, 0.7, 0.18, 9), (1.63, 0.4, 0.12), (2.47, 0.22, 0.08), (3.3, 0.08, 0.04)], n, 0.0007) + 0.12 * puff(n, 1500, 5500, 0.006, r)


def kopi(r):
    """Stirring condensed milk into a cup of kopi."""
    f = r.uniform(2000, 2500)
    lay = []
    for i in range(int(r.integers(6, 11))):
        g = f * (1 + 0.03 * np.sin(i * 1.9))
        lay.append((i * r.uniform(0.150, 0.168), modal(g, [(1, 0.7, 0.11), (2.31, 0.3, 0.06), (0.52, 0.25, 0.05)], secs(0.16), 0.0008), float(r.uniform(0.6, 1))))
    return E.mix(2.2, *lay)


def wok(r):
    """A spatula ringing off a hot wok."""
    def clang():
        f = r.uniform(620, 840)
        return modal(f, [(1, 0.6, 0.22, 5), (1.84, 0.5, 0.18), (2.93, 0.3, 0.12), (4.3, 0.12, 0.06)], secs(0.35), 0.0009) + 0.3 * puff(secs(0.35), 900, 4200, 0.03, r)
    return E.mix(2.0, *[(i * r.uniform(0.24, 0.34), clang(), float(r.uniform(0.4, 1))) for i in range(int(r.integers(2, 5)))])


def car(r):
    """One car going by, far enough away to be only a sigh."""
    d = r.uniform(5.0, 9.0)
    n = secs(d)
    u = np.linspace(-1, 1, n)
    shape = np.exp(-(u * 2.4) ** 2)
    low = noise(n, curve([(50, -6), (110, 0), (300, -5), (900, -14), (2500, -34)]), r)
    high = noise(n, curve([(200, -14), (700, 0), (1500, -3), (3000, -14), (7000, -38)]), r)
    return fades(low * shape + 0.8 * high * shape ** 2, 0.2, 0.2)


def walk_by(r, steps=9):
    """Footsteps that come from somewhere and go somewhere else."""
    gap = r.uniform(0.50, 0.58)
    lay = [(i * gap * r.uniform(0.97, 1.03), E.step(r, 0), float(np.sin(np.pi * (i + 0.7) / (steps + 0.4)))) for i in range(steps)]
    return E.mix(steps * gap + 0.4, *lay)


def shout(r):
    """A child calling to a friend across a field."""
    seconds = float(r.uniform(0.25, 0.5))
    a, b = (("h", "e"), ("w", "a"), ("", "o"), ("y", "a"))[int(r.integers(0, 4))]
    return voices.say("child", a, b, (r.uniform(2, 5), r.uniform(4, 8), r.uniform(-2, 3)), seconds, r, effort=0.85, f0=float(r.uniform(330, 420)))


def bubbles(n, count, r, lo=500, hi=1800, life=(0.012, 0.05)):
    """Running water is thousands of small bubbles, each one a tiny rising note."""
    out = np.zeros((n, 2), np.float32)
    for _ in range(count):
        d = r.uniform(*life)
        m = secs(d * 1.5)
        t = times(m)
        f = np.exp(r.uniform(np.log(lo), np.log(hi)))
        x = np.sin(2 * np.pi * f * (t + 0.5 * r.uniform(1, 7) * t * t)) * np.exp(-6.908 * t / d) * np.minimum(1, t / 0.0015)
        put(out, r.uniform(0, n), pan(x * r.random() ** 2, r.uniform(-0.8, 0.8)), True)
    return out


# ---------------------------------------------------------------- places

def estate_day():
    s = Scene("amb_estate_day", 48, OPEN_AIR)
    s.add(s.bed([(40, -8), (90, 0), (250, -5), (700, -12), (2000, -24), (6000, -46)], 0.55, [(0.15, 0.22), (0.6, 0.08)]), -36)
    s.add(s.bed([(300, -30), (1200, -8), (3000, 0), (6000, -4), (11000, -18), (16000, -34)], 0.7, [(0.25, 0.35), (3.0, 0.12)]), -42)
    s.add(s.scatter(car, 5, 5.0), -36, -14)
    b = s.blank()
    for t, side, k in ((3.0, -0.55, 1.0), (27.5, 0.6, 0.45)):
        put(b, t * SR, pan(koel(s.r) * k, side), True)
    s.add(b, -30.5, -5, [("lp", 5000)])
    s.add(s.scatter(myna, 9, 2.4), -33.5, -10)
    s.add(s.scatter(sunbird, 5, 4.0), -40, -10)
    s.add(s.scatter(dove, 3, 10.0), -37, -8)
    kids = voices.murmur(s.n, 7, "children", s.r, rate=4.2, talk=0.4) * np.clip(0.55 + 0.5 * drift(s.n, 0.12, s.r, True), 0.05, 2)[:, None]
    s.add(kids.astype(np.float32), -42.5, 2, [("hp", 260), ("lp", 1900)])
    s.add(s.scatter(shout, 6, 5.0), -42, 1, [("lp", 2200)])
    s.finish(-28.0)


def estate_night():
    s = Scene("amb_estate_night", 44, OPEN_AIR)
    s.add(s.bed([(40, -6), (80, 0), (200, -6), (600, -16), (2000, -32), (6000, -54)], 0.5, [(0.12, 0.2)]), -37)
    hum = E.loop_tones(s.n, [(100, 1.0), (200, 0.45), (300, 0.22), (400, 0.08), (50, 0.5), (149, 0.3)], s.r) * (1 + 0.06 * drift(s.n, 0.8, s.r, True))
    s.add(pan(hum, -0.35), -41, -14)
    for carrier, rate, side, lev in ((3780, 1.55, -0.6, -39), (4120, 1.72, 0.5, -41), (3520, 1.38, 0.15, -44), (4480, 1.9, -0.2, -47)):
        s.add(pan(cricket(s.r, s.n, carrier, rate), side), lev, -9)
    trill = E.loop_tones(s.n, [(3050, 1.0), (3062, 0.7)], s.r) * (0.5 + 0.5 * np.sin(2 * np.pi * round(41 * s.n / SR) * np.arange(s.n) / s.n)) * np.clip(0.6 + 0.5 * drift(s.n, 0.1, s.r, True), 0, 2)
    s.add(pan(trill, 0.7), -50, -10)
    s.add(s.scatter(gecko, 4, 7.0, 0.6), -39, -6, [("lp", 5200)])
    s.add(s.scatter(car, 3, 9.0), -39, -12, [("lp", 1200)])
    s.finish(-29.0, [("high", 3500, -2.0)])


def school():
    s = Scene("amb_school", 45, COURTYARD)
    s.add(s.bed([(50, -6), (120, 0), (350, -6), (1000, -14), (3000, -28), (8000, -48)], 0.55, [(0.2, 0.15)]), -39)
    wave_ = np.clip(0.8 + 0.3 * drift(s.n, 0.15, s.r, True), 0.2, 2)[:, None].astype(np.float32)
    s.add(voices.murmur(s.n, 26, "children", s.r, rate=4.4) * wave_, -31.5, -2, [("hp", 220), ("lp", 2600), ("peak", 900, 1.5, 0.8)])
    s.add(voices.murmur(s.n, 5, "students", s.r, rate=4.2, talk=0.4), -36.5, -6, [("lp", 3200)])
    s.add(s.scatter(shout, 11, 2.2), -36, -1, [("lp", 2600)])
    s.add(s.scatter(ball, 5, 6.0, 0.7, 6), -34, -3, [("lp", 1900)])
    s.add(s.scatter(chair, 5, 5.0, 0.7), -37, -6, [("lp", 3600)])
    s.add(s.scatter(lambda r: walk_by(r, 7), 3, 9.0), -38, -8)
    s.add(s.scatter(myna, 2, 15.0), -40, -6)
    s.finish(-27.5)


def canteen():
    s = Scene("amb_canteen", 44, HALL)
    s.add(s.bed([(40, -5), (90, 0), (250, -4), (800, -10), (2500, -20), (7000, -36)], 0.55, [(0.2, 0.1)]), -37)
    fan = s.bed([(60, -4), (150, 0), (400, -4), (1200, -14), (4000, -34)], 0.4)
    fan *= (1 + 0.22 * np.sin(2 * np.pi * round(6.5 * s.n / SR) * np.arange(s.n) / s.n))[:, None].astype(np.float32)
    s.add(fan, -39)
    s.add(voices.murmur(s.n, 30, "adults", s.r, rate=4.8, talk=0.66), -30.5, -8, [("hp", 160), ("lp", 3400), ("peak", 260, -2, 0.8)])
    s.add(voices.murmur(s.n, 5, "adults", s.r, rate=4.6, talk=0.45), -34, -14, [("lp", 4200)])
    s.add(s.scatter(plate, 34, 0.3), -36, -10)
    s.add(s.scatter(spoon, 26, 0.4), -39, -10, [("high", 5000, -3)])
    s.add(s.scatter(kopi, 3, 9.0, 0.6), -38, -10)
    s.add(s.scatter(wok, 5, 5.0, 0.8), -36.5, -6, [("lp", 5000)])
    sizzle = s.bed([(900, -30), (2500, -8), (5000, 0), (9000, -4), (15000, -18)], 0.5, [(0.35, 0.5), (9, 0.2)])
    s.add(sizzle, -43, -12)
    s.add(s.scatter(chair, 5, 5.0), -38, -8, [("lp", 3600)])
    s.finish(-26.5)


def campus():
    s = Scene("amb_campus", 42, COURTYARD)
    s.add(s.bed([(50, -6), (110, 0), (300, -6), (900, -14), (3000, -30), (8000, -50)], 0.6, [(0.15, 0.2)]), -38)
    s.add(s.bed([(300, -30), (1100, -9), (2800, 0), (6000, -5), (11000, -18), (16000, -34)], 0.75, [(0.3, 0.45), (4, 0.15)]), -38)
    fountain = pan(noise(s.n, curve([(250, -14), (700, -3), (1600, 0), (4000, -6), (9000, -18), (16000, -36)]), s.r, True) * (1 + 0.12 * drift(s.n, 2, s.r, True)), 0.45)
    s.add(fountain + 0.0, -39, -8)
    s.add(bubbles(s.n, 2600, s.r, 500, 1700), -41, -8)
    people = voices.murmur(s.n, 6, "students", s.r, rate=4.6, talk=0.45) * np.clip(0.5 + 0.6 * drift(s.n, 0.13, s.r, True), 0.03, 2)[:, None]
    s.add(people.astype(np.float32), -35, -6, [("hp", 180), ("lp", 3000)])
    s.add(s.scatter(lambda r: walk_by(r, 10), 4, 7.0), -37, -8)
    s.add(s.scatter(oriole, 5, 5.0), -36.5, -5)
    s.add(s.scatter(sunbird, 4, 5.0), -41, -9)
    s.add(s.scatter(dove, 2, 12.0), -40, -6)
    s.finish(-29.0)


def city():
    s = Scene("amb_city", 48, OPEN_AIR)
    s.add(s.bed([(40, -5), (80, 0), (200, -3), (600, -8), (1500, -14), (4000, -28), (9000, -46)], 0.6, [(0.12, 0.3), (0.5, 0.12)]), -31)
    s.add(s.scatter(car, 13, 2.2, 0.85, 7), -32, -14)
    # the crossing: slow ticks while you wait, quick pips when you may walk
    b = s.blank()
    n = secs(0.05)
    t = times(n)
    pip = fades(np.sin(2 * np.pi * 940 * t) + 0.15 * np.sin(2 * np.pi * 1880 * t), 0.004, 0.02)
    at = 6.0
    while at < 6.0 + 7.5:
        put(b, at * SR, pan(pip, 0.25), True)
        at += 0.125
    for k in range(int((48 - 9.5) / 0.86)):
        put(b, (14.6 + k * 0.86) % 48 * SR, pan(pip * 0.42, 0.25), True)
    s.add(b, -49, -3, [("lp", 2000)])
    s.add(voices.murmur(s.n, 9, "adults", s.r, rate=4.6, talk=0.5), -38, -6, [("hp", 200), ("lp", 2600)])
    s.add(s.scatter(lambda r: walk_by(r, 9), 7, 3.5), -38, -10)
    b = s.blank()
    put(b, 20.5 * SR, pan(E.brake_air(s.r), -0.35), True)
    put(b, 38.0 * SR, pan(E.brake_air(s.r) * 0.5, 0.7), True)
    s.add(b, -39, -4, [("lp", 3800)])
    b = s.blank()
    put(b, 31.0 * SR, pan(E.horn(s.r), -0.4), True)
    s.add(b, -42, 2, [("lp", 1500)])
    s.finish(-27.0)


def cicadas(s):
    """A tree full of cicadas: a dry shimmer that swells and falls back."""
    b = s.blank()
    for f0, wide, rate, side in ((5200, 0.10, 118, -0.55), (6100, 0.08, 143, 0.55), (7000, 0.10, 131, 0.1)):
        x = noise(s.n, lambda f, f0=f0, wide=wide: np.exp(-0.5 * (np.log2(np.maximum(f, 1) / f0) / wide) ** 2), s.r, True)
        saw = 0.62 + 0.38 * np.sin(2 * np.pi * round(rate * s.n / SR) * np.arange(s.n) / s.n)
        swell = np.clip(0.55 + 0.42 * drift(s.n, 0.09, s.r, True), 0.04, 2)
        b += pan(x * saw * swell, side)
    return b


def park():
    s = Scene("amb_park", 46, OPEN_AIR)
    s.add(s.bed([(50, -8), (110, 0), (300, -8), (900, -18), (3000, -36)], 0.55, [(0.15, 0.2)]), -41)
    s.add(s.bed([(300, -28), (1000, -9), (2600, 0), (5500, -4), (10000, -16), (16000, -32)], 0.75, [(0.22, 0.5), (5, 0.18)]), -35.5)
    s.add(cicadas(s), -38, -12)
    stream = noise(s.n, curve([(200, -16), (500, -4), (1100, 0), (2500, -7), (6000, -20), (12000, -38)]), s.r, True) * (1 + 0.15 * drift(s.n, 3, s.r, True))
    s.add(pan(stream, -0.4), -39.5, -10)
    s.add(bubbles(s.n, 3400, s.r, 420, 2200, (0.012, 0.05)) * np.array([1.0, 0.6], np.float32), -40, -9)
    s.add(s.scatter(oriole, 5, 6.0), -36, -5)
    s.add(s.scatter(myna, 3, 10.0), -39, -8)
    s.add(s.scatter(dove, 3, 10.0), -39, -6)
    b = s.blank()
    put(b, 22.0 * SR, pan(koel(s.r, 6) * 0.6, 0.65), True)
    s.add(b, -40, 0, [("lp", 3500)])
    s.finish(-28.5)


def drops(n, r, per_second, lo, hi, life, kinds=9):
    """Rain hitting things: sparse random taps, each run through the ring of whatever it lands on.

    There are many different things (leaves, tiles, tin, air-conditioner boxes), so the rain has no note.
    """
    out = np.zeros((n, 2), np.float32)
    for f in np.geomspace(lo, hi, kinds) * np.exp(r.normal(0, 0.10, kinds)):
        t60 = life * r.uniform(0.6, 1.4) * (lo / f) ** 0.4
        ring = modal(f, [(1, 1.0, t60), (1.58, 0.6, t60 * 0.7), (2.41, 0.35, t60 * 0.5)], secs(0.1), 0.0006)
        ring += 0.8 * puff(len(ring), f * 0.7, min(9000, f * 4), t60 * 0.35, r)
        k = int(per_second / kinds * n / SR)
        place = pan(np.ones(1), r.uniform(-0.75, 0.75))[0]
        near = np.zeros(n, np.float32)
        np.add.at(near, r.integers(0, n, k), (np.minimum(r.exponential(1.0, k) ** 1.2, 4.5) * r.choice([-1, 1], k)).astype(np.float32))
        y = signal.oaconvolve(near, ring.astype(np.float32))
        y[:len(y) - n] += y[n:]
        out += y[:n, None] * place[None, :]
    return out


def rain():
    s = Scene("amb_rain", 45, dict(rt=(1.6, 1.4, 0.9, 0.4), predelay=0.03, build=0.04, width=0.7, early=0.3, hi=5200))
    s.add(s.bed([(120, -18), (400, -7), (1000, -2), (2200, 0), (5000, -4), (9000, -11), (16000, -26)], 0.65, [(0.2, 0.16), (1.2, 0.06)]), -30.5)
    s.add(s.bed([(60, -6), (150, 0), (400, -4), (1000, -14), (3000, -34)], 0.5, [(0.15, 0.2)]), -34)
    s.add(drops(s.n, s.r, 420, 1100, 4200, 0.022), -33.5, -12)
    s.add(drops(s.n, s.r, 110, 420, 2100, 0.045), -34, -10)
    s.add(drops(s.n, s.r, 16, 240, 900, 0.07, 6), -38, -8)
    s.add(bubbles(s.n, 2600, s.r, 380, 2100, (0.012, 0.05)), -41, -8)
    b = s.blank()
    for at, k, side in ((9.0, 1.0, -0.3), (31.0, 0.6, 0.35)):
        x = E.thunder_far(s.r) * k
        put(b, at * SR, np.stack([x * (1 - 0.5 * side), x * (1 + 0.5 * side)], 1).astype(np.float32), True)
    s.add(b, -33, -6, [("lp", 700)])
    s.finish(-26.5)


def bus_interior():
    s = Scene("amb_bus_interior", 40, CABIN)
    parts = [(1.5, 0.3), (3, 1.0), (4.5, 0.35), (6, 0.6), (7.5, 0.2), (9, 0.32), (12, 0.2), (15, 0.1), (18, 0.07)]
    motor = E.engine(s.n, s.r, 19.0, parts, [(40, -8), (90, 0), (250, -3), (700, -14), (2000, -34)], [(380, 0.10), (760, 0.03)])
    s.add(pan(motor, 0.0), -33, -14)
    s.add(s.bed([(50, -4), (110, 0), (280, -4), (800, -13), (2500, -28), (7000, -48)], 0.5, [(0.25, 0.22), (2.5, 0.10)]), -32)
    s.add(s.bed([(150, -14), (500, -3), (1300, 0), (3000, -7), (7000, -18), (14000, -36)], 0.65, [(0.1, 0.06)]), -34.5)

    def rattle(r):
        f = r.uniform(500, 900)
        return E.mix(0.7, *[(i * r.uniform(0.045, 0.075), modal(f, [(1, 0.6, 0.03), (2.2, 0.3, 0.02), (3.7, 0.1, 0.012)], secs(0.06), 0.001), float(r.uniform(0.3, 1))) for i in range(int(r.integers(3, 8)))])

    def bump(r):
        return modal(1, [(48, 1, 0.22), (83, 0.7, 0.16), (160, 0.25, 0.08)], secs(0.4), 0.006) + 0.15 * puff(secs(0.4), 120, 900, 0.06, r)
    s.add(s.scatter(rattle, 9, 2.5), -42, -8)
    s.add(s.scatter(bump, 8, 3.0, 0.3), -37, -14)
    s.add(voices.murmur(s.n, 3, "adults", s.r, rate=4.4, talk=0.3), -40, -5, [("hp", 180), ("lp", 2200)])
    s.finish(-27.5)


def station():
    s = Scene("amb_station", 44, dict(rt=(1.9, 1.9, 1.5, 0.7), predelay=0.018, build=0.016, width=0.78, early=0.55, hi=5200))
    s.add(s.bed([(35, -7), (75, 0), (160, -2), (420, -8), (1100, -16), (3000, -28), (8000, -46)], 0.6, [(0.08, 0.12), (0.4, 0.05)]), -34)
    s.add(s.bed([(400, -24), (1200, -5), (2600, 0), (5200, -8), (10000, -24), (16000, -42)], 0.7, [(0.1, 0.08)]), -44)
    # an escalator: its motor, and the steps folding away one by one
    motor = E.loop_tones(s.n, [(50, 0.7), (100, 1.0), (150, 0.45), (200, 0.35), (300, 0.16), (400, 0.07)], s.r) * (1 + 0.08 * drift(s.n, 0.6, s.r, True))
    s.add(pan(motor, -0.5), -42, -10)
    b, steps = s.blank(), 44 * 5 // 2
    for k in range(steps):
        c = modal(1, [(182, 0.7, 0.03), (410, 0.4, 0.02), (930, 0.12, 0.012)], secs(0.07), 0.002) + 0.35 * puff(secs(0.07), 500, 2200, 0.012, s.r)
        put(b, (k / steps * 44 + 0.004 * s.r.normal()) * SR, pan(c * s.r.uniform(0.7, 1), -0.5), True)
    s.add(b, -47, -8, [("lp", 2600)])
    talk = voices.murmur(s.n, 9, "adults", s.r, rate=4.5, talk=0.42) * np.clip(0.6 + 0.5 * drift(s.n, 0.12, s.r, True), 0.05, 2)[:, None]
    s.add(talk.astype(np.float32), -38, -4, [("hp", 190), ("lp", 2500)])
    s.add(s.scatter(lambda r: walk_by(r, 9), 9, 3.2), -37.5, -6, [("lp", 5200)])
    s.add(s.scatter(E.tap_card, 7, 3.5, 0.8, 9), -47, -2, [("lp", 3600)])

    def far_train(r):
        """Another line, somewhere below: air first, then a low rumble, then gone."""
        n = secs(8.0)
        x = noise(n, curve([(35, -6), (80, 0), (180, -4), (450, -14), (1200, -30), (4000, -56)]), r) * E.glide([(0, 0), (2.2, 0.7), (4.0, 1), (5.4, 0.6), (7.9, 0)], n)
        return x + 0.25 * noise(n, curve([(250, -14), (600, 0), (1300, -8), (3000, -28)]), r) * E.glide([(0.4, 0), (2.6, 0.8), (4.2, 0.6), (6.6, 0)], n)
    s.add(s.scatter(far_train, 2, 16.0, 0.5, 4), -38, -6)
    s.finish(-29.0)


def lab():
    s = Scene("amb_lab", 40, dict(rt=(0.7, 0.7, 0.6, 0.35), predelay=0.008, build=0.008, width=0.65, early=0.6, hi=6000))
    s.add(s.bed([(40, -8), (100, 0), (300, -3), (900, -9), (2500, -18), (7000, -34)], 0.6, [(0.08, 0.06)]), -33)
    pump = E.loop_tones(s.n, [(24.5, 0.3), (49, 0.55), (98, 0.8), (147, 0.5), (196, 0.35), (294, 0.18), (392, 0.09)], s.r)
    s.add(pan(pump, -0.45), -38, -10)
    turns = np.arange(s.n) * round(560 * s.n / SR) / s.n + 14 * drift(s.n, 0.06, s.r, True)
    whirl = (wave(turns) + 0.25 * wave(2 * turns)) * np.clip(0.5 + 0.35 * drift(s.n, 0.07, s.r, True), 0.05, 2)
    s.add(pan(whirl, 0.4), -52, -6)

    def pips(r):
        n = secs(0.09)
        x = fades(np.sin(2 * np.pi * 1174.7 * times(n)) + 0.08 * np.sin(2 * np.pi * 2349.3 * times(n)), 0.006, 0.04)
        return E.mix(0.5, (0, x, 1), (0.16, x, 0.9))

    def glass(r):
        f = r.uniform(1900, 2900)
        x = modal(f, [(1, 0.7, 0.30, 3), (2.32, 0.35, 0.16), (4.1, 0.1, 0.07)], secs(0.4), 0.0008)
        return E.mix(0.7, (0, x, 1), *([(r.uniform(0.10, 0.25), x, 0.5)] if r.random() < 0.5 else []))

    def typing(r):
        lay, t = [], 0.0
        for _ in range(int(r.integers(8, 22))):
            lay.append((t, E.ui_type(r, int(r.integers(0, 3))), float(r.uniform(0.4, 1))))
            t += r.uniform(0.07, 0.20) + (0.3 if r.random() < 0.1 else 0)
        return E.mix(t + 0.2, *lay)

    def pipette(r):
        c = modal(1, [(1300, 0.5, 0.02), (2900, 0.25, 0.012), (420, 0.4, 0.025)], secs(0.05), 0.0008)
        return E.mix(0.6, (0, c, 1.0), (r.uniform(0.18, 0.3), c, 0.7))
    s.add(s.scatter(pips, 3, 10.0, 0.7), -44, -8)
    s.add(s.scatter(glass, 7, 3.0), -40, -8)
    s.add(s.scatter(typing, 4, 6.0, 0.6), -40, -10)
    s.add(s.scatter(pipette, 9, 2.0), -42, -9)
    s.add(voices.murmur(s.n, 2, "adults", s.r, rate=4.2, talk=0.25), -43, -4, [("hp", 180), ("lp", 1900)])
    s.finish(-30.0)


PLACES = {f"amb_{f.__name__}": f for f in (estate_day, estate_night, school, canteen, campus, city, park, rain, bus_interior, station, lab)}


def render(name):
    import flight  # it borrows Scene from here, so it can only be fetched once that exists
    {**PLACES, **flight.PLACES}[name]()
