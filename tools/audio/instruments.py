"""Every instrument in Lifelong Loop, made from sums of sines, plucked delay lines, FM and shaped noise.

A note function takes (midi, seconds, velocity 0..1, rng) and returns a mono (n,) or stereo (n, 2) array
that already includes its own ringing-out. A line function takes a whole phrase, so the pitch can slide
and breathe between notes the way a person's would.
"""
from functools import lru_cache

import numpy as np
from scipy import signal

from dsp import SR, curve, drift, fades, filt, moving_delay, noise, pan, rng_for, rms, secs, sections, times

TAU = 2 * np.pi


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- building blocks

def wave(cycles):
    """Sine of a phase in cycles. Wrapping first keeps it exact; the short sine keeps it quick."""
    return np.sin((cycles - np.floor(cycles)).astype(np.float32) * np.float32(TAU))


def fall(t, t60):
    return np.exp((t * (-6.908 / t60)).astype(np.float32))


def modal(f0, parts, n, attack=0.0006):
    """Struck things: a sum of fading sines. parts are (ratio, level, seconds to -60 dB[, beat Hz[, beat depth]])."""
    out = np.zeros(n)
    for ratio, level, t60, *beat in parts:
        f = f0 * ratio
        if f > 18000 or level <= 0:
            continue
        m = min(n, secs(t60 * 1.35))
        t = times(m)
        if beat:
            deep = beat[1] if len(beat) > 1 else 0.34
            y = (1 - deep) * wave((f - 0.2 * beat[0]) * t) + deep * wave((f + 0.8 * beat[0]) * t + 0.08)
        else:
            y = wave(f * t)
        out[:m] += level * fall(t, t60) * y
    return fades(out, attack, 0.02)


def puff(n, lo, hi, t60, rng, attack=0.0004):
    """A short burst of filtered noise, peak 1: fingers, mallets, felt, air."""
    m = min(n, secs(t60 * 1.5 + 0.004))
    x = rng.standard_normal(m) * np.exp(-6.908 / t60 * times(m))
    a = min(m, secs(attack))
    x[:a] *= np.linspace(0, 1, a)
    x = signal.sosfilt(sections([("hp", lo), ("lp", hi)]), x)
    out = np.zeros(n)
    out[:m] = fades(x / (np.abs(x).max() + 1e-9), 0, min(0.01, t60 / 2))
    return out


