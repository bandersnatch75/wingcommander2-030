#!/usr/bin/env python3
# Checks the VID-COM (vidcom.py : the menu of the player's messages, the messages sent, the landing granted) against the original run in
# the bench, at the start of the first mission : each function called on random states (the ships' sides, types, orders, pilots, who is
# the wingman, the target, the menu's state and options, the navigation points, radio silence, an event waiting), the WHOLE data segment
# compared after the call, except what only the drawing writes. The texts of COMMUNIC.YOU : loaded before (far pointers set in the
# state), the model's loading left out. 0 gap expected.
# Usage : test_vidcom.py [N [SEED [FUNCTION]]]
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ai
import flight as f
import loop
import radio as r
import vidcom as v
import weapons as w
import test_weapons as t
from flight import TYPE, STATE, SIDE
from loop import VIEW
from test_flight import Report, gaps, SOUND, CLOCK
from unicorn import UC_HOOK_CODE

DRAWN = [(0xA83A, 0xA869), (0xB426, 0xB42A), (0xB448, 0xB44C), (0x46C1, 0x46C3), (0x898, 0x89C), (0x916, 0x91A),
         (0xB34C, 0xB34E)]           # (B34C : the last x of the navigation number, 0x9026)
HEAP = [(0x9C, 0x9E), (0xA520, 0xA524), (0xAD62, 0xAD64), (0xF000, 0xF100)]   # (the far heap's state, COMMUNIC.YOU read)
NAMES = [0x7BD0, 0x7BDD, 0x7BEA, 0x7C20]                    # (texts of the data, as callsigns)


def state(m, rnd):
    c = rnd.choice
    calm = c([0, 1])                                        # (no enemy : landing granted, returns to base)
    for i in range(1, 10):
        k = 2 * i
        if m.w(TYPE + k) >= 12 or c([0, 0, 1]):
            m.sw(TYPE + k, c([0, 12, 12, 12, 13, 14]))
        m.sw(SIDE + k, c([0, 2] if calm else [0, 1, 1, 2]))
        m.sw(STATE + k, c([0] * 6 + [1, 9]))
        m.sw(v.KNOWN + k, c([0, 1, 1, 1]))
        m.sw(v.ORDER + k, c([0, 1, 5, 5, 10, 10, 3]))
        m.sw(v.MODE + k, c([0, 4, 8, 10, 10, 11, -1]))
        m.sw(v.PILOT + k, c([0, 1, 2, 3, 4, 5, 6, 7]))
        m.sw(v.KIND + k, c([0x30, 0x32, 0x39, 0x3A, 0x3C]))
        m.sb(ai.TARGET + i, c([-1, 0, 0, 1, rnd.randint(1, 9)]))
        m.sw(v.NAME + k, c(NAMES))
        m.sw(0x6E6E + k, c([0, 3, 5, 6]))
        m.sb(0x6E8C + i, c([-1, 0, 2, 5]))
        m.sb(0x4B3C + i, rnd.randint(0, 3))
    m.sw(v.HOME, c([0, 0, 1, 5]))
    m.sw(0xC1B0, c([0, 2, 3]))
    m.sb(v.CLEARED, c([0, 0, 1]))
    m.sw(0xBE, c([0, 1, 1]))
    m.sw(v.WINGMAN, c([-1, 1, 1, rnd.randint(1, 9)]))
    if m.w(v.WINGMAN) != -1 and m.w(f.SIDE + 2 * m.w(v.WINGMAN)) == 1:
        m.sw(f.SIDE + 2 * m.w(v.WINGMAN), 0)                # (never an enemy : his options and the 3 taunts would make 8, past
                                                            #  the tables of 7 options, C3A6 and C2D7)
    m.sb(ai.TARGET, c([-1, 1, 2, rnd.randint(1, 9), rnd.randint(1, 9)]))
    m.sb(v.EVENT, c([-1, -1, -1, 3]))
    m.sw(v.EVENT_ASKED, c([0, 0, 1]))
    m.sw(0x717C, c([-1, -1, -150, 0]))
    m.sw(0x717A, c([0, 1]))
    m.sw(0x7180, rnd.randint(0, 5))
    m.sw(0x717E, rnd.randint(0, 6))
    m.sb(v.SILENCE, c([0, 0, 1]))
    m.sw(v.TAUNT, c([0x14, 0x15, 0x17, 0x1A]))
    m.sw(0xC552, c([-1, -1, 2, 5]))
    m.sw(0xC53C, c([0x17, 0x1A]))
    m.sb(0xCC88, c([0, 0, 1]))
    m.sb(v.STATE, c([0, 1, 1, 2, 2]))
    m.sb(v.RECIPIENT, rnd.randint(1, 9))
    m.sw(v.VALID, c([0, 1]))
    n = rnd.randint(0, 7)
    m.sw(v.COUNT, n)
    for k in range(7):
        m.sw(v.TEXTS + 2 * k, c([0, 0x7BD0, 0x4001]))
        m.sb(v.VALUES + k, c([-1, 0, 1, 2, 3, 9]))
    for k in range(32):                                     # (COMMUNIC.YOU : loaded)
        m.sw(v.MESSAGES + 4 * k, v.FAKE + k)
        m.sw(v.MESSAGES + 4 * k + 2, r.DSEG)
    for s in (0, 1):
        m.sb(r.SLOT_N + s, 0)
        m.sw(r.SLOT + 8 * s, c([0, 1, 2]) if s == 0 else c([0, 3, 4, 4, 5]))
    if c([0, 1]):
        m.sb(r.SLOT_N + 1, 1)
        m.sw(r.SLOT + 8 + 2, c([4, 4, 3]))
    m.sw(r.LINE_TIME, c([0, 0, 0, 5]))
    m.sw(VIEW, c([0] * 6 + [1]))
    m.sw(0x9389, c([0] * 8 + [1]))
    for k in range(9):
        m.sb(f.DAMAGE + k, c([0, 0, 0, 2, 4]))
    m.sb(0x44E1, rnd.randint(0, 6))                        # the navigation points : kinds, flags, pilots
    for k in range(8):
        a = 0x44F0 + 26 * k
        m.sw(a, c([0, 1, 2, 2, 4, -1]) if k < m.b(0x44E1) else -1)
        m.sb(a + 2, rnd.randint(0, 7))
        m.sb(a + 4, rnd.randint(0, 7))
    for p in range(8):
        m.sw(0x75CE + 60 * p + 0x1B, c([0, 6, 7, 9]))
        m.sb(0x75CE + 60 * p + 0x37, rnd.randint(0, 3))
    m.sw(0xC1AE, rnd.randint(0, 2))
    m.sl(0xABBA, rnd.getrandbits(32))


