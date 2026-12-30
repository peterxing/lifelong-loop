"""The score tools, and the two tunes that the whole of Lifelong Loop is made from.

THE LOOP (the main theme). Each phrase sets out from home, D, in the same way. The first time round it
reaches up a fifth, the next time a sixth, the third time a whole octave: the same person, going a little
further each time. Then one small drop brings it back. Its last note, D, is also the first note of the
next time round, so the tune never quite stops: it only comes home and sets off again.

AWAY (the second tune) is the other half of the journey: long notes that start high up and walk down.

Notes are tuples of (beat, length in beats, midi number, velocity). Beats count from 0 at the first bar.
"""
import itertools
import os
import re
import time

import numpy as np

from dsp import SR, balance_eq, balance_gains, chorus, convolve, db, echo, eq, glue, loudness, make_ir, master, memory_mb, pan, put, ringing, rng_for, secs, still_start, tape, true_peak_db, write

_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def midi(name):
    m = re.fullmatch(r"([A-G])([#b]*)(-?\d)", name)
    return _STEP[m[1]] + m[2].count("#") - m[2].count("b") + 12 * (int(m[3]) + 1)


def spell(m):
    return f"{NAMES[m % 12]}{m // 12 - 1}"


def parse(text, start=0.0, vel=0.8, bar=4.0):
    """Read notes like 'D5:.5 E5:.5 | F#5:1.5*0.9 r:1 | A4+D5:2'. '~:1' holds the last note on. Bar lines are checked."""
    out, beat, dur, last = [], float(start), 1.0, 0
    for tok in text.split():
        if tok == "|":
            if abs(beat / bar - round(beat / bar)) > 1e-6:
                raise ValueError(f"bar line at beat {beat} in: {text[:70]}")
            continue
        tok, _, v = tok.partition("*")
        name, _, d = tok.partition(":")
        dur = float(d) if d else dur
        if name == "~":
            out[-last:] = [(b, x + dur, m, w) for b, x, m, w in out[-last:]]
        elif name != "r":
            new = [(beat, dur, midi(p), vel * float(v or 1)) for p in name.split("+")]
            out, last = out + new, len(new)
        beat += dur
    return out


THEME = ("D5:.5 E5:.5 | F#5:1.5 E5:.5 D5:1 A5:1 | G5:1.5 F#5:.5 E5:1 D5:.5 E5:.5 | F#5:1.5 E5:.5 D5:1 B5:1 | A5:1.5 G5:.5 F#5:1 D5:.5 E5:.5 | "
         "F#5:1.5 E5:.5 D5:1 D6:1 | B5:1.5 A5:.5 F#5:1 E5:.5 F#5:.5 | G5:1.5 F#5:.5 E5:1 B4:1 | C#5:1.5 E5:.5 D5:2")
AWAY = ("B5:2 A5:1 F#5:1 | E5:3 r:1 | A5:2 F#5:1 E5:1 | D5:3 r:1 | G5:2 F#5:1 D5:1 | E5:2 D5:1 Bb4:1 | A4:1 D5:1 F#5:1 A5:1 | E5:3 r:1")


def theme(at=0.0, semis=0, vel=0.8, pickup=True, joined=False):
    """The main theme with its first full bar at beat `at`. joined: its last note becomes the next pickup."""
    n = parse(THEME, -1.0, vel)
    if not pickup:
        n = n[2:]
    if joined:
        b, d, m, v = n[-1]
        n[-1] = (b, 1.5, m, v)
        n.append((31.5, 0.5, midi("E5"), vel * 0.85))
    return move(n, at, semis)


def away(at=0.0, semis=0, vel=0.8):
    return move(parse(AWAY, 0, vel), at, semis)


# ---------------------------------------------------------------- shaping notes

def move(notes, beats=0.0, semis=0, vel=1.0, dur=1.0):
    return [(b + beats, d * dur, m + semis, v * vel, *r) for b, d, m, v, *r in notes]


def cut(notes, a, b):
    return [n for n in notes if a <= n[0] < b]


