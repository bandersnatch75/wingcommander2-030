#!/usr/bin/env python3
# Checks the jumps of the ships (jumps.py : a ship that jumps out, 0x30607 ; that jumps in, 0x30489 and its flash 0x30536) against
# the original run in the bench, at the start of the first mission : each function called on random states (the ships' types,
# sides, places, maximum speeds, owners ; the navigation points, their sectors, the point aimed at ; no free object now and then),
# the WHOLE data segment compared after the call, and the sounds asked. The end of a ship's life (0x4932a) : the timers of all the
# objects (0x48e4b) with some of the ships at the end of their life.
# Left out : the point aimed at being the jump point (0xa60a, the navigation list made again).
# Usage : test_jumps.py [N [SEED [FUNCTION]]]
import os
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ai
import flight as f
import jumps as j
import loop
import start_state
import weapons as w
import test_weapons as t
from flight import TYPE, STATE, SIDE, POS, FRONT, RIGHT, TOP
from loop import VIEW
from test_flight import Report, gaps, SOUND, CLOCK
from test_vidcom import DRAWN


def state(m, rnd):
    c = rnd.choice
    p0 = m.vec(POS)
    for i in range(1, 10):
        k = 2 * i
        if c([0, 1, 1, 1]):
            m.sw(TYPE + k, c([12, 12, 13, 14]))
            m.sw(STATE + k, c([0, 0, 1, 5]))
            m.svec(POS + 12 * i, [x + (rnd.randint(-6000, 6000) << 8) for x in p0])
            for a in (FRONT, RIGHT, TOP):
                m.svec(a + 12 * i, m.vec(a))
        m.sw(SIDE + k, c([0, 1, 1, 2]))
        m.sw(j.VMAX + k, rnd.randint(5, 60))
        m.sb(loop.OWNER + i, c([i, i, i, 0, rnd.randint(1, 9)]))
        m.sw(j.ORDER + k, c([6, 7, 0, 5]))
        m.sw(f.HELD + k, c([6, 7, 1, -1]))
        m.sw(j.JUMP + k, c([0, 0, 1, -1]))
    m.sw(j.WINGMAN, c([-1, 1, 2]))
    if rnd.random() < 0.25:                                 # (no free object)
        for i in range(10, loop.NVIEW):
            if m.w(TYPE + 2 * i) == 0:
                m.sw(TYPE + 2 * i, 3)
    n = rnd.randint(1, 6)
    m.sb(j.NPOINTS, n)
    order = list(range(n))
    rnd.shuffle(order)
    for p in range(8):
        a = j.POINTS + 26 * p
        m.sw(a, c([0, 0, 1, 2, 4]) if p < n else -1)
        m.sb(a + 2, rnd.randint(0, 2))
        m.sb(a + 4, rnd.randint(0, 7))
        m.sb(j.LIST + p, order[p] if p < n else -1)
    m.sw(j.SECTOR, rnd.randint(0, 2))
    p = j.point_of(m, 0, m.w(j.SECTOR))
    m.sb(j.AIMED, c([x for x in range(n + 1) if x != p]))  # (not the jump point : 0xa60a left out)
    m.sw(0xBDA2, 0)
    m.sl(f.RANDOM, rnd.getrandbits(31))


FUNCTIONS = {
    "jump out": (0x30607, lambda m, rnd: [rnd.randint(1, 9)], lambda m, a: j.jump_out(m, a[0])),
    "jump in": (0x30489, lambda m, rnd: [rnd.choice([0] + list(range(1, 10)) * 3)], lambda m, a: j.jump_in(m, a[0])),
    "arrive": (0x30536, lambda m, rnd: [rnd.randint(0, 9)], lambda m, a: j.arrive(m, a[0])),
    "timers": (0x48E4B, lambda m, rnd: ends(m, rnd), lambda m, a: w.timers(m)),
    "key J": (0x3071F, lambda m, rnd: key_state(m, rnd), lambda m, a: j.jump_key(m)),
    "player jump": (0x308E0, lambda m, rnd: jump_state(m, rnd), lambda m, a: j.player_jump(m)),
}
OUT = (0x39B67, 0x5790F, 0x52FC3, 0x43BC0)          # (the cockpit's pictures, a fade, a scene, the flight recorder ; 0x40220 : retf 6, run)
PLAYER = {"key J", "player jump"}
WINDOW = [(0xB16, 0xB24)]               # (0x39b67 taken out : its stand-in sets B24 only, not the window of 0x1018e(4) that the model sets)
FADE = [(0xCB84, 0xCC84), (0x94, 0x96), (0xA520, 0xA524), (0xDD2A, 0xDD38), (0xE000, 0x10000)]   # (0x40220 : the fade's colours, heap, stack)


