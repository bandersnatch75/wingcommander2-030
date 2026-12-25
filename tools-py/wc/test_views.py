#!/usr/bin/env python3
# Checks the views from outside (views.py, loop.change_view, loop.camera) against the original run in the bench, from the start of
# the first mission : 1) on states varied at random (the fight's ships around, the view before, the target, the slow camera, the
# first images of a flight) : 0x48451(view, seen) for the views 0-3, 5, 8, 15, the camera 0x47a0e in the views 5, 8, 15 (several
# steps of it), 0x5afd ; 2) the original flown with F5, F6, F7, F9, F1, T pressed at random : each outermost call of 0x48451 and
# of 0x47a0e taken by the model on the state the original had, the data segment compared where it returns.
# Usage : test_views.py [N [SEED [FUNCTION]]]   (FUNCTION : view, camera, next, flight)
import os
import random
import struct
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE
sys.path.insert(0, str(Path(__file__).parent))
import ai
import flight as f
import loop
import start_state
import views
import weapons as w
import test_weapons as t
from flight import TYPE
from loop import CAM, VIEW
from test_flight import Report, gaps, SOUND, CLOCK
from test_vidcom import DRAWN, HEAP

WHY = os.environ.get("WHY")
MISSILES = not os.environ.get("NO_F8")                      # (the flight : F8 and Return too, the missile camera ; NO_F8=1 : not)
OUT = (0x52FC3, 0x43BC0)                        # (a scene, the flight recorder)
start_state.use(os.environ.get("STATE", "start"))       # (STATE=lock : a ship with missiles, the missile camera)
POINTS = start_state.images()
loop.OUT = POINTS["out"]
MASK = SOUND + CLOCK + DRAWN + HEAP + [(0xBD34, 0xBD44),    # (BD34 : the window's buffer, given back and taken again : 0x5a47, 0x57950,
                                       (0xE400, 0xF400),    #  its blocks in the near heap, its lines' table at F100)
        (0xDD34, 0xDD38),                                   # (the far pointer of the block read last : the cockpit's picture)
        (0x909, 0x90B), (0xB172, 0xB1D4),                   # (the radar's dots and the lights drawn, erased by 0x39b67(0) : 0xab70)
        (0x46D3, 0x46D4), (0xB354, 0xB356)]                 # (the target screen drawn again, 0x2a020 : its ship, screen 1's last x)
MASK += [(0x905, 0x909), (0xB238, 0xB2A0), (0xB34E, 0xB356)]   # (the navigation screen's distance drawn again, 0xa269 ; the centre
                                                            #  screen's text field, 0x8fe1(1, B446) of 0x2a020 : the display's)
COCKPIT = [(0xB16, 0xB24)]                                  # (the window of a cockpit's view : from its file, 0x1018e)


def mask(m):
    return MASK + (COCKPIT if m.w(VIEW) <= 3 else [])


def state(m, rnd):
    c = rnd.choice
    kind = c(["calm", "fight", "fight", "wing", "early", "slow"])
    if kind in ("fight", "slow"):
        t.arrange(m, rnd)
    if kind == "wing":                                      # (ships of 0-9 scattered, some far)
        for i in range(1, 10):
            if m.w(TYPE + 2 * i) >= 12:
                v = f.normalise(m.t, [rnd.randint(-1000, 1000) for _ in range(3)])
                m.svec(f.POS + 12 * i, loop.add(m.vec(f.POS), loop.times(v, rnd.choice([500, 3000, 9000, 15000]) << 8)))
    if kind == "early":
        m.sw(0x8F1, rnd.randint(0, 9))
    m.sw(0x938B, 1 if kind == "slow" or rnd.random() < 0.2 else 0)
    ships = [i for i in range(1, 10) if m.w(TYPE + 2 * i)]
    m.sb(w.TARGET, c(ships + [-1]) if ships else -1)
    m.sw(0x90C7, 0)
    return kind


