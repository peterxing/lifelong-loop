"""Ears made of numbers: measure every sound, draw it, and say what is wrong with it.

    py tools\\audio\\check.py                 measure everything in Art\\audio, write audio.json
    py tools\\audio\\check.py mus_title       measure and draw one file

Pictures go to _ll-cache\\previews\\audio_*.png: the waveform, a spectrogram, and the long-term balance
against the warm curve the music leans towards.
"""
import json
import sys

from dsp import BANDS, OUT, PREVIEWS, SR, WARM, loudest, loudness, memory_mb, third_octaves, to_db, true_peak_db

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw
from scipy import ndimage


# ---------------------------------------------------------------- measuring

def clicks(x, loop, limit=9.0, floor=0.006):
    """Places where one sample jumps far more than its neighbourhood explains. Returns (count, worst, where)."""
    a = x if x.ndim == 2 else x[:, None]
    worst, count, where = 0.0, 0, 0.0
    n = len(a)
    for c in range(a.shape[1]):
        for s in range(0, n, 1 << 20):
            e = min(n, s + (1 << 20))
            idx = np.arange(s - 600, e + 600)
            v = a[idx % n, c] if loop else np.where((idx >= 0) & (idx < n), a[np.clip(idx, 0, n - 1), c], 0)
            d = np.abs(np.diff(v.astype(np.float64), 2))
            near = ndimage.uniform_filter1d(d ** 2, 481) * 481 - ndimage.uniform_filter1d(d ** 2, 9) * 9
            r = d / (np.sqrt(np.maximum(near, 0) / 472) + floor / limit)
            r = r[600:-600]
            k = (r > limit) & (d[600:-600] > floor)
            count += int(ndimage.label(ndimage.binary_dilation(k, iterations=48))[1]) if k.any() else 0
            if r.size and r.max() > worst:
                worst, where = float(r.max()), float((s + r.argmax()) / SR)
    return count, round(worst, 1), round(where, 3)


def seam(x, bars=0):
    """How the join of a loop compares with everywhere else. Returns (jump, change).

    jump: the step across the join over the usual step nearby (1 is ordinary).
    change: how much the colour changes across the join, over the largest change found elsewhere. Music is
    compared with its own bar lines, since something always happens on a first beat. Below 1 is ordinary.
    """
    a = x if x.ndim == 2 else x[:, None]
    n = len(a)
    d = np.abs(np.diff(a[np.arange(-960, 960) % n], axis=0))
    jump = float((np.abs(a[0] - a[-1]) / (np.sqrt(np.mean(d ** 2, 0)) + 1e-5)).max())
    m = a.mean(1)
    w = 2048
    win = np.hanning(w)

    def spec(s):
        v = np.abs(np.fft.rfft(m[np.arange(s, s + w) % n] * win)) ** 2
        return 10 * np.log10(np.add.reduceat(v, [1, 4, 8, 16, 32, 64, 128, 256, 512]) + 1e-6)

    def change(at):  # the players are a few ms either side of the beat, so look at several places
        return max(np.abs(spec(at + o - w) - spec(at + o)).mean() for o in (-480, 0, 480, 960))

    others = [change(int(k * n / bars)) for k in range(1, bars)] if bars else [change(int(s)) for s in np.linspace(w, n - 2 * w, 300)]
    return round(jump, 2), round(float(change(0) / max(others)), 2)


def balance(x):
    """Band powers relative to the whole, and how much 150-400 Hz and 2-5 kHz stand out from their neighbours."""
    t = third_octaves(x)
    p = 10 ** (t / 10)

    def band(lo, hi):
        return 10 * np.log10(p[(BANDS >= lo) & (BANDS < hi)].sum() / p.sum() + 1e-12)

    def mean(lo, hi):
        return t[(BANDS >= lo) & (BANDS < hi)].mean()

    mud = mean(150, 420) - 0.5 * (mean(60, 150) + mean(420, 1000))
    harsh = mean(2000, 5100) - 0.5 * (mean(1000, 2000) + mean(5100, 9000))
    return {"low_mid_db": round(band(150, 420), 1), "presence_db": round(band(2000, 5100), 1),
            "mud": round(float(mud), 1), "harsh": round(float(harsh), 1)}


def sections(x, bars, size=8):
    """Loudness of each 8-bar section, to see whether a piece goes anywhere."""
    edge = np.linspace(0, len(x), max(1, round(bars / size)) + 1).astype(int)
    return [round(loudness(x[a:b]), 1) for a, b in zip(edge[:-1], edge[1:])]


