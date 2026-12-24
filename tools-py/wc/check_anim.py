#!/usr/bin/env python3
# Checks the animations of the briefing (briefing.play) against the original, image by image : the bench
# plays the briefing of the campaign (scripts/campaign.txt) and records each copy of the buffer of the
# scene (9ED6) to the screen (TM.DRV [7A5A]) with the current line (pointer [bp-4] of the dispatcher
# 0x34b2e) ; for each line, the model plays it on a copy of the original's memory taken
# at the last copy before it, outside the map (same state : images, random 3BD0), and its images
# are compared with those of the original, in order. The bench does a vertical retrace at each
# read of port 3DA : its steps are faster than the 70 Hz of the VGA, the timers (60 Hz)
# therefore cut the close-ups after a different number of images : only the common images are
# compared, counts shown. Navigation map (scene 4) : check_map.py.
# -b K : a bar conversation instead (K : 0 Shotglass, 1 and 2 the pilots ; the bench goes to the bar
# and clicks on the character ; 0x34b2e mode 2).
# -o : the colonel's office (0x35e33, 0x34b2e mode 4) : the bench flies Enyo 1, the player is placed in front of
# the carrier and lands ; the flags OFFICE="2FFA=1,2FFC=1,..." (words of the DGROUP, default below : promotion,
# ejection and Golden Sun, new fighter) written then ; the lines played in mode 4 ([9770] = 4) compared (the
# first line seen : its state is the debriefing's, not compared).
# -m K : the medal ceremony (0x33511, 0x34b2e mode 5) of the medal K : the same landing, 3006 = K written then (and
# the flags OFFICE, default none).
# -c C:V : the cinematic C of the end of a series (0x4847b, 0x34b2e mode 6), its variant V : the same landing, 3008 = C,
# 300A = V written then.
# Usage : check_anim.py [-d] [-i DIR] [-b K] [-o] [-m K] [-c C:V]
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import briefing  # noqa: E402
import ia  # noqa: E402
import world  # noqa: E402
import check_ia  # noqa: E402
from writers import fname  # noqa: E402
from check_scenes import MemOrig, buffer  # noqa: E402

DISPATCHER = (0x34B2E, 0x34F83)


class MemAnim(MemOrig):
    """Block loaded during the line (absent from the starting memory) : taken from the memory of
    the original at the end of the line, at the same address."""

    def __init__(self, ram, ds, over):
        super().__init__(ram, ds)
        self.over = over

    def display(self, off, *args):
        if off == 0x3EEDA:               # (the stars' images : already in the original's memory, else
            if self.l(0x9F46) == 0:      #  loaded by the line : taken from the memory at its end)
                p = struct.unpack_from("<HH", self.over, self.ds * 16 + 0x9F46)
                self.sl(0x9F46, (p[1] << 16) | p[0])
                a = p[1] * 16 + p[0]
                self.ram[a:a + 0x10000] = self.over[a:a + 0x10000]
            return 0
        return super().display(off, *args)

    def boundary(self, off, *args):
        if off == 0x72DB:
            import mission
            d = mission.block(mission.fname(self, args[0]), args[1])
            if bytes(self.ram).find(d[:64]) < 0:
                a = self.over.find(d[:64])
                assert a > 0, "block %d.%d missing" % (args[0], args[1])
                self.ram[a:a + len(d)] = self.over[a:a + len(d)]
        return super().boundary(off, *args)


