#!/usr/bin/env python3
# The flight's pause (key P, 0x6658 -> 0x52350(1) -> 0x5227f(270Fh, "GAME PAUSED")) : 0x37944 makes a box (0x377ca : FONTS.FNT block 1,
# colours 8A83 ink, 8A84 its background, 8A86 its frame) at 86AE's lines 40 to 60, its width from the text's (0x155ce) : x0 = 159 - w / 2,
# x1 = 161 + w / 2 ; the screen under it kept, the box filled, framed (DF06), the text centred (0x15626 mode 2) from its top + 6 ; then
# 0x7cfa until a key or a click ; 0x37a52 puts the screen back. Ctrl+P : the wait only (no box). The keys' tables cleared after it.
# Usage : pause.py check : the model against WC2.EXE (bench, EMS, mission 1 : P, the box on the screen, Space, the steps going on).
import os
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from container import blocks

ROOT = Path(__file__).resolve().parents[2]
TEXT = b"GAME PAUSED"
Y0, Y1 = 40, 60


def font():
    return blocks((ROOT / "orig/gog/GAMEDAT/FONTS.FNT").read_bytes())[1][3]


def box(text=TEXT, f=None):
    """(x0, y0, x1, y1) of the box."""
    f = f or font()
    w = sum(f[4 + c] for c in text)
    return 159 - w * 8 // 16, Y0, 161 + w * 8 // 16, Y1


def draw(screen, ink, paper, edge, text=TEXT):
    f = font()
    x0, y0, x1, y1 = box(text, f)
    screen[y0:y1 + 1, x0:x1 + 1] = paper
    screen[y0, x0:x1 + 1] = edge
    screen[y1, x0:x1 + 1] = edge
    screen[y0:y1 + 1, x0] = edge
    screen[y0:y1 + 1, x1] = edge
    w = sum(f[4 + c] for c in text)
    room = x1 - x0 + 1
    x = x0 + ((room - w + 1) >> 1 if w <= room else 0)
    h = f[0] | f[1] << 8
    for c in text:
        at = f[0x104 + c] | f[0x204 + c] << 8
        for i in range(h):
            for j in range(f[4 + c]):
                v = f[at + i * f[4 + c] + j]
                if v == f[2]:
                    screen[y0 + 6 + i, x + j] = ink
                elif v == f[3]:
                    screen[y0 + 6 + i, x + j] = paper
        x += f[4 + c]
    return screen


def check():
    os.environ["BENCH_EMS"] = "1"
    os.environ.pop("WC_ARGS", None)
    import bench
    b = bench.Bench()
    b.play((ROOT / "tools-py/wc/scripts/mission1_ems.txt").read_text())
    for _ in range(20):
        b.tick()
    scr = lambda: np.frombuffer(bytes(b.mu.mem_read(0xA0000, 64000)), np.uint8).reshape(200, 320).copy()
    before = scr()
    b.press("p", 4)
    for _ in range(60):
        b.tick()
    paused, step = scr(), b.step
    ds = (b.base + bench.DGROUP) * 16
    ink, paper, edge = (b.mu.mem_read(ds + a, 1)[0] for a in (0x8A83, 0x8A84, 0x8A86))
    want = draw(before.copy(), ink, paper, edge)
    x0, y0, x1, y1 = box()
    gap = int((want[y0:y1 + 1, x0:x1 + 1] != paused[y0:y1 + 1, x0:x1 + 1]).sum())
    for _ in range(120):
        b.tick()
    still = b.step == step
    b.press("space", 4)
    for _ in range(60):
        b.tick()
    print(f"box {x0}, {y0} - {x1}, {y1}, colours {ink} {paper} {edge} : {gap} pixels different ; steps stopped : {still}, "
          f"going on after Space : {b.step > step}")
    ok = gap == 0 and still and b.step > step
    print("ALL OK" if ok else "GAPS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(check() if sys.argv[1:2] == ["check"] else print("pause.py check") or 0)
