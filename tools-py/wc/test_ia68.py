#!/usr/bin/env python3
# Test of the AI and of the combats in 68030 (src/ia.i, src/combat.i) against the model (ia.py), on
# states of real games (capture_combat.py, test_objet68.py) :
#   test_ia68.py case [SEED [OPS]] : cases -> build/data/iat.bin (states in 68000 order : never
#     distributed) ; OPS : numbers of operations separated by commas (default : all)
#   test_ia68.py compare : emu/hd/IAT.BIN (IAT.PRG in Hatari) against the model : whole data
#     segment after the call, value returned, sounds (handles 1, 2, 3...), display calls
#     (return 0, 1, 0, 1... ; 1, 0, 1... in the odd cases), branch not modelled.
# Each case starts from a state, possibly forced (manoeuvre, target, state, damage... : written
# with the model then converted : patches in 68000 order). Also checks that the state map of the state
# (state68.py) covers each word and long read or written by the model.
import os
import random
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import ia
import state68
import start_state
import boundaries
import world
import mission
import test_flight

ROOT = Path(__file__).resolve().parents[2]
STATES = [ROOT / "build/data/states_combat.npz", ROOT / "build/data/states_real.npz"]
CASE = ROOT / "build/data/iat.bin"
OUTPUT = ROOT / "emu/hd/IAT.BIN"
TABLES = test_flight.TABLES


class MemT(ia.Mem):
    falcon = True                        # (8CF4 : bounded search, like mission.i)
    """Memory of the model : accesses recorded (state map), sounds and displays simulated as in IAT.PRG.
    Not recorded : the reads of _read_object and the writes that change nothing (the model,
    like the original, reads again then rewrites state, timer, energy... of all the objects up to
    60 : beyond 10, these arrays cover their neighbours ; without effect, whatever the order
    of the bytes, as long as the value does not change)."""

    def __init__(self, d, num=0):
        super().__init__(d, TABLES)
        self.access = {}
        self.log = []
        self.nsons = 0
        self.mute = 0
        self.num = num                   # number of the case : parity of the values of the displays

    def display(self, off, *args):
        f = boundaries.BOUNDARIES.get(off)
        if f:                            # (boundaries done by the Falcon : mission.i)
            return f(self, *args) or 0
        if off in world.SOUND_CALLS:     # (the sound : call_snd on the 68030, without effect in IAT.PRG)
            return 0
        self.log.append(off)
        return (len(self.log) - 1 + self.num) & 1

    def display_l(self, off, *args):
        f = boundaries.BOUNDARIES.get(off)
        return (f(self, *args) or 0) if f else self.display(off)

    def turn(self, inputs_):
        """Scripted inputs of a loop turn (keyboard, peek, states, events)."""
        keyboard, peek, states, evs = inputs_
        self.file = [("keyboard", keyboard, None), ("peek", peek[0], peek)] + [
            ("state", e, None) for e in states] + [("poll", e[0], e) for e in evs]

    def read_input(self, kind):
        if kind in ("d8d", "cursor"):      # (logged, as in IAT.PRG)
            self.log.append(0xEAD0 if kind == "d8d" else 0xCA76)
            return 0, None
        if not self.file or self.file[0][0] != kind:
            raise ia.NotModelled("input %s (script)" % kind)
        _, v, ev = self.file.pop(0)
        return v, ev

    def sound(self, *args):
        self.nsons += 1
        return self.nsons

    def _a(self, a, t):
        if not self.mute:
            self.access.setdefault(a & 0xFFFF, set()).add(t)

    def _written(self, a, t, before):
        if bytes(self.d[a & 0xFFFF:(a & 0xFFFF) + abs(t)]) != before:
            self._a(a, t)

    def w(self, a):
        self._a(a, 2)
        return super().w(a)

    def sw(self, a, v):
        before = bytes(self.d[a & 0xFFFF:(a & 0xFFFF) + 2])
        super().sw(a, v)
        self._written(a, 2, before)

    def l(self, a):
        self._a(a, 4)
        return super().l(a)

    def sl(self, a, v):
        before = bytes(self.d[a & 0xFFFF:(a & 0xFFFF) + 4])
        super().sl(a, v)
        self._written(a, 4, before)

    def b(self, a):
        self._a(a, 1)
        return super().b(a)

    def sb(self, a, v):
        self._a(a, 1)
        super().sb(a, v)

    def vec(self, a):
        for k in range(3):
            self._a(a + 4 * k, 4)
        return super().vec(a)

    def svec(self, a, v):
        for k in range(3):
            self.sl(a + 4 * k, v[k])


def vector(args):
    return [ia.s32(x) for x in args[3:6]]


_read_object = ia._read_object


def read_object_mute(m, i):
    if isinstance(m, MemT):
        m.mute += 1
        try:
            return _read_object(m, i)
        finally:
            m.mute -= 1
    return _read_object(m, i)


ia._read_object = read_object_mute

# number -> (name, call of the model (m, args) -> value returned)
OPS = {
    1: ("objects 0x2b06b", lambda m, a: ia.F_2b06b(m)),
    2: ("lifetime 0x2acf9", lambda m, a: ia.F_2acf9(m)),
    3: ("decision 0x2c0d0", lambda m, a: ia.F_2c0d0(m, a[0])),
    4: ("collisions 0x2b89d", lambda m, a: ia.F_2b89d(m, a[0])),
    5: ("animation 0x2b67b", lambda m, a: ia.F_2b67b(m, a[0])),
    6: ("manoeuvre 0x477e8", lambda m, a: ia.F_477e8(m, a[0])),
    7: ("shots 0x2ea1d", lambda m, a: ia.F_2ea1d(m, a[0], a[1])),
    8: ("shot 0x2f228", lambda m, a: ia.F_2f228(m, a[0], a[1])),
    9: ("damage 0x2d349", lambda m, a: ia._damage(m, a[0], a[1], a[2], vector(a))),
    10: ("destruction 0x2e7c5", lambda m, a: ia.F_2e7c5(m, a[0], a[1])),
    11: ("wave 0x312dd", lambda m, a: ia.F_312dd(m)),
    12: ("pilot 0x4310f", lambda m, a: ia.F_4310f(m, a[0])),
    13: ("situation 0x449d4", lambda m, a: ia.F_449d4(m, a[0])),
    14: ("threat 0x43e01", lambda m, a: ia.F_43e01(m, a[0])),
    15: ("missile 0x2f782", lambda m, a: ia.F_2f782(m, a[0], a[1], a[2], a[3])),
    16: ("explosion 0x2e449", lambda m, a: ia.F_2e449(m, a[0])),
    17: ("debris 0x2e03b", lambda m, a: ia.F_2e03b(m, a[0])),
    18: ("full step 0x5515", lambda m, a: ia.F_5515(m)),
    19: ("record 0x2cacc", lambda m, a: ia.F_2cacc(m, a[0], a[1], a[2])),
    20: ("radio 0x2d2b8", lambda m, a: ia.F_2d2b8(m, a[0], a[1])),
    21: ("continuous steps 0x5515", None),     # (a[0] steps in a row, compared at each step)
    22: ("continuous loop 0x6ec3", None),  # (a[0] loop turns, scripted inputs)
    23: ("TrainSim stage 0x41adb", None),  # (state built from WC.EXE : stage, then
                                             #  a[0] - 1 turns)
    24: ("campaign mission 0x40514", None),   # (the same : mission (a[2], a[3]), then turns)
}
CONTINUOUS, LOOP, STAGE, MISSION = 21, 22, 23, 24
PARTS = (CONTINUOUS, LOOP, STAGE, MISSION)     # (whole games, compared step by step)
SCRIPTED = (LOOP, STAGE, MISSION)            # (scripted inputs)
TURNS = int(__import__("os").environ.get("TURNS", "300"))
KEYS_FLIGHT = [0x48, 0x50, 0x4B, 0x4D, 0x34, 0x33, 0x52, 0x53, 0x4C, 0x47, 0x49, 0x4F, 0x51, 0x39,
               0x0F, 0x37, 0x0C, 0x0D, 0x4A, 0x4E, 0x0E, 0x11, 0x14, 0x22, 0x1C]