def main():
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    talk = int(sys.argv[sys.argv.index("-b") + 1]) if "-b" in sys.argv else None
    medal = int(sys.argv[sys.argv.index("-m") + 1]) if "-m" in sys.argv else None
    cine = tuple(int(x) for x in sys.argv[sys.argv.index("-c") + 1].split(":")) if "-c" in sys.argv else None
    office = "-o" in sys.argv or medal is not None or cine is not None   # (the same landing ; mode : 4 office,
    mode = 5 if medal is not None else 6 if cine is not None else 4     #  5 medal, 6 cinematic)
    if office:
        script = lines
    elif talk is None:
        k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
        script = lines[:k + 1]
    else:
        k = [i for i, l in enumerate(lines) if "click 295 70" in l][0]
        script = lines[:k] + ["+155 click %d %d" % ((112, 77), (170, 87), (225, 87))[talk]]
    b = bench.Bench()
    before = [None]             # (the bar : memory when the stars' init, 0x3af36, starts)
    b.play("\n".join(script[:-1] if talk is not None else script))
    if talk is not None:                 # (0xae23's first call from 0x3af36 : its return address)
        def init(mu, addr, size, _):
            dg = (b.base + bench.DGROUP) * 16
            if before[0] is not None or struct.unpack("<H", mu.mem_read(dg + 0x9770, 2))[0] != 2:
                return                   # (the bar's own stars : not this one)
            ss, sp = b.r('ss'), b.r('sp')
            ip, cs = struct.unpack("<HH", mu.mem_read(ss * 16 + sp, 4))
            f = cs * 16 + ip - (0x3AF8D - 0x3AF36)
            if bytes(mu.mem_read(f, 12)) == check_ia.EXE[0x3AF36:0x3AF42]:
                before[0] = (bytes(mu.mem_read(0, 0x100000)),
                            struct.unpack("<H", mu.mem_read((b.base + bench.DGROUP) * 16 + 0x7A8C, 2))[0])
        a_ = b.base * 16 + 0xAE23 - 0x1200
        b.mu.hook_add(UC_HOOK_CODE, init, None, a_, a_)
    ds = b.base + bench.DGROUP
    if office:                           # (landing, the flags of the office)
        for _ in range(60):
            b.tick()
        check_ia.place_landing(b, ds * 16)
        flags = __import__("os").environ.get("OFFICE", "" if medal is not None or cine is not None else
                                             "2FFA=1,2FFC=1,2FFE=1,C27A=1,3000=1,C242=2,3002=0")
        if medal is not None:
            flags = ",".join(x for x in (flags, "3006=%X" % medal) if x)
        if cine is not None:
            flags = ",".join(x for x in (flags, "3008=%X,300A=%X" % cine) if x)
        for f in flags.split(","):
            a_, v_ = (int(x, 16) for x in f.split("="))
            b.mu.mem_write(ds * 16 + a_, struct.pack("<h", v_))
    placed = set()
    t0 = b.ticks
    images = {}                # line -> [images of the buffer]
    firsts = {}                # line -> memory at its first copy (DUMP=n : DGROUP gaps from the state before it)
    states = {}                 # line -> memory at the last copy before it
    ends = {}                  # line -> memory at its last copy
    last_mem = [None]               # memory of the last copy
    first_ptr = []              # pointer of line 0 (13 bytes per line)

    def copy(mu, addr, size, _):
        ss, bp = b.r('ss'), b.r('bp')
        sp = b.r('ss') * 16 + b.r('sp')
        args = struct.unpack("<4H", mu.mem_read(sp + 4, 8))
        if 0x9ED6 not in args:
            return
        if office and struct.unpack("<H", mu.mem_read(ds * 16 + 0x9770, 2))[0] != mode:
            return
        rep = None
        for _ in range(8):
            if not bp:
                break
            obp, ip, cs = struct.unpack("<HHH", mu.mem_read(ss * 16 + bp, 6))
            if DISPATCHER[0] <= (fname(b, cs * 16 + ip) or 0) < DISPATCHER[1]:
                rep = struct.unpack("<HH", mu.mem_read(ss * 16 + obp - 4, 4))
                break
            bp = obp
        if rep is None:
            return
        if not first_ptr:
            if talk is not None:         # (the list's start : [9A6A + 4 k], k : 0, 1 -> 9A6E, 2 -> 9A72)
                first_ptr.append(struct.unpack("<H", mu.mem_read(ds * 16 + 0x9A6A + 4 * talk, 2))[0])
            else:
                first_ptr.append(rep[0])
        n = (rep[0] - first_ptr[0]) // 13
        ram = bytes(mu.mem_read(0, 0x100000))
        e = (ram, struct.unpack("<H", mu.mem_read(ds * 16 + 0x7A8C, 2))[0])
        if n not in images:
            firsts[n] = ram
            images[n] = []
            states[n] = last_mem[0] or before[0] or e   # (first reply seen : the bar, the state at the
                                                  #  stars' init ; else its first image, skipped)
        images[n].append(buffer(ram, ds))
        ends[n] = e
        if reps[n][0] != 4:            # (during the map, 9ED6 describes the buffer of the map)
            last_mem[0] = e

    if medal is not None:
        reps = [r for r in briefing.medal_replies() if r[0] != briefing.END]
    elif cine is not None:
        import mission
        reps = [r for r in briefing.replies_block(mission.block("MIDGAME.V%02d" % cine[0], 5 + cine[1]), 0, 4)
                if r[0] != briefing.END]
    elif office:
        reps = [r for r in briefing.office_replies() if r[0] != briefing.END]
    elif talk is None:
        reps = [r for r in briefing.replies(*world.CAMPAIGN) if r[0] != briefing.END]
    else:
        import mission
        o = (0x10, 0x20, 0x18)[talk]
        reps = [r for r in briefing.replies_block(mission.block(briefing.FILE, 4 * world.CAMPAIGN[0]
                + world.CAMPAIGN[1]), o, o + 4) if r[0] != briefing.END]
        print("replies", [(r[0], r[1], r[4][:40]) for r in reps])
    if talk is not None:                 # (the copy hooked before the click)
        off, seg = struct.unpack_from("<HH", b.dgroup(), 0x7A5A)
        placed.add(seg * 16 + off)
        b.mu.hook_add(UC_HOOK_CODE, copy, None, seg * 16 + off, seg * 16 + off)
        b.play(script[-1])
    while b.ticks < t0 + ((14000 if medal is None and cine is None else 20000) if office else 5900):
        b.tick()
        if b.ticks % 30 == 0:
            off, seg = struct.unpack_from("<HH", b.dgroup(), 0x7A5A)
            if seg * 16 + off and seg * 16 + off not in placed:
                placed.add(seg * 16 + off)
                b.mu.hook_add(UC_HOOK_CODE, copy, None, seg * 16 + off, seg * 16 + off)
                b.mu.ctl_flush_tb()

    print(f"replies views : {sorted(images)}")
    dump = __import__("os").environ.get("DUMP")
    if dump:
        n = int(dump)
        a, b_ = states[n][0][ds * 16:ds * 16 + 0x10000], firsts[n][ds * 16:ds * 16 + 0x10000]
        g, runs = [k for k in range(0x10000) if a[k] != b_[k]], []
        for k in g:
            if runs and k - runs[-1][1] <= 8:
                runs[-1][1] = k
            else:
                runs.append([k, k])
        print("DGROUP gaps before line", n, [f"{x:04X}-{y:04X}" for x, y in runs])
    ok = tot = 0
    for kr in sorted(images):
        r = reps[kr]
        if r[0] == 4 or office and kr == min(images):
            continue
        n = kr
        prev = briefing.scene_played(reps[kr - 1], None) if kr - 1 in images else None
        ram, seg_rot = states[n]
        m = MemAnim(bytearray(ram), ds, ends[n][0])
        m.t = check_ia.test_flight.TABLES
        m.state_rot = struct.unpack_from("<H", ram, seg_rot * 16 + 0x4AA)[0]
        mod = []
        if office:                       # (the previous line played : the last one seen, the lines skipped
            p = max([x for x in images if x < kr - 1], default=None)   #  by a condition aside ; a line
            prev = briefing.scene_played(reps[p], None) if p is not None else None   #  without text : no
            if kr - 1 in images:                                       #  image, its preparation)
                prev = briefing.scene_played(reps[kr - 1], None)
            elif kr - 1 >= 0 and not reps[kr - 1][4]:
                for _ in briefing.play(m, reps[kr - 1], prev):
                    pass
                prev = briefing.scene_played(reps[kr - 1], prev)
        try:
            for e in briefing.play(m, r, prev):
                if e == briefing.IMAGE:
                    mod.append(buffer(bytes(m.ram), ds))
                    if len(mod) == 1 and __import__("os").environ.get("DUMP") == str(kr):
                        a, b_ = bytes(m.ram[ds * 16:ds * 16 + 0x10000]), firsts[kr][ds * 16:ds * 16 + 0x10000]
                        print("  model / original at the first image :",
                              [(hex(k), a[k], b_[k]) for k in range(0x10000) if a[k] != b_[k]][:60])
        except ia.NotModelled as ex:
            print(f"  reply {kr} (scene {r[0]}) : model : {ex}")
            continue
        if __import__("os").environ.get("WORDS"):   # (WORDS=165B,1661 : words of the DGROUP at the end of the
            w_ = [int(x, 16) for x in __import__("os").environ["WORDS"].split(",")]   #  line, original / model)
            print("    words", [(hex(x), struct.unpack_from("<h", ends[n][0], ds * 16 + x)[0], m.w(x)) for x in w_])
        o = images[n]
        if n == min(images) and talk is None:    # (the first reply seen : its first image, skipped)
            o, mod = o[1:], mod[1:]
        c = min(len(o), len(mod))
        gaps = [i for i in range(c) if (o[i] != mod[i]).any()]
        tot += 1
        ok += not gaps
        print(f"  reply {kr:2d} scene {r[0]:2d} : images original {len(o)}, model {len(mod)} ;"
              f" {c - len(gaps)}/{c} identical" + (f" (first different : {gaps[0]},"
              f" {int((o[gaps[0]] != mod[gaps[0]]).sum())} pixels)" if gaps else ""))
        if gaps and "-d" in sys.argv:
            i = gaps[0]
            ys, xs = np.nonzero(o[i] != mod[i])
            print(f"     zone x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}")
            if "-i" in sys.argv:
                from PIL import Image
                d = Path(sys.argv[sys.argv.index("-i") + 1])
                d.mkdir(parents=True, exist_ok=True)
                pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
                for name, t in (("original", o[i]), ("model", mod[i])):
                    im = Image.frombytes("P", (320, 128), t.tobytes())
                    im.putpalette(pal)
                    im.resize((640, 256)).save(d / f"anim_{kr:02d}_{name}.png")
    print(f"{ok} replies out of {tot} identical to the original (common images)")
    return 0 if ok == tot else 1


if __name__ == "__main__":
    sys.exit(main())
