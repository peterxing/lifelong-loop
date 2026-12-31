"""The promo's music and sounds, on the same beats as its pictures (web/tools/film-script.mjs).

    py tools\\audio\\promo.py            writes ..\\_ll-cache\\film\\promo.wav

The tune is the game's own. It sets out on a kalimba, gets on the bus, changes to the train, flies in with two new students,
grows up one instrument at a time with the four friends, lights up the whole network a note for each line, and comes home on
the bell. The effects come from Art/audio, which render.py makes.
"""
from pathlib import Path

import numpy as np
import soundfile as sf

import instruments as I
from dsp import ROOT, SR, db, filt, loudness, master, put, rng_for, true_peak_db, write
from music import drum
from theme import Song, arc, arpeggio, away, comp, express, graces, hold, lengths, move, parse, progression, roll, strum, theme, voice

BPM, BEATS = 108, 104
SECONDS = BEATS * 60 / BPM
# Where each scene begins, as in film-script.mjs. SEAT starts a beat early, on the door chime, which leads into the bar after it. PASS is the bikes going by.
DRIVE, TRAIN, SEAT, PASS, PLANE, WANDS, HALL, GROW, TALK, DESIGN, LOOP, RESULT, GUIDE, FIND, LINES, HOME = 12, 16, 19, 24, 28, 31, 33, 36, 52, 58, 64, 68, 72, 80, 88, 92
TOUCH = PLANE + 0.6 * BPM / 60  # its wheels meet the runway
LIT = [LINES + 0.5 + 0.25 * k for k in range(9)]  # each line of the network lights up on a note of its own
at = lambda beat: beat * 60 / BPM


