"""Flying in to Changi: the jet, its wheels, the arrivals hall, and the field beside the runway.

effects.py finishes the short sounds here and ambience.py the two places, like all their others, so
render.py makes them by name in the same way. Like everything in effects.py the short ones are mono, and
anything with a pitch uses notes from D major pentatonic.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import instruments as I
import voices
from ambience import OPEN_AIR, Scene, cricket, walk_by
from dsp import SR, convolve, curve, db, drift, fades, filt, make_ir, moving_delay, noise, pan, put, secs, still_start, times
from effects import A5, D5, D6, F5, F6, bands_of_air, glide, loop_tones, mix, room
from instruments import TAU, hz, modal, puff, wave


# ---------------------------------------------------------------- helpers

def swell(points, n):
    """A level that moves smoothly through (seconds, dB) points, the way a sound a long way off comes and goes."""
    s, v = zip(*points)
    return db(PchipInterpolator(s, v)(np.clip(times(n), s[0], s[-1])))


def fan(n, parts, r, smear=1.0, rate=8.0, loop=True):
    """The whine of a big fan. By the time it has come through rough air each tone is a soft hump, not a beep.

    parts: (Hz, level). smear: how far (in radians) the air pushes it about, up to `rate` times a second.
    """
    t = np.arange(n)
    return sum(a * np.sin(TAU * ((round(f * n / SR) / n if loop else f / SR) * t + r.random()) + smear * drift(n, rate, r, loop=loop)) for f, a in parts)


def hall(x, wet, rt, seed):
    """effects.room for a loop: what rings past the end comes round to the start."""
    ir = make_ir((rt, rt, rt * 0.75, rt * 0.4), predelay=0.008, build=0.008, width=0.0, hi=4200.0, early=0.6, seed=seed)
    return x + convolve(np.asarray(x, np.float32), ir, True)[:, 0] * db(wet)


# ---------------------------------------------------------------- the jet

def jet_cabin_loop(r):
    """Inside a jet in the cruise: the air going by outside, two engines a long way behind you, and the vents overhead.

    The hum is D and A, the notes under the theme, but it wanders a little, so it can be pitched from 0.8 to 1.15 without
    arguing with the music. The engines are never quite together, so it rises and falls about once in six seconds.
    """
    n = 12 * SR
    skin = noise(n, curve([(38, -12), (75, -4), (130, 0), (240, -1), (450, -6), (900, -14), (1800, -24), (4000, -41), (9000, -62)]), r, loop=True) * (1 + 0.05 * drift(n, 0.5, r, loop=True))
    vents = noise(n, curve([(250, -24), (550, -8), (1000, 0), (1700, -2), (2800, -11), (5500, -25), (12000, -48)]), r, loop=True) * (1 + 0.05 * drift(n, 0.4, r, loop=True))
    drone = [(73.42, 0.60), (110.0, 1.0), (146.83, 0.80), (220.0, 0.36), (293.66, 0.15)]
    hum = fan(n, drone, r, 0.8, 1.0) + 0.30 * fan(n, [(f + 1 / 6, a) for f, a in drone], r, 0.8, 1.0)
    return still_start(0.66 * skin + 0.40 * hum + 0.13 * vents)


def jet_engine_loop(r):
    """A big turbofan, from about 40 m behind: the roar of the jet, the rush of cooler air round it, and a hint of fan.

    Made to be pitched with power, from 0.5 when it's taxiing to 1.4 when it takes off.
    """
    n = 10 * SR
    roar = noise(n, curve([(30, -10), (60, -2), (110, 0), (240, -1), (480, -7), (950, -14), (2000, -25), (4500, -42), (10000, -62)]), r, loop=True) * (1 + 0.15 * drift(n, 6.0, r, loop=True))
    rush = noise(n, curve([(160, -16), (360, -4), (720, 0), (1250, -4), (2200, -14), (4500, -31), (9000, -50)]), r, loop=True) * (1 + 0.09 * drift(n, 3.0, r, loop=True))
    whine = fan(n, [(618, 1.0), (1236, 0.30), (1854, 0.08)], r, 1.1, 9.0) * (1 + 0.16 * drift(n, 1.5, r, loop=True))
    return still_start(0.85 * roar + 0.46 * rush + 0.33 * whine)


def jet_pass(r):
    """A plane on its way down to the runway, about 300 m off, while you're thinking about something else.

    Every sound left the plane before you heard it, so the pitch really falls as it goes by. The whine of the fans comes
    first, sinks through F sharp as it passes, and is the last thing left, on E, after the deep air behind it has gone.
    """
    n, lead = secs(9.8), secs(1.0)
    t = np.arange(-lead, n) / SR
    v, near, mid = 66.0, 300.0, 4.3  # metres a second, metres, seconds

    def far(s):
        return np.sqrt((v * (s - mid)) ** 2 + near ** 2)

    s = np.arange(-6.0, 12.0, 0.01)
    left = np.interp(t, s + (far(s) - near) / 343, s)  # when the sound arriving now set out
    ahead = v * (mid - t) / far(t)  # 1 when the plane is coming straight at you, -1 when it's going straight away
    m = len(t)
    fans = fan(m, [(370.0, 1.0), (370.6, 0.30), (740.0, 0.20), (741.2, 0.07)], r, 0.8, 4.0, loop=False) * np.clip(0.72 + 0.42 * ahead, 0.47, 1)
    rush = noise(m, curve([(170, -13), (380, -3), (720, 0), (1400, -6), (2800, -18), (6000, -40)]), r) * np.clip(0.72 + 0.28 * ahead, 0, 1)
    roar = noise(m, curve([(32, -10), (65, -2), (120, 0), (215, -4), (420, -15), (1000, -29), (3000, -50)]), r) * np.clip(0.50 - 0.75 * ahead, 0.08, 1) ** 1.2
    src = (0.36 * fans + 0.40 * rush * (1 + 0.12 * drift(m, 2.0, r)) + 0.95 * roar * (1 + 0.14 * drift(m, 3.0, r))).astype(np.float32)
    y = moving_delay(src, (t - left) * SR, False)[lead:]
    away, up = far(left)[lead:], 130.0  # how far off, and how high
    # the ground gives a softer copy a few thousandths of a second later, which is the hollow, turning sound of a plane overhead
    y = y + 0.32 * moving_delay(filt(y, [("lp", 1000)]), (2 * 1.6 * up / away / 343 * SR).astype(np.float32), False)
    k = np.clip((near / away) ** 2.2, 0, 1)  # the further it is, the more of the top the air takes
    y = filt(y, [("lp", 650)]) * (1 - k) + y * k
    return y * swell([(0, -60), (0.6, -33), (1.5, -15), (2.7, -5.5), (4.0, -0.5), (4.8, 0), (6.0, -2.5), (7.3, -9), (8.5, -21), (9.3, -39), (9.8, -62)], n) * (1 + 0.10 * drift(n, 1.2, r))


# ---------------------------------------------------------------- landing

def wheels_down(r):
    """The landing gear coming down, felt through the cabin floor: a pump winds up, the wind gets in, and each side locks."""
    n = secs(4.3)
    turn = glide([(0, 104), (0.40, 212), (1.3, 232), (2.45, 226), (2.75, 196), (3.2, 104)], n)
    c = np.cumsum(turn) / SR
    whirr = sum(a * wave(k * c + r.random()) for k, a in ((1, 1.0), (2, 0.55), (3, 0.30), (5, 0.10), (7, 0.04))) * (1 + 0.13 * wave(c / 9)) * (1 + 0.08 * drift(n, 9, r))
    whirr *= swell([(0, -46), (0.30, -7), (0.9, 0), (2.4, 0), (2.72, -7), (3.2, -44), (4.3, -70)], n)
    wind = noise(n, curve([(45, -9), (95, 0), (200, -1), (420, -5), (900, -13), (2000, -25), (6000, -46)]), r) * (1 + 0.14 * drift(n, 7, r))
    wind *= swell([(0, -50), (0.7, -24), (1.3, -5), (1.8, 0), (2.4, -2), (2.8, -6), (3.3, -9), (3.7, -18), (4.3, -50)], n)
    hiss = noise(n, curve([(500, -20), (1000, -4), (1700, 0), (2800, -9), (6000, -28)]), r) * swell([(0, -60), (0.8, -26), (1.6, -2), (2.0, 0), (2.8, -7), (3.5, -18), (4.3, -60)], n)

    def lock(k):
        """Something heavy and well greased going home."""
        m = secs(0.62)
        return modal(k, [(63, 0.8, 0.30), (108, 0.9, 0.25), (196, 1.0, 0.19), (322, 0.70, 0.13), (560, 0.34, 0.08), (930, 0.12, 0.045)], m, 0.004) + 0.45 * puff(m, 220, 1300, 0.05, r, 0.003)
    latch = modal(1, [(148, 0.8, 0.07), (291, 0.5, 0.05), (640, 0.16, 0.03)], secs(0.15), 0.003)
    return mix(4.3, (0.03, latch, 0.20), (0, whirr, 0.095), (0, wind, 0.150), (0, hiss, 0.030), (2.72, lock(1.0), 0.70), (3.17, lock(0.93), 0.58))


def wheels_touch(r):
    """Tyres meeting the runway: they go from still to very fast in no time, one side and then the other, and the plane sits down."""
    n = secs(1.65)

    def chirp(k):
        m = secs(0.11)
        c = np.cumsum(glide([(0, 930 * k), (0.025, 1180 * k), (0.105, 840 * k)], m)) / SR + 0.08 * drift(m, 60, r)
        rub = noise(m, curve([(350, -18), (700, -4), (1100, 0), (1700, -8), (3300, -28)]), r)
        return (0.70 * wave(c) + 0.17 * wave(2 * c) + 0.42 * rub) * glide([(0, 0), (0.008, 0.8), (0.025, 1), (0.065, 0.35), (0.105, 0)], m)

    def sit(k):
        m = secs(0.7)
        return modal(k, [(46, 0.8, 0.42), (74, 1.0, 0.32), (128, 0.60, 0.20), (236, 0.30, 0.11), (470, 0.10, 0.05)], m, 0.006) + 0.20 * puff(m, 120, 800, 0.08, r, 0.004)
    rumble = noise(n, curve([(32, -9), (60, 0), (110, 0), (210, -4), (450, -12), (1000, -22), (2500, -38)]), r) * (1 + 0.22 * drift(n, 13, r))
    rumble *= swell([(0, -40), (0.05, -8), (0.20, 0), (0.45, -2), (0.9, -10), (1.3, -22), (1.65, -50)], n)
    air = noise(n, curve([(300, -14), (700, 0), (1300, -4), (2600, -16), (6000, -36)]), r) * swell([(0, -40), (0.08, -4), (0.25, 0), (0.7, -10), (1.2, -26), (1.65, -60)], n)
    return mix(1.65, (0.012, chirp(1.0), 0.40), (0.178, chirp(1.07), 0.36), (0.015, sit(1.0), 0.46), (0.181, sit(0.93), 0.58), (0, rumble, 0.18), (0, air, 0.022))


def runway_roll_loop(r):
    """Rolling fast along a runway, from inside: a low rumble, and a soft double knock at every joint between the slabs.

    Made to be pitched with speed, from 0.5 to 1.3, so the joints slow down as the plane does. No two are quite the same.
    """
    n = 8 * SR
    rumble = noise(n, curve([(32, -9), (60, 0), (110, 0), (220, -4), (460, -12), (1000, -21), (2400, -34), (6000, -54)]), r, loop=True) * (1 + 0.15 * drift(n, 5.0, r, loop=True))
    trim = noise(n, curve([(400, -20), (850, -3), (1400, 0), (2200, -8), (4500, -28), (9000, -48)]), r, loop=True) * np.clip(0.7 + 0.35 * drift(n, 9.0, r, loop=True), 0.05, 2.2)  # lockers and seat backs, trembling
    joints, count = np.zeros(n), 46
    for k in range(count):
        g, f = r.uniform(0.62, 1.0), 1 + 0.03 * r.normal()
        for late, level in ((0.0, 1.0), (0.029, 0.7)):  # the front wheels of the leg, then the back ones
            c = modal(f, [(60, 0.8, 0.12), (103, 0.95, 0.11), (186, 1.0, 0.095), (322, 0.70, 0.065), (570, 0.30, 0.040), (980, 0.08, 0.020)], secs(0.2), 0.004) + 0.40 * puff(secs(0.2), 220, 1300, 0.030, r, 0.002)
            put(joints, (k + 0.03 * r.normal()) * n / count + late * SR, c * g * level, True)
    return still_start(0.23 * rumble + 0.040 * trim + 0.80 * joints)


def thrust_reverse(r):
    """The engines push back. A rush of air that swells, shudders a little, and lets go."""
    n = secs(4.7)
    deep = noise(n, curve([(32, -10), (62, 0), (125, -1), (270, -7), (700, -22), (2500, -48)]), r) * swell([(0, -44), (0.5, -17), (1.2, -3.5), (1.9, 0), (2.7, -4), (3.7, -17), (4.7, -52)], n)
    roar = noise(n, curve([(130, -15), (260, -3), (480, 0), (900, -5), (2000, -18), (5000, -38)]), r) * swell([(0, -52), (0.6, -20), (1.35, -3.5), (1.95, 0), (2.6, -5), (3.6, -21), (4.7, -58)], n)
    rush = noise(n, curve([(450, -20), (850, -4), (1450, 0), (2400, -8), (5000, -26)]), r) * swell([(0, -60), (0.8, -25), (1.5, -4), (2.0, 0), (2.5, -7), (3.3, -23), (4.7, -64)], n)
    c = np.cumsum(glide([(0, 214), (0.5, 240), (1.75, 366), (2.15, 370), (3.3, 268), (4.7, 176)], n)) / SR
    whine = (wave(c + 0.12 * drift(n, 9, r)) + 0.30 * wave(2 * c + 0.2 * drift(n, 9, r))) * swell([(0, -40), (0.6, -9), (1.6, 0), (2.2, -2), (3.2, -15), (4.7, -58)], n)
    return (0.42 * deep + 0.46 * roar + 0.15 * rush) * (1 + 0.13 * drift(n, 11, r)) + 0.075 * whine


# ---------------------------------------------------------------- on board and in the terminal

def tongue(m, seconds, r, soft=0.004):
    """A small bronze tongue under a felt hammer: the voice of the game's own chimes. Two bars a hair apart make it glow."""
    n = secs(seconds)
    y = modal(hz(m), [(1, 1.0, seconds * 1.10, 2.2, 0.30), (2.0, 0.10, seconds * 0.55, 2.6), (2.74, 0.055, seconds * 0.28), (0.5, 0.10, seconds * 0.45)], n, soft)
    return fades(y + 0.035 * puff(n, 300, 1700, 0.02, r, 0.002), 0, seconds * 0.35)


