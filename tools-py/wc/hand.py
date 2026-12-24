#!/usr/bin/env python3
# The pilot's hand on the stick (WC2.EXE with expanded memory only : PILOTANM.VGA block 3 is loaded into BDA4 at the start when A92A
# is set ; without EMS, BDA4 = 0 and nothing is drawn). docs/analysis.md "The pilot's hand".
#   0xca5a : the picture from the stick : si = 4410 / 2, di = 440E / 2 (towards 0) ; si > 0 : min(si + 8, 12) ; si < 0 : min(4 - si, 8) ;
#            else di > 0 : min(di + 12, 16) ; di < 0 : min(-di, 4) ; else 0 -> B344.
#   0xcb3f (from 0xd584, the front view, after the speeds 0x9b02, before 0x9723, the lights, the screens) : if B344 <> 089C : 0xcab9.
#   0xcab9 : the box 83E-844 (x0, y0, x1, y1 : the cockpit file's block 13 at +0EAh) = the cockpit's picture as drawn first (B436) ; the
#            picture B344 at the hot spot 846, 848 ; the arm (picture 11h) at the hot spot + 089D[B344] (x, y : a table of WC2.EXE) ;
#            both limited to the box ; 089C = B344. 089C = FFh when the cockpit is drawn again (0xcb5e), 0xcf44, 0xc3e4.
# Usage : hand.py check : the model against WC2.EXE run with EMS (bench.py, BENCH_EMS=1), random keys of the stick, the first mission
#   (PCSHIP.V00) and mission 032 (PCSHIP.V01) : the box on the screen and the original's buffer BE82 after each 0xcb3f.
import os
import random
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from container import blocks
from images import collection, image

ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "orig/gog/GAMEDAT"
ARM = 0x11
# 089D : the arm's place from the hand's hot spot, per picture (WC2.EXE's data segment)
ARM_AT = ((6, -3), (7, 2), (7, 9), (7, 12), (8, 13), (0, -1), (-1, -1), (-4, -1), (-6, -1), (6, 0), (8, 0), (10, 0), (13, 3), (8, -7),
          (6, -9), (5, -11), (5, -14))
BOX = 0x83E                                                 # in the data segment : x0, y0, x1, y1, hot spot x, y (words)


def pose(stick_p, stick_y):
    """0xca5a : the hand's picture from the stick's notches (440E pitch, 4410 yaw)."""
    si, di = int(stick_y / 2), int(stick_p / 2)
    if si > 0:
        return min(si + 8, 12)
    if si < 0:
        return min(4 - si, 8)
    if di > 0:
        return min(di + 12, 16)
    if di < 0:
        return min(-di, 4)
    return 0


def place(cockpit):
    """The box and the hot spot of a cockpit file (block 13 at +0EAh, as the original loads it at 754h)."""
    b = blocks((G / cockpit).read_bytes())[13][3]
    return struct.unpack_from("<6h", b, BOX - 0x754)


def pictures():
    b = blocks((G / "PILOTANM.VGA").read_bytes())[3][3]
    return [image(b, o) for o in collection(b)]


def put(buf, x, y, pic, x0=0, y0=0):
    """The picture (images.image) with its hot spot at x, y of the screen, into buf (its top left at x0, y0), limited to buf."""
    a, ga, ha, _ = pic
    h, w = buf.shape
    for i in range(a.shape[0]):
        Y = y - ha + i - y0
        if 0 <= Y < h:
            for j in range(a.shape[1]):
                X = x - ga + j - x0
                if a[i, j] >= 0 and 0 <= X < w:
                    buf[Y, X] = a[i, j]