def script_inputs(rnd, turns):
    """Inputs of loop turns, as the input module of the original would return them : per
    turn, Ctrl / Alt / Shift, current state (peek), 5 states, events (mouse, buttons, keys,
    joystick) ended by class 0. Returns [(keyboard, peek, states, [events])]."""
    x, y, buttons, t = 160, 80, 0, 1000
    hold = None                         # key held
    res = []
    for _ in range(turns):
        t += rnd.randint(2, 4)
        evs = []
        if rnd.random() < 0.5:                         # mouse
            dx, dy = rnd.randint(-40, 40), rnd.randint(-30, 30)
            x, y = max(0, min(319, x + dx)), max(0, min(199, y + dy))
            evs.append((13, dx, dy, t & 0xFFFF, t >> 16, buttons, x, y))
        if rnd.random() < 0.15:                        # buttons (1 left, 2 right)
            b = rnd.choice([1, 2, 2, 3])
            buttons = rnd.choice([0, 1, 4, 5])
            evs.append((2, b, 0, t & 0xFFFF, t >> 16, buttons, x, y))
        elif rnd.random() < 0.1:
            buttons = 0
        if rnd.random() < 0.3:                         # keys : press, repeat, release
            if hold is not None and rnd.random() < 0.4:
                evs.append((3, hold | 0x80, 0, t & 0xFFFF, t >> 16, buttons, x, y))
                hold = None
            else:
                hold = rnd.choice(KEYS_FLIGHT)
                evs.append((3, hold, 0, t & 0xFFFF, t >> 16, buttons, x, y))
        if rnd.random() < 0.03:                        # joystick
            evs.append((6, 0, 0, t & 0xFFFF, t >> 16, 0, x, y))
        rnd.shuffle(evs)
        evs.append((0, 0, 0, t & 0xFFFF, t >> 16, buttons, x, y))
        keyboard = (0, 0, 1 if rnd.random() < 0.15 else 0)
        peek = (0, 0, 0, t & 0xFFFF, t >> 16, buttons, x, y)
        states = (6 if rnd.random() < 0.05 else 0, 13 if evs[0][0] == 13 or rnd.random() < 0.2 else 0,
                 3 if hold is not None else 0, 0, 2 if buttons else 0)
        res.append((keyboard, peek, states, evs))
    return res


def encode_script(sc):
    out = bytearray()
    for keyboard, peek, states, evs in sc:
        out += bytes(keyboard) + b"\0"
        out += struct.pack(">8h", *[ia.m16(v) for v in peek])
        out += struct.pack(">5h", *states)
        for e in evs:
            out += struct.pack(">8h", *[ia.m16(v) for v in e])
    return bytes(out)
STEP_CONTINUOUS = int(__import__("os").environ.get("STEP", "300"))


def word(d, a):
    return struct.unpack_from("<h", d, a)[0]


def load_states():
    """States of the combat games, plus one in four of the games of test_objet68.py (memory
    of the Falcon : 64 KB per state), then those of the head of a TrainSim stage built from
    WC.EXE (STAGES : opponent, seeds)."""
    states = []
    for k, f in enumerate(STATES):
        if f.exists():
            states += [bytes(d) for d in np.load(f)["dgroup"]][::4 if k else 1]
    exe = (ROOT / "orig/gog/WC.EXE").read_bytes()
    states += states_campaign(exe)
    for opp, g in STAGES + CAMPAIGN:
        r = random.Random(g)
        seeds = [bytes(r.getrandbits(8) for _ in range(n)) for _, n in start_state.SEEDS]
        states.append(start_state.state_falcon(exe, opp if opp in range(4) else None, seeds))
    return states


def states_campaign(exe):
    """States of the flight of the campaign missions : the model plays the mission from the Falcon's state
    (boundaries of the Falcon, scripted inputs), snapshots at a few turns (memory of the Falcon)."""
    import falcon_control
    out = []
    for (a, b), g in CAMPAIGN:
        r = random.Random(g + 100)
        seeds = [bytes(r.getrandbits(8) for _ in range(n)) for _, n in start_state.SEEDS]
        m = falcon_control.MemF(start_state.state_falcon(exe, None, seeds), TABLES)
        mission.F_mission(m, a, b)
        for t, (keyboard, peek, ets, evs) in enumerate(script_inputs(random.Random(g), TURNS_CAMPAIGN[-1] + 1)):
            if t in TURNS_CAMPAIGN:
                out.append(bytes(m.d))
            m.loop = [("keyboard", keyboard, None), ("peek", peek[0], peek)] + [
                ("state", e, None) for e in ets] + [("poll", e[0], e) for e in evs]
            if ia.loop_turn(m):
                break
    return out


TURNS_CAMPAIGN = (60, 250, 400, 700, 1000)
STAGES = [(opp, g) for g in (1, 2) for opp in range(4)]
CAMPAIGN = [((1, 0), g) for g in (1, 2)]        # (missions of the campaign : series, number)


# --- forcings (on the little-endian state, with the functions of the model) ---------------------------
BYTES_VAIS = (0xC284, 0xBE4E, 0xBEA8, 0xC854, 0xC9B0, 0xC236, 0xCA4C, 0xC942, 0xC30E, 0xAE75,
               0xC078, 0xD236, 0xD22C, 0xC3A0, 0xC8B8, 0xBD0E, 0xBFD6, 0xCA3C, 0xB84A, 0xC8AE,
               0xC16E, 0xD1A2, 0xC458)
FIELDS_VAIS = ([(a, 12) for a in state68.VECTORS + (0xADC4, 0xCA6A)]
               + [(a, 2) for a in state68.WORDS_OBJ + state68.WORDS_VAIS]
               + [(a, 4) for a in state68.LONGS_OBJ + (0xBE6C,)]
               + [(0xC430, 4), (0xC988, 4), (0xC85E, 8), (0xC1FA, 6), (0xC472, 0x33)]
               + [(a, 1) for a in BYTES_VAIS])


class MemF(ia.Mem):
    """Memory of the forcings : sounds and displays without effect."""

    def sound(self, *args):
        return 0

    def display(self, off):
        return 0