def key_state(m, rnd):
    """Key J : a ship that can jump (mostly), the refusals at random."""
    c = rnd.choice
    m.sw(f.W641E, c([0x33] * 5 + [0x30]))
    m.sw(j.GOING, c([0] * 5 + [1]))
    for i in range(1, 10):
        if m.w(SIDE + 2 * i) == 1 and m.w(TYPE + 2 * i) == 12 and rnd.random() < 0.8:
            m.sw(SIDE + 2 * i, 0)
        if m.w(TYPE + 2 * i) >= 13:
            m.sw(0x6EDC + 2 * i, c([m.w(j.SECTOR), m.w(j.SECTOR), 9]))
            if rnd.random() < 0.6:                          # (at the point aimed at)
                p = j.POINT_POS + 26 * m.b(j.AIMED)
                m.d[ai.GOAL + 12 * i:ai.GOAL + 12 * i + 12] = m.d[p:p + 12]
    m.sw(j.SYSTEM, rnd.randint(0, 3))
    m.sb(j.SPENT + m.w(j.SYSTEM), c([0, 0, 0, 1]))
    m.sb(j.SECTORS + 0x10 + j.SECTOR_SIZE * m.w(j.SECTOR), c([0, 1, 1, 1]))
    m.sb(0x7D9A, c([0xFF, 0xFF, 3]))
    m.sw(0x7D9F, c([0, 1]))
    m.sw(0x8F1, c([8, 8, 7]))
    m.sw(0x90C7, c([0, 0, 1]))                              # (in a turret)
    m.sw(0x9020, c([-1, rnd.randint(1, 9)]))
    for a in (0x9125, 0x9127):
        m.sw(a, c([-1, rnd.randint(10, 60)]))
    m.sw(f.SPIN, rnd.choice([-1, 0, 30, 400]))
    return []


def jump_state(m, rnd):
    """The jump going on : its steps near their end ; the sectors of other systems, with a jump point or not."""
    m.sw(j.STEPS_GONE, rnd.choice([0, 40, 73, 74, 74, 75, 80]))
    m.sw(j.SYSTEM, 0)
    valid = []
    for k in range(10):
        r = j.SECTORS + j.SECTOR_SIZE * k                    # (the mission's sector record + 1Eh : mission.sector)
        if m.b(r + 0xD) or m.b(r + 0xE):
            valid.append(k)
            m.sb(r + 0xF, rnd.choice([0, 0, 1, 2]))
            m.sb(r + 0x10, rnd.choice([0, 1]))
    r = j.SECTORS + j.SECTOR_SIZE * rnd.choice(valid)        # (one to go to : none, a fatal error of the original)
    m.sb(r, 1)
    m.sb(r + 0xF, rnd.choice([1, 2]))
    m.sb(r + 0x10, 1)
    m.sw(j.PLAYER_LIFE, rnd.choice([-1, 300]))
    m.sw(j.WING_LIFE, rnd.choice([-1, 200]))
    m.sl(f.FUEL, rnd.randint(-5, 50000) * 256)
    m.sw(0xBDA2, 0)
    return []


def ends(m, rnd):
    """Ships at the end of their life (0x4932a) : their flash over, or theirs being one (owner itself, its file kept)."""
    for i in range(1, 10):
        if m.w(TYPE + 2 * i) and rnd.random() < 0.5:
            m.sw(f.SPIN + 2 * i, 1)
            m.sw(STATE + 2 * i, rnd.choice([0, 0, 1, 5]))
            if rnd.random() < 0.3:
                m.sw(TYPE + 2 * i, 5)
                m.sb(j.FILE + i, rnd.randint(0, 6))
    m.sw(0xB0, 0)
    return []


