#!/usr/bin/env python3
# Checks the sectors and waves (mission.py) against the original run in the bench : entering each sector (0x32021) from the
# start of the first mission and from the LOCK fight, the next wave (0x32306) and the end of a wave (0x2dbb6, the enemies
# taken out first) in that fight ; random generators and the player's place drawn at random. The WHOLE data segment compared
# after the call ; a far pointer that the original allocates : only "zero or not" (mission.FAKE). 0 gap expected.
# Usage : test_mission.py [N [SEED [FUNCTION]]]
import os
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import flight as f
import loop
import mission as mi
import fields as fi
import weapons as w
import test_weapons as t
import start_state
import test_ai
from test_flight import Report, gaps, SOUND, CLOCK, Original

DEBUG = os.environ.get("DEBUG", "")
FUNCTION = sys.argv[3] if len(sys.argv) > 3 else ""
FILES = mi.FILES
MASKED = [(0xBD34, 0xBD44), (0xB3F8, 0xB408), (0xA75A, 0xA75C), (0xDF58, 0xDF5C)] + FILES           # (sound buffers given back and taken again : 0x5a47, 0x5a69)


def pointers():
    """Far pointers that the original allocates : the 5 class slots, the records' images, flames and pictures, the
    objects' images and flames, the areas' images."""
    p = [mi.slot(n) + o for n in range(5) for o in (6, 0xA, 0xE, 0x12)]
    p += [w.rec(c) + o for c in range(0x40) for o in (0x2E, 0xEB, 0xEF)]
    p += [loop.POINTER + 4 * i for i in range(70)] + [mi.FLAMES + 4 * i for i in range(10)]
    return p


POINTERS = pointers()


def norm(d):
    d = bytearray(d)
    for a in POINTERS:
        d[a:a + 4] = (b"\1\0\0\0" if any(d[a:a + 4]) else bytes(4))
    return d


def shuffle(m, rnd):
    """Random generators, the player a little elsewhere."""
    m.sl(f.RANDOM, rnd.randint(0, f.M))
    m.sl(f.RANDOM3, rnd.randint(0, f.M))
    m.sl(0xABBA, rnd.randint(0, f.M))
    p = m.vec(f.POS)
    m.svec(f.POS, [c + (rnd.randint(-3000, 3000) << 8) for c in p])


def check(o, rep, name, off, args, model, d):
    m = f.Mem(bytearray(d), t.TABLES)
    before = bytes(m.d)
    if not getattr(o, "scene_out", False) and not os.environ.get("SCENES"):
        t.take_out(o, 0x52FC3)          # (a sector's event "a script at once" : the scene played, which the model leaves out ; SO2's
        o.scene_out = True              #  start state has one in sector 1 : the call never returned ; SCENES=1 : played)
    try:
        res, got = o.call(off, [x & 0xFFFF for x in args], before)
    except AssertionError as e:
        rep.note(name + " (original)", False, (args, str(e)))
        return
    loop.asked.clear()
    try:
        r = model(m)
    except mi.NotModelled as e:
        rep.note(name + " (not modelled)", False, (args, str(e)))
        return
    a, b = norm(got), norm(m.d)
    g = gaps(a, b, SOUND + CLOCK + MASKED + o.stack(len(args)))
    if r is not None and (res & 0xFFFF) != (r & 0xFFFF):
        g = ["returned", res & 0xFFFF, r] + g
    if g and DEBUG and DEBUG in name:
        print(name, args, "gaps :", " ".join(f"{x:04x}:{before[x]:02x}>{got[x]:02x}/{m.d[x]:02x}" if isinstance(x, int) and x > 0xFFFF or isinstance(x, int) and x < 0x10000 and len(g) and x in g else str(x) for x in g[:200]))
    rep.note(name, not g, (args, [x if isinstance(x, str) or not isinstance(x, int) or x > 0xFFFF else
                                  (f"{x:04x}", before[x], "->", got[x], "model", m.d[x]) for x in g[:14]]))


