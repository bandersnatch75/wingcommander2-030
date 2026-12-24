#!/usr/bin/env python3
# The far heap of WC2.EXE (sceneheap.py : 0x18351, 0x18426) against the original's code : random allocations (all the flags) and
# frees (a block's start or inside, twice), one after the other, till the memory or the table is full ; a guard set at times. Compared :
# the pointer, the heap's words, its whole table. Then the images (0x4ff76, 0x5024d, 0x501a5) on records made here, for what the scenes do not
# show : the speech's A and R files, an empty block, an image shared by two sprites. Usage : test_sceneheap.py [N [SEED]] (default 1500 1 ; N 0 :
# the images only).
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import scenevm as vm
import sceneheap as heap
import test_weapons as t


def lower_limit(image, ds, more):
    """The room for records (A92E) cut to `more` than now, the last block free and grown up to it, in image (a bytearray) : the table soon full."""
    m = vm.Mem(lambda a: image[a], ds)
    end = heap.dl(m, heap.BASE) + heap.dl(m, heap.SIZE)
    room = (end - heap.dl(m, heap.TABLE)) // 8 + more
    assert end - room * 8 - heap.ml(m, end - 8) > 0x100, "the last block too small"     # (used : made free)
    m.dsw(heap.RESERVED, room)
    heap.msl(m, end - 4, end - room * 8 - heap.ml(m, end - 8))
    for a, v in m.writes.items():
        image[a] = v


class Chain(vm.Mem):
    """A Mem whose calls to sceneheap's functions are run (the others : 0, 0), each kept in log : [f, args, its writes, ax, dx]."""

    def __init__(self, get, ds, sp=0xF000):
        super().__init__(get, ds)
        self.sp, self.log = sp, []

    def call(self, f, *args):
        self.calls.append([f, [x & 0xFFFF for x in args]])
        writes, r = {}, 0
        if f in heap.FUNCS:
            sub = Chain(self.b, self.ds, self.sp - 0x200)
            r = heap.FUNCS[f](sub, *args) or 0
            writes = {**sub.after, **sub.writes}
            for a, v in writes.items():
                self.writes.pop(a, None)
                self.after[a] = v
        self.log.append([f, [x & 0xFFFF for x in args], writes, r & 0xFFFF, r >> 16])
        return r & 0xFFFF, r >> 16


NAMES = ("music.a00", "brief.pal", "music.r01")


def scene_memory(image, ds):
    """A block of the heap with a record of 12 resources (NAMES), 128 sprites' pointers and 4 sprites, in image (a bytearray) ; -> (the record's
    offset, its segment, the sprites' offsets)."""
    def mem():
        return vm.Mem(lambda a: image[a], ds)

    def put(a, data):
        image[a:a + len(data)] = data

    m = mem()
    p = heap.alloc(m, 0x500, 0, 2)
    for a, v in m.writes.items():
        image[a] = v
    seg, base = p >> 16, (p >> 16) * 16
    put(base, bytes(0x500))
    files = [0, 0, 0, 0, 1, 1, 2, 0, 0, 0, 0, 0]
    blocks = [0, 19, 20, 5, 0, 1, 1, 2, 3, 4, 6, 7]
    level = m.dw(vm.LEVEL)
    put(base, struct.pack("<HHHHHHHHHHHH", level, 12, 0x20, seg, 0x30, seg, 0x40, seg, 0x80, seg, 0, 0))
    put(base + 0x20, bytes(files))
    put(base + 0x30, bytes(blocks))
    put(base + 0x40, b"".join(x.encode() + b"\0" for x in NAMES))
    sprites = [0x300 + 0x50 * k for k in range(4)]
    for k, s in enumerate(sprites):
        put(base + 0x100 + 4 * (k * 37 % 128), struct.pack("<HH", s, seg))      # (here and there in the table)
        put(base + s + 0x47, struct.pack("<H", level))
    put(ds + 0x93C6, struct.pack("<HH", 0x100, seg))
    put(ds + 0x9D2A, struct.pack("<HH", 0, seg))
    put(ds + 0x93D8, b"\x40\0")
    put(ds + 0xA52C, b"\2\0")
    return 0, seg, sprites