def functions(o, n, rnd, rep, only=None):
    import test_mission
    for off in OUT:
        t.take_out(o, off)
    o.count = int(os.environ.get("COUNT", 40_000_000))                                   # (a sector entered : its files read)
    d0 = o.b.dgroup()
    seed = rnd.random()
    for turn in range(n):
        for name, (off, args, model) in FUNCTIONS.items():
            if only and name != only:
                continue
            rnd = random.Random(f"{seed} {turn} {name}")
            m = f.Mem(d0, t.TABLES)
            state(m, rnd)
            a = args(m, rnd)
            before = bytes(m.d)
            try:
                res, got = o.call(off, [x & 0xFFFF for x in a], before)
            except AssertionError as e:
                rep.note(name + " (original)", False, (a, str(e)))
                continue
            w.asked.clear()
            ai.asked.clear()
            model(m, a)
            if name in PLAYER:                              # (far pointers of the classes loaded : zero or not)
                got, m.d = test_mission.norm(got), test_mission.norm(m.d)
            g = gaps(got, m.d, SOUND + CLOCK + DRAWN + o.stack(len(a)) + (test_mission.MASKED + FADE + WINDOW if name in PLAYER else []))
            rep.note(name, not g, (a, [(f"{x:04x}", before[x], "->", got[x], "model", m.d[x]) for x in g[:12]]))
            if g and os.environ.get("WHY"):                # (debug : a few words before and after)
                wd = lambda d, x: d[x] | d[x + 1] << 8
                print(name, {f"{x:x}": (wd(before, x), wd(got, x), wd(m.d, x)) for x in (0x8F1, 0x9389, 0xB24, 0x7D52, 0x7D50, 0x90C7, 0x641E, 0x14D2)})
                print("  turns", list(before[0x6766:0x6770]), list(got[0x6766:0x6770]), list(m.d[0x6766:0x6770]))
                print("  periods", list(before[0x6770:0x677A]), list(got[0x6770:0x677A]), list(m.d[0x6770:0x677A]))
                print("  types", [wd(before, 0x64AA + 2 * k) for k in range(10)], [wd(got, 0x64AA + 2 * k) for k in range(10)], [wd(m.d, 0x64AA + 2 * k) for k in range(10)], "655e", list(before[0x655E:0x6568]))
                print("  skills", [wd(got, 0x6E6E + 2 * k) for k in range(10)], "table", list(got[0x7E97:0x7EA7:2]), list(m.d[0x7E97:0x7EA7:2]))
            rep.sounds(name, o, m, a)


BROADSWORD, BROADSWORD_SLOT = 2, 2                       # (SHIP.V02 ; a class slot free in mission 1)


def jump_setup(o):
    """The original, before its flight : the player in a Broadsword (kind 33h, the ships that jump) : the class loaded by the original
    itself (0x312fd(file, kind, type, slot) : its record, its flames, its target picture ; the memory it leaves kept) ; the enemy
    fighters away ; a jump point in this sector, the next sector with one in system 1 (mission 1 has none). start_state.py jump."""
    import mission
    from test_flight import END
    b, mu = o.b, o.b.mu
    kept = []
    o.call(0x312FD, [BROADSWORD, 0x33, 12, BROADSWORD_SLOT], b.dgroup(), after=lambda b: kept.append(bytes(b.mu.mem_read(0, END))))
    assert kept, "0x312fd : no return"
    mu.mem_write(0, kept[0])
    mu.ctl_flush_tb()
    m = f.Mem(b.dgroup(), t.TABLES)
    m.sw(f.W641E, 0x33)
    m.sb(f.CLASS, BROADSWORD_SLOT)
    m.sl(mission.FLAMES, m.l(mission.slot(BROADSWORD_SLOT) + 0xA))  # (as 0x312fd does for the objects of a big ship's class : its
    m.sl(loop.POINTER, 0)                                   #  flames ; its image : none, the one of its view loaded later, not the
    m.sw(loop.LOADED, -1)                                   #  Ferret's images that the wingman shares)
    for i in range(1, 10):
        if m.w(SIDE + 2 * i) == 1 and m.w(TYPE + 2 * i) == 12:
            w.remove(m, i)
    m.sb(j.SECTORS + j.SECTOR_SIZE * m.w(j.SECTOR) + 0x10, 1)
    for k in range(10):
        q = j.SECTORS + j.SECTOR_SIZE * k
        if k != m.w(j.SECTOR) and m.b(q) and (m.b(q + 0xD) or m.b(q + 0xE)):
            m.sb(q + 0xF, 1)
            m.sb(q + 0x10, 1)
            break
    o.put(bytes(m.d))
    for key in ("f2", "f1"):                                # (its cockpit, PCSHIP.V02 : loaded by the change of view, 0x39b67)
        b.press(key, 8)
        for _ in range(30):
            b.tick()


