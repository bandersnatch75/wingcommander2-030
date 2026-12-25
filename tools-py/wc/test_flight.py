#!/usr/bin/env python3
# Checks the model of the flight (flight.py) against the original code run in the bench (bench.py), in the first flight
# of the campaign (scripts/mission1.txt) :
#  1) primitives called on random arguments ;
#  2) functions of the objects and of the commands called on random states of an object (afterburner, braking, drift,
#     spin, flags, sides, difficulty...) ;
#  3) real steps : each call made by the game while the player manoeuvres at random.
# In 2 and 3 the WHOLE data segment after the call is compared with the model's (SOUND, CURSOR, the stack under the call : what is outside the model).
# 0 gap expected. Usage : test_flight.py [N_RANDOM [STEPS [SEED]]]
import os
import random
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import bench
import overlays
import flight as f
from test_flight_shake import shake
from unicorn import UcError, UC_HOOK_CODE, UC_HOOK_BLOCK
from unicorn.x86_const import UC_X86_REG_EFLAGS

TABLES = f.Tables.from_exe((bench.ROOT / "orig/gog/WC2.EXE").read_bytes())
# BENCH_EXE=SO1.EXE (Special Operations 1) : the same tests on SO1.EXE, the models unchanged : every offset given here stays
# WC2.EXE's (X : the function's in SO1.EXE, somap.func) and the data segment is seen in WC2's layout (bench.dgroup and
# Original.call through somap.to_wc2 / to_other ; what SO1 has and WC2 has not is not seen). A gap : a change of SO1, or the map.
NAME = os.environ.get("BENCH_EXE", "WC2.EXE").upper()
OTHER = NAME != "WC2.EXE"
EXE = (bench.ROOT / "orig/gog" / NAME).read_bytes()
SCRIPT = bench.ROOT / "tools-py/wc/scripts" / {"SO1.EXE": "so1_mission1.txt", "SO2.EXE": "so2_mission1.txt"}.get(NAME, "mission1.txt")
if OTHER:
    import somap
    _PATH = bench.ROOT / "orig/gog" / NAME
    _raw = bench.Bench.dgroup
    bench.Bench.dgroup = lambda self: somap.to_wc2(_raw(self), _PATH, self.base + bench.DGROUP)
    bench.Bench.dgroup_raw = _raw
    f.CAMPAIGN = {"SO1.EXE": 1, "SO2.EXE": 2}[NAME]
if os.environ.get("MODEL_CAMPAIGN"):                        # (a control : the model with another campaign's rules than the executable's)
    f.CAMPAIGN = int(os.environ["MODEL_CAMPAIGN"])


def X(off):
    """WC2.EXE's file offset -> the executable's"""
    return somap.func(off, _PATH)[0] if OTHER else off
HDR = 0x1A00
OVERLAYS = {0x2BA20: 0x30440, 0x40360: 0x419F0, 0x47990: 0x4AB30}       # (file) begin -> end
if OTHER:                                                   # (its overlays matching those three, from its own table ; all of them :
    OVL_ALL = {v["file_off"]: v["file_off"] + v["size"] for v in overlays.overlays(EXE)}   #  where SEGMENTS's overlays are)
    OVERLAYS = {v["file_off"]: v["file_off"] + v["size"] for v in overlays.overlays(EXE)
                if any(v["file_off"] <= X(o + k) < v["file_off"] + v["size"] for o in OVERLAYS for k in (0, 0x40, 0xA00))}
                                                            # (points inside too : SO2's 0x40360, 0x403a0 map elsewhere)
