#!/usr/bin/env python3
# Checks the model of the flight loop (loop.py) against the original code run in the bench, in the first flight of the
# campaign (scripts/mission1.txt) :
#  1) the functions (timers, camera, projection, scenery...) called on random states : the WHOLE data segment after the
#     call is compared ;
#  2) a free flight : the other ships taken out, keys pressed at random : the keyboard's events, then the model flies ALONE
#     from the first step (never put back on the original) : objects, camera, screen positions, stick, random
#     generator compared at each step (the other generator, 0B12, also used by the radio, is read at each step) ;
#  3) the flight with all its ships : the engine flames of each image made again by the model, from the original's state.
# 0 gap expected. Usage : test_loop.py [N_RANDOM [STEPS [SEED]]]
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
import flight as f
import loop
import start_state
import weapons
import instruments
import sounds
from test_flight import Original, Report, RETURN, SOUND, TABLES, gaps, what, classes, SCRIPT, wc2_range
from test_flight_shake import shake
from unicorn import UC_HOOK_CODE

FUNCTIONS = {"timers": (0x48E4B, 0, lambda m, a: weapons.timers(m)),
             "camera": (0x47A0E, 0, lambda m, a: loop.camera(m)),
             "projection": (0xF857, 0, lambda m, a: loop.projection(m)),
             "scenery": (0x48B27, 0, lambda m, a: loop.scenery(m)),
             "scenery, start": (0x48A2C, 0, lambda m, a: loop.scenery_start(m)),
             "flames": (0x2FA32, 0, lambda m, a: loop.flames(m)),
             "objects attached": (0x2FC65, 0, lambda m, a: loop.place_attached(m)),
             "shields": (0x2FEE8, 1, lambda m, a: loop.shields(m, a[0])),
             "energy": (0x2FFB4, 1, lambda m, a: loop.energy(m, a[0])),
             "engine heard": (0x8388, 0, lambda m, a: sounds.director(m)),
             "shield alarm": (0x9649, 0, lambda m, a: instruments.shield_alarm(m))}
STUB = RETURN + 16                                          # mov ax, 1 ; retf : drawing functions of the driver