def journey(o, nsteps, rnd, rep):
    """The original flown : the player in a ship that can jump (641E = 33h), the enemies away, a jump point in this sector ; J ; the
    model flies ALONE from the next step : the player's AI to the jump, its flash, the 75 steps,
    the next sector entered. Keys : the stick and the guns only. J pressed in the original (its function called alone : the memory
    outside the data segment given back, the cockpit's loading undone)."""
    import mission
    import test_mission

    def setting(o, rnd):
        b, mu = o.b, o.b.mu
        m = f.Mem(b.dgroup(), t.TABLES)
        m.sw(f.W641E, 0x33)
        c, r = 39, f.CLASSES + f.RECORD * m.b(f.CLASS)       # (a class of his own, his own's with a bomber's file, SHIP.V02 : its views
        q = f.CLASSES + f.RECORD * c                        #  from outside, blocks 15, 21 ; the Ferret's has none : a fatal error)
        m.d[q:q + f.RECORD] = m.d[r:r + f.RECORD]
        m.sw(q + 0x16, 2)
        m.sb(f.CLASS, c)
        for i in range(1, 10):
            if m.w(SIDE + 2 * i) == 1 and m.w(TYPE + 2 * i) == 12:
                w.remove(m, i)
        r = j.SECTORS + j.SECTOR_SIZE * m.w(j.SECTOR)
        m.sb(r + 0x10, 1)
        for k in range(10):                                 # (another system : the next sector with a jump point)
            q = j.SECTORS + j.SECTOR_SIZE * k
            if k != m.w(j.SECTOR) and m.b(q) and (m.b(q + 0xD) or m.b(q + 0xE)):
                m.sb(q + 0xF, 1)
                m.sb(q + 0x10, 1)
                break
        m.sw(0x8F1, 0)                                      # (as in the first images of a flight : no view outside ; its ship's 160 KB
        #                                                     do not fit in the bench)
        o.put(bytes(m.d))
        b.press("j", 6)
        for _ in range(8):
            b.tick()
        g = f.Mem(b.dgroup(), t.TABLES)
        print("J : going", g.w(j.GOING), "view", g.w(VIEW), "order", g.w(j.ORDER), "held", g.w(f.HELD))
    t.fight(o, nsteps, rnd, rep, (0x52FC3,) + OUT, setting, end="shots/test_jumps_end.png",
            names=["space", "left", "right", "up", "down"], frame=True)


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v_ for k, v_ in ((1, 100), (2, 1))]
    rnd = random.Random(seed)
    loop.flames_of = None
    o, rep = t.start(), Report()
    o.listen()
    if sys.argv[3:4] != ["journey"]:
        functions(o, n, rnd, rep, *sys.argv[3:4])
        wrong = rep.show("jumps, random states")
    else:
        wrong = 0
    if not sys.argv[3:4] or sys.argv[3:4] == ["journey"]:
        rep = Report()
        o = t.start()
        o.count = 40_000_000
        loop.flames_of = start_state.flame_tables()
        journey(o, int(os.environ.get("STEPS", 300)), rnd, rep)
        wrong += rep.show("the player's jump, the model flying alone")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