RETURN = bench.SEG_BIOS * 16 + 0x400
SEG_KEYS = 0x56A0                       # code segment of 0x5e67, 0x6246 (jump tables)
SEGMENTS = ((SEG_KEYS, 0x7000), (0x7E00, 0x8300), (0x8DC0, 0xD770), (0xD770, 0x10150), (0x47990, 0x4AB30))      # code segments whose jump tables are used : begin, end
if OTHER:                                                   # (the same segment of the executable : by its index in the table)
    def _seg(off):
        w2 = (bench.ROOT / "orig/gog/WC2.EXE").read_bytes()
        overlays.HDR = HDR
        sw, so = overlays.segments(w2), overlays.segments(EXE)
        p = (off - HDR) // 16
        if (off - HDR) % 16 == 0 and p in sw:
            return HDR + so[sw.index(p)] * 16
        k = max(i for i, v in enumerate(sw) if v <= p)        # (inside one : the same distance from its start)
        return HDR + so[k] * 16 + (off - HDR - sw[k] * 16)
    def _range(a, e):
        w2 = (bench.ROOT / "orig/gog/WC2.EXE").read_bytes()
        if a >= w2.index(b"FBOV", HDR):                       # (an overlay : the executable's that holds its code)
            x = X(a + 0x40)
            for lo, hi in OVL_ALL.items():
                if lo <= x < hi:
                    return lo, hi
        return _seg(a), _seg(e)
    SEGMENTS = tuple(_range(a, e) for a, e in SEGMENTS)
REGS = ['ax', 'bx', 'cx', 'dx', 'si', 'di', 'bp', 'sp', 'cs', 'ds', 'es', 'ss', 'ip', 'fl']
END = 0xA0000


def wc2_range(lo, hi):
    """[(lo, hi)] : a range of the executable's data segment (the stack under sp...) -> [WC2's range that holds it]."""
    if not OTHER:
        return [(lo, hi)]
    shift, _ = somap.shifts(_PATH)
    x = np.nonzero((np.arange(0x10000) + shift >= lo) & (np.arange(0x10000) + shift < hi))[0]
    return [(int(x.min()), int(x.max()) + 1)] if len(x) else []


WORK = {0xF000, 0xF00C, 0xF018}                             # DGROUP offsets given as arguments (work vectors ; a test adds its own)


