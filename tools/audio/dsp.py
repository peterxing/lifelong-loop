"""Signal tools for Lifelong Loop's audio: filters, reverb, tape, dynamics, loudness and file writing.

Everything here is plain numpy and scipy, so the whole soundtrack can be rebuilt from source.

Loops are treated as circles. A note that rings past the end of a loop is added to its start, filters
and reverbs run round the circle, and every slow modulation completes a whole number of turns. That is
why the loops have no seam: there is no end for one to be at.

Audio arrays are float32. Mono is shape (n,), stereo is (n, 2).
"""
import os

for _v in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import ctypes
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import fft as sfft
from scipy import ndimage, signal

SR = 48000
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Art" / "audio"
CACHE = ROOT.parent / "_ll-cache"
PREVIEWS = CACHE / "previews"


# ---------------------------------------------------------------- small helpers

def db(x):
    """Decibels to gain."""
    return 10.0 ** (x / 20.0)


def to_db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


def rng_for(*name):
    """A random generator that depends only on the name, so every render is identical."""
    return np.random.default_rng(zlib.crc32(":".join(map(str, name)).encode()))


def secs(s):
    return max(1, int(round(s * SR)))


def times(n):
    return np.arange(n) / SR


def rms(x):
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-30))


def fades(x, a=0.001, r=0.01):
    """Raised-cosine fade in and out, in place, so nothing starts or stops with a click."""
    n = len(x)
    for k, side in ((min(n, secs(a)) if a else 0, 0), (min(n, secs(r)) if r else 0, 1)):
        if k > 1:
            w = 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
            w = w if x.ndim == 1 else w[:, None]
            if side:
                x[n - k:] *= w[::-1]
            else:
                x[:k] *= w
    return x


def pan(x, p):
    """Constant-power pan of a mono sound: -1 left, 0 middle, 1 right."""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1).astype(np.float32)


def put(buf, start, sig, loop):
    """Add sig into buf at a sample position, wrapping round the end when it is a loop."""
    n, start = len(buf), int(round(start))
    if loop:
        start %= n
        while len(sig):
            k = min(len(sig), n - start)
            buf[start:start + k] += sig[:k]
            sig, start = sig[k:], 0
    else:
        if start < 0:
            sig, start = sig[-start:], 0
        k = min(len(sig), n - start)
        if k > 0:
            buf[start:start + k] += sig[:k]


# ---------------------------------------------------------------- filters

