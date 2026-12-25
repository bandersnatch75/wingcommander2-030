#!/usr/bin/env python3
# Checks the model of the lock (lock.py) against the original code run in the bench, in the fifth series (Origin s5 m1 : a ship with
# guided missiles and the ITTS) : 0xc144 and 0xc9e2 on random battles, the WHOLE data segment after the call is compared ; drawing,
# sounds, messages replaced by a return. 0 gap expected. Usage : test_lock.py [N_RANDOM [SEED [FUNCTION]]] ; WATCH : test_weapons.py.
import os
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
import start_state
import flight as f
import instruments
import lock
import loop
import test_weapons as t
import weapons as w
from test_flight import Original, Report

SCRIPT = "350 click 158 100\n+150 until pcship.v03 esc 150\n+260\n"         # (the ready room, then the cockpit)
DRAW = (0xDED6, 0xDEDA, 0xDEDE, 0xDEE2, 0xDEF6, 0xDF1E, 0xDED2, 0xDEEA)       # drawing functions of the driver
STATS = {}


def battle(m, rnd, _battle=t.battle):
    """A battle, the player after a target, his missiles and his guns."""
    _battle(m, rnd, rnd.choice([400, 2000, 6000, 20000]))
    r = rnd.random
    for a in DRAW:                                          # (stub of t.functions, for all)
        m.sw(a, t.RETURN + 16 & 15)
        m.sw(a + 2, t.RETURN + 16 >> 4)
    m.sw(loop.VIEW, 0)
    m.sw(f.TYPE, 12)
    m.sb(0x7B81, -1)
    m.sw(0x90C7, 0)
    m.sw(0xDC, 0)
    m.sw(lock.SYMBOL_X, loop.HIDDEN)
    m.sw(lock.LEAD_X, lock.NONE)
    m.sw(lock.SIGHT_X, 160)
    m.sw(lock.SIGHT_Y, rnd.choice([35, 58, 68]))
    m.sw(lock.WIDTH, 320)
    m.sw(loop.RADIUS + 2 * 67, rnd.choice([10, 30]))
    m.sb(lock.ITTS, rnd.choice([0, 1, 1]))
    m.sb(lock.COMPUTER, rnd.choice([0, 0, 0, 1, 2, 3, 4]))
    m.sb(w.SLOTS, n := rnd.randint(3, 8))
    m.sw(w.MISSILES, s := rnd.randrange(n))
    m.sw(w.SLOTS + 10 * s + w.S_KIND, rnd.choice([0x10, 0x10, 0x12, 0x13, 0x13, 0xF, 0x11]))
    m.sw(lock.LOCK, rnd.choice([-1, -1, 0, 0, 1, 1, 2, 12, 22, 300, -2, -20]))
    m.sw(lock.ENDED, rnd.randint(0, 1))
    m.sw(lock.DONE, rnd.randint(0, 1))
    m.sw(lock.TURN, rnd.randint(-300, 300))
    m.sw(lock.AIMED, rnd.choice([-98, -100, 100, 50]))
    m.sb(lock.BLINK, rnd.randint(0, 1))
    m.sw(lock.TARGET_LOCKED, rnd.choice([0, 1, 1]))
    m.sw(loop.CAM * 0 + 0x43C5, rnd.randint(0, 999))
    ships = [i for i in range(1, 10) if m.w(f.TYPE + 2 * i) >= 12]
    m.sb(w.TARGET, o := rnd.choice(ships) if ships and r() < 0.95 else -1)
    for i in range(10):
        m.sw(0x70D0 + 2 * i, rnd.randint(0, 60))
        if m.w(f.TYPE + 2 * i) == 12 and i and r() < 0.3:
            m.sw(f.TYPE + 2 * i, rnd.choice([11, 13]))
            m.sb(w.TARGET + i, rnd.choice([0, 0, 1]))
    if o == -1:
        return
    if r() < 0.9:
        m.sw(f.SIDE + 2 * o, 1 - min(1, max(0, m.w(f.SIDE))))
    k = rnd.choice([10, 40, 70])
    if r() < 0.9:
        m.sw(loop.SCREEN_X + 2 * o, rnd.randint(-k, k))
        m.sw(loop.SCREEN_Y + 2 * o, rnd.randint(-k, k))
    if r() < 0.2:
        m.sw(w.SHIELD + 4 * o + 2 * rnd.randint(0, 1), 1000)
    for i, j, p in ((0, o, 0.9), (o, 0, 0.7)):              # (the player faces it ; it turns its back)
        if r() < p:
            v = loop.sub(m.vec(f.POS + 12 * j), m.vec(f.POS + 12 * i))
            v = f.normalise(m.t, v if i == 0 else loop.neg(v))
            v = [x + rnd.randint(-40, 40) for x in v]
            for at, x in zip((f.RIGHT, f.TOP, f.FRONT), f.reorthonormalise(m.t, m.vec(f.RIGHT + 12 * i), m.vec(f.TOP + 12 * i), v)):
                m.svec(at + 12 * i, x)
    m.svec(f.SPEED + 12 * o, [rnd.randint(-20, 20) * rnd.choice([1, 256]) for _ in range(3)])
    for a in (f.POS, f.RIGHT, f.TOP, f.FRONT):              # the camera : the player
        m.svec(a + 12 * loop.CAM, m.vec(a))