def cabin_chime(r):
    """Bing, bong. The theme's first reach, from D up to A, sung back down: always the way home in this game."""
    return room(mix(1.5, (0, tongue(A5, 1.30, r), 0.72), (0, I.kalimba(A5, 0.3, 0.45, r), 0.16), (0.40, tongue(D5, 1.55, r), 1.0), (0.40, I.kalimba(D5, 0.4, 0.45, r), 0.20)), -19, 0.45, "cabin", extra=0.0)


def papi_good(r):
    """You're on the right path. A tick that steps up to D, so small that hearing it often is a pleasure."""
    n = secs(0.3)
    tick = modal(hz(A5), [(1, 0.55, 0.045), (2.6, 0.08, 0.016)], n, 0.0016) + 0.05 * puff(n, 900, 3200, 0.006, r, 0.001)
    note = modal(hz(D6), [(1, 1.0, 0.21), (2.0, 0.07, 0.08), (0.5, 0.12, 0.09)], n, 0.0030)
    return mix(0.3, (0, tick, 0.6), (0.034, note, 0.8))


def gate_open(r):
    """Beep-beep, come on in: two glass gates slide apart on little motors and come to rest."""
    def beep(m, seconds):
        n = secs(seconds)
        t = times(n)
        return fades(np.sin(TAU * hz(m) * t) + 0.09 * np.sin(TAU * 2 * hz(m) * t) + 0.05 * np.sin(TAU * 3 * hz(m) * t), 0.006, 0.035)
    n = secs(0.95)
    c = np.cumsum(glide([(0, 150), (0.12, 262), (0.42, 276), (0.62, 140)], n)) / SR
    move = glide([(0.02, 0), (0.12, 1), (0.42, 0.8), (0.62, 0)], n)
    motor = sum(a * wave(k * c + r.random()) for k, a in ((1, 1.0), (2, 0.5), (3, 0.28), (5, 0.10))) * move
    slide = noise(n, curve([(120, -14), (300, -2), (700, 0), (1500, -7), (3500, -22), (9000, -44)]), r) * move
    air = bands_of_air(n, r, [(1500, 0.6, [(0.0, 0), (0.05, 0.7), (0.20, 0.25), (0.55, 0.10), (0.68, 0)])])
    rest = modal(1, [(118, 1.0, 0.10), (224, 0.6, 0.07), (520, 0.22, 0.04), (1240, 0.05, 0.02)], secs(0.2), 0.004) + 0.16 * puff(secs(0.2), 220, 1400, 0.03, r, 0.002)
    return room(mix(1.0, (0, beep(D6, 0.085), 0.36), (0.125, beep(F6, 0.12), 0.38), (0.18, motor, 0.065), (0.18, slide, 0.125), (0.18, air, 0.085), (0.79, rest, 0.42), (0.815, rest, 0.20)), -17, 0.5, "arrivals", extra=0.05)


