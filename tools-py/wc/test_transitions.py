#!/usr/bin/env python3
# The ten transitions (transitions.py) against the original's own code (trans_orig.py : the bench from the introduction, the clock moved
# by hand between the steps) : after each call (begin, each step, end) the model's writes against what the original changed : the data
# segment (but the stack's area and what the interrupts write), the picture (the VGA screen A0000-AFFFF) and the source's segment. Each
# call starts from the original's memory (a gap does not grow). Cases : each kind with the clock moved by 1, by 1 to 3 at random, by
# 0 to 9 ; other windows (the picture's lines cut, odd widths) ; the time 40 and others (fewer ticks than units, more).
# Usage : test_transitions.py [KIND...] (VERBOSE=1 : every call)
import os
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import transitions as tr
import trans_orig as to

STATE = to.STATE


def cases(kinds):
    rnd = random.Random(7)
    for kind in kinds:
        yield kind, 40, None, lambda k: 1, "clock + 1"
        yield kind, 40, None, lambda k: rnd.randint(1, 3), "clock + 1..3"
        yield kind, 40, None, lambda k: rnd.randint(0, 9) or 1, "clock + 1..9"
        yield kind, 7, None, lambda k: 1, "time 7"
        yield kind, 400, None, lambda k: 1, "time 400"
        yield kind, 40, (13, 0x1B, 0x12F - 6, 0x95 - 9), lambda k: rnd.randint(1, 2), "a smaller window, odd"


def compare(o, before, after, model, what):
    import numpy as np
    import test_scenerare as tsr
    ds = o.ds
    mine = np.frombuffer(before, np.uint8).copy()
    if model:
        mine[list(model)] = list(model.values())
    theirs = np.frombuffer(bytes(after), np.uint8)
    seg = int.from_bytes(before[ds + 0xB3F8:ds + 0xB3FA], "little") * 16
    mask = np.zeros(len(mine), bool)
    for lo, hi in ((ds, ds + 0x10000), (0xA0000, 0xB0000), (seg, seg + 0x10000)):
        mask[lo:hi] = True
    sp = o.b.r("sp")
    mask[ds + sp - 0x1000:ds + sp + 0x400] = False
    for a in tsr.SKIPPED(o):
        mask[a] = False
    diff = np.nonzero((mine != theirs) & mask)[0]
    return [(hex(a - ds) if ds <= a < ds + 0x10000 else hex(a), int(mine[a]), int(theirs[a])) for a in diff]


def model_call(o, image, f, *args):
    import test_scenerare as tsr
    sp = (o.b.r("sp") - 0x210) & 0xFFFF
    m = tsr.Chain(lambda a: image[a], o.ds, sp)
    r = f(m, *args)
    return r, {**m.after, **m.writes}


START = {}