def navigation(m, rnd):
    """Key A : screen 1 to the navigation (0xd694(1, 5)) from another mode (the original's key only calls it then)."""
    if r.slot(m, 1) == 5:
        m.sw(r.SLOT + 8 + 2 * m.b(r.SLOT_N + 1), rnd.choice([0, 3, 4]))
    if r.slot(m, 0) == 2:                                   # (the damage screen, 0x29dfa : left out of instruments.py)
        m.sw(r.SLOT + 2 * m.b(r.SLOT_N), 1)
    m.sw(r.SLOT_SHOWN, r.slot(m, 0))                       # (screen 0 drawn as it is : as after any image of a flight)
    return [1, 5]


FUNCTIONS = {
    "recipient": (0x2A681, lambda m, rnd: [], lambda m, a: v.menu_recipient(m)),
    "message": (0x2A7C5, lambda m, rnd: [], lambda m, a: v.menu_message(m)),
    "refresh": (0x2AA88, lambda m, rnd: [], lambda m, a: v.refresh(m)),
    "open": (0x2AABA, lambda m, rnd: [], lambda m, a: v.open_menu(m)),
    "choose": (0x2AB66, lambda m, rnd: [rnd.randint(0, max(0, m.w(v.COUNT) - 1))], lambda m, a: v.choose(m, a[0])),
    "send": (0x2B363, lambda m, rnd: [0, rnd.randint(1, 9), rnd.choice(list(range(1, 14)) + list(range(20, 32)))],
             lambda m, a: v.send(m, *a)),
    "objectives": (0x2B040, lambda m, rnd: [], lambda m, a: v.objectives(m)),
    "granted": (0x2B271, lambda m, rnd: [], lambda m, a: v.granted(m)),
    "free": (0x2B1DC, lambda m, rnd: [rnd.randint(1, 9)], lambda m, a: v.wingman_free(m, a[0])),
    "navigation": (0xD694, lambda m, rnd: navigation(m, rnd), lambda m, a: v.screen_mode(m, 1, 5)),
    "can rtb": (0x2B2F2, lambda m, rnd: [rnd.randint(1, 9), rnd.randint(0, 6)], lambda m, a: v.can_rtb(m, *a)),
}
RESULT = {"granted", "free", "can rtb"}


