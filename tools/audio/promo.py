"""The promo's music and sounds, on the same beats as its pictures (web/tools/film-script.mjs).

    py tools\\audio\\promo.py            writes ..\\_ll-cache\\film\\promo.wav

The tune is the game's own. It sets out on a kalimba, gets on the bus, grows up one instrument at a time with the four
friends, and comes home on the bell. The effects come from Art/audio, which render.py makes.
"""
from pathlib import Path

import numpy as np
import soundfile as sf

import instruments as I
from dsp import ROOT, SR, db, filt, loudness, master, put, rng_for, true_peak_db, write
from music import drum
from theme import Song, arc, arpeggio, away, comp, express, graces, hold, lengths, move, parse, progression, roll, strum, theme, voice

BPM, BEATS = 108, 84
SECONDS = BEATS * 60 / BPM
at = lambda beat: beat * 60 / BPM


def music():
    s = Song("promo", BPM, 21, loop=False, seconds=SECONDS, room=dict(rt=(2.0, 1.9, 1.5, 0.8), predelay=0.014, width=0.74, early=0.6))
    prog = progression("Dadd9 | A7/C# | Bm7 | Em9 | A7 A7sus4 | "                     # the bus, the city, the drive
                       "Dadd9 | A7/C# | Bm7 | Gmaj9 A7sus4 | "                        # growing up
                       "Bm9 | Bm9 Em9 | F#m7 Gmaj9 | Em9 A7sus4 | Dadd9 | "           # homework, a better helper, ten weeks, the result
                       "Gmaj9 | A/G | F#m7 Bm7 | Em9 A7 | Dadd9 | Em9 A7 | Dadd9")    # the guide, finding a school, home
    span = lambda a, b: ([p for p in prog if a <= p[0] < b], [x for p, x in zip(prog, v) if a <= p[0] < b])

    opening = express([n for n in theme(0, 0, 0.78, pickup=False) if n[0] < 12])
    bus = express(parse("G5:1.5 F#5:.5 E5:1 B4:1 | C#5:1.5 E5:.5 D5:1 D5:.5 E5:.5", 12, 0.84))
    five = express(parse("F#5:1 F#5:.5 E5:.5 D5:1 A5:1", 20, 0.76))
    ages = {10: parse("G5:1 G5:.5 F#5:.5", 24, 0.8), 15: parse("E5:1 D5:.5 E5:.5", 26, 0.8), 18: parse("F#5:1 F#5:.5 E5:.5", 28, 0.8), 21: parse("D5:1 B5:1", 30, 0.8), 30: parse("A5:1.5 G5:.5", 32, 0.82), 42: parse("F#5:1 D5:.5 E5:.5", 34, 0.86)}
    grown = [n for a in ages.values() for n in a]
    joke = parse("r:.5 D5:.5 C#5:.5 B4:1.5 r:1 | r:.5 D5:.5 C#5:.5 B4:.5", 36, 0.66)
    picks = parse("r:.5 B4:.25 E5:1.25 | r:.5 C#5:.25 F#5:1.25 r:.5 D5:.25 B5:1.25", 42, 0.78, bar=2.0)
    won = parse("D5:.5 E5:.5 F#5:1.5 A5:1.5", 52, 0.84)
    read = express(away(56, 0, 0.72)[:4])
    seek = express(parse("A5:2 F#5:1 E5:1 | D5:1.5 E5:.5 C#5:1 D5:.5 E5:.5", 64, 0.78))
    home = express(parse("F#5:1.5 E5:.5 D5:1 A5:1 | G5:1.5 F#5:.5 E5:1 C#5:1 | D5:4", 72, 0.9))
    v = voice(prog, 4, 53, 72, tune=opening + bus + five + grown + joke + picks + won + read + seek + home)

    # 1. alone on a kalimba, with a cushion that lifts as the camera does
    left = parse("D4:1.5 A4:1.5 F#4:1 | C#4:1.5 A4:1.5 E4:1 | B3:1.5 F#4:1.5 D4:1", 0, 0.52)
    s.add("kalimba", s.play(I.kalimba, opening + left + joke + parse("D5:.25 F#5:.25 A5:.25 D6:.25 E6:.25 F#6:.25 A6:.25 D7:2", 80, 0.62), ms=8, where=0.06), -20.5, send=-10, delay=(1.5, 0.3, -17))
    s.add("music box", s.play(I.music_box, move([n for n in opening if n[0] >= 4] + home, 0, 12, 0.62), ms=7, where=-0.2), -28, send=-7)
    # 2. on the bus: a whistle, a strummed guitar and a band that's pleased to be going somewhere
    s.add("whistle", s.sing(I.whistle, graces(bus) + ages[42] + seek + home, late=5, where=0.07), -20.6, send=-11, delay=(1.5, 0.28, -18), bands=[("hp", 350), ("high", 5000, -2)])
    beat = [(0, 1.0, 1.0, "D"), (1, 0.45, 0.62, "D"), (1.5, 0.5, 0.52, "U"), (2.5, 0.5, 0.60, "U"), (3, 0.45, 0.72, "D"), (3.5, 0.5, 0.5, "U")]
    strums = strum(*span(12, 20), beat, vel=0.62) + arc(strum(*span(26, 36), beat, vel=0.62), [(26, 0.6), (36, 1)]) + strum(*span(52, 56), beat, vel=0.62) + arc(strum(*span(64, 80), beat, vel=0.62), [(64, 0.6), (72, 1)]) + strum(*span(80, 84), [(0, 3.5, 1.0, "D")], vel=0.6, spread=0.05)
    s.add("guitar", s.play(I.nylon, strums, ms=4, where=0.38), -25.5, send=-14, bands=[("hp", 150), ("peak", 275, -2, 0.9)])
    inside = [0, None, 2, 1, None, 3, None, 2, 0, None, 3, 1, None, 2, 3, None]
    busy = [n for a, b, g in ((12, 20, 0.9), (30, 36, 0.8), (52, 56, 1.0), (72, 80, 1.0)) for n in move(arpeggio(*span(a, b), inside, 0.25, 0.3, 0.5), 0, 0, g)]
    s.add("marimba inside", s.play(I.marimba, busy, ms=4, where=-0.32, spread=0.3), -27, send=-14, bands=[("hp", 150), ("peak", 320, -2, 0.8)])
    # 3. growing up: every age hands the tune on
    s.add("toy piano", s.play(I.toy_piano, five, ms=8, where=0.05), -20, send=-12)
    s.add("glock", s.play(I.glock, move(five, 0, 12, 0.5) + parse("D5:1 r:1 E5:1 r:1 | F#5:1 r:1 A5:1 r:1 | B5:1 r:1 D6:1 r:1", 24, 0.62) + move(won, 0, 12, 0.7) + move(home, 0, 12, 0.6), ms=5, where=0.24), -26, send=-10)
    s.add("marimba", s.play(I.marimba, ages[10] + picks + move(home, 0, 0, 0.6), ms=5, where=-0.08), -20.4, send=-13)
    s.add("guitar tune", s.play(I.nylon, ages[15], ms=6, bright=1.35), -20, send=-12, bands=[("hp", 150)])
    s.add("epiano tune", s.play(I.epiano, ages[18] + read, ms=8, late=4), -21, send=-12, cho=0.24, tremolo=(3.6, 0.10))
    s.add("solo string", s.sing(I.solo_string, ages[21] + ages[30], late=8, where=0.12), -20.5, send=-9, bands=[("hp", 170), ("peak", 2600, -2, 1.0)])
    s.add("strings tune", s.play(I.strings, ages[42] + won + move(seek, 0, -12, 0.7) + home, ms=9, bright=1.1, attack=0.12, release=0.6), -21.5, send=-10, bands=[("hp", 230), ("high", 3500, -2)])
    # 4. homework: tiptoes. Then the pulse of the loop, which fills up week by week
    toes = parse("B2:1 r:1 F#2:1 r:1 | B2:1 r:1", 36, 0.72)
    dots = [(b, 0.3, m, x * (1.25 if b % 2 == 0 else 1.0 if b % 1 == 0 else 0.8)) for b, _, m, x in arpeggio(*span(42, 52), [0, 0, 2, 0, 0, 3, 0, 2], 0.5, 0.3, 0.6)]
    s.add("pizz", s.play(I.pizz, toes + dots + parse("D3:.5 r:1.5 D3:.5 r:1.5", 20, 0.7), ms=5, where=-0.05), -23.5, send=-12, delay=(0.75, 0.3, -16), bands=[("hp", 60)])
    run = arpeggio(*span(48, 52), [0, 1, 2, 3, 4, 3, 2, 1], 0.25, 0.3, 0.6)
    s.add("sparkle", s.play(I.marimba, arc(run, [(48, 0.5), (52, 1.1)]), ms=4, where=0.3, spread=0.3), -25, send=-12, bands=[("hp", 200)])
    chords = comp(*span(28, 36), [(0, 1.6, 1.0), (1.75, 0.6, 0.55, (1, 2, 3))], every=2, vel=0.5) + comp(*span(42, 52), [(0, 1.5, 1.0), (1.5, 0.45, 0.6, (1, 2, 3))], every=2, vel=0.45) + comp(*span(56, 72), [(0, 1.45, 1.0), (1.5, 1.45, 0.62, (1, 2, 3)), (3, 0.95, 0.74, (0, 1, 2))], vel=0.5)
    s.add("epiano", s.play(I.epiano, roll(chords, 0.012), ms=8, late=4, where=-0.12), -26, send=-13, cho=0.3, tremolo=(3.4, 0.16), bands=[("hp", 150), ("peak", 290, -2.5, 0.9)])
    # 5. the floor and the roof
    bed = arc(hold(*span(4, 20), 0.5), [(4, 0.25), (12, 1.0), (13, 0.7), (20, 0.6)]) + arc(hold(*span(28, 36), 0.5), [(28, 0.4), (36, 1)]) + arc(hold(*span(46, 56), 0.5), [(46, 0.3), (52, 1.0), (56, 0.7)]) + arc(hold(*span(56, 84), 0.5), [(56, 0.5), (66, 0.7), (72, 1.1), (80, 1.1), (84, 0.8)])
    s.add("strings", s.play(I.strings, bed, ms=14, bright=0.85, attack=0.4, release=1.2), -26.5, send=-10, bands=[("hp", 190), ("peak", 330, -2.5, 0.8)])
    s.add("choir", s.play(I.aah, arc(hold(*span(70, 84), 0.5), [(70, 0.2), (72, 0.9), (84, 0.8)]), ms=18, release=1.4), -29, send=-8, bands=[("hp", 220), ("peak", 330, -2, 0.8)])
    bass = parse("E2:1.5 B2:.5 E2:1 G2:.5 E2:.5 | A2:1.5 A2:.5 E2:1 A2:.5 B2:.5", 12, 0.78) + parse("C#3:1 r:.5 C#3:.5 A2:1 r:.5 A2:.5 | B2:1 r:.5 B2:.5 F#2:1 r:.5 F#2:.5 | G2:1.5 G2:.5 A2:1 E2:1", 24, 0.74)
    bass += parse("E2:1.5 E2:.5 | F#2:1.5 F#2:.5 | G2:1.5 G2:.5 | E2:1.5 E2:.5 | A2:1 E2:1 | D3:1.5 D3:.5 | A2:1 D3:.5 A2:.5", 42, 0.76, bar=2.0) + parse("G2:3 D3:1 | G2:3 A2:1", 56, 0.7) + parse("F#2:1.5 F#2:.5 B2:1.5 B2:.5 | E2:1.5 E2:.5 A2:1.5 A2:.5", 64, 0.76)
    bass += parse("D3:1.5 D3:.5 A2:1 D3:.5 A2:.5 | E2:1.5 B2:.5 A2:1 C#3:1 | D2:4", 72, 0.84)
    s.add("bass", s.play(I.upright, lengths(bass, 0.94), ms=5, variants=3), -21.8, send=-24, bands=[("peak", 230, -1.5, 1.0)])
    s.add("low", s.play(I.warm_bass, move([n for n in bass if n[0] >= 72 or 12 <= n[0] < 20 or 48 <= n[0] < 56], 0, 0, 0.8)), -27.5, send=-30, bands=[("lp", 300)])
    # 6. percussion grows up too
    s.add("shaker", s.hits(I.shaker, drum("x-o-x-o-", 4, 2, 0.5, 0.45) + drum("x-o-x-o-x-o-xoo-", 12, 2, 0.25, 0.5) + drum("x-o-x-o-", 24, 1, 0.5, 0.5) + drum("x-o-x-o-x-o-xoo-", 28, 2, 0.25, 0.5) + drum("x-o-x-o-", 42, 1.5, 0.5, 0.45) + drum("x-o-x-o-x-o-xoo-", 48, 2, 0.25, 0.5) + drum("x-o-x-o-", 56, 2, 0.5, 0.42) + drum("x-o-x-o-x-o-xoo-", 64, 4, 0.25, 0.52), where=0.36), -35.5, send=-16)
    s.add("kick", s.hits(I.kick, drum("x..xx...", 12, 2, 0.5, 0.66) + drum("x...x...", 24, 1, 0.5, 0.55) + drum("x..xx...", 28, 2, 0.5, 0.66) + drum("x...", 42, 2.5, 0.5, 0.6) + drum("x..xx...", 52, 1, 0.5, 0.72) + drum("x...x...", 64, 2, 0.5, 0.6) + drum("x..xx...|x..xx.o.", 72, 2, 0.5, 0.74) + [(80, 0.95)]), -24.8, send=-28)
    s.add("brush", s.hits(I.brush, drum("..x...x.|..x...x-", 12, 2, 0.5, 0.6) + drum("..x...x.", 28, 2, 0.5, 0.55) + drum("..x...x.", 48, 2, 0.5, 0.6) + drum("..x...x.|..x..xxx", 64, 2, 0.5, 0.55) + drum("..x...x.|..x...x-", 72, 2, 0.5, 0.65), late=4, where=0.05), -29, send=-12)
    s.add("claps", s.hits(I.clap, drum("......x.|......xx", 12, 2, 0.5, 0.6) + drum("..x...x.", 32, 1, 0.5, 0.55) + drum("..x...xx", 52, 1, 0.5, 0.66) + drum("..x...x.|..x...xx", 72, 2, 0.5, 0.66), where=-0.2), -30, send=-11)
    s.add("snaps", s.hits(I.snap, drum("..x...x.", 26, 0.5, 0.5, 0.6) + drum("..x...x.", 56, 2, 0.5, 0.45), where=0.2), -33, send=-12)
    s.add("tambourine", s.hits(I.tambourine, drum(".o.x.o.x", 32, 1, 0.5, 0.5) + drum(".o.x.o.x", 72, 2, 0.5, 0.55), where=0.5), -35, send=-13)
    s.add("hand drum", s.hits(I.hand_drum, drum("x..x.oo.", 48, 2, 0.5, 0.6) + drum("x..x.ooo", 68, 1, 0.5, 0.7), where=-0.3), -29.5, send=-11, bands=[("hp", 90)])
    s.add("tick", s.hits(I.block, drum("x...x...", 36, 1.5, 0.5, 0.5), where=0.4, f=1174.7), -34, send=-11)
    s.add("tock", s.hits(I.block, drum("..x...x.", 36, 1.5, 0.5, 0.45), where=-0.4, f=880.0), -34, send=-11)
    s.add("swells", s.hits(I.swell, [(at_ - 2.25 * BPM / 60, g) for at_, g in ((12, 0.8), (36, 0.5), (52, 0.7), (72, 1.0))], ms=0), -30, send=-9)
    s.add("gender", s.play(I.gender, parse("D5+A5:4", 12, 0.5) + parse("D5+A5:4", 72, 0.75) + parse("D5+A5:4", 80, 0.75), ms=8, where=-0.2), -27, send=-6)
    return s.finish(-16.0, warmth=0.35, fade=1.2, keep=True)


