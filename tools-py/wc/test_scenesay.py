#!/usr/bin/env python3
# The scenes' speech and effects (scenesay.py) against the original's code called by itself, for what the scenes do not show : the near
# heap (random allocations and frees, every join), the size of every kind of block (0x577f0), the list of the effects (an effect three
# times, one in the middle, all), the speech's slots (a line that is not there, an empty one, all emptied), on states made here.
# Usage : test_scenesay.py [N [SEED]] (default 600 1 : the calls of the near heap).
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import container
import scenesay as say
import sceneheap as heap
import scenevm as vm
import test_weapons as t
import test_scenevm as tv
import test_sceneheap as th

NAMES = ("speech.s00", "speech.s02", "speech.s10", "nothere.s00")


def exact(alloc, free):
    """A free block of the size needed, then 2 to 10 bytes more (taken whole, cut from 8 on), between two used."""
    for k in (40, 38, 36, 34, 32, 30):
        p, after = alloc(1, 40), alloc(1, 8)
        free(p)
        q = alloc(1, k)
        free(q)
        free(after)


class Chain(th.Chain):
    """test_sceneheap.Chain with scenesay's functions too ; the sound's and the reading's : 0, 0."""

    def call(self, f, *args):
        fn = {**heap.FUNCS, **say.NEAR, 0x577F0: say.block_size}.get(f)
        self.calls.append([f, [x & 0xFFFF for x in args]])
        writes, r = {}, 0
        if fn:
            sub = Chain(self.b, self.ds, self.sp - 0x40)
            r = fn(sub, *args) or 0
            writes = {**sub.after, **sub.writes}
            for a, v in writes.items():
                self.writes.pop(a, None)
                self.after[a] = v
        self.log.append([f, [x & 0xFFFF for x in args], writes, r & 0xFFFF, r >> 16])
        return r & 0xFFFF, r >> 16


def near_heap(o, n, seed):
    rnd, mu, held, wrong, seen = random.Random(seed), o.b.mu, [], 0, {}
    start = bytes(mu.mem_read(0, 0x100000))

    def one(i, f, args):
        nonlocal wrong
        live = bytes(mu.mem_read(0, 0x100000))
        m = vm.Mem(lambda a: live[a], o.ds)
        m.sp = (o.b.r("sp") - 0x210) & 0xFFFF
        got = []
        o.call(f, args, after=lambda b: got.append((b.r("ax"), bytes(b.mu.mem_read(0, 0x100000)))))
        ax, after = got[0]
        r = say.NEAR[f](m, *args)
        here = set(m.writes) | {o.ds + a for a in range(0xAD60, 0xAD66)} | {o.ds + 0x9C, o.ds + 0x9D}
        top = int.from_bytes(after[o.ds + 0x9C:o.ds + 0x9E], "little")
        here |= {o.ds + a for a in range(0xDF60, top)}
        bad = [(hex(a - o.ds), m.b(a), after[a]) for a in sorted(here) if m.b(a) != after[a]]
        if f == 0x1CD9 and r != ax:
            bad.insert(0, ("pointer", hex(r), hex(ax)))
        key = f"{f:x}{'' if f == 0x508D or ax else ' none'}"
        seen[key] = seen.get(key, 0) + 1
        if bad:
            wrong += 1
            if wrong < 6:
                print("near heap", i, hex(f), args, bad[:8])
        mu.mem_write(o.ds, after[o.ds:o.ds + min(0x10000, m.sp - 0x100)])
        return ax

    for i in range(n):
        if held and (rnd.random() < 0.5 or len(held) > 30):
            one(i, 0x508D, [held.pop(rnd.choice((-1, rnd.randrange(len(held)))))])
        else:
            p = one(i, 0x1CD9, [rnd.choice((1, 2, 19)), rnd.choice((0, 1, 6, 8, 13, 40, 0x100, 0x2000))])
            held += [p] if p else []
    mu.mem_write(o.ds + 0xAD60, bytes(6))                # (the heap made again from nothing)
    exact(lambda a, b: one("exact", 0x1CD9, [a, b]), lambda p: one("exact", 0x508D, [p]))
    mu.mem_write(0, start)
    print(f"near heap : {sum(seen.values())} calls, {wrong} wrong ; {seen}")
    return wrong


