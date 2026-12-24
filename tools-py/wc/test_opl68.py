#!/usr/bin/env python3
# src/opl68.i (the TT's OPL2 on the 68030) against opl2.Tt, to the bit, in Hatari (scripts/opl68_test.sh).
#   test_opl68.py case WRITES.pkl FIRST LAST : build/data/oplt68.bin (big-endian) : number of blocks, per block : its writes'
#     number (word), the writes (register << 8 | value)
#   test_opl68.py compare WRITES.pkl FIRST LAST : emu/hd/OPLT68.BIN (ticks of 200 Hz, samples, the sums) against the model
#   test_opl68.py live FOLDER : LOG.BIN (blocks made before each write, the write) and OUT.BIN (the DMA's bytes) of FIGHT8L
#     (scripts/opl68_live.sh) against the model : output() >> 8, saturated (no speech : the bytes up to the first one)
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import opl2  # noqa: E402
import test_opl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def blocks(writes, first, last):
    test_opl.EG = 16
    return test_opl.blocks(writes, first, last, opl2.RATE_TT)


def case(writes, first, last):
    bl = blocks(writes, first, last)
    b = bytearray(struct.pack(">I", len(bl)))
    for w in bl:
        b += struct.pack(">H", len(w))
        for r, v in w:
            b += struct.pack(">H", (r << 8) | v)
    path = ROOT / "build/data/oplt68.bin"
    path.write_bytes(b)
    print(f"{path.name} : {len(bl)} blocks, {len(b)} bytes")


def compare(writes, first, last):
    d = (ROOT / "emu/hd/OPLT68.BIN").read_bytes()
    ticks, n = struct.unpack(">II", d[:8])
    got = struct.unpack(f">{(len(d) - 8) // 4}i", d[8:])
    m = opl2.Tt()
    bad = 0
    k = 0
    for w in blocks(writes, first, last):
        for r, v in w:
            m.write(r, v)
        for _ in range(16):
            want = m.next()
            if k >= len(got) or got[k] != want:
                if bad < 10:
                    print(f"  sample {k} : {got[k] if k < len(got) else None}, the model {want}")
                bad += 1
            k += 1
    sec = n / opl2.RATE_TT
    print(f"{n} samples ({sec:.2f} s of sound) in {ticks / 200:.2f} s : {100 * ticks / 200 / sec:.0f} % of the processor ; "
          f"{'0 difference' if not bad else f'{bad} differences'}")
    return 1 if bad else 0


def live(folder):
    log = (Path(folder) / "LOG.BIN").read_bytes()
    out = (Path(folder) / "OUT.BIN").read_bytes()
    writes = [struct.unpack_from(">II", log, i) for i in range(0, len(log), 8)]
    got = struct.unpack(f"{len(out)}b", out)
    m = opl2.Tt()
    w = 0
    k = 0
    first = None
    same = 0
    b = 0
    while k < len(got):
        while w < len(writes) and writes[w][0] <= b:
            m.write((writes[w][1] >> 8) & 0xFF, writes[w][1] & 0xFF)
            w += 1
        for _ in range(16):
            if k >= len(got):
                break
            want = max(-128, min(127, opl2.output(m.next()) >> 8))
            if got[k] == want:
                same += 1
            elif first is None:
                first = k
            k += 1
        b += 1
    loud = sum(1 for g in got if g)
    print(f"{len(writes)} writes, {len(got)} bytes ({len(got) / opl2.RATE_TT:.1f} s), {loud} not 0 ; {same} as the model ; "
          f"first difference : {'none' if first is None else f'byte {first} ({first / opl2.RATE_TT:.2f} s)'}")
    return 0 if first is None else 1


if __name__ == "__main__":
    if sys.argv[1] == "live":
        sys.exit(live(sys.argv[2]))
    import pickle
    w = pickle.load(open(sys.argv[2], "rb"))
    a, b = int(sys.argv[3]), int(sys.argv[4])
    sys.exit(case(w, a, b) if sys.argv[1] == "case" else compare(w, a, b))