def noisy(m, name, rnd):
    """What these two look at."""
    m.sw(0x714, 0)                                          # (no music)
    for a in range(0xDED2, 0xDF22, 4):
        m.sw(a, STUB & 15)
        m.sw(a + 2, STUB >> 4)
    if name == "shield alarm":
        m.sw(0x8F5, 1)
        m.sb(instruments.LIGHTS + 3, 0)
        m.sw(instruments.SHIELD, rnd.randint(0, 8))
        m.sw(instruments.SHIELD + 2, rnd.randint(0, 8))
        m.sw(0x6306, rnd.choice([0, 5, 16, 30]))
        m.sw(0x8F7, rnd.choice([0, 0, 1]))
        m.sl(f.ALARM, rnd.choice([0, f.HANDLE]))
        return
    m.sw(sounds.PASSING, rnd.randint(-1, 9))
    m.sw(sounds.WAIT, rnd.choice([1, 1, 3]))
    m.sw(0x7D52, rnd.choice([0, 0, 1]))
    for i in range(10):                                     # (near, and fast)
        m.sw(loop.SCREEN_X + 2 * i, rnd.choice([loop.HIDDEN, 0, 5]))
        m.sw(loop.DEPTH + 2 * i, rnd.choice([100, 1200, 1270, 3000, -5]))
        v = [rnd.randint(-900 << 8, 900 << 8) for _ in range(3)]
        m.svec(f.POS + 12 * i, loop.add(m.vec(f.POS + 12 * loop.CAM), v))
        m.svec(f.SPEED + 12 * i, [-x // rnd.randint(5, 40) + rnd.randint(-2000, 2000) for x in v])


def random_state(m, rnd, ships):
    """Every object around the camera, at all distances ; types drawn by the rendering."""
    cam = [rnd.randint(-2**24, 2**24) for _ in range(3)]
    for i in list(range(10)) + [loop.CAM]:
        shake(m, i, rnd, ships)
    m.svec(f.POS, cam)
    m.sw(loop.VIEW, rnd.randint(0, 3))
    m.sw(0xBA, rnd.choice([0, 0, 3]))
    loop.camera(m)
    if rnd.random() < 0.3:                                  # (a camera anywhere : elevations up to +-90 degrees)
        for a in (f.RIGHT, f.TOP, f.FRONT):
            m.svec(a + 12 * loop.CAM, m.vec(a + 12 * 5))
    cam = m.vec(f.POS + 12 * loop.CAM)
    front = m.vec(f.FRONT + 12 * loop.CAM)
    for i in range(loop.NVIEW):
        k = 2 * i
        t = rnd.choice([0, 2, 3, 4, 7, 5, 8, 11, 12, 12, 14]) if i < 40 else rnd.choice([2, 4, 4, 9, 0, 0x15])
        m.sw(f.TYPE + k, t)
        m.sb(f.CLASS + i, rnd.choice(ships))
        d = rnd.choice([rnd.randint(0, 300), rnd.randint(100, 2000), rnd.randint(1000, 30000)]) << 8
        p = [f.fmul(c, d) + rnd.randint(-d, d) for c in front]
        m.svec(f.POS + 12 * i, p if t in (2, 3) else loop.add(p, cam))
        if i >= 10:
            for a in (f.RIGHT, f.TOP, f.FRONT):
                m.svec(a + 12 * i, m.vec(a + 12 * rnd.randint(0, 9)))
        m.sw(loop.RADIUS + k, rnd.choice([0, 1, 20, 120, 1000]))
        m.sw(loop.SIZE + k, rnd.choice([256, 768, 2421, 0xF000]))
        m.sw(loop.SCALE + k, rnd.choice([0xFF, 0xFF, 0x100, 0]))
        m.sw(loop.ANGLE + k, rnd.randint(0, 359))
        m.sw(loop.SCREEN_X + k, rnd.choice([0, loop.HIDDEN]))
        m.sw(f.W641E + k, rnd.choice([0x30, 12, 0x14, 0x33, 0x3B]) if t >= 11 else 0x2E)
        m.sw(f.SPIN + k, rnd.randint(-1, 5))
    for i in range(10):
        m.sw(0x70A8 + 2 * i, rnd.choice([0, 0, 0, 1]))
        m.sw(0x70D0 + 2 * i, rnd.randint(0, 0x18))
        for a in (0xC9DA, 0x7152, 0xC9B2, 0xC406, 0xCD6C + 4 * i, 0xCD6E + 4 * i, 0xCD70 + 4 * i, 0x70BC, 0x70F8):
            m.sw(a + 2 * i, rnd.choice([0, -1, 1, 2, 30]))
        for a in (0x6680, 0x6682, 0x6658, 0x665A):
            m.sw(a + 4 * i, rnd.randint(0, 40))
        m.sw(0x66F8 + 2 * i, rnd.choice([100, 99, 98, 50, -4, -5, -6, -20]))
        m.sw(f.record(m, i) + 0x20, rnd.randint(1, 4))
    m.sb(0x468E, rnd.choice([0, 0, 1, 3]))
    m.sw(loop.NEAR, rnd.choice([10, 120, 120, 1000]))
    m.sw(0x8FCB, 0)
    if m.w(loop.VIEW):
        m.sw(loop.NAV, -1)                                  # (the original gives the cross back outside the front view)
    else:
        m.sw(f.TYPE + 2 * m.w(loop.NAV), 3)
        m.sb(loop.POINT, 0)
        if rnd.random() < 0.5:
            m.svec(loop.POINTS, m.vec(f.POS + 12 * 20))
    m.sw(0x440C, 0)


def random_flames(m, rnd, ships, attached):
    """Ships of the flight, seen at random scales, engines as they come ; attached : objects of type 7 already there."""
    d = start_state.state()
    for i in range(10):
        k = 2 * i
        big = rnd.random() < 0.2
        m.sw(f.TYPE + k, rnd.choice([13, 14]) if big else rnd.choice([12, 12, 12, 11, 8, 0]))
        m.sb(f.CLASS + i, 1 if big else 0)
        m.d[0x6536 + 4 * i:0x653A + 4 * i] = d[0x14BC + 243 * big + 0x2E:0x14BC + 243 * big + 0x32]
        m.sw(f.W641E + k, rnd.choice([0x30, 0x30, 0x30, 0x14, 0x33]))
        m.sw(f.STATE + k, rnd.choice([-1, -1, 0, 1, 1, 5, 9, 3]))
        m.sl(f.SETPOINT + 4 * i, rnd.choice([0, 0x1400, 0x3200, -5]))
        m.sw(loop.SCREEN_X + k, rnd.choice([loop.HIDDEN, rnd.randint(-160, 160), rnd.randint(-160, 160)]))
        m.sw(loop.SCREEN_Y + k, rnd.randint(-100, 100))
        m.sw(loop.DEPTH + k, rnd.choice([0xFFFE, rnd.randint(0, 0x7FFF)]))
        m.sw(loop.SCALE + k, rnd.choice([0, 5, 0x2000, rnd.randint(0, 0x400)]))
        m.sw(loop.ANGLE + k, rnd.randint(0, 359))
        m.sw(loop.MIRROR + k, rnd.choice([0, 0x10, 0x20, 0x30]))
        m.sw(loop.IMAGE + k, rnd.randint(0, 36))
        m.sw(loop.LOADED + k, rnd.randint(0, 36))
        m.sb(f.DRAW + i, rnd.choice([0, 2, 3]))
    m.sw(0x7D52, rnd.choice([0, 0, 1]))
    few = rnd.random() < 0.2                                # (not enough free objects)
    for i in range(10, loop.NVIEW):
        m.sw(f.TYPE + 2 * i, 3 if few and rnd.random() < 0.95 or rnd.random() < 0.2 else 0)
    for i in range(10, 60) if attached else ():
        k = 2 * i
        m.sw(f.TYPE + k, rnd.choice([0, 7, 7, 7]))
        m.sw(f.W641E + k, rnd.choice([0xC, 0x2B, 0x2B, 0x3E, 0x3F, 0x10]))
        m.sb(loop.OWNER + i, rnd.randint(0, 9))
        m.sw(loop.SCREEN_X + k, rnd.randint(-60, 60))
        m.sw(loop.SCREEN_Y + k, rnd.randint(-60, 60))
        m.sw(loop.DEPTH + k, rnd.randint(-1, 1))
        m.sw(loop.SIZE + k, rnd.randint(0, 500))


def random_old_flames(m, rnd):
    """Flames of the image before, also pointed at."""
    for i in range(10, loop.NVIEW):
        if rnd.random() < 0.3:
            m.sw(f.TYPE + 2 * i, 7)
            m.sw(f.W641E + 2 * i, rnd.choice([0x2B, 0x2B, 0xC, 0x3E]))
            m.sb(0x44CD + rnd.randint(0, 19), i)
            m.sw(rnd.choice([loop.NAV, 0x468B]), i) if rnd.random() < 0.2 else None


def functions(o, n, rnd, rep):
    o.listen()
    o.b.mu.mem_write(STUB, b"\xB8\x01\x00\xCB")
    d0 = o.b.dgroup()
    ships = classes(d0)
    for _ in range(n):
        for name, (off, nargs, model) in FUNCTIONS.items():
            m = f.Mem(d0, TABLES)
            random_state(m, rnd, ships)
            a = [rnd.randint(0, 9)][:nargs]
            if name == "projection":
                g = f.Mem(m.d, TABLES)                      # (images of the big ships already in memory)
                model(g, a)
                for i in range(loop.NVIEW):
                    m.sw(loop.LOADED + 2 * i, g.w(loop.LOADED + 2 * i))
            elif name == "timers":                          # (types 12 to 14, none ending)
                for i in range(loop.NVIEW):
                    m.sw(f.TYPE + 2 * i, rnd.choice([12, 14]) if i < 10 else 0)
                    m.sw(f.SPIN + 2 * i, rnd.choice([-1, 5]))
                    m.sw(f.STATE + 2 * i, rnd.randint(-1, 4)) if i < 10 else None
                    m.sw(0x7012 + 2 * i, 0) if i < 10 else None
                    m.sw(0x5F32 + 2 * i, 0x300)
                random_old_flames(m, rnd)
            elif name in ("flames", "objects attached"):
                random_flames(m, rnd, ships, name != "flames")
            elif name == "energy":
                m.sw(0x7D52, 0)
            elif name in ("engine heard", "shield alarm"):
                noisy(m, name, rnd)
            before = bytes(m.d)
            got = o.call(off, a, before)[1]
            model(m, a)
            g = gaps(got, m.d, SOUND + o.stack(nargs) + ([(0xBD6E, 0xBD76)] if name == "shield alarm" else []))    # (box of its drawing)
            rep.note(name, not g, what(before, got, m.d, g, a))
            rep.sounds(name, o, m, a)


FLIGHT_WORDS = [f.TYPE, f.PITCH, f.YAW, f.ROLL, loop.SCREEN_X, loop.SCREEN_Y, loop.DEPTH, loop.IMAGE, loop.ANGLE]
ALONE = [x for x in range(loop.NVIEW) if not 1 <= x < 10] + [loop.CAM]
KEYS = {"up": 0x48, "down": 0x50, "left": 0x4B, "right": 0x4D, ".": 0x34, ",": 0x33, "+": 0x0D, "-": 0x0C, "tab": 0x0F,
        "backspace": 0x0E, "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E}


def compare(got, m):
    """Fields of the free flight that differ."""
    bad = []
    g = f.Mem(got, TABLES)
    for a in (f.STICK_P, f.STICK_Y, f.STICK_R, loop.STEPS, loop.VIEW, loop.NEAR, f.STATE, f.TIMER, 0x66F8,
               0x6680, 0x6682, 0xCCAC):
        if g.w(a) != m.w(a):
            bad.append((f"{a:04x}", g.w(a), m.w(a)))
    for a in (f.KEY, f.PREVIOUS, f.DRAW):
        if g.b(a) != m.b(a):
            bad.append((f"{a:04x}", g.b(a), m.b(a)))
    for a in (f.RANDOM3, f.SETPOINT, f.FUEL):
        if g.l(a) != m.l(a):
            bad.append((f"{a:04x}", g.l(a), m.l(a)))
    for i in ALONE:
        for a in FLIGHT_WORDS:
            if i != loop.CAM or a in (f.PITCH, f.YAW, f.ROLL):
                if (i != m.w(loop.NAV) or g.w(loop.NAV) == i and m.w(loop.VIEW) == 0) and g.w(a + 2 * i) != m.w(a + 2 * i):
                    bad.append((f"{a:04x}+{i}", g.w(a + 2 * i), m.w(a + 2 * i)))
        for a in (f.POS, f.SPEED, f.RIGHT, f.TOP, f.FRONT):
            if i != m.w(loop.NAV) and g.vec(a + 12 * i) != m.vec(a + 12 * i):
                bad.append((f"{a:04x}+{i}", g.vec(a + 12 * i), m.vec(a + 12 * i)))
    return bad


def free_flight(o, nsteps, rnd, rep):
    b, mu = o.b, o.b.mu
    m = f.Mem(b.dgroup(), TABLES)
    for i in range(1, 10):                                  # the other ships out
        mu.mem_write(o.dsa(f.TYPE + 2 * i), b"\0\0")
        mu.mem_write(o.dsa(f.STATE + 2 * i), b"\xff\xff")
    board, got_events, s = loop.Keyboard(), [], {"m": None, "n": 0, "held": {}}

    def begin(mu, address, size, _):                        # entry of the keys : end of the previous step
        d = b.dgroup()
        if s["m"] is None:
            s["m"] = f.Mem(d, TABLES)
        else:
            s["n"] += 1
            bad = compare(d, s["m"])
            rep.note("state after a step, the model flying alone", not bad, (s["n"], bad[:6]))
        s["m"].d[f.RANDOM:f.RANDOM + 4] = d[f.RANDOM:f.RANDOM + 4]     # (the radio draws from it after the image, 0xd590)
        got_events.clear()

    def event(mu, address, size, _):
        if b.r("ax"):
            at = b.r("ss") * 16 + b.r("bp") - 0x1C
            t, _, code = struct.unpack("<3H", mu.mem_read(at, 6))
            got_events.append((t, code))

    def flown(mu, address, size, _):                        # after the events : the model's whole step
        ev = list(got_events)
        taps = [k for t, k in ev if t == 5 and k not in s["held"]]
        for t, k in ev:
            if t == 4:
                s["held"][k] = 1
            elif t == 5:
                s["held"].pop(k, None)
        mine = board.step(set(s["held"]), taps)
        rep.note("events of the keyboard, from the keys held", mine == ev, (b.step, ev, mine))
        x = s["m"]
        x.sw(f.SHIFTS, struct.unpack("<H", mu.mem_read(o.dsa(f.SHIFTS), 2))[0])
        loop.keys(x, ev)
        loop.step(x)
        loop.image(x)
    for off, h in ((0x6658, begin), (0x659F, event), (0x667D, flown)):
        mu.hook_add(UC_HOOK_CODE, h, None, o.lin(off), o.lin(off))
    names = list(KEYS)
    t0 = b.ticks
    while s["n"] < nsteps and b.ticks < t0 + 8 * nsteps + 200 and b.done is None:
        if b.ticks % 17 == 0:
            if rnd.random() < 0.15:
                b.press("shift", 30)
            b.press(rnd.choice(names), rnd.randint(4, 40))
        b.tick()
    b.scrn()[0].save(bench.ROOT / "shots/test_loop_end.png")


def real_flames(o, nsteps, rnd, rep):
    """The first flight with all its ships : the original flies, the model makes the flames of each image again."""
    b, mu, s = o.b, o.b.mu, {"m": None, "n": 0, "seen": 0}

    def begin(mu, address, size, _):
        s["m"] = f.Mem(b.dgroup(), TABLES)

    def end(mu, address, size, _):
        if s["m"] is None:
            return
        m, d = s["m"], b.dgroup()
        s["m"], s["n"] = None, s["n"] + 1
        loop.flames(m)
        loop.place_attached(m)
        s["seen"] += sum(m.w(f.TYPE + 2 * i) == 7 for i in range(10, loop.NVIEW))
        g = gaps(d, m.d, SOUND + [(0xD100, 0xD200)] + wc2_range(0xFE00, 0x10000))   # (timer and keyboard interrupts, the
                                                                                     #  executable's stack in WC2's layout)
        rep.note("flames of each image, all the ships there", not g, what(d, d, m.d, g, []))
    for off, h in ((0x2FA32, begin), (0x101E1, end)):
        mu.hook_add(UC_HOOK_CODE, h, None, o.lin(off), o.lin(off))
    t0 = b.ticks
    while s["n"] < nsteps and b.ticks < t0 + 8 * nsteps + 200 and b.done is None:
        if b.ticks % 23 == 0:
            b.press(rnd.choice(["up", "down", "left", "right", "tab", "-", "f1", "f1", "f2", "f3", "f4"]), rnd.randint(8, 40))
        b.tick()
    print(f"({s['seen']} flames in {s['n']} images)")


def main():
    n, steps, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 100), (2, 200), (3, 1))]
    rnd = random.Random(seed)

    def start():
        b = bench.Bench()
        b.play(SCRIPT.read_text())
        return Original(b)
    o = start()
    loop.flames_of = start_state.flame_tables()
    loop.WINDOWS = start_state.cockpit()[1]                 # (the views of the cockpit : their windows)
    wrong = 0
    for title, g, k in (("1) functions, random states", functions, n), ("2) free flight", free_flight, steps), ("3) flames", real_flames, steps)):
        rep = Report()
        g(start() if g is real_flames else o, k, rnd, rep)
        wrong += rep.show(title)
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
