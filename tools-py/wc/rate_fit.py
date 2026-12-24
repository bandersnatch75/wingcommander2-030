#!/usr/bin/env python3
# Rate of the original's flight (docs/decisions.md 2026-10-31, variable rate) : the original makes one step per
# frame, as fast as the PC allows, so a step costs what its frame costs. In the bench (bench.py : WC.EXE at the
# rate of GOG's DOSBox, 4 000 000 instructions / s), for each flight step : the instructions it took, and the
# load of its frame read in the DGROUP (the list of the objects drawn, 0x42E8, and the boxes of SUPERTM :
# scale.box), the same state the Falcon has. Then a linear fit of the cost on the load, for the 68030.
# Usage : rate_fit.py collect NAME SCRIPT|ENEMY STEPS   (-> build/rate/NAME.npz)
#         rate_fit.py fit NAME...                       (the fit, its error per second of game ; -> src/rate.i)
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import scale  # noqa: E402
import view as V  # noqa: E402
from images import collection, word  # noqa: E402

OUT = bench.ROOT / "build/rate"
ENEMIES = {"salthi": (72, 45), "dralthi": (72, 88), "krant": (248, 45), "gratha": (248, 88)}
bad = [0]
images = {}                 # (blocks read : address, size)
FIELDS = ["instr", "n_list", "n_scale", "n_tm", "area", "height", "n_active", "whole"]


class Dg:
    def __init__(self, d):
        self.d = d

    def w(self, a):
        return struct.unpack_from("<h", self.d, a)[0]

    def l(self, a):
        return struct.unpack_from("<I", self.d, a)[0]


def load(b, d):
    """The load of the frame drawn in the step that ends : (n_list, n_scale, n_tm, area, height, n_active, whole)."""
    m = Dg(d)
    clip = tuple(m.w(V.DESC + 4 + 2 * k) for k in range(4))
    n_scale = n_tm = area = height = 0
    for bx in V.objects(m):
        t = V.w(m, V.TYPE + bx)
        if t == 0:
            continue
        p = m.l(V.IMG_SCENERY) if t in (2, 4) else m.l(V.IMG + 2 * bx)
        a = ((p >> 16) * 16 + (p & 0xFFFF)) & 0xFFFFF
        if not p >> 16:                         # (null segment : no image)
            continue
        n = struct.unpack("<I", bytes(b.mu.mem_read(a, 4)))[0]
        blk = images.get((a, n)) or bytes(b.mu.mem_read(a, min(n, 0xA0000 - a)))
        images[(a, n)] = blk
        try:
            if t in (2, 4):
                o = collection(blk)[V.w(m, V.VIEW + bx)]
                dr, ga, ha, ba = (word(blk, o + 2 * k, True) for k in range(4))
                bb = (0, 0, dr + ga, ha + ba)
                n_tm += 1
            else:
                bb = scale.box(blk, V.w(m, V.VIEW + bx), m.w(V.EX + bx), m.w(V.EY + bx), V.w(m, V.SCL + bx),
                               m.w(V.ANGLE + bx), V.w(m, V.FLAGS + bx), clip)
                n_scale += 1
        except (IndexError, struct.error, TypeError):
            bad[0] += 1
            continue
        if bb:
            area += (bb[2] - bb[0] + 1) * (bb[3] - bb[1] + 1)
            height += bb[3] - bb[1] + 1
    n_list = sum(1 for _ in V.objects(m))
    n_active = sum(1 for k in range(V.N_OBJ) if V.w(m, V.TYPE + 2 * k))
    return n_list, n_scale, n_tm, area, height, n_active, m.w(0xB4) & 0xFF


def collect(name, what, steps):
    b = bench.Bench()
    count = [0]
    band = b.band

    def counted(n=bench.INSTR_TICK):
        band(n)
        count[0] += n
    b.band = counted
    if what in ENEMIES:
        b.play((bench.ROOT / "tools-py/wc/scripts/simulator.txt").read_text())
        b.click(*ENEMIES[what])
    else:
        b.play(Path(what).read_text())
    rows, last = [], [None]
    ds = (b.base + bench.DGROUP) * 16

    def at_step(b_):
        d = bytes(b_.mu.mem_read(ds, 0x10000))
        if last[0] is not None:
            rows.append((count[0] - last[0],) + load(b_, d))
        last[0] = count[0]
    b.at_step.append(at_step)
    while len(rows) < steps and b.done is None:
        b.tick()
    OUT.mkdir(parents=True, exist_ok=True)
    a = np.array(rows, np.int64)
    np.savez(OUT / f"{name}.npz", rows=a, fields=FIELDS)
    print(f"{name} : {len(a)} steps, {a[:, 0].mean():.0f} instructions per step on average "
          f"({4e6 / a[:, 0].mean():.1f} steps/s) ; objects not measured : {bad[0]}")


COLS = [2, 3, 6]                         # n_scale, n_tm, n_active : what the 68030 reads at each turn
NAMES = ["CONST", "SCALE", "TM", "ACTIVE"]


def fit(names):
    a = np.concatenate([np.load(OUT / f"{n}.npz")["rows"] for n in names])
    y = a[:, 0].astype(float)

    def X(r):
        return np.column_stack([np.ones(len(r))] + [r[:, k] for k in COLS]).astype(float)
    c = np.round(np.linalg.lstsq(X(a), y, rcond=None)[0])
    e = X(a) @ c - y
    print("cost = " + " + ".join(f"{v:.0f} {n}" for v, n in zip(c, NAMES)))
    print(f"error per step : mean {np.abs(e).mean():.0f}, {100 * np.abs(e).mean() / y.mean():.1f} % of "
          f"{y.mean():.0f}")
    for n in names:                    # steps per second of game, measured and modelled
        r = np.load(OUT / f"{n}.npz")["rows"]
        t_real, t_mod = np.cumsum(r[:, 0]) / 4e6, np.cumsum(np.maximum(X(r) @ c, a[:, 0].min())) / 4e6
        sec = [int((t_real < s + 1).sum() - (t_real < s).sum()) for s in range(int(t_real[-1]))]
        smod = [int((t_mod < s + 1).sum() - (t_mod < s).sum()) for s in range(int(t_mod[-1]))]
        print(f"{n} measured : {' '.join(map(str, sec))}")
        print(f"{n} model    : {' '.join(map(str, smod))}")
    out = bench.ROOT / "src/rate.i"
    lines = ["; generated by tools-py/wc/rate_fit.py fit " + " ".join(names) + " : cost of a flight step of the",
             "; original (instructions at 4 000 000 / s, GOG's DOSBox) from the load of its frame (flight_game.s,",
             "; turn_cost ; docs/decisions.md 2026-10-31)"]
    lines += [f"RATE_{n}\tequ\t{int(v)}" for n, v in zip(NAMES, c)]
    lines += [f"RATE_MIN\tequ\t{int(a[:, 0].min())}\t\t; (the cheapest step measured)",
              "RATE_TICK\tequ\t80000\t\t; instructions per tick of 50 Hz"]
    out.write_text("\n".join(lines) + "\n")
    print(f"{out.relative_to(bench.ROOT)} written")
    return c


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        fit(sys.argv[2:])
