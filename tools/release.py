#!/usr/bin/env python3
"""Make the two files for a GitHub release from a packaged game.

    py tools\\release.py --game ..\\_ll-ship\\Windows --out ..\\_ll-release --version 0.1.0

LifelongLoop-<version>-Windows.zip is the game, without debug symbols. city-content.zip is Content/City,
for people who want to open the project in Unreal Engine.
"""
import argparse
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pack(path, files, level):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as z:
        for src, name in files:
            z.write(src, name)
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        assert bad is None, f"{bad} is damaged"
        n = len(z.namelist())
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            sha.update(b)
    size = path.stat().st_size
    assert size < 2 ** 31, f"{path.name} is too big for a GitHub release"
    print(f"{path.name}: {n} files, {size / 1e6:.0f} MB, sha256 {sha.hexdigest()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--version", required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    top = f"LifelongLoop-{a.version}"
    game = [(f, f"{top}/{f.relative_to(a.game).as_posix()}") for f in sorted(a.game.rglob("*")) if f.is_file() and f.suffix != ".pdb" and not f.name.startswith("Manifest_")]
    game += [(ROOT / "docs" / "READ ME FIRST.txt", f"{top}/READ ME FIRST.txt"), (ROOT / "LICENSE", f"{top}/Licences/Lifelong Loop.txt"), (ROOT / "docs" / "CREDITS.md", f"{top}/Licences/CREDITS.md")]
    game += [(f, f"{top}/Licences/{f.name}") for f in sorted((ROOT / "Content" / "Fonts").glob("*.txt"))]
    pack(a.out / f"{top}-Windows.zip", game, 1)
    city = ROOT / "Content" / "City"
    pack(a.out / "city-content.zip", [(f, f"City/{f.relative_to(city).as_posix()}") for f in sorted(city.rglob("*")) if f.is_file()], 5)


if __name__ == "__main__":
    main()