def effects(x):
    """Lays the sounds of the game over the music, where they happen in the picture."""
    folder, made = ROOT / "Art" / "audio", {}

    def play(name, beat, level, pan=0.0, rate=1.0, long=None, shape=None):
        """rate and shape can change along the way: [(share of its length, value), ...]"""
        if name not in made:
            made[name] = sf.read(folder / f"{name}.wav", dtype="float32")[0]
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
    play("engine_run_loop", 12, -8, 0.0, 1.25, at(4.4), [(0, 0.2), (0.1, 1), (0.94, 1), (1, 0)])
    play("engine_run_loop", 16, -1, 0.25, 1.35, at(4), [(0, 0.12), (0.55, 0.35), (0.88, 1), (1, 0.4)])
    # a photograph a year
    for b in (20, 24, 26, 28, 30, 32, 34):
        play("camera", b, -9, 0.0)
    # Daniel, being a genius
    r = rng_for("promo", "blips")
    for b, chars in ((36.0, 36), (36.0 + 1.15 * BPM / 60, 57)):
        for k in range(int(chars / 66 / 0.085)):
            play(f"blip_child_{int(r.integers(12)):02d}", b + 0.1 + k * 0.085 * BPM / 60, -10, -0.15, float(0.96 + r.random() * 0.1))
    for b in (42.75, 44.75, 46.75):
        play("card_place", b, -8, 0.3)
    for b in (44, 46):
        play("page_turn", b, -14, 0.3)
    for k in range(9):
        play("loop_tick", 48.25 + 0.4 * k, -10, 0.2, 0.9 + 0.045 * k)
    play("cheer_small", 52.1, -13)
    play("page_turn", 56, -10)
    for k in range(9):
        play("ui_tab", 56.8 + 0.4 * k, -12, -0.2, 1 + 0.03 * k)
    for k in range(8):
        play(f"ui_type_{k % 3 + 1}", 64.7 + 0.2 * k, -11, -0.3)
    play("ui_click", 67, -9, -0.3)
    play("whoosh_soft", 67.05, -7, 0.1, 0.42)
    play("bell_bus", 80.5, -8, 0.1)
    return x


if __name__ == "__main__":
    out = Path(ROOT).parent / "_ll-cache" / "film"
    x = music()
    write("promo-music", x, False, out)  # on its own, for checking the balance
    x = effects(x.copy())
    x, squeezed = master(x, False, -14.0, ceiling=-1.2)
    write("promo", x, False, out)
    print(f"promo: {len(x) / SR:.2f} s, {loudness(x):.1f} LUFS, peak {true_peak_db(x):.1f} dBTP, limiter {squeezed:.1f} dB")