def music():
    s = Song("promo", BPM, 26, loop=False, seconds=SECONDS, room=dict(rt=(2.0, 1.9, 1.5, 0.8), predelay=0.014, width=0.74, early=0.6))
    prog = progression("Dadd9 | A7/C# | Bm7 | Em9 | "                                # the bus, the city, the drive
                       "Gmaj9 | Bm7 Em9 | A7 A7sus4")                                 # the train, the seat, the bikes going by
    prog += [(PLANE, 3.0, "Bbmaj9"), (WANDS, 2.0, "C69"), (HALL, 3.0, "A7sus4")]      # from another key altogether: a landing, the stand, the welcome
    prog += progression("Dadd9 | A7/C# | Bm7 | Gmaj9 A7sus4 | "                       # growing up
                        "Bm9 | Bm9 Em9 | F#m7 Gmaj9 | Em9 A7sus4 | Dadd9 | "          # homework, a better helper, ten weeks, the result
                        "Gmaj9 | A/G | F#m7 Bm7 | Em9 | A7sus4 A7 | "                 # the guide, finding a school, the network
                        "Dadd9 | Em9 A7 | Dadd9", GROW)                               # home
    span = lambda a, b: ([p for p in prog if a <= p[0] < b], [x for p, x in zip(prog, v) if a <= p[0] < b])
    between = lambda notes, a, b: [n for n in notes if a <= n[0] < b]

    opening = express([n for n in theme(0, 0, 0.78, pickup=False) if n[0] < DRIVE])
    bus = express(parse("G5:1.5 F#5:.5 E5:1 B4:1", DRIVE, 0.84)) + parse("B5:1 A5:.5 B5:.5 D6:1",     TRAIN, 0.84) + express(parse("C#5:1.5 E5:.5 D5:1 D5:.5 A5:.5", PASS, 0.84))
    # the theme's first three notes, D, E and F sharp, as slow as a landing. Then its pickup, and the F sharp is the five-year-olds'
    flown = parse("D6:2 C6:.5 D6:.5 E6:2 D6:1 A5:1 D5:.5 E5:.5", PLANE, 0.8)
    kind = parse("A5:1.5 F#5:.5 G5:1 F#5:.5 E5:.5", TRAIN + 4, 0.56)
    five = express(parse("F#5:1 F#5:.5 E5:.5 D5:1 A5:1", GROW, 0.76))
    ages = {10: parse("G5:1 G5:.5 F#5:.5", GROW + 4, 0.8), 15: parse("E5:1 D5:.5 E5:.5", GROW + 6, 0.8), 18: parse("F#5:1 F#5:.5 E5:.5", GROW + 8, 0.8), 21: parse("D5:1 B5:1", GROW + 10, 0.8), 30: parse("A5:1.5 G5:.5", GROW + 12, 0.82), 42: parse("F#5:1 D5:.5 E5:.5", GROW + 14, 0.86)}
    grown = [n for a in ages.values() for n in a]
    joke = parse("r:.5 D5:.5 C#5:.5 B4:1.5 r:1 | r:.5 D5:.5 C#5:.5 B4:.5", TALK, 0.66)
    picks = parse("r:.5 B4:.25 E5:1.25 | r:.5 C#5:.25 F#5:1.25 r:.5 D5:.25 B5:1.25", DESIGN, 0.78, bar=2.0)
    won = parse("D5:.5 E5:.5 F#5:1.5 A5:1.5", RESULT, 0.84)
    read = express(away(GUIDE, 0, 0.72)[:4])
    seek = express(parse("A5:2 F#5:1 E5:1 | D5:1.5 E5:.5 B4:2", FIND, 0.78))
    climb = [(b, 0.3 if k < 8 else 1.4, m, 0.36 + 0.045 * k) for k, (b, m) in enumerate(zip(LIT, (74, 76, 78, 81, 83, 86, 88, 90, 93)))]
    pickup = parse("D5:.5 E5:.5", HOME - 1, 0.8)
    home = express(parse("F#5:1.5 E5:.5 D5:1 A5:1 | G5:1.5 F#5:.5 E5:1 C#5:1 | D5:4", HOME, 0.9))
    v = voice(prog, 4, 53, 72, tune=opening + bus + kind + flown + five + grown + joke + picks + won + read + seek + pickup + home)

    # 1. alone on a kalimba, with a cushion that lifts as the camera does
    left = parse("D4:1.5 A4:1.5 F#4:1 | C#4:1.5 A4:1.5 E4:1 | B3:1.5 F#4:1.5 D4:1", 0, 0.52)
    s.add("kalimba", s.play(I.kalimba, opening + left + kind + joke + climb + parse("D5:.25 F#5:.25 A5:.25 D6:.25 E6:.25 F#6:.25 A6:.25 D7:2", HOME + 8, 0.62), ms=8, where=0.06), -20.5, send=-10, delay=(1.5, 0.3, -17))
    s.add("music box", s.play(I.music_box, move([n for n in opening if n[0] >= 4] + kind + home, 0, 12, 0.62), ms=7, where=-0.2), -28, send=-7)
    # 2. on the bus: a whistle, a strummed guitar and a band that's pleased to be going somewhere
    s.add("whistle", s.sing(I.whistle, graces(bus) + ages[42] + seek + pickup + home, late=5, where=0.07), -20.6, send=-11, delay=(1.5, 0.28, -18), bands=[("hp", 350), ("high", 5000, -2)])
    beat = [(0, 1.0, 1.0, "D"), (1, 0.45, 0.62, "D"), (1.5, 0.5, 0.52, "U"), (2.5, 0.5, 0.60, "U"), (3, 0.45, 0.72, "D"), (3.5, 0.5, 0.5, "U")]
    strums = between(strum(*span(DRIVE, TRAIN + 4), beat, vel=0.62), DRIVE, SEAT) + strum(*span(PASS, PLANE), beat, vel=0.62) + arc(strum(*span(GROW + 6, TALK), beat, vel=0.62), [(GROW + 6, 0.6), (TALK, 1)]) + strum(*span(RESULT, GUIDE), beat, vel=0.62)
    strums += arc(strum(*span(FIND, HOME + 8), beat, vel=0.62), [(FIND, 0.6), (LINES, 0.8), (HOME, 1)]) + strum(*span(HOME + 8, BEATS), [(0, 3.5, 1.0, "D")], vel=0.6, spread=0.05)
    strums += roll([(b, d, m, 0.6) for (b, d, _), notes in zip(*span(PLANE, GROW)) for m in notes], 0.06)
    s.add("guitar", s.play(I.nylon, strums, ms=4, where=0.38), -25.5, send=-14, bands=[("hp", 150), ("peak", 275, -2, 0.9)])
    inside = [0, None, 2, 1, None, 3, None, 2, 0, None, 3, 1, None, 2, 3, None]
    rails = [0, 2, None, 0, 2, 3, None, 2]  # two wheels, a gap, two wheels
    busy = [n for a, b, g in ((DRIVE, TRAIN, 0.9), (PASS, PLANE, 0.9), (GROW + 10, TALK, 0.8), (RESULT, GUIDE, 1.0), (HOME, HOME + 8, 1.0)) for n in move(arpeggio(*span(a, b), inside, 0.25, 0.3, 0.5), 0, 0, g)]
    busy += between(arpeggio(*span(TRAIN, TRAIN + 4), rails, 0.25, 0.3, 0.56), TRAIN, SEAT) + arc(arpeggio(*span(LINES, HOME), rails, 0.25, 0.3, 0.5), [(LINES, 0.5), (HOME, 1.2)])
    s.add("marimba inside", s.play(I.marimba, busy, ms=4, where=-0.32, spread=0.3), -27, send=-14, bands=[("hp", 150), ("peak", 320, -2, 0.8)])
    # 3. flying in: everybody stops to look up. The voices are the ones from mus_fly, after Vietnam's instruments and a gamelan's, for the two students on board
    over, air = span(PLANE, GROW), [(PLANE, 1.0), (WANDS, 0.9), (HALL, 0.7), (GROW, 0.5)]
    across = [(PLANE - 1.15 + 0.125 * k, 1.2, m, 0.24 + 0.035 * k) for k, (_, _, m, _) in enumerate(parse("A4 D5 E5 G5 A5 D6 E6 G6 A6"))]
    s.add("across the strings", s.play(I.dan_tranh, across, ms=4, where=-0.25, spread=0.4), -28, send=-8, bands=[("hp", 300), ("high", 3200, -3)])
    s.add("one string", s.sing(I.dan_bau, arc(flown, air[:3] + [(GROW, 0.85)]), late=6, where=0.08), -22.8, send=-8, delay=(1.5, 0.28, -16), bands=[("hp", 240), ("high", 3000, -2)])
    s.add("strings flown", s.play(I.strings, move(arc(flown[:-2], air), 0, -12), ms=10, bright=1.05, attack=0.12, release=0.9), -24.5, send=-9, bands=[("hp", 200), ("high", 3500, -2)])
    s.add("bronze", s.play(I.gender, parse("r:1 F5:.5 A5:.5 C6:1 r:.5 G5:.5 C6:.5 D6:.5 r:1.5 A5:.5 D6:1", PLANE, 0.5), ms=12, where=0.28, spread=0.3), -27.5, send=-6, delay=(1.5, 0.3, -14), bands=[("hp", 240)])
    s.add("gong", s.play(I.gong, parse("D2:8", PLANE, 0.9), ms=0), -28.5, send=-12)  # it rings right on into growing up, so it's on the home note
    s.add("wide", s.play(I.strings, arc(hold(*over, 0.6, 0.2), air), ms=14, bright=0.9, attack=0.22, release=1.2), -28, send=-9, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("voices", s.play(I.ooh, arc(hold(*over, 0.5, 0.2), air), ms=18, attack=0.3, release=1.2), -30, send=-8, bands=[("hp", 220), ("peak", 700, -2, 0.9)])
    s.add("glass", s.play(I.glass_pad, arc(hold(over[0], voice(over[0], 2, 67, 84, tune=flown), 0.6), air), ms=20, attack=0.5, release=1.8), -30.5, send=-8, bands=[("hp", 130), ("peak", 1000, -2.5, 0.8)])
    s.add("kalimba run", s.play(I.kalimba, arc(arpeggio(*over, [0, 2, 5, 3, 6, 5, 3, 2], 0.5, 0.9, 0.45), air), ms=8, where=0.35, spread=0.25), -28.5, send=-9, delay=(0.75, 0.32, -13), bands=[("hp", 180)])
    # 4. growing up: every age hands the tune on
    s.add("toy piano", s.play(I.toy_piano, five, ms=8, where=0.05), -20, send=-12)
    s.add("glock", s.play(I.glock, move(five, 0, 12, 0.5) + parse("D5:1 r:1 E5:1 r:1 | F#5:1 r:1 A5:1 r:1 | B5:1 r:1 D6:1 r:1", GROW + 4, 0.62) + move(won, 0, 12, 0.7) + move(climb, 0, 0, 0.9) + move(home, 0, 12, 0.6), ms=5, where=0.24), -26, send=-10)
    s.add("marimba", s.play(I.marimba, ages[10] + picks + move(climb, 0, -12, 0.9) + move(home, 0, 0, 0.6), ms=5, where=-0.08), -20.4, send=-13)
    s.add("guitar tune", s.play(I.nylon, ages[15], ms=6, bright=1.35), -20, send=-12, bands=[("hp", 150)])
    s.add("epiano tune", s.play(I.epiano, ages[18] + read, ms=8, late=4), -21, send=-12, cho=0.24, tremolo=(3.6, 0.10))
    s.add("solo string", s.sing(I.solo_string, move(kind, 0, -12, 0.8) + ages[21] + ages[30], late=8, where=0.12), -20.5, send=-9, bands=[("hp", 170), ("peak", 2600, -2, 1.0)])
    s.add("strings tune", s.play(I.strings, ages[42] + won + move(seek, 0, -12, 0.7) + pickup + home, ms=9, bright=1.1, attack=0.12, release=0.6), -21.5, send=-10, bands=[("hp", 230), ("high", 3500, -2)])
    # 5. homework: tiptoes. Then the pulse of the loop, which fills up week by week
    toes = parse("B2:1 r:1 F#2:1 r:1 | B2:1 r:1", TALK, 0.72)
    dots = [(b, 0.3, m, x * (1.25 if b % 2 == 0 else 1.0 if b % 1 == 0 else 0.8)) for b, _, m, x in arpeggio(*span(DESIGN, RESULT), [0, 0, 2, 0, 0, 3, 0, 2], 0.5, 0.3, 0.6)]
    s.add("pizz", s.play(I.pizz, toes + dots + parse("D3:.5 r:1.5 D3:.5 r:1.5", GROW, 0.7), ms=5, where=-0.05), -23.5, send=-12, delay=(0.75, 0.3, -16), bands=[("hp", 60)])
    run = arpeggio(*span(LOOP, RESULT), [0, 1, 2, 3, 4, 3, 2, 1], 0.25, 0.3, 0.6)
    s.add("sparkle", s.play(I.marimba, arc(run, [(LOOP, 0.5), (RESULT, 1.1)]), ms=4, where=0.3, spread=0.3), -25, send=-12, bands=[("hp", 200)])
    chords = comp(*span(TRAIN + 4, PASS), [(0, 1.9, 1.0)], every=2, vel=0.4) + comp(*span(GROW + 8, TALK), [(0, 1.6, 1.0), (1.75, 0.6, 0.55, (1, 2, 3))], every=2, vel=0.5) + comp(*span(DESIGN, RESULT), [(0, 1.5, 1.0), (1.5, 0.45, 0.6, (1, 2, 3))], every=2, vel=0.45)
    chords += comp(*span(GUIDE, LINES), [(0, 1.45, 1.0), (1.5, 1.45, 0.62, (1, 2, 3)), (3, 0.95, 0.74, (0, 1, 2))], vel=0.5)
    s.add("epiano", s.play(I.epiano, roll(chords, 0.012), ms=8, late=4, where=-0.12), -26, send=-13, cho=0.3, tremolo=(3.4, 0.16), bands=[("hp", 150), ("peak", 290, -2.5, 0.9)])
    # 6. the floor and the roof
    bed = arc(hold(*span(4, PLANE), 0.5), [(4, 0.25), (DRIVE, 1.0), (DRIVE + 1, 0.7), (TRAIN, 0.85), (TRAIN + 4, 0.55), (PASS, 0.7), (PLANE, 0.6)]) + arc(hold(*span(GROW + 8, TALK), 0.5), [(GROW + 8, 0.4), (TALK, 1)]) + arc(hold(*span(DESIGN + 4, GUIDE), 0.5), [(DESIGN + 4, 0.3), (RESULT, 1.0), (GUIDE, 0.7)])
    bed += arc(hold(*span(GUIDE, BEATS), 0.5), [(GUIDE, 0.5), (FIND + 2, 0.7), (LINES, 0.6), (LINES + 2, 0.95), (HOME, 1.15), (HOME + 8, 1.15), (BEATS, 0.8)])
    s.add("strings", s.play(I.strings, bed, ms=14, bright=0.85, attack=0.4, release=1.2), -26.5, send=-10, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("choir", s.play(I.aah, arc(hold(*span(LINES, BEATS), 0.5), [(LINES, 0.3), (LINES + 2, 0.6), (HOME, 1.0), (BEATS, 0.8)]), ms=18, release=1.4), -29, send=-8, bands=[("hp", 220), ("peak", 330, -2, 0.8)])
    bass = parse("E2:1.5 B2:.5 E2:1 G2:.5 E2:.5 | G2:.5 G2:.5 D3:.5 G2:.5 G2:.5 D3:.5 r:1 | B2:1.5 F#2:.5 E2:1.5 E2:.5 | A2:1.5 A2:.5 E2:1 G2:.5 A2:.5", DRIVE, 0.78) + parse("Bb2:1.5 F2:1.5 C3:1 G2:1 A2:1.5 A2:.5 E2:1", PLANE, 0.62) + parse("C#3:1 r:.5 C#3:.5 A2:1 r:.5 A2:.5 | B2:1 r:.5 B2:.5 F#2:1 r:.5 F#2:.5 | G2:1.5 G2:.5 A2:1 E2:1", GROW + 4, 0.74)
    bass += parse("E2:1.5 E2:.5 | F#2:1.5 F#2:.5 | G2:1.5 G2:.5 | E2:1.5 E2:.5 | A2:1 E2:1 | D3:1.5 D3:.5 | A2:1 D3:.5 A2:.5", DESIGN, 0.76, bar=2.0) + parse("G2:3 D3:1 | G2:3 A2:1", GUIDE, 0.7) + parse("F#2:1.5 F#2:.5 B2:1.5 B2:.5 | E2:1.5 E2:.5 B2:1 E2:1", FIND, 0.76)
    bass += arc(parse("A2:.5 A2:.5 A2:.5 A2:.5 A2:.5 A2:.5 A2:.5 A2:.5", LINES, 0.8), [(LINES, 0.5), (HOME, 0.95)]) + parse("D3:1.5 D3:.5 A2:1 D3:.5 A2:.5 | E2:1.5 B2:.5 A2:1 C#3:1 | D2:4", HOME, 0.84)
    s.add("bass", s.play(I.upright, lengths(bass, 0.94), ms=5, variants=3), -21.8, send=-24, bands=[("peak", 230, -1.5, 1.0)])
    s.add("low", s.play(I.warm_bass, move([n for n in bass if n[0] >= LINES or DRIVE <= n[0] < SEAT or PASS <= n[0] < PLANE or LOOP <= n[0] < GUIDE] + parse("Bb1:3 C2:2 A1:3", PLANE, 0.8), 0, 0, 0.8)), -27.5, send=-30, bands=[("lp", 300)])
    # 7. percussion grows up too. On the train it's brushes, the way a snare plays a railway
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-", 4, 2, 0.5, 0.45) + drum("x-o-x-o-x-o-xoo-", DRIVE, 1, 0.25, 0.5) + drum("x-o-x-o-", TRAIN + 4, 1, 0.5, 0.36) + drum("x-o-x-o-x-o-xoo-", PASS, 1, 0.25, 0.5) + drum("x-o-", WANDS, 1.25, 0.5, 0.34) + drum("x-o-x-o-", GROW + 4, 1, 0.5, 0.5) + drum("x-o-x-o-x-o-xoo-", GROW + 8, 2, 0.25, 0.5)
                           + drum("x-o-x-o-", DESIGN, 1.5, 0.5, 0.45) + drum("x-o-x-o-x-o-xoo-", LOOP, 2, 0.25, 0.5) + drum("x-o-x-o-", GUIDE, 2, 0.5, 0.42) + drum("x-o-x-o-x-o-xoo-", FIND, 5, 0.25, 0.52), where=0.36), -35.5, send=-16)
    s.add("kick", s.hits(I.kick, drum("x..xx...", DRIVE, 1, 0.5, 0.66) + drum("x.", TRAIN, 0.75, 0.5, 0.66) + drum("x..xx...", PASS, 1, 0.5, 0.66) + [(PLANE, 0.8), (WANDS, 0.4), (HALL, 0.4)] + drum("x...x...", GROW + 4, 1, 0.5, 0.55) + drum("x..xx...", GROW + 8, 2, 0.5, 0.66) + drum("x...", DESIGN, 2.5, 0.5, 0.6)
                         + drum("x..xx...", RESULT, 1, 0.5, 0.72) + drum("x...x...", FIND, 2, 0.5, 0.6) + drum("x.x.x.xx", LINES, 1, 0.5, 0.6) + drum("x..xx...|x..xx.o.", HOME, 2, 0.5, 0.74) + [(HOME + 8, 0.95)]), -24.8, send=-28)
    build = [(b, g * (0.45 + 0.75 * (b - LINES) / 4)) for b, g in drum("o-x-o-x-o-x-oxxx", LINES, 1, 0.25, 0.6)]
    s.add("brush", s.hits(I.brush, drum("..x...x.", DRIVE, 1, 0.5, 0.6) + drum("o-x-", TRAIN, 0.75, 0.25, 0.62) + drum("..x...x-", PASS, 1, 0.5, 0.6) + drum("..x...x.", GROW + 8, 2, 0.5, 0.55) + drum("..x...x.", LOOP, 2, 0.5, 0.6) + drum("..x...x.", FIND, 2, 0.5, 0.55) + build + drum("..x...x.|..x...x-", HOME, 2, 0.5, 0.65), late=4, where=0.05), -29, send=-12)
    s.add("claps", s.hits(I.clap, drum("......x.", DRIVE, 1, 0.5, 0.6) + drum("......xx", PASS, 1, 0.5, 0.6) + drum("..x...x.", GROW + 12, 1, 0.5, 0.55) + drum("..x...xx", RESULT, 1, 0.5, 0.66) + drum("..x...x.|..x...xx", HOME, 2, 0.5, 0.66), where=-0.2), -30, send=-11)
    s.add("snaps", s.hits(I.snap, drum("..x...x.", GROW + 6, 0.5, 0.5, 0.6) + drum("..x...x.", GUIDE, 2, 0.5, 0.45), where=0.2), -33, send=-12)
    s.add("tambourine", s.hits(I.tambourine, drum(".o.x.o.x", GROW + 12, 1, 0.5, 0.5) + drum(".o.x.o.x", HOME, 2, 0.5, 0.55), where=0.5), -35, send=-13)
    s.add("hand drum", s.hits(I.hand_drum, drum("x..x.o..x.", WANDS, 1.25, 0.5, 0.4) + drum("x..x.oo.", LOOP, 2, 0.5, 0.6) + drum("x..x.ooo", FIND + 4, 1, 0.5, 0.7), where=-0.3), -29.5, send=-11, bands=[("hp", 90)])
    s.add("tick", s.hits(I.block, drum("x...x...", TALK, 1.5, 0.5, 0.5), where=0.4, f=1174.7), -34, send=-11)
    s.add("tock", s.hits(I.block, drum("..x...x.", TALK, 1.5, 0.5, 0.45), where=-0.4, f=880.0), -34, send=-11)
    s.add("swells", s.hits(I.swell, [(at_ - 2.25 * BPM / 60, g) for at_, g in ((DRIVE, 0.8), (PLANE, 0.7), (TALK, 0.5), (RESULT, 0.7), (HOME, 1.1))], ms=0), -30, send=-9)
    s.add("gender", s.play(I.gender, parse("D5+A5:4", DRIVE, 0.5) + parse("D5+A5:4", HOME, 0.75) + parse("D5+A5:4", HOME + 8, 0.75), ms=8, where=-0.2), -27, send=-6)
    return s.finish(-16.0, warmth=0.35, fade=1.2, keep=True)


