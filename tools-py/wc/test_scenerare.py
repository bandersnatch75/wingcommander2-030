#!/usr/bin/env python3
# The scenes' rare functions (scenerare.py) against the original's code called by itself, on states made here, for what the scenes of the
# tests do not show : the music's list (loaded, found, freed : the first, the last, one in the middle, all), the films (a block after the
# other, the read-ahead over, the end), the text's clip, the windows, the sprites' copies, a level freed. Then the Falcon's expanded memory
# (sceneheap.high_take : its own, no original) : random blocks, none over another, all given back.
# Usage : test_scenerare.py [PART OF A NAME]. Made from the introduction of a new game (test_scenevm.start(-1)), INTRO_AT 5300 by default
# (the scenes' overlay whole in memory).
import os
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sceneeng as eng
import sceneheap as heap
import scenerare as rare
import scenesay as say
import scenevm as vm
import test_weapons as t
import test_sceneheap as th
import test_flight

ALL = {**eng.FUNCS, **heap.FUNCS, **say.NEAR, **say.FUNCS, **rare.FUNCS, **rare.NEAR, 0xDEE6: eng.copy, 0xDEEA: eng.fill}
WORK = lambda a: 0xA4F0 <= a < 0xA524 or 0xDD00 <= a < 0xDD60       # (DS : 0x1361a's own variables)
FILM = "dock.v00"                                       # (two small blocks)


class Chain(th.Chain):
    """test_sceneheap.Chain with every function modelled ; the others : 0, 0."""

    def call(self, f, *args):
        self.calls.append([f, [x & 0xFFFF for x in args]])
        writes, r, fn = {}, 0, ALL.get(f)
        if fn:
            sub = Chain(self.b, self.ds, self.sp - 0x100)
            r = fn(sub, *args) or 0
            writes = {**sub.after, **sub.writes}
            for a, v in writes.items():
                self.writes.pop(a, None)
                self.after[a] = v
        self.log.append([f, [x & 0xFFFF for x in args], writes, r & 0xFFFF, r >> 16])
        return r & 0xFFFF, r >> 16