def f_clone(m, src, dst, dx):
    """Ship dst = copy of ship src, shifted by dx (integer) in x."""
    for base, t in FIELDS_VAIS:
        m.d[base + t * dst:base + t * dst + t] = m.d[base + t * src:base + t * src + t]
    p = m.vec(ia.pv(dst))
    m.svec(ia.pv(dst), [ia.s32(p[0] + (dx << 8)), p[1], p[2]])


def f_create(m, k, ship_class, shooter, close, dx, target=-1):
    """Object k of the ship_class, at dx (integer) from the near object, at its speed."""
    ia.F_2cacc(m, k, ship_class, shooter)
    p = m.vec(ia.pv(close))
    m.svec(ia.pv(k), [ia.s32(p[0] + (dx << 8)), p[1], p[2]])
    m.svec(ia.SPEED + 12 * k, m.vec(ia.SPEED + 12 * close))
    m.sb(ia.TARGET + k, target)


def f_pilot(m, i, p):
    """Pilot p (level, or named pilot beyond 4 : byte D1A2 = p - 5, like 0x31763)."""
    m.so(ia.PILOT, i, p)
    m.sb(0xD1A2 + i, p - 5 if p > 4 else -1)


def f_random(m, a, b, c, d):
    """States of the three generators."""
    m.sw(0x3BD0, a)
    m.sw(0x3BD2, b)
    m.sw(0x87F2, c)
    m.sw(0x87F4, d)
    m.sw(0x7728, a ^ d)
    m.sw(0x772A, b ^ c)


def f_full(m):
    """No more free place among the objects 10-60 (objects of type 2, inert)."""
    for k in range(10, 61):
        if m.o(ia.TYPE, k) == 0:
            m.so(ia.TYPE, k, 2)


def free(types, de=10, a=61):
    return next((k for k in range(de, a) if types[k] == 0), None)


def campaign_case(d, s, types, ships, rnd, add):
    """States of the campaign : the wingman (team 0, order 4) forced in his modes 8 (count 6647,
    break 6645, pilot) and 9 (stages), order 3 (designated ship, modes, counter C236), the
    situation (aggressiveness at the threshold : radio messages)."""
    so, sb, sw = ia.Mem.so, ia.Mem.sb, ia.Mem.sw
    enemies = [j for j in ships if word(d, ia.TEAM + 2 * j) != 0]
    for i in ships:
        if i == 0 or word(d, ia.TEAM + 2 * i) != 0:
            continue
        for e in (0, 1, 2):
            add(12, s, [i], [(so, (0xAE4C, i, 4)), (so, (0xCDE2, i, 9)), (sb, (0xBEA8 + i, e))])
        for v in (-3, -1, 0, 1, 2):
            for f in (0, 1):
                add(12, s, [i], [(so, (0xAE4C, i, 4)), (so, (0xCDE2, i, 8)), (sw, (0x6647, v)),
                                     (sw, (0x6645, f)), (so, (ia.PILOT, i, rnd.choice((3, 5, 6, 7, 8, 11))))])
        for mode in (-1, 1, 5, 6, 2):
            for c in (0, 4, 13):
                f = [(so, (0xAE4C, i, 3)), (so, (0xCDE2, i, mode)), (sb, (0xC236 + i, c))]
                if enemies:
                    f.append((so, (0xD3E6, i, word(d, 0xC974 + 2 * rnd.choice(enemies)))))
                add(12, s, [i], f)
        for enl in (14, 15):
            add(13, s, [i], [(sb, (ia.AGGRESSION + i, enl)), (sw, (0x662C, i)),
                                 (sb, (0xD236 + i, -1))])


def list_case(states, rnd, ops):
    """(op, state, forcings, arguments) ; forcings : list of (function, arguments) of the model."""
    lst = []

    def add(op, s, args, forcings=()):
        if op in ops:
            lst.append((op, s, list(forcings), list(args) + [0] * (6 - len(args))))

    def random():
        return (f_random, tuple(rnd.getrandbits(16) for _ in range(4)))
    n0 = len(states) - len(STAGES) - len(CAMPAIGN)
    for s, d in enumerate(states):
        if s >= n0 + len(STAGES):                # (head of a mission : the mission only)
            a, b = CAMPAIGN[s - n0 - len(STAGES)][0]
            if MISSION in ops:
                lst.append((MISSION, s, [], [TURNS + 1, rnd.getrandbits(16), a, b, 0, 0]))
            continue
        if s >= n0:                              # (head of a stage : the stage only)
            if STAGE in ops:
                lst.append((STAGE, s, [], [TURNS + 1, rnd.getrandbits(16), 0, 0, 0, 0]))
            continue
        types = [word(d, ia.TYPE + 2 * i) for i in range(61)]
        ships = [i for i in range(10) if types[i] >= 12]
        add(1, s, [])
        add(2, s, [])
        add(11, s, [])
        add(11, s, [], [(ia.Mem.sw, (0x660B, rnd.choice([0, 1, 2]))),
                            (ia.Mem.sw, (0xAC, 0))])
        add(18, s, [])
        add(CONTINUOUS, s, [STEP_CONTINUOUS])
        add(CONTINUOUS, s, [STEP_CONTINUOUS], [random()])
        if LOOP in ops:
            lst.append((LOOP, s, [random()], [TURNS, rnd.getrandbits(16), 0, 0, 0, 0]))
        for i in range(61):
            t = types[i]
            if t >= 8:
                add(4, s, [i])
            if t > 3:
                add(5, s, [i])
            if 1 <= i and t in (10, 11, 12, 13):
                add(3, s, [i])
            if 1 <= i < 10 and t == 13:          # big ship : orders
                for o in (-1, 5, 2):
                    add(3, s, [i], [(ia.Mem.so, (0xAE4C, i, o))])
        if word(d, 0x3077) == 0:
            campaign_case(d, s, types, ships, rnd, add)
        for i in ships:
            if i == 0:
                continue
            add(12, s, [i])
            add(12, s, [i], [(ia.Mem.sb, (0xC9B0 + i, 1))])
            add(13, s, [i])
            add(14, s, [i])
            for man in rnd.sample(range(47), 8) + [-1]:
                f = [(ia.Mem.so, (ia.MANOEUVRE, i, man)), (ia.Mem.sb, (0xBEA8 + i, rnd.choice([0, 0, 1, 2, 3, 5, 8])))]
                if rnd.random() < 0.3:
                    f.append((ia.Mem.so, (0xC34E, i, rnd.randint(0, 12))))
                add(6, s, [i], f)
            for c in (0, rnd.choice(ships)):
                add(7, s, [i, c], [(ia.Mem.so, (0xBB8E, i, rnd.choice([0, -1, 3])))])
            n = d[0xC472 + 0x33 * i]
            for k in range(min(n, 8)):
                add(8, s, [i, k])
            add(15, s, [i, 0, 0x22, -1])
        for tgt in ships:
            for src in [rnd.choice(ships), -1] + [k for k in range(10, 61) if types[k] == 8][:1]:
                v = [rnd.randint(-256, 256) for _ in range(3)]
                add(9, s, [src, tgt, rnd.choice([1, 5, 20, 60, 150, 400])] + v)
            add(10, s, [rnd.choice(ships), tgt])
            if tgt:
                add(16, s, [tgt])
                add(17, s, [tgt])
        for k in range(10, 61):
            if types[k] in (8, 10, 11):
                add(16, s, [k])
                break
        if 1 in ships and 0 in ships:
            variants(s, types, rnd, add, random)
    return lst


