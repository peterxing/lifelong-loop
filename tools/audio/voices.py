"""Wordless speech, made with a small model of a voice.

A buzzing source (the vocal folds) goes through five moving resonances (the throat, mouth and lips).
Moving the resonances the way a tongue does gives syllables like "no", "wa" and "mm", so the characters
sound like friendly people murmuring in the next room and never like beeps. Nobody's voice was recorded.
"""
from functools import lru_cache

import numpy as np
from scipy import signal

from dsp import SR, curve, db, drift, fades, filt, noise, rng_for, secs, times
from instruments import hz, lowpass, read, table, wave

# Resonances of an adult man's mouth, in Hz. Other people are scaled from these.
VOWELS = {"a": (740, 1180, 2550), "e": (480, 1850, 2550), "i": (300, 2200, 2900), "o": (480, 900, 2450), "u": (340, 900, 2300), "uh": (560, 1300, 2500),
          "m": (260, 950, 2250)}
WIDTHS = (75, 100, 150, 230, 320)
# How each consonant starts: resonances, seconds held, seconds to move into the vowel, level while held
ONSETS = {"": (None, 0.0, 0.02, 0.0), "b": ((250, 780, 2250), 0.022, 0.035, 0.25), "d": ((260, 1650, 2650), 0.018, 0.035, 0.25), "g": ((260, 1950, 2350), 0.020, 0.040, 0.25),
          "m": ((255, 980, 2250), 0.045, 0.030, 0.50), "n": ((260, 1550, 2500), 0.042, 0.030, 0.50), "l": ((370, 1100, 2700), 0.036, 0.040, 0.55),
          "w": ((310, 680, 2250), 0.016, 0.070, 0.60), "y": ((290, 2150, 2900), 0.016, 0.070, 0.60), "h": (None, 0.040, 0.03, 0.0)}

WHO = {  # pitch, size of the mouth, breathiness, brightness, syllable length, liveliness (semitones), unsteadiness
    "child": dict(f0=292, tract=1.34, breath=0.050, bright=2500, length=(0.125, 0.170), lively=1.35, shake=0.0),
    "teen": dict(f0=184, tract=1.12, breath=0.035, bright=2200, length=(0.105, 0.145), lively=0.95, shake=0.0),
    "woman": dict(f0=212, tract=1.16, breath=0.042, bright=1900, length=(0.125, 0.170), lively=1.10, shake=0.0),
    "man": dict(f0=113, tract=1.00, breath=0.030, bright=1650, length=(0.125, 0.175), lively=0.95, shake=0.0),
    "elder": dict(f0=156, tract=1.07, breath=0.085, bright=1250, length=(0.165, 0.225), lively=0.90, shake=0.016),
}

