#!/usr/bin/env python3
"""Turns the game's textures and fonts into small web files.

    py web\\tools\\pictures.py

  web/public/a/tex     wall pictures (all fifteen kinds in one sheet, at two sizes), ground, water, clouds, block numbers
  web/public/a/fonts   Lexend, Young Serif and only the icons the game uses
"""
import re
import shutil
from pathlib import Path

import numpy as np
from fontTools import subset
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
TEX, FONTS = ROOT / "Art" / "textures", ROOT / "Content" / "Fonts"
OUT = ROOT / "web" / "public" / "a"
LAYERS = ["HDB_Win", "HDB_Cor", "HDB_End", "Condo", "House", "Shophouse", "Office", "Mall", "Industrial", "School", "Public", "Generic", "Carpark", "Shopfront", "VoidDeck"]


def walls():
    """Four kinds to a row. One sheet holds the colours; the other holds paint (red), glass (green) and roughness (blue)."""
    for size, name in ((512, "walls"), (1024, "walls-big")):
        col, mask = Image.new("RGB", (size * 4, size * 4), (128, 128, 128)), Image.new("RGB", (size * 4, size * 4))
        for k, n in enumerate(LAYERS):
            c = np.asarray(Image.open(TEX / f"T_{n}_C.png").convert("RGBA").resize((size, size), Image.LANCZOS)).astype(np.float32)
            m = np.asarray(Image.open(TEX / f"T_{n}_M.png").convert("RGB").resize((size, size), Image.LANCZOS)).astype(np.float32)
            at = (k % 4 * size, k // 4 * size)
            col.paste(Image.fromarray(np.clip(c[..., :3] * (0.35 + 0.65 * m[..., 1:2] / 255), 0, 255).astype(np.uint8)), at)
            mask.paste(Image.fromarray(np.dstack([c[..., 3], m[..., 2], m[..., 0]]).astype(np.uint8)), at)
        col.save(OUT / "tex" / f"{name}.webp", quality=84, method=6)
        q = np.asarray(mask).astype(np.int32)
        Image.fromarray((np.minimum(255, (q + 8) // 17 * 17)).astype(np.uint8)).save(OUT / "tex" / f"{name}-m.webp", lossless=True, method=6, quality=100)


def rest():
    for n, size, q in (("GroundDetail", 512, 82), ("Noise", 256, 84), ("Waves_N", 512, 84), ("Clouds", 1024, 80)):
        Image.open(TEX / f"T_{n}.png").convert("RGB").resize((size, size), Image.LANCZOS).save(OUT / "tex" / f"{n.lower()}.webp", quality=q, method=6)
    a = Image.open(TEX / "T_Number.png")
    a = a.getchannel("A") if "A" in a.getbands() else a.convert("L")
    a.resize((512, round(512 * a.height / a.width)), Image.LANCZOS).save(OUT / "tex" / "letters.webp", quality=80, method=6)


def fonts():
    # what the Windows version's screens use, and everything named in the browser's own list
    codes = sorted({int(c, 16) for f in ("Source/LifelongLoop/Private/LLUI.cpp", "web/src/kit.js") for c in re.findall(r"0x([ef][0-9a-f]{3})", (ROOT / f).read_text(encoding="utf8"))} | {0xe5d0, 0xe5d1, 0xe5cf, 0xe5ce, 0xe5db, 0xe5d8, 0xe04f, 0xe9f4, 0xe5d4, 0xe80d, 0xe1bd, 0xe1b1, 0xe1b9, 0xea28, 0xe89e, 0xe157, 0xe55c, 0xe56b, 0xe5c9, 0xe312, 0xe30b, 0xe034})
    latin = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x2032, 0x20AC, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x2248, 0x2264, 0x2265, 0x00D7]
    for src, name, chars in (("Lexend-Regular.ttf", "lexend-400", latin), ("Lexend-Medium.ttf", "lexend-500", latin), ("Lexend-SemiBold.ttf", "lexend-600", latin), ("Lexend-Bold.ttf", "lexend-700", latin), ("YoungSerif-Regular.ttf", "young-serif", latin), ("MaterialIconsRound-Regular.otf", "icons", codes)):
        o = subset.Options(flavor="woff2", layout_features=["kern", "liga", "mark", "mkmk", "ccmp"] if name != "icons" else [], hinting=False, desubroutinize=True, notdef_outline=True)
        f = subset.load_font(str(FONTS / src), o)
        s = subset.Subsetter(o)
        s.populate(unicodes=chars)
        s.subset(f)
        subset.save_font(f, str(OUT / "fonts" / f"{name}.woff2"), o)
        have = set(f.getBestCmap())
        if name == "icons" and set(chars) - have:
            print("no such icon:", [hex(c) for c in set(chars) - have])
    for n in ("Lexend-OFL.txt", "YoungSerif-OFL.txt", "MaterialIcons-LICENSE.txt"):
        shutil.copy(FONTS / n, OUT / "fonts" / n)


if __name__ == "__main__":
    for d in ("tex", "fonts"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    walls()
    rest()
    fonts()
    for f in sorted([*(OUT / "tex").iterdir(), *(OUT / "fonts").iterdir()]):
        print(f"{f.stat().st_size / 1024:8.0f} KB  {f.name}")