def chase(m, rnd):
    """The nearest enemy brought in front of the player, its back to him, at his speed : a lock becomes possible."""
    foes = [i for i in range(1, 10) if m.w(f.TYPE + 2 * i) == 12 and m.w(f.STATE + 2 * i) != 9 and m.w(f.SIDE + 2 * i) == 1]
    if not foes:
        return
    o = m.b(w.TARGET) if m.b(w.TARGET) in foes else foes[0]
    p = loop.add(m.vec(f.POS), loop.times(m.vec(f.FRONT), rnd.choice([600, 1200, 2500]) << 8))
    for a in (f.RIGHT, f.TOP):
        p = loop.add(p, loop.times(m.vec(a), rnd.randint(-80, 80) << 8))
    m.svec(f.POS + 12 * o, p)
    for a in (f.SPEED, f.RIGHT, f.TOP, f.FRONT):
        m.svec(a + 12 * o, m.vec(a))


def step(m, a):
    lock.step(m)
    x = m.w(lock.LOCK)
    for k in ("lock -" if x == -1 else "jammed" if x < 0 else "locked" if x == 0 else f"counting {lock.kind(m):x}",
              *(["lead sight"] if m.w(lock.LEAD_X) != lock.NONE else []), *(["aligned"] if m.w(lock.ALIGNED) else [])):
        STATS[k] = STATS.get(k, 0) + 1


def warning(m, a):
    n = lock.warning(m)
    instruments.blink(m, 2, 20 if n is None else n)
    STATS[f"light {n}"] = STATS.get(f"light {n}", 0) + 1


FUNCTIONS = {"lock": (0xC144, lambda m, r: [], step), "missile coming": (0xC9E2, lambda m, r: [], warning)}

if __name__ == "__main__":
    t.OUT = t.OUT + (0x9304, 0x153F0)
    t.COCKPIT += [(0x91C, 0x924), (0x894, 0x89C), (0x916, 0x91A)]   # (box of the target as drawn ; the message line's text (far :
                                                                    #  its colour and time compared), what the drawing reads)
    t.battle, t.FUNCTIONS = battle, FUNCTIONS
    n, seed, only = [*sys.argv[1:], *(None,) * 3][:3]
    os.environ["WC_ARGS"] = start_state.STATES["lock"][0]
    b = bench.Bench()
    b.play(SCRIPT)
    rep = Report()
    t.functions(Original(b), int(n or 300), random.Random(int(seed or 1)), rep, only)
    print(STATS)
    sys.exit(rep.show("lock") > 0)
