#!/usr/bin/env python3
# Test of the scenes on the 68030 (src/scene*.i) against the original : the cases are calls of the ported functions taken
# from WC2.EXE as it plays a script (test_sceneeng.Run : the memory before the call, the calls it makes that are not
# ported : their arguments, their writes and results) ; SCENET.PRG (src/scene_t.s) runs each in Hatari on the same PC
# memory (a 1 MB image : the original's own segments) ; its writes are compared byte for byte with the original's.
#   test_scene68.py case N[,N...] [LIMIT] : script N played (each), its cases -> emu/hd/SCENET.IN (data of the player's copy : never
#     distributed)
#     VM=1 : the VM's ops instead (PER of each op code)
#   test_scene68.py compare : emu/hd/SCENET.OUT against the cases. Run by scripts/scene68_test.sh.
# SCENET.IN (big-endian) : DS (word), then per case : op (word ; 0 : end), its arguments (8 words), the image's changes from
#   the previous case (count (long), then address (long), length (long), bytes (even length)), the calls : count (word),
#   each : target (long, file offset), 10 words of arguments, ax, dx, its writes (count (long), address (long), length
#   (long), bytes) ; then the clock as the op read it : count (word), each : address (DS), word ; the clock after (long).
# SCENET.OUT : per case : status (word : 0, else the index + 1 of the first call that was not the original's), calls made
#   (word ; FFFF : an error), the target of the wrong call (long), the return (word), the memory's changes (count, address, length, bytes, as above).
import collections
import os
import pickle
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CASES, OUTPUT, KEPT = ROOT / "emu/hd/SCENET.IN", ROOT / "emu/hd/SCENET.OUT", ROOT / "build/data/scenet.pkl"
SIZE = 0x100000
CALLS_BUF = 0x180000                                    # (scene_t.s : calls_buf)
OP_VM = 2                                               # (scene_t.s : vm_step(bp) ; its args : bp, the op)
OPS = {0x5110F: 1, OP_VM: OP_VM, 0x4D320: 3, 0x4C24F: 4, 0x4C470: 5, 0x4C9EE: 6, 0x4C8E1: 7, 0x4C704: 8, 0x4B3EA: 9,
       0x4C517: 10, "draw": 11, "fill": 12, "copy": 13,
       "text": 14, 0x158B0: 15, 0x4C4ED: 16, 0x4C57B: 17, 0x4C5B1: 18, 0x4B3AB: 19, 0x4AF91: 20, 0x4B4AA: 21, 0x4CAD4: 22, 0x1206C: 23, 0x12330: 24, 0x120CD: 25, 0x1168B: 26, 0x4B28A: 27, 0x119F0: 28, 0x18351: 29, 0x18426: 30,
       0x50550: 31, 0x5081E: 32, 0x1361A: 33, 0x4FF76: 34, 0x5024D: 35, 0x501A5: 36, 0x4CED1: 37,
       0x1CD9: 38, 0x508D: 39, 0x4B587: 40, 0x4B626: 41, 0x4B6CE: 42, 0x4BDC8: 43, 0x577F0: 44,
       **{f: 45 + k for k, f in enumerate((0x4B7FC, 0x4B9BE, 0x4BB30, 0x4CB1A, 0x4CC2C, 0x4CB80, 0x4AFB7, 0x4BD44, 0x4C023, 0x4D09B, 0x4D0BB, 0x51617, 0x51706,
                                              0x519C0, 0x51A2C, 0x51A7C, 0x4BBBC, 0x4B161, 0x4B135, 0x4B341, 0x4C0CA, 0x4C199, 0x4CF5A, 0x4AEE4, 0x4ACF2, 0x4ADB6,
                                              0x15F10, 0x161D5, 0x47750, 0x47846, 0x478CD))}}  # the functions of the 68030 and their numbers in scene_t.s
WHOLE = {0x5110F}                                       # (their own functions chained : test_sceneeng WHOLE)


def runs(a, b):
    """The changes from a to b : [(address, bytes)]."""
    d = np.flatnonzero(a != b)
    out = []
    if len(d) == 0:
        return out
    cut = np.flatnonzero(np.diff(d) > 8) + 1            # (close changes in one run)
    for part in np.split(d, cut):
        lo, hi = int(part[0]), int(part[-1]) + 1
        out.append((lo, bytes(b[lo:hi])))
    return out


def adjacent(writes):
    """{address: byte} -> [(address, bytes)] : the bytes that follow each other in one run."""
    rs = []
    for x, v in sorted(writes.items()):
        if rs and rs[-1][0] + len(rs[-1][1]) == x:
            rs[-1][1].append(v)
        else:
            rs.append((x, bytearray([v])))
    return [(x, bytes(d)) for x, d in rs]