def made_up(image, ds):
    """[(name, f, args, image)] : a list of effects, a SPCH record of 8 lines, slots full."""
    image = bytearray(image)
    image[ds + heap.EMS] = 0                            # (no expanded memory, as on the Falcon : a line read when it is said)

    def put(a, data):
        image[a:a + len(data)] = data

    _, seg, _ = th.scene_memory(image, ds)              # (a block of the far heap, its record's place used again)
    base = seg * 16
    level = int.from_bytes(image[ds + vm.LEVEL:ds + vm.LEVEL + 2], "little")
    put(base, struct.pack("<HHHHHHHHHHHH", level, 8, 0x20, seg, 0x30, seg, 0x40, seg, 0x80, seg, 0, 0))
    put(base + 0x20, bytes([0, 0, 1, 1, 2, 3, 0, 2]))
    put(base + 0x30, bytes([0, 17, 0, 9, 1, 0, 200, 11]))
    put(base + 0x40, b"".join(x.encode() + b"\0" for x in NAMES))
    put(ds + 0x9D26, struct.pack("<HH", 0, seg))
    put(ds + 0xC9A8, b"\1\0")
    put(ds + 0x93D7, b"\0")
    put(ds + 0x93DA, b"\0\0")
    put(ds + 0xA52C, b"\2\0")
    put(ds + 0x738, b"\0\0")
    out = []

    def case(name, f, args, *puts, on=None):
        b = bytearray(on or image)
        for a, data in puts:
            b[a:a + len(data)] = data
        out.append((name, f, args, bytes(b)))

    for n in range(8):
        case(f"line {n}", 0x4B6CE, [n, n])
    for a, name in ((0xC9A8, "speech off"), ):
        case(name, 0x4B6CE, [0, 0], (ds + a, b"\0\0"))
    case("skipping all", 0x4B6CE, [0, 0], (ds + 0x93D7, b"\1"))
    case("the end asked", 0x4B6CE, [0, 0], (ds + 0x93DB, b"\1"))
    m = Chain(lambda a: image[a], ds)
    for k, n in enumerate((0, 1, 4)):
        p = heap.alloc(m, 0x100 * (k + 1), 0, 0)        # (lines read ahead : blocks of the far heap)
        for a, v in ((say.COPY_AT + 4 * n, p), (say.COPY_AT + 4 * n + 2, p >> 16), (say.NAME + 4 * n, 0x40), (say.NAME + 4 * n + 2, seg),
                     (say.BLOCK + 2 * n, n), (say.SIZE + 2 * n, 0x1234)):
            m.dsw(a, v)
    for n in (7, 43, 8, 43, 11, 43, 7):                 # (43 three times ; the list's head : the last)
        p = say.calloc(m, 1, 8)
        for a, v in ((p, m.dw(say.EFFECTS)), (p + 2, n), (p + 4, 0xA54C + 14 * n), (p + 6, ds >> 4), (say.EFFECTS, p)):
            m.dsw(a, v)
    full = bytearray(image)
    for a, v in {**m.after, **m.writes}.items():
        full[a] = v
    full = bytes(full)
    case("the slots emptied", 0x4BDC8, [], on=full)
    case("no slot used", 0x4BDC8, [])
    case("a line in a used slot", 0x4B6CE, [1, 4], on=full)
    for n in (7, 43, 8, 99, 0xFFFF):
        case(f"effect {n} stopped", 0x4B626, [n], on=full)
    case("all stopped, none", 0x4B626, [0xFFFF])
    for n in (43, 7, 12):
        case(f"effect {n} kept", 0x4B587, [n, 0xA600, ds >> 4], on=full)
    case("effect kept, the first", 0x4B587, [5, 0xA600, ds >> 4])
    case("effect, skipping", 0x4B587, [5, 0xA600, ds >> 4], (ds + 0x93DA, b"\1"), on=full)
    for f, a in ((0x4B587, [5, 0xA600, ds >> 4]), (0x4B626, [43])):
        case("no card", f, a, (ds + 0xA52C, b"\0\0"), on=full)
    return out