def enters(o, rep, n, rnd, label):
    d0 = o.b.dgroup()
    m0 = f.Mem(bytearray(d0), t.TABLES)
    for turn in range(n):
        for k in range(10):
            if m0.b(mi.sector(k) + 0x2B) == 0 and m0.b(mi.sector(k) + 0x2C) == 0:
                continue
            m = f.Mem(bytearray(d0), t.TABLES)
            shuffle(m, random.Random(f"{rnd.random()} {k}"))
            check(o, rep, f"enter ({label})", 0x32021, [k], lambda x, k=k: mi.enter(x, k), m.d)


def waves(o, rep, n, rnd):
    d0 = o.b.dgroup()
    for turn in range(n):
        for name, off, model, out in (("next wave", 0x32306, mi.next_wave, False), ("wave over", 0x2DBB6, mi.wave_over, True)):
            m = f.Mem(bytearray(d0), t.TABLES)
            shuffle(m, random.Random(f"{rnd.random()} {name}"))
            if out:
                for i in range(1, 10):
                    if m.w(f.SIDE + 2 * i) == 1 and m.w(f.TYPE + 2 * i) >= 12:
                        w.remove(m, i)
            check(o, rep, name, off, [], model, m.d)


def wc2_sp(b):
    """The stack pointer (SS = DS ; the executable's offset)."""
    return b.r('sp')


def below(sp):
    """The stack's bytes the original may have changed, under sp and its return address, in WC2's layout."""
    return t.test_flight.wc2_range(sp - 0x800, sp + 2)


def journey(o, rep, points, label):
    """The player put at each point in turn, the original's own flight run : each sector it enters (0x32021, called at
    0x7284 every 32 steps) caught before and after, the model run on the state before."""
    from unicorn import UC_HOOK_CODE
    b, mu = o.b, o.b.mu
    caught = []

    def before(*_):
        k = int.from_bytes(mu.mem_read(b.r('ss') * 16 + b.r('sp'), 2), "little")
        caught.append([k, wc2_sp(b), b.dgroup()])

    def after(*_):
        if caught and len(caught[-1]) == 3:
            caught[-1].append(b.dgroup())
    for off, h in ((0x7284, before), (0x7289, after)):
        a = o.lin(off)
        mu.hook_add(UC_HOOK_CODE, h, None, a, a)
    for p in points:
        m = f.Mem(b.dgroup(), t.TABLES)
        m.svec(f.POS, [c << 8 for c in p])
        o.put(bytes(m.d))
        n = len(caught)
        for _ in range(300):
            b.tick()
            if len(caught) > n and len(caught[-1]) == 4:
                break
        if len(caught) == n:
            rep.note(f"journey ({label}) : no sector entered at {p}", False)
    for k, sp, d, got in caught:
        m = f.Mem(bytearray(d), t.TABLES)
        loop.asked.clear()
        try:
            mi.enter(m, k)
        except mi.NotModelled as e:
            rep.note(f"journey ({label}) (not modelled)", False, (k, str(e)))
            continue
        g = gaps(norm(got), norm(m.d), SOUND + CLOCK + MASKED + below(sp) + [(0xA801, 0xA805)])   # (the sequencer, by the clock)
        if g and DEBUG and DEBUG in "journey":
            print("journey", k, "gaps :", " ".join(f"{x:04x}:{d[x]:02x}>{got[x]:02x}/{m.d[x]:02x}" for x in g[:200]))
        rep.note(f"journey ({label}), sectors entered", not g, (k, [(f"{x:04x}", d[x], "->", got[x], "model", m.d[x]) for x in g[:14]]))