def effects(x):
    """Lays the sounds of the game over the music, where they happen in the picture."""
    folder, made = ROOT / "Art" / "audio", {}

    def play(name, beat, level, pan=0.0, rate=1.0, long=None, shape=None):
        """rate and shape can change along the way: [(share of its length, value), ...]"""
        if name not in made:
            y = sf.read(folder / f"{name}.wav", dtype="float32")[0]
            made[name] = y if y.ndim == 1 else y.mean(1)
        y = made[name]
        fast = max(r for _, r in rate) if isinstance(rate, list) else rate
        if long:
            y = np.tile(y, int(long * fast * SR / len(y)) + 2)[:int(long * fast * SR)]
        if isinstance(rate, list):
            y = np.interp(np.cumsum(np.interp(np.linspace(0, 1, int(long * SR)), *zip(*rate))), np.arange(len(y)), y).astype(np.float32)
        elif rate != 1.0:
            y = np.interp(np.arange(0, len(y) - 1, rate), np.arange(len(y)), y).astype(np.float32)
        if shape:
            y = y * np.interp(np.linspace(0, 1, len(y)), *zip(*shape)).astype(np.float32)
        g = db(level)
        put(x, at(beat) * SR, np.stack([y * g * min(1, 1 - pan), y * g * min(1, 1 + pan)], 1).astype(np.float32), False)

    play("bell_bus", 0.2, -13, 0.1)
    # the bus comes up to the camera and goes by at a second and a half, and its note drops as it does
    play("engine_run_loop", 0, -4.5, 0.3, [(0, 1.0), (0.48, 1.0), (0.62, 0.92), (1, 0.9)], at(5), [(0, 0.24), (0.3, 0.5), (0.53, 1), (0.68, 0.4), (1, 0)])
    # the air as the camera goes up
    n = int(4.6 * SR)
    r, t = rng_for("promo", "air"), np.linspace(0, 1, n)
    air = sum(filt(r.normal(0, 0.2, n).astype(np.float32), [("hp", lo), ("lp", hi)]) * np.exp(-((t - c) / 0.17) ** 2).astype(np.float32) for lo, hi, c in ((180, 500, 0.28), (400, 1100, 0.45), (250, 700, 0.66)))
    air *= db(-33) / (np.sqrt(np.mean(air ** 2)) + 1e-9)
    put(x, at(2.2) * SR, np.stack([air, np.roll(air, 700)], 1).astype(np.float32), False)
    play("engine_run_loop", DRIVE, -8, 0.0, 1.25, at(4.4), [(0, 0.2), (0.1, 1), (0.94, 1), (1, 0)])
    # the train, close by and then further off as the camera backs away
    play("train_run_loop", TRAIN, -1, 0.25, 1.2, at(3.4), [(0, 0.5), (0.12, 1), (0.55, 0.6), (0.9, 0.3), (1, 0)])
    play("whoosh_soft", TRAIN + 0.1, -12, 0.2, 0.7)
    # then you're inside it: the doors have just closed behind somebody
    play("train_doors", SEAT, -3, 0.35)
    play("train_run_loop", SEAT, -10, 0.0, 1.0, at(PASS - SEAT), [(0, 0.3), (0.2, 1), (0.95, 1), (1, 0)])
    play("ui_click", SEAT + 1.75, -9, 0.1)
    play("success", SEAT + 1.8, -11, 0.0)
    # past the Merlion: tyres and a freewheel, nearer and nearer, and a bell to say hello
    play("bike_roll_loop", PASS, -5, 0.15, 1.1, at(4.1), [(0, 0.25), (0.5, 0.6), (0.85, 1), (1, 0.3)])
    play("bike_tick_loop", PASS + 0.6, -9, 0.3, 1.25, at(3.3), [(0, 0), (0.3, 0.5), (0.8, 1), (1, 0)])
    play("bike_bell", PASS + 0.5, -6, 0.25)
    play("bike_bell", PASS + 2.5, -10, 0.45, 1.06)
    # the jumbo's engines, a little before you see it and loudest as it goes by. Its wheels touch, and it runs on
    play("jet_pass", PLANE - 7.4, 3, 0.1, shape=[(0, 0), (0.36, 0), (0.43, 0.7), (0.59, 1), (0.64, 0.5), (0.71, 0), (1, 0)])
    play("wheels_touch", TOUCH, 0, 0.05)
    play("runway_roll_loop", TOUCH, -5, 0.1, 1.0, at(WANDS + 0.4 - TOUCH), [(0, 0.3), (0.1, 1), (0.7, 0.8), (1, 0)])
    # at the stand they wind down
    play("jet_engine_loop", WANDS, -6, 0.05, [(0, 0.86), (1, 0.6)], at(2.5), [(0, 0.3), (0.06, 1), (0.6, 0.7), (1, 0)])
    # and in the hall: people, a chime, the doors, and a case put down
    play("amb_arrivals", HALL, 0, 0.0, 1.0, at(3.3), [(0, 0.2), (0.06, 1), (0.85, 1), (1, 0)])
    play("cabin_chime", HALL + 0.05, -8, -0.3)
    play("gate_open", HALL, -11, 0.4)
    play("case_down", HALL + 0.95, -10, 0.35)
    # a photograph a year
    for b in (0, 4, 6, 8, 10, 12, 14):
        play("camera", GROW + b, -9, 0.0)
    # Daniel, being a genius
    r = rng_for("promo", "blips")
    for b, chars in ((TALK, 36), (TALK + 1.15 * BPM / 60, 57)):
        for k in range(int(chars / 66 / 0.085)):
            play(f"blip_child_{int(r.integers(12)):02d}", b + 0.1 + k * 0.085 * BPM / 60, -10, -0.15, float(0.96 + r.random() * 0.1))
    for b in (0.75, 2.75, 4.75):
        play("card_place", DESIGN + b, -8, 0.3)
    for b in (2, 4):
        play("page_turn", DESIGN + b, -14, 0.3)
    for k in range(9):
        play("loop_tick", LOOP + 0.25 + 0.4 * k, -10, 0.2, 0.9 + 0.045 * k)
    play("cheer_small", RESULT + 0.1, -13)
    play("page_turn", GUIDE, -10)
    for k in range(10):
        play("ui_tab", GUIDE + 0.8 + 0.36 * k, -12, -0.2, 1 + 0.03 * k)
    for k in range(8):
        play(f"ui_type_{k % 3 + 1}", FIND + 0.7 + 0.2 * k, -11, -0.3)
    play("ui_click", FIND + 3, -9, -0.3)
    play("whoosh_soft", FIND + 3.05, -7, 0.1, 0.42)
    # back and up over the island, with a small click as each line begins
    play("whoosh_soft", LINES + 0.1, -10, -0.1, 0.36)
    for k, b in enumerate(LIT):
        play("loop_tick", b, -13, -0.4 + 0.1 * k, 1 + 0.06 * k)
    play("bell_bus", HOME + 8.5, -8, 0.1)
    return x


if __name__ == "__main__":
    out = Path(ROOT).parent / "_ll-cache" / "film"
    x = music()
    write("promo-music", x, False, out)  # on its own, for checking the balance
    x = effects(x.copy())
    x, squeezed = master(x, False, -14.0, ceiling=-1.2)
    write("promo", x, False, out)
    print(f"promo: {len(x) / SR:.2f} s, {loudness(x):.1f} LUFS, peak {true_peak_db(x):.1f} dBTP, limiter {squeezed:.1f} dB")