def swing(notes, amount=0.58, grid=0.5):
    """Lean the off-beats later. amount 0.5 is straight, 0.667 is a full triplet."""
    cell = 2 * grid

    def warp(b):
        k = np.floor(b / cell + 1e-9)
        p = b / cell - k
        return float((k + (p / 0.5 * amount if p < 0.5 else amount + (p - 0.5) / 0.5 * (1 - amount))) * cell)

    return [(warp(n[0]), max(0.05, warp(n[0] + n[1]) - warp(n[0])), *n[2:]) for n in notes]


def lengths(notes, k):
    """Play shorter or longer without moving anything."""
    return [(n[0], n[1] * k, *n[2:]) for n in notes]


def arc(notes, points):
    """Shape loudness over time through (beat, gain) points."""
    b, g = zip(*points)
    return [(n[0], n[1], n[2], float(n[3] * np.interp(n[0], b, g)), *n[4:]) for n in notes]


def express(notes, amount=1.0, bar=4.0, phrase=8.0):
    """Shape a tune as a player would: louder as it climbs and on strong beats, softer on pickups and phrase endings.

    Use it before swing, while the notes are still on the grid.
    """
    if not notes:
        return notes
    middle = np.average([n[2] for n in notes], weights=[n[1] for n in notes])
    out = []
    for b, d, m, v, *rest in notes:
        at = b % bar
        g = 0.015 * (m - middle) + (0.07 if at < 0.01 else 0.02 if abs(at - 2) < 0.01 else 0.0 if abs(at - round(at)) < 0.01 else -0.07)
        u = ((b + 1) % phrase) / phrase  # a phrase begins with its pickup, a beat early
        g += 0.10 * np.sin(np.pi * u) - 0.05 - (0.05 if u > 0.8 else 0.0)
        out.append((b, d, m, float(np.clip(v * (1 + amount * g), 0.15, 1.0)), *rest))
    return out


def graces(notes, key="D", quick=0.12):
    """Flick up into the big leaps from the scale step below, as whistlers and pianists do."""
    scale = {(midi(key + "0") + i) % 12 for i in (0, 2, 4, 5, 7, 9, 11)}
    out = []
    for a, b in zip([None] + notes[:-1], notes):
        if a and b[2] - a[2] >= 7 and b[1] >= 0.75 and b[0] - a[0] >= 0.4:
            step = b[2] - 1 if (b[2] - 1) % 12 in scale else b[2] - 2
            t = b[0] - quick
            out[-1] = (a[0], min(a[1], t - a[0]), *a[2:])
            out.append((t, quick, step, b[3] * 0.72))
        out.append(b)
    return out


# ---------------------------------------------------------------- harmony

QUALITY = {
    "": (0, 4, 7), "m": (0, 3, 7), "add9": (0, 4, 7, 14), "madd9": (0, 3, 7, 14), "6": (0, 4, 7, 9), "69": (0, 4, 7, 9, 14), "maj7": (0, 4, 7, 11), "maj9": (0, 4, 7, 11, 14),
    "maj7#11": (0, 4, 7, 11, 18), "maj9#11": (0, 4, 7, 11, 14, 18), "add#11": (0, 4, 7, 18), "m7": (0, 3, 7, 10), "m9": (0, 3, 7, 10, 14), "m11": (0, 3, 7, 10, 14, 17), "m6": (0, 3, 7, 9), "m69": (0, 3, 7, 9, 14),
    "mM7": (0, 3, 7, 11), "7": (0, 4, 7, 10), "9": (0, 4, 7, 10, 14), "13": (0, 4, 7, 10, 14, 21), "7b9": (0, 4, 7, 10, 13), "7b13": (0, 4, 10, 20), "9#11": (0, 4, 7, 10, 14, 18),
    "7sus4": (0, 5, 7, 10), "9sus4": (0, 5, 7, 10, 14), "13sus4": (0, 5, 7, 10, 14, 21), "sus2": (0, 2, 7), "sus4": (0, 5, 7), "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9), "5": (0, 7),
}


