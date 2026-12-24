#!/usr/bin/env python3
# Checks the first image of the scenes of the briefing (briefing.scene) against the original : the bench plays
# the briefing of the campaign (scripts/campaign.txt) ; at the first copy of the buffer of the scene
# (9ED6) to the screen (TM.DRV [7A5A]) made by a scene routine (stack : return into 0x34b2e), the
# model draws the same scene on a copy of the original's memory, buffer first filled with a
# witness colour ; drawn pixels identical expected (320 x 128 ; the pixels no image
# covers keep in the original the previous contents : counted apart). Images : those the original
# has in memory (blocks found by their contents). Usage : check_scenes.py [-d] (-d : area of the gaps)
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import briefing  # noqa: E402
import mission  # noqa: E402
import pc  # noqa: E402
import pilots as P  # noqa: E402
import check_ia  # noqa: E402
from writers import fname  # noqa: E402

# return into the dispatcher of the scenes (0x34b2e) after the call of the routine of the scene
SCENES = {0x34DD0: 0, 0x34C2C: 1, 0x34C4A: 2, 0x34E90: 3, 0x34EC2: 5, 0x34C71: 20}   # (20 : close-up
# of the speaker [165B])
WITNESS = 0xEE


class MemOrig(pc.MemPC):
    """Memory of the original : loading of a block = the block already in memory (searched by its
    contents), memory freed without effect."""

    def boundary(self, off, *args):
        if off == 0x72DB:
            d = mission.block(mission.fname(self, args[0]), args[1])
            a = bytes(self.ram).find(d[:64])
            assert a > 0, "block %d.%d missing" % (args[0], args[1])
            return ((a >> 4) << 16) | (a & 15)
        if off == 0x70C4:
            return 0
        return super().boundary(off, *args)


def buffer(ram, ds):
    """Buffer 9ED6 : 128 lines of 320 bytes (table of the lines of the descriptor)."""
    seg, table = struct.unpack_from("<HH", ram, ds * 16 + 0x9ED6)
    lines = [struct.unpack_from("<H", ram, ds * 16 + table + 2 * y)[0] for y in range(128)]
    return np.array([np.frombuffer(ram[seg * 16 + o:seg * 16 + o + 320], np.uint8) for o in lines])


def main():
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
    b = bench.Bench()
    b.play("\n".join(lines[:k + 1]))
    ds = b.base + bench.DGROUP
    t0 = b.ticks
    seen, placed, current = [], {}, [None]

    def copy(mu, addr, size, _):
        ss, bp = b.r('ss'), b.r('bp')
        f = None
        for _ in range(6):
            if not bp:
                break
            obp, ip, cs = struct.unpack("<HHH", mu.mem_read(ss * 16 + bp, 6))
            o = fname(b, cs * 16 + ip)
            if o in SCENES:
                f = o
                break
            bp = obp
        if f is None or (f == current[0] and f != 0x34C71):
            return
        if f == 0x34C71 and current[0] == (f, mu.mem_read(ds * 16 + 0x165B, 2)):
            return
        if f == 0x34C71:
            f = (f, bytes(mu.mem_read(ds * 16 + 0x165B, 2)))
        current[0] = f
        seen.append((b.ticks - t0, SCENES[f if isinstance(f, int) else f[0]], bytes(mu.mem_read(0, 0x100000)),
                    struct.unpack("<H", mu.mem_read(ds * 16 + 0x7A8C, 2))[0]))

    def put():
        d = b.dgroup()
        off, seg = struct.unpack_from("<HH", d, 0x7A5A)
        lin = seg * 16 + off
        if lin and lin not in placed:
            placed[lin] = b.mu.hook_add(UC_HOOK_CODE, copy, None, lin, lin)
            b.mu.ctl_flush_tb()
    while b.ticks < t0 + 5900:
        b.tick()
        if b.ticks % 30 == 0:
            put()
    ok = 0
    for t, s, ram, seg_rot in seen:
        m = MemOrig(bytearray(ram), ds)
        m.t = check_ia.test_flight.TABLES
        m.state_rot = struct.unpack_from("<H", ram, seg_rot * 16 + 0x4AA)[0]
        P.tm_fill(m, 0x9ED6, WITNESS)
        if s == 20:
            s += m.w(0x165B)
        briefing.scene(m, 0x9ED6, s)
        o, e = buffer(ram, ds), buffer(bytes(m.ram), ds)
        free = e == WITNESS                 # (transparent pixels of all the images : the original
        n = int(((o != e) & ~free).sum())  #  keeps there the previous contents)
        ok += n == 0
        print(f"  tick {t:5d} : scene {s} : {n} pixels d'gap ({int(free.sum())} non dessines)")
        if n and "-d" in sys.argv:
            ys, xs = np.nonzero(o != e)
            print(f"     area x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()} ; original {sorted(set(o[o != e].tolist()))[:8]}"
                  f", model {sorted(set(e[o != e].tolist()))[:8]}")
    print(f"{ok} scenes out of {len(seen)} identical to the original")
    return 0 if ok == len(seen) else 1


if __name__ == "__main__":
    sys.exit(main())
