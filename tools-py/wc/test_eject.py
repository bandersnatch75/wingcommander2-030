#!/usr/bin/env python3
# Checks the ejections (eject.py) against the original run in the bench, from the start of the first mission, on random battles
# (test_weapons.battle) : a wingman ejecting (0x46890), the end of a ship whose pilot may eject (0x2e530), his pod (0x4693d), the
# end of the ejecting ship's life (0x48e4b : the pod made), the keys with E just pressed (0x6658 : Ctrl+E, the ejection system
# damaged or not). The data segment compared after each call (test_weapons.gaps), and the sounds asked.
# Usage : test_eject.py [N [SEED [FUNCTION]]]
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import loop  # noqa (first : the order of the imports)
import eject
import flight as f
import weapons as w
import test_weapons as t
from test_flight import Report

POD_IMAGES = f.CLASSES + f.RECORD * 0x2C + 0xEB


def friend(m, rnd, may=1):
    """A fighter of the first 10, not of side 1, his pilot able to eject (may : 7170 set) ; the pod's images loaded."""
    c = [i for i in range(1, 10) if m.w(f.TYPE + 2 * i) == 12]
    if not c:
        w.create(m, 1, 0, rnd.randint(0, 9))
        c = [1]
    i = rnd.choice(c)
    m.sw(f.SIDE + 2 * i, rnd.choice([0, 0, 2]))
    m.sb(0x7170 + i, may)
    m.sw(0x6E1E + 2 * i, rnd.randint(0, 9))
    m.sl(POD_IMAGES, 0x2C)
    if rnd.random() < 0.5:                                  # (he is in the wing)
        j = rnd.randint(0, 7)
        m.sw(0xC1B6 + 2 * j, m.w(0x6E1E + 2 * i))
        if rnd.random() < 0.5:
            m.sw(w.WINGMAN, i)
    return i


def ending(m, rnd):
    """A wingman who ejected, his ship at the end of its life (SPIN 0 next) : 9180 set, CDAA = him."""
    i = friend(m, rnd)
    eject.wingman(m, i)
    m.sounds.clear()                                        # (asked before the call : not its)
    m.sw(w.SPIN + 2 * i, 1)
    m.sw(0xB0, rnd.choice([0, 0, 0, 1]))
    return []


def keys(m, rnd):
    m.sb(f.KEY, 0x12)
    m.sb(f.PREVIOUS, rnd.choice([0x80, 0x80, 0x12]))
    m.sw(f.SHIFTS, rnd.choice([0x2800, 0x2800, 0x2800, 0, 0x300, 0x60]))
    m.sb(eject.SYSTEM, rnd.choice([0, 0, 0, 1, 2, 3, 4]))
    m.sw(loop.VIEW, 0)
    m.sw(0xB0, 0)
    return []


FUNCTIONS = {
    "eject, wingman": (0x46890, lambda m, r: [friend(m, r)], lambda m, a: eject.wingman(m, a[0])),
    "destroy, may eject": (0x2E530, lambda m, r: [friend(m, r, r.choice([0, 1, 1])), t.thing(m, r) if r.random() < 0.9 else -1],
                           lambda m, a: w.destroy(m, *a)),
    "pod": (0x4693D, lambda m, r: [friend(m, r)], lambda m, a: eject.pod(m, a[0])),
    "timers, ejected": (0x48E4B, ending, lambda m, a: w.timers(m)),
    "keys, E": (0x6658, keys, lambda m, a: loop.keys(m, [])),
}


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 30), (2, 1))]
    import start_state
    loop.flames_of = start_state.flame_tables()
    w.pilot = w.buoy = w.tail_turret = w.no_pilot
    t.FUNCTIONS = FUNCTIONS
    t.COCKPIT = t.COCKPIT + [(0xA33A, 0xA33C), (0xA354, 0xA356)]   # (the keyboard driver's poll, 0x6658 : the bench's)
    rep = Report()
    t.functions(t.start(), n, random.Random(seed), rep, *sys.argv[3:4])
    wrong = rep.show("ejections")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
