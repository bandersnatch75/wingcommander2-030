#!/usr/bin/env python3
# Checks the autopilot (autopilot.py : 0x2948c, its check 0x9409 and key A) against the original run in the bench, from the start
# of the first mission : the autopilot called whole (its 120 images drawn by the original, its leaps, the formation after) on
# states varied at random (the point aimed at, the player's place, the enemies kept or not, ships of his wing around him, asteroids,
# the first images of a flight) ; the WHOLE data segment compared after, and the sounds asked.
# Left out : the file auto.$$$ (93A3 = 0 in both).
# Usage : test_autopilot.py [N [SEED]]
import random
from unicorn import UC_HOOK_CODE
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ai
import autopilot as a
import flight as f
import loop
import mission
import start_state
import weapons as w
import test_weapons as t
from flight import TYPE, SIDE, POS
from test_flight import Report, gaps, SOUND, CLOCK
from test_vidcom import DRAWN

import os
WHY = os.environ.get('WHY')
OUT = (0x52FC3, 0x43BC0)                        # (a scene, the flight recorder)
POINTS = start_state.images()
loop.OUT = POINTS["out"]
EXTRA = [(a.GOING, 2), (a.MODE, 2), (a.COUNT, 2), (0xDC, 2), (0x46A6, 32), (0xB200, 30), (0x46D8, 2), (0x717C, 2), (0xC41A, 4),
         (0xB17C, 4), (0x44C9, 2), (0x441C, 2), (0x9384, 1), (0x8F3, 2), (0xB17A, 2), (0x894, 4), (0x7B81, 8)]


def apart(x, y):
    """Fields that differ : the fight's (test_weapons.differences : the drawing's own state left out), the autopilot's."""
    m = f.Mem(y, t.TABLES)
    bad = t.differences(x, m)
    bad += [(f"{q:04x}", x[q:q + n].hex(), y[q:q + n].hex()) for q, n in EXTRA if x[q:q + n] != y[q:q + n]]
    return bad


