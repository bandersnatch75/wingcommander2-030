#!/usr/bin/env python3
# Checks "View your medals" in the barracks (barracks.medals_start : 0x38be4, the dress uniform 0x33479) against the
# original : the bench plays the campaign up to the barracks (scripts/campaign.txt), clicks on "View your medals" ;
# at the uniform's key (0x79fe) the original's memory is kept. The model plays medals_start on a copy of the memory
# taken before the click (the blocks the original loads meanwhile : taken from the memory at the key ; 0x542b : the
# original's descriptors) ; compared : the scene (9ED6, 128 lines, at 0x54f8) and the subtitle's lines of the screen
# (152 to 199). Usage : check_medals.py [-i DIR]
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import barracks  # noqa: E402
import bench  # noqa: E402
import check_ia  # noqa: E402
import mission  # noqa: E402
from check_scenes import MemOrig, buffer  # noqa: E402

NO_EFFECT = (0x10612, 0x70C4)


class MemMedals(MemOrig):
    def __init__(self, ram, ds, over):
        super().__init__(ram, ds)
        self.over, self.scenes = over, []

    def display(self, off, *args):
        if off == 0x72DB:
            if not args:                      # (0x3601a : its blocks read from the files)
                return 0
            d = mission.block(mission.fname(self, args[0]), args[1])
            a = self.over.find(d[:64])
            assert a > 0, "block %d.%d missing" % (args[0], args[1])
            self.ram[a:a + len(d)] = self.over[a:a + len(d)]
            return ((a >> 4) << 16) | (a & 15)
        if off == 0x542B:                     # (the original : 98B8 filled, its descriptors cut)
            o = self.over[self.ds * 16:self.ds * 16 + 0x10000]
            for a in (0x9EA2, 0x9ED6):
                self.d[a:a + 0x10] = o[a:a + 0x10]
            return 0
        if off == 0x54F8:
            self.scenes.append(buffer(bytes(self.ram), self.ds))
            return 0
        if off in NO_EFFECT:
            return 0
        raise ValueError("display 0x%x" % off)

    def display_l(self, off, *args):
        return self.display(off, *args)

    def boundary(self, off, *args):
        if off in NO_EFFECT:
            return 0
        return self.display(off, *args)

    def image(self):
        pass


def main():
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
    b = bench.Bench()
    b.play("\n".join(lines[:k]) + "\n+200")
    ds = b.base + bench.DGROUP
    caps = []
    a = b.base * 16 + 0x79FE - 0x1200
    b.mu.hook_add(UC_HOOK_CODE, lambda mu, *_: caps.append(bytes(mu.mem_read(0, 0x100000))), None, a, a)
    ram0 = bytes(b.mu.mem_read(0, 0x100000))
    b.click(130, 60)
    t0 = b.ticks
    while not caps and b.ticks < t0 + 600:
        b.tick()
    if not caps:
        print("the original did not wait for a key")
        return 1
    over = caps[0]
    m = MemMedals(bytearray(ram0), ds, over)
    m.t = check_ia.test_flight.TABLES
    s = barracks.Barracks()
    s.medal_t = 0
    r = barracks.medals_start(m, s)
    if r != 1 or not m.scenes:
        print("the model did not show the uniform", r)
        return 1
    o, e = buffer(over, ds), m.scenes[-1]
    n = int((o != e).sum())
    so = np.frombuffer(over[0xA0000 + 152 * 320:0xA0000 + 64000], np.uint8)
    se = np.frombuffer(bytes(m.ram[0xA0000 + 152 * 320:0xA0000 + 64000]), np.uint8)
    nt = int((so != se).sum())
    print(f"the uniform : scene {n} pixels different, subtitle {nt}")
    if (n or nt) and "-i" in sys.argv:
        from PIL import Image
        d = Path(sys.argv[sys.argv.index("-i") + 1])
        d.mkdir(parents=True, exist_ok=True)
        pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
        for nm, px in (("original", bytes(over[0xA0000:0xA0000 + 64000])), ("model", bytes(m.ram[0xA0000:0xA0000 + 64000]))):
            im = Image.frombytes("P", (320, 200), px)
            im.putpalette(pal)
            im.save(d / f"medals_screen_{nm}.png")
        for nm, a_ in (("original", o), ("model", e)):
            im = Image.fromarray(a_.astype(np.uint8), "P")
            im.putpalette(pal)
            im.save(d / f"medals_scene_{nm}.png")
    return int(bool(n or nt))


if __name__ == "__main__":
    sys.exit(main())