def table(amps, rng=None, size=4096):
    """One cycle of a band-limited wave from its harmonic levels."""
    k = min(len(amps), size // 2 - 1)
    ph = rng.uniform(0, TAU, k) if rng is not None else np.full(k, -np.pi / 2)
    s = np.zeros(size // 2 + 1, complex)
    s[1:k + 1] = np.asarray(amps[:k]) * np.exp(1j * ph)
    t = np.fft.irfft(s, size) * size / 2
    return np.append(t, t[0]).astype(np.float32)


def read(tab, phase):
    """Look a wave up at a phase measured in cycles."""
    size = len(tab) - 1
    p = ((phase - np.floor(phase)) * size).astype(np.float32)
    i = np.minimum(p.astype(np.int32), size - 1)
    a = tab[i]
    return a + (p - i) * (tab[i + 1] - a)


def harmonics(f0, shape, tilt=1.0, top=15000.0):
    """Harmonic levels 1/n^tilt, shaped by a function of frequency."""
    k = np.arange(1, max(2, int(min(top, SR * 0.45) / f0)) + 1)
    return k ** -float(tilt) * shape(k * f0)


def lowpass(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order))


# ---------------------------------------------------------------- plucked strings (Karplus-Strong)

@lru_cache(maxsize=1024)
def _string(f0, t0, fc, slope, taps=15):
    """The delay and the filter that a wave meets on each trip round a string.

    The filter is fitted so that a partial at f fades in t0 / (1 + (f / fc)^slope) seconds, and its
    delay is counted in the length of the loop, so every note is in tune.
    """
    w = np.linspace(0, np.pi, 400)
    f = w * SR / TAU
    g = 10 ** (-3 * (1 + (f / fc) ** slope) / (f0 * t0))
    k = (taps - 1) // 2
    while SR / f0 - k - 1.5 < 3:
        k -= 1
    c = np.cos(np.outer(w, np.arange(k + 1)))
    wt = 1 / (0.004 + 1 - g)
    a = np.linalg.lstsq(c * wt[:, None], g * wt, rcond=None)[0]
    a /= max(1.0, np.abs(c @ a).max() / 0.99995)
    h = np.concatenate([a[:0:-1] / 2, a[:1], a[1:] / 2])
    total = SR / f0 - k
    m = int(np.floor(total - 1.0))
    d = total - m  # between 1 and 2 samples, done with a cubic interpolator
    lag = [np.prod([(d - j) / (i - j) for j in range(4) if j != i]) for i in range(4)]
    return m, np.convolve(h, lag)


def pluck(f0, n, rng, t0=3.0, fc=900.0, slope=1.5, bright=2200.0, at=0.14, grit=0.06, second=0.3):
    """A plucked string. at: where along the string the finger is. grit: skin and nail noise.

    A string pulled aside and let go pushes on the bridge as a narrow box wave. A box is what you get by
    adding up a push and, a moment later, an equal pull; so those two soft pulses go round the string, and
    adding up what comes out (with a slow leak, so nothing drifts) gives the box with no hard edges.
    """
    period = SR / f0
    w = max(1.2, SR / bright * 0.35)
    j = np.arange(-int(4 * w), int(4 * w) + 1)
    g = np.exp(-0.5 * (j / w) ** 2)
    g /= g.sum()
    lag = max(1, int(round(at * period)))
    m = min(n, len(g) + lag + secs(0.02))
    x = np.zeros(n)
    k = min(n, len(g))
    x[:k] += g[:k]
    k = min(n - lag, len(g))
    x[lag:lag + k] -= g[:k]
    if grit:
        x[1:m] += 0.5 * grit * np.diff(puff(m, 500, min(6500, bright * 2.5), 0.010, rng, attack=0.001))
    out = np.zeros(n)
    for detune, life, level in ((1.0, 1.0, 1.0),) + (((1.00045, 0.6, second),) if second else ()):
        gap, c = _string(round(f0 * detune, 5), round(t0 * life, 4), fc, slope)
        a = np.zeros(gap + len(c))
        a[0] = 1.0
        a[gap:] -= c
        out += level * signal.lfilter([1.0], a, x)
    leak = np.exp(-TAU * f0 * 0.35 / SR)
    return fades(signal.lfilter([1.0], [1.0, -leak], out), 0.0005, 0)


BODIES = {  # (Hz, seconds to -60 dB, how far it stands out)
    "guitar": [(101, .20, 1.5), (196, .16, 1.7), (262, .10, .7), (365, .09, .8), (430, .08, .7), (556, .07, .8), (690, .06, .5),
               (870, .05, .55), (1060, .045, .45), (1390, .035, .4), (1820, .03, .3), (2450, .02, .25)],
    "bass": [(62, .22, 1.3), (98, .20, 1.5), (147, .14, .8), (205, .12, .7), (310, .09, .5), (460, .07, .4), (700, .05, .3), (1150, .03, .2)],
    "violin": [(278, .09, 1.2), (405, .06, .7), (468, .07, 1.2), (560, .06, 1.1), (720, .04, .5), (980, .035, .5), (1350, .03, .4),
               (2100, .02, .4), (2700, .018, .35)],
    "cello": [(102, .14, 1.0), (186, .11, 1.3), (222, .10, 1.1), (330, .07, .6), (470, .06, .6), (690, .05, .5), (1100, .035, .35), (1900, .02, .3)],
    "zither": [(174, .13, .9), (298, .11, 1.0), (415, .09, .8), (585, .07, .7), (820, .055, .6), (1150, .045, .45), (1600, .03, .35), (2300, .02, .2)],
}


@lru_cache(maxsize=8)
def _body(kind):
    n = secs(0.3)
    t, ir = times(n), np.zeros(n)
    for i, (f, t60, g) in enumerate(BODIES[kind]):
        ir += (-1) ** i * g * (2 * 6.908 / t60 / SR) * np.exp(-6.908 / t60 * t) * np.sin(TAU * f * t)
    ir[0] += 0.55
    return ir


def through(kind, x):
    return signal.oaconvolve(x, _body(kind))[:len(x)]


def even(x, want=0.12, amount=0.75):
    """Bring a note most of the way to a common loudness, leaving a little of the body's character."""
    return x * (want / rms(x[:secs(0.25)])) ** amount * want ** (1 - amount) * 1.6


def let_go(x, dur, t60):
    """Damp a ringing string when the hand comes off it."""
    i = secs(dur)
    if i < len(x):
        x[i:] *= np.exp(-6.908 / t60 * times(len(x) - i))
    return fades(x, 0, 0.012)


def nylon(m, dur, vel, rng, bright=1.0):
    f = hz(m)
    n = secs(min(dur, 3.6) + 0.35)
    x = pluck(f, n, rng, t0=3.4 * 2 ** (-(m - 50) / 26), fc=760, slope=1.35, bright=max(2.2 * f, (1300 + 2600 * vel ** 1.3) * bright),
              at=0.15 + 0.04 * rng.random(), grit=0.05 + 0.05 * vel)
    x = even(through("guitar", x))
    return let_go(x, dur, 0.22) * vel ** 1.2


def upright(m, dur, vel, rng):
    """Plucked double bass: round, short-lived and woody."""
    f = hz(m)
    n = secs(min(dur, 3.0) + 0.25)
    x = pluck(f, n, rng, t0=2.6 * 2 ** (-(m - 33) / 30), fc=330, slope=1.2, bright=520 + 520 * vel, at=0.21, grit=0.03, second=0.35)
    x = even(through("bass", x), 0.17)
    x += 0.07 * vel * puff(n, 70, 900, 0.045, rng) * np.abs(x).max()
    return let_go(x, dur, 0.13) * vel ** 1.1


def pizz(m, dur, vel, rng):
    """A few string players plucking together, never quite at the same instant."""
    f = hz(m)
    n = secs(0.95)
    kind = "cello" if m < 56 else "violin"
    out = np.zeros((n, 2), np.float32)
    for i in range(3):
        x = pluck(f * 2 ** (rng.normal(0, 3.5) / 1200), n, rng, t0=0.62 * 2 ** (-(m - 57) / 24), fc=1100, slope=1.0,
                  bright=max(2.2 * f, 1700 + 2200 * vel), at=0.12 + 0.05 * rng.random(), grit=0.09, second=0)
        x = even(through(kind, x), 0.10)
        k = secs(max(0, 0.004 + rng.normal(0, 0.004)) if i else 0)
        x = np.concatenate([np.zeros(k), x])[:n]
        out += pan(x, (-0.5, 0.45, 0.0)[i])
    return fades(out, 0, 0.05) * np.float32(vel ** 1.2 * 0.8)


def dan_tranh(m, dur, vel, rng):
    """After the đàn tranh, Vietnam's sixteen-string zither: steel strings over a light wooden body, played with fingerpicks.

    The left hand presses the string on the far side of its bridge, so a held note leans in from just below and then sways.
    """
    f = hz(m)
    n = secs(min(max(dur, 0.5) + 1.1, 3.4))
    x = pluck(f, n, rng, t0=4.8 * 2 ** (-(m - 62) / 26), fc=2100, slope=1.25, bright=max(2.6 * f, 2500 + 1900 * vel), at=0.11 + 0.02 * rng.random(), grit=0.05, second=0)
    x = even(through("zither", x), 0.11)
    t = times(n)
    sway = np.clip((t - 0.22) / 0.35, 0, 1) * min(1.0, dur / 1.2) * np.sin(TAU * 5.1 * t + rng.random() * 6)
    x = moving_delay(x.astype(np.float32), (14 + 11 * sway + 28 * (1 - np.exp(-t / 0.045))).astype(np.float32), False)
    return fades(let_go(x, max(dur, 0.5) + 0.25, 1.1), 0.0008, 0.25) * vel ** 1.15


# ---------------------------------------------------------------- struck bars, tines and bells

def kalimba(m, dur, vel, rng):
    f = hz(m)
    t1 = float(np.clip(2.3 * (440 / f) ** 0.55, 0.9, 3.4))
    n = secs(min(t1 * 1.2, max(dur, 0.4) + 1.6))
    x = modal(f * (1 + 0.0006 * rng.normal()), [
        (1, 1, t1, 0.5), (2.0, 0.05 + 0.07 * vel, t1 * 0.45), (3.0, 0.02, t1 * 0.3),
        (5.93, 0.13 * vel ** 1.5, 0.2), (6.4, 0.05 * vel, 0.12), (14.7, 0.02 * vel, 0.04)], n, 0.0012)
    x += 0.09 * vel * puff(n, 900, 3800, 0.018, rng) + modal(1, [(172, 0.10 * vel, 0.07), (291, 0.07 * vel, 0.05)], n)
    return fades(x, 0, 0.2) * vel


def music_box(m, dur, vel, rng):
    f = hz(m)
    t1 = float(np.clip(2.7 * (880 / f) ** 0.4, 1.2, 3.6))
    n = secs(t1 * 1.1)
    x = modal(f * (1 + 0.0009 * rng.normal()), [
        (1, 1, t1, 0.9), (2.0, 0.13, t1 * 0.5, 1.7), (3.0, 0.05, t1 * 0.3), (4.02, 0.025, 0.4), (6.27, 0.07 * vel, 0.3)], n, 0.0008)
    x += 0.035 * puff(n, 3000, 8000, 0.006, rng) + modal(1, [(410, 0.03, 0.05), (780, 0.03, 0.04)], n)
    return fades(x, 0, 0.25) * vel


def glock(m, dur, vel, rng):
    f = hz(m)
    t1 = float(np.clip(2.2 * (1200 / f) ** 0.5, 0.9, 3.2))
    n = secs(t1 * 1.05)
    x = modal(f, [(1, 1, t1, 0.4), (2.756, 0.22 * (0.5 + vel), t1 * 0.35), (5.404, 0.08 * vel, 0.22), (8.93, 0.03 * vel, 0.09)], n, 0.0007)
    x += 0.04 * vel * puff(n, 2500, 7000, 0.008, rng)
    return fades(x, 0, 0.2) * vel


def toy_piano(m, dur, vel, rng):
    """Little metal rods and a wooden case, with the slight wrongness that makes it lovable."""
    f = hz(m) * (1 + 0.0016 * np.sin(m * 7.3))
    t1 = float(np.clip(1.25 * (523 / f) ** 0.45, 0.5, 1.8))
    n = secs(t1 * 1.1)
    x = modal(f, [(1, 1, t1, 0.8), (2.007, 0.30, t1 * 0.7, 1.3), (3.02, 0.13, t1 * 0.4), (4.17, 0.12 * vel, 0.3), (5.43, 0.12 * vel, 0.2),
                  (6.81, 0.05 * vel, 0.12), (8.9, 0.03 * vel, 0.07)], n, 0.0006)
    x += 0.10 * vel * puff(n, 500, 3200, 0.022, rng) + modal(1, [(330, 0.09 * vel, 0.05), (612, 0.06 * vel, 0.035)], n)
    return let_go(fades(x, 0, 0.15), max(dur, 0.18), 0.45) * vel


def marimba(m, dur, vel, rng):
    f = hz(m)
    t1 = float(np.clip(1.25 * (262 / f) ** 0.62, 0.32, 2.4))
    n = secs(t1 * 1.1)
    x = modal(f, [(1, 1, t1), (3.95, 0.20 * (0.4 + 0.8 * vel), 0.16 * (440 / f) ** 0.3), (9.3, 0.06 * vel, 0.045), (0.5, 0.03, 0.12)], n, 0.0022)
    x += 0.16 * vel * puff(n, 180, 1500, 0.02, rng)
    return fades(x, 0, 0.1) * vel


def vibes(m, dur, vel, rng):
    f = hz(m)
    n = secs(min(dur, 4) + 0.9)
    x = modal(f, [(1, 1, 4.0, 0.25), (4.0, 0.10 + 0.1 * vel, 1.0), (10.1, 0.03 * vel, 0.15)], n, 0.002)
    x *= 1 + 0.16 * np.sin(TAU * 4.7 * times(n) + rng.random() * 6)
    x += 0.05 * vel * puff(n, 300, 1800, 0.015, rng)
    return let_go(x, dur, 0.55) * vel


def gender(m, dur, vel, rng):
    """A gamelan-like metallophone: bronze bars in pairs, tuned a hair apart so they shimmer."""
    f = hz(m)
    t1 = float(np.clip(3.6 * (440 / f) ** 0.4, 1.8, 4.6))
    n = secs(t1 * 0.95)
    x = modal(f, [(1, 1, t1, 4.6), (2.0, 0.10, t1 * 0.6, 3.1), (2.74, 0.15 * (0.4 + vel), t1 * 0.35, 5.0), (5.35, 0.05 * vel, 0.4, 7.0)], n, 0.003)
    x += 0.07 * vel * puff(n, 250, 1600, 0.02, rng)
    return fades(x, 0, 0.4) * vel


def gong(m, dur, vel, rng):
    """After the great gong of a gamelan, which closes one cycle and opens the next. Struck with a soft, heavy beater.

    Its low note comes in slow waves, which players call ombak. Tuned to our scale, not to a real set.
    """
    n = secs(7.5)
    x = modal(hz(m), [(1, 1.0, 7.5, 1.3, 0.24), (2.0, 0.42, 5.2, 1.3, 0.24), (2.99, 0.10, 2.6, 1.9), (4.01, 0.07, 1.8), (5.2, 0.03, 0.9)], n, 0.030)
    return fades(x + 0.05 * vel * puff(n, 60, 420, 0.12, rng, 0.02), 0, 2.0) * vel


def bus_bell(f0=1174.66, seconds=4.2, vel=1.0, rng=None, tick=1.0):
    """The brass stop bell. Its second partial is a major tenth above the first, so one ding is a happy chord."""
    rng = rng or rng_for("bell")
    n = secs(seconds)
    x = modal(f0, [
        (0.5, 0.11, 2.4, 0.5, 0.2), (1.0, 1.0, 4.0, 0.75, 0.16), (2.0, 0.09, 1.9, 1.1, 0.25), (2.52, 0.36, 2.3, 1.3, 0.25), (3.0, 0.08, 1.3, 1.7, 0.25),
        (4.03, 0.15, 1.15, 2.3, 0.3), (5.04, 0.05, 0.65), (5.72, 0.06, 0.45, 4.0), (7.6, 0.03, 0.22), (9.9, 0.015, 0.10)], n, 0.0007)
    x += tick * (0.10 * puff(n, 2200, 6500, 0.007, rng) + 0.10 * puff(n, 300, 1400, 0.012, rng))
    return fades(x, 0, 0.8) * vel


def bell_note(m, dur, vel, rng):
    return bus_bell(hz(m), 4.2, vel, rng)


# ---------------------------------------------------------------- keyboards

def epiano(m, dur, vel, rng):
    """FM electric piano: a soft body whose bite depends on how hard you play, and a quick glassy tine."""
    f = hz(m)
    k = (m - 60) / 12
    n = secs(min(dur, 6) + 0.45)
    t = times(n)
    life = float(np.clip(5.2 * 2 ** (-0.6 * k), 1.4, 9))
    a = 0.4 * np.exp(-6.908 * t / (life * 0.35)) + 0.6 * np.exp(-6.908 * t / life)
    bite = (0.28 + 1.25 * vel ** 1.6) * 2 ** (-0.42 * max(k, -1.0)) * (0.42 + 0.58 * np.exp(-t / 0.32))
    w = TAU * f * t
    r = min(14, int(9000 / f))
    y = np.sin(w + bite * np.sin(w + 0.2)) + 0.45 * np.sin(w * 1.0009 + 0.55 * bite * np.sin(w * 1.0009))
    tine = (0.10 + 0.34 * vel) * np.exp(-t / 0.10)
    y += np.sin(w * 0.9996 + tine * np.sin(r * w)) * 0.5
    y = y * a / 1.95
    y += 0.10 * vel * (y * y - 0.3 * a * a)
    y = fades(y, 0.0025, 0)
    y += 0.05 * vel * puff(n, 150, 900, 0.02, rng)
    y = signal.sosfilt(sections([("hp", 28)]), y)
    return let_go(y, dur, 0.24) * (0.25 + 0.75 * vel)


@lru_cache(maxsize=1)
def _soundboard():
    r = rng_for("soundboard")
    f = np.geomspace(40, 12000, 90)
    return curve(list(zip(f, r.normal(0, 1.9, 90))))


def felt_piano(m, dur, vel, rng):
    """An upright piano with the felt down: warm, close, and you can hear the hammers."""
    f = hz(m)
    n = secs(min(dur, 7) + 0.5)
    t = times(n)
    stiff = 0.00022 * 2 ** ((m - 48) / 9.5)
    k = np.arange(1, 48)
    fk = k * f * np.sqrt(1 + stiff * k ** 2)
    k, fk = k[fk < 9000], fk[fk < 9000]
    soft = 520 + 1500 * vel ** 1.4 + 0.55 * f
    lev = k ** -0.55 * lowpass(soft, 2)(fk) * (0.25 + np.abs(np.sin(np.pi * k * 0.118))) * _soundboard()(fk)
    lev /= np.sqrt((lev ** 2).sum())
    life = 13.0 * 2 ** (-(m - 36) / 20)
    out = np.zeros((n, 2))
    side = float(np.clip((m - 62) / 60, -0.4, 0.4))
    for a, fr, j in zip(lev, fk, k):
        if a < 0.0006:
            continue
        t60 = life / (1 + max(0, fr - f) / 850)
        i = min(n, secs(t60 * 1.6))
        u = t[:i]
        e = np.float32(a) * (0.78 * fall(u, t60 * 0.42) + 0.22 * fall(u, t60 * 1.25))
        d = rng.normal(0.00016, 0.00006)
        p = rng.uniform(-0.5, 0.5) if j > 1 else 0.0
        s1, s2 = e * wave(fr * (1 - d) * u + p), e * wave(fr * (1 + d) * u + p + 0.05)
        out[:i, 0] += s1 * 0.62 + s2 * 0.38
        out[:i, 1] += s1 * 0.38 + s2 * 0.62
    out *= np.array([1 - 0.5 * side, 1 + 0.5 * side])
    fades(out, 0.0022, 0)
    thud = 0.055 * puff(n, 120, 1100, 0.05, rng) + modal(1, [(88, 0.05, 0.09), (143, 0.05, 0.08), (216, 0.02, 0.06)], n)
    out += (thud * (0.4 + 0.6 * vel))[:, None]
    i = secs(dur)
    if i < n:
        out[i:] *= np.exp(-6.908 / (0.30 * 2 ** (-(m - 60) / 30)) * times(n - i))[:, None]
    return (fades(out, 0, 0.02) * (0.12 + 0.88 * vel ** 1.25)).astype(np.float32)


# ---------------------------------------------------------------- held sounds

BODY_STR = curve([(60, -8), (200, 0), (280, 3), (400, 0), (500, 2.5), (800, -1), (1200, 0), (2000, -1), (2600, 0), (4000, -6), (8000, -18), (16000, -36)])
OOH = curve([(80, -4), (250, 0), (340, 4), (480, 0), (700, -8), (860, -3), (1000, -9), (1700, -26), (2500, -22), (3300, -30), (6000, -48), (16000, -70)])
AAH = curve([(80, -6), (300, -2), (650, 3), (800, 3), (1000, -1), (1180, 2), (1500, -9), (2200, -18), (2700, -13), (3400, -18), (6000, -40), (16000, -70)])


def ensemble(m, dur, vel, rng, shape, voices=6, detune=6.0, vib=9.0, attack=0.32, release=0.7, tilt=1.0, spread=0.8, swell=0.15, air=0.0):
    """Several players or singers on one note, each with their own tuning, vibrato and moment of starting.

    Held sounds have little above 10 kHz, so they are made at half the sample rate and doubled at the end.
    """
    sr = SR // 2
    n = int((dur + release * 1.1) * sr)
    f = hz(m)
    hop = 48
    tc = np.arange(n // hop + 2) * hop / sr
    x = np.arange(n, dtype=np.float32) / hop
    k = np.arange(len(tc))
    amps = harmonics(f, shape, tilt, top=10500.0)
    amps = amps / np.sqrt((amps ** 2).sum())
    out = np.zeros((n, 2), np.float32)
    for i in range(voices):
        rate, late = rng.uniform(4.7, 5.9), rng.uniform(0, 0.07)
        cents = rng.normal(0, detune) + 2.5 * drift(len(tc), 1200, rng)
        cents += vib * rng.uniform(0.6, 1.2) * np.sin(TAU * rate * tc + rng.random() * 6) * np.clip((tc - 0.25) / 0.6, 0, 1)
        ph = np.cumsum(np.interp(x, k, f * 2 ** (cents / 1200))) / sr + rng.random()
        up = np.clip((tc - late) / (attack * rng.uniform(0.85, 1.2)), 0, 1)
        e = np.sin(np.pi / 2 * up) ** 2 * (1 + swell * np.sin(np.pi * np.clip(tc / max(dur, 0.1), 0, 1)))
        e *= np.where(tc < dur, 1, np.exp(-np.maximum(tc - dur, 0) * 6.908 / release))
        side = spread * (2 * i / max(voices - 1, 1) - 1) * (1 if i % 2 else -1)
        out += pan(read(table(amps, rng), ph) * np.interp(x, k, e).astype(np.float32), side)
    if air:
        a = noise(n, curve([(500, -30), (1000, -6), (2000, 0), (4500, -10), (8000, -30)]), rng)  # half rate: reads an octave higher
        e = np.clip(tc / attack, 0, 1) * np.where(tc < dur, 1, np.exp(-np.maximum(tc - dur, 0) * 9))
        out += (air * a * np.interp(x, k, e))[:, None].astype(np.float32)
    out = signal.resample_poly(out, 2, 1, axis=0).astype(np.float32)
    return fades(out, 0.004, 0.03) * np.float32(vel / np.sqrt(voices))


def strings(m, dur, vel, rng, bright=1.0, attack=0.34, release=0.8):
    fc = (900 + 1700 * vel) * bright
    return ensemble(m, dur, vel, rng, lambda f: BODY_STR(f) * lowpass(fc, 1.3)(f), attack=attack, release=release, air=0.012)


def warm_pad(m, dur, vel, rng, fc=820.0, attack=0.9, release=1.6):
    x = ensemble(m, dur, vel, rng, lowpass(fc, 1.7), voices=5, detune=7, vib=2.5, attack=attack, release=release, tilt=1.05, spread=0.95, swell=0.25)
    return x


def ooh(m, dur, vel, rng, attack=0.45, release=0.9):
    return ensemble(m, dur, vel, rng, OOH, voices=7, detune=7, vib=16, attack=attack, release=release, tilt=0.75, spread=0.85, swell=0.25, air=0.02)


def aah(m, dur, vel, rng, attack=0.35, release=0.9):
    return ensemble(m, dur, vel, rng, AAH, voices=7, detune=7, vib=17, attack=attack, release=release, tilt=1.0, spread=0.85, swell=0.25, air=0.02)


def glass_pad(m, dur, vel, rng, attack=1.6, release=2.4):
    """Slowly glinting harmonics: each one swells and fades on its own."""
    f = hz(m)
    n = secs(dur + release)
    hop = 48
    tc = np.arange(n // hop + 2) * hop / SR
    x, k = np.arange(n, dtype=np.float32) / hop, np.arange(len(tc))
    e = np.sin(np.pi / 2 * np.clip(tc / attack, 0, 1)) ** 2 * np.where(tc < dur, 1, np.exp(-np.maximum(tc - dur, 0) * 5.5 / release))
    t = times(n)
    out = np.zeros((n, 2), np.float32)
    for h, a in ((1, 1.0), (2, 0.42), (3, 0.22), (4, 0.13), (5, 0.07), (6, 0.05), (8, 0.03)):
        if h * f > 7000:
            continue
        for side in (-0.75, 0.75):
            am = np.clip((0.72 if h > 1 else 0.9) + (0.28 if h > 1 else 0.1) * drift(len(tc), 350, rng), 0, 2) * e
            y = wave(h * f * (1 + rng.normal(0, 0.0007)) * t + rng.random()) * np.interp(x, k, am) * a
            out += pan(y, side * (0.5 + 0.12 * h))
    return fades(out, 0.004, 0.2) * np.float32(vel * 0.6)


def warm_bass(m, dur, vel, rng, attack=0.006, sag=1.7):
    """A round synth bass: mostly fundamental, with just enough edge for small speakers. sag: how fast long notes fade."""
    n = secs(dur + 0.12)
    t = times(n)
    c = hz(m) * t
    y = wave(c) + (0.34 * wave(2 * c + 0.06) + 0.20 * wave(3 * c) + 0.09 * wave(4 * c + 0.16) + 0.05 * wave(5 * c)) * (0.35 + 0.65 * np.exp(-t / 0.22)) * (0.5 + 0.7 * vel)
    y = y * (0.32 + 0.68 * np.exp(-t / sag))
    y = np.tanh(1.15 * y) / 1.1
    return let_go(fades(y, attack, 0), dur, 0.10) * vel


# ---------------------------------------------------------------- lines: one voice, a whole phrase

def phrases(notes, gap=0.30):
    """Split (start s, length s, midi, vel) notes into phrases wherever there is room to breathe."""
    out = []
    for x in sorted(notes):
        if out and x[0] - (out[-1][-1][0] + out[-1][-1][1]) < gap:
            out[-1].append(x)
        else:
            out.append([x])
    return out


def contour(ph, rng, glide=0.055, vib=(5.3, 16.0, 0.22), scoop=0.5, dip=0.45, attack=0.045, release=0.10, wander=4.0, swell=0.22):
    """The pitch (Hz) and level of a sung line, sample by sample. Returns (start s, pitch, level).

    dip: how far the sound drops when one joined note becomes the next. swell: how much a long note grows and
    then lets go.
    """
    t0 = ph[0][0]
    n = secs(ph[-1][0] + ph[-1][1] - t0 + release * 2.5)
    cr = 48
    t = np.arange(n // cr + 2) * cr / SR
    p, a = np.full(len(t), float(ph[0][2])), np.zeros(len(t))
    v = np.zeros(len(t))
    for i, (s, d, m, vel) in enumerate(ph):
        s -= t0
        if i:
            u = np.clip((t - s + glide * 0.35) / glide, 0, 1)
            p += (m - ph[i - 1][2]) * (u * u * (3 - 2 * u))
        else:
            p -= scoop * np.exp(-t / 0.035)
        end = s + d
        legato = i and s - (ph[i - 1][0] - t0 + ph[i - 1][1]) < 0.03
        up = np.clip((t - s) / attack, 0, 1)
        shape = np.sin(np.pi / 2 * up) * np.where(t < end, 1.0, np.exp(-np.maximum(t - end, 0) * 6.9 / release))
        if legato:
            shape = np.where(t < s, 0, np.maximum(shape, (1 - dip) * (t < end)))
        u = np.clip((t - s) / max(d, 0.05), 0, 1)
        shape *= 1 + swell * min(1.0, d / 0.9) * (np.sin(np.pi * u ** 0.75) - 0.75 * u)
        a = np.maximum(a * np.where(t >= s, np.exp(-np.maximum(t - s, 0) / 0.02), 1), shape * vel)
        if d > vib[2] + 0.1:
            on = np.clip((t - s - vib[2]) / 0.35, 0, 1) * (t < end + 0.05)
            v = np.maximum(v, on)
    p += vib[1] / 100 * v * np.sin(TAU * np.cumsum(vib[0] * (1 + 0.05 * drift(len(t), 1000, rng))) * cr / SR)
    p += wander / 100 * drift(len(t), 1200, rng)
    x = np.arange(n) / cr
    f = np.interp(x, np.arange(len(t)), hz(p))
    return t0, f, fades(np.interp(x, np.arange(len(t)), a), 0.004, 0.02)


def whistle(ph, rng):
    """Someone whistling on the top deck: a round tone with breath round its edges."""
    t0, f, a = contour(ph, rng, glide=0.065, vib=(5.4, 20.0, 0.24), scoop=0.7, dip=0.40, attack=0.05, release=0.11, wander=3.5, swell=0.26)
    n = len(f)
    w = TAU * np.cumsum(f) / SR
    a = a * (1 + 0.05 * drift(n, 7, rng))
    y = np.sin(w) + 0.05 * np.sin(2 * w + 0.7) + 0.018 * np.sin(3 * w)
    br = noise(n, lowpass(75, 1.5), rng) * np.cos(w) + noise(n, lowpass(75, 1.5), rng) * np.sin(w)
    air = noise(n, curve([(500, -30), (1500, -8), (3500, 0), (7000, -8), (14000, -26)]), rng)
    y = y * a + 0.055 * br * a ** 0.7 + 0.011 * air * a ** 0.6
    return t0, y


def soft_lead(ph, rng):
    """Warm mono synth with a hollow middle: half triangle, half rounded square."""
    t0, f, a = contour(ph, rng, glide=0.07, vib=(5.0, 13.0, 0.3), scoop=0.25, dip=0.25, attack=0.03, release=0.16, wander=2.0)
    ph1 = np.cumsum(f) / SR
    base = float(np.median(f))
    k = np.arange(1, 40)
    odd = np.where(k % 2, 1.0, 0.22)
    tab = table(k ** -1.35 * odd * lowpass(2300, 1.5)(k * base))
    dark = table(k ** -2.0 * odd * lowpass(1500, 1.5)(k * base))
    y1, y2 = read(tab, ph1), read(tab, ph1 * 1.0036 + 0.31)
    y = 0.80 * y1 + 0.13 * y2 + 0.30 * read(dark, ph1)
    return t0, y * a


def solo_string(ph, rng):
    """One warm bowed voice (between a viola and a cello), used sparingly."""
    t0, f, a = contour(ph, rng, glide=0.08, vib=(5.2, 17.0, 0.25), scoop=0.35, dip=0.22, attack=0.12, release=0.24, wander=3.0, swell=0.38)
    base = float(np.median(f))
    tab = table(harmonics(base, lambda x: BODY_STR(x) * lowpass(2100, 1.2)(x), 1.0), rng_for("bow"))
    dark = table(harmonics(base, lambda x: BODY_STR(x) * lowpass(900, 1.4)(x), 1.0), rng_for("bow"))
    c = np.cumsum(f) / SR
    b = np.clip(a, 0, 1)
    y = read(tab, c) * b + read(dark, c) * (1 - b)
    y += 0.012 * noise(len(y), curve([(400, -20), (2500, 0), (7000, -8), (15000, -30)]), rng)
    return t0, y * a


def dan_bau(ph, rng):
    """After the đàn bầu, Vietnam's one-stringed zither, whose player bends a slender rod to slide from note to note.

    It sounds only the harmonics of its string, so it's nearly a pure tone, and it leans into notes the way a voice does.
    Each note is plucked and then left to ring.
    """
    t0, f, _ = contour(ph, rng, glide=0.13, vib=(5.4, 26.0, 0.34), scoop=1.2, dip=0.0, attack=0.01, release=0.30, wander=3.0)
    n = len(f)
    t = times(n)
    a, lean, nails = np.zeros(n), np.zeros(n), np.zeros(n)
    for i, (s, d, m, vel) in enumerate(ph):
        u = t - (s - t0)
        on = u >= 0
        ring = vel * np.clip(u / 0.006, 0, 1) * (0.30 * np.exp(-np.maximum(u, 0) / 0.10) + 0.70 * np.exp(-np.maximum(u, 0) / 1.5)) * np.where(u < d, 1, np.exp(-np.maximum(u - d, 0) * 6.9 / 0.45))
        a = np.where(on, np.maximum(ring, a * np.exp(-np.maximum(u, 0) / 0.03)), a)
        if d > 1.2:  # the longer the note, the further it leans
            lean += on * -0.45 * np.exp(-np.maximum(u, 0) / 0.09)
        k = secs(s - t0) if s > t0 else 0
        x = 0.10 * vel * puff(secs(0.03), 900, 3600, 0.007, rng, 0.001)
        nails[k:k + len(x)] += x[:n - k]
    c = np.cumsum(f * 2 ** (lean / 12)) / SR
    b = np.clip(a, 0, 1)
    y = wave(c) + (0.05 + 0.34 * b) * wave(2 * c + 0.1) + (0.02 + 0.16 * b) * wave(3 * c + 0.2) + 0.07 * b * wave(4 * c) + 0.03 * b * wave(5 * c)
    return t0, y * a + nails


# ---------------------------------------------------------------- drums and small percussion

def kick(vel, rng, f=47.0, t60=0.34):
    n = secs(t60 * 1.3)
    t = times(n)
    w = TAU * np.cumsum(f + 62 * np.exp(-t / 0.021)) / SR
    y = np.sin(w) * np.exp(-6.908 / t60 * t)
    y = np.tanh(1.5 * y) / 1.3 + 0.10 * puff(n, 200, 1700, 0.012, rng)
    return fades(y, 0.0015, 0.03) * vel


def brush(vel, rng, f=188.0):
    """Wire brush on a snare: a soft slap with a sigh after it."""
    n = secs(0.34)
    t = times(n)
    x = noise(n, curve([(200, -18), (900, -3), (2200, 0), (5000, -5), (9000, -11), (16000, -26)]), rng)
    e = (1 - np.exp(-t / 0.0035)) * (0.72 * np.exp(-t / 0.030) + 0.28 * np.exp(-t / 0.085))
    y = 0.30 * x * e + modal(f * (1 + 0.02 * rng.normal()), [(1, 0.30, 0.13), (1.62, 0.15, 0.09), (2.3, 0.06, 0.06)], n, 0.002)
    return fades(y, 0, 0.05) * vel


def sweep(vel, rng, seconds=0.5, rise=0.45):
    """The circular swish of a brush."""
    n = secs(seconds)
    u = np.arange(n) / n
    e = np.where(u < rise, u / rise, (1 - u) / (1 - rise)) ** 1.4
    x = noise(n, curve([(400, -26), (1500, -7), (3500, 0), (7000, -6), (12000, -16), (18000, -34)]), rng)
    return fades(0.18 * x * e, 0.004, 0.02) * vel


def rim(vel, rng):
    n = secs(0.12)
    y = modal(1, [(478, 0.55, 0.055), (1130, 0.35, 0.035), (1690, 0.40, 0.03), (2480, 0.16, 0.02), (3900, 0.05, 0.01)], n, 0.0005)
    return fades(y + 0.12 * puff(n, 800, 4500, 0.006, rng), 0, 0.02) * vel


_HAT = (3170, 4250, 5110, 5930, 6790, 7710, 8630, 9550)


def hat(vel, rng, open_=0.0):
    n = secs(0.09 + 0.5 * open_)
    t = times(n)
    t60 = 0.055 + 0.45 * open_
    x = 0.7 * noise(n, curve([(2000, -40), (5000, -14), (8000, 0), (11000, -3), (16000, -14)]), rng)
    x = x + sum(np.sin(TAU * f * (1 + 0.004 * rng.normal()) * t + rng.random() * 6) for f in _HAT) * 0.16
    y = filt(x * np.exp(-6.908 / t60 * t), [("hp", 5200), ("lp", 12500, 0, 0.6)])
    return fades(0.4 * y, 0.0012, 0.015) * vel


def shaker(vel, rng, dur=0.075):
    n = secs(dur * 1.7)
    t = times(n)
    e = (t / dur) ** 1.3 * np.exp(-((t / dur) ** 2.6)) * 1.6
    x = noise(n, curve([(1500, -40), (3500, -13), (6200, 0), (9000, -3), (13000, -12), (18000, -28)]), rng)
    return fades(0.22 * x * e, 0.002, 0.015) * vel


def snap(vel, rng):
    n = secs(0.16)
    y = sum(np.roll(puff(n, 1100, 3400, 0.045, rng) * (np.arange(n) < n - secs(d)), secs(d)) * a for d, a in ((0, 0.35), (0.007, 0.55), (0.013, 1.0)))
    return fades(0.5 * y + modal(1, [(1480, 0.10, 0.05), (2100, 0.08, 0.04)], n), 0.0005, 0.03) * vel


def clap(vel, rng):
    """A few friends clapping, not a drum machine."""
    n = secs(0.26)
    y = np.zeros(n)
    for _ in range(6):
        d = secs(abs(rng.normal(0, 0.009)))
        y[d:] += (puff(n, rng.uniform(600, 900), rng.uniform(2300, 3600), 0.075, rng) * rng.uniform(0.5, 1))[:n - d]
    return fades(0.22 * y, 0.0005, 0.05) * vel


def tambourine(vel, rng, t60=0.16):
    n = secs(t60 * 1.6)
    y = np.zeros(n)
    for _ in range(4):
        d = secs(abs(rng.normal(0, 0.006)))
        parts = [(rng.uniform(4800, 11500), rng.uniform(0.2, 1), t60 * rng.uniform(0.4, 1)) for _ in range(7)]
        y[d:] += modal(1, parts, n)[:n - d]
    return fades(0.055 * y + 0.05 * puff(n, 4500, 11000, 0.05, rng), 0.001, 0.03) * vel


def triangle(vel, rng, t60=2.4):
    n = secs(t60 * 1.1)
    return fades(modal(1, [(2349, 0.10, t60, 1.0), (3950, 0.35, t60 * 0.8, 1.6), (5480, 0.28, t60 * 0.7), (7120, 0.22, t60 * 0.5, 2.2),
                           (9240, 0.12, t60 * 0.35), (11900, 0.06, t60 * 0.2)], n, 0.0008), 0, 0.3) * vel * 0.4


def block(vel, rng, f=880.0):
    """Woodblock, or the tick of something thinking."""
    n = secs(0.13)
    y = modal(f, [(1, 0.8, 0.075), (1.52, 0.3, 0.05), (2.61, 0.18, 0.03), (4.1, 0.05, 0.015)], n, 0.0009)
    return fades(y + 0.06 * puff(n, 900, 4000, 0.005, rng), 0, 0.02) * vel


def hand_drum(vel, rng, f=172.0, slap=False):
    """A frame drum in the family of the kompang: 'bung' in the middle, 'pak' at the rim."""
    if slap:
        n = secs(0.16)
        y = modal(f * 2.3, [(1, 0.35, 0.07), (1.7, 0.4, 0.05), (2.6, 0.3, 0.04), (3.9, 0.18, 0.03)], n, 0.0006) + 0.35 * puff(n, 900, 4200, 0.03, rng)
        return fades(y, 0, 0.03) * vel * 0.7
    n = secs(0.5)
    t = times(n)
    bend = 1 + 0.05 * np.exp(-t / 0.03)
    y = sum(a * np.sin(TAU * np.cumsum(f * r * bend) / SR) * np.exp(-6.908 / q * t) for r, a, q in
            ((1, 0.9, 0.36), (1.59, 0.30, 0.22), (2.14, 0.17, 0.16), (2.65, 0.08, 0.12), (3.5, 0.05, 0.08)))
    return fades(y + 0.12 * puff(n, 200, 1800, 0.02, rng), 0.0012, 0.05) * vel


def swell(vel, rng, seconds=2.25, tail=1.4):
    """A soft mallet roll on a cymbal, growing into the next section."""
    n = secs(seconds + tail)
    t = times(n)
    e = np.where(t < seconds, (t / seconds) ** 2.6, np.exp(-(t - seconds) * 6.908 / (tail * 1.3)))
    a = noise(n, curve([(500, -30), (1800, -10), (4500, -2), (7500, 0), (11000, -6), (17000, -24)]), rng)
    b = noise(n, curve([(500, -30), (1800, -10), (4500, -2), (7500, 0), (11000, -6), (17000, -24)]), rng)
    return fades(np.stack([a + 0.45 * b, a - 0.45 * b], 1) * (0.10 * e)[:, None], 0.01, 0.2).astype(np.float32) * np.float32(vel)


def boing(vel, rng, m=62):
    """A tiny springy bounce, for a smile."""
    n = secs(0.42)
    t = times(n)
    f = hz(m) * (1 + 0.22 * np.exp(-t / 0.10) * np.sin(TAU * 17 * t))
    w = TAU * np.cumsum(f) / SR
    y = (np.sin(w) + 0.25 * np.sin(2 * w) + 0.1 * np.sin(3 * w)) * np.exp(-6.908 / 0.40 * t)
    return fades(y, 0.002, 0.04) * vel * 0.6
