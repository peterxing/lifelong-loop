"""The music of Lifelong Loop. Every piece is the same two tunes, met again at another age.

    py tools\\audio\\render.py mus_title      render one piece

Melodies, chords, bass lines and rhythms are written out by hand below; the computer adds only the small
unevenness of human hands. Levels are set by measured loudness, track by track, so the balance between
instruments is a decision and not an accident.
"""
import numpy as np

import instruments as I
from dsp import SR, balance_eq, balance_gains, convolve, db, eq, loudness, memory_mb, rng_for, tape, true_peak_db, write
from theme import Song, arc, arpeggio, away, comp, cut, express, graces, hold, lengths, midi, move, parse, progression, roll, strum, swing, theme, voice

LEVELS = {"x": 1.0, "X": 1.2, "o": 0.62, "-": 0.36, ".": 0.0}

# ---------------------------------------------------------------- the theme in different handwriting (all in D)

# leaning over the bar line, for the bus
BOSSA = ("D5:.5 E5:.5 | F#5:1.5 E5:1 D5:.5 A5:1 | ~:.5 G5:1 F#5:.5 E5:1 D5:.5 E5:.5 | F#5:1.5 E5:1 D5:.5 B5:1 | ~:.5 A5:1 G5:.5 F#5:1 D5:.5 E5:.5 | "
         "F#5:1.5 E5:1 D5:.5 D6:1 | ~:.5 B5:1 A5:.5 F#5:1 E5:.5 F#5:.5 | G5:1.5 F#5:1 E5:.5 B4:1 | ~:.5 C#5:1 E5:.5 D5:1.5 E5:.5")
# as a child would thump it out
TOY = ("D5:.5 E5:.5 | F#5:1 F#5:.5 E5:.5 D5:1 A5:1 | G5:1 G5:.5 F#5:.5 E5:1 D5:.5 E5:.5 | F#5:1 F#5:.5 E5:.5 D5:1 B5:1 | A5:1 A5:.5 G5:.5 F#5:1 D5:.5 E5:.5 | "
       "F#5:1 F#5:.5 E5:.5 D5:1 D6:1 | B5:1 B5:.5 A5:.5 F#5:1 E5:.5 F#5:.5 | G5:1 G5:.5 F#5:.5 E5:1 B4:1 | C#5:1 E5:1 D5:1 D5:.5 E5:.5")
# running down the corridor
SCHOOL = ("D5:.5 E5:.5 | F#5:1 F#5:.5 E5:.5 D5:.5 A4:.5 A5:1 | G5:1 G5:.5 F#5:.5 E5:1 D5:.5 E5:.5 | F#5:1 F#5:.5 E5:.5 D5:.5 A4:.5 B5:1 | A5:1 A5:.5 G5:.5 F#5:1 D5:.5 E5:.5 | "
          "F#5:1 F#5:.5 E5:.5 D5:.5 F#5:.5 D6:1 | B5:1 B5:.5 A5:.5 F#5:1 E5:.5 F#5:.5 | G5:1 G5:.5 F#5:.5 E5:.5 D5:.5 B4:1 | C#5:1 D5:.5 E5:.5 D5:1.5 E5:.5")
# hands in pockets, a little behind the beat (its pickup starts three quarters of a beat early)
CAMPUS = ("D5:.25 E5:.5 | F#5:1.25 E5:.5 D5:1.25 A5:1 | G5:1.25 F#5:.5 E5:1.5 D5:.25 E5:.5 | F#5:1.25 E5:.5 D5:1.25 B5:1 | A5:1.25 G5:.5 F#5:1.5 D5:.25 E5:.5 | "
          "F#5:1.25 E5:.5 D5:1.25 D6:1 | B5:1.25 A5:.5 F#5:1.5 E5:.25 F#5:.5 | G5:1.25 F#5:.5 E5:1.25 B4:1 | C#5:1.25 E5:.5 D5:1.75 E5:.5")


def drum(pattern, start, bars, step=0.5, vel=0.7, bar=4.0, sw=0.5):
    """'x..o' style rhythm to (beat, velocity) pairs, repeated to fill the bars, with optional swing."""
    p = pattern.replace(" ", "").replace("|", "")
    out = []
    for i in range(int(round(bars * bar / step))):
        v = LEVELS[p[i % len(p)]]
        if v:
            out.append((start + i * step, 0.1, 0, v * vel))
    if sw != 0.5:
        out = swing(out, sw, step)
    return [(b, v) for b, _, _, v in out]


def tune(at, semis=0, vel=0.8, last=None, **kw):
    """The theme without its pickup, optionally with a different ending bar (notes from beat 28)."""
    n = theme(at, semis, vel, pickup=False, **kw)
    if last:
        n = [x for x in n if x[0] < at + 28 - 1e-6] + move(parse(last, 0, vel), at + 28, semis)
    return n


def before(notes, beat):
    return [n for n in notes if n[0] < beat]


def after(notes, beat):
    return [n for n in notes if n[0] >= beat]


def part(prog, v, a, b):
    """The chords and voicings that start between beats a and b."""
    k = [i for i, p in enumerate(prog) if a - 1e-6 <= p[0] < b - 1e-6]
    return [prog[i] for i in k], [v[i] for i in k]


def bars(*texts):
    return " | ".join(texts)


# ---------------------------------------------------------------- mus_title