def chord(name):
    """'Bm7/A' -> (pitch classes with the root first, bass, notes a voicing must have, colours it would like)."""
    top, _, low = name.partition("/")
    m = re.fullmatch(r"([A-G][#b]?)(.*)", top)
    root = midi(m[1] + "0") % 12
    iv = QUALITY[m[2]]
    pcs = [(root + i) % 12 for i in iv]
    bass = midi(low + "0") % 12 if low else root
    return pcs, bass, {(root + i) % 12 for i in iv if i in (2, 3, 4, 5, 6, 9, 10, 11)}, {(root + i) % 12 for i in iv if i > 12}


def progression(text, start=0.0, bar=4.0):
    """'Dadd9 | A7/C# | Em9 A7' -> [(beat, length, name)], bars split evenly between their chords."""
    out, b = [], float(start)
    for cell in text.split("|"):
        names = cell.split()
        out += [(b + i * bar / len(names), bar / len(names), c) for i, c in enumerate(names)]
        b += bar
    return out


def voice(prog, n=4, lo=53, hi=74, centre=None, loop=False, tune=()):
    """Choose a voicing for every chord so that each voice moves as little as it can (best path through all of them).

    tune: melodies to listen to. A chord note a semitone or a minor ninth under a held melody note sounds
    sour, so colours such as the ninth are left out wherever the tune sits right on top of them.
    """
    centre = centre or (lo + hi) / 2
    options = []
    for beat, length, name in prog:
        pcs, bass, must, want = chord(name)
        above = {}
        for b, d, m, *_ in tune:
            both = min(b + d, beat + length) - max(b, beat)
            if both >= 0.75:
                above[m] = max(above.get(m, 0), both)
        found = []
        pool = [m for m in range(lo, hi + 1) if m % 12 in pcs]
        for size in (n, n - 1):
            for v in itertools.combinations(pool, size):
                have = {m % 12 for m in v}
                if not must <= have and len(must) <= size:
                    continue
                gaps = np.diff(v)
                c = 0.16 * abs(np.mean(v) - centre) * size + 3.0 * (len(v) - len(have)) + 2.5 * (n - size) + 1.4 * len(want - have)
                c += sum(7.0 if v[i] < 62 or i == len(gaps) - 1 else 4.0 for i, g in enumerate(gaps) if g == 1)
                c += sum(3.0 for i, g in enumerate(gaps) if g == 2 and v[i] < 55) + sum(1.2 * (g - 7) for g in gaps if g > 7)
                c += sum(6.0 for i in range(size) for j in range(i + 1, size) if v[j] - v[i] == 13)
                c += 0.6 * (pcs[0] in have and bass == pcs[0] and len(pcs) > 3)
                c += sum(5.0 + 1.5 * d for m, d in above.items() for x in v if m - x in (1, 13, -1, -13))
                c += sum(0.8 for m in above for x in v if x > m)
                found.append((c, v))
            if found:
                break
        found.sort()
        options.append(found[:70])

    def step(a, b):
        if len(a) != len(b):
            a, b = (a, b) if len(a) < len(b) else (b, a)
            return 1.0 + 0.6 * sum(min(abs(x - y) for y in a) for x in b)
        d = [abs(x - y) for x, y in zip(a, b)]
        return 0.6 * sum(d) + 0.8 * max(0, d[-1] - 4) + 0.5 * max(0, max(d) - 5)

    best = None
    for first in (options[0][:12] if loop else [None]):
        row = [(c, [v]) for c, v in ([first] if first else options[0])]
        for opts in options[1:]:
            row = [min(((c0 + c + step(path[-1], v), path + [v]) for c0, path in row), key=lambda x: x[0]) for c, v in opts]
        for c, path in row:
            c += step(path[-1], path[0]) if loop else 0
            if best is None or c < best[0]:
                best = (c, path)
    return best[1]


def comp(prog, voicings, pattern, every=4.0, vel=0.5):
    """Play chords in a rhythm. pattern: (beat, length, level[, which voices]) repeating every `every` beats.

    A negative beat is a push: the chord arrives early, just before the bar it belongs to.
    """
    out = []
    for (b, d, _), v in zip(prog, voicings):
        k = np.floor(b / every)
        while k * every < b + d:
            for p in pattern:
                home = k * every + max(p[0], 0.0)
                if b - 1e-6 <= home < b + d - 1e-6:
                    who = [v[i] for i in p[3] if -len(v) <= i < len(v)] if len(p) > 3 else v
                    out += [(k * every + p[0], min(p[1], b + d - (k * every + p[0])), m, vel * p[2]) for m in dict.fromkeys(who)]
            k += 1
    return out