def missile(m, rnd):
    """A missile of the player in flight (fired by the model, one chosen first : W), 0 to 20 steps out : its number, or -1. (STATE=lock :
    a ship with missiles ; the first mission's Ferret has none.)"""
    m.sw(w.MISSILE, -1)
    if m.w(w.MISSILES) == -1:
        w.next_missile(m)
    if m.w(w.MISSILES) == -1:
        return -1
    if rnd.random() < 0.5:
        m.sw(0x46CF, 0)                                     # (guided : 0, a lock, else "Need Lock" : 0x2f821)
    i = w.fire_missile(m, 0)
    if i == -1 or m.w(f.W641E + 2 * i) == 0x14:
        return -1
    m.sw(w.MISSILE, i)
    k = 12 * i
    m.svec(f.POS + k, loop.add(m.vec(f.POS + k), loop.times(m.vec(f.FRONT + k), rnd.randint(0, 20) * 0x3000)))
    if rnd.random() < 0.2:
        m.sw(f.HELD + 2 * i, 0)
    if rnd.random() < 0.15:
        m.sw(f.W641E + 2 * i, 0x13)
    m.sounds.clear()
    return i


def before_view(m, rnd):
    """The view the player is in first (made by the model)."""
    v = rnd.choice([0, 0, 1, 3, 5, 7, 7, 8, 15])
    if v == 8 and m.b(w.TARGET) == -1:
        v = 0
    if v == 7 and missile(m, rnd) == -1:
        v = 0
    eight = m.w(0x8F1)
    m.sw(0x8F1, 8)
    loop.change_view(m, v, rnd.choice(views.ships(m)) if v == 5 else m.w(w.MISSILE) if v == 7 else 0)
    m.sw(0x8F1, eight)
    if v == 7 and rnd.random() < 0.3:                       # (the missile's end : still 0 to 22 steps)
        m.sw(w.MISSILE, -1)
        m.sw(views.GONE, rnd.randint(0, 22))
    return v


def prepare(m, rnd):
    """For test_loop68.py (a battle there already) : the wing scattered, the first images, the slow camera, the target, a view first."""
    c = rnd.choice
    if rnd.random() < 0.3:
        for i in range(1, 10):
            if m.w(TYPE + 2 * i) >= 12:
                v = f.normalise(m.t, [rnd.randint(-1000, 1000) for _ in range(3)])
                m.svec(f.POS + 12 * i, loop.add(m.vec(f.POS), loop.times(v, c([500, 3000, 9000, 15000]) << 8)))
    m.sw(0x938B, 1 if rnd.random() < 0.3 else 0)
    ships = [i for i in range(1, 10) if m.w(TYPE + 2 * i)]
    m.sb(w.TARGET, c(ships + [-1]) if ships else -1)
    m.sw(0x90C7, 0)
    m.sw(views.MCAM, rnd.choice([0, 1]))
    m.sw(0x8F1, 8)
    before_view(m, rnd)
    m.sw(0x8F1, rnd.randint(0, 9) if rnd.random() < 0.15 else rnd.randint(8, 3000))
    m.sounds.clear()


def change_args(m, rnd):
    prepare(m, rnd)
    view = rnd.choice([0, 1, 2, 3, 5, 5, 7, 7, 8, 15, m.w(VIEW)])
    seen = rnd.choice(views.ships(m)) if view == 5 else 0
    if view == 7:
        seen = m.w(w.MISSILE) if m.w(w.MISSILE) != -1 and rnd.random() < 0.5 else missile(m, rnd)
    return [view, seen]


def camera_args(m, rnd):
    prepare(m, rnd)
    if m.w(VIEW) not in (5, 7, 8, 15):
        eight = m.w(0x8F1)
        m.sw(0x8F1, 8)
        loop.change_view(m, rnd.choice([5, 15] + ([8] if m.b(w.TARGET) != -1 else [])), 0)
        m.sw(0x8F1, eight)
        m.sounds.clear()
    return []


def next_args(m, rnd):
    prepare(m, rnd)
    m.sb(views.SEEN, rnd.choice(views.ships(m)))
    return []