def belt_loop(r):
    """A luggage belt, a few metres away: a soft motor, and rubber plates that shuffle over each other as they go round."""
    n = 9 * SR
    motor = loop_tones(n, [(49, 0.40), (98, 0.80), (147, 0.60), (196, 0.40), (294, 0.20), (392, 0.08)], r) * (1 + 0.05 * drift(n, 0.7, r, loop=True))
    gears = fan(n, [(233, 1.0), (466, 0.30)], r, 0.8, 7.0) * (1 + 0.15 * drift(n, 2.0, r, loop=True))
    rubber = noise(n, curve([(70, -12), (150, -2), (320, 0), (750, -7), (1800, -20), (5000, -42)]), r, loop=True) * (1 + 0.10 * drift(n, 2.5, r, loop=True))
    plates, count = np.zeros(n), 20
    for k in range(count):
        f, m = float(np.exp(r.normal(0, 0.10))), secs(0.46)
        rub = bands_of_air(m, r, [(520 * f, 0.55, [(0, 0), (0.09, 0.9), (0.20, 0.45), (0.40, 0)]), (1150 * f, 0.50, [(0.03, 0), (0.13, 0.6), (0.24, 0.25), (0.38, 0)])])
        tap = modal(f, [(176, 0.9, 0.07), (348, 0.55, 0.05), (820, 0.17, 0.03)], secs(0.12), 0.003) + 0.22 * puff(secs(0.12), 350, 1700, 0.022, r, 0.002)
        at = (k + 0.05 * r.normal()) / count * n
        put(plates, at, rub * r.uniform(0.30, 0.52), True)
        put(plates, at + 0.21 * SR, tap * r.uniform(0.22, 0.50), True)
    return still_start(hall(0.24 * motor + 0.10 * gears + 0.34 * rubber + 0.62 * plates, -15, 1.1, "belts"))