def run_case(o, kind, t, win, ticks, name):
    ds = o.ds
    if id(o) not in START:                             # (every case from the same memory : Original.call gives back what it was given)
        START[id(o)] = bytes(o.b.mu.mem_read(0, 0x100000))
    o.b.mu.mem_write(0, START[id(o)])
    r = to.Runner(o)
    if win:                                             # (the picture's rectangle : x0, y0, x1, y1)
        r.mem[ds + 0xCE0C:ds + 0xCE14] = struct.pack("<4H", *win)
    to.paint(r.mem, ds, 0xB3F8, lambda x, y: 0x20 + (x * 7 + y * 3) % 200)
    to.paint(r.mem, ds, 0xCE08, lambda x, y: 0x10 + (x // 16) % 8)
    r.mem[ds + STATE:ds + STATE + 0x82] = bytes(0x82)
    calls = [("begin", tr.begin, (0xB3F8, 0xCE08, kind, t, 1, STATE), 0x47750)]
    wrong, steps, done = 0, 0, False
    k = 0
    while True:
        if calls:
            label, f, args, off = calls.pop()
        elif not done and steps < 3000:
            clock = int.from_bytes(r.mem[ds + 0xD130:ds + 0xD134], "little") + ticks(k)
            r.mem[ds + 0xD130:ds + 0xD134] = struct.pack("<I", clock & 0xFFFFFFFF)
            label, f, args, off = f"step {steps}", tr.step, (STATE,), 0x47846
            steps += 1
        else:
            label, f, args, off = "end", tr.end, (STATE,), 0x478CD
        image = bytes(r.mem)
        try:
            mine, writes = model_call(o, image, f, *args)
        except tr.NotModelled as e:
            print(f"   kind {kind}, {name}, {label} : not modelled : {e}")
            return 1
        theirs = r.call(off, *args) & 0xFF
        bad = compare(o, image, r.mem, writes, label)
        if off != 0x478CD and (mine or 0) & 0xFF != theirs:
            bad.insert(0, ("return", mine, theirs))
        if bad:
            wrong += 1
            if wrong <= 3:
                print(f"   kind {kind}, {name}, {label} : {len(bad)} : {bad[:6]}")
        if off == 0x47750 and not theirs:
            break
        if off == 0x47846:
            done = bool(theirs)
            k += 1
        if off == 0x478CD:
            break
    if os.environ.get("VERBOSE") or wrong:
        print(f"kind {kind}, {name} : {steps} steps, {wrong} calls wrong")
    return wrong


def made_up(seed=3):
    """SCENET's cases (test_scene68 trans) : each kind begun, stepped (the clock moved in the memory before each step), ended, on the
    original's memory (the introduction) ; expected : the model's (0 differences with the original's). -> (DS's segment, cases)"""
    import numpy as np
    import test_scenevm as tv
    os.environ.setdefault("INTRO_AT", "5300")
    o = tv.start(-1)
    ds, sp = o.ds, (o.b.r("sp") - 0x210) & 0xFFFF
    base = bytearray(o.b.mu.mem_read(0, 0x100000))
    to.paint(base, ds, 0xB3F8, lambda x, y: 0x20 + (x * 7 + y * 3) % 200)
    rnd, out = random.Random(seed), []
    runs = [(k, 40, None, 5) for k in range(10)] + [(k, 7, (13, 0x1B, 0x12F - 6, 0x95 - 9), 3) for k in (1, 4, 6, 8, 9)]
    for kind, t, win, most in runs:
        b = bytearray(base)
        to.paint(b, ds, 0xCE08, lambda x, y: 0x10 + (x // 16) % 8)
        if win:
            b[ds + 0xCE0C:ds + 0xCE14] = struct.pack("<4H", *win)
        b[ds + STATE:ds + STATE + 0x82] = bytes(0x82)

        def case(f, fn, args):
            import test_scenerare as tsr
            m = tsr.Chain(lambda a: b[a], ds, sp)
            r = fn(m, *args) or 0
            after = {a: m.b(a) for a in {**m.after, **m.writes}}
            out.append((f, (list(args) + [0] * 8)[:8] + [(ds + sp) & 0xFFFF, (ds + sp) >> 16], np.frombuffer(bytes(b), np.uint8).copy(),
                        m.log, after, set(), ds + sp, r & 0xFFFF, [], 0, None))
            for a, v in after.items():
                b[a] = v
            return r
        if not case(0x47750, tr.begin, (0xB3F8, 0xCE08, kind, t, 1, STATE)):
            continue
        for _ in range(400):
            clock = int.from_bytes(b[ds + 0xD130:ds + 0xD134], "little") + rnd.randint(1, most)
            b[ds + 0xD130:ds + 0xD134] = struct.pack("<I", clock & 0xFFFFFFFF)
            if case(0x47846, tr.step, (STATE,)):
                break
        case(0x478CD, tr.end, (STATE,))
    print(f"{len(out)} cases")
    return ds >> 4, out


def main():
    os.environ.setdefault("INTRO_AT", "5300")
    import test_scenevm as tv
    kinds = [int(a) for a in sys.argv[1:]] or list(range(10))
    o = tv.start(-1)
    total = n = 0
    for case in cases(kinds):
        n += 1
        total += bool(run_case(o, *case))
    print(f"{n} transitions, {total} wrong")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