def rbj(kind, f0, gain=0.0, q=0.707):
    """One second-order section (the well-known Audio EQ Cookbook forms)."""
    w = 2 * np.pi * min(f0, SR * 0.49) / SR
    c, al, a = np.cos(w), np.sin(w) / (2 * q), 10 ** (gain / 40)
    if kind == "lp":
        b0, b1, b2, a0, a1, a2 = (1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al
    elif kind == "hp":
        b0, b1, b2, a0, a1, a2 = (1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + al, -2 * c, 1 - al
    elif kind == "bp":
        b0, b1, b2, a0, a1, a2 = al, 0, -al, 1 + al, -2 * c, 1 - al
    elif kind == "peak":
        b0, b1, b2, a0, a1, a2 = 1 + al * a, -2 * c, 1 - al * a, 1 + al / a, -2 * c, 1 - al / a
    elif kind in ("low", "high"):
        s, r = 1 if kind == "low" else -1, 2 * np.sqrt(a) * al
        b0 = a * ((a + 1) - s * (a - 1) * c + r)
        b1 = 2 * s * a * ((a - 1) - s * (a + 1) * c)
        b2 = a * ((a + 1) - s * (a - 1) * c - r)
        a0 = (a + 1) + s * (a - 1) * c + r
        a1 = -2 * s * ((a - 1) + s * (a + 1) * c)
        a2 = (a + 1) + s * (a - 1) * c - r
    else:
        raise ValueError(kind)
    return np.array([b0, b1, b2, a0, a1, a2]) / a0


def sections(bands):
    """bands: list of (kind, freq[, gain dB[, Q]])."""
    return np.array([rbj(*b) for b in bands])


def filt(x, bands):
    """Causal filter for one-shot sounds."""
    return signal.sosfilt(sections(bands), x, axis=0).astype(x.dtype)


def eq(x, bands, loop=True):
    """The same filters, run round the circle for loops."""
    if not bands:
        return x
    sos = sections(bands)
    if not loop:
        return signal.sosfilt(sos, x, axis=0).astype(np.float32)
    return apply_response(x, loop_response(sos, len(x)))


def loop_response(sos, n):
    """The filters' frequency response at every bin of an n-sample loop (worked out on a finer-than-needed grid)."""
    z = np.exp(-1j * np.pi * np.arange(32769) / 32768)
    h = np.ones(len(z), np.complex128)
    for b0, b1, b2, _, a1, a2 in sos:
        h *= (b0 + z * (b1 + z * b2)) / (1 + z * (a1 + z * a2))
    at, grid = np.arange(n // 2 + 1) * (65536 / n), np.arange(32769)
    return (np.interp(at, grid, h.real) + 1j * np.interp(at, grid, h.imag)).astype(np.complex64)


def apply_response(x, h):
    """Multiply the spectrum of a loop by h (real or complex, one value per rfft bin)."""
    n = len(x)
    if x.ndim == 1:
        return sfft.irfft(sfft.rfft(x.astype(np.float32)) * h, n).astype(np.float32)
    out = np.empty_like(x, np.float32)
    for c in range(x.shape[1]):
        out[:, c] = sfft.irfft(sfft.rfft(x[:, c].astype(np.float32)) * h, n)
    return out


def curve(points):
    """A function of frequency from (Hz, dB) points, straight lines on a log-frequency axis.

    Beyond the first and last points it keeps falling, by at least 12 dB an octave.
    """
    f, g = np.log([p[0] for p in points]), np.array([p[1] for p in points], float)
    per = 12 / np.log(2)
    a = max((g[1] - g[0]) / (f[1] - f[0]), per) if len(f) > 1 else per
    b = min((g[-1] - g[-2]) / (f[-1] - f[-2]), -per) if len(f) > 1 else -per
    f = np.concatenate([[np.log(5.0)], f, [np.log(30000.0)]])
    g = np.concatenate([[g[0] - a * (f[1] - f[0])], g, [g[-1] + b * (f[-1] - f[-2])]])
    return lambda x: db(np.interp(np.log(np.maximum(x, 1.0)), f, g))


# ---------------------------------------------------------------- noise and slow movement

def noise(n, shape, rng, loop=False):
    """Noise with a chosen spectrum, unit RMS. With loop=True it is perfectly periodic."""
    m = n if loop else sfft.next_fast_len(n + 256)
    f = sfft.rfftfreq(m, 1 / SR)
    s = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))) * shape(f)
    s[0] = 0
    x = sfft.irfft(s, m)[:n]
    return (x / rms(x)).astype(np.float32)