def case_down(r):
    """Got it. A suitcase slides off the belt, there's a breath while it's in the air, and it lands on its wheels, back pair first."""
    n = secs(0.8)
    slide = noise(n, curve([(180, -12), (450, -1), (900, 0), (1900, -9), (5000, -30)]), r) * glide([(0, 0), (0.03, 0.8), (0.12, 1), (0.20, 0.25), (0.26, 0)], n) * (1 + 0.25 * drift(n, 22, r))
    grab = modal(1, [(410, 0.5, 0.035), (960, 0.3, 0.02), (1720, 0.10, 0.012)], secs(0.08), 0.0015) + 0.25 * puff(secs(0.08), 600, 2600, 0.012, r, 0.001)
    cloth = puff(secs(0.3), 260, 1500, 0.16, r, 0.05)

    def wheels(k):
        m = secs(0.32)  # hard little wheels, and a box full of clothes on top of them
        return modal(k, [(104, 0.9, 0.13), (171, 1.0, 0.11), (318, 0.60, 0.07), (640, 0.32, 0.045), (1180, 0.13, 0.028), (2050, 0.04, 0.015)], m, 0.0018) + 0.30 * puff(m, 300, 2400, 0.022, r, 0.001)
    lay = [(0, slide, 0.16), (0.0, grab, 0.26), (0.16, cloth, 0.07), (0.44, wheels(1.0), 0.90), (0.522, wheels(1.09), 0.66)]
    lay += [(0.60 + 0.045 * i, wheels(1.35 + 0.05 * i), 0.10 - 0.03 * i) for i in range(3)]  # they roll a little and stop
    return room(mix(0.82, *lay), -19, 0.5, "arrivals", extra=0.0)


