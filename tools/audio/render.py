"""Render Lifelong Loop's audio, one file at a time.

    py tools\\audio\\render.py                everything
    py tools\\audio\\render.py mus_ride amb_  only names that start like this

Needs Python 3 with numpy, scipy, soundfile and (for check.py) Pillow. Every random choice is seeded, so the
same code always makes the same files. Each piece of music and each ambience gets its own process, so memory
goes back to the PC after every file; short sounds are made together in one small process.

Set LL_VERBOSE=1 to see each track as it is mixed, and any notes that rub against each other.
Run check.py afterwards: it measures everything and writes audio.json.
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def one(name):
    import dsp
    if name.startswith("mus_"):
        import music
        music.render(name)
    elif name.startswith("amb_"):
        import ambience
        ambience.render(name)
    else:
        import effects
        effects.render(name.split(","))
    print(f"   peak memory {dsp.memory_mb()[0]:.0f} MB", flush=True)


def main(want):
    from catalogue import FILES
    names = [n for n in FILES if not want or any(n.startswith(w) for w in want)]
    big = [n for n in names if n.startswith(("mus_", "amb_"))]
    big = list(dict.fromkeys("mus_loop_sim" if n.startswith("mus_loop_sim") else n for n in big))
    small = [n for n in names if not n.startswith(("mus_", "amb_"))]
    jobs = big + [",".join(small[i:i + 60]) for i in range(0, len(small), 60)]
    for job in jobs:
        t = time.time()
        code = subprocess.call([sys.executable, "-B", str(HERE / "render.py"), "--one", job])
        print(f"   {job[:40]}: {time.time() - t:.0f} s" + (f"  FAILED ({code})" if code else ""), flush=True)
        if code:
            sys.exit(code)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--one":
        one(sys.argv[2])
    else:
        main(sys.argv[1:])