def image_cases(image, ds):
    """[(name, f, args, image)] : image (bytes) with a record of its own, then what the scenes do not show."""
    image = bytearray(image)
    off, seg, sprites = scene_memory(image, ds)
    base, out = seg * 16, []

    def case(name, f, args, *puts, on=None):
        b = bytearray(on or image)
        for a, data in puts:
            b[a:a + len(data)] = data
        out.append((name, f, args, bytes(b)))

    for name, mode, n in (("plain", 0, 0), ("speech A", 2, 0), ("speech R for an empty A", 2, 1), ("speech, name in R", 2, 6), ("palette", 1, 4)):
        case(name, 0x4FF76, [mode, n, off, seg])
    case("speech, no card : R", 0x4FF76, [2, 3, off, seg], (ds + 0xA52C, b"\1\0"))
    case("the last address (flags 20h)", 0x4FF76, [0, 3, off, seg], (ds + 0x93D8, b"\x20\0"))
    case("flags 4 : not read", 0x4FF76, [0, 3, off, seg], (ds + 0x93D8, b"\4\0"))
    case("empty", 0x4FF76, [0, 2, off, seg])
    case("empty in A and R", 0x4FF76, [2, 2, off, seg])
    m = Chain(lambda a: image[a], ds)                   # (two images there ; the first the sprites 0, 1 and 3's, the second sprite 2's)
    one, two = (heap.image_load(m, 0, n, off, seg) for n in (0, 3))
    there = bytearray(image)
    for a, v in {**m.after, **m.writes}.items():
        there[a] = v
    for s, p in zip(sprites, (one, one, two, one)):
        there[base + s + 6:base + s + 10] = struct.pack("<HH", p & 0xFFFF, p >> 16)
    there = bytes(there)
    case("already there", 0x4FF76, [0, 3, off, seg], on=there)
    case("freed, three sprites had it", 0x5024D, [0, off, seg], on=there)
    case("freed, one had it", 0x5024D, [3, off, seg], on=there)
    case("not there", 0x5024D, [5, off, seg], on=there)
    case("a sprite's, shared", 0x501A5, [sprites[0], seg], on=there)
    case("a sprite's, its own", 0x501A5, [sprites[2], seg], on=there)
    case("a sprite's, its own, another level now", 0x501A5, [sprites[2], seg], (ds + vm.LEVEL, b"\x77\0"), on=there)
    return out