def strum(prog, voicings, pattern, every=4.0, vel=0.5, spread=0.022):
    """Guitar strums. pattern: (beat, length, level, 'D' or 'U'). Down goes low to high; up catches the top strings."""
    out = []
    for (b, d, _), v in zip(prog, voicings):
        k = np.floor(b / every)
        while k * every < b + d:
            for at, dur, lev, way in pattern:
                t = k * every + at
                if b - 1e-6 <= t < b + d - 1e-6:
                    strings = list(v) if way == "D" else list(v)[::-1][:3]
                    out += [(t + i * spread, min(dur, b + d - t), m, vel * lev * (1 - 0.06 * i)) for i, m in enumerate(strings)]
            k += 1
    return out


def roll(notes, beats=0.03):
    """Spread notes that start together from the bottom up, as a pianist's hand does."""
    out, group = [], {}
    for n in notes:
        group.setdefault(round(n[0], 3), []).append(n)
    for g in group.values():
        out += [(n[0] + i * beats, *n[1:]) for i, n in enumerate(sorted(g, key=lambda n: n[2]))]
    return out


def hold(prog, voicings, vel=0.5, overlap=0.0):
    """Long chords. A voice that has the same note in the next chord simply keeps holding it."""
    out, ringing = [], {}
    for (b, d, _), v in zip(prog, voicings):
        for m in list(ringing):
            if m not in v or abs(ringing[m][0] + ringing[m][1] - b) > 1e-6:
                s, n = ringing.pop(m)
                out.append((s, n + overlap, m, vel))
        for m in v:
            if m in ringing:
                ringing[m][1] += d
            else:
                ringing[m] = [b, d]
    return sorted(out + [(s, n + overlap, m, vel) for m, (s, n) in ringing.items()])


