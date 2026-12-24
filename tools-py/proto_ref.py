#!/usr/bin/env python3
# Reference rendering of the prototype (src/proto.s) : exact scaling rule of the original
# (SUPERTM.DRV, without rotation), from
# build/data/proto.bin : index image of step n ; compared with a capture of Hatari (screen doubled to
# 640x400 : one pixel in two), colours at the precision of the mode (8 bits : 6 bits per component ;
# 16 bits : RGB565). Usage : proto_ref.py STEP capture.png [8|16]
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image

D = Path("build/data")
c = {l.split()[0]: int(l.split()[-1]) for l in (D / "proto.i").read_text().splitlines()[1:]}
b = (D / "proto.bin").read_bytes()
w = lambda o: struct.unpack(">h", b[o:o + 2])[0]
l32 = lambda o: struct.unpack(">i", b[o:o + 4])[0]

def render(step):
    im = np.frombuffer(b[c["P_COCKPIT"]:c["P_COCKPIT"] + 64000], np.uint8).reshape(200, 320).copy()
    Y0, Y1 = c["STRIP_Y0"], c["STRIP_Y1"]
    im[Y0:Y1 + 1] = 0
    o = c["P_ETOILES"]
    for k in range(c["NSTARS"]):
        x, y, col = w(o + 6 * k), w(o + 6 * k + 2), w(o + 6 * k + 4)
        im[y, x] = col
    for k in reversed(range(c["NV"])):
        e = c["P_SCENARIO"] + (step * c["NV"] + k) * 8
        x, y, s, n = w(e), w(e + 2), w(e + 4), w(e + 6)
        a = l32(c["P_IMAGES"] + 4 * n)
        h, gx, gy = w(a + 2), w(a + 4), w(a + 6)
        # rule of SUPERTM.DRV (docs/analysis.md, tools-py/wc/scale.py), clipped to the strip
        x0, accx = x - ((gx * s) >> 8), (-(gx * s)) & 0xFF
        y0, accy = y - ((gy * s) >> 8), (-(gy * s)) & 0xFF
        for r in range(h):
            ya, yb = max(y0 + ((r * s + accy) >> 8), Y0), min(y0 + (((r + 1) * s + accy) >> 8), Y1 + 1)
            if ya >= yb: continue
            p = a + w(a + 8 + 2 * r)
            ns = w(p); p += 2
            for _ in range(ns):
                sx, n_ = w(p), w(p + 2); px = b[p + 4:p + 4 + n_]; p += 4 + n_ + (n_ & 1)
                for i in range(n_):
                    cc = sx + i
                    xa = max(x0 + ((cc * s + accx) >> 8), 0)
                    xb = min(x0 + (((cc + 1) * s + accx) >> 8), 320)
                    if xa < xb:
                        im[ya:yb, xa:xb] = px[i]
    o = c["P_COCK_STRIP"]; ns = w(o); o += 2
    for _ in range(ns):
        y, x, n_ = w(o), w(o + 2), w(o + 4)
        im[y, x:x + n_] = np.frombuffer(b[o + 6:o + 6 + n_], np.uint8); o += 6 + n_ + (n_ & 1)
    return im

if __name__ == "__main__":
    step, cap = int(sys.argv[1]), sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "8"
    im = render(step)
    pal = np.array([struct.unpack(">I", b[4 * i:4 * i + 4])[0] for i in range(256)])
    rgb8 = np.stack([(pal >> 24) & 0xFC, (pal >> 16) & 0xFC, pal & 0xFC], 1)
    expected = rgb8[im].astype(int)
    seen = np.asarray(Image.open(cap).convert("RGB"))[::2, ::2].astype(int)
    tol = 7 if mode == "8" else 12
    gap = np.abs(seen - expected).max(2)
    wrong = gap > tol
    print(f"{cap} : {wrong.sum()} different pixels (tolerance {tol} per component), max gap {gap.max()}")
    if wrong.any():
        ys, xs = np.where(wrong); print("  premiers :", list(zip(xs[:8], ys[:8])))