def state(m, rnd):
    c = rnd.choice
    m.sw(0x93A3, 0)
    kind = c(["go"] * 4 + ["near", "enemy", "field", "early", "wing", "on the way", "others", "talking"])
    n = m.b(a.NPOINTS)
    k = rnd.randrange(max(n, 1))
    here = [q for q in range(n) if m.b(0x44F2 + 26 * (m.b(a.LIST + q) & 0xFF)) == m.w(a.SECTOR)]
    if kind == "talking" and here:                          # (a point of this sector : no sector entered, its talk kept)
        k = rnd.choice(here)
    m.sb(a.CHOICE, k)
    m.sb(a.AIMED, m.b(a.LIST + k))
    p = m.vec(a.point(m))
    if kind != "enemy":
        for i in range(1, 10):
            if m.w(SIDE + 2 * i) == 1 and m.w(TYPE + 2 * i) >= 12 and rnd.random() < 0.9:
                w.remove(m, i)
    far = 2000 if kind == "near" else rnd.randint(45000, 60000) if kind == "on the way" else rnd.randint(9000, 30000)
    v = f.normalise(m.t, [rnd.randint(-1000, 1000) for _ in range(3)])
    shift = loop.times(v, far << 8)
    q = loop.add(p, shift)
    d = loop.sub(q, m.vec(POS))
    for i in range(10):                                     # (all the ships moved with the player)
        if m.w(TYPE + 2 * i):
            m.svec(POS + 12 * i, loop.add(m.vec(POS + 12 * i), d))
    if kind == "field":
        m.sw(loop.ASTEROIDS, 1)
    if kind == "early":
        m.sw(0x8F1, 7)
    if kind == "wing":                                      # (a ship of the wing far away)
        for i in range(1, 10):
            if m.w(SIDE + 2 * i) == 0 and m.w(TYPE + 2 * i) >= 12:
                m.svec(POS + 12 * i, loop.add(m.vec(POS + 12 * i), [30000 << 8, 0, 0]))
                break
    if kind == "on the way":                                # (an enemy fighter on the route : the leaps stop near it)
        i = next((i for i in range(1, 10) if m.w(TYPE + 2 * i) == 0), None)
        j = next((j for j in range(1, 10) if m.w(TYPE + 2 * j) == 12), None)
        if i is not None and j is not None:
            m.d[0x64AA + 2 * i:0x64AA + 2 * i + 2] = m.d[0x64AA + 2 * j:0x64AA + 2 * j + 2]
            w.create(m, i, m.b(f.CLASS + j) & 0xFF, -1)
            m.sw(SIDE + 2 * i, 1)
            m.sw(f.STATE + 2 * i, 0)
            m.sw(a.ORDER + 2 * i, c([0, 5]))
            m.svec(POS + 12 * i, loop.add(m.vec(POS), loop.times(loop.sub(p, m.vec(POS)), rnd.choice([0xA0, 0xC0, 0xE0]))))
    if kind == "talking":                                   # (a line on the message line : its time, 0x9a6a, in the images)
        import radio
        m.sw(radio.LINE_TIME, rnd.randint(20, 160))
        m.sw(radio.LINE, a.JUMP_POINT)
        m.sw(radio.LINE + 2, radio.DSEG)
        m.sw(radio.LINE_COLOUR, m.b(0x8A85) & 0xFF)
    if kind == "others":                                    # (ships of the player's side, not of his wing ; goals)
        for i in range(1, 10):
            if m.w(TYPE + 2 * i) >= 12 and m.w(SIDE + 2 * i) == 0:
                if rnd.random() < 0.5:
                    m.sw(0x6E1E + 2 * i, 0x7777)
                if rnd.random() < 0.5:
                    m.svec(a.GOAL + 12 * i, c([p, loop.add(p, [5000 << 8, 0, 0])]))
                if rnd.random() < 0.5:
                    m.svec(POS + 12 * i, loop.add(m.vec(POS + 12 * i), [0, 25000 << 8, 0]))
    return kind


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v_ for k, v_ in ((1, 6), (2, 1))]
    rnd = random.Random(seed)
    loop.flames_of = start_state.flame_tables()
    o, rep = t.start(), Report()
    o.listen()
    for off in OUT:
        t.take_out(o, off)
    o.count = 400_000_000
    for _ in range(40):
        o.b.tick()
    d0 = o.b.dgroup()
    for turn in range(n):
        if os.environ.get("ONLY") and str(turn) not in os.environ["ONLY"].split(","):
            continue
        r = random.Random(f"{seed} {turn}")
        m = f.Mem(d0, t.TABLES)
        kind = state(m, r)
        before = bytes(m.d)
        snaps, mine = [], []
        if True:
            hook = [o.b.mu.hook_add(UC_HOOK_CODE, lambda mu, *_: snaps.append(bytes(mu.mem_read(o.ds, 0x10000))), None,
                                    o.lin(x), o.lin(x)) for x in (0x5B68, 0x7139, 0x483CE)]
            leaps = []                                      # (the seed at the first leap : the last image drew numbers too)
            hook.append(o.b.mu.hook_add(UC_HOOK_CODE, lambda mu, *_: leaps.append(bytes(mu.mem_read(o.ds + f.RANDOM, 4)))
                                        if len(snaps) == 241 and not leaps else None, None, o.lin(0x726B), o.lin(0x726B)))
        if os.environ.get("WATCH_AT"):
            from unicorn import UC_HOOK_MEM_WRITE
            at = int(os.environ["WATCH_AT"], 16)
            seen, struct_last = [], [99999]
            def wr(mu, acc, addr, size, val, _):
                if len(seen) < 12 and (not os.environ.get('WATCH_SKIP') or val != struct_last[0] - 1):
                    struct_last[0] = val
                    sp = o.b.r("ss") * 16 + o.b.r("sp")
                    import struct as st_
                    bp_ = o.b.r("ss") * 16 + o.b.r("bp")
                    ip_, cs_ = st_.unpack("<HH", mu.mem_read(bp_ + 2, 4))
                    import numpy as np_
                    code_ = np_.frombuffer(bytes(mu.mem_read(cs_ * 16 + ip_ - 48, 48)), np_.uint8)
                    exe_ = np_.frombuffer(open(Path(__file__).parent.parent.parent / "orig/gog/WC2.EXE", "rb").read(), np_.uint8)
                    w_ = np_.lib.stride_tricks.sliding_window_view(exe_, 48)
                    k_ = (w_ == code_).sum(axis=1)
                    seen.append(("caller", hex(cs_), hex(ip_), hex(int(k_.argmax()) + 48), int(k_.max())))
                    seen.append((len(snaps), hex(o.b.r("cs")), hex(o.b.r("ip")), val, [hex(x) for x in st_.unpack("<16H", mu.mem_read(sp, 32))]))
            wh = o.b.mu.hook_add(UC_HOOK_MEM_WRITE, wr, None, o.ds + at, o.ds + at + 1)
            if os.environ.get("AT_CODE"):
                cat = int(os.environ["AT_CODE"], 16)
                def at_code(mu, addr, *_):
                    import struct as st_
                    sp_ = o.b.r("ss") * 16 + o.b.r("sp")
                    ip_, cs_ = st_.unpack("<HH", mu.mem_read(sp_, 4))
                    l_ = o.lin(0x39B67)
                    seen.append(("code", len(snaps), hex(cs_), hex(ip_), hex(l_) if l_ else None,
                                 bytes(mu.mem_read(l_, 4)).hex() if l_ else None))
                o.b.mu.hook_add(UC_HOOK_CODE, at_code, None, o.lin(cat), o.lin(cat))
        try:
            res, got = o.call(0x2948C, [], before)
        except AssertionError as e:
            rep.note("autopilot (original)", False, (kind, str(e)))
            continue
        w.asked.clear()
        ai.asked.clear()
        if os.environ.get("WATCH_AT"):
            print("writers", seen)
        step, image = loop.step, loop.image

        def shared(x):                                      # (what the original's drawing changes : test_weapons.SHARED)
            if len(mine) < len(snaps):
                d = snaps[len(mine)]
                for q, n in t.SHARED:
                    x.d[q:q + n] = d[q:q + n]
            mine.append(bytes(x.d))
        loop.step = lambda x: (shared(x), step(x))
        loop.image = lambda x: (shared(x), image(x))
        check_sector = mission.check_sector

        def first_leap(x):
            if leaps and len(mine) == 241 and not x.__dict__.get("synced"):
                x.d[f.RANDOM:f.RANDOM + 4] = leaps[0]
                x.synced = True
            check_sector(x)
        mission.check_sector = first_leap
        view = a.view
        a.view = lambda x, n: (mine.append(bytes(x.d)), view(x, n))
        a.start(m, POINTS["out"])
        loop.step, loop.image, a.view, mission.check_sector = step, image, view, check_sector
        [o.b.mu.hook_del(h) for h in hook]
        if WHY:
            print("counts", len(snaps), len(mine), "random at the last ones", [(z[f.RANDOM:f.RANDOM + 4].hex(), y[f.RANDOM:f.RANDOM + 4].hex())
                                                                            for z, y in zip(snaps[-3:], mine[-3:])])
        if os.environ.get("ONLY") is None or str(turn) in os.environ["ONLY"].split(","):
            for k, (x, y) in enumerate(zip(snaps, mine)):
                g = apart(x, y)
                if g:
                    print("first step apart", k, "of", len(snaps), len(mine), g[:20])
                    if WHY:
                        for i in range(38, 46):
                            print("obj", i, [(z.w(f.TYPE + 2 * i), z.vec(POS + 12 * i), z.w(loop.SCREEN_X + 2 * i)) for z in
                                             (f.Mem(snaps[k - 1], t.TABLES), f.Mem(mine[k - 1], t.TABLES), f.Mem(x, t.TABLES), f.Mem(y, t.TABLES))])
                        print("random", [z[f.RANDOM:f.RANDOM + 4].hex() for z in (snaps[k - 1], mine[k - 1], x, y)])
                        for q in (0x6720, 0x7044, 0x7058):
                            print(hex(q), [z[q:q + 20].hex() for z in (snaps[k - 1], mine[k - 1], x, y)])
                        for i in range(20):
                            print(i, [(z.w(f.TYPE + 2 * i), hex(z.w(f.W641E + 2 * i)), z.b(loop.OWNER + i), z.w(loop.SCREEN_X + 2 * i),
                                       z.w(loop.DEPTH + 2 * i), z.w(f.STATE + 2 * i), z.w(f.TIMER + 2 * i), z.w(f.SPIN + 2 * i))
                                      for z in (f.Mem(snaps[k - 1], t.TABLES), f.Mem(mine[k - 1], t.TABLES), f.Mem(x, t.TABLES), f.Mem(y, t.TABLES))])
                    break
        g = apart(got, bytes(m.d))
        rep.note("autopilot " + kind, not g, (turn, g[:16]))
        rep.sounds("autopilot", o, m, [])
        g0 = f.Mem(got, t.TABLES)
        print(turn, kind, "line time", f.Mem(before, t.TABLES).w(0xB17A), "->", g0.w(0xB17A), m.w(0xB17A), "going", g0.w(a.GOING), "view", g0.w(loop.VIEW), "gaps", len(g))
    wrong = rep.show("autopilot, varied states")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