def put_runs(rs):
    out = [struct.pack(">I", len(rs))]
    for at, data in rs:
        out.append(struct.pack(">II", at, len(data)) + data + b"\0" * (len(data) & 1))
    return b"".join(out)


def record(n, limit):
    """Script n played : the cases [(f, args, image, calls, after, ignored)] (image : a numpy array)."""
    os.environ["WHOLE"] = "1"
    import test_sceneeng as T
    import test_weapons as t
    import test_scenevm as tv
    o = tv.start(n)
    cases, seen, incomplete = [], collections.Counter(), collections.Counter()
    per = int(os.environ.get("PER", 20))
    only = bool(os.environ.get("INPUT") or os.environ.get("HEAP") or os.environ.get("SAY") or os.environ.get("RARE"))

    class Rec(T.Run):
        def block(self, mu, a, size, _):
            n0 = len(self.stack)
            top = self.stack[-1] if self.stack else None
            super().block(mu, a, size, _)
            if self.stack and len(self.stack) > n0 and self.stack[-1] is not top and self.stack[-1].f in (RARE if os.environ.get("RARE") else SAY if os.environ.get("SAY") else HEAP if os.environ.get("HEAP") else ONE_INPUT if only else OPS) \
                    and (only or seen[self.stack[-1].f] < per):
                self.stack[-1].image = np.frombuffer(bytes(mu.mem_read(0, SIZE)), np.uint8).copy()

        def write(self, mu, access, a, size, value, _):
            super().write(mu, access, a, size, value, _)
            if self.stack and not self.stack[-1].mask:
                pc = self.pc()
                own = self.in_resident(pc)
                if self.file_of(pc) is None and not own and not any(h <= pc < h + 0x100 for h in self.helper_at) and \
                        not self.rnd3 <= pc < self.rnd3 + 0x40:
                    for u in self.stack:                # (an interrupt's : not the unit's)
                        u.__dict__.setdefault("irq", set()).update((a + k) & 0xFFFFF for k in range(size))

        def close(self, u):
            g, lost = sum(self.gaps.values()), sum(self.lost.values())
            super().close(u)
            if sum(self.gaps.values()) != g or sum(self.lost.values()) != lost:
                return                                  # (the model : not this one)
            kind = (u.f, self.b.r("ax") != 0) if only else u.f      # (the input : PER with and PER without an answer)
            if u.f in OPS and len(cases) < limit and not u.blind and hasattr(u, "image") and seen[kind] < per:
                seen[kind] += 1
                keys = set(u.unmasked)
                for c in u.calls:
                    keys |= set(c[2])
                keys |= set(u.model.writes)                 # (what DOS read into the memory : not seen as writes)
                after = {x: self.live(x) for x in keys}
                ignored = u.loose | {x for x in keys if self.ignored(x, u)} | (keys & getattr(u, "irq", set()))
                ignored -= LOCALS.get(u.f, lambda sp: set())(u.sp)
                args = (u.args[:8] + [0] * 8)[:8] + [u.sp & 0xFFFF, u.sp >> 16]     # (8, 9 : the sp at its entry)
                rmask = getattr(self.funcs[u.f], "returns", None)
                now = int.from_bytes(self.mu.mem_read(self.ds + 0xD130, 4), "little")
                incomplete[u.f] += not alone(self.funcs[u.f], u, after, ignored, self.ds)
                cases.append((u.f, args, u.image, [list(c) for c in u.calls], after, ignored, u.sp,
                              self.b.r("ax") & rmask if rmask else None, list(u.clock), now,
                              self.b.r("dx") if rmask and rmask >> 16 and u.f in HEAP | SAY | RARE else None))

    run = Rec(o, RARE if os.environ.get("RARE") else SAY if os.environ.get("SAY") else None)
    tv.play(o, run, n, int(os.environ.get("TICKS", 2400)))
    print(f"script {n} : {len(cases)} cases ({', '.join(f"{f[0]:x}{'+' if f[1] else '-'} {k}" if only else f'{f:x} {k}' for f, k in seen.items())}) ; the model : "
          f"{sum(run.gaps.values())} gap(s)")
    for x in run.shown[:int(os.environ.get("SHOW", 6))]:
        print("   ", x)
    if +incomplete:
        print("   INCOMPLETE : the model alone on the case's own memory and calls does not give the original's writes :",
              ", ".join(f"{f:x} {k}" for f, k in (+incomplete).items()))
    return o.ds >> 4, cases