def correlation(x):
    if x.ndim == 1:
        return 1.0, 1.0
    a, b = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    whole = float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-20))
    m = len(a) // SR
    if m < 2:
        return whole, whole
    A, B = a[:m * SR].reshape(m, SR), b[:m * SR].reshape(m, SR)
    w = (A * B).sum(1) / np.sqrt((A * A).sum(1) * (B * B).sum(1) + 1e-12)
    loud = (A * A).sum(1) > (A * A).sum(1).max() * 1e-3
    return whole, float(np.percentile(w[loud], 5))


def measure(x, loop=False, bars=0):
    """Everything we want to know about a sound, as a dictionary."""
    n = len(x)
    c, worst, where = clicks(x, loop)
    whole, low = correlation(x)
    r = {"seconds": round(n / SR, 3), "channels": 1 if x.ndim == 1 else 2, "lufs": round(loudness(x), 2), "lufs_momentary": round(loudest(x), 2),
         "true_peak": round(true_peak_db(x, loop), 2), "dc": round(float(np.abs(x.mean(0, dtype=np.float64)).max()), 6),
         "correlation": round(whole, 2), "correlation_low": round(low, 2), "clicks": c, "click_worst": worst, "click_at": where, **balance(x)}
    if loop:
        r["seam_jump"], r["seam_change"] = seam(x, bars)
    else:
        e = np.abs(x[[0, -1]]).max()
        r["ends"] = round(float(e), 5)
    return r


# ---------------------------------------------------------------- drawing

_HEAT = np.array([(0, 0, 4), (28, 16, 68), (79, 18, 123), (129, 37, 129), (181, 54, 122), (229, 80, 100), (251, 135, 97), (254, 194, 135), (252, 253, 191)], float)


def heat(v):
    p = np.clip(v, 0, 1) * (len(_HEAT) - 1)
    i = np.minimum(p.astype(int), len(_HEAT) - 2)
    u = (p - i)[..., None]
    return (_HEAT[i] * (1 - u) + _HEAT[i + 1] * u).astype(np.uint8)