def drift(n, rate, rng, loop=False, lo=0.0):
    """Smooth random movement with unit RMS, wandering at up to `rate` Hz."""
    m = n if loop else sfft.next_fast_len(int(n + SR / max(rate, 0.01)))
    k = max(2, int(np.ceil(rate * m / SR)) + 1)
    k0 = max(1, int(lo * m / SR))
    s = np.zeros(m // 2 + 1, np.complex64)
    j = np.arange(k0, min(k + k0, len(s)))
    s[j] = (rng.standard_normal(len(j)) + 1j * rng.standard_normal(len(j))) * np.cos(np.pi / 2 * (j - k0) / len(j))
    x = sfft.irfft(s, m)[:n]
    return (x / rms(x)).astype(np.float32)


# ---------------------------------------------------------------- space

def make_ir(rt=(2.4, 2.2, 1.6, 0.8), predelay=0.016, build=0.014, width=0.75, lo=190.0, hi=7200.0,
            early=0.5, seed="hall"):
    """A stereo room built from shaped noise.

    rt: seconds for the sound to fall 60 dB in four bands (below 250 Hz, to 1.5 kHz, to 5 kHz, above).
    width: how different left and right are (0 is mono, 1 is unrelated).
    """
    rng = rng_for("ir", seed)
    n = sfft.next_fast_len(secs(predelay + max(rt) * 1.15))
    f = sfft.rfftfreq(n, 1 / SR)
    lf = np.log2(np.maximum(f, 1.0))
    edges = np.log2([250.0, 1500.0, 5000.0])
    up = [0.5 + 0.5 * np.sin(np.pi / 2 * np.clip((lf - e) / 0.6, -1, 1)) for e in edges]
    masks = [1 - up[0], up[0] * (1 - up[1]), up[1] * (1 - up[2]), up[2]]
    t = times(n)
    ms = []
    for _ in range(2):
        s = sfft.rfft(rng.standard_normal(n))
        ms.append(sum(sfft.irfft(s * m, n) * np.exp(-6.908 * t / r) for m, r in zip(masks, rt)))
    ms = np.array(ms) * (1 - np.exp(-t / build))
    if early:
        for c in range(2):
            for k in range(11):
                at = secs(0.004 + 0.066 * ((k + rng.random()) / 11) ** 1.3)
                ms[c][at] += early * 9 * rng.choice([-1, 1]) * (0.82 ** k)
    ir = np.stack([ms[0] + width * ms[1], ms[0] - width * ms[1]], 1)
    ir = np.roll(ir, secs(predelay), 0)
    ir[:secs(predelay)] = 0
    ir = signal.sosfilt(sections([("hp", lo), ("lp", hi, 0, 0.6), ("high", 3200, -3.0)]), ir, axis=0)
    fades(ir, 0, 0.12)
    return (ir / np.sqrt(np.mean(np.sum(ir ** 2, 0)))).astype(np.float32)


def ringing(ir, lo=200.0, hi=3000.0):
    """How much a room lifts a held note (dB, average over the range where tunes live).

    A room holds on to low and middle notes far longer than high ones, so its total energy says little about
    how loud it is behind a melody. Music sets its reverb by this number.
    """
    n = sfft.next_fast_len(len(ir))
    f = sfft.rfftfreq(n, 1 / SR)
    k = (f > lo) & (f < hi)
    return float(10 * np.log10(np.mean([np.mean(np.abs(sfft.rfft(ir[:, c], n))[k] ** 2) for c in range(2)])))


def convolve(x, ir, loop):
    """Reverb. For loops the tail comes round to the start; otherwise it is cut to x's length."""
    n = len(x)
    out = np.empty((n, 2), np.float32)
    for c in range(2):
        src = x if x.ndim == 1 else x[:, c]
        y = signal.oaconvolve(src.astype(np.float32), ir[:, c])
        out[:, c] = y[:n]
        if loop:
            tail = y[n:]
            while len(tail):
                k = min(n, len(tail))
                out[:k, c] += tail[:k]
                tail = tail[k:]
    return out


def moving_delay(x, d, loop):
    """Read x through a delay of d samples that may change over time (cubic interpolation)."""
    n, out = len(x), np.empty_like(x, np.float32)
    pad = int(np.max(d)) + 4
    if loop:
        src = np.concatenate([x[-pad:], x, x[:4]])
    else:
        z = np.zeros((pad,) + x.shape[1:], np.float32)
        src = np.concatenate([z, x, z[:4]])
    for s in range(0, n, 1 << 17):
        e = min(n, s + (1 << 17))
        p = np.arange(s, e) - (d[s:e] if np.ndim(d) else d) + pad
        i = p.astype(np.int64)
        u = (p - i).astype(np.float32)
        a, b, c, g = src[i - 1], src[i], src[i + 1], src[i + 2]
        if x.ndim == 2:
            u = u[:, None]
        out[s:e] = b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - g + u * (3 * (b - c) + g - a)))
    return out


def chorus(x, loop, rate=0.55, depth=1.9, base=11.0, mix=0.35, seed="chorus"):
    """Two gently moving copies, one leaning left and one right. depth and base in ms."""
    n = len(x)
    if x.ndim == 1:
        x = np.stack([x, x], 1) * np.float32(0.7071)
    t = np.arange(n) / n
    out = x * np.float32(1 - 0.4 * mix)
    phase = rng_for(seed).random() * 2 * np.pi
    for c in range(2):
        turns = max(1, round((rate * (1 + 0.23 * c)) * n / SR))
        d = (base + 2.7 * c + depth * np.sin(2 * np.pi * turns * t + phase + c * 1.9)) * SR / 1000
        wet = moving_delay(x[:, c] * 0.65 + x[:, 1 - c] * 0.35, d, loop)
        out[:, c] += np.float32(mix) * wet
    return out