def alone(fn, u, after, ignored, ds):
    """The case has all that its function needs : the model on its image and its calls' records (as the 68030 ; test_sceneeng reads the live
    memory for what no hook saw) gives the writes after it."""
    import scenevm as vm
    m = vm.Mem(lambda a: int(u.image[a]), ds)
    m.bench_calls, m.strict, m.clock_reads = [list(c) for c in u.calls], True, list(u.clock)
    m.sp = (u.sp - ds) & 0xFFFF
    try:
        fn(m, *u.args[:fn.__code__.co_argcount - 1])
    except RuntimeError:
        return False
    return all(m.b(a) == v for a, v in after.items() if a not in ignored)


HEAP = {0x18351, 0x18426, 0x50550, 0x5081E, 0x1361A, 0x4FF76, 0x5024D, 0x501A5, 0x4CED1}     # (HEAP=1)
SAY = {0x1CD9, 0x508D, 0x4B587, 0x4B626, 0x4B6CE, 0x4BDC8, 0x577F0}                           # (SAY=1)
RARE = {f for f, k in OPS.items() if k >= 45}                                                  # (RARE=1)
GDTEST = ROOT / "emu/hd/GDTEST"                         # (the player's files that the cases read)
INPUT = {0x1206C, 0x12330, 0x120CD, 0x1168B, 0x4B28A}     # (INPUT=1 : all ; INPUT=hex : one of them)
ONE_INPUT = INPUT & {int(os.environ.get("INPUT") or "0", 16)} or INPUT


def file_name(sp):
    """0x4ff76's local with the file's name (its call of 0x1361a : compared by its address only)."""
    return set(range(sp - 0x92, sp - 0x92 + 13))


