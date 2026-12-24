#!/usr/bin/env python3
# Checks the messages of the screens (radio.py : say_weapons, say_centre, field_tick, blank ; weapons.py : player_damage, mend) against
# the original run in the bench, at the start of the first mission : each function called on random states of the two fields (text or
# not, colours, blinks left, the 60 Hz clock, the view, the screens' modes), the WHOLE data segment compared after the call, except
# what only the drawing writes (the text drawer's state, the pens of the screens). 0 gap expected.
# Usage : test_messages.py [N [SEED [FUNCTION]]]
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import flight as f
import loop
import radio as r
import weapons as w
import test_weapons as t
from loop import VIEW
from test_flight import Report, gaps, SOUND, CLOCK

DRAWN = [(0xA83A, 0xA869), (0xB426, 0xB42A), (0xB448, 0xB44C), (0x46C1, 0x46C3)]   # (0x15626's state ; the pens ; to draw again)
TEXTS = [0x7D1C, 0x7D2D, 0x7D44, 0x7D56, 0x7D61]


def state(m, rnd):
    """Random state of the two fields."""
    c = rnd.choice
    m.sw(VIEW, c([0, 0, 0, 1]))
    m.sl(r.CLOCK, rnd.randint(0, 1 << 20))
    for s in (0, 1):
        m.sb(r.SLOT_N + s, 0)
        m.sw(r.SLOT + 8 * s, c([0, 1, 1, 2] if s == 0 else [0, 3, 5, 5, r.FACE_MODE]))
        a = r.FIELD + 15 * s
        if c([0, 1, 1]):
            text = c(TEXTS)
            if s == 0:
                t_ = r.cstr(m, text)
                m.d[r.FIELD_TEXT:r.FIELD_TEXT + len(t_) + 1] = t_ + b"\0"
                text = r.FIELD_TEXT
            colour = c([0x47, 0x2A, 15])
            m.sw(a, 0xB424 if s == 0 else 0xB446)
            m.sw(a + 2, m.w(0xB45C if s == 0 else 0xB470))
            m.sw(a + 4, m16(m.w(0xB462 if s == 0 else 0xB476) - 6))
            m.sw(a + 6, colour)
            m.sw(a + 8, c([colour, m.b(r.BLACK) & 0xFF]))
            m.sb(a + 0xA, c([0, 1, 2, 3, 5, 8, -1]))
            m.sw(a + 0xB, text)
            m.sw(a + 0xD, r.DSEG)
        else:
            m.sl(a + 0xB, 0)
            m.sb(a + 0xA, c([0, 0, 3]))
    for k in range(9):
        m.sb(f.DAMAGE + k, rnd.randint(0, 4))


def m16(x):
    return f.m16(x)


FUNCTIONS = {
    "say weapons": (0x9C15, lambda m, rnd: [rnd.choice(TEXTS), r.DSEG, rnd.choice([0x47, 0x2A]), rnd.choice([3, 5, 8, -1])],
                    lambda m, a: r.say_weapons(m, r.cstr(m, a[0]), a[2], a[3])),
    "say centre": (0x92DE, lambda m, rnd: [rnd.choice(TEXTS), r.DSEG, rnd.choice([0x47, 0x2A]), rnd.choice([3, 8])],
                   lambda m, a: r.say_centre(m, a[0], a[2], a[3])),
    "tick": (0x92AF, lambda m, rnd: [r.FIELD + 15 * rnd.randint(0, 1)], lambda m, a: r.field_tick(m, a[0])),
    "blank": (0x91C4, lambda m, rnd: [r.FIELD + 15 * rnd.randint(0, 1)], lambda m, a: r.blank(m, (a[0] - r.FIELD) // 15)),
    "damage": (0x9C63, lambda m, rnd: [rnd.randint(0, 8), rnd.randint(1, 2), rnd.randint(2, 4)],
               lambda m, a: w.player_damage(m, *a)),
    "mend": (0x2D9E2, lambda m, rnd: [rnd.randint(0, 2), rnd.randint(0, 8)], lambda m, a: w.mend(m, *a)),
}


def functions(o, n, rnd, rep, only=None):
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
            if name in ("say weapons", "say centre"):
                a[2] &= 0xFF
            before = bytes(m.d)
            try:
                got = o.call(off, [x & 0xFFFF for x in a], before)[1]
            except AssertionError as e:
                rep.note(name + " (original)", False, (a, str(e)))
                continue
            w.asked.clear()
            model(m, a)
            g = gaps(got, m.d, SOUND + CLOCK + DRAWN + o.stack(len(a)))
            rep.note(name, not g, (a, [(f"{x:04x}", before[x], "->", got[x], "model", m.d[x]) for x in g[:12]]))


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 100), (2, 1))]
    rnd = random.Random(seed)
    loop.flames_of = None
    o, rep = t.start(), Report()
    t.take_out(o, 0x9BCE)                                   # (the interference of the screens, the comms damaged : left out)
    functions(o, n, rnd, rep, *sys.argv[3:4])
    wrong = rep.show("messages of the screens, random states")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
