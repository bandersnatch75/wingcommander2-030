#!/usr/bin/env python3
# opl2.py at the chip's rate against a reference emulator, Nuked-OPL3 (LGPL, a test tool only, never in the repository
# nor in the program : tools/nuked-opl3/libopl3.dylib, cc -O2 -shared -fPIC -o libopl3.dylib opl3.c) : the same writes,
# the samples compared one by one : 0 different expected.
# Usage : check_opl2.py WRITES.pkl [FIRST_TICK [LAST_TICK]] ; WRITES.pkl : bench.opl, (tick, register, value)
import ctypes
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import opl2  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def reference(writes, first, last, rate=opl2.RATE_CHIP):
    lib = ctypes.CDLL(str(ROOT / "tools/nuked-opl3/libopl3.dylib"))
    chip = ctypes.create_string_buffer(1 << 20)
    lib.OPL3_Reset(chip, ctypes.c_uint32(rate))
    out, i = [], 0
    for t in range(first, last):
        while i < len(writes) and writes[i][0] <= t:
            lib.OPL3_WriteReg(chip, ctypes.c_uint16(writes[i][1]), ctypes.c_uint8(writes[i][2]))
            i += 1
        n = ((t + 1 - first) * rate // 60) - ((t - first) * rate // 60)
        buf = (ctypes.c_int16 * 2)()        # (OPL3_Generate : the stream's resampler lags the chip by one step)
        for _ in range(n):
            lib.OPL3_Generate(chip, buf)
            out.append(buf[0])
    return np.array(out, dtype=np.int64)


def model(writes, first, last):
    """opl2.py in its exact mode at the chip's rate, as the reference mixes : channels 6-8 (their carriers, slots 15-17,
    after its mix) one sample later -> the samples."""
    o = opl2.Opl2(opl2.RATE_CHIP, exact=True)
    out, late, i = [], 0, 0
    for t in range(first, last):
        while i < len(writes) and writes[i][0] <= t:
            o.write(writes[i][1], writes[i][2])
            i += 1
        for _ in range(((t + 1 - first) * opl2.RATE_CHIP // 60) - ((t - first) * opl2.RATE_CHIP // 60)):
            o.next()
            now, delayed = 0, 0
            for k, c in enumerate(o.ch):
                v = c.ops[0].out + c.ops[1].out if c.conn else c.ops[1].out
                if k < 6:
                    now += v
                else:
                    delayed += v
            out.append(max(-32768, min(32767, now + late)))
            late = delayed
    return np.array(out, dtype=np.int64)


def main():
    w = pickle.load(open(sys.argv[1], "rb"))
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    last = int(sys.argv[3]) if len(sys.argv) > 3 else w[-1][0] + 60
    ref, mod = reference(w, first, last), model(w, first, last)
    d = np.nonzero(ref != mod)[0]
    print(f"{len(ref)} samples, rms {ref.std():.0f} : {len(d)} different ({100 * len(d) / len(ref):.3f} %)"
          + (f", first {d[0]} (tick {first + d[0] * 60 // opl2.RATE_CHIP}) {ref[d[0]]} / {mod[d[0]]}, largest "
             f"{abs(ref - mod).max()}" if len(d) else ""))
    return 1 if len(d) else 0


if __name__ == "__main__":
    sys.exit(main())