def spectrogram(m, width, height, lo=35.0, hi=18000.0, window=None):
    """Log-frequency spectrogram in dB, shape (height, width), low notes at the bottom."""
    n = len(m)
    w = window or (8192 if n > 20 * SR else 4096 if n > 4 * SR else 2048 if n > SR else 1024)
    win = np.hanning(w)
    f = np.geomspace(lo, hi, height)
    b = f * w / SR
    out = np.empty((height, width), np.float32)
    padded = np.concatenate([np.zeros(w // 2, np.float32), m, np.zeros(w, np.float32)])
    for i in range(width):
        s = int(i / width * n)
        v = np.abs(np.fft.rfft(padded[s:s + w] * win)) * 4 / w
        k = np.floor(b).astype(int)
        top = np.maximum(k + 1, np.ceil(f * (hi / lo) ** (1 / height) * w / SR).astype(int))
        y = v[k] + (b - k) * (v[np.minimum(k + 1, len(v) - 1)] - v[k])
        wide = top - k > 1
        for j in np.where(wide)[0]:
            y[j] = max(y[j], v[k[j]:top[j] + 1].max())
        out[:, i] = to_db(y)
    return out[::-1]


def picture(x, path, title="", floor=-95.0, info=None):
    """Waveform, spectrogram and long-term balance on one sheet."""
    m = (x.mean(1) if x.ndim == 2 else x).astype(np.float32)
    W, H, side, wave_h, pad = 1180, 430, 300, 110, 44
    img = Image.new("RGB", (W + side + pad + 12, H + wave_h + 58), (18, 18, 26))
    d = ImageDraw.Draw(img)
    d.text((pad, 6), title, fill=(255, 240, 200))
    if info:
        d.text((pad, 20), info, fill=(170, 180, 200))
    top = 40
    n, chans = len(x), ([x] if x.ndim == 1 else [x[:, 0], x[:, 1]])
    h = wave_h // len(chans)
    for ci, c in enumerate(chans):
        mid = top + h * ci + h // 2
        edge = np.linspace(0, n, W + 1).astype(int)
        for i in range(W):
            seg = c[edge[i]:max(edge[i] + 1, edge[i + 1])]
            d.line((pad + i, mid - float(seg.max()) * h / 2, pad + i, mid - float(seg.min()) * h / 2), fill=(120, 205, 180))
    y0 = top + wave_h + 6
    sp = spectrogram(m, W, H)
    img.paste(Image.fromarray(heat((sp - floor) / -floor)), (pad, y0))
    for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
        y = y0 + H - 1 - int(np.log(f / 35) / np.log(18000 / 35) * H)
        d.line((pad - 4, y, pad, y), fill=(200, 200, 200))
        d.text((4, y - 6), f"{f // 1000}k" if f >= 1000 else str(f), fill=(200, 200, 200))
    sec = n / SR
    step = next(s for s in (0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20) if sec / s <= 14)
    for i in range(int(sec / step) + 1):
        px = pad + int(i * step / sec * (W - 1))
        d.line((px, y0 + H, px, y0 + H + 3), fill=(200, 200, 200))
        d.text((px + 2, y0 + H), f"{i * step:g}", fill=(150, 150, 150))
    # balance: bars are the file, the line is the warm target
    t = third_octaves(x)
    want = to_db(WARM(BANDS))
    k = (BANDS > 60) & (BANDS < 12000)
    want = want + np.average(t[k] - want[k], weights=10 ** (t[k] / 20))
    x0, base, peak = pad + W + 14, y0 + H, max(t.max(), want.max()) + 2
    bw = (side - 20) / len(BANDS)

    def yy(v):
        return y0 + (peak - np.clip(v, peak - 60, peak)) / 60 * (H - 20)

    for i, v in enumerate(t):
        colour = (230, 120, 90) if 2000 <= BANDS[i] < 5100 else (210, 180, 90) if 150 <= BANDS[i] < 420 else (110, 150, 200)
        d.rectangle((x0 + i * bw, yy(v), x0 + (i + 0.8) * bw, base - 18), fill=colour)
    d.line([(x0 + (i + 0.4) * bw, float(yy(v))) for i, v in enumerate(want)], fill=(255, 255, 255), width=2)
    for f in (63, 250, 1000, 4000, 16000):
        i = int(np.abs(BANDS - f).argmin())
        d.text((x0 + i * bw - 4, base - 14), f"{f / 1000:g}k" if f >= 1000 else str(f), fill=(200, 200, 200))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def sheet(sounds, path, across=5, floor=-80.0):
    """Many short sounds on one page. sounds: [(name, samples)]."""
    W, H, wave_h = 290, 150, 36
    rows = (len(sounds) + across - 1) // across
    img = Image.new("RGB", (across * (W + 10) + 10, rows * (H + wave_h + 30) + 10), (18, 18, 26))
    d = ImageDraw.Draw(img)
    for i, (name, x) in enumerate(sounds):
        x0, y0 = 10 + (i % across) * (W + 10), 6 + (i // across) * (H + wave_h + 30)
        m = (x.mean(1) if x.ndim == 2 else x).astype(np.float32)
        d.text((x0, y0), f"{name}  {len(m) / SR:.2f}s", fill=(255, 240, 200))
        top = np.abs(m).max() + 1e-9
        edge = np.linspace(0, len(m), W + 1).astype(int)
        for k in range(W):
            seg = m[edge[k]:max(edge[k] + 1, edge[k + 1])] / top
            mid = y0 + 14 + wave_h // 2
            d.line((x0 + k, mid - float(seg.max()) * wave_h / 2, x0 + k, mid - float(seg.min()) * wave_h / 2), fill=(120, 205, 180))
        sp = spectrogram(m / top * 0.5, W, H, window=512 if len(m) < SR * 0.3 else 1024 if len(m) < SR else 2048)
        img.paste(Image.fromarray(heat((sp - floor) / -floor)), (x0, y0 + 14 + wave_h))
        for f in (100, 1000, 5000):
            y = y0 + 14 + wave_h + H - 1 - int(np.log(f / 35) / np.log(18000 / 35) * H)
            d.line((x0 - 4, y, x0, y), fill=(230, 230, 230))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


# ---------------------------------------------------------------- the whole folder

def load(name):
    return sf.read(OUT / f"{name}.wav", dtype="float32")[0]


def problems(name, kind, r, loop):
    """Compare a file with its targets. Returns a list of complaints, empty when it is fine."""
    bad = []
    if r["true_peak"] > -1.0:
        bad.append(f"true peak {r['true_peak']}")
    if r["dc"] > 0.0005:
        bad.append(f"DC {r['dc']}")
    if r["clicks"]:
        bad.append(f"{r['clicks']} clicks, worst {r['click_worst']} at {r['click_at']} s")
    if r["correlation"] < 0.2 or r["correlation_low"] < 0.0:
        bad.append(f"correlation {r['correlation']}, low {r['correlation_low']}")
    if loop and (r["seam_jump"] > 4 or r["seam_change"] > 1.25):
        bad.append(f"seam {r['seam_jump']} / {r['seam_change']}")
    if not loop and r["ends"] > 0.004:
        bad.append(f"ends at {r['ends']}")
    if kind == "music":
        want = None if "loop_sim" in name else -16.0 if name in ("mus_finale", "mus_reward") else -18.0
        if want and abs(r["lufs"] - want) > 0.5:
            bad.append(f"loudness {r['lufs']}")
        if r["presence_db"] > -10 or (r["harsh"] > 3.0 and r["presence_db"] > -15):
            bad.append(f"harsh {r['harsh']}, presence {r['presence_db']}")
        if r["mud"] > 6.0 and "loop_sim" not in name:
            bad.append(f"mud {r['mud']}")
    if kind == "ambience" and not -30.5 <= r["lufs"] <= -25.5:
        bad.append(f"loudness {r['lufs']}")
    return bad


def main(names):
    from catalogue import FILES
    everything = not names
    table, wrong = {}, 0
    old = OUT / "audio.json"
    known = {f["name"]: f for f in json.loads(old.read_text())["files"]} if old.exists() else {}
    for name, meta in FILES.items():
        if names and not any(name.startswith(p) for p in names):
            continue
        if not (OUT / f"{name}.wav").exists():
            print(f"{name}: missing")
            wrong += 1
            continue
        x = load(name)
        r = measure(x, meta["loop"], meta.get("bars", 0))
        bad = problems(name, meta["kind"], r, meta["loop"])
        wrong += bool(bad)
        table[name] = r
        short = meta["kind"] in ("effect", "voice")
        loud = r["lufs_momentary"] if short else r["lufs"]
        known[name] = {"name": name, "file": f"{name}.wav", "kind": meta["kind"], "seconds": r["seconds"], "loop": meta["loop"], "channels": r["channels"],
                       **({"bpm": meta["bpm"], "key": meta["key"], "bars": meta["bars"], "beats_per_bar": meta["beats"]} if meta["kind"] == "music" else {}),
                       "loudness_lufs": loud, "loudness_type": "loudest 400 ms" if short else "integrated", "true_peak_dbtp": r["true_peak"],
                       "volume": meta["volume"], **({"note": meta["note"]} if meta.get("note") else {})}
        line = f"{name:16s} {r['seconds']:7.2f}s {loud:6.1f} LUFS  tp {r['true_peak']:6.2f}  corr {r['correlation']:5.2f}/{r['correlation_low']:5.2f}  "
        line += f"mud {r['mud']:5.1f} harsh {r['harsh']:5.1f} pres {r['presence_db']:6.1f}  click {r['click_worst']:4.1f}  "
        line += f"seam {r['seam_jump']}/{r['seam_change']}" if meta["loop"] else f"ends {r['ends']}"
        if meta["kind"] == "music" and meta["bars"] > 8:
            line += "  sections " + " ".join(f"{v:.0f}" for v in sections(x, meta["bars"]))
        print(line + ("" if not bad else "   <-- " + "; ".join(bad)), flush=True)
        if not everything or meta["kind"] in ("music", "ambience"):
            picture(x, PREVIEWS / f"audio_{name}.png", name, info=line[17:])
    order = [n for n in FILES if n in known]
    stems = [f"mus_loop_sim_{i}" for i in range(1, 5)]
    together = []
    if all((OUT / f"{n}.wav").exists() for n in stems):
        x = sum(load(n) for n in stems)
        together = [{"name": "mus_loop_sim", "files": [f"{n}.wav" for n in stems], "seconds": round(len(x) / SR, 3), "loudness_lufs": round(loudness(x), 2),
                     "true_peak_dbtp": round(true_peak_db(x, True), 2), "note": "The four stems playing together at equal volume."}]
        print(f"mus_loop_sim, all four together: {together[0]['loudness_lufs']} LUFS, true peak {together[0]['true_peak_dbtp']}")
    total = sum((OUT / f"{n}.wav").stat().st_size for n in order if (OUT / f"{n}.wav").exists())
    from catalogue import ABOUT
    old.write_text(json.dumps({"about": ABOUT, "sample_rate": SR, "bit_depth": 16, "played_together": together, "files": [known[n] for n in order]}, indent=1), encoding="utf-8")
    print(f"\n{len(order)} files, {total / 1e6:.1f} MB, {wrong} with problems, peak memory {memory_mb()[0]:.0f} MB")
    return table


if __name__ == "__main__":
    main(sys.argv[1:])