def variants(s, types, rnd, add, random):
    """Cases forced for the branches the games of the TrainSim do not go through."""
    so, sb, sw, sl = ia.Mem.so, ia.Mem.sb, ia.Mem.sw, ia.Mem.sl
    i = 1
    k = free(types)                     # free place (10-60)
    v = free(types, 2, 10)              # free place among the ships
    # pilot : aim in mode 0, named pilot, team, hold, aggressiveness, target absent
    for man in rnd.sample(range(47), 6):
        f = [random(), (so, (ia.MANOEUVRE, i, man)), (sb, (0xBEA8 + i, rnd.randint(0, 12))),
             (so, (0xC34E, i, rnd.randint(0, 12))), (sb, (0xB84A + i, rnd.choice([0, 1]))),
             (f_pilot, (i, rnd.randint(0, 17)))]
        if rnd.random() < 0.3:
            f.append((sb, (ia.TARGET + i, -1)))
        if rnd.random() < 0.3:
            f.append((sb, (ia.AGGRESSION + i, rnd.randint(-5, 40))))
        add(6, s, [i], f)
    for _ in range(3):
        f = [random(), (so, (ia.TEAM, i, rnd.randint(0, 2))),
             (f_pilot, (i, rnd.randint(0, 17))), (sb, (ia.AGGRESSION + i, rnd.randint(-5, 40))),
             (sb, (0xC942 + i, rnd.choice([0, 0, 3]))), (so, (ia.SITUATION, i, rnd.randint(-1, 8))),
             (so, (ia.MANOEUVRE, i, rnd.choice([-1, 2, 14, 29]))), (sb, (0xC9B0 + i, 1)),
             (sb, (0xB84A + i, rnd.choice([0, 1])))]
        if rnd.random() < 0.3:
            f += [(sw, (ia.SETPOINT + 4 * 0, 0)), (sw, (ia.SETPOINT + 2, 0))]
        if rnd.random() < 0.3:
            f += [(sw, (0x662C, i)), (sb, (0xD236 + i, -1))]
        if rnd.random() < 0.3:
            f.append((so, (ia.STATE, 0, 9)))
        add(13, s, [i], f)
        add(12, s, [i], f)
    # escort and formation : second and third ships, leader, orders, modes
    if v is not None:
        for _ in range(3):
            mode = rnd.choice([-1, 8, 8, 4, 6, 1])
            f = [random(), (f_clone, (i, v, rnd.choice([-3000, -600, 150, 2500, 9000]))),
                 (so, (0xC960, v, rnd.choice([i, i, -1]))), (so, (0xAE4C, v, rnd.choice([4, 4, 2, 5]))),
                 (so, (0xCDE2, v, mode)), (so, (0xCDE2, i, rnd.choice([4, 6, 1, -1]))),
                 (sb, (0xC9B0 + v, 1)), (sb, (0xB84A + v, rnd.choice([0, 1]))),
                 (so, (0xC1FA, 3 * v, rnd.randint(-300, 300))), (so, (0xC1FA, 3 * v + 1, rnd.randint(-300, 300))),
                 (so, (0xC1FA, 3 * v + 2, rnd.randint(-300, 300))), (so, (ia.TEAM, v, rnd.choice([0, 1, 2]))),
                 (so, (0xD3E6, v, rnd.randint(-1, 3))), (f_pilot, (v, rnd.choice([2, 4, 15, 16])))]
            add(12, s, [v], f)
            add(1, s, [], f)
        # decoy (type 11) aiming at i : situation 6, manoeuvre 32
        f = [random(), (f_create, (v, rnd.choice([0x1C, 0x1D, 0x1F]), 0, 0, 800, i)),
             (sb, (0xC9B0 + i, 1)), (so, (ia.MANOEUVRE, i, rnd.choice([32, 32, -1]))),
             (sb, (ia.AGGRESSION + i, rnd.randint(0, 40))), (so, (ia.TEAM, i, rnd.choice([0, 2, 2]))),
             (f_pilot, (i, rnd.choice([1, 3, 7])))]
        add(12, s, [i], f)
        add(6, s, [i], f)
        add(13, s, [i], f)
        # decoys : decision (0x1C to 0x1F), collision
        for cl in (0x1C, 0x1D, 0x1E, 0x1F):
            f = [random(), (f_create, (v, cl, 0, 0, rnd.choice([200, 1500]), rnd.choice([-1, i]))),
                 (so, (0xC364, v, rnd.choice([4, 4, 1]))), (sw, (0xC0B8, 4 * rnd.randint(0, 9)))]
            add(3, s, [v], f)
            add(2, s, [], f + [(so, (0xBB8E, v, rnd.choice([0, 1])))])
            g = [random(), (f_create, (v, cl, 0, i, 10, -1)), (sb, (0xAE75 + v, 0))]
            add(4, s, [v], g)
        # impacts of ships (including a flagship, type 13)
        for cl in (None, 4):
            f = [random(), (f_clone, (i, v, 0))]
            if cl is not None:
                f.append((ia.F_2cacc, (v, cl, -1)))
            f.append((f_create_near, (v, 0, rnd.choice([30, 120]))))
            add(4, s, [0], f)
            add(4, s, [v], f)
    # shots, missiles, objects that hit
    if k is not None:
        for cl, shooter, target in ((0x18, 1, 0), (0x19, 0, 1), (0x1B, 1, 0), (0x21, 0, 1), (0x21, -1, 1),
                                  (0x22, -1, 0), (0x22, -1, 1)):
            f = [random(), (f_create, (k, cl, shooter, target, 5)), (sb, (0xAE75 + k, 0)),
                 (sw, (0xBC, 1)), (sw, (0xBA, 1)), (sw, (0x6624, rnd.choice([0, 0, 4])))]
            add(4, s, [k], f)
            add(1, s, [], f)
        # lifetime of the objects of each type
        for cl, mn in ((0x3C, 0), (0x3C, -1), (0x29, 0), (0x37, 5), (0x1B, 1), (0x18, 1), (0x21, 1),
                       (0x1C, 0), (0x1E, 1), (0x30, 3)):
            o = v if 0x1C <= cl <= 0x20 else k
            if o is None:
                continue
            f = [random(), (f_create, (o, cl, 1, 0, 3000)), (so, (0xBB8E, o, mn)),
                 (sb, (0xAE75 + o, rnd.choice([0, 2]))), (so, (ia.SCREEN_X, o, rnd.choice([-0x7FFF, 10])))]
            if cl == 0x3C:
                f.append((so, (ia.TYPE, o, 4)))
            add(2, s, [], f)
            add(5, s, [o], f)
        # missile near a ship (0x43536)
        f = [random(), (f_create, (k, 0x21, 0, 1, rnd.choice([20, 60, 300]))), (so, (0xBB8E, k, -1))]
        add(3, s, [k], f)
    # agony of a ship, manoeuvres 0 and 1, ship of ship_class 8 near the player
    for e, man, bb in ((9, 0, 1), (5, 0, 1), (5, 1, 1), (5, 1, 2), (9, 2, 0)):
        f = [random(), (so, (ia.STATE, i, e)), (so, (ia.MANOEUVRE, i, man)), (so, (0xBB8E, i, bb)),
             (so, (0xC364, i, rnd.choice([0, 7]))), (sb, (0xC30E + i, rnd.choice([i, -1]))),
             (so, (ia.TEAM, i, rnd.choice([0, 1, 2]))), (sw, (0x662C, rnd.choice([-1, 0]))),
             (sb, (0xCA3C + i, 0))]
        add(2, s, [], f)
    f = [random(), (so, (ia.CLASS, i, 8)), (sw, (0xB8, 1)), (sb, (0xC9C, 1)), (so, (0xBB8E, i, 5))]
    add(2, s, [], f)
    # damage : shields and armour empty, named pilot, energy, player (systems of the cockpit)
    for tgt in (i, 0, i, 0, 0, 0):
        f = [random(), (sw, (0xBA, 1)), (sw, (0xC430 + 4 * tgt, 0)), (sw, (0xC432 + 4 * tgt, 0)),
             (f_pilot, (tgt, rnd.choice([0, 2, 4, 8, 15, 17]))),
             (sw, (0x662C, rnd.choice([-1, i]))), (sb, (0xC270 + 1, rnd.choice([0, 0x21]))),
             (sb, (0xD22C + tgt, rnd.randint(0, 6))), (sb, (0xC8B8 + tgt, rnd.randint(1, 4)))]
        for c in range(4):
            f.append((sw, (0xC85E + 8 * tgt + 2 * c, rnd.choice([0, 0, 5]))))
        if rnd.random() < 0.3:
            f.append((sl, (0xBE6C + 4 * tgt, rnd.choice([0, 300]))))
        if rnd.random() < 0.2:
            f.append((f_full, ()))
        for src in (1 - (tgt != 0), -1, k if k is not None else -1):
            g = list(f)
            if src == k and k is not None:
                g.append((f_create, (k, rnd.choice([0x18, 0x22, 0x21]), 1, tgt, 50)))
            vv = [rnd.randint(-256, 256) for _ in range(3)]
            add(9, s, [src, tgt, rnd.choice([30, 90, 200, 600, 2000])] + vv, g)
    # destruction, victory, explosion without free place
    f = [random(), (sw, (0x65A, 1)), (sw, (0x3077, 0)), (so, (ia.TEAM, i, 1)),
         (f_far, (i, 20000))]
    add(10, s, [0, i], f)
    for _ in range(2):
        f = [random(), (sw, (0xBA, rnd.choice([0, 1]))), (sw, (0x65A, 1)), (sw, (0x3077, 0)),
             (f_pilot, (i, rnd.choice([2, 13, 8, 14, 15]))), (sb, (0xC270 + rnd.randint(0, 2), 0x21)),
             (so, (ia.TEAM, i, rnd.choice([0, 1, 2]))), (sw, (0x662C, rnd.choice([-1, i]))),
             (sw, (0x6626, rnd.choice([-1, i]))), (so, (ia.CLASS, i, rnd.randint(9, 21)))]
        add(10, s, [0, i], f)
        add(10, s, [i, 0], f)
        add(16, s, [i], f + [(f_full, ())])
        add(17, s, [i], f + [(f_full, ())])
    # the player : damage (D24D), shields ; smoke of a damaged ship
    f = [random(), (sb, (0xD24D, rnd.randint(1, 3))), (sw, (0xC0B8, rnd.randint(0, 50))),
         (sw, (0xC430, rnd.randint(0, 200))), (so, (0xBE3A, 0, 50)), (so, (0xBE3A, i, 50)),
         (so, (0xC17A, i, 20)), (sw, (0xC752, 0)), (so, (ia.SCREEN_X, i, 5))]
    add(1, s, [], f)
    add(5, s, [i], f)
    add(5, s, [i], f + [(sw, (0xC752, 1))])
    # known threat (including that of the player), reaction in progress
    f = [random(), (so, (ia.THREAT, i, 0)), (so, (ia.DELAY_THREAT, i, rnd.choice([3, 40]))),
         (sb, (0xC854 + i, 0)), (so, (ia.FLAG_BITS, i, 1)), (so, (0xBE26, i, rnd.choice([1, 3])))]
    add(14, s, [i], f)
    add(14, s, [i], [random(), (so, (ia.THREAT, i, -1)), (so, (ia.THREAT, 0, i)),
                         (so, (ia.DELAY_THREAT, 0, rnd.choice([3, 40])))])
    # all the manoeuvres, at random stages
    for man in range(47):
        f = [random(), (so, (ia.MANOEUVRE, i, man)), (sb, (0xBEA8 + i, rnd.randint(0, 13))),
             (so, (0xC34E, i, rnd.randint(0, 25))), (sb, (0xB84A + i, rnd.choice([0, 1]))),
             (so, (ia.STATE, i, rnd.choice([-1, -1, 1, 5])))]
        if man in (39, 40, 2, 25, 42) and rnd.random() < 0.5:
            f.append((sb, (ia.TARGET + i, -1)))
        add(6, s, [i], f)
    # situations of a pilot without a table (team 0 or 2, not a named pilot)
    for _ in range(4):
        f = [random(), (f_pilot, (i, rnd.randint(0, 4))), (so, (ia.TEAM, i, rnd.choice([0, 2]))),
             (sb, (ia.AGGRESSION + i, rnd.randint(-5, 40))),
             (so, (ia.SITUATION, i, rnd.randint(-1, 8))), (sb, (0xC942 + i, rnd.choice([0, 2]))),
             (so, (ia.MANOEUVRE, i, rnd.choice([-1, 5])))]
        for c in range(4):
            f.append((sw, (0xC85E + 8 * i + 2 * c, rnd.choice([0, 3, 50]))))
        add(13, s, [i], f)
    # an enemy behind i, aiming at him (chase : 0x45500)
    if v is not None:
        f = [random(), (f_clone, (i, v, 0)), (f_behind, (v, i, rnd.choice([800, 3000]))),
             (sb, (ia.TARGET + v, i)), (so, (ia.TEAM, v, 1)), (so, (ia.TEAM, i, 2)),
             (sb, (0xC9B0 + i, 1)), (so, (0xAE4C, i, 4)), (so, (0xC960, i, v)),
             (so, (0xCDE2, v, 1)), (so, (0xCDE2, i, rnd.choice([4, 6])))]
        add(12, s, [i], f)
        # leader lost : two escorts of the same leader
        w = free(types, v + 1, 10)
        if w is not None:
            f = [random(), (f_clone, (i, v, 1500)), (f_clone, (i, w, -1500)),
                 (so, (ia.MANOEUVRE, i, 9)), (so, (0xC960, v, i)), (so, (0xC960, w, i)),
                 (so, (0xAE4C, v, 4)), (so, (0xC960, i, rnd.choice([-1, w]))), (sb, (0xC9B0 + v, 1))]
            add(12, s, [v], f)
        # flagship (type 13) : agony, explosion
        f = [random(), (f_clone, (i, v, 4000)), (ia.F_2cacc, (v, 4, -1)), (so, (ia.STATE, v, 9)),
             (so, (0xBB8E, v, 5))]
        add(2, s, [], f)
        add(16, s, [v], f)
        # flagship target (type 13) on the side : situation 0
        f = [random(), (f_clone, (i, v, 0)), (ia.F_2cacc, (v, 4, -1)), (f_side, (v, i, 3000)),
             (sb, (ia.TARGET + i, v)), (so, (ia.TEAM, i, 2)), (so, (ia.TEAM, v, 0)),
             (f_pilot, (i, rnd.randint(0, 4))), (sl, (ia.SETPOINT + 4 * v, 0x5000)),
             (sb, (0xC942 + i, 0))]
        add(13, s, [i], f)
        # friend of the player (team 1) without a target, an enemy in flight (0x43e60, 0x45cb9)
        for _ in range(2):
            f = [random(), (f_clone, (i, v, rnd.choice([3000, 12000]))), (so, (ia.TEAM, v, 2)),
                 (so, (ia.TEAM, i, 1)), (so, (ia.TEAM, 0, 1)), (sb, (ia.TARGET + i, -1)),
                 (sb, (ia.TARGET + v, rnd.choice([0, -1]))), (f_far, (i, rnd.choice([2000, 9000])))]
            add(13, s, [i], f)
        # radio messages of a victory of the wingman (0x2d2b8)
        for a in (i, v):
            f = [random(), (f_clone, (i, v, 2000)), (sw, (0x662C, a)), (sb, (0xC30E + i, v)),
                 (sb, (0xC30E + v, rnd.choice([i, v, -1]))), (so, (ia.TEAM, 0, 1)),
                 (so, (ia.TEAM, v, rnd.choice([1, 2]))), (so, (ia.STATE, i, rnd.choice([-1, 9]))),
                 (sw, (0x3077, 0)), (sw, (0xAC, 0)), (f_pilot, (a, rnd.choice([2, 15])))]
            add(20, s, [i, 0], f)
            add(20, s, [v, a], f)
        # friend (team 1) in flight : music of the victory (0x7fff)
        f = [random(), (f_clone, (i, v, 3000)), (so, (ia.TEAM, v, 1)), (sw, (0x65A, 1)),
             (sw, (0x3077, 0)), (so, (ia.TEAM, i, 1)), (f_pilot, (i, rnd.choice([3, 7])))]
        add(10, s, [rnd.choice([0, v]), i], f)
        # shot of the wingman (662C) at a ship of team 1
        if k is not None:
            f = [random(), (sw, (0x662C, i)), (f_create, (k, 0x18, i, 0, 20)), (so, (ia.TEAM, 0, 1)),
                 (sw, (0xBA, 1)), (sw, (0xC430, 0)), (sw, (0xC432, 0))]
            for c in range(4):
                f.append((sw, (0xC85E + 2 * c, 0)))
            add(9, s, [k, 0, 2000, 0, 0, 256], f)
    # decoy fired by i (0x471a4), missile that hits (already a weapon or not)
    if v is not None:
        f = [random(), (f_create, (v, 0x1C, i, i, 3000)), (so, (ia.MANOEUVRE, i, 28)),
             (sb, (0xBEA8 + i, 0))]
        add(6, s, [i], f)
    if k is not None:
        f = [random(), (f_create, (k, 0x21, 0, 1, 5)), (sb, (0xAE75 + k, rnd.choice([0, 2]))),
             (sw, (0x6624, rnd.choice([0, 4]))), (sb, (0xC30E + k, rnd.choice([0, 1])))]
        add(4, s, [k], f)
        f = [random(), (f_create, (k, 0x21, 0, 1, 20)), (so, (0xBB8E, k, 5))]
        add(3, s, [k], f)
    # weapon 0x1B (pushed shot, 0x2e9a6), shot of the player without free place
    f = [random(), (sw, (0xC473 + 0x33 * i, 0x1B)), (so, (0xBB8E, i, 0)), (sb, (0xC477 + 0x33 * i, 0))]
    add(7, s, [i, 0], f)
    add(8, s, [i, 0], f)
    add(8, s, [0, 0], [random(), (f_full, ()), (f_shards, ())])
    # low health (aggressiveness), situation 6 and aggressiveness >= 30
    f = [random(), (sb, (ia.AGGRESSION + i, rnd.randint(25, 40))), (sb, (0xD22C + i, 5))]
    for c in range(4):
        f.append((sw, (0xC85E + 8 * i + 2 * c, 0)))
    add(13, s, [i], f)
    # records of objects, aggressiveness of the objects 12 and more
    for _ in range(2):
        if k is not None:
            add(19, s, [k, rnd.choice([0x18, 0x19, 0x1A, 0x1B, 0x21]) if rnd.random() < 0.3
                            else rnd.randint(0x22, 0x39), rnd.randint(-1, 9)], [random()])
            add(19, s, [k, 0x3B, -1], [random()])
        if v is not None:
            add(19, s, [v, rnd.choice(list(range(0x16)) + list(range(0x1C, 0x21))),
                            rnd.randint(-1, 9)], [random()])
    # wave : pilot records
    f = [random(), (sw, (0x660B, rnd.choice([0, 1]))), (sw, (0xAC, 0)), (sw, (0x3077, rnd.choice([0, 1])))]
    if rnd.random() < 0.5:
        f.append((sw, (0x9560, rnd.randint(0, 7))))
    for x in range(5, 13):
        f.append((sw, (0xC256 + 2 * x, rnd.choice([0, 0, 1]))))
    formation = rnd.choice([-1, -1, 0, 1])         # (same formation for the whole wave)
    for p in range(8):
        fp = 0x6E80 + 0x2A * p
        if rnd.random() < 0.1:
            f.append((sw, (fp, 0x16)))
        f += [(sw, (fp + 6, rnd.choice([2, 4, 8, 5, 7]))), (sw, (fp + 0x20, rnd.randint(0, 17))),
              (sb, (fp + 0x26, 0)), (sb, (fp + 0x28, formation)),
              (sb, (fp + 0x27, rnd.choice([-1, -1, 0]))), (sb, (fp + 0x1B, rnd.randint(0, 5)))]
    add(11, s, [], f)


