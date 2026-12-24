#!/usr/bin/env python3
# Checks the introduction (intro.F_492c0 : the conductor, 0x492c0) against the original, image by image :
# the bench starts the game ; at the call of 0x492c0 by main (0x52d2) the memory is taken (-n : 772C = 0
# first, no sound card : durations set by counters ; else the bench's AdLib, 772C = 2 : the music's
# position 7730 decides) ; each image the original shows (0x54f8) : its scene buffer (9ED6, 320 x 128)
# and 7730 recorded ; at the return, the memory taken again (blocks loaded during the introduction).
# The model plays the introduction on the first memory (the blocks : found in the second ; the scene's
# descriptor : the original's, after 0x542b ; 7730 : after its image k, the original's value at that
# image ; in a wait without images (m.tick), the next value) and its images are compared with the
# original's, in order.
# Usage : check_intro.py [-n] [-i DIR] (DIR : the first different image, original and model)
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import check_ia  # noqa: E402
import intro  # noqa: E402
import mission  # noqa: E402
from check_scenes import MemOrig, buffer  # noqa: E402

CALL, AFTER = 0x52D2, 0x52D7            # main : the call of 0x492c0, the instruction after it
NO_EFFECT = (0xC8AA, 0xF1E8, 0x8A88, 0xB76F, 0xB724, 0x8494, 0xC2EE, 0xEE9B, 0xCC00, 0x10612,
             0x5490)


class MemIntro(MemOrig):
    def __init__(self, ram, ds, over, scene, music):
        super().__init__(ram, ds)
        self.over, self.scene, self.images, self.music = over, scene, [], music

    def display(self, off, *args):
        if off == 0x72DB:                     # (a block : at the address the original loaded it)
            d = mission.block(mission.fname(self, args[0]), args[1])
            a = self.over.find(d[:64])
            assert a > 0, "block %d.%d missing" % (args[0], args[1])
            self.ram[a:a + len(d)] = self.over[a:a + len(d)]
            return ((a >> 4) << 16) | (a & 15)
        if off == 0x542B:                     # (the scene : the original's descriptor and lines)
            self.d[0x9EA2:0x9EB2] = self.scene[0x9EA2:0x9EB2]
            self.d[0x9ED6:0x9EE6] = self.scene[0x9ED6:0x9EE6]
            t = struct.unpack_from("<H", self.scene, 0x9ED8)[0]
            self.d[t:t + 256] = self.scene[t:t + 256]
            return 0
        if off == 0x54F8:
            self.images.append(buffer(bytes(self.ram), self.ds))
            k = len(self.images)
            if k <= len(self.music):
                self.sw(0x7730, self.music[k - 1])
            return 0
        if off == 0x7944:                     # (no key)
            return 0
        if off in NO_EFFECT:
            return 0
        raise ValueError("display 0x%x" % off)

    def display_l(self, off, *args):
        return self.display(off, *args)

    def tick(self):                           # (a wait without images : the music's next position)
        later = [v for v in self.music[len(self.images):] if v > self.w(0x7730)]
        if not later:
            raise ValueError("music : no position after %d" % self.w(0x7730))
        self.sw(0x7730, later[0])

    def sound(self, *args):
        return 0

    def image(self):
        pass


def main():
    b = bench.Bench()
    ds = b.base + bench.DGROUP
    start, after542, images, done, music = [], [], [], [], []

    def call(mu, addr, size, _):
        if not start:
            if "-n" in sys.argv:
                mu.mem_write(ds * 16 + 0x772C, struct.pack("<H", 0))
            start.append(bytes(mu.mem_read(0, 0x100000)))

    def show(mu, addr, size, _):
        if start and not done:
            ram = bytes(mu.mem_read(0, 0x100000))
            if not after542:
                after542.append(ram[ds * 16:ds * 16 + 0x10000])
            images.append(buffer(ram, ds))
            music.append(struct.unpack_from("<H", ram, ds * 16 + 0x7730)[0])

    def end(mu, addr, size, _):
        if start and not done:
            done.append(bytes(mu.mem_read(0, 0x100000)))

    for off, f in ((CALL, call), (AFTER, end), (0x54F8, show)):
        a = b.base * 16 + off - 0x1200
        b.mu.hook_add(UC_HOOK_CODE, f, None, a, a)
    while not done and b.ticks < 30000:
        b.tick()
    if not done:
        print("introduction not over")
        return 1
    m = MemIntro(bytearray(start[0]), ds, done[0], after542[0], music)
    m.t = check_ia.test_flight.TABLES
    intro.F_492c0(m)
    n = min(len(images), len(m.images))
    diff = [k for k in range(n) if (images[k] != m.images[k]).any()]
    print(f"introduction : original {len(images)} images, model {len(m.images)} ; "
          f"{n - len(diff)} identical out of {n}" + (f" ; first different : {diff[0]}" if diff else ""))
    if diff and "-v" in sys.argv:
        print("  different :", diff[:60])
    if diff and "-i" in sys.argv:
        from PIL import Image
        d = Path(sys.argv[sys.argv.index("-i") + 1])
        d.mkdir(parents=True, exist_ok=True)
        pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
        for name, a in (("original", images[diff[0]]), ("model", m.images[diff[0]])):
            im = Image.frombytes("P", (320, 128), np.ascontiguousarray(a).tobytes())
            im.putpalette(pal)
            im.save(d / f"intro_{diff[0]}_{name}.png")
    return 0 if not diff and len(images) == len(m.images) else 1


if __name__ == "__main__":
    sys.exit(main())