def made_up(image, ds, seed=4):
    """[(name, f, args, image)]"""
    rnd, out, dseg = random.Random(seed), [], ds >> 4
    image = bytearray(image)

    def put(a, data, b=None):
        (image if b is None else b)[a:a + len(data)] = data

    def word(a, b=None):
        return int.from_bytes((image if b is None else b)[ds + a:ds + a + 2], "little")

    def case(name, f, args, *puts, on=None):
        b = bytearray(on or image)
        for a, data in puts:
            b[a:a + len(data)] = data
        out.append((name, f, args, bytes(b)))
        return bytes(b)

    def after(f, args, b):
        m = Chain(lambda a: b[a], ds)
        r = ALL[f](m, *args)
        b = bytearray(b)
        for a, v in {**m.after, **m.writes}.items():
            b[a] = v
        return bytes(b), r

    W = lambda *v: struct.pack(f"<{len(v)}H", *[x & 0xFFFF for x in v])
    clean = bytes(image)
    # --- the music
    b = bytearray(clean)
    _, seg, sprites = th.scene_memory(b, ds)
    put(seg * 16 + 0x40, b"music.a01\0music.a00\0", b)
    put(seg * 16 + 0x20, bytes([0] * 3 + [1] * 9), b)
    put(seg * 16 + 0x30, bytes([0, 1, 2, 6, 7, 8, 9, 10, 11, 12, 13, 14]), b)
    put(ds + 0x9D3E, W(0, seg), b)
    put(ds + rare.HEAD, W(0, 0), b)
    put(ds + heap.EMS, W(1), b)
    b = bytes(b)
    case("music, no card", 0x4B7FC, [0, rare.HEAD], (ds + 0xA52C, W(0)), on=b)
    case("music, no expanded memory", 0x4B7FC, [0, rare.HEAD], (ds + heap.EMS, W(0)), on=b)
    case("music, no list", 0x4B9BE, [0, rare.HEAD], on=b)
    case("music, card 3", 0x4B7FC, [0, rare.HEAD], (ds + 0xA52C, W(3)), on=b)
    case("music found, no list", 0x4BB30, [0], on=b)
    case("music found, DS:0", 0x4BB30, [0], (ds + rare.HEAD, W(0, dseg)), on=b)
    for n in (3, 0, 4, 1):
        case(f"music {n} loaded", 0x4B7FC, [n, rare.HEAD], on=b)
        b, _ = after(0x4B7FC, [n, rare.HEAD], b)
    for n in (3, 0, 1, 4):
        case(f"music {n} there", 0x4B7FC, [n, rare.HEAD], on=b)
    for n in (3, 0, 4, 1, 7):
        case(f"music {n} found", 0x4BB30, [n], on=b)
        case(f"music {n} freed", 0x4B9BE, [n, rare.HEAD], on=b)
    case("music, all freed", 0x4B9BE, [0xFF, rare.HEAD], on=b)
    case("music freed, no card", 0x4B9BE, [0xFF, rare.HEAD], (ds + 0xA52C, W(0)), on=b)
    b, _ = after(0x4B9BE, [0, rare.HEAD], b)
    case("music, freed again, all", 0x4B9BE, [0xFF, rare.HEAD], on=b)
    # --- the films (the blocks read ahead in the plain heap : no pages for them)
    b = bytearray(clean)
    _, seg, sprites = th.scene_memory(b, ds)
    put(ds + heap.EMS, W(0), b)
    put(ds + rare.FILMS, bytes(8 * 15), b)
    put(seg * 16 + 0x40, b"music.a01\0" + FILM.encode() + b"\0", b)
    put(seg * 16 + 0x20, bytes([0, 1, 1]), b)
    put(seg * 16 + 0x30, bytes([0, 0, 1]), b)
    s = sprites[0]
    a = seg * 16 + s
    put(a, b"\1", b)
    put(a + 4, W(4, 0, 0), b)
    put(a + 0xC, W(2, 0), b)
    b = bytes(b)
    for n in (0, 1, 2):
        case(f"film {n} started", 0x4CB1A, [s, seg, n, 0, seg], on=b)
    b, _ = after(0x4CB1A, [s, seg, 1, 0, seg], b)
    case("film, the block not over", 0x4CC2C, [s, seg], on=b)
    case("film, over", 0x4CC2C, [s, seg], (a + 0xE, W(2)), on=b)
    case("film, negative", 0x4CC2C, [s, seg], (a + 0xE, W(-3)), on=b)
    one = case("film, the next block", 0x4CC2C, [s, seg], (a + 0xE, W(1)), on=b)
    b, _ = after(0x4CC2C, [s, seg], one)
    case("film, read again", 0x4CC2C, [s, seg], (a + 0xE, W(2)), (a + 0xC, W(9)), (a + 0x3F, W(0)), on=b)
    case("film, no image of its own", 0x4CC2C, [s, seg], (a + 0xE, W(2)), (a + 0xC, W(9)), (a + 6, W(0, 0)), on=b)
    case("film, an image not of the film", 0x4CC2C, [s, seg], (a + 0xE, W(2)), (a + 0xC, W(9)), (a + 0x3F, W(1)), (a + 6, W(0, 0x7000)), (ds + 0xCED0, W(0, 0)), on=b)
    case("films freed", 0x4CB80, [], on=b)
    case("films freed, another kind", 0x4CB80, [], (a + 4, W(1)), on=b)
    case("films freed, none", 0x4CB80, [], (ds + rare.FILMS, bytes(120)), on=b)
    # --- the text (a line said : nothing drawn), its clip
    for k in range(7):
        x, y = rnd.choice(((-1, -1), (10, -1), (-1, 20), (30, 40)))
        case(f"text {k}", 0x4AFB7, [x & 0xFFFF, y & 0xFFFF, k, 0x1234], (ds + 0xCF3E, W(1, 2)), (ds + 0xCEDE, W(0x1235)), (ds + 0xA866, bytes([k & 1])),
             (ds + 0x9630, bytes([k % 3 > 0])), (ds + 0x9631, W(*(rnd.randrange(-20, 200) for _ in range(4)))))
    # --- a scene asked when the end is, the windows the first time
    b = bytearray(clean)
    _, seg, _ = th.scene_memory(b, ds)
    for k in range(4):
        case(f"scene run, over {k}", 0x4C023, [0x300, seg], (ds + 0x93DB, b"\1"), (ds + 0x93DA, bytes([k & 1])), (ds + 0x93D7, bytes([k >> 1])),
             (ds + 0x9407, W(0xFFF0)), (ds + 0xCE08, W(k)), (ds + 0xCEE0, W(0) if k == 3 else image[ds + 0xCEE0:ds + 0xCEE2]), on=bytes(b))
    for k in range(4):
        case(f"windows ready {k}", 0x4BD44, [], *[(ds + x, W(0)) for i, x in enumerate((0xCE08, 0xCEE0)) if k >> i & 1])
    # --- the windows
    at = 0xCE40 - 0x200
    for k, (box, colour, flags) in enumerate((((0, 0, 319, 199), 0, 0), ((10, 20, 41, 33), 7, 0x10), ((5, 0, 5, 0), -1, 0), ((0, 3, 99, 9), 0xFF, 0x20))):
        made = case(f"window made {k}", 0x15F10, [flags, colour & 0xFFFF, at], (ds + at, W(0, 0, *box, 0, 0)))
        case(f"window, new {k}", 0x4D09B, [at, colour & 0xFFFF, flags], on=made)
        made, _ = after(0x15F10, [flags, colour, at], made)
        case(f"window ended {k}", 0x161D5, [at], on=made)
        case(f"window freed {k}", 0x4D0BB, [at], on=made)
        case(f"window freed, the screen {k}", 0x4D0BB, [at], (ds + at, W(0)), on=made)
        case(f"window ended, no table {k}", 0x161D5, [at], (ds + at + 2, W(0)), on=made)
    case("window, no memory", 0x15F10, [0, 0, at], (ds + at, W(0, 0, 0, 0, 999, 999, 0, 0)))
    # --- bytes out of a buffer
    for k in range(24):
        n = rnd.randrange(0, 16)
        data = bytes(rnd.choice((1, 2, 3, 3)) for _ in range(16))
        case(f"bytes out {k}", 0x4B341, [rnd.choice((1, 2, 3, 0x103)), at, dseg, n], (ds + at, data))
    # --- sprites
    m = vm.Mem(lambda a: image[a], ds)
    count = sum(1 for _ in iter(lambda c=[0]: usable(m, c), None))
    for k in range(12):
        d, s = rnd.randrange(count), rnd.randrange(count)
        case(f"sprite {d} like {s}", 0x4C0CA, [d, s])
        case(f"sprite {d}, the script of {s}", 0x4C199, [d, s])
    # --- the texts' font, the LZW's buffer
    case("font freed", 0x4CF5A, [], (ds + 0xCED0, image[ds + vm.LEVEL:ds + vm.LEVEL + 2]))
    p = heap.alloc(Chain(lambda a: image[a], ds), 0x100, 0, 0)
    held, p = after(0x18351, [0x100, 0, 0], clean)
    for k, puts in enumerate(((), ((ds + 0xB3F8, W(0)), ), ((ds + 0x93D6, b"\x0D"), ), ((ds + 0x93D7, b"\1"), ))):
        case(f"LZW buffer {k}", 0x4AEE4, [], (ds + 0x93AD, W(p, p >> 16)), *puts, on=held)
    case("pictures there", 0x4B135, [0], (ds + 0x93A5, W(1, 2)))
    case("pictures, none", 0x4B161, [5, 0], (ds + 0x93A5, W(0, 0)))
    # --- a level freed
    level = word(vm.LEVEL)
    for v in range(max(0, level - 2), level + 2):
        case(f"level {v} freed (now {level})", 0x51A7C, [v])
    case("the first level again", 0x4BBBC, [], (ds + 0x9509, W(1)))
    return out


