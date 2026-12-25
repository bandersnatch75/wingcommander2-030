#!/usr/bin/env python3
# Checks the model of the AI (ai.py) against the original code run in the bench, in the first flight of the campaign :
#  1) its functions called on random battles with random states of the AI (orders, modes, steps, each of the 50 manoeuvres
#     at random stages) : the WHOLE data segment after the call is compared ;
#  2) the real fight of the first navigation point : three Sartha against the player and his wingman ; the model flies
#     ALONE beside the original from its first step.
# 0 gap expected. Usage : test_ai.py [N_RANDOM [STEPS [SEED [FUNCTION]]]] ; WATCH=... : see test_weapons.py.
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ai
import bench
import flight as f
import loop
import sounds
import start_state
import test_weapons as t
import weapons as w
from test_flight import Original, Report
import test_flight

# left out of the original : jumps, fighters launched, lists of navigation points, next wave
AI = (0x3DB1E, 0x3E523, 0x3DD33, 0x44BC3)
t.OUT = tuple(x for x in t.OUT if x not in AI) + (0x308E0, 0xA60A, 0xA715)
REGISTER = {"di": 0}


def orders(m, rnd):
    """Random state of the AI."""
    r, some = rnd.random, lambda: rnd.randint(-1, 9)
    ships = [i for i in range(10) if m.w(f.TYPE + 2 * i) >= 12]
    m.sw(w.END, 0)
    m.sw(0xBC, 0)
    m.sw(0x8FCB, 0)
    m.sw(ai.SECTOR, rnd.randint(0, 3))
    m.sw(ai.ENEMIES, rnd.choice([-1, 0, 1]))
    m.sw(0x8E12, rnd.choice([-1, 0, 1]))
    m.sw(0x44C9, rnd.choice([0, 1]))
    m.sw(0xC52C, rnd.choice([0, 1, 5, 9, 10]))
    m.sw(0xAE00, rnd.randint(0, 11))                    # (series : difficulty)
    m.sw(0xADA0, rnd.randint(0, 3))
    for a, c in ((ai.CALM, (0, 1)), (ai.SINCE, (-3, -2, -1, 0, 1, 2, 40)), (ai.DISCIPLINE, (0, 1, 2)), (0x8E7C, (0, 1)), (0x8E7E, (0, 1)),
                 (0x8E14, (0, 1)), (0x7C68, (0, 1)), (0xB17A, (0, 0, 1)), (0xC1B2, range(-1, 10)), (0xC1B4, range(10)),
                 (ai.SOON, (3, 20, 29, 30, 1000)), (ai.NEAREST, range(-1, 10)), (w.AHEAD, (-90, -50, 0, 60, 85, 98)),
                 (w.SEEN_FROM, (-90, -50, 0, 60, 85, 98)), (w.RANGE, (150, 400, 900, 1900, 2900, 6000, 9000)), (0x9020, (0,)), (0xCD42, (0,))):
        m.sw(a, rnd.choice(list(c)))
    m.sb(0xCC88, rnd.randint(0, 3))
    for j in range(8):
        m.sw(0xC1B6 + 2 * j, some())
        m.sb(0xCC92 + j, rnd.randint(0, 3))
    for p in range(10):
        m.sb(ai.PILOTS + 0x37 + 60 * p, rnd.choice([0, 1, 1, 2, 3]))
        m.sw(ai.PILOTS + 0x17 + 60 * p, rnd.randint(0, 1))
    for j in range(8):
        m.sw(ai.NAVS + 26 * j, rnd.choice([0, 0, 1, 2, 4]))
        m.sb(ai.NAVS + 2 + 26 * j, rnd.randint(0, 9))
        m.sb(ai.NAV_LIST + j, rnd.randint(0, 7))
    near = m.vec(f.POS)
    for k in range(10):
        s = ai.SECTORS + 101 * k
        m.sb(s + 0x1E, rnd.choice([0, 1, 1, 2]) if k else 1)
        for j in range(10):
            m.sw(s + 0x51 + 2 * j, rnd.choice([-1, some()]))
        if k < 4:
            m.svec(s + 0x1F, [x + (rnd.randint(-30000, 30000) << 8) for x in near])
            m.sw(s + 0x2B, rnd.choice([1000, 9000, 30000]))
    for i in range(10):
        k, skill = 2 * i, rnd.randint(0, 5)
        m.sw(f.SKILL + k, skill)
        m.sw(ai.ORDER + k, rnd.choice([-1, 0, 1, 2, 3, 4, 4, 5, 6, 7, 8, 9, 12, 10]))
        m.sw(ai.MODE + k, rnd.choice([-1, 1, 3, 4, 7, 8, 8, 10, 10, 11, 5]))
        m.sw(f.HELD + k, rnd.choice([-1, 0, 1, 6, 7, 8, 10, 11, 16]))
        m.sw(ai.LEADER + k, rnd.choice([-1, some()]))
        m.sw(ai.WHO + k, some())
        m.sw(ai.PILOT + k, rnd.randint(0, 9))
        m.sw(ai.STYLE + k, rnd.randint(-1, 7))              # (-1 : no style)
        if test_flight.OTHER and m.w(ai.STYLE + k) == -1 and (m.w(f.SIDE + k) != 0 or i == m.w(w.WINGMAN)):
            m.sw(ai.STYLE + k, 0)                           # (its table's entry, C9EE - 81 : before C9B0, SO2 shifts that piece apart)
        m.sw(ai.MANOEUVRE + k, rnd.choice([-1, rnd.randint(0, 49), 9 if r() < 0.2 else 0]) if m.w(f.TYPE + k) >= 12 else -1)
        m.sb(ai.STAGE + i, rnd.choice([0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13]))
        m.sw(ai.COUNT + k, rnd.choice([0, 1, 2, 3, 4, 8, 9, 10, 20, 25, 26, 46, 250, 271]))
        m.sw(ai.SITUATION + k, rnd.randint(-1, 8))
        m.sb(ai.NERVE + i, rnd.choice([-25, 0, 3, 7, 14, 15, 20, 28, 30, 40, 127]))
        m.sb(ai.CLOCK + i, rnd.choice([0, 1, 1, 2, -3]))
        m.sb(ai.PERIOD + i, rnd.randint(0, 5))
        m.sb(ai.TURNS + i, rnd.randint(-128, 127))
        m.sb(ai.THREAT + i, rnd.choice([-1, -1, some()]))
        m.sw(ai.HOLD + k, rnd.randint(0, 3))
        m.sw(f.FLAGS + k, rnd.choice([0, 0, 0, 1, 3]))
        m.sb(ai.BUSY + i, rnd.choice([0, 0, 0, 1, 9]))
        m.sw(ai.CLOAK_WAIT + k, rnd.choice([0, 0, 5]))
        m.sw(ai.AFRAID + k, rnd.choice([0, 0, 0, 2]))
        m.sw(ai.NO_FIRE + k, rnd.choice([0, 0, 0, 2]))
        for a in (ai.SHELL, ai.SHELL_WARN, ai.MISSILES_WAIT):
            m.sw(a + k, rnd.choice([0, 0, 1, 2, 30]))
        m.sb(ai.NAVPOINT + i, rnd.randint(-1, 7))
        m.sb(0x6E96 + i, rnd.choice([-1, -1, 3]))
        m.sw(0x9129 + k, 0)
        for j in range(4):
            m.sw(0xCD6C + 6 * i + 2 * (j % 3), rnd.choice([0, 0, 3]))
        for j in range(3):
            m.sw(0x65E0 + 6 * i + 2 * j, rnd.randint(-300, 300))
        for a in (ai.GOAL, ai.DEST):
            m.svec(a + 12 * i, [x + (rnd.randint(-9000, 9000) << 8) for x in near] if r() < 0.6 else m.vec(ai.GOAL + 12 * i))
        for a, n in ((f.AIM_YAW, 30), (f.AIM_PITCH, 30), (f.AIM_ROLL, 30)):
            m.sw(a + k, 0 if r() < 0.7 else rnd.randint(-n, n))
        m.sl(f.SETPOINT + 4 * i, rnd.choice([0, 0x1000, 0x2000, 0x8000, rnd.randint(0, 250 * 256)]))
        m.sw(f.SPIN + k, rnd.choice([-1, 0, 0, 2])) if m.w(f.TYPE + k) >= 12 else None
        m.sw(0x673E + k, rnd.choice([10, 300, 1200]))
    for i in ships:
        s = w.SLOTS + w.SLOT * i
        for j in range(m.b(s)):
            if m.w(f.TYPE + 2 * i) == 12 and r() < 0.15:
                m.sw(s + 10 * j + 1, 11)
                m.sb(s + 10 * j + 10, 11)
        if r() < 0.8:                                   # full health now and then
            q = f.record(m, i)
            for j in range(4):
                m.sw(w.ARMOUR + 8 * i + 2 * j, m.w(q + 0xE3 + 2 * j) * rnd.randint(1, 4) // 4)
    if r() < 0.7 and len(ships) > 1:                    # few shots : the fighters shoot only when few are in flight
        for i in range(10, 67):
            if m.w(f.TYPE + 2 * i) == 8 and r() < 0.8:
                m.sw(f.TYPE + 2 * i, 0)
    for i in ships:                                     # facing each other more often than by chance
        j = m.b(w.TARGET + i)
        if j == i or j == -1 or r() < 0.4:
            m.sb(w.TARGET + i, rnd.choice([x for x in ships if x != i] or [-1]))
        j = m.b(w.TARGET + i)
        if j != -1 and r() < 0.6:
            v = loop.sub(m.vec(f.POS + 12 * j), m.vec(f.POS + 12 * i))
            if r() < 0.3:
                v = loop.neg(v)
            v = f.normalise(m.t, v)
            v = [x + rnd.randint(-60, 60) for x in v] if r() < 0.5 else v
            a = f.reorthonormalise(m.t, m.vec(f.RIGHT + 12 * i), m.vec(f.TOP + 12 * i), v)
            for at, x in zip((f.RIGHT, f.TOP, f.FRONT), a):
                m.svec(at + 12 * i, x)


def battle(m, rnd, _battle=t.battle):
    _battle(m, rnd, rnd.choice([400, 2000, 2000, 6000, 20000]))
    for i in range(1, 10):                              # (big ships)
        if m.w(f.TYPE + 2 * i) == 0 and rnd.random() < 0.2 or m.w(f.TYPE + 2 * i) == 12 and rnd.random() < 0.15:
            m.sw(f.TYPE + 2 * i, rnd.choice([13, 14, 1]))
            m.sb(f.CLASS + i, 1)
            m.sw(loop.RADIUS + 2 * i, 1000)
            m.sw(f.W641E + 2 * i, rnd.randint(0x34, 0x3B))
            m.svec(f.SPEED + 12 * i, [rnd.randint(-5000, 5000) for _ in range(3)])
            p = w.SLOTS + w.SLOT * i
            m.sb(p, rnd.randint(2, 9))
            for j in range(m.b(p)):
                kind = rnd.choice([12, 12, 12, 13, 14, 19, 7, 16])
                m.sw(p + 10 * j + 1, kind)
                m.sb(p + 10 * j + 10, kind)
                for q in range(3):
                    m.sw(p + 10 * j + 3 + 2 * q, rnd.randint(-800, 800))
    orders(m, rnd)
    for n in range(10):                                 # (a sector the mission does not have : no event read from it)
        if not real_sector(m, n):
            for e in range(3):
                m.sb(ai.SECTORS + 101 * n + 0x37 + 3 * e, 0xFF)
    v = m.w(0x441E)                                     # (the next wave, 0x32306 : read in sector 441C + 441E - 1, there if its
    n = m.w(0x441C) + v - 1                             #  +1E is 441E ; SO2's empty sectors are zeros : wave 0 came from them)
    if v != -1 and m.b(ai.SECTORS + 101 * n + 0x1E) == v & 0xFF and not (0 <= n < 10 and real_sector(m, n)):
        m.sw(0x441E, -1)
    for i in range(10):                                 # (no weapon that does not exist)
        for j in range(m.b(w.SLOTS + w.SLOT * i)):
            p = w.SLOTS + w.SLOT * i + 10 * j
            if not (7 <= m.b(p + w.S_CLASS) <= 20 and 7 <= m.w(p + w.S_KIND) <= 20):
                m.sw(p + w.S_KIND, 8)
                m.sb(p + w.S_CLASS, 8)


t.battle = battle


def someone(m, rnd, types=(12,)):
    c = [i for i in range(1, 10) if m.w(f.TYPE + 2 * i) in types]
    return [rnd.choice(c) if c else 1]


VALID = {0: (7, 8, 10, 11, -1), 1: (1, 7, 8, -1), 2: (1, 4, 8, 10, 11, -1), 3: (1, 7, 8, -1), 4: (4, 8, 10, 11, -1), 8: (3, 8, -1)}     # modes
STEPS_OF = {6: (0, 0, 0, 1, 1, 6, -1), 9: (0, 0, 8, -1), 5: (0, 0, 8, -1), 7: (7, -1), 0: (8, 10, 11, -1), 2: (0, -1)}                  # steps


def place_by(m, rnd, i, j, d):
    """Ship j at the distance d of i, anywhere."""
    v = f.normalise(m.t, [rnd.randint(-999, 999) << 4 for _ in range(3)])
    m.svec(f.POS + 12 * j, loop.add(m.vec(f.POS + 12 * i), [int(x) * d for x in v]))


def fit(m, rnd, i, order):
    """Ship i in a state that its order knows ; the ship that the order speaks of exists, at a useful distance."""
    k, some = 2 * i, rnd.random
    m.sw(ai.ORDER + k, order)
    m.sb(ai.CLOCK + i, 0)
    if m.w(f.STATE + k) == 9:
        m.sw(f.STATE + k, -1)
    for j in range(10):
        if some() < 0.8:
            m.sw(ai.PILOT + 2 * j, j)
    m.sb(ai.TURNS + i, rnd.choice([-1, 1, 2, 3, 4, 5, 6, 7, 9, 10, 12, 19]))
    if some() < 0.8:
        m.sw(ai.MODE + k, rnd.choice(VALID.get(order, (-1, 10))))
        m.sw(f.HELD + k, rnd.choice(STEPS_OF.get(order, (-1, 0))))
    ships = [j for j in range(10) if m.w(f.TYPE + 2 * j) >= 12 and j != i]
    if some() < 0.7:
        m.sw(0xC5F8, m.b(ai.SECTORS + 0x2D))
        if some() < 0.4:                                # in a sector that is not the player's
            n = rnd.randint(0, 3)
            m.svec(ai.SECTORS + 101 * n + 0x1F, [x + rnd.randint(-99999, 99999) for x in m.vec(f.POS + 12 * i)])
    if not ships or some() < 0.1:
        return
    j = rnd.choice(ships)
    big = [x for x in ships if m.w(f.TYPE + 2 * x) >= 13]
    if big and some() < 0.5:
        j = rnd.choice(big)
    m.sw(ai.WHO + k, j)
    if some() < 0.3:
        m.sw(ai.LEADER + k, j)
        m.sw(ai.ORDER + 2 * j, rnd.choice([order, 5, 0]))
    if some() < 0.6:
        m.sb(w.TARGET + i, j)
    place_by(m, rnd, i, j, rnd.choice([300, 900, 2000, 3500, 6000, 7500, 9000, 12000, 15000]))
    if some() < 0.4:                                    # someone aims at i, at j
        n = rnd.choice(ships)
        m.sb(w.TARGET + n, rnd.choice([i, j]))
        m.sw(f.SIDE + 2 * n, 1 - min(1, m.w(f.SIDE + k)))
        if n != j:
            place_by(m, rnd, i, n, rnd.choice([400, 2000, 5000]))
    if some() < 0.3:
        m.svec(ai.GOAL + 12 * i, [x + rnd.randint(-400000, 400000) for x in m.vec(f.POS + 12 * i)])
        if some() < 0.5:
            m.svec(ai.DEST + 12 * i, m.vec(ai.GOAL + 12 * i))
    if some() < 0.3:
        m.sl(f.SETPOINT + 4 * i, 0)


def fighter_in(order):
    def h(m, rnd):
        i = someone(m, rnd)[0]
        fit(m, rnd, i, order)
        return [i]
    return h


def big_in(order):
    def h(m, rnd):
        i = someone(m, rnd, (13, 14))[0]
        fit(m, rnd, i, order)
        m.sw(f.W641E + 2 * i, rnd.choice([0x33, 0x34, 0x36, 0x37, 0x38, 0x3A, 0x3B]))
        j = m.b(w.TARGET + i)
        if order == 2 and j != -1 and rnd.random() < 0.8:
            m.sw(f.TYPE + 2 * j, 13)
            m.sw(f.SIDE + 2 * j, 1 - min(1, m.w(f.SIDE + 2 * i)))
            m.sw(f.STATE + 2 * j, -1)
        return [i]
    return h


def in_formation(m, rnd):
    i = someone(m, rnd)[0]
    j = rnd.choice([x for x in range(10) if x != i and m.w(f.TYPE + 2 * x) >= 12] or [0])
    m.sw(ai.LEADER + 2 * i, j)
    if rnd.random() < 0.8:
        p = m.vec(f.POS + 12 * j)
        for o, a in enumerate((f.RIGHT, f.TOP, f.FRONT)):
            p = loop.add(p, loop.times(m.vec(a + 12 * j), m.w(0x65E0 + 6 * i + 2 * o) << 8))
        n = rnd.choice([50, 150, 400, 600, 1500, 5000])
        m.svec(f.POS + 12 * i, [x + (rnd.randint(-n, n) << 8) for x in p])
        m.svec(f.SPEED + 12 * j, [rnd.randint(-500, 500) for _ in range(3)])
        if rnd.random() < 0.6:
            for a in (f.RIGHT, f.TOP, f.FRONT):
                m.svec(a + 12 * i, m.vec(a + 12 * j))
            for a, b in ((f.RIGHT, f.TOP),) if rnd.random() < 0.5 else ():
                v = m.vec(a + 12 * i)
                m.svec(a + 12 * i, m.vec(b + 12 * i))
                m.svec(b + 12 * i, loop.neg(v))
    return [i]


def strike(m, rnd):
    """The pilots of the mission after a target that is not there (any more)."""
    i = someone(m, rnd)[0]
    fit(m, rnd, i, 2)
    p = rnd.randint(0, 9)
    for j in range(10):
        if m.w(ai.PILOT + 2 * j) == p:
            m.sw(ai.PILOT + 2 * j, 20)
    m.sw(ai.WHO + 2 * i, p)
    m.sb(ai.PILOTS + 0x37 + 60 * p, rnd.choice([1, 2, 3, 3]))
    m.sw(0xC1B4, m.w(ai.PILOT + 2 * i)) if rnd.random() < 0.8 else None
    m.sw(0xC1B2, rnd.randint(0, 9))
    m.sw(f.HELD + 2 * i, rnd.choice([-1, 0, 8]))
    return [i]


def under_torpedoes(m, rnd):
    i = someone(m, rnd, (13, 14))[0]
    m.sw(f.TYPE + 2 * i, 13)
    for j in range(1, 10):
        if j != i and rnd.random() < 0.4:
            m.sw(f.TYPE + 2 * j, 11)
            m.sw(f.W641E + 2 * j, 0x13)
            m.sb(w.TARGET + j, i)
            m.sw(0xC518 + 2 * j, 1)
            place_by(m, rnd, i, j, rnd.choice([1500, 3000, 6000]))
    return [i]


def aiming(m, rnd):
    """A target straight ahead, missiles under the wings, now and then a friend in the way."""
    i = someone(m, rnd)[0]
    others = [x for x in range(1, 10) if x != i and m.w(f.TYPE + 2 * x) >= 12]
    j = rnd.choice(others or [0])
    m.sb(w.TARGET + i, j)
    m.sw(f.SIDE + 2 * i, rnd.choice([0, 1, 1]))
    m.sw(f.SIDE + 2 * j, 0)
    ahead = lambda n, d: m.svec(f.POS + 12 * n, loop.add(m.vec(f.POS + 12 * i), loop.times(m.vec(f.FRONT + 12 * i), d << 8)))
    ahead(j, rnd.choice([900, 2500]))
    if len(others) > 1 and rnd.random() < 0.4:
        n = rnd.choice([x for x in others if x != j])
        m.sw(f.TYPE + 2 * n, 12)
        m.sw(f.SIDE + 2 * n, 1)
        ahead(n, rnd.choice([400, 3500]))
    m.sw(0x7C68, 1)
    m.sw(ai.NO_FIRE + 2 * i, 0)
    p = w.SLOTS + w.SLOT * i
    m.sb(p, 4)
    for n in range(4):
        kind = rnd.choice([7, 12, 15, 15, 16, 17, 18, 19])
        m.sw(p + 10 * n + 1, kind)
        m.sb(p + 10 * n + 10, kind)
    for s in range(1, 10):
        if m.w(f.TYPE + 2 * s) == 11 and rnd.random() < 0.8:
            m.sw(f.TYPE + 2 * s, 0)
    # a state of the generator with which the missile goes, half the time
    k = f.Mem(m.d, t.TABLES)
    for _ in range(60):
        k.sl(f.RANDOM, rnd.getrandbits(31))
        seed = k.l(f.RANDOM)
        if k.random(19) == 0:
            m.sl(f.RANDOM, seed)
            break
    ai.look(m, i, j)
    return [j, i]


def doing(n):
    def h(m, rnd):
        i = someone(m, rnd)[0]
        m.sw(ai.MANOEUVRE + 2 * i, n)
        return [i]
    return h


def pair(m, rnd):
    i = someone(m, rnd)[0]
    return [m.b(w.TARGET + i), i]


ONE = {
    "reaction": (0x3EFF4, someone, ai.reaction),
    "choice of a target": (0x3C98A, someone, ai.choose),
    "target of the order": (0x3C9D9, someone, ai.choose_ordered),
    "situation": (0x3FDC0, someone, ai.assess),
    "formation": (0x3F6F5, in_formation, ai.formation),
    "turrets": (0x2EFB5, lambda m, r: someone(m, r, (13, 14)), ai.turrets),
    "tail turrets": (0x44BC3, someone, lambda m, i: ai.tail_turret(m, i, REGISTER["di"])),
    "type 14": (0x3DD33, lambda m, r: someone(m, r, (13, 14)), ai.station),
    "type 1": (0x3E69C, lambda m, r: someone(m, r, (1,)), ai.buoy),
    "turrets, torpedoes": (0x2EFB5, under_torpedoes, ai.turrets),
    "strike": (0x3D732, strike, ai.destroyer),
    "gunboat": (0x3DC68, big_in(4), ai.gunboat),
    "big ship": (0x3E523, big_in(4), ai.capital),
}


def leaders_placed(m, p):
    """Pilot p and the leaders above him (+38) : each in a sector of the mission (0 to 9 ; a sector beyond reads the pilots'
    records : as in no mission, checked on the 48 starts)."""
    for _ in range(12):
        q = ai.PILOTS + 60 * p
        if not 0 <= m.b(q + 0x1D) < 10 or not real_sector(m, m.b(q + 0x1D)):
            return False
        if m.b(q + 0x38) == -1:
            return True
        p = m.b(q + 0x38) & 0xFF
    return False


def real_sector(m, n):
    """Sector n's events possible (kinds 0, 1, 2 or none, ALTINT.b there) : SO2's first mission has 4 sectors, the others
    zeros, read as an event of kind 0 from ALTINT.000, a file the copy does not have (the original stops)."""
    r = ai.SECTORS + 101 * n
    for e in range(r + 0x37, r + 0x40, 3):
        kind, b = m.b(e) & 0xFF, m.b(e + 2) & 0xFF
        if kind not in (0, 1, 2, 0xFF) or kind == 0 and not (bench.ROOT / f"orig/gog/GAMEDAT/ALTINT.{b:03d}").exists():
            return False
    return True


def carrier(m, rnd):
    """A carrier (0x533d6) about to launch : its count near its end, a fighter of its side and an enemy, often."""
    i = someone(m, rnd, (13, 14))[0]
    what = rnd.choice([0x35, 0x38, 0x39, 0x3A, 0x3B, 0x36])
    m.sw(f.W641E + 2 * i, what)
    m.sw(0xCFAA + 2 * i, ai.LAUNCH_EVERY.get(what, 10) - rnd.choice([0, 0, 0, 1]))
    side = m.w(f.SIDE + 2 * i)
    if rnd.random() < 0.8:
        j = rnd.randint(1, 9)
        if j != i:
            m.sw(f.TYPE + 2 * j, 12)
            m.sw(f.SIDE + 2 * j, side)
    if rnd.random() < 0.9:
        j = rnd.randint(1, 9)
        if j != i:
            m.sw(f.TYPE + 2 * j, 12)
            m.sw(f.SIDE + 2 * j, 1 if side != 1 else 0)
    if m.w(w.WINGMAN) not in range(10) or m.w(f.TYPE + 2 * m.w(w.WINGMAN)) == 0:
        m.sw(w.WINGMAN, -1)                             # (a launched fighter is never the wingman : no INTELSHP block 1)
    intel = lambda c: (bench.ROOT / f"orig/gog/GAMEDAT/INTELSHP.{m.w(f.CLASSES + f.RECORD * c + 0x16):03d}").exists()
    for j in range(10):                                 # (a fighter whose file has no INTELSHP, the player's own : SO2's first
        if m.w(f.TYPE + 2 * j) == 12 and not intel(m.b(f.CLASS + j)):   #  mission's Broadsword : another fighter's class, the
            c = next((c for c in range(48) if m.w(f.CLASSES + f.RECORD * c + 0x14) == 12 and intel(c)), None)  # launch loads it)
            if c is not None:
                m.sb(f.CLASS + j, c)
            else:                                       # (none : a carrier that does not launch, 36h)
                m.sw(f.W641E + 2 * i, 0x36)
    for j in range(10):
        if not -1 <= m.w(ai.STYLE + 2 * j) <= 4:
            m.sw(ai.STYLE + 2 * j, rnd.choice([-1, 0, 1, 2, 3, 4]))
        p = m.w(0x6E1E + 2 * j)
        good = [q for q in range(10) if m.w(ai.PILOTS + 60 * q + 0x35) <= 5 and leaders_placed(m, q)]
        if p not in good:                               # (the mission's own pilots : a sector of theirs, an order up to 5 ; their
                                                        #  leaders' too : the formation's place, 0x323e3, reads the top one's sector)
            m.sw(0x6E1E + 2 * j, rnd.choice(good))
    if rnd.random() < 0.2:
        for j in range(1, 10):
            if m.w(f.TYPE + 2 * j) == 0:
                m.sw(f.TYPE + 2 * j, 1)
    return [i]


ONE["launch"] = (0x533D6, carrier, ai.launch)
ONE.update({f"big ship, order {n}": (0x3E523, big_in(n), ai.capital) for n in (-1, 2, 5, 6, 7, 9)})
ONE.update({f"order {n}": (0x3DB1E, fighter_in(n), ai.pilot_fighter) for n in (-1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 10)})


def no_wingman(order):
    """fighter_in, the player without a wingman (468B = -1 : SO1's follow, 0x3cbc5)."""
    def h(m, rnd):
        a = fighter_in(order)(m, rnd)
        i = a[0]
        m.sw(ai.WINGMAN, -1)
        m.sw(f.SIDE + 2 * i, 0)
        m.sw(ai.MODE + 2 * i, 10)                       # (in formation : follow)
        m.sw(ai.CALM, 0)
        m.sw(ai.SINCE, rnd.choice([-3, -2, -1, -1, 0, 1, 2, 5]))
        j = m.w(ai.LEADER + 2 * i)
        j = i if j == -1 else j
        k = rnd.choice([x for x in range(1, 10) if x not in (i, j)])
        if m.w(f.TYPE + 2 * k) < 12 or m.w(f.STATE + 2 * k) == 9:
            return a                                    # (no foe there : the plain case)
        m.sw(f.SIDE + 2 * k, 1)                         # (an enemy aiming at its leader, near : an attacker, 0x410ca)
        m.sb(ai.TARGET + k, j)
        m.svec(f.POS + 12 * k, [c + (rnd.randint(-3000, 3000) << 8) for c in m.vec(f.POS + 12 * j)])
        return a
    return h


ONE["order 4, no wingman"] = (0x3DB1E, no_wingman(4), ai.pilot_fighter)
ONE.update({f"manoeuvre {n}": (0x42C9A, doing(n), ai.execute) for n in range(-1, 51)})
t.WEAPONS, t.FUNCTIONS = t.FUNCTIONS, {k: (o, a, (lambda g: lambda m, x: g(m, x[0]))(g)) for k, (o, a, g) in ONE.items()}
t.FUNCTIONS["shooting"] = (0x2E854, pair, lambda m, a: ai.shoot(m, a[0], a[1]))
t.FUNCTIONS["shooting, aimed"] = (0x2E854, aiming, lambda m, a: ai.shoot(m, a[0], a[1]))
t.FUNCTIONS["place of a pilot"] = (0x41473, lambda m, rnd: [rnd.randint(-1, 11), ai.GOAL], lambda m, a: ai.where_is(m, *a))
t.test_flight.WORK.add(ai.GOAL)                                     # (that argument : an offset of the data segment)



def musical(m, rnd):
    """What the choice of the music looks at : the player followed, hunted, worn out, towards the base..."""
    i = rnd.choice([1, 2, 3, 4])
    for k in range(1, 10):                                  # (now and then nobody left)
        if rnd.random() < 0.2 and m.w(f.TYPE + 2 * k) == 11:
            m.sw(f.TYPE + 2 * k, 0)
        if m.w(f.TYPE + 2 * k) >= 12 and rnd.random() < 0.3:
            m.sw(f.SIDE + 2 * k, 0)
    if rnd.random() < 0.5:
        a, b = rnd.choice([(0, i), (i, 0)])
        m.sw(f.TYPE + 2 * i, 12)
        m.sw(f.STATE + 2 * i, -1)
        m.sw(f.SIDE + 2 * i, 1)
        m.sb(w.TARGET + b, a)
        m.svec(f.POS + 12 * b, loop.sub(m.vec(f.POS + 12 * a), loop.times(m.vec(f.FRONT + 12 * a), rnd.choice([900, 3000, 5000]) << 8)))
        for v in (f.RIGHT, f.TOP, f.FRONT):
            m.svec(v + 12 * b, m.vec(v + 12 * a))
    m.sw(sounds.MUSIC_ON, rnd.choice([0, 1, 1, 1, 1, 1]))
    m.sw(sounds.COMBAT, rnd.choice([0, 1]))
    m.sw(sounds.OVER, rnd.choice([0, 1]))
    m.sw(0x43C3, rnd.choice([16, 32, 33, 47]))
    m.sw(0x718A, rnd.choice([0, 0, 0, 0x14]))
    m.sw(0x7D52, rnd.choice([0, 0, 0, 1]))
    m.sw(0x6306, rnd.choice([0, 2, 8, 14]))
    m.sb(0x67C0, rnd.choice([0, 20, 60]))
    m.sw(ai.ORDER, rnd.randint(-1, 9))
    m.sb(0x4426, n := rnd.randint(0, 3))
    m.sw(0x44F0 + 26 * n, rnd.choice([0, 1, 1]))
    m.sw(w.WINGMAN, rnd.choice([-1, 1, 2]))


def death(m, rnd):
    musical(m, rnd)
    by, i = rnd.choice([0, 0, 0, 3]), rnd.randint(1, 4)
    m.sb(0x6E8C + i, rnd.choice([-1, 3]))
    if rnd.random() < 0.3:
        m.sw(ai.PILOT + 2 * i, m.w(ai.WHO))
    if test_flight.OTHER:                               # (no next wave : its ships' orders are checked in the gameflow's words, W[CF98],
        m.sw(0x441E, -1)                                #  left on the stack ; SO2's lie 4.8 KB under the call's stack, that its
    return [by, i]                                      #  chain loading a wave's ships writes over : the original reads garbage)


t.FUNCTIONS["music"] = (0x8293, lambda m, r: musical(m, r) or [], lambda m, a: sounds.music(m))
t.FUNCTIONS["music of a kill"] = (0x817C, death, lambda m, a: sounds.kill(m, *a))

# --- 2) the real fight of the first navigation point ---------------------------------------------------
AI_WORDS = [ai.ORDER, ai.MODE, ai.LEADER, ai.WHO, ai.MANOEUVRE, ai.COUNT, ai.SITUATION, ai.HOLD, ai.CLOAK, ai.CLOAK_WAIT, ai.AFRAID, ai.NO_FIRE,
            ai.SHELL, ai.SHELL_WARN, ai.MISSILES_WAIT, f.FLAGS, f.AIM_ROLL]
AI_BYTES = [ai.STAGE, ai.NERVE, ai.CLOCK, ai.PERIOD, ai.TURNS, ai.THREAT, ai.BUSY, ai.NAVPOINT]
t.SHIPS += [(a, 2) for a in AI_WORDS] + [(a, 1) for a in AI_BYTES] + [(ai.GOAL, 12), (ai.DEST, 12)]
t.SINGLE += [(ai.CALM, 2), (ai.SINCE, 2), (ai.BETTER, 2)]

# left by the choice of the music (0x8293 : who is behind the player ? every 16 steps), that the AI reads (0x3ef0a) ; the messages
# asked of the radio, that it says and clears
t.SHARED += [(w.AHEAD, 6), (0x6E96, 10)]


def to_the_point(o, rnd, point=(70000, 30000)):
    """The player and his wingman moved to the first navigation point : the three enemies appear."""
    m = f.Mem(o.b.dgroup(), t.TABLES)
    for i, n in ((0, 9000), (1, 9200)):
        m.svec(f.POS + 12 * i, [(point[0] - n) << 8, 0, (point[1] - 300 * i + (rnd.randint(-500, 500) if i else 0)) << 8])
        for a, v in ((f.RIGHT, (0, 0, -256)), (f.TOP, (0, 256, 0)), (f.FRONT, (256, 0, 0))):
            m.svec(a + 12 * i, v)
    if point != (70000, 30000):                             # (the ships left behind : a real journey takes them out, and their
        for i in range(2, 10):                              #  class is given to the enemies)
            if m.w(f.TYPE + 2 * i) == 13:
                w.remove(m, i)
    o.put(bytes(m.d))
    for _ in range(400):
        o.b.tick()
        m = f.Mem(o.b.dgroup(), t.TABLES)
        if m.w(ai.SECTOR) and any(m.w(f.SIDE + 2 * i) == 1 and m.w(f.TYPE + 2 * i) == 12 for i in range(1, 10)):
            break
    for _ in range(8):
        o.b.tick()
    loop.flames_of = start_state.flame_tables(start_state.pointed(o.b, o.b.dgroup()))


def armoured(m):
    """Everybody lasts : the armour of the player and of his wingman full again every 8 steps, of the others every 64."""
    for i in range(10):
        if m.w(f.TYPE + 2 * i) == 12 and m.w(f.STATE + 2 * i) != 9 and m.w(loop.STEPS) % (8 if m.w(f.SIDE + 2 * i) == 0 else 64) == 0:
            r = f.record(m, i)
            yield w.ARMOUR + 8 * i, bytes(m.d[r + 0xE3:r + 0xEB])
            yield w.SHIELD + 4 * i, bytes(m.d[w.SHIELD_MAX + 4 * i:w.SHIELD_MAX + 4 * i + 4])
            yield 0x67C0 + i, b"\0"
            if i == 0:
                yield f.DAMAGE, bytes(9)


def main():
    n, steps, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 60), (2, 0), (3, 1))]
    rnd = random.Random(seed)
    loop.flames_of = start_state.flame_tables()
    wrong = 0
    if n:
        o, rep = t.start(), Report()
        REGISTER["di"] = o.b.r("di")
        t.functions(o, n, rnd, rep, *sys.argv[4:5])
        wrong += rep.show("1) functions, random battles")
    if steps:
        rep = Report()
        t.fight(t.start(), steps, rnd, rep, (0x52FC3, 0x308E0, 0xA60A, 0xA715), to_the_point, armoured, "shots/test_ai_end.png")
        wrong += rep.show("2) the fight of the first navigation point")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