# ---------------------------------------------------------------- places

ARRIVALS = dict(rt=(3.0, 3.0, 2.2, 0.9), predelay=0.030, build=0.030, width=0.80, early=0.35, hi=4600)


def trolley(r):
    """A luggage trolley going by: small wheels on a smooth floor, and a basket that rattles over the joins in it."""
    d = float(r.uniform(6.0, 9.0))
    n = secs(d)
    near = np.exp(-(np.linspace(-1, 1, n) * 2.0) ** 2)
    out = 0.50 * noise(n, curve([(120, -12), (260, -2), (520, 0), (1100, -8), (2400, -20), (6000, -42)]), r) * (1 + 0.18 * drift(n, 8, r))
    at, gap = float(r.uniform(0.1, 0.5)), float(r.uniform(0.52, 0.66))
    while at < d - 0.4:
        for late, g in ((0.0, 1.0), (0.31 * gap + 0.12, 0.7)):  # front wheels, back wheels
            c = modal(1, [(228, 0.7, 0.05), (505, 0.45, 0.035), (1130, 0.22, 0.03), (1910, 0.09, 0.022)], secs(0.09), 0.0015) + 0.25 * puff(secs(0.09), 400, 2400, 0.014, r, 0.001)
            put(out, (at + late + 0.01 * r.normal()) * SR, c * g * r.uniform(0.5, 1.0), False)
        at += gap * r.uniform(0.94, 1.06)
    return fades(out * near, 0.4, 0.4)