def f_behind(m, v, i, d):
    """v behind i, at d, its nose on him (same axes)."""
    for a in (ia.RIGHT, ia.TOP, ia.FRONT):
        m.svec(a + 12 * v, m.vec(a + 12 * i))
    p, av = m.vec(ia.pv(i)), m.vec(ia.FRONT + 12 * i)
    m.svec(ia.pv(v), [ia.s32(x - ia.fmul(c, d << 8)) for x, c in zip(p, av)])


def f_side(m, v, i, d):
    """v at d from i, on his right."""
    p, dr = m.vec(ia.pv(i)), m.vec(ia.RIGHT + 12 * i)
    m.svec(ia.pv(v), [ia.s32(x + ia.fmul(c, d << 8)) for x, c in zip(p, dr)])


def f_far(m, i, d):
    """i at d from the player, in x."""
    p = m.vec(ia.pv(0))
    m.svec(ia.pv(i), [ia.s32(p[0] + (d << 8)), p[1], p[2]])


def f_shards(m):
    """Fragments (type 4) among the objects 0x22-0x29 : replaced by the shots of the player."""
    for k in range(0x22, 0x2A):
        if m.o(ia.TYPE, k) == 2:
            m.so(ia.TYPE, k, 4)


def f_create_near(m, v, j, d):
    """Ship v against j (at d from the contact)."""
    p = m.vec(ia.pv(j))
    r = m.o(ia.RADIUS, j) + m.o(ia.RADIUS, v) - d
    m.svec(ia.pv(v), [ia.s32(p[0] + (r << 8)), p[1], p[2]])
    m.sb(0xC078 + v, -1)
    m.sb(0xC078 + j, -1)