class Original:
    """The functions of WC2.EXE in the memory of the bench."""

    def __init__(self, b):
        self.b = b
        self.ds = (b.base + bench.DGROUP) * 16
        self.where = {}
        self.sounds, self.music = None, []

    def listen(self):
        """The sound driver's two entries put out, their calls noted (flight.play, flight.stop)."""
        if self.sounds is not None:
            return
        self.sounds = []
        b, mu = self.b, self.b.mu
        args = lambda n: struct.unpack(f"<{n}H", mu.mem_read(b.r('ss') * 16 + b.r('sp') + 4, 2 * n))

        def effect(*_):
            rec, _, flags, volume, pan, ident, prio = args(7)
            if OTHER:
                rec = somap.back(rec, _PATH)
            self.sounds.append((rec, flags, f.m16(volume), f.m16(pan), f.m16(ident), prio))

        def stopped(*_):
            self.sounds.append(("stop", f.m16(args(3)[2])))
        def piece(*_):
            self.music.append(tuple(f.m16(x) for x in args(3)))
        for off, code, h in ((0x806D, b"\xCB", piece), (0x13F4D, b"\xB8" + struct.pack("<H", f.HANDLE) + b"\x31\xD2\xCB", effect), (0x14324, b"\xCB", stopped)):
            a = self.lin(off)
            mu.mem_write(a, code)
            mu.hook_add(UC_HOOK_CODE, h, None, a, a)

    def put(self, d):
        """The data segment d (WC2's layout) written into the executable's (converted : somap.to_other)."""
        if OTHER:
            d = somap.to_other(d, bytes(self.b.mu.mem_read(self.ds, 0x10000)), _PATH, self.ds >> 4)
        self.b.mu.mem_write(self.ds, bytes(d))

    def dsa(self, off):
        """Linear address of the variable at WC2's DGROUP offset off (in the executable tested)."""
        return self.ds + (somap.data(off, _PATH)[0] if OTHER else off)

    def lin(self, off):
        """Linear address of the code at the file offset off (WC2.EXE's) ; None : its overlay is not in memory."""
        off = X(off)
        for o, end in OVERLAYS.items():
            if o <= off < end:
                code = EXE[off:off + 24]
                a = self.where.get(off)
                if a is None or bytes(self.b.mu.mem_read(a, 6)) != code[:6]:
                    mem = bytes(self.b.mu.mem_read(0, END))
                    a = mem.find(code[:6])          # (a far call further on is relocated ; 64 bytes alike at least : else
                    n = 64                          #  a stale piece of it, the overlay not loaded : its stub)
                    if a < 0 or mem.find(code[:6], a + 1) >= 0 or sum(
                            x == y for x, y in zip(mem[a:a + n], EXE[off:off + n])) < n - 16:
                        a = self.by_window(mem, off)
                    self.where[off] = a
                return a
        return self.b.base * 16 + off - HDR

    def stub(self, off):
        """(segment, offset) of the entry point of the overlay of the function off : its call loads the overlay."""
        off = X(off)
        for v in overlays.overlays(EXE):
            if off - v["file_off"] in v["entries"]:
                return self.b.base + v["seg"], 0x20 + 5 * v["entries"].index(off - v["file_off"])

    @staticmethod
    def by_window(mem, off, n=64):
        w = np.lib.stride_tricks.sliding_window_view(np.frombuffer(mem, np.uint8), n)
        k = (w == np.frombuffer(EXE[off:off + n], np.uint8)).sum(axis=1)
        return int(k.argmax()) if k.max() >= n - 16 else None

    def stack(self, nargs, sp=None):
        """The stack is in the data segment (SS = DS) : ignored from 0x400 bytes under the call to its arguments."""
        sp = ((self.b.r('sp') - 0x200) & 0xFFFE) - 4 - 2 * nargs if sp is None else sp
        if OTHER:                                           # (the executable's offsets -> WC2's layout)
            return [(somap.back(sp - 0x400, _PATH), somap.back(sp + 4 + 2 * nargs, _PATH))]
        return [(sp - 0x400, sp + 4 + 2 * nargs)]

    count = 3_000_000                                   # instructions at most in a call

    def call(self, off, words, d=None, after=None):
        """Far call (C convention) on the data segment d ; returns (dx:ax, data segment after). The memory and the
        registers are then given back (the manager of the overlays included)."""
        b, mu = self.b, self.b.mu
        saved = {r: b.r(r) for r in REGS}
        before = np.frombuffer(bytes(mu.mem_read(0, END)), np.uint8)
        if d is not None:
            if OTHER:
                d = somap.to_other(d, bytes(mu.mem_read(self.ds, 0x10000)), _PATH, self.ds >> 4)
            mu.mem_write(self.ds, bytes(d))
        if OTHER:                                       # (the work vectors given as arguments : their places in the executable)
            words = [somap.data(w & 0xFFFF, _PATH)[0] if w & 0xFFFF in WORK else w for w in words]
        stack = struct.pack(f"<HH{len(words)}H", RETURN & 0xF, RETURN >> 4, *[w & 0xFFFF for w in words])
        sp = ((saved['sp'] - 0x200) & 0xFFFE) - len(stack)
        mu.mem_write(saved['ss'] * 16 + sp, stack)
        a = self.lin(off)
        if a is not None and not os.environ.get("DIRECT") and self.stub(off):
            a = None                                        # (a function of an overlay : always through its entry, as the game : entered
                                                            #  in the buffer directly, the manager would not know it is on the stack, and
                                                            #  a callee's overlay may take its place : the return into other code, SO2's
                                                            #  key J ; DIRECT=1 : the old way)
        if a is None:
            cs, a = self.stub(off)
            a += cs * 16
        else:
            cs = next(((a - (X(off) - lo)) >> 4 for lo, hi in SEGMENTS if lo <= X(off) < hi), (a - 0x8000) >> 4)
        for r, v in (('sp', sp), ('ds', self.ds >> 4), ('es', self.ds >> 4), ('cs', cs), ('ip', a - cs * 16)):
            b.w(r, v)
        error = None
        if self.sounds is not None:
            self.sounds.clear()
            self.music.clear()
        last = []                                           # (TRACE_BLOCKS=1 : the last blocks run, on a call that does not return)
        frozen = []                                         # (the trace stops at the first block in the vectors : a jump to a null pointer)
        prev = []

        def trace(mu, x, n, u):
            if frozen:
                return
            last.append((x, b.r('cs')))
            if len(last) > 40:
                last.pop(0)
            if x < 0x400:
                frozen.append(bytes(mu.mem_read(prev[0], prev[1])) if prev else b"")
                frozen.append(prev[0] if prev else 0)
            prev[:] = [x, n]
        tb = os.environ.get("TRACE_BLOCKS") and mu.hook_add(UC_HOOK_BLOCK, trace)
        try:
            mu.emu_start(a, RETURN, count=self.count)
        except UcError as e:
            error = str(e)
        if tb:
            mu.hook_del(tb)
            if b.r('cs') * 16 + b.r('ip') != RETURN:
                where = lambda x: [hex(k) for k in [EXE.find(bytes(mu.mem_read(x, 12)))] if k >= 0]
                print("entered", f"{cs:04x}:{a - cs * 16:04x}", "stub" if self.lin(off) is None else "direct")
                print("blocks", [(hex(x), hex(c), *where(x)) for x, c in last])
                if frozen:                                  # (the block that jumped there, disassembled)
                    from capstone import Cs, CS_ARCH_X86, CS_MODE_16
                    print("jumped from", [f"{i.address:x} {i.mnemonic} {i.op_str}" for i in Cs(CS_ARCH_X86, CS_MODE_16).disasm(frozen[0], frozen[1])])
        if b.r('cs') * 16 + b.r('ip') != RETURN:
            error = f"no return from {off:06x} ({error}) at {b.r('cs'):04x}:{b.r('ip'):04x} = {b.r('cs') * 16 + b.r('ip') - self.b.base * 16 + HDR:x}"
        res = (b.r('dx') << 16) | b.r('ax')
        if after is not None and error is None:             # (after(bench) : what the call left, before it is given back)
            after(b)
        after = bytes(mu.mem_read(0, END))
        dg = after[self.ds:self.ds + 0x10000]
        if OTHER:
            dg = somap.to_wc2(dg, _PATH, self.ds >> 4)
        for p in np.unique(np.nonzero(np.frombuffer(after, np.uint8) != before)[0] >> 8):
            mu.mem_write(int(p) << 8, before[p << 8:(p + 1) << 8].tobytes())
        mu.ctl_flush_tb()                               # (overlays read over others : code already translated)
        for r in REGS:
            if r == 'fl':
                mu.reg_write(UC_X86_REG_EFLAGS, saved[r])
            else:
                b.w(r, saved[r])
        assert error is None, error
        return res, dg


