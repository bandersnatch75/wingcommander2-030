#!/usr/bin/env python3
# Who writes what during a flight step : bench (bench.py) led to the combat by a script, then
# breakpoint on the writes into areas of the DGROUP during N steps ; each offending instruction
# is found in WC.EXE (resident : address ; overlay : search for its bytes) and
# attached to its function (first 55 8B EC before it).
# Usage : writers.py SCRIPT [N] [ZONE...]   (ZONE = name:start:size in hex, DGROUP)
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
import numpy as np
from unicorn import UC_HOOK_MEM_WRITE

ZONES = {"position": (0xA9C2, 0x300), "speed": (0xCAE2, 0x300), "right_axis": (0xAEB6, 0x300),
         "top_axis": (0xB1B6, 0x300), "front_axis": (0xB4B6, 0x300)}
EXE = (bench.ROOT / "orig/gog/WC.EXE").read_bytes()


OVL = np.frombuffer(EXE, np.uint8)[0x20BC0:]


def fname(b, lin):
    """Offset in WC.EXE of the instruction at lin (memory of the bench). Overlays : approximate
    comparison of 48 bytes (the far calls there are relocated at loading) ; best
    position if at least 44 bytes equal and unique."""
    img = lin - b.base * 16
    if 0 <= img < 0x20BC0 - 0x1200:
        return img + 0x1200
    w = np.frombuffer(bytes(b.mu.mem_read(lin - 16, 48)), np.uint8)
    win = np.lib.stride_tricks.sliding_window_view(OVL, 48)
    equal = (win == w).sum(axis=1)
    k = int(equal.argmax())
    if equal[k] < 44 or (equal == equal[k]).sum() > 1:
        return None
    return 0x20BC0 + k + 16


def function(off):
    if off is None:
        return None
    k = EXE.rfind(b"\x55\x8b\xec", 0, off + 1)
    return k


def main():
    script = Path(sys.argv[1]).read_text()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    zones = dict(ZONES)
    for z in sys.argv[3:]:
        name, d, t = z.split(":")
        zones[name] = (int(d, 16), int(t, 16))
    b = bench.Bench()
    b.play(script)
    ds = (b.base + bench.DGROUP) * 16
    seen = defaultdict(Counter)

    def written(mu, access, address, size, value, _):
        a = address - ds
        for name, (d, t) in zones.items():
            if d <= a < d + t:
                lin = b.r('cs') * 16 + b.r('ip')
                seen[name][(lin, (a - d) // 12)] += 1
    b.mu.hook_add(UC_HOOK_MEM_WRITE, written, None, ds, ds + 0xFFFF)
    p0 = b.step
    while b.step < p0 + n:
        b.tick()
    cache = {}
    for name, c in seen.items():
        par_f = defaultdict(set)
        for (lin, obj), k in c.items():
            if lin not in cache:
                off = fname(b, lin)
                cache[lin] = (off, function(off))
            off, f = cache[lin]
            par_f[(f, off)].add(obj)
        print(name)
        for (f, off), objs in sorted(par_f.items(), key=lambda x: (x[0][0] or 0, x[0][1] or 0)):
            f_ = f"{f:06x}" if f is not None else "?"
            o_ = f"{off:06x}" if off is not None else "?"
            print(f"  function {f_}  instruction {o_}  objects {sorted(objs)[:12]}")


if __name__ == "__main__":
    main()
