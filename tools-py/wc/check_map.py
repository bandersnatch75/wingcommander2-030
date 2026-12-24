#!/usr/bin/env python3
# Checks the navigation map of the briefing (navmap.F_32a62) against the original : the bench plays the
# briefing of the campaign up to the copy of the map to the screen (TM.DRV [7A5A] : 9ED6 -> 9EA2) ; the
# model redoes the map on a copy of the original's memory ; identical buffer (260 x 156)
# expected. Usage : check_map.py [-i FOLDER] (images : original, model) ; another mission : MAP_SCRIPT=script (up to
# its line "click 300 50") with WC_ARGS, e.g. WC_ARGS="Origin s5 m1" MAP_SCRIPT=tools-py/wc/scripts/enyo2.txt
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import navmap  # noqa: E402
import check_ia  # noqa: E402
from check_scenes import MemOrig  # noqa: E402
from writers import fname  # noqa: E402

L, H = 0x104, 0x9C


def buffer(ram, ds):
    seg, table = struct.unpack_from("<HH", ram, ds * 16 + navmap.BUFFER)
    lines = [struct.unpack_from("<H", ram, ds * 16 + table + 2 * y)[0] for y in range(H)]
    return np.array([np.frombuffer(ram[seg * 16 + o:seg * 16 + o + L], np.uint8) for o in lines])


def main():
    script = __import__("os").environ.get("MAP_SCRIPT", "tools-py/wc/scripts/campaign.txt")
    lines = (bench.ROOT / script).read_text().splitlines()
    k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
    b = bench.Bench()
    b.play("\n".join(lines[:k + 1]))
    ds = b.base + bench.DGROUP
    t0 = b.ticks
    seen = []

    def copy(mu, addr, size, _):
        sp = b.r('ss') * 16 + b.r('sp')
        ip, cs = struct.unpack("<2H", mu.mem_read(sp, 4))
        if not seen and fname(b, cs * 16 + ip) == 0x32C17:     # (copy of the map : 0x32a62)
            seen.append((bytes(mu.mem_read(0, 0x100000)),
                        struct.unpack("<H", mu.mem_read(ds * 16 + 0x7A8C, 2))[0]))
    placed = set()
    while b.ticks < t0 + 3100 and not seen:
        b.tick()
        if b.ticks % 30 == 0:
            off, seg = struct.unpack_from("<HH", b.dgroup(), 0x7A5A)
            if (seg, off) not in placed:
                placed.add((seg, off))
                b.mu.hook_add(UC_HOOK_CODE, copy, None, seg * 16 + off, seg * 16 + off)
                b.mu.ctl_flush_tb()
    if not seen:
        print("plan non seen")
        return 1
    ram, seg_rot = seen[0]
    m = MemOrig(bytearray(ram), ds)
    m.t = check_ia.test_flight.TABLES
    m.state_rot = struct.unpack_from("<H", ram, seg_rot * 16 + 0x4AA)[0]
    import pilots as P
    P.tm_fill(m, navmap.BUFFER, 0xEE)          # (witness : everything must be redrawn)
    navmap.F_32a62(m, 0x12C4, 0)
    o, e = buffer(ram, ds), buffer(bytes(m.ram), ds)
    n = int((o != e).sum())
    print(f"map : {n} pixels with a gap out of {L * H}")
    if n:
        ys, xs = np.nonzero(o != e)
        print(f"  zone x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}")
    if "-i" in sys.argv:
        from PIL import Image
        d = Path(sys.argv[sys.argv.index("-i") + 1])
        d.mkdir(parents=True, exist_ok=True)
        pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
        for name, a in (("original", o), ("model", e)):
            im = Image.frombytes("P", (L, H), a.tobytes())
            im.putpalette(pal)
            im.resize((L * 3, H * 3)).save(d / f"navmap_{name}.png")
    return 0 if n == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
