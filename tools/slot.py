#!/usr/bin/env python3
"""Run one heavy program at a time, and only when the PC has memory to spare.

    py tools\\slot.py --need 3 -- "C:\\path\\to\\program.exe" arg1 arg2

Blender, Unreal and the compiler all go through this, so a build never starves whatever else is
running. --need is the memory (GB) the program is expected to use; --slots is how many may run
together (default 2).
"""
import argparse
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LOCKS = Path(tempfile.gettempdir()) / "lifelong-loop-slots"


class Mem(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong) for n in ("phys", "free_phys", "commit", "free_commit", "virt", "free_virt", "ext")]


def free_gb():
    m = Mem()
    m.size = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free_phys / 2**30, m.free_commit / 2**30


def alive(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259


def take(slots):
    LOCKS.mkdir(exist_ok=True)
    for i in range(slots):
        lock = LOCKS / f"{i}.lock"
        try:
            if lock.exists() and not alive(int(lock.read_text() or 0)):
                lock.unlink()
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return lock
        except (FileExistsError, PermissionError, ValueError):
            continue
    return None


ap = argparse.ArgumentParser()
ap.add_argument("--need", type=float, default=2.0)
ap.add_argument("--spare", type=float, default=2.0, help="GB to leave free for everything else")
ap.add_argument("--slots", type=int, default=2)
ap.add_argument("--patience", type=float, default=2400, help="seconds to wait before giving up")
ap.add_argument("--limit", type=float, default=0, help="minutes the program may run before it is stopped (0 = no limit)")
ap.add_argument("cmd", nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
if not cmd:
    sys.exit("Nothing to run.")

start, said, lock = time.time(), 0, None
while True:
    phys, commit = free_gb()
    if commit > a.need + a.spare and phys > min(1.2, a.need / 2):
        lock = take(a.slots)
        if lock:
            break
    if time.time() - start > a.patience:
        sys.exit(f"slot: gave up after {a.patience:.0f}s (free memory {phys:.1f} GB, commit {commit:.1f} GB)")
    if time.time() - said > 60:
        said = time.time()
        print(f"slot: waiting (free memory {phys:.1f} GB, commit {commit:.1f} GB, need {a.need} GB)", flush=True)
    time.sleep(3)
try:
    # Below normal priority (children inherit it), so the person using this PC doesn't feel it.
    p = subprocess.Popen(cmd, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    try:
        sys.exit(p.wait(a.limit * 60 or None))
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        sys.exit(f"slot: stopped after {a.limit:.0f} minutes")
finally:
    lock.unlink(missing_ok=True)