def functions(o, n, rnd, rep, only=None):
    d0 = o.b.dgroup()
    seed = rnd.random()
    o.call(0x2A613, [])                                     # (the overlays in memory : their inner functions found)
    o.call(0x2B363, [0, 1, 0])
    for turn in range(n):
        for name, (off, args, model) in FUNCTIONS.items():
            if only and name != only:
                continue
            rnd = random.Random(f"{seed} {turn} {name}")
            m = f.Mem(d0, t.TABLES)
            state(m, rnd)
            a = args(m, rnd)
            nine = a[2] == 9 if name == "send" else name == "choose" and m.b(v.VALUES + a[0]) == 9
            if nine and m.b(v.EVENT) != -1 and m.w(v.EVENT_ASKED):
                m.sw(v.EVENT_ASKED, 0)                       # (the scene engine : not modelled)
            before = bytes(m.d)
            try:
                res, got = o.call(off, [x & 0xFFFF for x in a], before)
            except AssertionError as e:
                rep.note(name + " (original)", False, (a, str(e)))
                continue
            w.asked.clear()
            ai.asked.clear()
            out = model(m, a)
            g = gaps(got, m.d, SOUND + CLOCK + DRAWN + o.stack(len(a)))
            ok = not g and (name not in RESULT or bool(res & 0xFFFF) == bool(out))
            rep.note(name, ok, (a, res & 0xFFFF, out, [(f"{x:04x}", before[x], "->", got[x], "model", m.d[x]) for x in g[:12]]))
            rep.sounds(name, o, m, a)


def flight(o, nsteps, rnd, rep):
    """The original flies the first mission ; the player presses C, the digits, T, L at random (the Caernarvon targeted and locked
    now and then, a kill, the screens damaged) : at each C or digit key (0x6721, 0x681b) the model takes the key on the state the
    original had, the whole data segment compared where the original's handler ends (0x69ec)."""
    b, mu = o.b, o.b.mu
    s = {"m": None, "n": 0, "landed": 0, "cleared": 0}

    def begin(mu, address, size, _):
        m = f.Mem(b.dgroup(), t.TABLES)
        m.k, m.new = m.b(f.KEY) & 0xFF, b.r("si")
        s["m"], s["before"], s["sp"] = m, bytes(m.d), b.r("sp")

    def end(mu, address, size, _):
        m = s.pop("m", None)
        s["m"] = None
        if m is None:
            return
        w.asked.clear()
        ai.asked.clear()
        got = b.dgroup()
        g_ = f.Mem(got, t.TABLES)
        v.load = lambda m_, k: (g_.w(v.MESSAGES + 4 * k), g_.w(v.MESSAGES + 4 * k + 2))   # (the heap : the original's)
        v.key(m, m.k, m.new)
        s["n"] += 1
        s["cleared"] |= got[v.CLEARED]
        g = gaps(got, m.d, SOUND + CLOCK + DRAWN + HEAP + [(0xD100, 0xD200),
                 (min(0xFE00, (s["sp"] - 0x400) & 0xFFFE), 0x10000)])      # (the stack under the handler : SS = DS ; a deeper
                                                                            #  chain, a message sent, reaches FDF4)
        rep.note(f"key {m.k:02x}", not g, (s["n"], [(f"{x:04x}", s["before"][x], "->", got[x], "model", m.d[x]) for x in g[:12]]))
    for off, h in ((0x6721, begin), (0x681B, begin), (0x69EC, end)):
        mu.hook_add(UC_HOOK_CODE, h, None, o.lin(off), o.lin(off))
    t0 = b.ticks
    keys = ["c", "c", "1", "2", "3", "4", "t", "l"]
    plan = []
    while s["n"] < nsteps and b.ticks < t0 + 40 * nsteps and b.done is None:
        if b.ticks % 13 == 0 and plan:
            b.press(plan.pop(0), 6)
        elif b.ticks % 13 == 0 and rnd.random() < 0.2:      # the real sequence : the Caernarvon locked, C, it, Request Landing
            mu.mem_write(o.ds + ai.TARGET, b"\2")
            mu.mem_write(o.ds + 0x46D8, b"\1\0")
            mu.mem_write(o.ds + 0xCC88, bytes([rnd.choice([0, 1])]))
            plan = ["c", "2", "1"]
        elif b.ticks % 13 == 0:
            r_ = rnd.random()
            if r_ < 0.1:
                mu.mem_write(o.ds + ai.TARGET, bytes([rnd.choice([1, 2, 2])]))
                mu.mem_write(o.ds + 0x46D8, b"\1\0")
            elif r_ < 0.15:
                mu.mem_write(o.ds + 0xCC88, b"\1")
            elif r_ < 0.18:
                mu.mem_write(o.ds + f.DAMAGE + rnd.choice([3, 4]), bytes([rnd.choice([0, 2, 4])]))
            b.press(rnd.choice(keys), rnd.randint(4, 12))
        b.tick()
    print(f"({s['n']} keys, landing cleared : {s['cleared']})")


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v_ for k, v_ in ((1, 100), (2, 1))]
    rnd = random.Random(seed)
    loop.flames_of = None
    o, rep = t.start(), Report()
    o.listen()
    functions(o, n, rnd, rep, *sys.argv[3:4])
    wrong = rep.show("1) VID-COM, random states")
    if not sys.argv[3:4]:
        rep = Report()
        flight(o, n, rnd, rep)
        wrong += rep.show("2) the keys in the flight")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