def key_args(m, rnd):
    prepare(m, rnd)
    return [rnd.choice([0x3F, 0x40, 0x41, 0x42, 0x42, 0x43, 0x43]), rnd.choice([0, 1])]


LOOP68 = {"views, change": (0, change_args, lambda m, a: loop.change_view(m, *a)),
          "views, camera": (0, camera_args, lambda m, a: loop.camera(m)),
          "views, next": (0, next_args, lambda m, a: views.next_ship(m)),
          "views, key": (0, key_args, lambda m, a: views.key(m, *a))}


def functions(o, n, rnd, rep, only=None):
    d0 = o.b.dgroup()
    seed = rnd.random()
    for turn in range(n):
        for name in ("view", "camera", "next"):
            if only and name != only:
                continue
            r = random.Random(f"{seed} {turn} {name}")
            m = f.Mem(d0, t.TABLES)
            kind = state(m, r)
            first = before_view(m, r)
            if name == "view":
                view = r.choice([0, 1, 2, 3, 5, 5, 7, 7, 8, 15, first])
                seen = r.choice(views.ships(m)) if view == 5 else 0
                if view == 7:
                    seen = m.w(w.MISSILE) if m.w(w.MISSILE) != -1 and r.random() < 0.5 else missile(m, r)
                off, args = 0x48451, [view, seen]
            elif name == "camera":
                if m.w(VIEW) not in (5, 7, 8, 15):
                    continue
                off, args = 0x47A0E, []
            else:
                off, args = 0x5AFD, []
            before = bytes(m.d)
            steps = r.choice([1, 1, 5] + ([30] if m.w(VIEW) == 7 else [])) if name == "camera" else 1
            try:
                for k in range(steps):
                    res, got = o.call(off, [x & 0xFFFF for x in args], before if k == 0 else got)
            except AssertionError as e:
                rep.note(name + " (original)", False, (kind, args, str(e)))
                continue
            w.asked.clear()
            ai.asked.clear()
            loop.asked.clear()
            for k in range(steps):
                if name == "view":
                    loop.change_view(m, *args)
                elif name == "camera":
                    loop.camera(m)
                else:
                    views.next_ship(m)
            g = gaps(got, m.d, mask(m) + o.stack(len(args)))
            what = [(f"{a:04x}", before[a], "->", got[a], "model", m.d[a]) for a in g[:12]]
            rep.note(f"{name} {args or ''}".strip() if name != "camera" else f"camera {m.w(VIEW)}", not g,
                     (turn, kind, first, args, steps, what))
            if g and WHY:
                a, b = f.Mem(got, t.TABLES), m
                print(name, args, kind, "camera", a.vec(f.POS + 12 * CAM), b.vec(f.POS + 12 * CAM),
                      a.vec(f.FRONT + 12 * CAM), b.vec(f.FRONT + 12 * CAM))
            rep.sounds(name, o, m, args)