def usable(m, c):
    """The sprites of the current level's file, one after the other ; None : no more."""
    f = vm.files(m, vm.LISTS[0][0])
    n = min(m.w(f + 0x24) if 0 < m.w(f + 0x24) < 64 else 12, 12)
    c[0] += 1
    return None if c[0] > n else c[0]


def states(o, part=""):
    """made_up on the memory of the introduction, in the original (its own calls) and in the model."""
    mu, wrong, left = o.b.mu, 0, 0
    start = bytes(mu.mem_read(0, 0x100000))
    cases = [c for c in made_up(start, o.ds) if part in c[0]]
    for name, f, args, image in cases:
        mu.mem_write(0, image)
        a = o.lin(f)
        if not a or bytes(mu.mem_read(a, 5)) != t.EXE[f:f + 5]:
            a = None
        sp = (o.b.r("sp") - 0x210) & 0xFFFF
        m = Chain(lambda a: image[a], o.ds, sp)
        try:
            r = ALL[f](m, *args)
        except vm.NotModelled as e:
            print(f"   {name} ({f:x}) : not modelled : {e}")
            left += 1
            continue
        got = []
        try:
            o.call(f, args, after=lambda b: got.append((b.r("ax") | b.r("dx") << 16, bytes(b.mu.mem_read(0, 0x100000)))))
        except AssertionError as e:
            print(f"   {name} ({f:x}) : {e}")
            wrong += 1
            continue
        ret, after = got[0]
        mine = {**m.after, **m.writes}
        # what the model wrote, and every byte of DS that changed, but the stack's, the file reader's, the interrupts' and what the free blocks hold
        loose = heap.free_blocks(vm.Mem(lambda a: after[a], o.ds))
        reads = any(c[0] in (0x1361A, 0x4FF76, 0x4CC2C) for c in m.calls) or f in (0x4CC2C, 0x4CB1A)
        changed = {k for k in range(o.ds, o.ds + 0x10000) if after[k] != image[k] and not (reads and WORK(k - o.ds))}
        skip = lambda a: a < 0x600 or o.ds + sp - 0x1000 <= a < o.ds + sp + 0x220 or any(lo <= a < hi for lo, hi in loose) or a in SKIPPED(o)
        bad = [(hex(a - o.ds), mine.get(a, image[a]), after[a]) for a in sorted(set(mine) | changed) if mine.get(a, image[a]) != after[a] and not skip(a)]
        mask = getattr(ALL[f], "returns", None)
        if mask and (r ^ ret) & mask:
            bad.insert(0, ("return", hex(r), hex(ret)))
        wrong += bool(bad)
        if bad or os.environ.get("ALL"):
            print(f"   {name} ({f:x}) : {'the same' if not bad else f'{len(bad)} : {bad[:8]}'} ; calls {' '.join(f'{c[0]:x}' for c in m.calls)}")
    mu.mem_write(0, start)
    print(f"{len(cases)} calls on states made here, {wrong} wrong, {left} not modelled")
    return wrong + left