def draw(screen, background, box, k, pics=None, screens=()):
    """0xcab9 : the box of screen (200 x 320 indexes) = background's, then picture k and the arm ; the parts of the cockpit's screens
    (x0, y0, x1, y1 : B45C, B470) inside the box kept (0xd2f7 copies them into the hand's background, the screens are drawn after it)."""
    pics = pics or pictures()
    x0, y0, x1, y1, hx, hy = box
    part = background[y0:y1 + 1, x0:x1 + 1].copy()
    put(part, hx, hy, pics[k], x0, y0)
    put(part, hx + ARM_AT[k][0], hy + ARM_AT[k][1], pics[ARM], x0, y0)
    keep = screen.copy()
    screen[y0:y1 + 1, x0:x1 + 1] = part
    for a, b, c, d in screens:
        a, b, c, d = max(a, x0), max(b, y0), min(c, x1), min(d, y1)
        if a <= c and b <= d:
            screen[b:d + 1, a:c + 1] = keep[b:d + 1, a:c + 1]
    return screen


def check(name, args, script, cockpit, count, seed):
    os.environ["BENCH_EMS"] = "1"
    if args:
        os.environ["WC_ARGS"] = args
    else:
        os.environ.pop("WC_ARGS", None)
    import bench
    from test_flight import HDR
    from unicorn import UC_HOOK_CODE
    b = bench.Bench()
    b.play(script)
    m, ds = b.mu, (b.base + bench.DGROUP) * 16
    w = lambda a: int.from_bytes(m.mem_read(ds + a, 2), "little", signed=True)
    pics = pictures()
    box = place(cockpit)
    assert box == tuple(w(BOX + 2 * k) for k in range(6)), (box, [w(BOX + 2 * k) for k in range(6)])
    pc = blocks((G / cockpit).read_bytes())[0][3]
    bg = image(pc, collection(pc)[0])[0]
    out = {"same": 0, "gaps": 0, "pictures": set()}

    def after(mu, address, size, _):                       # (0xd5d6 : 0xcb3f returned)
        k = m.mem_read(ds + 0xB344, 1)[0]
        if m.mem_read(ds + 0x89C, 1)[0] != k or not (w(0xBDA4) or w(0xBDA6)):
            return
        x0, y0, x1, y1 = box[:4]
        stick = pose(w(0x440E), w(0x4410))
        scr = np.frombuffer(bytes(m.mem_read(0xA0000, 64000)), np.uint8).reshape(200, 320).astype(int)
        buf = np.frombuffer(bytes(m.mem_read((w(0xBE82 + 0xE) & 0xFFFF) * 16 + (w(0xBE82 + 0xC) & 0xFFFF), (x1 - x0 + 1) * (y1 - y0 + 1))),
                            np.uint8).reshape(y1 - y0 + 1, x1 - x0 + 1)
        want = draw(scr.copy(), bg, box, k, pics)[y0:y1 + 1, x0:x1 + 1]
        ok = stick == k and (scr[y0:y1 + 1, x0:x1 + 1] == want).all() and (buf == want).all()
        out["same" if ok else "gaps"] += 1
        out["pictures"].add(k)
        if not ok and out["gaps"] <= 3:
            print(f"  {name} step {b.step} : picture {k} (model {stick}), {int((scr[y0:y1 + 1, x0:x1 + 1] != want).sum())} pixels")
    at = b.base * 16 + 0xD5D6 - HDR
    m.hook_add(UC_HOOK_CODE, after, begin=at, end=at)
    rnd = random.Random(seed)
    for _ in range(count):
        k = rnd.choice(["left", "right", "up", "down", None])
        if k:
            b.press(k, rnd.randint(2, 40))
        for _ in range(rnd.randint(4, 30)):
            b.tick()
    print(f"{name} ({cockpit}) : {out['same']} images the same, {out['gaps']} gaps ; pictures {sorted(out['pictures'])}")
    return out["gaps"] == 0 and out["same"] > 0


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    first = (ROOT / "tools-py/wc/scripts/mission1_ems.txt").read_text()
    ok = check("mission 1", None, first, "PCSHIP.V00", n, 1)
    ok &= check("mission 032", "Origin s3 m2", "350 click 158 100\n+150 until flight esc 100\n+2\n", "PCSHIP.V01", n, 2)
    print("ALL OK" if ok else "GAPS")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        main()
    else:
        print(__doc__ or "hand.py check [N]")