def field_journey(o, rep, k, label, ticks=1500):
    """The player put at the centre of sector k (an area of asteroids or mines) and the original's own flight run : each call
    of 0x43a8b (every 16 steps, at 0x5c86) and of the scenery (each image, at 0x70e1 : 0x439ae inside an area) caught before
    and after, the model run on the state before. Returns the states caught inside the area."""
    from unicorn import UC_HOOK_CODE
    b, mu = o.b, o.b.mu
    caught = []

    def hook(name, first):
        def h(*_):
            if first:
                caught.append([name, wc2_sp(b), b.dgroup()])
            elif caught and caught[-1][0] == name and len(caught[-1]) == 3:
                caught[-1].append(b.dgroup())
        return h
    for off, h in ((0x5C86, hook("areas", True)), (0x5C8B, hook("areas", False)),
                   (0x70E1, hook("scenery", True)), (0x70E6, hook("scenery", False))):
        a = o.lin(off)
        mu.hook_add(UC_HOOK_CODE, h, None, a, a)
    m = f.Mem(b.dgroup(), t.TABLES)
    m.svec(f.POS, m.vec(mi.sector(k) + 0x1F))
    o.put(bytes(m.d))
    for _ in range(ticks):
        b.tick()
    inside = []
    for name, sp, d, *got in caught:
        if not got:
            continue
        m = f.Mem(bytearray(d), t.TABLES)
        loop.asked.clear()
        try:
            (fi.areas if name == "areas" else loop.scenery)(m)
        except mi.NotModelled as e:
            rep.note(f"field journey ({label}) (not modelled)", False, (name, str(e)))
            continue
        if m.w(fi.FIELD):
            inside.append(bytes(d))
        g = gaps(norm(got[0]), norm(m.d), SOUND + CLOCK + MASKED + below(sp) + [(0xA801, 0xA805)])
        if g and DEBUG and DEBUG in "field journey":
            print("field journey", name, "gaps :", " ".join(f"{x:04x}:{d[x]:02x}>{got[0][x]:02x}/{m.d[x]:02x}" for x in g[:200]))
        rep.note(f"field journey ({label}), {name}" + (" in an area" if m.w(fi.FIELD) else ""), not g,
                 (name, [(f"{x:04x}", d[x], "->", got[0][x], "model", m.d[x]) for x in g[:14]]))
    return inside


def field_chains(o, rep, states, n, rnd):
    """From states inside an area : the area made one of asteroids or mines at random, the player's speed, the view, the
    objects' place on the screen drawn at random ; then the scenery (0x48b27) called 40 times in a row, the image counter
    going on, in the original and the model."""
    for turn in range(n):
        m = f.Mem(bytearray(rnd.choice(states)), t.TABLES)
        shuffle(m, rnd)
        m.sw(m.w(fi.FIELD), rnd.choice([5, 6]))
        m.svec(f.SPEED, [rnd.randint(-0x6000, 0x6000) for _ in range(3)])
        m.sw(loop.VIEW, rnd.choice([0, 0, 1, 2]))
        m.sw(fi.IMAGES, rnd.randint(-100, 3000))
        for a in (0x60D6, 0x6162):
            m.sw(a, rnd.choice([0, 0, rnd.randint(-20, 20)]))
        for i in range(10, loop.NVIEW):
            if rnd.random() < 0.5:
                m.sw(loop.SCREEN_X + 2 * i, rnd.randint(0, 319))
                m.sw(loop.DEPTH + 2 * i, rnd.randint(0, 4000))
        d = bytes(m.d)
        for step in range(40):
            name = f"field chain, {'mines' if m.w(m.w(fi.FIELD)) == 6 else 'asteroids'}"
            check(o, rep, name, 0x48B27, [], loop.scenery, d)
            res, got = o.call(0x48B27, [], d)
            m = f.Mem(bytearray(got), t.TABLES)
            m.sw(fi.IMAGES, m.w(fi.IMAGES) + 1)
            if not m.w(fi.FIELD):
                break
            for j in range(20):                         # (as the projection would : seen or not, near or far)
                i = m.b(fi.PLACES + j)
                if i != -1 and rnd.random() < 0.5:
                    m.sw(loop.SCREEN_X + 2 * i, rnd.choice([rnd.randint(0, 319), loop.HIDDEN]))
                    m.sw(loop.DEPTH + 2 * i, rnd.randint(0, 4000))
            d = bytes(m.d)


