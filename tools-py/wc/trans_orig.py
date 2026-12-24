#!/usr/bin/env python3
# The ten transitions of op A5h (0x4b1bb -> 0x47750 begin, 0x47846 step, 0x478cd end) run by the original's own code in the bench, from
# the introduction's memory (INTRO_AT, the scenes' overlays there) : the source (B3F8) and the picture (CE08 : the VGA screen, A000) given
# patterns, the clock (D130) moved by hand between the steps (a step waits for it to change). -> frames of the picture after each step.
# Usage : trans_orig.py [KIND...] [-o FOLDER] (PNG sheets) ; as a module : run(o, kind, v, src, dst, ticks) for the tests.
import os
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np

STATE = 0xF000                                          # (DS) the transition's block (0x82 bytes : 0x4b1bb takes it from the near heap)


def word(mem, a):
    return int.from_bytes(mem[a:a + 2], "little")


def desc(mem, ds, d):
    seg, table, x0, y0, x1, y1 = struct.unpack("<6H", mem[ds + d:ds + d + 12])
    return seg * 16, ds + table, x0, y0, x1, y1


def window(mem, ds, d):
    """The window d's pixels (rows x columns), as its descriptor reads them."""
    base, table, x0, y0, x1, y1 = desc(mem, ds, d)
    return np.array([[mem[base + ((word(mem, table + 2 * y) + x) & 0xFFFF)] for x in range(x0, x1 + 1)] for y in range(y0, y1 + 1)], np.uint8)


def paint(mem, ds, d, f):
    """f(x, y) -> the window d's pixels (its own coordinates from 0)."""
    base, table, x0, y0, x1, y1 = desc(mem, ds, d)
    for y in range(y0, y1 + 1):
        row = base + word(mem, table + 2 * y)
        for x in range(x0, x1 + 1):
            mem[base + ((word(mem, table + 2 * y) + x) & 0xFFFF)] = f(x - x0, y - y0) & 0xFF


class Runner:
    """The original's memory kept from one call to the next (Original.call gives it back)."""

    def __init__(self, o):
        self.o, self.mem = o, bytearray(o.b.mu.mem_read(0, 0x100000))

    def call(self, f, *args):
        o, got = self.o, []
        o.b.mu.mem_write(0, bytes(self.mem))
        r = o.call(f, list(args), after=lambda b: got.append(bytes(b.mu.mem_read(0, 0x100000))))
        self.mem[:] = got[0]
        return r[0] if isinstance(r, tuple) else r


def run(o, kind, v=40, src=None, dst=None, ticks=1, limit=2000):
    """kind 0-9 ; v the parameter (var 390) ; src, dst : f(x, y) patterns ; ticks : the clock's move a step -> (frames, the state's block
    after begin, after each step)."""
    ds = o.ds
    r = Runner(o)
    paint(r.mem, ds, 0xB3F8, src or (lambda x, y: 0x20 + (x // 8 + y // 8) % 16))
    paint(r.mem, ds, 0xCE08, dst or (lambda x, y: 0x40 + (x // 16) % 8))
    r.mem[ds + STATE:ds + STATE + 0x82] = bytes(0x82)
    ok = r.call(0x47750, 0xB3F8, 0xCE08, kind, v, 1, STATE)
    frames, blocks = [window(r.mem, ds, 0xCE08)], [bytes(r.mem[ds + STATE:ds + STATE + 0x82])]
    if not ok & 0xFF:
        return frames, blocks, False
    for k in range(limit):
        clock = word(r.mem, ds + 0xD130) | word(r.mem, ds + 0xD132) << 16
        clock += ticks
        r.mem[ds + 0xD130:ds + 0xD134] = struct.pack("<I", clock & 0xFFFFFFFF)
        done = r.call(0x47846, STATE) & 0xFF
        frames.append(window(r.mem, ds, 0xCE08))
        blocks.append(bytes(r.mem[ds + STATE:ds + STATE + 0x82]))
        if done:
            break
    r.call(0x478CD, STATE)
    frames.append(window(r.mem, ds, 0xCE08))
    return frames, blocks, True


def main():
    os.environ.setdefault("INTRO_AT", "5300")
    import test_scenevm as tv
    from PIL import Image
    args = sys.argv[1:]
    out = Path(args[args.index("-o") + 1]) if "-o" in args else Path("shots")
    kinds = [int(a) for a in args if a.isdigit()] or list(range(10))
    o = tv.start(-1)
    for kind in kinds:
        frames, blocks, ok = run(o, kind)
        print(f"kind {kind} : {'begun' if ok else 'refused'}, {len(frames) - 2} steps", flush=True)
        pick = [frames[int(i)] for i in np.linspace(0, len(frames) - 1, min(12, len(frames)))]
        h, w = pick[0].shape
        sheet = Image.new("L", (w * 4, h * 3))
        for i, f in enumerate(pick):
            sheet.paste(Image.fromarray((f.astype(np.uint16) * 3 % 256).astype(np.uint8)), ((i % 4) * w, (i // 4) * h))
        sheet.save(out / f"trans_{kind}.png")


if __name__ == "__main__":
    main()