def arpeggio(prog, voicings, order, step=0.5, dur=None, vel=0.5, extra=0):
    """Break chords up. order: indexes into the voicing; 4 and up wrap round an octave higher; None is a rest."""
    out = []
    for (b, d, _), v in zip(prog, voicings):
        for i in range(int(round(d / step))):
            t = b + i * step
            k = order[int(round(t / step)) % len(order)]
            if k is not None:
                out.append((t, dur or step, v[k % len(v)] + 12 * (k // len(v)) + extra, vel))
    return out


# ---------------------------------------------------------------- the mixing desk

class Song:
    """A piece of music being built up track by track. Loops are circles; see dsp.py."""

    def __init__(self, name, bpm, bars, beats=4, loop=True, tail=0.0, room=None, tempo=None, seconds=None, rubato=()):
        self.name, self.bpm, self.loop, self.beats = name, bpm, loop, beats
        self.tempo = tempo  # optional [(beat, bpm)] for pieces that slow down
        self.rubato = rubato  # [(from beat, to beat, depth)]: two-bar phrases that hurry a little and then wait
        if tempo:
            grid = np.arange(0, bars * beats + 64, 1 / 64)
            b, v = zip(*tempo)
            self._sec = np.concatenate([[0], np.cumsum(60 / np.interp(grid, b, v) / 64)])[:-1]
            self._grid = grid
        self.n = secs(seconds) if seconds else int(round(self.at(bars * beats) * SR)) + (secs(tail) if tail else 0)
        self.dry = np.zeros((self.n, 2), np.float32)
        self.send = np.zeros((self.n, 2), np.float32)
        self.room = make_ir(**(room or {}), seed=name)
        self.room *= np.float32(db(2.0 - ringing(self.room)))  # so a send of -12 puts the room 10 dB behind a held note
        self.tracks, self.score = [], []
        self.clock = time.perf_counter()

    def at(self, beat):
        """Beats to seconds."""
        for a, b, depth in self.rubato:
            if a <= beat < b:
                beat = beat + depth * 8 / (2 * np.pi) * np.sin(2 * np.pi * (beat - a) / 8)
        if self.tempo:
            return float(np.interp(beat, self._grid, self._sec)) if beat >= 0 else beat * 60 / self.tempo[0][1]
        return beat * 60.0 / self.bpm

    def play(self, inst, notes, ms=6.0, late=0.0, loose=0.07, where=0.0, spread=0.0, variants=3, **kw):
        """Play notes on an instrument with human timing. where: pan. spread: pan by pitch."""
        label = inst.__name__
        self.score.append((label, [n[:4] for n in notes]))
        r = rng_for(self.name, label, len(self.tracks))
        buf = np.zeros((self.n, 2), np.float32)
        store = {}
        for i, (b, d, m, v, *_) in enumerate(sorted(notes)):
            t0 = self.at(b)
            dur = self.at(b + d) - t0
            v = float(np.clip(v * (1 + loose * np.clip(r.normal(), -2, 2)), 0.05, 1.0))
            t = t0 + (late + ms * float(np.clip(r.normal(), -2, 2))) / 1000
            key = (m, round(dur, 2), round(v * 14), i % variants)
            if key not in store:
                if len(store) > 260:
                    store.clear()
                x = inst(m, max(key[1], 0.03), max(key[2], 1) / 14, rng_for(label, *key), **kw)
                p = np.clip(where + spread * (m - 66) / 24, -0.9, 0.9)
                store[key] = pan(x, p) if x.ndim == 1 else (x * np.array([1 - max(0, p) * 0.8, 1 + min(0, p) * 0.8], np.float32)).astype(np.float32)
            put(buf, (t if self.loop else max(t, 0.004)) * SR, store[key], self.loop)
        return buf

    def sing(self, voice_, notes, ms=8.0, late=0.0, loose=0.05, where=0.0, gap=0.3):
        """Play a melody on a sliding, breathing voice, a phrase at a time."""
        from instruments import phrases
        self.score.append((voice_.__name__, [n[:4] for n in notes]))
        r = rng_for(self.name, voice_.__name__, len(self.tracks))
        buf = np.zeros((self.n, 2), np.float32)
        sec = []
        for b, d, m, v, *_ in sorted(notes):
            t = self.at(b) + (late + ms * float(np.clip(r.normal(), -2, 2))) / 1000
            sec.append((t, self.at(b + d) - self.at(b), m, float(np.clip(v * (1 + loose * r.normal()), 0.1, 1))))
        for i in range(len(sec) - 1):  # keep joined notes joined after the timing has moved
            t, d, m, v = sec[i]
            nxt = sec[i + 1][0]
            if abs(nxt - (t + d)) < 0.06 or t + d > nxt:
                sec[i] = (t, max(0.05, nxt - t), m, v)
        for ph in phrases(sec, gap):
            t0, x = voice_(ph, r)
            put(buf, (t0 if self.loop else max(t0, 0.004)) * SR, pan(x, where), self.loop)
        return buf

    def hits(self, fn, pattern, ms=5.0, late=0.0, loose=0.09, where=0.0, variants=5, **kw):
        """Drums. pattern: (beat, velocity) pairs."""
        r = rng_for(self.name, fn.__name__, len(self.tracks))
        buf = np.zeros((self.n, 2), np.float32)
        store = {}
        for i, (b, v) in enumerate(sorted(pattern)):
            v = float(np.clip(v * (1 + loose * np.clip(r.normal(), -2, 2)), 0.02, 1.0))
            key = (round(v * 12), i % variants)
            if key not in store:
                x = fn(max(key[0], 0.5) / 12, rng_for(fn.__name__, *key, *kw.values()), **kw)
                store[key] = pan(x, where) if x.ndim == 1 else x
            put(buf, self.at(b) * SR + (late + ms * float(np.clip(r.normal(), -2, 2))) / 1000 * SR, store[key], self.loop)
        return buf

    def add(self, label, buf, lufs, send=-14.0, bands=(), cho=0.0, sat=0.0, delay=None, tremolo=None):
        """Put a finished track in the mix at a loudness we choose. That is how a mix is balanced without ears."""
        buf = eq(buf, [("hp", 30)] + list(bands), self.loop)
        if sat:
            top = float(np.abs(buf).max()) + 1e-9
            buf = tape(buf / top, self.loop, sat) * top
        if tremolo:
            rate, depth = tremolo
            turns = max(1, round(rate * self.n / SR))
            w = np.sin(2 * np.pi * turns * np.arange(self.n) / self.n).astype(np.float32) * depth
            buf[:, 0] *= 1 + w
            buf[:, 1] *= 1 - w
        if cho:
            buf = chorus(buf, self.loop, mix=cho, seed=f"{self.name}{label}")
        g = np.float32(db(lufs - loudness(buf)))
        buf *= g
        self.dry += buf
        self.send += buf * np.float32(db(send))
        if delay:
            beats, feedback, lev = delay
            wet = echo(buf, self.loop, beats * 60.0 / self.bpm, feedback) * np.float32(db(lev))
            self.dry += wet
            self.send += wet * np.float32(db(send + 4))
        self.tracks.append(label)
        if os.environ.get("LL_VERBOSE"):
            print(f"      {time.perf_counter() - self.clock:6.1f} s  {label}", flush=True)

    def clashes(self, shortest=0.45):
        """Semitones and minor ninths that ring together long enough to hear, worst first."""
        end = max(n[0] for _, t in self.score for n in t) + 8
        flat = [(b % end, d, m, v, k) for k, t in self.score for b, d, m, v in t if k not in ("shaker",)]
        flat.sort()
        found = {}
        for i, (b, d, m, v, k) in enumerate(flat):
            for b2, d2, m2, v2, k2 in flat[i + 1:]:
                if b2 >= b + d:
                    break
                both = min(b + d, b2 + d2) - b2
                if both >= shortest and abs(m - m2) in (1, 13):
                    key = (round(b2 * 2) / 2, min(m, m2), max(m, m2))
                    if both * v * v2 > found.get(key, (0,))[0]:
                        found[key] = (both * v * v2, both, k, k2)
        for (b, lo, hi), (w, both, k, k2) in sorted(found.items(), key=lambda x: -x[1][0])[:14]:
            print(f"      bar {int(b // self.beats) + 1:2d} beat {b % self.beats + 1:3.1f}: {spell(lo)}-{spell(hi)} for {both:.1f} beats ({k}, {k2}) {w:.2f}")

    def finish(self, lufs=-18.0, warmth=0.35, threshold=-18.0, ratio=1.7, balance=0.6, keep=False, fade=None, extra=(), early=None):
        """Reverb, balance, glue, tape, level, limit, save. early: see dsp.still_start."""
        if os.environ.get("LL_VERBOSE"):
            self.clashes()
        self.dry += convolve(self.send, self.room, self.loop)
        self.send = None
        x = eq(self.dry, [("hp", 32)] + list(extra), self.loop)
        self.dry = None
        moved = balance_gains(x, amount=balance)
        x = balance_eq(x, self.loop, moved)
        x *= np.float32(db(-18 - loudness(x)))
        x, squeezed = glue(x, self.loop, threshold, ratio)
        x = tape(x, self.loop, warmth, wow=0.0)
        if not self.loop:
            x -= x.mean(0)
            x[:secs(0.004)] *= np.linspace(0, 1, secs(0.004), dtype=np.float32)[:, None]
        if fade:
            k = secs(fade)
            x[-k:] *= (np.cos(np.linspace(0, np.pi / 2, k)) ** 2)[:, None].astype(np.float32)
        x, limited = master(x, self.loop, lufs)
        if early:
            x = still_start(x, early)
        if keep:
            return x
        write(self.name, x, self.loop)
        print(f"{self.name}: {self.n / SR:.2f} s, {loudness(x):.1f} LUFS, peak {true_peak_db(x, self.loop):.1f} dBTP, glue {squeezed:.1f} dB, "
              f"limiter {limited:.1f} dB, balance {np.abs(moved).max():.1f} dB, {len(self.tracks)} tracks, {memory_mb()[0]:.0f} MB", flush=True)
        return x