class Report:
    def __init__(self):
        self.s = {}

    def note(self, name, ok, what=None):
        e = self.s.setdefault(name, [0, 0, None])
        e[0] += 1
        if not ok:
            e[1] += 1
            e[2] = e[2] or what

    def sounds(self, name, o, m, a):
        """The calls of the sound driver of the function just called."""
        if o.sounds or o.sounds is not None and m.sounds:
            self.note("~ sounds of " + name, o.sounds == m.sounds, (a, list(o.sounds), "model", m.sounds))

        if o.sounds is not None and (o.music or m.music):
            self.note("~ music of " + name, o.music == m.music, (a, list(o.music), "model", m.music))

    def show(self, title):
        print(title)
        for name, (n, wrong, ex) in sorted(self.s.items()):
            print(f"  {name:44s} {n:7d} calls, {wrong} gap(s)" + (f"\n     ex. {ex}" if ex else ""))
        return sum(e[1] for e in self.s.values())


def w32(x):
    return [x & 0xFFFF, (x >> 16) & 0xFFFF]


# --- 1) primitives ------------------------------------------------------------------------------------
def primitives(o, n, rnd, rep):
    t, s32 = TABLES, f.s32
    A, B, C = 0xF000, 0xF00C, 0xF018              # work vectors in the data segment (given back)
    d0 = o.b.dgroup()

    def number():
        return rnd.randint(-(k := rnd.choice([300, 70000, 2**24, 2**31 - 1])), k)

    def vector(k=None):
        k = k or rnd.choice([300, 70000, 2**20, 2**24])
        return [rnd.randint(-k, k) for _ in range(3)]

    def on(*vs):
        m = f.Mem(d0, t)
        for a, v in vs:
            m.svec(a, v)
        return m.d
    vec = lambda d, a: list(struct.unpack_from("<3i", d, a))
    for _ in range(n):
        x, y = number(), number()
        r = s32(o.call(0x10442, w32(x) + w32(y))[0])
        rep.note("fmul", r == f.fmul(x, y), (x, y, r))
        if y:
            r = s32(o.call(0x103B4, w32(x) + w32(y))[0])
            rep.note("fdiv", r == f.fdiv(x, y), (x, y, r))
        g = rnd.randint(-359, 359)
        rep.note("sine", s32(o.call(0x104B1, [g])[0]) == t.sin(g), g)
        rep.note("cosine", s32(o.call(0x1050D, [g])[0]) == t.cos(g), g)
        u, v = vector(), vector()
        rep.note("length", o.call(0x107BD, [A], on((A, u)))[0] == t.length(u), u)
        rep.note("dot", s32(o.call(0xDFF2, [A, B], on((A, u), (B, v)))[0]) == f.dot(u, v), (u, v))
        rep.note("cross", vec(o.call(0xE08D, [A, B, C], on((A, u), (B, v)))[1], C) == f.cross(u, v), (u, v))
        rep.note("normalise", vec(o.call(0xE14E, [A], on((A, u)))[1], A) == f.normalise(t, u), u)
        u, v = vector(256), vector(256)
        for off, yaw, name in ((0xE240, False, "pitch"), (0xE3C9, True, "yaw"), (0xE552, False, "roll")):
            d = o.call(off, [g, A, B], on((A, u), (B, v)))[1]
            rep.note("rotate, " + name, (vec(d, A), vec(d, B)) == tuple(f.rotate(t, g, u, v, yaw)), (g, u, v))