def SKIPPED(o, kept={}):
    import test_scenevm as tv
    if not kept:
        s = {o.ds + a + k for a, n in tv.ISR for k in range(n)} | {a + k for a, n in tv.ISR_LIN for k in range(n)}
        s |= {o.ds + heap.ERROR, o.ds + heap.ERROR + 1}
        kept[0] = s
    return kept[0]


def high(n=4000, seed=5):
    """The Falcon's expanded memory : blocks at random : each in the heap, none over another, its header kept ; all given back : one block."""
    rnd, mem, held, none = random.Random(seed), bytearray(0x100010), {}, 0
    m = vm.Mem(lambda a: mem[a], 0x20000)

    def flush():
        for a, v in m.writes.items():
            mem[a] = v
        m.writes.clear()

    heap.high_make(m)
    for i in range(n):
        if held and rnd.random() < (0.3 if i // 500 & 1 == 0 else 0.6):
            p = rnd.choice(list(held))
            heap.high_give(m, p & 0xFFFF, p >> 16)
            del held[p]
        else:
            size = rnd.choice((1, 15, 16, 17, rnd.randrange(1, 0x8000), rnd.randrange(1, 0x8000)))
            p = heap.high_take(m, size)
            if p:
                a = heap.linear(p & 0xFFFF, p >> 16)
                assert p >> 16 >= 0xC000 and heap.HIGH_AT + 16 <= a and a + size <= heap.HIGH_END
                for q, k in held.items():
                    c = heap.linear(q & 0xFFFF, q >> 16)
                    assert a + size <= c - 16 + 0 or c + k <= a - 16, "a block over another"
                held[p] = size
            else:
                none += 1
        flush()
    for p in held:
        heap.high_give(m, p & 0xFFFF, p >> 16)
    p = heap.high_take(m, heap.HIGH_END - heap.HIGH_AT - 16)
    assert p, "not all given back"
    print(f"the Falcon's expanded memory : {n} calls, {none} without room, whole again at the end")


def main():
    os.environ.setdefault("INTRO_AT", "5300")
    import test_scenevm as tv
    test_flight.SEGMENTS += ((0x161D0, 0x16280), )       # (0x161d5's table of jumps)
    high()
    return 1 if states(tv.start(-1), sys.argv[1] if len(sys.argv) > 1 else "") else 0


if __name__ == "__main__":
    sys.exit(main())