def pulled(r):
    """Somebody's suitcase, rolling along behind them."""
    d = float(r.uniform(4.0, 6.5))
    n = secs(d)
    out = 0.34 * noise(n, curve([(200, -12), (480, -1), (900, 0), (1800, -9), (4500, -28)]), r) * (1 + 0.2 * drift(n, 12, r))
    at, gap = 0.1, float(r.uniform(0.23, 0.29))
    while at < d - 0.2:
        put(out, at * SR, (modal(1, [(342, 0.7, 0.028), (760, 0.4, 0.020), (1620, 0.12, 0.012)], secs(0.05), 0.0012) + 0.25 * puff(secs(0.05), 500, 2600, 0.009, r, 0.001)) * r.uniform(0.35, 1.0), False)
        at += gap * r.uniform(0.93, 1.07)
    return fades(out * np.exp(-(np.linspace(-1, 1, n) * 1.9) ** 2), 0.3, 0.3)


def arrivals():
    """The arrivals hall in the evening: one big, soft room, and everybody in it on the way to somebody."""
    s = Scene("amb_arrivals", 44, ARRIVALS)
    s.add(s.bed([(38, -9), (75, -1), (150, 0), (380, -6), (950, -14), (2500, -27), (7000, -46)], 0.65, [(0.08, 0.10), (0.4, 0.04)]), -35)
    s.add(s.bed([(350, -22), (900, -5), (1800, 0), (3600, -9), (8000, -26), (16000, -46)], 0.75, [(0.1, 0.08)]), -45)
    talk = voices.murmur(s.n, 26, "adults", s.r, rate=4.5, talk=0.5) * np.clip(0.80 + 0.28 * drift(s.n, 0.12, s.r, True), 0.1, 2)[:, None]
    s.add(talk.astype(np.float32), -36.5, 0, [("hp", 190), ("lp", 1900), ("peak", 620, -1.5, 0.8)])
    kids = voices.murmur(s.n, 4, "children", s.r, rate=4.2, talk=0.3) * np.clip(0.45 + 0.6 * drift(s.n, 0.1, s.r, True), 0.03, 2)[:, None]
    s.add(kids.astype(np.float32), -44, 2, [("hp", 260), ("lp", 1800)])
    # an escalator: its motor, and the steps folding away one by one
    motor = loop_tones(s.n, [(50, 0.6), (100, 1.0), (150, 0.45), (200, 0.32), (300, 0.14)], s.r) * (1 + 0.07 * drift(s.n, 0.6, s.r, True))
    s.add(pan(motor, 0.55), -43, -8)
    b, steps = s.blank(), 44 * 2
    for k in range(steps):
        c = modal(1, [(174, 0.7, 0.035), (392, 0.4, 0.022), (880, 0.12, 0.013)], secs(0.08), 0.002) + 0.35 * puff(secs(0.08), 450, 2000, 0.013, s.r)
        put(b, (k / steps * 44 + 0.004 * s.r.normal()) * SR, pan(c * s.r.uniform(0.7, 1), 0.55), True)
    s.add(b, -47, -6, [("lp", 2400)])
    s.add(s.scatter(trolley, 5, 6.0, 0.75, 7), -37.5, -5, [("lp", 3800)])
    s.add(s.scatter(pulled, 5, 6.5, 0.75, 7), -39, -6, [("lp", 3800)])
    s.add(s.scatter(lambda r: walk_by(r, 10), 7, 4.0), -39, -5, [("lp", 4200)])
    # a speaker a long way across the hall clears its throat: three notes of the theme, going up
    b = s.blank()
    for t, side, k in ((7.5, -0.35, 1.0), (30.0, 0.25, 0.55)):
        put(b, t * SR, pan(mix(2.6, *[(0.40 * i, tongue(m, 1.5, s.r, 0.012), g) for i, (m, g) in enumerate(((F5, 0.8), (A5, 0.9), (D6, 1.0)))]) * k, side), True)
    s.add(b, -42, 4, [("lp", 2200)])
    s.finish(-29.0, still=True)