# --- 2, 3) functions : name -> (file offset, number of words of the arguments, model(m, arguments)) -----
def a32(a, k):
    return f.s32((a[k] & 0xFFFF) | (a[k + 1] & 0xFFFF) << 16)


FUNCTIONS = {
    "rotations": (0x49606, 1, lambda m, a: f.rotations(m, a[0])),
    "motion": (0x49691, 1, lambda m, a: f.motion(m, a[0])),
    "actuator of the AI": (0x2C51D, 1, lambda m, a: f.actuator(m, a[0])),
    "setpoint + delta": (0x2C7F5, 3, lambda m, a: f.change_setpoint(m, a[2], a32(a, 0))),
    "setpoint towards": (0x2C87A, 3, lambda m, a: f.setpoint_towards(m, a[2], a32(a, 0))),
    "afterburner": (0x2F945, 2, lambda m, a: f.afterburner(m, a[1], a[0])),
    "state": (0x40D6E, 2, lambda m, a: f.set_state(m, a[0], a[1])),
    "rotations of the player": (0x6169, 0, lambda m, a: f.rotations_player(m)),
    "stick on the keyboard": (0x5E67, 0, lambda m, a: f.stick_keyboard(m)),
    "throttle": (0x300C7, 1, lambda m, a: f.throttle(m, a[0])),
    "afterburner key": (0x30117, 0, lambda m, a: f.afterburner_key(m)),
}
VALUES = {"speed max": (0xD778, lambda m, i: f.speed_max(m, i) & 0xFFFF, 0xFFFF),
          "acceleration": (0xD8CD, lambda m, i: f.acceleration(m, i) & f.M, f.M)}