# Twelve little syllables with their tunes (semitones at the start, middle and end)
SYLLABLES = [("n", "o", (1.0, 0.0, -2.0)), ("b", "a", (0.0, 1.5, 0.0)), ("m", "i", (-1.0, 0.5, 2.5)), ("w", "a", (-1.5, 1.0, 0.0)), ("l", "a", (0.5, 1.0, -1.0)),
             ("y", "e", (0.0, 2.0, 1.0)), ("d", "u", (1.0, 0.5, -1.0)), ("m", "m", (0.0, 1.0, 1.5)), ("h", "a", (2.0, 1.0, -1.5)), ("n", "e", (-0.5, 0.5, 3.0)),
             ("w", "o", (0.0, -1.0, -2.5)), ("y", "o", (-1.0, 2.0, 0.5))]


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def say(who, onset, vowel, tune, seconds, rng, to=None, effort=0.5, f0=None):
    """One syllable. to: a second vowel to slide to. effort: 0 is a mumble, 1 is a shout."""
    p = WHO[who]
    hop = 48
    n = secs(seconds + 0.02)
    tc = np.arange(n // hop + 2) * hop / SR
    k = np.arange(len(tc))
    x = np.arange(n) / hop
    # pitch
    u = np.clip(tc / seconds, 0, 1)
    st = np.interp(u, (0, 0.45, 1), tune) * p["lively"] + 0.12 * drift(len(tc), 900, rng)
    f = (f0 or p["f0"]) * 2 ** (st / 12) * (1 + p["shake"] * np.sin(2 * np.pi * 5.6 * tc + rng.random() * 6))
    # mouth: from the consonant into the vowel, and perhaps on to another vowel
    v1 = np.array(VOWELS[vowel], float)
    start, held, moving, soft = ONSETS[onset]
    v0 = np.array(start, float) if start else v1
    g = _smooth((tc - held) / moving)[:, None]
    form = v0 * (1 - g) + v1 * g
    if to:
        g2 = _smooth((tc - 0.40 * seconds) / (0.45 * seconds))[:, None]
        form = form * (1 - g2) + np.array(VOWELS[to], float) * g2
    form = np.column_stack([form, np.full(len(tc), 3450.0), np.full(len(tc), 4400.0)]) * p["tract"]
    form[:, 0] = np.maximum(form[:, 0], 1.05 * f)  # singers and children open up when the pitch passes the first resonance
    # loudness: a quick start, a soft end
    a = soft + (1 - soft) * _smooth((tc - held) / 0.022)
    a = a * _smooth(tc / 0.014) * _smooth((seconds - tc) / min(0.060, seconds * 0.45)) * (1 - 0.25 * u)
    if vowel == "m":
        a *= 0.8
    # the source: a buzz that gets brighter with effort, and breath that comes in puffs with it
    top = float(f.max())
    h = np.arange(1, int(15000 / top) + 1)
    buzz = table(h ** -0.9 * lowpass(p["bright"] * (0.7 + 0.9 * effort), 1.0)(h * f.mean()))
    phase = np.cumsum(np.interp(x, k, f)) / SR
    voice = read(buzz, phase)
    air = noise(n, curve([(300, -14), (1200, -4), (3500, 0), (7000, -6), (14000, -20)]), rng) * (0.55 + 0.45 * wave(phase))
    hiss = np.zeros(len(tc))
    if onset == "h":
        voiced = _smooth((tc - held * 0.6) / 0.03)
        hiss = 5.5 * (1 - voiced) * _smooth(tc / 0.02)
        a = np.maximum(a, 0.0) * voiced
    if onset in ("d", "g"):
        hiss += 2.2 * np.exp(-((tc - held) / 0.005) ** 2)
    src = voice * np.interp(x, k, a) + p["breath"] * air * np.interp(x, k, a + hiss) * 2.2
    # the resonances, updated a thousand times a second
    zi = [np.zeros(2) for _ in range(5)]
    y = np.empty(n)
    for b in range(0, n, hop):
        seg = src[b:b + hop]
        for j in range(5):
            r = np.exp(-np.pi * WIDTHS[j] * p["tract"] / SR)
            c1, c2 = 2 * r * np.cos(2 * np.pi * form[b // hop, j] / SR), -r * r
            seg, zi[j] = signal.lfilter([1 - c1 - c2], [1, -c1, -c2], seg, zi=zi[j])
        y[b:b + hop] = seg
    y = filt(y, [("hp", 0.6 * p["f0"]), ("lp", 5600, 0, 0.6), ("high", 2600, -2.5)])
    y = np.tanh(1.2 * y / (np.abs(y).max() + 1e-9))
    return fades(y, 0.002, 0.012)


def blip(who, i):
    """One of the twelve syllables in one of the five voices."""
    rng = rng_for("blip", who, i)
    onset, vowel, tune = SYLLABLES[i]
    lo, hi = WHO[who]["length"]
    return say(who, onset, vowel, tune, float(rng.uniform(lo, hi)), rng, effort=0.45)


def kaki(i):
    """Kaki the robot: small round chirps with a hint of a mouth, always on notes from the theme's scale."""
    rng = rng_for("kaki", i)
    A5, B5, D6, E6, F6, A6 = 81, 83, 86, 88, 90, 93
    paths = [(D6, F6), (A5, D6, D6), (F6, D6), (B5, E6), (D6, A6), (E6, D6, F6), (A5, B5, D6), (F6, F6, A6), (D6, B5), (A5, F6), (E6, B5, E6), (D6, E6, F6)]
    path = paths[i]
    step = float(rng.uniform(0.050, 0.066))
    n = secs(step * len(path) + 0.075)
    t = times(n)
    m = np.interp(t, (np.arange(len(path)) + 0.45) * step, path)
    m = signal.filtfilt(*signal.butter(1, 40 / (SR / 2)), m)
    ph = np.cumsum(hz(m - 12)) / SR
    a = np.zeros(n)
    for j in range(len(path)):
        u = t - j * step
        a = np.maximum(a, _smooth(u / 0.007) * np.exp(-np.maximum(u, 0) / 0.050) * (u >= 0))
    body = np.sin(2 * np.pi * ph + 0.75 * np.sin(2 * np.pi * 2 * ph) * np.exp(-t / 0.09)) + 0.30 * np.sin(4 * np.pi * ph) + 0.10 * np.sin(6 * np.pi * ph)
    body *= 1 + 0.18 * np.sin(2 * np.pi * 47 * t)
    y = filt(body * a, [("peak", 900 + 90 * (i % 5), 5, 1.2), ("lp", 4200, 0, 0.6), ("hp", 250)])
    return fades(y, 0.002, 0.03)


# ---------------------------------------------------------------- crowds

@lru_cache(maxsize=8)
def _bank(kind):
    """A drawer of syllables to build crowds from: (sound, seconds) pairs."""
    rng = rng_for("bank", kind)
    people = {"children": ("child",) * 5 + ("teen",), "adults": ("man", "woman", "man", "woman", "elder", "teen"), "students": ("teen", "teen", "woman", "man")}[kind]
    out = []
    for i in range(54):
        who = people[i % len(people)]
        onset = str(rng.choice(["", "b", "d", "g", "m", "n", "l", "w", "y", "h"]))
        vowel = str(rng.choice(["a", "e", "i", "o", "u", "uh"]))
        tune = tuple(rng.uniform(-2, 2.5, 3))
        f0 = WHO[who]["f0"] * 2 ** (rng.normal(0, 2.0) / 12)
        out.append(say(who, onset, vowel, tune, float(rng.uniform(0.09, 0.21)), rng, effort=float(rng.uniform(0.3, 0.8)), f0=f0).astype(np.float32))
    return out


def murmur(n, talkers, kind, rng, loop=True, rate=4.6, talk=0.62):
    """A roomful of people talking, too far off to make out a word. Stereo, unit RMS or so."""
    from dsp import pan, put
    bank, out = _bank(kind), np.zeros((n, 2), np.float32)
    for _ in range(talkers):
        place, level = rng.uniform(-0.8, 0.8), db(rng.uniform(-9, 0))
        mine = rng.choice(len(bank), 14, replace=False)
        t = float(rng.uniform(0, 2))
        while t < n / SR:
            for _ in range(int(rng.integers(3, 13))):  # one remark
                x = bank[int(rng.choice(mine))] * float(level * rng.uniform(0.55, 1))
                put(out, t * SR, pan(x, place), loop)
                t += 1 / rate * rng.uniform(0.65, 1.45)
            t += rng.exponential(1 / rate * 8 * (1 - talk) / talk) + 0.25
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-9)


def cheer(rng, people=9, seconds=1.7):
    """A handful of friends: yay!"""
    n = secs(seconds + 0.4)
    out = np.zeros(n)
    for i in range(people):
        who = ("child", "teen", "woman", "man", "child", "teen", "elder", "woman", "man")[i % 9]
        d = float(rng.uniform(0.75, 1.25))
        up = rng.uniform(2, 5)
        x = say(who, *(("y", "e") if i % 3 else ("w", "u")), (up - 2, up + 1.5, up - 3), d, rng, to="i" if i % 3 else "u", effort=0.85, f0=WHO[who]["f0"] * 1.35)
        s = secs(abs(rng.normal(0.03, 0.05)))
        out[s:s + len(x)] += x[:n - s] * rng.uniform(0.6, 1)
    return out