def made_up_heap(ds, cases, n=45):
    """The heap (0x18351, 0x18426 : all the flags, the memory full, the guard ; the model : test_sceneheap.py) and the blocks of the
    player's files (0x1361a : each kind, its errors, a destination given) on the cases' memory ; expected : the model's."""
    import random
    import container
    import scenevm as vm
    import sceneheap as heap
    import test_sceneheap as th
    rnd, out, d = random.Random(2), [], ds * 16

    def case(f, args, image, *puts):
        for a, data in puts:
            image[a:a + len(data)] = np.frombuffer(data, np.uint8)
        m = vm.Mem(lambda a: int(image[a]), d)
        r = heap.FUNCS[f](m, *args)
        out.append((f, args, image, [], dict(m.writes), set(), 0, *([r & 0xFFFF, [], 0, r >> 16] if r is not None else [None, [], 0, None])))
        after = image.copy()
        for a, v in m.writes.items():
            after[a] = v
        return r, after

    image, held = cases[0][2].copy(), []
    for i in range(3 * n):
        if i % n == 0:                                  # (three states : as it is, a guard, little memory)
            image, held = cases[i // n * (len(cases) - 1) // 2][2].copy(), []
        if i == n:
            r, _ = case(0x18351, [0x100, 0, 0], image.copy())
            out.pop()
            image[d + heap.GUARD:d + heap.GUARD + 4] = np.frombuffer(struct.pack("<HH", 5, (r >> 16) + 0x40), np.uint8)
        if held and rnd.random() < 0.4:
            p = held.pop(rnd.randrange(len(held)))
            _, image = case(0x18426, [(p & 0xFFFF) + rnd.choice((0, 0, 3)), p >> 16], image)
        else:
            size = rnd.choice((rnd.randrange(1, 64), rnd.randrange(1, 0x2000), rnd.randrange(1, 0x18000 if i >= 2 * n else 0x4000)))
            p, image = case(0x18351, [size & 0xFFFF, size >> 16, rnd.choice((0, 0x40, 1, 2, 0x10, 0x20, 0x21, 0x22, 0x32, 4, 12))], image)
            held += [p] if p else []
    image = cases[0][2].copy()                          # (the table full : a record more from the last free block)
    low = bytearray(image.tobytes())
    th.lower_limit(low, d, 0)
    image = np.frombuffer(bytes(low), np.uint8).copy()
    for i in range(8):
        _, image = case(0x18351, [0x30 + i, 0, i & 3 and 0x20 * (i & 1)], image)
    for i in range(6):                                  # (0x5081e in a memory that is not 0)
        image = cases[i][2].copy()
        for lo, hi in heap.free_blocks(vm.Mem(lambda a: int(image[a]), d)):
            image[lo:hi] = 0xA5
        case(0x5081E, [0x1234, (0x40, 0x20)[i & 1], (1, 7, 0x4B)[i % 3], 3 + 20 * i, 0], image)
    for _, f, args, b in th.image_cases(cases[0][2].tobytes(), d):      # (the images : test_sceneheap.py, the original's answers the same)
        m = th.Chain(lambda a: b[a], d)
        r = heap.FUNCS[f](m, *args)
        after = {a: m.b(a) for a in {**m.after, **m.writes}}
        locals_ = {a for a in after if d + 0xF000 - 0x1000 <= a < d + 0xF004} - file_name(d + 0xF000)
        out.append((f, args + [0] * (8 - len(args)) + [(d + 0xF000) & 0xFFFF, (d + 0xF000) >> 16], np.frombuffer(b, np.uint8).copy(), m.log, after,
                    locals_, 0, *([r & 0xFFFF, [], 0, r >> 16] if r is not None else [None, [], 0, None])))
    blocks = []
    for p in sorted(container.GAMEDAT.iterdir()):
        b = p.read_bytes()
        e = container.read(b) if len(b) > 8 else None
        if e:
            blocks += [(p.name, k, f, (e[k + 1][0] if k + 1 < len(e) else len(b)) - o) for k, (o, f) in enumerate(e)]
    lzw = [b for b in blocks if b[2] == 0x20]
    raw = [b for b in blocks if b[2] != 0x20 and b[3] > 0]
    lot = rnd.sample(lzw, 14) + [max(lzw, key=lambda b: b[3])] + rnd.sample(raw, 14) + [max(raw, key=lambda b: b[3])]
    lot += [next(b for b in blocks if b[3] == 0), (raw[0][0], 2000, 0, 0), ("NOTHERE.V00", 0, 0, 0)]
    for i, (name, k, _, size) in enumerate(lot):
        c = cases[i * 7 % len(cases)]
        at = (c[6] - d - 0x900) & 0xFFFF
        m = vm.Mem(lambda a: int(c[2][a]), d)
        dest = heap.alloc(m, 0xFFFF, 1, 0) if i % 5 == 4 else 0
        case(0x1361A, [0, 0, rnd.choice((0, 0x40, 0x22)), dest & 0xFFFF, dest >> 16, k, at, ds], c[2].copy(),
             (d + at, b"..\\gamedat\\" + name.lower().encode() + b"\0"))
    return out


def made_up_say(ds, cases):
    """The near heap (random calls in a row), the sizes of blocks, test_scenesay's states ; expected : the models', the original's there."""
    import random
    import scenevm as vm
    import scenesay as say
    import test_scenesay as ts
    rnd, out, d = random.Random(3), [], ds * 16
    sp = (cases[0][6] - d) & 0xFFFF

    def case(f, args, image, fn):
        b = image.tobytes()
        m = ts.Chain(lambda a: b[a], d, sp)
        r = fn(m, *args)
        after = {a: m.b(a) for a in {**m.after, **m.writes}}
        rmask = getattr(fn, "returns", None)
        out.append((f, (args + [0] * 8)[:8] + [(d + sp) & 0xFFFF, (d + sp) >> 16], image, m.log, after, set(), d + sp,
                    r & rmask & 0xFFFF if rmask else None, [], 0, r >> 16 if rmask and rmask >> 16 else None))
        image = image.copy()
        for a, v in after.items():
            image[a] = v
        return r, image

    image, held = cases[0][2].copy(), []
    def step(f, args, fn):
        nonlocal image
        r, image = case(f, args, image, fn)
        return r

    for i in range(140):
        if i == 70:                                     # (the heap made again from nothing, at an odd address)
            held = []
            for a in (say.FIRST, say.LAST, say.FREE):
                image[d + a:d + a + 2] = 0
            image[d + say.BREAK] |= 1
            ts.exact(lambda a, b: step(0x1CD9, [a, b], say.calloc), lambda p: step(0x508D, [p], say.near_free))
        if held and (rnd.random() < 0.5 or len(held) > 20):
            _, image = case(0x508D, [held.pop(rnd.choice((-1, rnd.randrange(len(held)))))], image, say.near_free)
        else:
            p, image = case(0x1CD9, [rnd.choice((1, 2, 19)), rnd.choice((0, 1, 6, 8, 13, 40, 0x100, 0x2000))], image, say.calloc)
            held += [p] if p else []
    for name, k in [("speech.s00", 0), ("speech.s00", 17), ("speech.s00", 18), ("speech.s10", 3), ("speech.s02", 9), ("music.a01", 2), ("music.a00", 19),
                    ("brief.pal", 1), ("nothere.s00", 0)]:
        image = cases[0][2].copy()
        at = (sp - 0x900) & 0xFFFF
        text = b"..\\gamedat\\" + name.encode() + b"\0"
        image[d + at:d + at + len(text)] = np.frombuffer(text, np.uint8)
        case(0x577F0, [k, at, ds], image, say.block_size)
    for _, f, args, b in ts.made_up(cases[0][2].tobytes(), d):
        case(f, list(args), np.frombuffer(b, np.uint8).copy(), say.FUNCS[f])
    return out


def made_up_rare(ds, cases):
    """test_scenerare's states (expected : the models', the original's there), then the Falcon's expanded memory (0x18351, 0x18426 with A92A)."""
    import random
    import scenevm as vm
    import sceneheap as heap
    import test_scenerare as tr
    rnd, out, d = random.Random(6), [], ds * 16
    sp = (cases[0][6] - d) & 0xFFFF

    def case(f, args, b, fn):
        m = tr.Chain(lambda a: b[a], d, sp)
        r = fn(m, *args)
        after = {a: m.b(a) for a in {**m.after, **m.writes}}
        rmask = getattr(fn, "returns", None)
        out.append((f, (args + [0] * 8)[:8] + [(d + sp) & 0xFFFF, (d + sp) >> 16], np.frombuffer(bytes(b), np.uint8).copy(), m.log, after, set(), d + sp,
                    r & rmask & 0xFFFF if rmask else None, [], 0, r >> 16 if rmask and rmask >> 16 else None))
        b = bytearray(b)
        for a, v in after.items():
            b[a] = v
        return r, b

    for name, f, args, b in tr.made_up(cases[0][2].tobytes(), d):
        case(f, [x & 0xFFFF for x in args], b, tr.ALL[f])
    heap.HIGH = True
    b, held = bytearray(cases[0][2].tobytes()), []
    b[d + heap.EMS:d + heap.EMS + 2] = b"\1\0"
    b[d + heap.GUARD:d + heap.GUARD + 4] = bytes(4)
    m = vm.Mem(lambda a: b[a], d)
    heap.high_make(m)
    for a, v in m.writes.items():
        b[a] = v
    for i in range(120):
        if held and rnd.random() < (0.35 if i < 60 else 0.6):
            p = held.pop(rnd.randrange(len(held)))
            _, b = case(0x18426, [(p & 0xFFFF) + (i % 9 == 0), p >> 16], b, heap.give)
        else:
            size = rnd.choice((rnd.randrange(1, 64), rnd.randrange(1, 0x8000), rnd.randrange(0x4000, 0x18000)))
            p, b = case(0x18351, [size & 0xFFFF, size >> 16, rnd.choice((4, 4, 12, 12, 0))], b, heap.alloc)
            held += [p] if p else []
    heap.HIGH = False
    return out


def made_up_adds(ds, cases, n=60):
    """0x119f0 (called by the keyboard's driver only, which the test masks) : random events on the cases' memory, the queue in a
    random state (empty, full, its end to wrap) ; expected : the model's."""
    import random
    import scenevm as vm
    import sceneinput as inp
    rnd, out = random.Random(1), []
    for i in range(n):
        image = cases[i % len(cases)][2].copy()
        word = lambda a, v: image.__setitem__(slice(a, a + 2), (v & 0xFF, v >> 8 & 0xFF))
        d = ds * 16
        start, end = (int(image[d + a]) | int(image[d + a + 1]) << 8 for a in (inp.QUEUE_START, inp.QUEUE_END))
        size = (end - start) // 16
        count, old = (0, size, rnd.randint(1, size - 1))[i % 3], rnd.choice((0, size - 1, rnd.randrange(size)))
        word(d + inp.COUNT, count)
        word(d + inp.OLDEST, start + old * 16)
        word(d + inp.NEXT_FREE, start + (old + count) % size * 16)
        word(d + inp.SHIFTS, rnd.randrange(0x10000))
        word(inp.BUSY, i & 1)
        if i % 5 == 0:
            word(d + inp.MOUSE, 0)
        args = [rnd.choice((1, 2, 4, 5)), rnd.randrange(0x10000), rnd.randrange(0x10000)]
        m = vm.Mem(lambda a: int(image[a]), d)
        inp.queue_add(m, *args)
        out.append((0x119F0, args, image, [], dict(m.writes), set(), 0))
        if i % 6 == 0:                                  # (0x1206c : the recordings' shift state always 0)
            m = vm.Mem(lambda a: int(image[a]), d)
            inp.queue_clear(m)
            out.append((0x1206C, [], image, [], dict(m.writes), set(), 0))
    return out


def record_vm(n, limit):
    """Script n played : ops of the VM (test_scenevm.Run : from one dispatch to the next), PER of each op code at most (default
    3), those the model plays with no gap ; the same tuples as record, with the return (yield or None), the clock as the
    op read it and the clock after (test_scenevm : m.clock_reads, m.now)."""
    import test_weapons as t
    import test_scenevm as tv
    o = tv.start(n)
    cases, seen = [], collections.Counter()
    per = int(os.environ.get("PER", 3))

    class Rec(tv.Run):
        def close(self, c, ret):
            op = c.pending[0]
            key = any(x[0] in (0x4CB80, 0x4B28A, 0x4BDC8) or x[0] == 0x12330 and x[3] for x in c.calls)
            want = len(cases) < limit and (seen[op] < per or key)      # (the ops whose head found an input event : all)
            if want:
                image = np.frombuffer(bytes(self.mu.mem_read(0, SIZE)), np.uint8).copy()
                for x, v in c.old.items():
                    image[x] = v
                clock = list(c.clock)
                now = int.from_bytes(self.mu.mem_read(self.ds + 0xD130, 4), "little")
            g, left = sum(self.gaps.values()), sum(self.left.values())
            super().close(c, ret)
            if want and sum(self.gaps.values()) == g and sum(self.left.values()) == left:
                bp = c.bp
                keys = set(c.unmasked)
                for x in c.calls:
                    keys |= set(x[2])
                after = {x: self.live(x) for x in keys}
                window = set(range(bp - 0x1000, bp + 0x10)) | self.skip
                ignored = {x for x in window | keys if self.ignored(x, bp)}
                if any(x[0] == 0x4BDC8 for x in c.calls):
                    after[0x181CA] = self.live(0x181CA)     # (Escape's flag, the interrupt's too : here the op clears it)
                    ignored.discard(0x181CA)
                seen[op] += 1
                cases.append((OP_VM, [bp & 0xFFFF, bp >> 16, op], image, [list(x) for x in c.calls], after, ignored, bp,
                              ret, clock, now))

    run = Rec(o)
    tv.play(o, run, n, int(os.environ.get("TICKS", 2400)))
    met = collections.Counter(f"{x[0]:x}" for c in cases for x in c[3] if x[0] in (0x4CB80, 0x4B28A, 0x4BDC8) or x[0] == 0x12330 and x[3])
    print(f"script {n} : {len(cases)} cases of {len(seen)} ops ; the model : {sum(run.gaps.values())} gap(s) ; input met : {dict(met)}")
    return o.ds >> 4, cases


def record_draw(n, limit):
    """Script n played : each call of the drivers' entries DF16 (draw), DEEA (fill), DEE6 (copy) : the memory at its entry,
    the destination window's bytes after it (the rest : an interrupt's, ignored) ; PER of each."""
    import test_weapons as t
    import test_scenevm as tv
    import test_scenedraw as td
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_DS
    o = tv.start(n)
    mu = o.b.mu
    w = lambda a: struct.unpack("<H", mu.mem_read(a, 2))[0]
    ptr = lambda p: w(o.ds + p + 2) * 16 + w(o.ds + p)
    entries = {ptr(0xDF16): "draw", ptr(0xDEEA): "fill", ptr(0xDEE6): "copy", o.lin(0x15C76): "text"}
    per = int(os.environ.get("PER", 20))
    cases, seen, st = [], collections.Counter(), {"pending": None}
    mem = lambda: np.frombuffer(bytes(mu.mem_read(0, SIZE)), np.uint8).copy()

    def hook(mu, a, size, _):
        kind, p = entries.get(a), st["pending"]
        if kind and p is None and seen[kind] < per and len(cases) < limit:
            sp = mu.reg_read(UC_X86_REG_SS) * 16 + mu.reg_read(UC_X86_REG_SP)
            ret = w(sp + 2) * 16 + w(sp)
            args = [w(sp + 4 + 2 * i) for i in range(9)]
            dsl = mu.reg_read(UC_X86_REG_DS) * 16
            assert dsl == o.ds
            if kind == "text" and bytes(mu.mem_read(args[1] * 16 + args[0], 5)) != b"%s%P\0":
                return
            dst = args[1] if kind == "copy" else w(dsl + w(dsl + 0xA83A)) if kind == "text" else args[0]
            seg, tab = w(dsl + dst), w(dsl + dst + 2)
            y1 = td.s16(w(dsl + dst + 10))
            rows = [(seg * 16 + ((w(dsl + tab + 2 * r) + x) & 0xFFFF)) & 0xFFFFF for r in range(max(y1 + 1, 0)) for x in range(320)]
            st["pending"] = (ret, kind, args, mem(), set(rows), mu.hook_add(UC_HOOK_CODE, hook, None, ret, ret))
            return
        if p and a == p[0]:
            ret, kind, args, image, rows, h = p
            st["pending"] = None
            mu.hook_del(h)
            now = mem()
            changed = set(np.flatnonzero(now != image).tolist())
            after = {x: int(now[x]) for x in changed & rows}
            if kind == "text" and seen[kind] < 3:
                print("   text : outside its window :", sorted(f"{x:05x}" for x in changed - rows)[:24])
            seen[kind] += 1
            cases.append((kind, args, image, [], after, changed - rows, 0, None, [], 0))

    for e in entries:
        mu.hook_add(UC_HOOK_CODE, hook, None, e, e)
    run = type("R", (), {"inside": True})()
    tv.play(o, run, n, int(os.environ.get("TICKS", 2400)))
    print(f"script {n} : {len(cases)} cases ({', '.join(f'{k} {v}' for k, v in seen.items())})")
    return o.ds >> 4, cases


LOCALS = {0x4FF76: lambda sp: file_name(sp), 0x4C517: lambda sp: set(range(sp - 2 - 0x12, sp - 2))}   # (locals on the PC's stack that a call then reads : compared)
MAX_READS = MAX_CALLS = 4096                            # (scene_t.s : clk_list, calls_at)


def fits(case):
    return len(case[3]) < MAX_CALLS and len(case[8] if len(case) > 8 else []) < MAX_READS


def files_of(ds, cases):
    """The player's files that the cases read, where SCENET.PRG looks for them."""
    import shutil
    import scenevm as vm
    import sceneheap as heap
    shutil.rmtree(GDTEST, ignore_errors=True)
    GDTEST.mkdir()
    for f, args, image, *_ in cases:
        if f in (0x1361A, 0x577F0):
            k = 6 if f == 0x1361A else 1
            p = heap.file_of(heap.string(vm.Mem(lambda a: int(image[a]), ds * 16), args[k], args[k + 1]))
            if p and not (GDTEST / p.name).exists():
                shutil.copy(p, GDTEST / p.name)


def write_cases(ds, cases):
    files_of(ds, cases)
    out = [struct.pack(">H", ds)]
    prev = np.zeros(SIZE, np.uint8)
    for f, args, image, calls, after, ignored, sp, *vm in cases:
        out.append(struct.pack(">H10H", OPS[f], *([x & 0xFFFF for x in args] + [0] * 10)[:10]))
        out.append(put_runs(runs(prev, image)))
        prev = image.copy()
        out.append(struct.pack(">H", len(calls)))
        for target, cargs, writes, ax, dx in calls:
            out.append(struct.pack(">I10HHH", target, *([x & 0xFFFF for x in cargs] + [0] * 10)[:10], ax, dx))
            out.append(put_runs(adjacent(writes)))
        clock, now = (vm[1], vm[2]) if vm else ([], 0)
        out.append(struct.pack(">H", len(clock)) + b"".join(struct.pack(">HH", a, w) for a, w in clock) + struct.pack(">I", now))
    out.append(struct.pack(">H", 0))
    for i, (f, args, image, calls, *_) in enumerate(cases):
        size = sum(32 + len(put_runs(adjacent(c[2]))) for c in calls)
        assert size < CALLS_BUF, f"case {i} : its calls take {size} bytes (scene_t.s : calls_buf)"
    CASES.write_bytes(b"".join(out))


def get_runs(d, at):
    n, = struct.unpack_from(">I", d, at)
    at += 4
    rs = []
    for _ in range(n):
        a, k = struct.unpack_from(">II", d, at)
        at += 8
        rs.append((a, d[at:at + k]))
        at += k + (k & 1)
    return rs, at


def done():
    """Every case's output there (or an error in the last one that leaves the rest) ? (scene68_test.sh : Hatari stopped then)"""
    if not OUTPUT.exists():
        return 1
    n, d, at = len(pickle.loads(KEPT.read_bytes())[1]), OUTPUT.read_bytes(), 0
    for _ in range(n):
        if at + 36 > len(d):
            return 1
        try:
            _, at = get_runs(d, at + 32)
        except struct.error:
            return 1
    return 0 if at <= len(d) else 1


def compare():
    ds, cases = pickle.loads(KEPT.read_bytes())
    d = OUTPUT.read_bytes() if OUTPUT.exists() else b""
    at, bad, shown = 0, 0, 0
    names = {v: k if isinstance(k, str) else f"{k:x}" for k, v in OPS.items()}
    for i, (f, args, image, calls, after, ignored, sp, *vm) in enumerate(cases):
        if at + 10 > len(d):
            print(f"case {i} : no output (SCENET.PRG stopped ?)")
            return 1
        try:
            status, made, wrong, ret = struct.unpack_from(">HHIH", d, at)
            sent = list(struct.unpack_from(">10H", d, at + 10))
            dx, = struct.unpack_from(">H", d, at + 30)
            rs, at = get_runs(d, at + 32)
        except struct.error:
            print(f"case {i} : its output cut ({len(cases) - i} cases left ; {bad} wrong before)")
            return 1
        final = image.copy()
        for a, data in rs:
            final[a:a + len(data)] = np.frombuffer(data, np.uint8)
        problems = []
        if status == 0xFFFF:
            problems.append(f"an error ({wrong:x})")
        elif status:
            problems.append(f"call {status - 1} : {wrong:x}{sent[:6]} instead of {calls[status - 1][0]:x}{calls[status - 1][1][:6]}"
                            if status - 1 < len(calls) else f"call {status - 1} : {wrong:x}, the original made only {len(calls)}")
        elif made != len(calls):
            problems.append(f"{made} calls made, the original {len(calls)}")
        if f == OP_VM and not status and ret != (0xFFFF if vm[0] is None else vm[0]) or \
                f != OP_VM and vm and vm[0] is not None and not status and (ret ^ vm[0]) & (0xFFFF if f in INPUT or f in HEAP or f in SAY or f in RARE else 0xFF):
            problems.append(f"returns {ret:x}, the original {vm[0]}")
        if len(vm) > 3 and vm[3] is not None and not status and dx != vm[3]:
            problems.append(f"returns dx {dx:x}, the original {vm[3]:x}")
        keys = set(after) | {a + k for a, data in rs for k in range(len(data))}
        for x in sorted(keys - ignored):
            want = after.get(x, image[x])
            if final[x] != want:
                problems.append(f"{x:05x}{'(ds+%04x)' % (x - ds * 16) if 0 <= x - ds * 16 < 0x10000 else ''} {want:02x}/{final[x]:02x}")
        if problems:
            bad += 1
            if shown < int(os.environ.get("SHOW", 6)):
                shown += 1
                name = f"op {args[2]:02x} bp {args[1] << 16 | args[0]:05x}" if f == OP_VM else f"{names[OPS[f]]}{args[:4]}"
                print(f"case {i} {name} : " + " ".join(problems[:10]) + (" ..." if len(problems) > 10 else ""))
    print(f"{len(cases)} cases, {bad} wrong")
    return 1 if bad else 0


def main():
    if sys.argv[1] == "again":                          # (REUSE=1 : the last cases, kept)
        write_cases(*pickle.loads(KEPT.read_bytes()))
        return 0
    if sys.argv[1] == "trans":                          # (TRANS : the ten transitions, the model's cases : test_transitions.made_up)
        import test_transitions as tt
        ds, cases = tt.made_up()
        KEPT.parent.mkdir(parents=True, exist_ok=True)
        KEPT.write_bytes(pickle.dumps((ds, cases)))
        write_cases(ds, cases)
        return 0
    if sys.argv[1] == "case":
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 40
        cases = []
        for n in sys.argv[2].split(","):                # (several scripts : 100,101,105)
            ds, more = (record_vm if os.environ.get("VM") else record_draw if os.environ.get("DRAW") else record)(int(n), limit)
            cases += [c for c in more if fits(c)]
            if any(not fits(c) for c in more):
                print(f"   ({sum(1 for c in more if not fits(c))} left out : more than {MAX_CALLS} calls or clock reads)")
        if os.environ.get("HEAP"):
            cases += made_up_heap(ds, cases)
        if os.environ.get("SAY"):
            cases += made_up_say(ds, cases)
        if os.environ.get("RARE"):
            cases += made_up_rare(ds, cases)
        if os.environ.get("INPUT"):
            cases += made_up_adds(ds, cases)
        KEPT.parent.mkdir(parents=True, exist_ok=True)
        KEPT.write_bytes(pickle.dumps((ds, cases)))
        write_cases(ds, cases)
        return 0
    return done() if sys.argv[1] == "done" else compare()


if __name__ == "__main__":
    sys.exit(main())