def images(o):
    """image_cases on the flight's memory, in the original (its own calls) and in the model (Chain)."""
    mu, wrong = o.b.mu, 0
    start = bytes(mu.mem_read(0, 0x100000))
    cases, lin = image_cases(start, o.ds), o.lin
    for name, f, args, image in cases:
        mu.mem_write(0, start)
        for a in range(0, 0x100000, 0x100):
            if image[a:a + 0x100] != start[a:a + 0x100]:
                mu.mem_write(a, image[a:a + 0x100])
        m = Chain(lambda a: image[a], o.ds)
        r = heap.FUNCS[f](m, *args)
        got = []
        o.lin = lambda x, f=f: None if x == f else lin(x)      # (by its overlay's entry : its code in memory may be half under another's)
        res = o.call(f, args, after=lambda b: got.append((b.r("dx") << 16 | b.r("ax"), bytes(b.mu.mem_read(0, 0x100000)))))
        if not got:
            print(f"   {name} ({f:x}) : the original did not return : {str(res[-1] if isinstance(res, tuple) else res)[:100]}")
            wrong += 1
            continue
        ax, after = got[0]
        seg = args[-1]
        mine = {a for a in {**m.after, **m.writes} if not m.ds + 0xE000 <= a < m.ds + 0x10000} | set(range(seg * 16, seg * 16 + 0x500))
        loose = heap.free_blocks(vm.Mem(lambda a: after[a], o.ds))
        if any(c[0] == 0x577F0 for c in m.calls):       # (the block's size asked : 0x577f0 sets the error again)
            mine -= {o.ds + heap.ERROR, o.ds + heap.ERROR + 1}
        bad = [(hex(a), m.b(a), after[a]) for a in sorted(mine) if m.b(a) != after[a] and not any(lo <= a < hi for lo, hi in loose)]
        if f == 0x4FF76 and r != ax:
            bad.insert(0, ("pointer", hex(r), hex(ax)))
        wrong += bool(bad)
        print(f"   {name} ({f:x}) : {'the same' if not bad else bad[:8]} ; calls {' '.join(f'{c[0]:x}' for c in m.calls)}")
    o.lin = lin
    print(f"{len(cases)} calls of the images' functions, {wrong} wrong")
    mu.mem_write(0, start)
    return wrong


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 1500), (2, 1))]
    rnd, o = random.Random(seed), t.start()
    mu, wrong, held, seen = o.b.mu, 0, [], {}
    words = [a for b in (heap.BASE, heap.SIZE, heap.TABLE) for a in range(b, b + 4)] + [heap.RESERVED, heap.RESERVED + 1]
    start = bytes(mu.mem_read(0, 0x100000))
    wrong, lent = images(o), 0
    for i in range(n):
        phase = i * 4 // n                              # (small blocks : the table grows ; big ones ; a guard ; any)
        if i % max(1, n // 4) == 0:
            mu.mem_write(0, start)
            held = []
            if phase == 0:                              # (no room for records but what the last free block gives)
                low = bytearray(start)
                lower_limit(low, o.ds, 2)
                mu.mem_write(0, bytes(low))
            if phase == 2:
                mu.mem_write(o.ds + heap.GUARD, bytes([3, 0, 0, 0x70]))
        live = bytes(mu.mem_read(0, 0x100000))
        m = vm.Mem(lambda a: live[a], o.ds)
        if held and rnd.random() < (0.15 if phase == 0 else 0.4):
            p = rnd.choice(held)
            if rnd.random() < 0.95:
                held.remove(p)
            f, args = 0x18426, [(p & 0xFFFF) + rnd.choice((0, 0, 0, 2)), p >> 16]
        else:
            size = rnd.randrange(0 if i % 50 == 0 else 1, (40, 0x9000, 0x3000, 0x20000)[phase])
            f, args = 0x18351, [size & 0xFFFF, size >> 16, rnd.choice((0, 0, 0x40, 1, 2, 0x10, 0x20, 0x21, 0x22, 0x32, 4, 8, 12, 34))]
            if phase == 0 and i < n // 6:               # (the last block left free, to give room for its records)
                args[2] &= ~0x20
        got = []
        lo, hi = heap.dl(m, heap.TABLE) - 0x40, heap.dl(m, heap.BASE) + heap.dl(m, heap.SIZE)
        res = o.call(f, args, after=lambda b: got.append((b.r("dx") << 16 | b.r("ax"), bytes(b.mu.mem_read(0, 0x100000)))))
        r = heap.FUNCS[f](m, *args)
        if not got:
            print("case", i, hex(f), args, ": no return", str(res)[:80])
            return 1
        ax, after = got[0]
        lent += after[o.ds + heap.RESERVED] != live[o.ds + heap.RESERVED]
        table = heap.dl(vm.Mem(lambda a: after[a], o.ds), heap.TABLE)
        bad = [(hex(x), m.b(x), after[x]) for x in [o.ds + a for a in words] + list(range(min(table, hi), hi)) if m.b(x) != after[x]]
        if f == 0x18351 and r != ax:
            bad.insert(0, ("pointer", hex(r), hex(ax)))
        key = f"{f:x} {args[2] if f == 0x18351 else ''}{' none' if f == 0x18351 and not ax else ''}"
        seen[key] = seen.get(key, 0) + 1
        if bad:
            wrong += 1
            if wrong <= 5:
                print("case", i, hex(f), args, bad[:8])
        if f == 0x18351 and ax:
            held.append(ax)
        mu.mem_write(o.ds + heap.BASE, after[o.ds + heap.BASE:o.ds + heap.BASE + 12])
        mu.mem_write(o.ds + heap.RESERVED, after[o.ds + heap.RESERVED:o.ds + heap.RESERVED + 2])
        mu.mem_write(min(lo, table), after[min(lo, table):hi])
    print(f"\n{n} calls, {wrong} wrong, {lent} with a record more from the last free block ;", ", ".join(f"{k} : {v}" for k, v in sorted(seen.items())))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