def areas_calls(o, rep, states, n, rnd):
    """0x43a8b, the player put at random around the areas, inside one or not."""
    for turn in range(n):
        m = f.Mem(bytearray(rnd.choice(states)), t.TABLES)
        shuffle(m, rnd)
        if rnd.random() < 0.5:
            m.sw(fi.FIELD, 0)
        a = fi.FIELDS + 20 * rnd.randrange(max(1, m.w(fi.NFIELDS)))
        r = (m.w(a + 0xE) + 0x10CC) << 8
        m.svec(f.POS, [c + rnd.randint(-r, r) for c in m.vec(a + 2)])
        check(o, rep, "areas", 0x43A8B, [], fi.areas, m.d)


def centres(o):
    """The centres of the sectors of the mission flown (SO1 : instead of mission 1's places), the player's own last."""
    m = f.Mem(o.b.dgroup(), t.TABLES)
    ks = [k for k in range(10) if m.b(mi.sector(k) + 0x2B) or m.b(mi.sector(k) + 0x2C)]
    now = m.w(mi.SECTOR)
    ps = [tuple(c >> 8 for c in m.vec(mi.sector(k) + 0x1F)) for k in ks if k != now] + \
        [tuple(c >> 8 for c in m.vec(mi.sector(now) + 0x1F))]
    return [p for i, p in enumerate(ps) if i == 0 or p != ps[i - 1]]     # (two sectors at one place : SO1's lock mission ; the
                                                                          #  second visit enters nothing)


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 10), (2, 1))]
    rnd = random.Random(seed)
    loop.flames_of = None
    rep = Report()
    o = t.start()
    if FUNCTION in ("", "field"):
        o = t.start()
        if t.test_flight.OTHER:                             # (SO1 : the first sector of its mission 1 with an area ; SO2's mission 1
            states = []                                     #  has none : then mission 011's, a later one of the campaign)
            args = os.environ.get("WC_ARGS")
            for name, label in (("", "mission 1"), ("m011", "mission 011")):
                if name:
                    start_state.use(name)
                    o = Original(start_state.run())
                m = f.Mem(o.b.dgroup(), t.TABLES)
                for k in [k for k in range(10) if m.b(mi.sector(k) + 0x2B) or m.b(mi.sector(k) + 0x2C)]:
                    states = field_journey(o, rep, k, label)
                    o = Original(start_state.run()) if name else t.start()
                    if states:
                        break
                if states:
                    break
            start_state.use("start")
            os.environ.pop("WC_ARGS", None) if args is None else os.environ.__setitem__("WC_ARGS", args)
        else:
            states = field_journey(o, rep, 2, "mission 1")
        o = t.start()
        if states:
            field_chains(o, rep, states, n, rnd)
            areas_calls(o, rep, states, 5 * n, rnd)
        else:
            rep.note("field journey : never inside an area", False)
        if FUNCTION:
            print("total :", rep.show("areas"), "gap(s)")
            return 0
        o = t.start()
    enters(o, rep, n, rnd, "start")
    journey(o, rep, centres(o) if t.test_flight.OTHER else
            [(70000, 0, 30000), (-10000, 0, 70000), (-80000, 0, 40000), (0, 0, 0), (70000, 0, 30000)], "mission 1")
    start_state.use("lock")
    o = Original(start_state.run())
    import radio
    radio.DSEG = o.ds >> 4
    test_ai.to_the_point(o, random.Random(1), (-40000, 55000))
    enters(o, rep, n, rnd, "lock")
    waves(o, rep, n, rnd)
    journey(o, rep, centres(o) if t.test_flight.OTHER else [(70000, 0, 45000), (15000, 0, 90000), (0, 0, 0), (-40000, 0, 55000)], "lock")
    wrong = rep.show("sectors and waves")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