def states(o):
    """made_up on the memory of the introduction (o : there), in the original (its own calls) and in the model."""
    mu, wrong = o.b.mu, 0
    start = bytes(mu.mem_read(0, 0x100000))
    lin, cases = o.lin, made_up(start, o.ds)
    for name, f, args, image in cases:
        mu.mem_write(0, image)
        m = Chain(lambda a: image[a], o.ds, (o.b.r("sp") - 0x210) & 0xFFFF)
        say.FUNCS[f](m, *args)
        got = []
        a = lin(f)                                      # (no entry of their own : where the scene has their overlay)
        assert a and bytes(mu.mem_read(a, 8)) == t.EXE[f:f + 8], f"{f:x} : its overlay is not in memory"
        try:
            o.call(f, args, after=lambda b: got.append(bytes(b.mu.mem_read(0, 0x100000))))
        except AssertionError as e:
            print(f"   {name} ({f:x}) : {e}")
            wrong += 1
            continue
        after = got[0]
        mine = set(m.after) | set(m.writes) | {o.ds + a for a in (*range(0xCE1E, 0xCE3E), *range(0xCF3E, 0xCF5E), *range(0xCF76, 0xCF98), 0x93BB, 0x93BC,
                                                                 *range(0xAD60, 0xAD66))}
        mine -= {o.ds + heap.ERROR, o.ds + heap.ERROR + 1}                   # (the reading's own calls after it)
        loose = heap.free_blocks(vm.Mem(lambda a: after[a], o.ds))
        bad = [(hex(a - o.ds), m.b(a), after[a]) for a in sorted(mine) if m.b(a) != after[a] and not any(lo <= a < hi for lo, hi in loose)]
        wrong += bool(bad)
        print(f"   {name} ({f:x}) : {'the same' if not bad else bad[:8]} ; calls {' '.join(f'{c[0]:x}' for c in m.calls)}")
    mu.mem_write(0, start)
    print(f"{len(cases)} calls on states made here, {wrong} wrong")
    return wrong


def sizes(o):
    """0x577f0 on the blocks of the files with speech, and one of each other kind."""
    mu, wrong, n = o.b.mu, 0, 0
    start = bytes(mu.mem_read(0, 0x100000))
    asked = [(x, k) for x in ("speech.s00", "speech.s02", "speech.s10", "speech.s22") for k in range(19)] + [("music.a01", 0), ("music.a00", 19), ("brief.pal", 0),
                                                                                                         ("nothere.s00", 0)]
    at = (o.b.r("sp") - 0x1000) & 0xFFFF
    for name, k in asked:
        mu.mem_write(o.ds + at, b"..\\gamedat\\" + name.encode() + b"\0")
        live = bytes(mu.mem_read(0, 0x100000))
        m = vm.Mem(lambda a: live[a], o.ds)
        got = []
        o.call(0x577F0, [k, at, o.ds >> 4], after=lambda b: got.append((b.r("dx") << 16 | b.r("ax"), b.mu.mem_read(o.ds + heap.ERROR, 1)[0])))
        r = say.block_size(m, k, at, o.ds >> 4)
        n += 1
        if (r, m.db(heap.ERROR)) != got[0]:
            wrong += 1
            print("size", name, k, hex(r), m.db(heap.ERROR), "the original", hex(got[0][0]), got[0][1])
    mu.mem_write(0, start)
    print(f"sizes : {n} blocks, {wrong} wrong")
    return wrong


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 600), (2, 1))]
    o = t.start()
    print()
    wrong = sizes(o) + near_heap(o, n, seed)
    return 1 if states(tv.start(-1)) + wrong else 0


if __name__ == "__main__":
    sys.exit(main())
