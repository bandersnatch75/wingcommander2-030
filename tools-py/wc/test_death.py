#!/usr/bin/env python3
# Checks the player's death (death.py : 0x37fe0) against the original run in the bench, from the start of the first mission : the
# death called whole (its pictures of the pilot, its 60 images of the chase drawn by the original) on states varied at random (the
# player's place, axes and speed, the ships of the flight brought around him, enemies, the slow camera, its longest move) ; the
# data segment compared at each step (0x5b68) and after, and the sounds asked.
# Usage : test_death.py [N [SEED]]   (ONLY=turn,... ; WHY=1 : more about the first gap)
import os
import random
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE
sys.path.insert(0, str(Path(__file__).parent))
import death
import flight as f
import loop
import start_state
import weapons as w
import test_weapons as t
from test_flight import Report

WHY = os.environ.get("WHY")
OUT = (0x52FC3, 0x43BC0)                        # (a scene, the flight recorder)
POINTS = start_state.images()
loop.OUT = POINTS["out"]
EXTRA = [(0xAE, 2), (0xB0, 2), (0x86E4, 4), (0xADAE, 2), (loop.NAV, 2), (0x43C7, 1), (0x43C8, 12), (0x938B, 6), (0xB3CC, 2),
         (0xB3D0, 2), (0x6E32, 20), (0xB24, 1)] + [(a + 12 * loop.CAM, 12) for a in (f.POS, f.SPEED, f.RIGHT, f.TOP, f.FRONT)] + \
    [(a + 2 * loop.CAM, 2) for a in (f.PITCH, f.YAW, f.ROLL)]


def apart(x, y):
    m = f.Mem(y, t.TABLES)
    bad = t.differences(x, m)
    bad += [(f"{q:04x}", x[q:q + n].hex(), y[q:q + n].hex()) for q, n in EXTRA if x[q:q + n] != y[q:q + n]]
    return bad


def state(m, rnd):
    kind = rnd.choice(["calm", "fight", "fight", "turned", "slow", "short", "rolling", "rolling"])
    if kind == "fight":
        t.arrange(m, rnd)
    if kind == "turned":                                    # (the player's axes and speed at random)
        v = f.normalise(m.t, [rnd.randint(-1000, 1000) for _ in range(3)])
        u = f.normalise(m.t, [rnd.randint(-1000, 1000) for _ in range(3)])
        r, top, front = f.reorthonormalise(m.t, [0, 0, 0], u, v)
        m.svec(f.RIGHT, r)
        m.svec(f.TOP, top)
        m.svec(f.FRONT, front)
        m.svec(f.SPEED, loop.times(front, rnd.randint(0, 500) << 8))
    if kind == "rolling":                                   # (the player turning : the camera's roll follows his)
        for a in (f.PITCH, f.YAW, f.ROLL):
            m.sw(a, rnd.choice([0, rnd.randint(-30, 30)]))
        m.sw(f.ROLL, rnd.choice([-1, 1]) * rnd.randint(5, 40))
        if rnd.random() < 0.5:
            m.sw(death.SLOW, 1)
    if kind == "slow":
        m.sw(death.SLOW, 1)
    if kind == "short":
        m.sl(death.VMAX_LO, rnd.choice([0x800, 0x3000]))
    m.sw(0xB0, 4)
    m.sw(0xCC9E, 1)
    return kind


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v_ for k, v_ in ((1, 6), (2, 1))]
    loop.flames_of = start_state.flame_tables()
    o, rep = t.start(), Report()
    o.listen()
    for off in OUT:
        t.take_out(o, off)
    o.count = 400_000_000
    for _ in range(40):
        o.b.tick()
    d0 = o.b.dgroup()
    only = os.environ.get("ONLY")
    for turn in range(n):
        if only and str(turn) not in only.split(","):
            continue
        r = random.Random(f"{seed} {turn}")
        m = f.Mem(d0, t.TABLES)
        kind = state(m, r)
        before = bytes(m.d)
        snaps, mine = [], []
        hook = o.b.mu.hook_add(UC_HOOK_CODE, lambda mu, *_: snaps.append(bytes(mu.mem_read(o.ds, 0x10000))), None,
                               o.lin(0x5B68), o.lin(0x5B68))
        try:
            res, got = o.call(0x37FE0, [], before)
        except AssertionError as e:
            o.b.mu.hook_del(hook)
            rep.note("death (original)", False, (kind, str(e)))
            continue
        o.b.mu.hook_del(hook)
        w.asked.clear()
        death.asked.clear()
        step = loop.step

        def shared(x):                                      # (what the original's drawing changes : test_weapons.SHARED)
            if len(mine) < len(snaps):
                d = snaps[len(mine)]
                for q, k in t.SHARED:
                    x.d[q:q + k] = d[q:q + k]
            mine.append(bytes(x.d))
        loop.step = lambda x: (shared(x), step(x))
        try:
            death.death(m)
        finally:
            loop.step = step
        if len(snaps) != len(mine):
            print("steps", len(snaps), len(mine))
        for k, (x, y) in enumerate(zip(snaps, mine)):
            g = apart(x, y)
            if g:
                print(turn, kind, "first step apart", k, "of", len(snaps), g[:12])
                if WHY:
                    a, b = f.Mem(x, t.TABLES), f.Mem(y, t.TABLES)
                    print("camera", a.vec(f.POS + 12 * 67), b.vec(f.POS + 12 * 67), a.vec(f.FRONT + 12 * 67), b.vec(f.FRONT + 12 * 67))
                break
        g = apart(got, bytes(m.d))
        rep.note("death " + kind, not g and len(snaps) == len(mine), (turn, len(snaps), len(mine), g[:16]))
        rep.sounds("death", o, m, [])
        print(turn, kind, "steps", len(snaps), "gaps", len(g))
    wrong = rep.show("death, varied states")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