def apply(d, forcings):
    m = MemF(d, TABLES)
    for f, a in forcings:
        f(m, *a)
    return bytes(m.d)


class TropLong(Exception):
    pass


def playable(states, c):
    """Does the model play the case to the end (2 s at most, no error other than a branch
    not modelled) ? Else the case is discarded (forced state impossible : endless loop of the
    placement of a wave, zero vector of the camera...)."""
    import signal

    def alarm(*_):
        raise TropLong()
    op, s, forcings, args = c
    if op in PARTS:                    # (whole game : compared step by step)
        return True
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 2)
    try:
        d = apply(states[s], forcings) if forcings else states[s]
        OPS[op][1](MemT(d), args)
    except ia.NotModelled:
        pass
    except Exception:
        return False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    return True


LOTS = ROOT / "build/data/iat_lots"     # lots : states and cases (memory of the Falcon)
SIZE_BATCH = 6 << 20


def case(seed, ops):
    """Cases -> lots build/data/iat_lots/LOTn.BIN (at most 6 MB : states in 68000 order, then cases ;
    format of src/iat.s) ; the number of lots is written in LOTS.TXT."""
    states = load_states()
    rnd = random.Random(seed)
    lst = list_case(states, rnd, ops)
    n0 = len(lst)
    lst = [c for c in lst if playable(states, c)]
    if len(lst) != n0:
        print(f"{n0 - len(lst)} cases discarded (the model does not play them)")
    images = {}
    lots, batch, size = [], None, 0
    for op, s, forcings, args in lst:
        if s not in images:
            images[s] = state68.convert(states[s])
        corr = b""
        if forcings:
            im = state68.convert(apply(states[s], forcings))
            diff = [a for a in range(0x10000) if im[a] != images[s][a]]
            corr = b"".join(struct.pack(">HBB", a, im[a], 0) for a in diff)
        if batch is None or (s not in batch[0] and size + 0x10000 + len(corr) > SIZE_BATCH):
            batch, size = ([], []), 6
            lots.append(batch)
        if s not in batch[0]:
            batch[0].append(s)
            size += 0x10000
        script = encode_script(script_inputs(random.Random(args[1]), args[0])) if op in SCRIPTED \
            else b""
        batch[1].append(struct.pack(">HH6iH", op, batch[0].index(s), *[ia.s32(x) for x in args],
                                  len(corr) // 4) + corr + struct.pack(">I", len(script)) + script)
        size += 34 + len(corr) + len(script)
    LOTS.mkdir(parents=True, exist_ok=True)
    for f in LOTS.glob("*"):
        f.unlink()
    for n, (ets, cs) in enumerate(lots):
        data = bytearray(struct.pack(">H", len(ets)))
        for s in ets:
            data += images[s]
        data += struct.pack(">I", len(cs)) + b"".join(cs)
        (LOTS / f"LOT{n}.BIN").write_bytes(data)
        (LOTS / f"STATES{n}.TXT").write_text(" ".join(map(str, ets)))
    (LOTS / "LOTS.TXT").write_text(str(len(lots)))
    print(f"{len(states)} states, {len(lst)} case, {len(lots)} lots -> {LOTS.relative_to(ROOT)}")
    return lst


def read_output(fname):
    """Records of IAT.BIN : (code, value, displays, sounds, changed longs) ; one
    per case, plus one per step for the continuous steps (op 21)."""
    s = fname.read_bytes() if fname.exists() else b""
    p, res = 0, []
    while True:
        if p + 8 > len(s):
            break
        code, val, naff = struct.unpack_from(">hiH", s, p)
        p += 8
        disps = list(struct.unpack_from(">%dI" % naff, s, p))
        p += 4 * naff
        nson, ndiff = struct.unpack_from(">HI", s, p)
        p += 6
        diffs = [struct.unpack_from(">HI", s, p + 6 * k) for k in range(ndiff)]
        p += 6 * ndiff
        res.append((code, val, disps, nson, diffs))
    return res


def map_sizes():
    t = {}
    for a, n, size in state68.state_map():
        for k in range(n):
            t[(a + size * k) & 0xFFFF] = size
    return t


# Words read inside a long of the state map, handled apart by the 68030 : low word of the
# long +0xC of the classes (timer of the projectiles : read at +0xE) ; team of object -1 (BE92 : high
# word of the energy of ship 9, read at BE90).
ALIAS = {(state68.CLASSES + state68.TCLASS * k + 0xC, 2) for k in range(state68.NCLASSES)} | {
    (0xBE92, 2)} | {
    # (0x2c9c0, list of 10 weapons full : byte b + 0x37, in the starting word of the first
    # weapon of the next ship, written at b + 0x36 by the 68030)
    (0xC472 + 0x33 * i + 0x37, 1) for i in range(9)} | {
    # team of the objects 10-14 (bytes of the stages BEA8-BEB1, read apart : combat.i, team)
    (0xBE94 + 2 * i, 2) for i in range(10, 15)} | {
    # state of the objects 10-60 (in the places in formation, CA6A) : read before the type, without effect
    # on the result (0x2d349 : objects of type < 11 ; 0x2e7c5 : type < 12)
    (0xCA56 + 2 * i, 2) for i in range(10, 61)} | {
    # image pointer 769 (long written by 0x3f068, read as two words by 0x2244c)
    (0x769, 4)} | {
    # pointer +0x18 of the classes (script : a word ; images of the capital ships : long, two words)
    (state68.CLASSES + state68.TCLASS * k + 0x18, 4) for k in range(state68.NCLASSES)}


NAMES_FIELDS = None


def name_address(a):
    """Readable name of an address (array of the nearest object below)."""
    global NAMES_FIELDS
    if NAMES_FIELDS is None:
        NAMES_FIELDS = sorted((v, k) for k, v in vars(ia).items()
                             if k.isupper() and isinstance(v, int) and 0x100 <= v < 0x10000)
    best = None
    for v, k in NAMES_FIELDS:
        if v <= a:
            best = (v, k)
    return f"{a:04x}" + (f" ({best[1]}+{a - best[0]:x})" if best and a - best[0] < 0x300 else "")


def record_map(m, sizes, absent, conflicts, op):
    """Words and longs read or written by the model missing from the state map ; bytes inside a word."""
    for a, ts in m.access.items():
        for t in ts:
            if t in (2, 4) and sizes.get(a) != t and (a, t) not in ALIAS:
                absent.setdefault((a, t), op)
            if t == 1 and (a, 1) not in ALIAS:
                for b in (a - 1, a - 2, a - 3):
                    if sizes.get(b, 0) > a - b:
                        conflicts.setdefault(a, op)


STOPS = {}                              # continuous steps : branches not modelled met


def skip(output, r, n):
    """Skips the remaining records of a game (at most n : up to that of a branch
    not modelled, which ends it)."""
    while n > 0 and r < len(output):
        r += 1
        n -= 1
        if output[r - 1][0]:
            break
    return r


def continuous(m, image, output, r, nsteps, stats, examples, ident, op=CONTINUOUS):
    """Continuous steps : the model plays nsteps full steps in a row ; each step is compared with
    the record of the 68030 (state : that of the previous step + its changes). A branch not
    modelled stops the game (on both sides). Returns the index of the next record."""
    st = stats.setdefault(op, [0, 0, 0, 0])
    script = script_inputs(random.Random(ident[1][1]), nsteps) if op in SCRIPTED else None
    st[0] += 1
    final = bytearray(image)
    wrong = []
    for k in range(nsteps + 1):
        if r >= len(output):
            wrong.append(("output incomplete", k))
            break
        code, val, disps, nson, diffs = output[r]
        r += 1
        for a, v in diffs:
            struct.pack_into(">I", final, a, v)
        if k == nsteps:                     # (record of the end of the case)
            if code or diffs:
                wrong.append(("over", code, len(diffs)))
            break
        m.log, m.nsons = [], 0
        nm = None
        try:
            if op == STAGE and k == 0:
                mission.F_stage_trainsim(m)
            elif op == MISSION and k == 0:
                mission.F_mission(m, ident[1][2], ident[1][3])
            elif op in SCRIPTED:
                m.turn(script[k - (op in (STAGE, MISSION))])
                if ia.loop_turn(m) != val and not wrong:
                    wrong.append(("value", k, val))
            else:
                ia.F_5515(m)
        except ia.NotModelled as e:
            nm = str(e)
        except Exception as e:
            wrong.append(("model", k, repr(e)))
            r = skip(output, r, nsteps - k)
            break
        if nm is not None or code:
            if (nm is None) != (code == 0):
                wrong.append(("not modelled", k, code, nm))
            st[3] += 1
            STOPS[f"{nm} (step {k})"] = STOPS.get(f"{nm} (step {k})", 0) + 1
            if not code:
                r = skip(output, r, nsteps - k)
            break
        st[2] += 1
        att = state68.convert(bytes(m.d))
        if bytes(final) != att:
            gaps = [a for a in range(0x10000) if final[a] != att[a]]
            wrong.append(("state", k, len(gaps), [(name_address(a), final[a], att[a])
                                                  for a in gaps[:6]]))
        if disps != m.log:
            wrong.append(("displays", k, [hex(x) for x in disps], [hex(x) for x in m.log]))
        if nson != m.nsons:
            wrong.append(("sounds", k, nson, m.nsons))
        if wrong:
            r = skip(output, r, nsteps - k)
            break
    if wrong:
        st[1] += 1
        if len(examples) < 12:
            examples.append((OPS[op][0],) + ident + (wrong[:3],))
    return r


def compare():
    states = load_states()
    sizes = map_sizes()
    absent, conflicts = {}, {}
    stats, examples = {}, []
    incomplete = False
    for batch in range(int((LOTS / "LOTS.TXT").read_text())):
        data = (LOTS / f"LOT{batch}.BIN").read_bytes()
        ets = [int(x) for x in (LOTS / f"STATES{batch}.TXT").read_text().split()]
        k = 2 + 0x10000 * len(ets)
        n = struct.unpack_from(">I", data, k)[0]
        k += 4
        output = read_output(LOTS / f"OUTPUT{batch}.BIN")
        r = 0                            # next record
        for c in range(n):
            if r >= len(output):
                print(f"batch {batch} : output incomplete (case {c} of {n})")
                incomplete = True
                break
            op, sl, *args, npat = struct.unpack_from(">HH6iH", data, k)
            k += 30
            corr = [struct.unpack_from(">HB", data, k + 4 * j) for j in range(npat)]
            k += 4 * npat
            k += 4 + struct.unpack_from(">I", data, k)[0]       # (script of the inputs)
            s = ets[sl]
            origin = bytearray(data[2 + 0x10000 * sl:2 + 0x10000 * (sl + 1)])
            for a, v in corr:
                origin[a] = v
            # model : forced state (the forcings are replayed from the image, converted back to
            # little-endian)
            m = MemT(state68.invert(bytes(origin)) if corr else states[s], c)
            if op in PARTS:
                r = continuous(m, origin, output, r, args[0], stats, examples, (s, args, corr[:4]), op)
                record_map(m, sizes, absent, conflicts, op)
                continue
            code, val, disps, nson, diffs = output[r]
            r += 1
            nm = None
            try:
                rv = OPS[op][1](m, args)
            except ia.NotModelled as e:
                nm = str(e)
                rv = None
            record_map(m, sizes, absent, conflicts, op)
            st = stats.setdefault(op, [0, 0, 0])
            st[0] += 1
            wrong = []
            if nm is not None or code:
                st[2] += 1
                if (nm is None) != (code == 0):
                    wrong.append(("not modelled", code, nm))
            else:
                final = bytearray(origin)
                for a, v in diffs:
                    struct.pack_into(">I", final, a, v)
                att = state68.convert(bytes(m.d))
                if bytes(final) != att:
                    gaps = [a for a in range(0x10000) if final[a] != att[a]]
                    wrong.append(("state", len(gaps), [(name_address(a), final[a], att[a]) for a in gaps[:6]]))
                if rv is not None and ia.m16(rv) != ia.m16(val):
                    wrong.append(("value", val, rv))
                if disps != m.log:
                    wrong.append(("displays", [hex(x) for x in disps], [hex(x) for x in m.log]))
                if nson != m.nsons:
                    wrong.append(("sounds", nson, m.nsons))
            if wrong:
                st[1] += 1
                if len(examples) < 12:
                    examples.append((OPS[op][0], s, args, corr[:4], wrong))
    for op, (nb, f, nm, *over) in sorted(stats.items()):
        if op in PARTS:
            print(f"  {op:2d} {OPS[op][0]:24s} {nb:6d} games, {nm} steps compared, {f} gap(s)"
                  + f" ({over[0]} stopped by a branch not modelled"
                  + "".join(f" ; {n} : {x}" for x, n in sorted(STOPS.items())) + ")")
            continue
        print(f"  {op:2d} {OPS[op][0]:24s} {nb:6d} cases, {f} gap(s)"
              + (f" ({nm} not modelled)" if nm else ""))
    for x in examples:
        print("  ex.", x)
    if absent:
        print(f"  state map : {len(absent)} fields missing or of a different size :")
        for (a, t), op in sorted(absent.items())[:None if os.environ.get("ALL") else 40]:
            print(f"    {name_address(a)} size {t} (state map : {sizes.get(a)}) op {op}")
    if conflicts:
        print(f"  state map : {len(conflicts)} bytes read inside a word of the state map :")
        for a, op in sorted(conflicts.items())[:20]:
            print(f"    {name_address(a)} op {op}")
    return 1 if examples or incomplete else 0


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "case":
        seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        ops = set(int(x) for x in sys.argv[3].split(",")) if len(sys.argv) > 3 else set(OPS)
        case(seed, ops)
    else:
        sys.exit(compare())
