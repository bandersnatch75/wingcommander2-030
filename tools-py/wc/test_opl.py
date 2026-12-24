#!/usr/bin/env python3
# src/opl.a56 against opl2.Light, to the bit, in Hatari (scripts/opl_test.sh).
#   test_opl.py case WRITES.pkl FIRST LAST : build/data/oplt.bin (big-endian) : number of the tables' words, the words
#     (long each) ; number of blocks, per block : its writes' number (word), the writes (register << 8 | value)
#   test_opl.py fuzz OUT.pkl TICKS [SEED] : random writes, all the registers (what the game's music never does : opl_test.sh
#     FIRST LAST OUT.pkl)
#   test_opl.py tables : build/data/opl_tab.bin : the tables alone (longs ; VOLAD.PRG : formulas only, nothing of the game)
#   test_opl.py compare WRITES.pkl FIRST LAST : emu/hd/OPLT.BIN (ticks of 200 Hz, blocks of the bench, the samples) against
#     the model, and the DSP's load
import pickle
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import opl2  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EG = 16


def tables(m):
    """The words of opl.a56's command 1, in the order of its memory (GAINT to OPS, holes at 0)."""
    t = [g << 8 for g in opl2.GAIN]
    t += [opl2.GAIN[1023] << 8] * 256                   # (the DSP does not limit the attenuation : at most 1 025)
    for w in opl2.WAVES:
        t += [v & 0xFFFFFF for v in w]
    t += m.decay + [a << 8 for a in m.attack]
    opmap = [0xFFFFFF] * 32
    for o, (c, n) in opl2.OPERATOR.items():
        opmap[o] = c * 2 + n
    t += opmap + list(opl2.MULT) + list(opl2.KSL)
    t += [1 << b for b in range(8)]
    t += [0] + [1 << (14 + f) for f in range(1, 8)]
    size = 0x2600 - 0x1000
    return t + [0] * (size - len(t))


def blocks(writes, first, last, rate=opl2.RATE_DSP):
    """Per block, the writes taken at its start : a write of tick t lands at sample t x rate / 60 (opl2.render)."""
    n = (last - first) * rate // 60 // EG
    out = [[] for _ in range(n + 1)]
    for t, r, v in writes:
        if t <= first:
            out[0].append((r, v))
        elif t < last:
            s = (t - first) * rate // 60
            k = -(-s // EG)
            if k < n:
                out[k].append((r, v))
    return out[:n]


def case(writes, first, last):
    m = opl2.Light(opl2.RATE_DSP, EG)
    t = tables(m)
    b = bytearray(struct.pack(">I", len(t)))
    for w in t:
        b += struct.pack(">I", w)
    bl = blocks(writes, first, last)
    b += struct.pack(">I", len(bl))
    for w in bl:
        b += struct.pack(">H", len(w))
        for r, v in w:
            b += struct.pack(">H", (r << 8) | v)
    path = ROOT / "build/data/oplt.bin"
    path.write_bytes(b)
    print(f"{path.name} : {len(t)} table words, {len(bl)} blocks, {len(b)} bytes")


def compare(writes, first, last):
    d = (ROOT / "emu/hd/OPLT.BIN").read_bytes()
    ticks, bench, wticks, wbench = struct.unpack(">IIII", d[:16])
    got = struct.unpack(f">{(len(d) - 16) // 4}i", d[16:])
    m = opl2.Light(opl2.RATE_DSP, EG)
    bl = blocks(writes, first, last)
    bad = 0
    for k, w in enumerate(bl):
        for r, v in w:
            m.write(r, v)
        for i in range(EG):
            s = m.next()
            g = got[k * EG + i] if k * EG + i < len(got) else None
            if s != g:
                if not bad:
                    print(f"first gap : block {k}, sample {i} ({k * EG + i}) : model {s}, DSP {g}")
                bad += 1
    print(f"{len(bl) * EG} samples : {bad} different")
    secs = bench * EG / opl2.RATE_DSP
    print(f"bench : {bench} blocks ({secs:.2f} s of sound) in {ticks} ticks of 200 Hz = {ticks / 200:.2f} s : "
          f"DSP load {100 * ticks / 200 / secs:.1f} %")
    secs = wbench * EG / opl2.RATE_DSP
    print(f"worst block : {wbench} blocks ({secs:.2f} s of sound) in {wticks} ticks : "
          f"DSP load {100 * wticks / 200 / secs:.1f} %")
    return 1 if bad else 0


def fuzz(path, ticks, seed):
    """Every register, keys going on and off within a block, stages and vibrato's positions : (tick, register, value)."""
    r = random.Random(seed)
    w = [(0, 1, 0x20)]
    for t in range(ticks):
        for _ in range(r.choice((0, 0, 1, 3, 8, 30))):
            c = r.randrange(9)
            k = r.random()
            if k < 0.35:
                reg, v = r.choice((0xA0, 0xB0)) + c, r.randrange(256)
            elif k < 0.45:
                reg, v = 0xC0 + c, r.randrange(256)
            elif k < 0.95:
                reg, v = r.choice((0x20, 0x40, 0x60, 0x80, 0xE0)) + r.randrange(32), r.randrange(256)
            else:
                reg, v = r.randrange(256), r.randrange(256)
            if reg == 1 and r.random() < 0.5:
                v |= 0x20
            w.append((t, reg, v))
            if r.random() < 0.2 and reg & 0xF0 == 0xB0:         # (the same value again)
                w.append((t, reg, v))
    pickle.dump(w, open(path, "wb"))
    print(f"{path} : {len(w)} writes")
    return 0


def main():
    if sys.argv[1] == "fuzz":
        return fuzz(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    if sys.argv[1] == "tables":
        t = tables(opl2.Light(opl2.RATE_DSP, EG))
        (ROOT / "build/data/opl_tab.bin").write_bytes(b"".join(struct.pack(">I", v) for v in t))
        return 0
    w = pickle.load(open(sys.argv[2], "rb"))
    first, last = int(sys.argv[3]), int(sys.argv[4])
    if sys.argv[1] == "case":
        return case(w, first, last)
    return compare(w, first, last)


if __name__ == "__main__":
    sys.exit(main())