# outside the model :
SOUND = [(0xA54C, 0xA75A), (0xAE58, 0xAF70)]              # sound driver : its voices (14 bytes each ; written by 0x13db5-0x140ba) and its state ; the objects' last sounds (0x8595), never read
HANDLE = {n: [(0xC41A, 0xC41E)] for n in ("throttle", "afterburner key")}   # handle of the afterburner's sound, where it starts
CLOCK = [(0xD130, 0xD138), (0xD150, 0xD1D8)]     # written by the interrupts : 60 Hz clock (0x11770), keys held (0x11dbb)


def gaps(got, model, ignored):
    """Addresses that differ, outside the ignored ranges."""
    k = np.nonzero(np.frombuffer(got, np.uint8) != np.frombuffer(bytes(model), np.uint8))[0]
    if OTHER:                                           # (WC2's bytes without a place in the executable : not seen)
        k = k[somap.shifts(_PATH)[1][k] != 2]
    return [int(a) for a in k if not any(lo <= a < hi for lo, hi in ignored)]


def what(d, got, model, g, *more):
    return more + ([(f"{a:04x}", d[a], "->", got[a], "model", model[a]) for a in g[:12]],)


def classes(d):
    """Classes of the ships of this mission : a record with a speed and an acceleration."""
    m = f.Mem(d, TABLES)
    return [c for c in range(128) if f.CLASSES + f.RECORD * c + 0x40 < 0x4000
            and 0 < m.w(f.CLASSES + f.RECORD * c + f.C_SPEED) < 1000
            and 0 < m.l(f.CLASSES + f.RECORD * c + f.C_ACC) < 100000]


def functions(o, n, rnd, rep):
    o.listen()
    d0 = o.b.dgroup()
    ships = classes(d0)
    print("classes with a speed and an acceleration :", ships)
    for _ in range(n):
        for name, (off, nargs, model) in FUNCTIONS.items():
            player = nargs == 0 or name == "throttle"
            i = 0 if player or rnd.random() < 0.2 else rnd.randint(0, 9)
            m = f.Mem(d0, TABLES)
            shake(m, i, rnd, ships)
            a = {"afterburner": [rnd.randint(1, 10), i], "state": [i, rnd.randint(-1, 9)],
                 "throttle": [rnd.randint(-4, 4)]}.get(name, [i])
            if "setpoint" in name:
                a = w32(rnd.choice([0, 256, -256, rnd.randint(-2**17, 2**17)])) + [i]
            a = a[:nargs]
            before = bytes(m.d)
            got = o.call(off, a, before)[1]
            model(m, a)
            g = gaps(got, m.d, SOUND + o.stack(nargs))
            rep.note(name, not g, what(before, got, m.d, g, a, m.w(f.STATE + 2 * i)))
            rep.sounds(name, o, m, a)
        i = rnd.randint(0, 9)
        m = f.Mem(d0, TABLES)
        shake(m, i, rnd, ships)
        for name, (off, model, mask) in VALUES.items():
            r = o.call(off, [i], m.d)[0] & mask
            rep.note(name, r == model(m, i), (i, r, model(m, i)))