def runway():
    """A field beside the runway at dusk: crickets, a warm breeze in long grass, and an airfield a very long way off."""
    s = Scene("amb_runway", 44, OPEN_AIR)
    s.add(s.bed([(42, -11), (85, -2), (170, 0), (400, -5), (950, -14), (2400, -30), (7000, -54)], 0.6, [(0.10, 0.32), (0.5, 0.10)]), -35)
    s.add(s.bed([(450, -26), (1200, -7), (2600, 0), (5500, -3), (10000, -14), (16000, -30)], 0.75, [(0.16, 0.45), (2.6, 0.14)]), -41.5)
    for carrier, rate, side, lev in ((5150, 1.42, -0.55, -46), (5620, 1.64, 0.5, -45), (6180, 1.27, 0.12, -47), (6900, 1.86, -0.25, -50)):
        s.add(pan(cricket(s.r, s.n, carrier, rate), side), lev, -8)
    # the airfield: one jet waiting with its engines turning, and one that goes
    wait = noise(s.n, curve([(45, -6), (90, 0), (180, -2), (380, -10), (850, -24), (2000, -48)]), s.r, True) * (1 + 0.22 * drift(s.n, 0.35, s.r, True))
    s.add(pan(wait, -0.35), -40, -10)
    s.add(pan(fan(s.n, [(293.7, 1.0), (587.3, 0.20)], s.r, 1.2, 5.0) * np.clip(0.55 + 0.5 * drift(s.n, 0.2, s.r, True), 0.05, 2), -0.35), -50, -6)
    n = secs(18)
    go = noise(n, curve([(38, -6), (75, 0), (150, -1), (320, -7), (700, -17), (1600, -36)]), s.r) * swell([(0, -56), (3, -30), (6, -11), (9, 0), (11.5, -4), (14.5, -20), (18, -56)], n) * (1 + 0.18 * drift(n, 1.4, s.r))
    way = (np.linspace(-0.45, 0.65, n) + 1) * np.pi / 4
    b = s.blank()
    put(b, 14.0 * SR, np.stack([go * np.cos(way), go * np.sin(way)], 1).astype(np.float32), True)
    s.add(b, -36, -8)
    s.finish(-29.0, still=True)


PLACES = {"amb_arrivals": arrivals, "amb_runway": runway}