def title():
    """Dawn at the depot. A kalimba finds the tune, then everyone else wakes up."""
    s = Song("mus_title", 80, 32, room=dict(rt=(2.7, 2.5, 1.8, 0.9), width=0.72), rubato=[(0, 32, 0.045)])
    prog = progression(bars("Dadd9 | A7/C# | Bm7 | Bm7/A | Gmaj9 | D/F# | Em9 | A7 A7sus4", "Dadd9 | A7/C# | Bm7 | F#m7/A | Gmaj9 | D/F# | Em9 | A7 A7sus4",
                            "Gmaj9 | A/G | F#m7 | Bm9 | Em9 | Gm6 | D/A | A7sus4 A7", "Dadd9 | A7/C# | Bm7 | F#m7/A | Gmaj9 | D/F# | Em9 Gm6 | A7 A7sus4"))
    first = express(tune(0, joined=True, vel=0.74))
    second = graces(express(tune(32, vel=0.70, last="C#5:1.5 E5:.5 D5:1 F#5:.5 A5:.5")))
    middle = express(away(64, vel=0.72) + parse("D5:.5 E5:.5", 95, 0.6))
    third = express([(b, d, midi("D5") if b == 96 + 27 else m, x) for b, d, m, x in tune(96, joined=True, vel=0.8)])
    bells = parse("D5:4 | r:28", 32, 0.6) + parse("D5+A5:4 | r:4 | A5:4 | r:4 | B4+E5:4 | Bb4+E5:4 | r:8", 64, 0.55) + parse("D5+A5:4 | r:28", 96, 0.7)
    v = voice(prog, 4, 53, 72, loop=True, tune=first + second + middle + third + bells)
    # kalimba: the tune alone over a slow 3+3+2, later a quiet broken chord
    left = parse("D4:1.5 A4:1.5 F#4:1 | C#4:1.5 A4:1.5 E4:1 | B3:1.5 F#4:1.5 D4:1 | A3:1.5 F#4:1.5 D4:1 | "
                 "G3:1.5 D4:1.5 B4:1 | F#3:1.5 D4:1.5 A4:1 | E3:1.5 B3:1.5 G4:1 | A3:1.5 G4:1.5 E4:1", 0, 0.50)
    s.add("kalimba tune", s.play(I.kalimba, first, ms=8, where=0.08), -20.0, send=-10, delay=(1.5, 0.3, -17))
    s.add("kalimba left", s.play(I.kalimba, left, ms=9, where=-0.22), -26.5, send=-10)
    run = arpeggio(*part(prog, v, 64, 128), [0, 2, 5, 3, 6, 5, 3, 2], 0.5, 0.9, 0.42)
    run = arc(run, [(64, 0.7), (92, 1.0), (96, 0.8), (118, 1), (127, 0.45)])
    s.add("kalimba run", s.play(I.kalimba, run, ms=9, where=0.35, spread=0.2), -30.5, send=-9, delay=(0.75, 0.3, -14))
    box = cut(move(first, 0, 12, 0.6), 15, 33) + move(cut(third, 95, 129), 0, 12, 0.7)
    s.add("music box", s.play(I.music_box, box, ms=7, where=-0.15), -29, send=-7)
    # electric piano takes the tune over, with its own left hand
    s.add("epiano tune", s.play(I.epiano, second, ms=8, late=4), -20.8, send=-13, cho=0.22, tremolo=(3.6, 0.10))
    chords = comp(*part(prog, v, 32, 128), [(0, 1.45, 1.0), (1.5, 1.45, 0.62, (1, 2, 3)), (3, 0.95, 0.74, (0, 1, 2))], vel=0.46)
    chords = arc(chords, [(32, 0.9), (64, 0.82), (118, 0.82), (127, 0.55)])
    s.add("epiano chords", s.play(I.epiano, chords, ms=9, late=3, where=-0.12), -26.5, send=-13, cho=0.3, tremolo=(3.6, 0.16),
          bands=[("hp", 150), ("peak", 300, -2.0, 0.9)])
    # strings: a cushion from the fifth bar, the second tune in the middle, the first at the end
    cushion = arc(hold(*part(prog, v, 16, 128), 0.5), [(16, 0.35), (34, 0.8), (64, 1), (116, 1), (124, 0.7), (127, 0.4)])
    s.add("strings", s.play(I.strings, cushion, ms=14, bright=0.8, attack=0.5, release=1.2), -29, send=-11, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("strings tune", s.play(I.strings, middle + move(third, 0, 0, 0.9), ms=10, bright=1.05, attack=0.10, release=0.55), -20.6, send=-11,
          bands=[("hp", 230), ("high", 3500, -2)])
    s.add("epiano under", s.play(I.epiano, move(middle + third, 0, 0, 0.72), ms=7), -25.5, send=-13, cho=0.2)
    inner = parse("F#4:3 A4:1 | G4:2 E4:2 | D4:3 F#4:1 | A4:2 F#4:2 | B4:3 A4:1 | A4:2 F#4:2 | G4:2 Bb4:2 | G4:1.5 E4:.5 G4:2", 96, 0.6)
    s.add("viola line", s.play(I.strings, inner, ms=14, bright=0.8, attack=0.25, where=-0.4), -28, send=-11, bands=[("hp", 170)])
    # the bass walks down the scale while the tune climbs
    bass = parse(bars("D3:1.5 D3:.5 A2:1.5 D3:.5 | C#3:1.5 C#3:.5 A2:1.5 C#3:.5 | B2:1.5 B2:.5 F#2:1.5 B2:.5 | A2:1.5 A2:.5 F#2:1.5 A2:.5",
                      "G2:1.5 G2:.5 D2:1.5 G2:.5 | F#2:1.5 F#2:.5 D2:1.5 F#2:.5 | E2:1.5 E2:.5 B2:1.5 E2:.5 | A2:1.5 A2:.5 E2:1 A2:.5 F#2:.5",
                      "G2:3 D3:1 | G2:3 A2:1 | F#2:3 C#3:1 | B2:3 F#2:1 | E2:3 B2:1 | G2:3 D3:1 | A2:3 F#2:1 | A2:2 E2:1 C#3:1",
                      "D3:1.5 D3:.5 A2:1 B2:.5 A2:.5 | C#3:1.5 C#3:.5 A2:1 E2:.5 A2:.5 | B2:1.5 B2:.5 F#2:1 A2:.5 B2:.5 | A2:1.5 A2:.5 F#2:1.5 A2:.5",
                      "G2:1.5 G2:.5 D2:1 F#2:.5 G2:.5 | F#2:1.5 F#2:.5 D2:1.5 F#2:.5 | E2:2 G2:2 | A2:3.5 r:.5"), 32, 0.72)
    s.add("bass", s.play(I.upright, bass, ms=7, late=2, variants=2), -23, send=-24, bands=[("peak", 240, -2, 1.0)])
    # light percussion
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-", 32, 22, 0.5, 0.55, sw=0.53), where=0.3), -37, send=-16)
    s.add("hand drum", s.hits(I.hand_drum, drum("x....o..|x..o.o..", 32, 22, 0.5, 0.62), where=-0.25), -30, send=-12, bands=[("hp", 90)])
    s.add("hand slap", s.hits(I.hand_drum, drum("...o..o.|......o.", 32, 22, 0.5, 0.5), where=-0.2, slap=True), -34, send=-11)
    s.add("kick", s.hits(I.kick, drum("x..o....|x..o..-.", 64, 14, 0.5, 0.6)), -28, send=-30)
    s.add("brush", s.hits(I.brush, drum("..o...x.|..o...x-", 96, 6, 0.5, 0.5), late=6, where=0.1), -34, send=-13)
    s.add("swells", s.hits(I.swell, [(61, 0.5), (93, 0.7)], ms=0), -36, send=-10)
    # bronze and brass: a shimmer where the page turns, and the bus bell to send us round again
    s.add("gender", s.play(I.gender, bells, ms=12, where=0.2, spread=0.4), -31, send=-6)
    s.add("bus bell", s.play(I.bell_note, [(126, 2, midi("D6"), 0.5)], where=0.3), -33, send=-6)
    return s.finish(-18.0)


# ---------------------------------------------------------------- mus_ride

def ride():
    """Upper deck, front seat. A light bossa in G, and somebody whistling."""
    s = Song("mus_ride", 96, 36, room=dict(rt=(1.7, 1.6, 1.25, 0.7), predelay=0.012, width=0.7, early=0.7))
    a1 = "Gmaj9 | D9/F# | Em9 | Em7/D | Cmaj9 | Bm7 | Am9 | D9 D9sus4"
    a2 = "Gmaj9 | F#m7b5 B7 | Em9 | Dm9 G13 | Cmaj9 | Bm7 E7 | Am9 | D9 D9sus4"
    bridge = "Cmaj9 | F9#11 | Bm7 | E7 | Am9 | Cm6 | Gmaj9/D | D13sus4"
    prog = progression(bars("Gmaj9 | Em9 | Am9 | D13sus4", a1, a2, bridge, a1))

    def lean(n):
        return swing(n, 0.545)

    whistle = express(move(parse(BOSSA, -1, 0.78), 16, 5)) + graces(express(before(move(parse(BOSSA, -1, 0.82), 112, 5), 143)), "G")
    whistle += move(parse("r:2 A5:1 F#5:1 | E5:1.5 r:2.5", 0, 0.42), 64, 5)
    middle = graces(express(move(parse(BOSSA, -1, 0.80), 48, -7)), "G")
    line = parse("F#4:4 | E4:2 Eb4:2 | D4:4 | C4:2 B3:2 | E4:4 | D4:2 G#4:2 | G4:4 | F#4:2 G4:2", 48, 0.55)
    verse = express(move(parse("B5:1.5 A5:1 F#5:1.5 | E5:2.5 r:.5 D5:.5 E5:.5 | A5:1.5 F#5:1 E5:1.5 | D#5:2.5 r:1 C#5:.5 | "
                       "G5:1.5 F#5:1 D5:1.5 | E5:1.5 D5:1 Bb4:1.5 | A4:.5 D5:1 F#5:1 A5:1.5 | E5:2.5 r:1.5", 0, 0.72), 80, -7))
    v = voice(prog, 4, 52, 72, loop=True, tune=whistle + middle + line + verse)
    # nylon guitar: chords that arrive a breath early
    chords = comp(prog, v, [(-0.5, 1.7, 1.0), (1.5, 1.1, 0.8), (3, 1.0, 0.92), (4.5, 1.1, 0.74), (6, 1.2, 0.9)], every=8, vel=0.62)
    s.add("guitar", s.play(I.nylon, roll(lean(chords), 0.012), ms=5, where=-0.32), -25, send=-14, bands=[("hp", 120), ("peak", 260, -2.0, 0.9)])
    # the whistle has the tune first and last, and a word to say in the middle
    s.add("whistle", s.sing(I.whistle, lean(whistle), late=8, where=0.06), -20.2, send=-11, delay=(1.5, 0.28, -18), bands=[("hp", 350), ("high", 5000, -2)])
    # second time round the guitar has it, with a line that slides down underneath on the vibraphone
    s.add("guitar tune", s.play(I.nylon, lean(middle), ms=6, late=4, where=0.12, bright=1.25), -20.8, send=-12, bands=[("hp", 140)])
    s.add("vibes line", s.play(I.vibes, lean(line), ms=8, where=0.28), -28.5, send=-11)
    s.add("vibes tune", s.play(I.vibes, lean(verse), ms=8, late=5, where=0.05), -20.8, send=-11, delay=(1.5, 0.25, -19))
    # marimba: a riff that reaches a little higher each time, then doubles the whistle at the end
    riff = parse("r:.5 G4:.5 A4:.5 B4:1 D5:1.5 | r:.5 G4:.5 A4:.5 B4:1 E5:1.5 | r:.5 G4:.5 A4:.5 B4:1 G5:1.5 | r:.5 E5:.5 D5:.5 C5:.5 A4:1 r:1", 0, 0.7)
    double = before(move(parse(BOSSA, -1, 0.5), 112, -7), 143)
    s.add("marimba", s.play(I.marimba, lean(riff + double), ms=6, where=0.2, spread=0.25), -24.5, send=-12)
    s.add("voices", s.play(I.ooh, arc(hold(*part(prog, v, 80, 144), 0.5), [(80, 0.5), (108, 1), (136, 0.9), (143, 0.4)]), ms=15, release=0.7), -31.5, send=-9,
          bands=[("hp", 220), ("peak", 350, -2, 0.9)])
    verse_bass = ("G2:1.5 D2:.5 G2:1.5 G2:.5 | F#2:1.5 D2:.5 F#2:1.5 F#2:.5 | E2:1.5 B2:.5 E2:1.5 E2:.5 | D2:1.5 B2:.5 D3:1.5 D3:.5 | "
                  "C3:1.5 G2:.5 C3:1.5 C3:.5 | B2:1.5 F#2:.5 B2:1.5 B2:.5 | A2:1.5 E2:.5 A2:1.5 A2:.5 | D2:1.5 A2:.5 D3:1 C3:.5 A2:.5")
    bass = parse(bars("G2:1.5 D2:.5 G2:1.5 F#2:.5 | E2:1.5 B2:.5 E2:1.5 E2:.5 | A2:1.5 E2:.5 A2:1.5 A2:.5 | D2:1.5 A2:.5 D3:1 A2:.5 F#2:.5", verse_bass,
                      "G2:1.5 D2:.5 G2:1 A2:.5 G2:.5 | F#2:1.5 C3:.5 B2:1.5 Eb2:.5 | E2:1.5 B2:.5 E2:1 F#2:.5 E2:.5 | D2:1.5 A2:.5 G2:1.5 B2:.5",
                      "C3:1.5 G2:.5 C3:1 D3:.5 C3:.5 | B2:1.5 F#2:.5 E2:1.5 G#2:.5 | A2:1.5 E2:.5 A2:1 B2:.5 C3:.5 | D3:1.5 A2:.5 D2:1 A2:.5 D3:.5",
                      "C3:1.5 G2:.5 C3:1.5 C3:.5 | F2:1.5 C3:.5 F2:1.5 F2:.5 | B2:1.5 F#2:.5 B2:1.5 B2:.5 | E2:1.5 B2:.5 E2:1 G#2:1",
                      "A2:1.5 E2:.5 A2:1.5 A2:.5 | C3:1.5 G2:.5 C3:1 Eb3:1 | D3:1.5 A2:.5 D2:1.5 D2:.5 | D2:1.5 A2:.5 D3:1 F#2:1", verse_bass), 0, 0.74)
    s.add("bass", s.play(I.upright, lengths(lean(bass), 0.94), ms=5, late=1, variants=3), -22, send=-26, bands=[("peak", 230, -1.5, 1.0)])
    # brushes, a rim click that keeps the bossa clave, and a shaker
    s.add("rim", s.hits(I.rim, drum("x..x..x.|..x..x..", 16, 32, 0.5, 0.5, sw=0.545), where=-0.12), -34, send=-12)
    s.add("sweeps", s.hits(I.sweep, drum("x.o.x.o.", 0, 36, 0.5, 0.6), ms=9, where=0.15, seconds=0.62), -36, send=-14)
    s.add("brush", s.hits(I.brush, drum("..o...x.|..o..-x-", 0, 36, 0.5, 0.45, sw=0.545), late=5, where=0.1), -34, send=-14)
    s.add("shaker", s.hits(I.shaker, drum("xo-oxo-o", 0, 36, 0.5, 0.5, sw=0.545), where=0.38), -38, send=-18)
    s.add("kick", s.hits(I.kick, drum("x..ox..o", 0, 36, 0.5, 0.5, sw=0.545)), -28.5, send=-32)
    s.add("hand drum", s.hits(I.hand_drum, drum("....x.oo|..o.x.o.", 80, 16, 0.5, 0.5, sw=0.545), where=-0.35, f=196.0), -33, send=-13, bands=[("hp", 110)])
    return s.finish(-18.0)


# ---------------------------------------------------------------- mus_fly

def fly():
    """Coming in at dusk, a long way from home.

    The theme sets out from D and reaches a fifth, then a sixth, then an octave. Here it takes the whole flight to do it
    once: a phrase on a zither, then a long look out of the window, then the next phrase. Up here the bass stays on D, with
    nothing under it. In the middle comes the second tune, the one that walks down: home, thought of on a single string.
    The octave only arrives when the city's lights do, two thirds of the way through, and the bass finds the ground.

    Two of the voices are after instruments from Vietnam and two after a gamelan's, for the two students on board. They play
    our tune, on our scale. The great gong does what it does at home: it marks where one cycle ends and the next begins.
    """
    s = Song("mus_fly", 64, 24, room=dict(rt=(3.9, 3.6, 2.6, 1.2), predelay=0.03, width=0.80, build=0.03, early=0.25), rubato=[(0, 64, 0.045)])
    prog = progression(bars("Dadd9 | G69/D | D69 | A9sus4/D | Bm9/D | Gmaj9/D | Em9/D | D/F#", "Gmaj9 | A/G | F#m7 | Bm9 | Em9 | Gm6 | D/A | A9sus4",
                            "Dadd9 | Gmaj9 | Em9 | A7 Bm7 | Gmaj9 | D/F# | Em9 | A9sus4"))
    line = theme(0, 0, 0.74)

    def rest_on(notes, beats):
        """Stay on the last note while the clouds go by."""
        b, _, m, x = notes[-1]
        return notes[:-1] + [(b, beats, m, x)]

    fifth, sixth = express(rest_on(cut(line, -1, 7), 2.5)), express(rest_on(move(cut(line, 7, 15), 8), 2.0))
    octave, home = express(move(cut(line, 15, 23), 48)), express(move(cut(line, 23, 32), 48))
    far = away(32, 0, 0.74)
    far = express(cut(far, 32, 40) + cut(far, 48, 64), 1.2)  # and two bars with nobody singing at all
    answers = parse("r:8 | r:1 A5:1 D6:2 | r:1 B5:1 E6:2 | r:8 | r:1 B5:1 E6:2 | r:1 A5:1 F#6:2 | r:8 | r:1 A5:1 E6:2 | r:1 B5:1 F#6:2 | r:32 | r:1 B5:1 D6:2 | r:1 A5:1 F#6:2 | r:1 G5:1 B5:2 | r:4", 0, 0.5)
    tunes = fifth + sixth + far + octave + home + answers
    v, high = voice(prog, 4, 52, 71, loop=True, tune=tunes), voice(prog, 2, 67, 84, loop=True, tune=tunes)
    # the sky: glass high up, warm air underneath, and very little in between, where people talk
    s.add("glass", s.play(I.glass_pad, arc(hold(prog, high, 0.6), [(0, 0.8), (30, 0.9), (48, 0.75), (59, 0.7), (63, 0.45), (64, 1.0), (80, 0.9), (96, 0.8)]), ms=30, attack=2.0, release=3.0), -26, send=-8,
          bands=[("hp", 130), ("peak", 1000, -2.5, 0.8)])
    s.add("warm pad", s.play(I.warm_pad, arc(hold(prog, [x[:3] for x in v], 0.5), [(0, 0.7), (32, 0.9), (59, 0.8), (60, 0.5), (63, 0.4), (64, 1.0), (84, 0.9), (96, 0.7)]), ms=30, fc=480, attack=1.6, release=2.4), -27.5, send=-10,
          bands=[("hp", 95), ("peak", 270, -2.5, 0.8)])
    # the two students
    s.add("zither", s.play(I.dan_tranh, fifth + sixth, ms=10, where=-0.12), -22, send=-9, delay=(1.5, 0.34, -14), bands=[("hp", 220), ("high", 3200, -3)])
    # a hand drawn across all the strings, up into the lights and down into the start. No F sharp: that note is what arrives
    slides = [(62.05 + 0.1 * i, 1.2, midi(m), 0.20 + 0.03 * i) for i, m in enumerate("A4 B4 D5 E5 A5 B5 D6 E6 A6".split())]
    slides += [(93.8 + 0.11 * i, 1.0, midi(m), 0.32 - 0.02 * i) for i, m in enumerate("A6 E6 D6 B5 A5 E5 D5 B4".split())]
    s.add("across the strings", s.play(I.dan_tranh, slides, ms=4, where=-0.25, spread=0.4), -30, send=-7, bands=[("hp", 300), ("high", 3200, -3)])
    s.add("one string", s.sing(I.dan_bau, far, late=10, where=0.10), -21.5, send=-8, delay=(1.5, 0.30, -16), bands=[("hp", 240), ("high", 3000, -2)])
    s.add("bronze", s.play(I.gender, answers, ms=16, where=0.28, spread=0.3), -28, send=-5, delay=(1.5, 0.35, -13), bands=[("hp", 240)])
    s.add("gong", s.play(I.gong, [(0, 8, midi("D2"), 0.8), (32, 8, midi("G2"), 0.5), (64, 8, midi("D2"), 0.95)], ms=0, where=0.0), -27, send=-12)
    # one light on the end of the wing, and then all of the city's
    blink = [(b + o, 0.3, midi("A6"), x) for b in range(2, 64, 4) if b // 4 != 13 for o, x in ((0, 0.34), (0.27, 0.22))]
    s.add("wing light", s.play(I.glock, blink, ms=0, loose=0.03, where=0.55), -38, send=-4, delay=(1.0, 0.35, -9))
    r = rng_for("fly", "lights")
    when = np.sort(np.concatenate([r.uniform(62, 72, 13), r.uniform(68, 84, 20), r.uniform(82, 95, 8)]))
    lights = [(float(b), 1.0, int(r.choice([81, 88, 93] if 76 <= b < 78 else [81, 86, 88, 90, 93, 95, 98])), float(r.uniform(0.25, 0.6))) for b in when]
    s.add("city lights", s.play(I.glock, lights, ms=0, where=0.0, spread=1.2), -32.5, send=-4, delay=(0.75, 0.45, -8))
    # everybody has the octave, and one string on its own brings it home
    s.add("strings tune", s.play(I.strings, octave + move(octave, 0, -12, 0.7) + move(home, 0, -12, 0.55), ms=12, bright=1.0, attack=0.16, release=0.9), -20.5, send=-10, bands=[("hp", 200), ("high", 3500, -2)])
    s.add("kalimba tune", s.play(I.kalimba, octave + move(home, 0, 0, 0.7), ms=8, where=0.12), -25, send=-9, delay=(1.5, 0.3, -17))
    s.add("bronze tune", s.play(I.gender, move(octave, 0, 12, 0.6), ms=12, where=-0.25), -29.5, send=-6)
    s.add("home", s.sing(I.dan_bau, home, late=8, where=0.05), -21.5, send=-8, delay=(1.5, 0.30, -16), bands=[("hp", 240), ("high", 3000, -2)])
    bed = arc(hold(*part(prog, v, 48, 96), 0.5), [(48, 0.25), (59, 0.75), (60, 0.45), (63, 0.35), (64, 1.0), (78, 1.0), (88, 0.7), (95, 0.25)])
    s.add("strings", s.play(I.strings, bed, ms=16, bright=0.75, attack=0.9, release=1.8), -27, send=-9, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("voices", s.play(I.ooh, arc(hold(*part(prog, v, 64, 92), 0.5), [(64, 0.9), (76, 1.0), (91, 0.4)]), ms=20, attack=0.7, release=1.6), -31, send=-7, bands=[("hp", 220), ("peak", 700, -2, 0.9)])
    run = arpeggio(*part(prog, v, 64, 92), [0, 2, 5, 3, 6, 5, 3, 2], 0.5, 0.9, 0.42)
    s.add("kalimba run", s.play(I.kalimba, arc(run, [(64, 0.6), (70, 1.0), (82, 0.9), (91, 0.3)]), ms=9, where=0.35, spread=0.25), -30, send=-8, delay=(0.75, 0.35, -12), bands=[("hp", 180)])
    # the bass: one long D while we're in the air, then it starts to walk, and then there's ground
    air = parse("D2:28 F#2:4 | G2:4 G2:4 | F#2:4 B1:4 | E2:4 G2:4 | A2:4 A1:4*0.6", 0, 0.6, bar=8)
    s.add("low", s.play(I.warm_bass, lengths(air, 1.04), ms=15, attack=0.45, sag=14.0), -25.5, send=-16, bands=[("lp", 460)])
    ground = parse("D2:1.5 D2:.5 A2:1 D3:1 | G2:1.5 G2:.5 D2:1 G2:1 | E2:1.5 E2:.5 B2:1 E2:1 | A2:2 B2:2 | G2:3 D2:1 | F#2:3 D2:1 | E2:3 B1:1 | A1:3.5 r:.5", 64, 0.7)
    s.add("ground", s.play(I.warm_bass, lengths(ground, 0.95), ms=8, late=3), -23.5, send=-24, bands=[("lp", 900)])
    s.add("pulse", s.hits(I.kick, drum("x..-x...", 64, 5, 0.5, 0.5), t60=0.40), -29, send=-18, bands=[("lp", 1200)])
    s.add("shaker", s.hits(I.shaker, drum("--o---o-", 64, 6, 0.5, 0.5), where=0.35), -42, send=-14)
    s.add("clouds", s.hits(I.sweep, [(b, 0.5) for b in (6, 22, 38, 54)], ms=0, seconds=3.4, rise=0.55), -47, send=-6, bands=[("lp", 3200)])
    s.add("swell", s.hits(I.swell, [(61.2, 0.8)], ms=0, seconds=2.6, tail=2.2), -34, send=-9)
    return s.finish(-18.0, warmth=0.25, early=0.1)


# ---------------------------------------------------------------- mus_preschool

def preschool():
    """Very small people, very big plans. Toy piano, plucked strings, glockenspiel."""
    s = Song("mus_preschool", 120, 32, room=dict(rt=(1.3, 1.25, 1.1, 0.7), predelay=0.008, width=0.65, early=0.9))
    a = "A | E/G# | F#m | A/E | D | A/C# | Bm7 | E7"
    prog = progression(bars(a, "A | E/G# | F#m | C#m | D | A/C# | Bm7 | E7", "D | B7/D# | A/E | C#7/F | F#m | Dm6/F | A/E | E7", a))
    v = voice(prog, 3, 57, 73, loop=True, tune=[n for at in (0, 32, 96) for n in move(parse(TOY, -1), at, -5)])

    def lean(n):
        return swing(n, 0.60)

    plain = express(after(move(parse(TOY, -1, 0.74), 0, -5), 0), 0.8)
    again = express(before(after(move(parse(TOY, -1, 0.7), 32, -5), 32), 63), 0.8)
    # the last time there are two wrong notes, each put right at once
    fixed = []
    for b, d, m, x in express(move(parse(TOY, -1, 0.76), 96, -5), 0.8):
        if b in (107, 115):
            fixed += [(b, 0.33, m - (2 if b == 107 else 1), x * 0.55), (b + 0.5, 0.5, m, x * 1.15)]
        else:
            fixed.append((b, d, m, x))
    answers = parse("r:2.5 A4:.5 D5:.5 r:.5 | r:2.5 A4:.5 D#5:.5 r:.5 | r:2.5 A4:.5 E5:.5 r:.5 | r:2.5 G#4:.5 F5:.5 r:.5 | "
                    "r:2 C#5:.5 B4:.5 A4:1 | r:4 | r:2 E4:.5 A4:.5 C#5:1 | r:4", 64, 0.6)
    s.add("toy piano", s.play(I.toy_piano, lean(plain + again + answers + fixed), ms=9, where=0.05, spread=0.2), -20.3, send=-12)
    # glockenspiel: decorates the second time, leads the tiptoeing, joins the end
    sprinkle = [n for n in move(again, 0, 12, 0.8) if (n[0] - 32) % 8 < 4 or n[0] >= 56]
    tiptoe = parse("F#5:.5 r:.5 A5:.5 r:.5 F#5:.5 r:1.5 | F#5:.5 r:.5 A5:.5 r:.5 F#5:.5 r:1.5 | E5:.5 r:.5 A5:.5 r:.5 C#6:.5 r:1.5 | B5:.5 r:.5 G#5:.5 r:.5 F5:.5 r:1.5 | "
                   "F#5:.5 r:.5 G#5:.5 r:.5 A5:1 C#6:1 | B5:.5 r:.5 A5:.5 r:.5 F5:1 D5:1 | E5:.5 r:.5 A5:.5 r:.5 C#6:.5 r:.5 E6:1 | r:4", 64, 0.62)
    close = after(move(fixed, 0, 12, 0.6), 112)
    s.add("glock", s.play(I.glock, lean(sprinkle + tiptoe + close), ms=7, where=-0.25, spread=0.2), -25.5, send=-10)
    # plucked strings: oom-pah, then tiptoe up the chromatic stairs and back
    oom = "A2:1 r:1 E2:1 r:1 | G#2:1 r:1 B2:1 r:1 | F#2:1 r:1 C#3:1 r:1 | E2:1 r:1 A2:1 r:1 | D3:1 r:1 A2:1 r:1 | C#3:1 r:1 A2:1 r:1 | B2:1 r:1 F#2:1 r:1 | E2:1 r:1 B2:1 G#2:1"
    low = parse(bars(oom, "A2:1 r:1 E2:1 F#2:1 | G#2:1 r:1 B2:1 G#2:1 | F#2:1 r:1 C#3:1 r:1 | C#3:1 r:1 G#2:1 r:1 | D3:1 r:1 A2:1 r:1 | C#3:1 r:1 A2:1 r:1 | B2:1 r:1 D3:1 r:1 | E3:1 r:1 E2:1 r:1",
                     "D3:.5 r:1.5 D3:.5 r:1.5 | D#3:.5 r:1.5 D#3:.5 r:1.5 | E3:.5 r:1.5 E3:.5 r:1.5 | F3:.5 r:1.5 F3:.5 r:1.5 | F#3:.5 r:.5 F#3:.5 r:.5 E3:.5 r:.5 F#3:.5 r:.5",
                     "F3:.5 r:1.5 F3:.5 r:1.5 | E3:.5 r:1.5 E3:.5 r:1.5 | r:2 E2:.5 r:.5 G#2:.5 r:.5", oom), 0, 0.8)
    s.add("pizz bass", s.play(I.pizz, lean(low), ms=8, where=-0.1), -23.5, send=-13)
    pah = comp(*part(prog, v, 0, 64), [(1, 0.5, 1.0), (3, 0.5, 0.85)], vel=0.6) + comp(*part(prog, v, 96, 128), [(1, 0.5, 1.0), (3, 0.5, 0.85), (3.5, 0.4, 0.55)], vel=0.66)
    s.add("pizz chords", s.play(I.pizz, lean(pah), ms=8, where=0.15), -27, send=-12, bands=[("hp", 180)])
    s.add("pizz tiptoe", s.play(I.pizz, lean(move(tiptoe, 0, -12, 0.8)), ms=8, where=0.3), -25.5, send=-12)
    # small percussion, a peekaboo and a boing
    s.add("tick", s.hits(I.block, drum("x.......", 0, 8, 0.5, 0.5) + drum("x...o...", 32, 8, 0.5, 0.5) + drum("x.o.x.o.", 64, 7, 0.5, 0.42) + drum("x...o...", 96, 8, 0.5, 0.5),
                         where=0.35, f=1046.5), -35, send=-12)
    s.add("tock", s.hits(I.block, drum("....x...", 0, 16, 0.5, 0.5) + drum("....x...", 96, 8, 0.5, 0.5), where=-0.35, f=784.0), -35, send=-12)
    s.add("brush", s.hits(I.brush, drum("..o...o.|..o...oo", 32, 8, 0.5, 0.42, sw=0.6) + drum("..o...o.|..o..-xo", 96, 8, 0.5, 0.5, sw=0.6), where=0.1), -34, send=-14)
    s.add("claps", s.hits(I.clap, drum("......x.|......xx", 96, 7, 0.5, 0.5, sw=0.6), where=-0.15), -34, send=-11)
    s.add("triangle", s.hits(I.triangle, [(32, 0.5), (48, 0.35), (96, 0.55), (112, 0.4)], where=0.45), -35, send=-10)
    s.add("boing", s.hits(I.boing, [(93, 0.7)], ms=0, where=0.2, m=57), -29, send=-12)
    return s.finish(-18.0)


# ---------------------------------------------------------------- mus_school

def school():
    """Recess in ten minutes. Marimba, strummed guitar, clapping games."""
    s = Song("mus_school", 128, 40, room=dict(rt=(1.5, 1.4, 1.1, 0.65), predelay=0.010, width=0.7, early=0.8))
    vamp = "Dadd9 | G69 | Dadd9 | G69"
    prog = progression(bars(vamp, "Dadd9 | A/C# | Bm7 | D/A | Gmaj9 | D/F# | Em7 | A7 A7sus4", "Dadd9 | F#m7 | Bm7 | Am7 D7 | Gmaj9 | D/F# | Em7 | A7 A7sus4",
                            "Gmaj9 | Bm7 | Em9 | A7sus4 | Gmaj9 | D/F# | Em9 | A7sus4 A7", "Dadd9 | A/C# | Bm7 | Am7 D7 | Gmaj9 | D/F# | Em7 | A7 A7sus4", vamp))
    one = express(move(parse(SCHOOL, -1, 0.78), 16))
    two = express(before(move(parse(SCHOOL, -1, 0.80), 48), 79))
    last = express(before(move(parse(SCHOOL, -1, 0.86), 112), 143))
    call = parse(bars("B5:1 A5:.5 F#5:.5 E5:1.5 r:.5 | A5:1 F#5:.5 E5:.5 D5:1.5 r:.5 | G5:1 F#5:.5 D5:.5 E5:1 D5:.5 B4:.5 | A4:.5 D5:.5 F#5:.5 A5:.5 E5:1.5 r:.5",
                      "B5:1 A5:.5 F#5:.5 E5:1.5 r:.5 | A5:1 F#5:.5 E5:.5 D5:1.5 r:.5 | G5:1 F#5:.5 D5:.5 E5:1 D5:.5 B4:.5 | A4:.5 D5:.5 E5:1.5 r:.5 D5:.5 E5:.5"), 80, 0.82)
    v = voice(prog, 4, 54, 73, loop=True, tune=one + two + last + call)
    # marimba: a busy inside pattern all through, and the tune first and last
    busy = arpeggio(prog, v, [0, None, 2, 1, None, 3, None, 2, 0, None, 3, 1, None, 2, 3, None], 0.25, 0.3, 0.5)
    busy = [(b, d, m, x * (1.15 if b % 1 == 0 else 0.9)) for b, d, m, x in busy]
    busy = arc(busy, [(0, 1.0), (15, 1.05), (17, 0.62), (79, 0.62), (81, 0.55), (111, 0.7), (113, 0.65), (143, 0.75), (146, 1.05), (159, 1.0)])
    busy = before(busy, 80) + after(busy, 88)
    s.add("marimba pattern", s.play(I.marimba, busy, ms=4, where=-0.25, spread=0.35), -26, send=-15, bands=[("hp", 140), ("peak", 320, -1.5, 0.8)])
    s.add("marimba tune", s.play(I.marimba, one + last, ms=5, where=0.1), -19.8, send=-13)
    s.add("glock", s.play(I.glock, move(cut(one, 32, 47) + last, 0, 12, 0.6), ms=5, where=0.25), -27.5, send=-11)
    # nylon guitar: strums, then the tune
    strums = strum(prog, v, [(0, 1.0, 1.0, "D"), (1, 0.45, 0.62, "D"), (1.5, 0.5, 0.52, "U"), (2.5, 0.5, 0.60, "U"), (3, 0.45, 0.72, "D"), (3.5, 0.5, 0.5, "U")], vel=0.6, spread=0.024)
    strums = arc(strums, [(0, 0.8), (16, 0.85), (46, 0.85), (48, 0.62), (79, 0.62), (81, 0.85), (112, 0.95), (144, 0.85), (159, 0.8)])
    strums = before(strums, 80) + after(strums, 96)
    s.add("guitar strum", s.play(I.nylon, strums, ms=4, where=0.4), -26.5, send=-15, bands=[("hp", 160), ("peak", 280, -2, 0.9)])
    s.add("guitar tune", s.play(I.nylon, two, ms=6, where=-0.08, bright=1.35), -19.4, send=-12, bands=[("hp", 150)])
    # the clapping game: marimba asks, whistle and glockenspiel answer
    reply = parse("r:2.5 B5:.5 D6:.5 B5:.5 | r:2.5 A5:.5 B5:.5 F#5:.5 | r:2.5 G5:.5 B5:.5 D6:.5 | r:2.5 E6:.5 D6:.5 A5:.5 | "
                  "r:2.5 B5:.5 D6:.5 E6:.5 | r:2.5 A5:.5 D6:.5 F#6:.5 | r:2.5 E6:.5 D6:.5 B5:.5 | r:4", 80, 0.66)
    s.add("call", s.play(I.marimba, call + move(call, 0, -12, 0.38), ms=5, where=-0.1), -20, send=-13)
    s.add("reply", s.play(I.glock, reply, ms=5, where=0.35), -26, send=-10)
    s.add("whistle", s.sing(I.whistle, reply + move(cut(last, 128, 143), 0, 0, 0.9), where=0.3), -26, send=-11, bands=[("hp", 400)])
    verse_bass = ("D2:1 r:.5 D2:.5 A2:1 D3:.5 A2:.5 | C#3:1 r:.5 C#3:.5 A2:1 E2:.5 C#3:.5 | B2:1 r:.5 B2:.5 F#2:1 B2:.5 F#2:.5 | A2:1 r:.5 A2:.5 D2:1 A2:.5 A2:.5 | "
                  "G2:1 r:.5 G2:.5 D2:1 G2:.5 D2:.5 | F#2:1 r:.5 F#2:.5 D2:1 A2:.5 F#2:.5 | E2:1 r:.5 E2:.5 B2:1 G2:.5 E2:.5 | A2:1 r:.5 A2:.5 E2:1 A2:.5 C#3:.5")
    intro = "D2:1.5 D2:.5 A2:1 D3:1 | G2:1.5 G2:.5 D3:1 B2:1 | D2:1.5 D2:.5 A2:1 D3:1 | G2:1.5 G2:.5 A2:1 C#3:1"
    bass = parse(bars(intro, verse_bass,
                      "D2:1 r:.5 D2:.5 A2:1 D3:.5 A2:.5 | F#2:1 r:.5 F#2:.5 C#3:1 F#2:.5 A2:.5 | B2:1 r:.5 B2:.5 F#2:1 B2:.5 F#2:.5 | A2:1 r:.5 E2:.5 D2:1 F#2:.5 A2:.5",
                      "G2:1 r:.5 G2:.5 D3:1 G2:.5 D3:.5 | F#2:1 r:.5 F#2:.5 D3:1 A2:.5 F#2:.5 | E2:1 r:.5 E2:.5 B2:1 G2:.5 E2:.5 | A2:1 r:.5 A2:.5 E2:1 A2:.5 B2:.5",
                      "G2:1.5 G2:.5 D3:1 G2:1 | B2:1.5 B2:.5 F#2:1 B2:1 | E2:1.5 E2:.5 B2:1 E2:1 | A2:1.5 A2:.5 E2:1 A2:1",
                      "G2:1.5 G2:.5 D3:1 G2:1 | F#2:1.5 F#2:.5 D3:1 F#2:1 | E2:1.5 E2:.5 B2:1 E2:1 | A2:1.5 A2:.5 E2:1 A2:.5 C#3:.5", verse_bass, intro), 0, 0.76)
    bass = before(bass, 80) + after(bass, 96)
    s.add("bass", s.play(I.upright, lengths(bass, 0.9), ms=4, variants=3), -22, send=-26, bands=[("peak", 230, -1.5, 1.0)])
    # playground percussion
    s.add("claps", s.hits(I.clap, drum("..x...x.|..x...xx", 48, 8, 0.5, 0.6) + drum("..x..xx.|..x..x.x", 80, 8, 0.5, 0.66) + drum("..x...x.|..x...xx", 112, 12, 0.5, 0.66), where=-0.2), -31, send=-12)
    s.add("snaps", s.hits(I.snap, drum("..x...x.", 0, 12, 0.5, 0.55), where=0.2), -34, send=-12)
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-x-o-xoo-", 0, 40, 0.25, 0.5), where=0.42, dur=0.055), -37, send=-18)
    s.add("kick", s.hits(I.kick, drum("x..xx...|x..xx.o.", 8, 18, 0.5, 0.6) + drum("x..xx...|x..xx.o.", 96, 16, 0.5, 0.6)), -27, send=-32)
    s.add("brush", s.hits(I.brush, drum("..x...x.|..x...x-", 48, 8, 0.5, 0.5) + drum("..x...x.|..x...x-", 96, 12, 0.5, 0.5), where=0.05), -32, send=-15)
    s.add("tambourine", s.hits(I.tambourine, drum(".o.x.o.x", 112, 8, 0.5, 0.5), where=0.5), -36, send=-14)
    s.add("block", s.hits(I.block, sum((drum("x..x..x.|....x.x.", at, n, 0.5, 0.5) for at, n in ((0, 4), (80, 8), (144, 4))), []), where=-0.45, f=932.0), -34, send=-12)
    return s.finish(-18.0)


# ---------------------------------------------------------------- mus_campus

def campus():
    """No rush between lectures. Electric piano, a warm synth, and a beat that leans back."""
    s = Song("mus_campus", 84, 28, room=dict(rt=(2.0, 1.9, 1.4, 0.7), predelay=0.02, width=0.75))
    verse = "Dmaj9 | E9 | A69/C# | F#m9 | Bm9 | E13sus4 | D69 | E7 E7sus4"
    prog = progression(bars("Dmaj9 | C#m7 | Bm9 | E13sus4", verse, "Bm9 | E13 | C#m7 | F#m9 | Bm9 | Dm69 | Amaj9/E | E13sus4", verse))

    def lean(n):
        return swing(n, 0.57, 0.25)

    def melody(at, vel, semis=-5):
        return express(move(parse(CAMPUS, -0.75, vel), at, semis))

    second = parse("B5:1.75 A5:.75 F#5:1.5 | E5:3 r:1 | A5:1.75 F#5:.75 E5:1.5 | D5:3 r:1 | G5:1.75 F#5:.75 D5:1.5 | E5:1.75 D5:.75 Bb4:1.5 | A4:.75 D5:.75 F#5:1 A5:1.5 | E5:3 r:1", 0, 0.76)
    second = express(move(second, 48, -5))
    v = voice(prog, 4, 52, 71, loop=True, tune=melody(16, 1) + second + melody(80, 1))
    chords = comp(prog, v, [(0, 1.6, 1.0), (1.75, 0.6, 0.55, (1, 2, 3)), (2.5, 1.3, 0.78), (4, 1.4, 0.95), (5.5, 0.45, 0.5, (2, 3)), (6.25, 0.5, 0.6, (1, 2, 3)), (7, 0.9, 0.7)], every=8, vel=0.55)
    s.add("epiano", s.play(I.epiano, roll(lean(chords), 0.012), ms=8, late=6, where=-0.1), -23.5, send=-14, cho=0.34, sat=0.25, tremolo=(2.8, 0.2),
          bands=[("hp", 130), ("peak", 280, -2.5, 0.9), ("high", 4500, -2)])
    s.add("synth tune", s.sing(I.soft_lead, lean(melody(16, 0.74)), late=16, where=0.08), -21.2, send=-12, cho=0.25, delay=(0.75, 0.3, -17), bands=[("hp", 200), ("high", 3000, -3)])
    # middle: the second tune on the electric piano with the synth answering, then the theme on both
    s.add("epiano tune", s.play(I.epiano, lean(graces(second + before(melody(80, 0.72), 111), "A")), ms=8, late=12), -20.8, send=-12, cho=0.25, tremolo=(2.8, 0.12), bands=[("high", 4500, -1.5)])
    reply = parse("r:4 | r:1.5 G#5:.5 F#5:.5 E5:1.5 | r:4 | r:1.5 E5:.5 C#5:.5 B4:1.5 | r:4 | r:4 | r:4 | r:1.5 C#5:.5 D5:.5 E5:1.5", 48, 0.6)
    glide = before(after(melody(80, 0.6, 7), 95), 111)
    s.add("synth reply", s.sing(I.soft_lead, lean(reply + glide), late=14, where=0.35), -26.5, send=-9, cho=0.3, bands=[("hp", 300), ("high", 3000, -3)])
    s.add("pad", s.play(I.warm_pad, arc(hold(prog, v, 0.5), [(0, 0.6), (48, 1), (80, 0.8), (108, 0.9), (112, 0.6)]), ms=20, fc=700, attack=0.7), -30, send=-10, bands=[("hp", 200), ("peak", 330, -2.5, 0.8)])
    s.add("voices", s.play(I.ooh, arc(hold(*part(prog, v, 48, 80), 0.5), [(48, 0.6), (68, 1.0), (79, 0.7)]), ms=20), -32, send=-8, bands=[("hp", 230)])
    # warm bass, written against the kick
    verse_bass = ("D2:1.25 D2:.25 r:.5 A2:.5 D3:.5 r:.5 D2:.5 | E2:1.25 E2:.25 r:.5 B2:.5 E2:.75 r:.25 D2:.5 | C#2:1.25 C#2:.25 r:.5 A2:.5 C#3:.5 r:.5 E2:.5 | F#2:1.25 F#2:.25 r:.5 C#3:.5 F#2:.75 r:.25 E2:.5 | "
                  "B1:1.25 B1:.25 r:.5 F#2:.5 B2:.5 r:.5 D2:.5 | E2:1.25 E2:.25 r:.5 B2:.5 E2:.75 r:.25 C#2:.5 | D2:1.25 D2:.25 r:.5 A2:.5 D3:.5 r:.5 D2:.5 | E2:1.25 E2:.25 r:.5 B2:.5 E2:.5 G#2:.5 B2:.5")
    bass = parse(bars("D2:1.25 D2:.25 r:.5 A2:.5 D3:.5 r:.5 A2:.5 | C#2:1.25 C#2:.25 r:.5 G#2:.5 C#3:.5 r:.5 G#2:.5 | B1:1.25 B1:.25 r:.5 F#2:.5 B2:.5 r:.5 F#2:.5 | E2:1.25 E2:.25 r:.5 B2:.5 E2:.75 r:.25 C#2:.5",
                      verse_bass, "B1:1.5 r:.5 F#2:.5 B2:.75 r:.25 F#2:.5 | E2:1.5 r:.5 B2:.5 E2:.75 r:.25 D2:.5 | C#2:1.5 r:.5 G#2:.5 C#3:.75 r:.25 E2:.5 | F#2:1.5 r:.5 C#3:.5 F#2:.75 r:.25 C#2:.5",
                      "B1:1.5 r:.5 F#2:.5 B2:.75 r:.25 C#2:.5 | D2:1.5 r:.5 A2:.5 F2:.75 r:.25 D2:.5 | E2:1.5 r:.5 A2:.5 E2:.75 r:.25 E2:.5 | E2:1.25 E2:.25 r:.5 B2:.5 E2:.5 E2:.5 C#2:.5", verse_bass), 0, 0.74)
    s.add("bass", s.play(I.warm_bass, lean(bass), ms=6, late=6), -21.5, send=-30, sat=0.2, bands=[("peak", 180, -1.5, 0.9)])
    s.add("kick", s.hits(I.kick, drum("x....-x...x.....|x....-x..xx.....", 0, 28, 0.25, 0.66, sw=0.57), t60=0.30), -25.5, send=-30)
    s.add("snare", s.hits(I.brush, drum("....x.......x..-", 0, 28, 0.25, 0.62, sw=0.57), late=16, where=0.03), -28.5, send=-11, bands=[("high", 6000, -3)])
    s.add("snap", s.hits(I.snap, drum("....x.......x...", 48, 16, 0.25, 0.45, sw=0.57), late=12, where=-0.25), -34, send=-10)
    s.add("hat", s.hits(I.hat, drum("x-o-x-o-x-o-x-oo", 0, 28, 0.25, 0.5, sw=0.57), late=4, where=0.25), -37, send=-20)
    s.add("shaker", s.hits(I.shaker, drum("..o...o...o...o.", 48, 16, 0.25, 0.5, sw=0.57), where=-0.4), -38, send=-16)
    return s.finish(-18.0, warmth=0.55)


# ---------------------------------------------------------------- mus_research

def research():
    """Something nobody has seen before. The theme at half speed on bronze, over very long chords."""
    s = Song("mus_research", 72, 24, room=dict(rt=(4.4, 4.0, 2.9, 1.3), predelay=0.03, width=0.78, build=0.03, early=0.25))
    prog = progression("Gmaj9#11 | Dmaj9/F# | Dadd9 | A7/C# | Bm11 | F#m7/A | Gmaj9#11 | D/F# | Em11 | A7 A7sus4 | Bm9 | A9sus4", bar=8.0)
    slow = [(16 + b * 2, d * 2, m, x) for b, d, m, x in express(theme(0, 0, 0.72))]
    v = voice(prog, 4, 54, 74, loop=True, tune=slow)
    shape = [(0, 0.55), (16, 0.8), (40, 1.0), (64, 1.0), (80, 0.75), (96, 0.55)]
    s.add("glass pad", s.play(I.glass_pad, arc(hold(prog, v, 0.6), shape), ms=30, attack=2.2, release=3.0), -23.5, send=-9, bands=[("hp", 120)])
    s.add("warm pad", s.play(I.warm_pad, arc(hold(prog, [x[:3] for x in v], 0.5), shape), ms=30, fc=520, attack=1.8, release=2.6), -28, send=-9, bands=[("hp", 95), ("peak", 260, -3, 0.8)])
    s.add("bells", s.play(I.gender, slow, ms=14, where=0.05, spread=0.15), -20.6, send=-6, delay=(1.5, 0.42, -12), bands=[("hp", 180)])
    s.add("bell octave", s.play(I.music_box, [n for n in move(slow, 0, 12, 0.5) if n[1] >= 2], ms=22, where=-0.3), -31, send=-4, delay=(1.0, 0.4, -10))
    # arpeggios in threes against the four, so they keep turning over
    turning = arpeggio(prog, v, [0, 1, 2, 3, 2, 1], 0.25, 0.8, 0.40)
    turning = [(b, d, m, x * (0.75 + 0.25 * np.sin(2 * np.pi * b / 16)) * (1.25 if round(b * 4) % 6 == 0 else 0.9)) for b, d, m, x in turning]
    turning = arc(turning, [(0, 0.45), (14, 0.8), (40, 1.0), (72, 1.0), (88, 0.6), (96, 0.45)])
    s.add("kalimba", s.play(I.kalimba, move(turning, 0, 12), ms=10, where=0.3, spread=0.3), -28.5, send=-7, delay=(0.75, 0.45, -8), bands=[("hp", 300), ("high", 4000, -2)])
    s.add("harp", s.play(I.nylon, turning[::2], ms=12, where=-0.35, spread=0.2, bright=0.8), -30, send=-8, bands=[("hp", 200)])
    # low notes like slow breathing, and stray sparks where an idea lands
    low = parse("G2:8 | F#2:8 | D2:8 | C#2:8 | B1:8 | A1:8 | G2:8 | F#2:8 | E2:8 | A1:8 | B1:8 | A1:8", 0, 0.6, bar=8)
    s.add("low", s.play(I.warm_bass, lengths(low, 0.8), ms=15, attack=0.5, sag=2.6), -27, send=-12, bands=[("lp", 420)])
    r = rng_for("sparks")
    sparks = [(float(b), 1.0, int(r.choice([86, 88, 90, 93, 95, 98])), float(r.uniform(0.25, 0.6))) for b in np.sort(r.uniform(0, 96, 26))]
    s.add("sparks", s.play(I.glock, sparks, ms=0, where=0.5), -35, send=-2, delay=(0.5, 0.5, -6))
    s.add("pulse", s.hits(I.kick, drum("x..-............", 0, 24, 0.5, 0.5), t60=0.42), -30, send=-14, bands=[("lp", 900)])
    return s.finish(-18.0, warmth=0.2)


# ---------------------------------------------------------------- mus_city

def city():
    """The last bus, the lights coming on. Felt piano, a slow beat, and a chord that catches in the throat."""
    s = Song("mus_city", 72, 24, room=dict(rt=(2.9, 2.7, 1.9, 0.9), predelay=0.024, width=0.75), rubato=[(0, 32, 0.06)])
    prog = progression(bars("Bm9 | Em9 | Gmaj9 | D/F# | Em9 | F#m7 | G69 | A7 A7sus4", "Dadd9 | A7/C# | Bm7 | F#m7/A | Gmaj9 | D/F# | Em9 | A7 A7sus4",
                            "Gmaj9 | A/G | F#m7 | Bm9 | Em9 | Gm6 | D/A | A7sus4 F#7"))
    # right hand: low and alone, then higher with a second voice under it
    one = express(tune(0, -12, 0.60, joined=True), 1.3)
    two = parse("F#5+A4:1.5 E5:.5 D5:1 A5+D5:1 | G5+C#5:1.5 F#5:.5 E5+A4:1 D5:.5 E5:.5 | F#5+B4:1.5 E5:.5 D5:1 B5+F#5:1 | A5+C#5:1.5 G5:.5 F#5+A4:1 D5:.5 E5:.5 | "
                "F#5+B4:1.5 E5:.5 D5:1 D6+F#5:1 | B5+D5:1.5 A5:.5 F#5+A4:1 E5:.5 F#5:.5 | G5+B4:1.5 F#5:.5 E5+G4:1 B4:1 | C#5+G4:1.5 E5:.5 D5+G4:1 F#5:.5 A5:.5", 32, 0.64)
    top = {b: max(n[2] for n in two if n[0] == b) for b, *_ in two}
    two = express([(b, d, m, x if m == top[b] else x * 0.62) for b, d, m, x in two])
    tail = parse("r:4 | r:3 D4:.5 E4:.5", 88, 0.5)
    v = voice(prog, 4, 53, 71, loop=True, tune=one + two + away(64, -12))
    # left hand: roll up, then leave the note hanging
    left = parse(bars("B1:.5 F#2:.5 B2:.5 D3:2.5 | E2:.5 B2:.5 D3:.5 G3:2.5 | G2:.5 D3:.5 A3:.5 B3:2.5 | F#2:.5 D3:.5 F#3:.5 A3:2.5 | E2:.5 B2:.5 D3:.5 G3:2.5 | F#2:.5 C#3:.5 E3:.5 A3:2.5",
                      "G2:.5 D3:.5 A3:.5 D4:2.5 | A2:.5 E3:.5 G3:3",
                      "D2:.5 A2:.5 E3:.5 F#3:1 A3:1.5 | C#2:.5 A2:.5 E3:.5 G3:1 A3:1.5 | B1:.5 F#2:.5 D3:.5 F#3:1 A3:1.5 | A1:.5 F#2:.5 C#3:.5 F#3:1 A3:1.5",
                      "G2:.5 D3:.5 A3:.5 B3:1 A3:1.5 | F#2:.5 D3:.5 F#3:.5 A3:1 D4:1.5 | E2:.5 B2:.5 D3:.5 G3:1 B3:1.5 | A2:.5 E3:.5 G3:.5 A3:1 D4:1.5",
                      "G2:.5 D3:.5 A3:.5 B3:2.5 | G2:.5 E3:.5 A3:.5 C#4:2.5 | F#2:.5 C#3:.5 E3:.5 A3:2.5 | B1:.5 F#2:.5 B2:.5 D3:2.5",
                      "E2:.5 B2:.5 D3:.5 G3:2.5 | G2:.5 D3:.5 Bb3:.5 E4:2.5 | A2:.5 D3:.5 F#3:.5 A3:2.5 | A2:.5 E3:.5 G3:1 F#2:.5 C#3:.5 E3:.5 A#3:.5"), 0, 0.46)
    pedal = [(b, d + 0.6, m, x) for b, d, m, x in left]
    s.add("piano tune", s.play(I.felt_piano, roll(lengths(one + two + tail, 1.06), 0.035), ms=12, late=8, variants=1), -20.6, send=-12, bands=[("hp", 60)])
    s.add("piano left", s.play(I.felt_piano, pedal, ms=12, variants=1), -25.5, send=-13, bands=[("hp", 45), ("peak", 230, -2.5, 0.9)])
    # the second tune, sung by one string player
    s.add("solo string", s.sing(I.solo_string, express(away(64, -12, 0.72), 1.3), late=10, where=0.12), -22, send=-9, bands=[("hp", 150), ("peak", 2600, -2, 1.0)])
    s.add("strings", s.play(I.strings, arc(hold(*part(prog, v, 32, 96), 0.5), [(32, 0.4), (62, 0.9), (84, 1.0), (92, 0.5), (96, 0.2)]), ms=16, bright=0.7, attack=0.8, release=1.6), -29.5, send=-9,
          bands=[("hp", 200), ("peak", 330, -2.5, 0.8)])
    s.add("pad", s.play(I.warm_pad, hold(prog, v, 0.5), ms=20, fc=560, attack=1.2, release=2.0), -31.5, send=-9, bands=[("hp", 170), ("peak", 300, -2, 0.8)])
    bass = parse("D2:3 A2:1 | C#2:3 A2:1 | B1:3 F#2:1 | A1:3 C#2:1 | G2:3 D2:1 | F#2:3 A2:1 | E2:3 B1:1 | A1:2 E2:1 F#2:1 | "
                 "G2:3 D2:1 | G2:3 B1:1 | F#2:3 C#2:1 | B1:3 F#2:1 | E2:3 B1:1 | G2:3 D2:1", 32, 0.7)
    s.add("bass", s.play(I.warm_bass, bass, ms=9, late=5), -24, send=-28, bands=[("lp", 900)])
    s.add("kick", s.hits(I.kick, drum("x......-|x....o..", 32, 14, 0.5, 0.62), t60=0.36), -26.5, send=-26)
    s.add("snare", s.hits(I.brush, drum("....x...", 32, 14, 0.5, 0.6), late=14), -28.5, send=-6, bands=[("high", 6000, -3)])
    s.add("hat", s.hits(I.hat, drum("o-x-o-x-", 40, 12, 0.5, 0.45, sw=0.56), where=0.3), -39, send=-16)
    s.add("shaker", s.hits(I.shaker, drum("..o...o.", 64, 6, 0.5, 0.45), where=-0.35), -39, send=-14)
    lights = parse("r:8 | A5:2 E6:6 | r:8 | F#5:2 D6:6", 64, 0.4, bar=8)
    s.add("lights", s.play(I.gender, lights, ms=20, where=0.4), -33, send=-3, delay=(1.5, 0.4, -10))
    return s.finish(-18.0, warmth=0.4)


# ---------------------------------------------------------------- mus_notice

def notice():
    """Look again. The theme in the minor, in pieces, with room to think between them."""
    s = Song("mus_notice", 64, 16, room=dict(rt=(3.0, 2.7, 1.9, 0.9), predelay=0.028, width=0.75, early=0.35), rubato=[(0, 64, 0.04)])
    # the inside voice slips down a semitone at a time: B, A#, A, G#, then G
    prog = progression("Bm | BmM7/A# | Bm7/A | G#m7b5 | Gmaj7 | Em9 | F#7sus4 | F#7 | Bm | BmM7/A# | Bm7/A | Em9/G | Gmaj9 | A9sus4 | Dadd9 | F#7sus4 F#7")
    m = 0.62
    asks = parse(bars("D5:1.5 C#5:.5 B4:2 | r:3 B4:.5 C#5:.5 | D5:1.5 C#5:.5 B4:2 | r:3 B4:.5 C#5:.5 | D5:1.5 C#5:.5 B4:1 B5:1 | G5:1.5 F#5:.5 D5:2 | r:4 | r:3 B4:.5 C#5:.5",
                      "D5:1.5 C#5:.5 B4:2 | r:4"), 0, m)
    # and near the end the same shape turns up in the major, as if it had been there all along
    sees = parse("r:3 D5:.5 E5:.5 | F#5:1.5 E5:.5 D5:1 A5:1 | G5:1.5 F#5:.5 E5:2 | F#5:3 r:1 | r:3 B4:.5 C#5:.5", 44, m * 1.08)
    v = voice(prog, 3, 54, 69, loop=True, tune=asks + sees)
    s.add("kalimba", s.play(I.kalimba, express(asks + sees), ms=12, where=-0.12), -21, send=-8, delay=(1.5, 0.38, -13))
    # the clues: single piano notes, always late, always one step nearer
    clues = parse("r:4 | r:1 F#5:2 r:1 | r:4 | E5:1.5 D5:.5 r:2 | r:8 | r:1 C#5:1 E5:2 | r:1 A#4:1 C#5:1 r:1 | r:4 | r:2 F#5:2 | r:1 E5:1 A5:2 | r:2 B4:1 r:1 | r:8 | A4+D5:3 r:1 | r:2 A#4:1 r:1", 0, 0.52)
    s.add("piano", s.play(I.felt_piano, clues, ms=16, late=20, variants=1), -23.5, send=-7, delay=(2.0, 0.35, -15), bands=[("hp", 90)])
    s.add("pad", s.play(I.warm_pad, arc(hold(prog, v, 0.5), [(0, 0.5), (16, 0.9), (30, 0.5), (48, 1.0), (64, 0.5)]), ms=25, fc=560, attack=1.8, release=2.0), -30.5, send=-9, bands=[("hp", 150), ("peak", 290, -3, 0.8)])
    s.add("glass", s.play(I.glass_pad, move(hold(prog[8:], [x[-1:] for x in v[8:]], 0.5), 0, 12), ms=25, attack=2.0), -34, send=-5)
    low = parse("B2:1 r:3 | A#2:1 r:3 | A2:1 r:3 | G#2:1 r:2 F#2:1 | G2:1 r:3 | E2:1 r:3 | F#2:1 r:3 | F#2:1 r:2 A#2:1 | B2:1 r:3 | A#2:1 r:3 | A2:1 r:3 | G2:1 r:2 F#2:1 | "
                "G2:1 r:3 | A2:1 r:3 | D3:1 r:3 | F#2:1 r:2 A#2:1", 0, 0.66)
    s.add("low pizz", s.play(I.pizz, low, ms=10, where=0.1), -25.5, send=-9, bands=[("hp", 60)])
    # a clock that isn't quite a clock
    s.add("tick", s.hits(I.block, drum("x...-...", 0, 16, 0.5, 0.42), where=0.4, f=1174.7), -37, send=-9)
    s.add("tock", s.hits(I.block, drum("......o.|..-...o.", 0, 16, 0.5, 0.42), where=-0.4, f=880.0), -37, send=-9)
    s.add("breath", s.hits(I.sweep, drum("....x...........", 0, 16, 0.5, 0.5), seconds=1.1), -46, send=-6, bands=[("lp", 6000)])
    return s.finish(-18.0, warmth=0.25)


# ---------------------------------------------------------------- mus_loop_sim (four stems)

def loop_sim():
    """The player's own loop, eight bars long. Four layers that fit together; each one is worth having."""
    prog = progression("Dadd9 | A7/C# | Bm7 | F#m7/A | Gmaj9 | D/F# | Em9 | A7 A7sus4")
    v = voice(prog, 4, 54, 72, loop=True, tune=tune(0))

    def pulse(s):
        dots = parse("D4:.5 D4:.5 A4:.5 D4:.5 D4:.5 A4:.5 D4:.5 A4:.5 | E4:.5 E4:.5 A4:.5 E4:.5 E4:.5 A4:.5 E4:.5 A4:.5 | D4:.5 D4:.5 A4:.5 D4:.5 D4:.5 B4:.5 D4:.5 A4:.5 | "
                     "E4:.5 E4:.5 A4:.5 E4:.5 E4:.5 A4:.5 F#4:.5 A4:.5 | D4:.5 D4:.5 A4:.5 D4:.5 D4:.5 B4:.5 D4:.5 A4:.5 | D4:.5 D4:.5 A4:.5 D4:.5 D4:.5 A4:.5 F#4:.5 A4:.5 | "
                     "E4:.5 E4:.5 B4:.5 E4:.5 E4:.5 B4:.5 G4:.5 B4:.5 | E4:.5 E4:.5 A4:.5 E4:.5 D4:.5 A4:.5 E4:.5 A4:.5", 0, 0.62)
        dots = [(b, 0.3, m, x * (1.25 if b % 4 == 0 else 1.0 if b % 1 == 0 else 0.8)) for b, d, m, x in dots]
        s.add("dots", s.play(I.pizz, dots, ms=4, where=-0.05), -25.5, send=-12, delay=(0.75, 0.3, -14), bands=[("hp", 180)])
        s.add("dots soft", s.play(I.epiano, lengths(dots, 0.8), ms=4, where=0.1), -29, send=-14, cho=0.3)
        s.add("kick", s.hits(I.kick, drum("x...x...", 0, 8, 0.5, 0.66)), -26, send=-26)
        s.add("tick", s.hits(I.block, drum("..x...x.", 0, 8, 0.5, 0.42), where=0.35, f=1174.7), -36, send=-12)

    def harmony(s):
        bass = parse("D2:1.5 D2:.5 A2:1 D3:.5 A2:.5 | C#2:1.5 C#2:.5 A2:1 E2:.5 A2:.5 | B1:1.5 B1:.5 F#2:1 B2:.5 F#2:.5 | A1:1.5 A1:.5 F#2:1 C#2:.5 E2:.5 | "
                     "G2:1.5 G2:.5 D2:1 G2:.5 D2:.5 | F#2:1.5 F#2:.5 D2:1 F#2:.5 D2:.5 | E2:1.5 E2:.5 B2:1 E2:.5 G2:.5 | A2:1.5 A2:.5 E2:1 A2:.5 C#2:.5", 0, 0.74)
        s.add("bass", s.play(I.warm_bass, lengths(bass, 0.94), ms=5), -24, send=-28, sat=0.15, bands=[("peak", 190, -1.5, 1.0)])
        soft = comp(prog, v, [(0, 1.4, 1.0), (1.5, 0.9, 0.65, (1, 2, 3)), (2.5, 1.3, 0.8)], vel=0.5)
        s.add("epiano", s.play(I.epiano, soft, ms=7, where=-0.15), -25.5, send=-13, cho=0.3, tremolo=(3.2, 0.15), bands=[("hp", 150), ("peak", 300, -2, 0.9)])
        s.add("pad", s.play(I.warm_pad, hold(prog, v, 0.5), ms=15, fc=750, attack=0.6), -30, send=-10, bands=[("hp", 190), ("peak", 330, -2, 0.8)])

    def sparkle(s):
        run = arpeggio(prog, v, [0, None, 1, 2, None, 3, 2, None, 1, None, 3, 2, None, 5, 3, 2], 0.25, 0.3, 0.55)
        s.add("marimba", s.play(I.marimba, run, ms=4, where=-0.3, spread=0.4), -25, send=-13, bands=[("hp", 150)])
        s.add("kalimba", s.play(I.kalimba, move(run[::2], 0, 12, 0.7), ms=6, where=0.4), -31, send=-10, delay=(0.75, 0.3, -12))
        s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-x-o-xoo-", 0, 8, 0.25, 0.5), where=0.35, dur=0.06), -36, send=-18)
        s.add("claps", s.hits(I.clap, drum("..x...x.|..x...x.|..x...x.|..x...xo", 0, 8, 0.5, 0.6), where=-0.15), -32, send=-12)
        s.add("hand drum", s.hits(I.hand_drum, drum("...x..o.|...x.o.o", 0, 8, 0.5, 0.55), where=-0.3, f=196.0), -33, send=-12, bands=[("hp", 110)])
        s.add("hat", s.hits(I.hat, drum(".o.x.o.x", 0, 8, 0.5, 0.5), where=0.25), -38, send=-18)

    def song(s):
        t = express(tune(0, 0, 0.8, joined=True))
        s.add("whistle", s.sing(I.whistle, t, late=4, where=0.05), -23, send=-11, delay=(1.5, 0.28, -17), bands=[("hp", 300)])
        s.add("bells", s.play(I.glock, move(t, 0, 0, 0.75), ms=6, where=-0.1), -26, send=-10)
        s.add("strings", s.play(I.strings, move(t, 0, -12, 0.7), ms=10, bright=1.0, attack=0.14, release=0.5), -27, send=-11, bands=[("hp", 190), ("peak", 330, -2, 0.8)])
        inner = parse("A4:3 F#4:1 | E4:2 C#5:2 | B4:3 D5:1 | C#5:2 A4:2 | B4:3 F#4:1 | D5:2 A4:2 | B4:2 G4:2 | G4:2 A4:2", 0, 0.55)
        s.add("counter", s.play(I.gender, inner, ms=10, where=0.3), -29.5, send=-8)

    stems = []
    for build in (pulse, harmony, sparkle, song):
        s = Song("mus_loop_sim", 100, 8, room=dict(rt=(1.7, 1.6, 1.25, 0.7), predelay=0.012, width=0.7))
        build(s)
        s.dry += convolve(s.send, s.room, True)
        x = tape(eq(s.dry, [("hp", 32)], True), True, 0.15)
        stems.append(x - x.mean(0))
    # one tone and one gain for all four, so that together they are exactly the finished mix
    tilt = balance_gains(sum(stems))
    stems = [balance_eq(x, True, tilt) for x in stems]
    total = sum(stems)
    gain = db(-18.0 - loudness(total))
    top = max(true_peak_db(x * gain, True) for x in stems + [total])
    gain *= db(min(0.0, -1.6 - top))
    for i, x in enumerate(stems, 1):
        y = (x * gain).astype(np.float32)
        write(f"mus_loop_sim_{i}", y, True)
        print(f"mus_loop_sim_{i}: {loudness(y):.1f} LUFS, peak {true_peak_db(y, True):.1f}")
    print(f"mus_loop_sim all four: {loudness(total * gain):.1f} LUFS, peak {true_peak_db(total * gain, True):.1f} dBTP, {len(total) / SR:.2f} s, "
          f"{memory_mb()[0]:.0f} MB")


# ---------------------------------------------------------------- mus_reward

def reward():
    """Home. The last line of the theme, and this time it lands."""
    s = Song("mus_reward", 104, 3, loop=False, seconds=8.0, room=dict(rt=(2.4, 2.3, 1.8, 1.0), width=0.75))
    at = 0.05
    line = parse("E5:.5 F#5:.5 G5:1.5 F#5:.5 E5:1 D5:1 C#5:1.5 E5:.5 D5:4", at, 0.86)
    prog = [(at, 1.0, "D/F#"), (at + 1, 2.0, "Em9"), (at + 3, 2.0, "Gm6"), (at + 5, 2.0, "A7"), (at + 7, 5.0, "Dadd9")]
    v = voice(prog, 4, 55, 74, tune=line)
    chords = [(b, d * 0.95, m, 0.36) for (b, d, _), x in zip(prog, v) for m in x]
    s.add("epiano", s.play(I.epiano, line + chords, ms=5), -21, send=-13, cho=0.25)
    s.add("glock", s.play(I.glock, move(line, 0, 12, 0.7), ms=5, where=0.2), -21, send=-9)
    s.add("music box", s.play(I.music_box, move(line, 0, 12, 0.7), ms=7, where=-0.2), -26, send=-8)
    s.add("strings", s.play(I.strings, arc(hold(prog, v, 0.42) + move(line, 0, 0, 1.0), [(0, 0.6), (7, 1.0), (12, 0.9)]), ms=8, attack=0.16, release=1.0), -23, send=-10,
          bands=[("hp", 180), ("peak", 330, -2, 0.8)])
    s.add("bass", s.play(I.upright, parse("F#2:1 E2:2 G2:2 A2:2 D2:4", at, 0.8), ms=4), -23, send=-22)
    s.add("low", s.play(I.warm_bass, [(at + 7, 3.5, midi("D2"), 0.6)]), -27, send=-24)
    s.add("kalimba", s.play(I.kalimba, parse("D5:.25 F#5:.25 A5:.25 D6:.25 E6:.25 F#6:.25 A6:.25 D7:2", at + 7, 0.7), ms=5, where=0.3), -25, send=-7)
    s.add("bells", s.play(I.gender, parse("D5+A5:4", at + 7, 0.7), ms=8, where=-0.1), -27, send=-6)
    s.add("swell", s.hits(I.swell, [(at + 7 - 104 / 60 * 1.6, 0.8)], ms=0, seconds=1.6, tail=2.0), -31, send=-9)
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-x-o-xxx-", at, 1.75, 0.25, 0.5), where=0.35), -34, send=-14)
    s.add("kick", s.hits(I.kick, [(at + b, x) for b, x in ((1, 0.7), (3, 0.7), (5, 0.7), (6.5, 0.6), (7, 0.95))]), -25, send=-26)
    s.add("claps", s.hits(I.clap, [(at + 2, 0.6), (at + 4, 0.6), (at + 6, 0.7)], where=0.1), -29, send=-11)
    return s.finish(-16.0, warmth=0.3, fade=1.3)


# ---------------------------------------------------------------- mus_finale

def finale():
    """All of it, from the music box to the last stop."""
    s = Song("mus_finale", 107, 43, loop=False, tail=1.6, room=dict(rt=(2.6, 2.4, 1.8, 0.9), width=0.74),
             tempo=[(0, 102), (28, 107), (96, 107), (112, 100), (120, 107), (150, 107), (158, 86), (160, 68), (172, 64), (240, 64)], rubato=[(0, 16, 0.045), (96, 112, 0.05)])
    prog = progression(bars("Dadd9 | A7/C# | Bm7 | F#m7/A | Gmaj9 | D/F# | Em9 | A7 D9", "Gmaj9 | D9/F# | Em9 | Dm9 G13 | Cmaj9 | Bm7 | Am9 | D9 G69",
                            "Dmaj9 | E/D | C#m7 | F#m9 | Bm9 | Dm6 | A/E | E7sus4 F#7sus4", "Bm9 | Em9 | Gmaj9 | D/F# | Em9 | Gm6 | D/A | A7sus4 A7",
                            "Dadd9 | A7/C# | Bm7 | Am7 D7 | Gmaj9 | D/F# | Em9 Gm6 | A7", "Dadd9 | Dadd9 | Dadd9"))

    def lean(n):
        return swing(n, 0.54)

    child = express(tune(0, 0, 0.72))
    bus = before(after(lean(graces(express(move(parse(BOSSA, -1, 0.8), 32, 5)), "G")), 32), 63)
    walk = express(away(64, -5, 0.74))
    evening = express(before(tune(96, 0, 0.62), 111.5), 1.3)
    build = express(after(away(96, 0, 0.74), 112) + parse("D5:.5 E5:.5", 127, 0.7))
    full = express([(b, d, midi("D5") if b == 128 + 27 else m, x) for b, d, m, x in tune(128, 0, 0.86) if b < 156]) + parse("C#5:2 E5:2 | D5:5", 156, 0.86)
    bells = parse("A4+E5:4 | r:12 | B4+F#5:4 | r:12", 64, 0.5) + parse("r:4 | B4+E5:4 | r:4 | A4+F#5:4 | r:16", 96, 0.5) + parse("D5+A5:4 | r:12 | D5+B5:4 | r:12 | D5+A5:6", 128, 0.7)
    v = voice(prog, 4, 53, 72, tune=child + bus + walk + evening + build + full + bells)
    # 1. childhood: music box and kalimba, then toy piano and plucked strings join in
    s.add("music box", s.play(I.music_box, move(child, 0, 12, 0.8) + move(full, 0, 12, 0.9), ms=8, where=-0.15), -25.5, send=-8)
    left = parse("D4:1.5 A4:1.5 F#4:1 | C#4:1.5 A4:1.5 E4:1 | B3:1.5 F#4:1.5 D4:1 | A3:1.5 F#4:1.5 C#4:1", 0, 0.52)
    run = arpeggio(*part(prog, v, 128, 160), [0, 2, 5, 3, 6, 5, 3, 2], 0.5, 0.9, 0.5)
    s.add("kalimba", s.play(I.kalimba, before(child, 16) + left, ms=9, where=0.1), -25, send=-10, delay=(1.5, 0.3, -17))
    s.add("kalimba run", s.play(I.kalimba, run, ms=8, where=0.35), -29, send=-9)
    s.add("toy piano", s.play(I.toy_piano, after(child, 15.4), ms=9, where=0.12), -24, send=-12)
    oom = parse("G2:1 r:1 D3:1 r:1 | F#2:1 r:1 A2:1 r:1 | E2:1 r:1 B2:1 r:1 | A2:1 r:1 D3:1 C3:1", 16, 0.75)
    pah = comp(*part(prog, v, 16, 32), [(1, 0.5, 1.0, (1, 2, 3)), (3, 0.5, 0.85, (1, 2, 3))], vel=0.6)
    s.add("pizz", s.play(I.pizz, oom + pah, ms=8), -27, send=-12)
    s.add("glock", s.play(I.glock, [n for n in move(after(child, 16), 0, 12, 0.55) if n[1] >= 1] + move(full, 0, 12, 0.62), ms=6, where=0.25), -28, send=-10)
    # 2. the bus and the school day: whistle, bossa guitar, marimba
    s.add("whistle", s.sing(I.whistle, bus + move(after(full, 144), 0, 0, 0.85), late=6, where=0.08), -21.5, send=-11, delay=(1.5, 0.28, -18), bands=[("hp", 350)])
    guitar = comp(*part(prog, v, 32, 64), [(-0.5, 1.6, 1.0), (1.5, 1.1, 0.8), (3, 1.0, 0.92), (4.5, 1.1, 0.74), (6, 1.2, 0.9)], every=8, vel=0.62)
    strums = strum(*part(prog, v, 128, 156), [(0, 1.0, 1.0, "D"), (1, 0.45, 0.62, "D"), (1.5, 0.5, 0.52, "U"), (2.5, 0.5, 0.60, "U"), (3, 0.45, 0.72, "D"), (3.5, 0.5, 0.5, "U")], vel=0.62)
    strums += strum(*part(prog, v, 156, 164), [(0, 3.5, 1.0, "D")], vel=0.6, spread=0.05)
    s.add("guitar", s.play(I.nylon, roll(lean(guitar), 0.012) + strums, ms=5, where=0.36), -26.5, send=-14, bands=[("hp", 140), ("peak", 270, -2, 0.9)])
    inside = [0, None, 2, 1, None, 3, None, 2, 0, None, 3, 1, None, 2, 3, None]
    busy = arpeggio(*part(prog, v, 32, 64), inside, 0.25, 0.3, 0.45) + arpeggio(*part(prog, v, 128, 156), inside, 0.25, 0.3, 0.5)
    s.add("marimba", s.play(I.marimba, busy, ms=4, where=-0.35, spread=0.3), -28, send=-14, bands=[("hp", 150), ("peak", 320, -2, 0.8)])
    s.add("marimba tune", s.play(I.marimba, before(move(full, 0, 0, 0.8), 160) + move(after(bus, 48), 0, -12, 0.6), ms=5, where=0.15), -26, send=-13)
    # 3. campus: electric piano and warm synth
    chords = comp(*part(prog, v, 64, 96), [(0, 1.6, 1.0), (1.75, 0.6, 0.55, (1, 2, 3)), (2.5, 1.3, 0.78)], vel=0.55)
    chords += comp(*part(prog, v, 128, 156), [(0, 1.45, 1.0), (1.5, 1.45, 0.62, (1, 2, 3)), (3, 0.95, 0.74, (0, 1, 2))], vel=0.5)
    s.add("epiano", s.play(I.epiano, roll(chords, 0.012), ms=8, late=4, where=-0.1), -26, send=-13, cho=0.32, tremolo=(3.2, 0.18), bands=[("hp", 150), ("peak", 290, -2.5, 0.9)])
    s.add("synth", s.sing(I.soft_lead, walk, late=12, where=0.1), -21.8, send=-11, cho=0.25, delay=(0.75, 0.3, -17), bands=[("hp", 200), ("high", 3000, -3)])
    # 4. the city at night: felt piano on its own, a clock, bronze lights, then it all starts to lift
    night = parse("B1:.5 F#2:.5 B2:.5 D3:2.5 | E2:.5 B2:.5 D3:.5 G3:2.5 | G2:.5 D3:.5 F#3:.5 A3:2.5 | F#2:.5 D3:.5 F#3:.5 A3:2.5 | "
                  "E2:.5 B2:.5 D3:.5 G3:2.5 | G2:.5 D3:.5 Bb3:.5 E4:2.5 | A2:.5 D3:.5 F#3:.5 A3:2.5 | A2:.5 E3:.5 G3:.5 A3:2.5", 96, 0.48)
    s.add("piano", s.play(I.felt_piano, roll(evening + build + [(b, d + 0.6, m, x) for b, d, m, x in night], 0.03), ms=12, variants=1), -22.5, send=-11, bands=[("hp", 50), ("peak", 230, -2, 0.9)])
    s.add("glass", s.play(I.glass_pad, hold(*part(prog, v, 96, 128), 0.6), ms=20, attack=1.4), -29, send=-7)
    s.add("clock", s.hits(I.block, drum("x...-...", 96, 4, 0.5, 0.42), where=0.4, f=1174.7), -37, send=-9)
    s.add("gender", s.play(I.gender, bells, ms=12, where=-0.3), -29.5, send=-6)
    # 5. everybody
    bed = hold(*part(prog, v, 16, 32), 0.35) + hold(*part(prog, v, 64, 96), 0.42) + arc(hold(*part(prog, v, 112, 164), 0.55), [(112, 0.5), (128, 1.0), (160, 1.0), (164, 0.9)])
    s.add("strings", s.play(I.strings, bed, ms=14, bright=0.85, attack=0.45, release=1.3), -27, send=-10, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("strings tune", s.play(I.strings, build + full + move(full, 0, 12, 0.5), ms=10, bright=1.1, attack=0.14, release=0.6), -19.5, send=-10, bands=[("hp", 230), ("high", 3500, -2)])
    inner = parse("F#4:3 A4:1 | G4:2 E4:2 | D4:3 F#4:1 | E4:2 F#4:2 | B4:3 A4:1 | A4:2 F#4:2 | G4:2 Bb4:2 | G4:2 G4:2 | F#4:5", 128, 0.62)
    s.add("viola line", s.play(I.strings, inner, ms=12, attack=0.22, where=-0.4), -27.5, send=-11, bands=[("hp", 170)])
    s.add("choir", s.play(I.aah, arc(hold(*part(prog, v, 120, 164), 0.55), [(120, 0.3), (132, 0.9), (160, 1.0)]), ms=18, release=1.6), -26.5, send=-8, bands=[("hp", 220), ("peak", 330, -2, 0.8)])
    bass = parse(bars("G2:1.5 D2:.5 G2:1.5 G2:.5 | F#2:1.5 D2:.5 F#2:1.5 F#2:.5 | E2:1.5 B2:.5 E2:1.5 E2:.5 | D2:1.5 A2:.5 G2:1.5 B2:.5 | C3:1.5 G2:.5 C3:1.5 C3:.5 | B2:1.5 F#2:.5 B2:1.5 B2:.5",
                      "A2:1.5 E2:.5 A2:1.5 A2:.5 | D2:1.5 A2:.5 G2:1 A2:.5 C#3:.5",
                      "D3:1.5 D3:.5 A2:1 D3:1 | D3:1.5 D3:.5 E2:1 D3:1 | C#3:1.5 C#3:.5 G#2:1 C#3:1 | F#2:1.5 F#2:.5 C#3:1 F#2:1 | B2:1.5 B2:.5 F#2:1 B2:1 | D3:1.5 D3:.5 A2:1 F2:1",
                      "E2:1.5 E2:.5 A2:1 E2:1 | E2:2 F#2:2", "r:16", "E2:3 B2:1 | G2:3 D3:1 | A2:3 F#2:1 | A2:2 E2:1 C#3:1",
                      "D3:1.5 D3:.5 A2:1 D3:.5 A2:.5 | C#3:1.5 C#3:.5 A2:1 E2:.5 A2:.5 | B2:1.5 B2:.5 F#2:1 A2:.5 B2:.5 | A2:1.5 A2:.5 D2:1 F#2:1",
                      "G2:1.5 G2:.5 D2:1 F#2:.5 G2:.5 | F#2:1.5 F#2:.5 D2:1 F#2:1 | E2:2 G2:2 | A2:2 A2:2 | D2:5"), 32, 0.75)
    s.add("bass", s.play(I.upright, bass, ms=5, variants=3), -22.5, send=-24, bands=[("peak", 230, -1.5, 1.0)])
    s.add("low", s.play(I.warm_bass, move(after(bass, 128), 0, 0, 0.8)), -28, send=-30, bands=[("lp", 300)])
    # percussion grows up too
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-", 32, 16, 0.5, 0.5, sw=0.54) + drum("x-o-x-o-x-o-xoo-", 128, 7, 0.25, 0.55), where=0.35), -36, send=-16)
    s.add("rim", s.hits(I.rim, drum("x..x..x.|..x..x..", 32, 8, 0.5, 0.5, sw=0.54), where=-0.12), -34, send=-12)
    s.add("kick", s.hits(I.kick, drum("x..ox..o", 32, 8, 0.5, 0.52, sw=0.54) + drum("x....-x...x.....", 64, 8, 0.25, 0.62) + drum("x..xx...|x..xx.o.", 128, 7, 0.5, 0.72) + [(156, 0.7), (160, 0.9)]), -25, send=-28)
    s.add("brush", s.hits(I.brush, drum("..o...x.", 32, 8, 0.5, 0.45, sw=0.54) + drum("..x...x.", 64, 8, 0.5, 0.55) + drum("..x...x.|..x...x-", 128, 7, 0.5, 0.65), late=4, where=0.05), -29.5, send=-12)
    s.add("claps", s.hits(I.clap, drum("..x...x.|..x...xx", 128, 7, 0.5, 0.62), where=-0.2), -31, send=-11)
    s.add("hand drum", s.hits(I.hand_drum, drum("x..x.oo.|x..x.ooo", 120, 9, 0.5, 0.6), where=-0.3), -29.5, send=-11, bands=[("hp", 90)])
    s.add("tambourine", s.hits(I.tambourine, drum(".o.x.o.x", 128, 7, 0.5, 0.5), where=0.5), -36, send=-13)
    s.add("swells", s.hits(I.swell, [(28.0, 0.4), (60.0, 0.45), (124.0, 0.95), (156.8, 0.9)], ms=0), -33, send=-9)
    # and the last stop: the pickup of the theme once more, then the bell
    s.add("goodbye", s.play(I.kalimba, parse("D5:.5 E5:.5 F#5:3", 166, 0.6) + parse("D4:4", 167, 0.4), ms=10), -27, send=-7)
    s.add("bus bell", s.play(I.bell_note, [(169, 3, midi("D6"), 0.62)], ms=0, where=0.1), -25, send=-7)
    return s.finish(-16.0, warmth=0.4, fade=1.8)


PIECES = {"mus_title": title, "mus_ride": ride, "mus_fly": fly, "mus_preschool": preschool, "mus_school": school, "mus_campus": campus, "mus_research": research,
          "mus_city": city, "mus_notice": notice, "mus_loop_sim": loop_sim, "mus_reward": reward, "mus_finale": finale}


def render(name):
    PIECES["mus_loop_sim" if name.startswith("mus_loop_sim") else name]()
