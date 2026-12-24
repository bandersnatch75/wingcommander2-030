#!/usr/bin/env python3
# Checks the end of the campaign (ending.py) against the original, image by image : the bench flies Enyo 1 like
# check_anim.py -o, lands, and the flags make it the last mission of series 12 (-v : the victory, 0x3d7fc) or 13
# (-d : the defeat, 0x3de42) : C256, C255 = 3, C280 points ; the ending's entry found in memory (its overlay) : the
# random state (3BD0) and the victory's two locals never set (its stack) taken at its call of 0x54aa ; each image the original shows
# (0x5415 : the view ; 0x54f8 : the scene of the credits) recorded with the screen. The model plays the ending on
# a World at the end of a mission (F_mission then 0x3f63c, C256 and the random state the original's) ; the images
# compared in order (the view only : lines 0 to 151, the subtitles excluded : -s with them).
# Usage : check_end.py -v|-d [-c] [-s] [-i DIR]   (-c : the credits too)
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import check_ia  # noqa: E402
import ending  # noqa: E402
import flight  # noqa: E402
import mission  # noqa: E402
import start_state  # noqa: E402
import world  # noqa: E402

EXE = check_ia.EXE


def main():
    vic = "-v" in sys.argv
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    b = bench.Bench()
    b.play("\n".join(lines))
    ds = b.base + bench.DGROUP
    for _ in range(60):
        b.tick()
    check_ia.place_landing(b, ds * 16)
    for a, v, n in ((0xC256, 12 if vic else 13, 1), (0xC255, 3, 1), (0xC280, 0x7000, 2), (0x3006, -1, 2)):
        b.mu.mem_write(ds * 16 + a, struct.pack("<b" if n == 1 else "<h", v))
    after, frame = (0x3D828, 0x18C) if vic else (0x3DE89, 0x22)   # (the call of 0x54aa : its return, the frame)
    state, images, credits = {}, [], []

    def entry(mu, addr, size, _):           # 0x54aa (resident) called by the ending : its return address
        if "rnd" in state:
            return
        sp = b.r('ss') * 16 + b.r('sp')
        ip, cs = struct.unpack("<HH", mu.mem_read(sp, 4))
        r = cs * 16 + ip
        got, mask = bytes(mu.mem_read(r, 16)), check_ia._mask(after, 16)
        if any(mask[k] and got[k] != EXE[after + k] for k in range(16)):
            return
        bp = sp + 4 + 4 + frame
        state["rnd"] = bytes(mu.mem_read(ds * 16 + 0x3BD0, 4))
        state["wait0"] = struct.unpack("<h", mu.mem_read(bp - 0xA, 2))[0]
        state["zq0"] = struct.unpack("<i", mu.mem_read(bp - 0x18, 4))[0]
        state["c256"] = mu.mem_read(ds * 16 + 0xC256, 1)[0]

    def show(mu, addr, size, _):
        if "rnd" in state:
            (credits if "end" in state else images).append(bytes(mu.mem_read(0xA0000, 64000)))

    def show2(mu, addr, size, _):
        if "rnd" in state:
            state["end"] = 1
            credits.append(bytes(mu.mem_read(0xA0000, 64000)))
    for off, f in ((0x5415, show), (0x54F8, show2), (0x54AA, entry)):
        a = b.base * 16 + off - 0x1200
        b.mu.hook_add(UC_HOOK_CODE, f, None, a, a)
    t0 = b.ticks
    while b.ticks < t0 + 40000 and len(credits) < 330:
        b.tick()
    if "rnd" not in state:
        print("ending not reached")
        return 1
    print(f"original : {len(images)} images of the ending, {len(credits)} of the credits ; random {state['rnd'].hex()},"
          f" locals {state['wait0']} {state['zq0']}")
    m = world.World(start_state.state_falcon(EXE, None), flight.Tables.from_exe(EXE))
    world.init_screen(m)
    m.si_6e29 = m.w(0x8501) & 0xFFFF
    mission.F_mission(m, 12 if vic else 13, 3)
    mission.F_3f63c(m)
    m.sb(0xC256, state["c256"])
    m.d[0x3BD0:0x3BD4] = state["rnd"]
    mod, modc = [], []
    m.image = lambda: mod.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
    if vic:
        ending.victory(m, state["wait0"], state["zq0"])
    else:
        ending.defeat(m)
    rows = 200 if "-s" in sys.argv else 152
    res = 0
    for name, o, md in (("ending", images, mod),):
        n = min(len(o), len(md))
        diff = [k for k in range(n) if o[k][:320 * rows] != md[k][:320 * rows]]
        show = __import__("os").environ.get("SHOW")      # SHOW=k,... : those images (original, model) as PNG
        if show and "-i" in sys.argv:
            diff_show = [int(x) for x in show.split(",")]
        else:
            diff_show = []
        print(f"{name} : original {len(o)}, model {len(md)} ; {n - len(diff)} identical out of {n}"
              + (f" ; first different : {diff[0]}" if diff else ""))
        if diff and "-i" in sys.argv:
            from PIL import Image
            d = Path(sys.argv[sys.argv.index("-i") + 1])
            d.mkdir(parents=True, exist_ok=True)
            pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
            for k in [diff[0]] + [x for x in diff_show if x < n]:
                for nm, a in (("original", o[k]), ("model", md[k])):
                    im = Image.frombytes("P", (320, 200), a)
                    im.putpalette(pal)
                    im.save(d / f"end_{k}_{nm}.png")
        res |= bool(diff)
    return res


if __name__ == "__main__":
    sys.exit(main())