# --- 3) real steps ------------------------------------------------------------------------------------
def real_steps(o, nsteps, rnd, rep):
    b, mu = o.b, o.b.mu
    waiting, returns, hooked, moved = {}, {}, {}, {}

    def entry(name):
        off, nargs, model = FUNCTIONS[name]

        def h(mu, address, size, _):
            if hooked.get(name) != address or bytes(mu.mem_read(address, 6)) != EXE[X(off):X(off) + 6]:
                return
            sp = b.r('ss') * 16 + b.r('sp')
            ip, cs, *a = struct.unpack(f"<HH{nargs}h", mu.mem_read(sp, 4 + 2 * nargs))
            ret = cs * 16 + ip
            m = f.Mem(b.dgroup(), TABLES)
            waiting.setdefault(ret, []).append((name, a, bytes(m.d), m, b.r('sp')))
            if ret not in returns:
                returns[ret] = mu.hook_add(UC_HOOK_CODE, back, None, ret, ret)
        return h

    def back(mu, address, size, _):
        if not waiting.get(address):
            return
        name, a, before, m, sp = waiting[address].pop()
        FUNCTIONS[name][2](m, a)
        got = b.dgroup()
        g = gaps(got, m.d, SOUND + HANDLE.get(name, []) + CLOCK + o.stack(len(a), sp))
        rep.note(name, not g, what(before, got, m.d, g, b.step, a))
        for k, v in TAGS.get(name, ()):
            if v(f.Mem(before, TABLES), a):
                rep.note(f"{name}, {k}", not g)

    def hooks():
        for name, (off, _, _) in FUNCTIONS.items():
            a = o.lin(off)
            if a is not None and hooked.get(name) != a:
                hooked[name] = a
                if (name, a) not in moved:
                    moved[name, a] = mu.hook_add(UC_HOOK_CODE, entry(name), None, a, a)

    def mouse_hooks():
        """Mouse branch of 0x6246 (0x62fa -> 0x6593)."""
        wait = []

        def begin(mu, address, size, _):
            at = b.r('ss') * 16 + b.r('bp')
            w = lambda k: struct.unpack("<h", mu.mem_read(at - k, 2))[0]
            wait.append((b.r('sp'), w(0x12), w(0x10), w(0xE), f.Mem(b.dgroup(), TABLES)))

        def end(mu, address, size, _):
            if wait:
                sp, buttons, x, y, m = wait.pop()
                before = bytes(m.d)
                f.mouse(m, buttons, x, y)
                got = b.dgroup()
                g = gaps(got, m.d, SOUND + CLOCK + o.stack(16, sp))
                rep.note("mouse" + (", right button" if buttons & 2 else ""), not g,
                         what(before, got, m.d, g, buttons, x, y))
        for off, h in ((0x62FA, begin), (0x6593, end)):
            mu.hook_add(UC_HOOK_CODE, h, None, o.lin(off), o.lin(off))
    hooks()
    mouse_hooks()
    keys = ["up", "down", "left", "right", ".", ",", "insert", "delete", "pad5", "pad7", "pad3", "+", "-", "backspace",
            "tab", "tab"]
    s0, t0 = b.step, b.ticks
    while b.step < s0 + nsteps and b.ticks < t0 + 8 * nsteps and b.done is None:
        hooks()
        if b.ticks % 200 < 100:                         # 100 ticks of mouse, 100 of keyboard
            if b.ticks % 10 == 0:
                b.mouse_state[:] = [rnd.randint(0, 319), rnd.randint(0, 199), 2 if rnd.random() < 0.35 else 0]
        if b.ticks % 23 == 0:
            if rnd.random() < 0.25:
                b.press("shift", 30)
            b.press(rnd.choice(keys), rnd.randint(4, 40))
        b.tick()
    rep.note("(steps of the flight)", True)
    rep.s["(steps of the flight)"][0] = b.step - s0
    b.scrn()[0].save(bench.ROOT / "shots/test_flight_end.png")


TAGS = {"motion": (("afterburner", lambda m, a: m.w(f.STATE + 2 * a[0]) == 1),
                   ("ships (type >= 11)", lambda m, a: m.w(f.TYPE + 2 * a[0]) >= 11)),
        "rotations": (("not zero", lambda m, a: any(m.w(x + 2 * a[0]) for x in (f.PITCH, f.YAW, f.ROLL))),),
        "actuator of the AI": (("angle not zero", lambda m, a: any(
            m.w(x + 2 * a[0]) for x in (f.AIM_PITCH, f.AIM_YAW, f.AIM_ROLL))),)}


def main():
    n, steps, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 300), (2, 400), (3, 1))]
    rnd = random.Random(seed)
    b = bench.Bench()
    b.play(SCRIPT.read_text())
    o = Original(b)
    print({hex(x): hex(o.lin(x) or 0) for x in (0x49606, 0x2C51D, 0x40D6E)}, "step", b.step)
    wrong = 0
    for title, g, k in (("1) primitives, random arguments", primitives, n), ("2) functions, random states", functions, n),
                        ("3) real steps", real_steps, steps)):
        rep = Report()
        g(o, k, rnd, rep)
        wrong += rep.show(title)
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