def echo(x, loop, seconds, feedback=0.35, taps=4, dark=3200.0):
    """Tape-like echoes that hop from side to side, each darker than the last. Returns only the echoes."""
    n, d = len(x), secs(seconds)
    m = n if loop else sfft.next_fast_len(n + d * taps)
    h = loop_response(sections([("lp", dark), ("hp", 220)]), m)
    turn = np.exp(-2j * np.pi * ((np.arange(m // 2 + 1) * d) % m) / m).astype(np.complex64) * h
    same, other, g = 0, 0, turn
    for k in range(1, taps + 1):
        if k % 2:
            other = other + g
        else:
            same = same + g
        g = g * turn * np.complex64(feedback)
    s = [sfft.rfft(x[:, c].astype(np.float32), m) for c in range(2)]
    return np.stack([sfft.irfft(s[c] * same + s[1 - c] * other, m)[:n] for c in range(2)], 1).astype(np.float32)


# ---------------------------------------------------------------- tape and dynamics

def oversampled(x, fn, loop):
    """Run a distortion at twice the sample rate so it adds warmth, not aliases."""
    y = np.empty_like(x, np.float32)
    for c in range(x.shape[1] if x.ndim == 2 else 1):
        a = x[:, c] if x.ndim == 2 else x
        n = len(a)
        pad = 0 if loop else 512
        m = n if loop else sfft.next_fast_len(n + 2 * pad)
        src = a if loop else np.concatenate([np.zeros(pad, np.float32), a, np.zeros(m - n - pad, np.float32)])
        s = sfft.rfft(src.astype(np.float32))
        big = np.zeros(m + 1, np.complex64)
        big[:len(s)] = s
        up = sfft.irfft(big, 2 * m) * 2
        s = sfft.rfft(fn(up).astype(np.float32))[:m // 2 + 1]
        r = sfft.irfft(s, m)[pad:pad + n] * 0.5
        if x.ndim == 2:
            y[:, c] = r
        else:
            y[:] = r
    return y


def tape(x, loop, drive=0.6, bias=0.06, wow=0.0, seed="tape"):
    """Soft saturation with a little even harmonic, and optional slow pitch wander (wow in ms)."""
    if wow:
        n = len(x)
        d = 2.0 + wow * (0.8 * drift(n, 0.7, rng_for(seed, "wow"), loop) + 0.12 * drift(n, 7, rng_for(seed, "fl"), loop, lo=4))
        x = moving_delay(x, np.maximum(d, 0.2) * SR / 1000, loop)
    if not drive:
        return x
    g, off = 1.0 + 1.6 * drive, np.tanh(bias)
    slope = g * (1 - off ** 2)
    return oversampled(x, lambda v: (np.tanh(v * g + bias) - off) / slope, loop)


def glue(x, loop, threshold=-22.0, ratio=2.0, attack=0.018, release=0.22, knee=8.0):
    """Gentle bus compression with separate attack and release, worked out a thousand times a second."""
    n, hop = len(x), 48
    m = int(np.ceil(n / hop))
    p = np.zeros(m * hop, np.float32)
    p[:n] = np.mean(np.square(x), 1) if x.ndim == 2 else np.square(x)
    p = p.reshape(m, hop).mean(1)
    lev = 10 * np.log10(ndimage.uniform_filter1d(p.astype(np.float64), 12, mode="wrap" if loop else "nearest") + 1e-12)
    over = lev - threshold
    k = knee / 2
    red = np.where(over <= -k, 0.0, np.where(over >= k, over, (over + k) ** 2 / (2 * knee))) * (1 - 1 / ratio)
    ka, kr = np.exp(-1 / (attack * 1000)), np.exp(-1 / (release * 1000))
    r = red.tolist()
    s, out = 0.0, [0.0] * m
    for _ in range(2 if loop else 1):
        for i, v in enumerate(r):
            c = ka if v > s else kr
            s = v + c * (s - v)
            out[i] = s
    c = (np.arange(m) + 0.5) * hop
    g = db(-np.array(out))
    if loop:
        g = np.interp(np.arange(n), np.concatenate([[c[-1] - n], c, [c[0] + n]]), np.concatenate([[g[-1]], g, [g[0]]]))
    else:
        g = np.interp(np.arange(n), c, g)
    g = g.astype(np.float32)
    return x * (g[:, None] if x.ndim == 2 else g), max(out)


def peak_track(x, loop=False, up=4, above=0.0):
    """The true (between-sample) peak around every sample, all channels together.

    Stretches whose samples all stay below `above` are not worth oversampling; they keep their sample peaks.
    """
    n, a = len(x), x if x.ndim == 2 else x[:, None]
    out = np.abs(a).max(1).astype(np.float32)
    pad, block = 64, 1 << 14
    for s in range(0, n, block):
        e = min(n, s + block)
        if out[max(0, s - 8):e + 8].max() < above:
            continue
        idx = np.arange(s - pad, e + pad)
        seg = a[idx % n] if loop else a[np.clip(idx, 0, n - 1)] * ((idx >= 0) & (idx < n))[:, None]
        y = np.abs(signal.resample_poly(seg.astype(np.float64), up, 1, axis=0)).max(1)
        y = np.maximum(y, np.roll(y, 1))
        out[s:e] = y[:len(y) // up * up].reshape(-1, up).max(1)[pad:pad + e - s]
    return out


def true_peak_db(x, loop=False):
    return float(to_db(peak_track(x, loop, 8, above=float(np.abs(x).max()) * 0.7).max()))


def limit(x, loop, ceiling=-1.5, look=0.005):
    """Look-ahead limiter that works on true peaks, so nothing pokes over between samples."""
    g = np.minimum(1.0, db(ceiling) / np.maximum(peak_track(x, loop, 4, above=db(ceiling) * 0.7), 1e-9))
    if g.min() >= 1.0:
        return x, 0.0
    w = secs(look) | 1
    mode = "wrap" if loop else "nearest"
    g = ndimage.minimum_filter1d(g, 2 * w + 1, mode=mode)
    for _ in range(2):
        g = ndimage.uniform_filter1d(g.astype(np.float64), w, mode=mode)
    g = g.astype(np.float32)
    return x * (g[:, None] if x.ndim == 2 else g), float(-to_db(g.min()))


# ---------------------------------------------------------------- loudness (ITU-R BS.1770-4)

_K = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, 0.73248077421585],
               [1, -2, 1, 1, -1.99004745483398, 0.99007225036621]])


def k_blocks(x, step=4800):
    """Mean square of the K-weighted sound in 100 ms steps, channels summed."""
    a = x if x.ndim == 2 else x[:, None]
    m = max(1, len(a) // step)
    tot = np.zeros(m)
    for c in range(a.shape[1]):
        y = signal.sosfilt(_K, a[:, c].astype(np.float64))
        if len(y) < step:
            y = np.pad(y, (0, step - len(y)))
        tot += np.square(y[:m * step]).reshape(m, step).mean(1)
    return tot


def loudness(x):
    """Integrated loudness in LUFS, with the standard gates."""
    p = k_blocks(x)
    if len(p) < 4:
        return loudest(x)
    b = np.convolve(p, np.ones(4) / 4, "valid")
    keep = b[b > 10 ** ((-70 + 0.691) / 10)]
    if not len(keep):
        return -99.0
    keep = keep[keep > keep.mean() * 0.1]
    return float(-0.691 + 10 * np.log10(keep.mean()))


def loudest(x, window=0.4):
    """Loudest 400 ms (momentary maximum), for sounds too short to have an integrated loudness."""
    a = x if x.ndim == 2 else x[:, None]
    w = secs(window)
    a = np.vstack([np.zeros((w, a.shape[1])), a, np.zeros((w, a.shape[1]))])
    p = np.zeros(len(a) + 1)
    for c in range(a.shape[1]):
        p[1:] += np.square(signal.sosfilt(_K, a[:, c]))
    p = np.cumsum(p)
    return float(-0.691 + 10 * np.log10(max((p[w:] - p[:-w]).max() / w, 1e-12)))


# ---------------------------------------------------------------- finishing

BANDS = 1000.0 * 2.0 ** (np.arange(-14, 14) / 3)  # third-octave centres, 39 Hz to 16 kHz


def third_octaves(x):
    """Average power in third-octave bands, dB, channels averaged."""
    a = x if x.ndim == 2 else x[:, None]
    m = min(len(a), 16384)
    acc = 0
    for c in range(a.shape[1]):
        f, p = signal.welch(a[:, c].astype(np.float32), SR, nperseg=m, noverlap=m // 2)
        acc = acc + p
    acc = acc / a.shape[1] * (f[1] - f[0])
    out = []
    for b in BANDS:
        k = (f >= b * 2 ** (-1 / 6)) & (f < b * 2 ** (1 / 6))
        out.append(acc[k].sum() if k.any() else np.interp(b, f, acc) * b * 0.23 / (f[1] - f[0]))
    return 10 * np.log10(np.array(out) + 1e-15)


# Warm acoustic records fall away gently from about 100 Hz. This is the balance to lean towards.
WARM = curve([(40, -10), (63, -4), (100, 0), (160, -1.5), (250, -3), (400, -4.5), (800, -7.5), (1600, -11.5),
              (3150, -16), (5000, -20), (8000, -25), (12500, -32), (16000, -38)])


def balance_gains(x, target=WARM, limit_db=3.0, amount=0.6, f_lo=60.0, f_hi=12000.0):
    """How far to lean each third-octave towards a target balance, never by more than limit_db."""
    have = third_octaves(x)
    want = to_db(target(BANDS))
    k = (BANDS >= f_lo) & (BANDS <= f_hi)
    diff = want - have
    diff -= np.average(diff[k], weights=10 ** (have[k] / 20))
    diff = ndimage.gaussian_filter1d(np.where(k, diff, np.interp(BANDS, BANDS[k], diff[k])), 1.6, mode="nearest")
    return np.clip(diff * amount, -limit_db, limit_db)


def balance_eq(x, loop, gains):
    """Apply third-octave gains (dB) as one smooth, linear-phase curve."""
    if loop:
        f = np.arange(len(x) // 2 + 1) * SR / len(x)
        return apply_response(x, db(np.interp(np.log(np.maximum(f, 1)), np.log(BANDS), gains)).astype(np.float32))
    taps = 2047
    fr = np.linspace(0, SR / 2, 1025)
    h = signal.firwin2(taps, fr / (SR / 2), db(np.interp(np.log(np.maximum(fr, 1)), np.log(BANDS), gains))).astype(np.float32)
    y = signal.oaconvolve(x, h[:, None] if x.ndim == 2 else h, axes=0)
    return y[taps // 2:taps // 2 + len(x)].astype(np.float32)


def master(x, loop, lufs, ceiling=-1.5, measure=loudness):
    """Bring a finished mix to its loudness, limiting true peaks on the way."""
    if loop:
        x = x - x.mean(0, dtype=np.float64).astype(np.float32)
    gain, worst = lufs - measure(x), 0.0
    for _ in range(4):
        y, worst = limit(x * np.float32(db(gain)), loop, ceiling)
        miss = lufs - measure(y)
        if abs(miss) < 0.05:
            break
        gain += miss
    return y, worst


def still_start(x, early=None):
    """Turn a loop round so that its join can't tick on the web. It's a circle, so it can begin anywhere.

    Browsers drop the first 24 samples of a sound that was shrunk to Opus, and the shrinking blurs its last few. So this looks
    for a place where the sound is all but silent both just before the join and just after those 24 samples. early: music
    has a first beat, so it may only begin up to this many seconds before it.
    """
    p = np.square(x, dtype=np.float64)
    p = ndimage.uniform_filter1d(p if x.ndim == 1 else p.max(1), 9, mode="wrap")
    still = np.roll(p, 2) + np.roll(p, -24)
    if early:
        still[:len(x) - secs(early)] = np.inf
    return np.roll(x, -int(still.argmin()), 0)


def write(name, x, loop=False, folder=OUT):
    """Save as 48 kHz 16-bit WAV with a whisper of triangular dither (seeded, so it is repeatable)."""
    folder.mkdir(parents=True, exist_ok=True)
    x = np.asarray(x, np.float32)
    r = rng_for("dither", name)
    y = np.empty(x.shape, np.int16)
    for s in range(0, len(x), 1 << 19):
        seg = x[s:s + (1 << 19)].astype(np.float64) * 32767
        d = r.random(seg.shape) - r.random(seg.shape)
        y[s:s + (1 << 19)] = np.clip(np.round(seg + d * (np.abs(seg) > 0.02)), -32767, 32767)
    path = folder / f"{name}.wav"
    sf.write(path, y, SR, subtype="PCM_16")
    return path


# ---------------------------------------------------------------- keeping an eye on memory

class _Mem(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
        (n, ctypes.c_size_t) for n in ("peak", "now", "a", "b", "c", "d", "commit", "peak_commit")]


def memory_mb():
    """(peak working set, peak commit) of this process in MB, or zeros where Windows isn't."""
    try:
        m = _Mem()
        m.cb = ctypes.sizeof(m)
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(m), m.cb)
        return m.peak / 2 ** 20, m.peak_commit / 2 ** 20
    except AttributeError:
        return 0.0, 0.0