def flight(o, nsteps, rnd, rep):
    """The original flies the first mission with F5, F6, F7, F8, F9, F1, T, L, Return pressed at random ; each outermost 0x48451 and 0x47a0e : the
    model on the state at its start, compared at its return."""
    b, mu = o.b, o.b.mu
    s = {"m": None, "n": 0, "depth": 0, "kinds": {}}
    words = lambda n: struct.unpack(f"<{n}h", mu.mem_read(b.r("ss") * 16 + b.r("sp") + 4, 2 * n))

    def begin(name, n):
        def h(mu, address, size, _):
            s["depth"] += 1
            if s["depth"] > 1:
                return
            m = f.Mem(b.dgroup(), t.TABLES)
            ret = struct.unpack("<HH", mu.mem_read(b.r("ss") * 16 + b.r("sp"), 4))
            s.update(m=m, name=name, args=words(n), before=bytes(m.d), ret=ret[1] * 16 + ret[0], sp=b.r("sp"))
            s["hook"] = mu.hook_add(UC_HOOK_CODE, end, None, s["ret"], s["ret"])
        return h

    def end(mu, address, size, _):
        if b.r("sp") != (s["sp"] + 4) & 0xFFFF:
            return
        mu.hook_del(s.pop("hook"))
        s["depth"] = 0
        m = s.pop("m")
        w.asked.clear()
        ai.asked.clear()
        loop.asked.clear()
        got = b.dgroup()
        m.d[0xD130:0xD134] = got[0xD130:0xD134]             # (the clock as the call ended : it may tick during it, a blink's phase)
        if s["name"] == "view":
            loop.change_view(m, *s["args"])
        else:
            loop.camera(m)
        g = gaps(got, m.d, mask(m) + t.test_flight.wc2_range(s["sp"] - 0x2000, s["sp"] + 8))
        label = f"{s['name']} {list(s['args'])}" if s["name"] == "view" else f"camera {m.w(VIEW)}"
        s["kinds"][label] = s["kinds"].get(label, 0) + 1
        s["n"] += 1
        rep.note("flight : " + label, not g, (s["n"], [(f"{x:04x}", s["before"][x], "->", got[x], "model", m.d[x]) for x in g[:12]]))
        if g and WHY:
            a = f.Mem(got, t.TABLES)
            print(label, "camera", a.vec(f.POS + 12 * CAM), m.vec(f.POS + 12 * CAM))
        if g and os.environ.get("DUMP") and not Path(os.environ["DUMP"]).exists():     # (DUMP=file.npz : the first gap's states kept)
            import numpy as np
            np.savez(os.environ["DUMP"], before=np.frombuffer(s["before"], np.uint8), got=np.frombuffer(bytes(got), np.uint8),
                     model=np.frombuffer(bytes(m.d), np.uint8), args=np.array(s["args"]))
    hooks = [mu.hook_add(UC_HOOK_CODE, begin("view", 2), None, o.lin(0x48451), o.lin(0x48451)),
             mu.hook_add(UC_HOOK_CODE, begin("camera", 0), None, o.lin(0x47A0E), o.lin(0x47A0E))]
    if MISSILES:                                            # (a missile chosen : W)
        m = f.Mem(b.dgroup(), t.TABLES)
        if m.w(w.MISSILES) == -1:
            w.next_missile(m)
            o.put(bytes(m.d))
    t0 = b.ticks
    keys = ["f5", "f5", "f6", "f7", "f9", "f9", "f1", "t"] + (["f8", "enter", "enter", "enter", "l"] if MISSILES else [])
    while s["n"] < nsteps and b.ticks < t0 + 30 * nsteps and b.done is None:
        if b.ticks % 40 == 0:
            b.press(rnd.choice(keys), rnd.randint(4, 12))
        b.tick()
    for h in hooks:
        mu.hook_del(h)
    print(f"({s['n']} calls : {s['kinds']})")


def start():
    """The original at the first mission's start ; STATE=lock : the fifth series' (test_lock.py), a ship with missiles."""
    if os.environ.get("STATE") != "lock":
        return t.start()
    import bench
    import radio
    import test_lock
    from test_flight import Original
    os.environ["WC_ARGS"] = start_state.STATES["lock"][0]
    b = bench.Bench()
    b.play(test_lock.SCRIPT)
    o = Original(b)
    radio.DSEG = o.ds >> 4
    return o


def main():
    n, seed = [int(sys.argv[k]) if len(sys.argv) > k else v_ for k, v_ in ((1, 20), (2, 1))]
    only = sys.argv[3] if len(sys.argv) > 3 else None
    rnd = random.Random(seed)
    loop.flames_of = start_state.flame_tables()
    o, rep = start(), Report()
    o.listen()
    for off in OUT:
        t.take_out(o, off)
    for _ in range(40):
        o.b.tick()
    wrong = 0
    if only != "flight":
        functions(o, n, rnd, rep, only)
        wrong += rep.show("1) views, random states")
    if only in (None, "flight"):
        rep = Report()
        flight(o, 10 * n, rnd, rep)
        wrong += rep.show("2) the keys in the flight")
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
