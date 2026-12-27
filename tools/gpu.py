#!/usr/bin/env python3
"""List where GPU time went, from ProfileGPU output in an Unreal log.

    py tools\\gpu.py <log> [least milliseconds]
"""
import re
import sys

least = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
shot = "?"
for line in open(sys.argv[1], encoding="utf8", errors="replace"):
    m = re.search(r"LL shot (\S+): ([\d.]+) ms", line)
    if m:
        shot = f"{m[1]} ({m[2]} ms a frame)"
    if "GPU Profile for Frame" in line:
        print("\n==", shot, "|", re.search(r"GPU Profile.*", line)[0])
    if "LogRHI" in line and "┃" in line:
        cells = line.rstrip().split("┃")
        t = re.findall(r"([\d.]+) ms", line)
        if len(t) >= 2 and len(cells) > 3:
            own, total, name = float(t[0]), float(t[1]), cells[-2]
            depth = (len(name) - len(name.lstrip())) // 3
            if total >= least and depth <= 6:
                print(f"{total:8.2f} {'  ' * depth}{name.strip()[:80]}")
