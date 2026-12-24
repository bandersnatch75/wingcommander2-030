#!/usr/bin/env python3
"""test_scenevm.py [N...] : the scene VM (scenevm.py) against WC2.EXE, op by op, while the original (bench) plays the
mission scripts N (the pending event of the first flight, as mission.script : 0x52fc3(N, 1)) ; default : those of the
campaign's missions. Each op : the model run from the memory before it (the original's writes recorded with their old
values) ; its writes against the original's, from one dispatch (0x4d5f4) to the next or to the return (yield).
Not compared : the scratch of the stack (below bp-30, the locals of the frame but the ip, the flags and the stack), what
the interrupts write (the clock, the music) ; ops not modelled yet : counted.
Env : TICKS (each script, default 3000), SHOW (gaps shown, default 5), OPS=1 : the count of each op, CALLS=1 : of each
engine function called, DEBUG=op (hex) : the model's and the original's writes at that op's gaps."""
import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_weapons as t
import flight as f
import scenevm as vm
from unicorn import UC_HOOK_BLOCK, UC_HOOK_MEM_WRITE, UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.x86_const import UC_X86_REG_CS, UC_X86_REG_IP

EXE = (Path(__file__).resolve().parents[2] / "orig/gog/WC2.EXE").read_bytes()
SIG = EXE[0x4d5f4:0x4d5f4 + 28]
DISPATCH, EXIT = 0x2AC4, 0x5192                         # offsets in the overlay 0x4ab30
CAMPAIGN = [100, 101, 102, 103, 104, 105, 106, 107, 112, 113, 114, 115, 118, 119, 130, 131, 132, 133, 144, 161, 230, 249]
VM_START, VM_END = 0x27F0, 0x5198                       # the function 0x4d320 in the overlay
HELPERS = {0x4D27C, 0x4D2CD, 0x4B300, 0x4B2C0, 0x16AC7}   # called and modelled inside scenevm (not engine calls)


def call_sites():
    """{offset in the overlay : (target in the file, length)} of the calls of 0x4d320."""
    import struct as st
    from addrmap import Exe, EXE2
    e = Exe(EXE2)
    out = {}
    for i in e.md.disasm(e.d[0x4ab30 + VM_START:0x4ab30 + VM_END], VM_START):
        if i.mnemonic == "lcall" and i.bytes[0] == 0x9A:
            off, sel = st.unpack("<HH", i.bytes[1:5])
            out[i.address] = (e.target(0x4ab30 + i.address, sel, off), i.size, 0)
        elif i.mnemonic == "lcall" and i.bytes[:2] == b"\xff\x1e":
            out[i.address] = (st.unpack("<H", i.bytes[2:4])[0], i.size, 0)   # (an indirect far call : its pointer, DEE6)
        elif i.mnemonic == "call" and i.bytes[0] == 0xE8:
            out[i.address] = (0x4ab30 + int(i.op_str, 16), i.size, int(e.d[0x4ab30 + i.address - 1] == 0x0E))
    return out


SITES = call_sites()
ISR = [(0xD130, 6), (0xA33A, 2), (0xA354, 2), (0xD116, 2), (0xA706, 2)]          # (DS) written by the interrupts (clock, counters)
ISR_LIN = [(0x181C8, 6)]                                # (linear : the timer's own variables, in its code segment)


class Ctx:
    """A call of 0x4d320 (its bp) : the op running, the memory before it, its engine calls."""

    def __init__(self, bp):
        self.bp = bp
        self.pending = None                             # (op, ip)
        self.old = {}
        self.calls = []                                 # [target, args, {addr : value after}, ax, dx]
        self.mask = None                                # (return offset, call record, sp) : inside an engine call
        self.unmasked = set()
        self.clock = []                                 # (address, word) : the clock as the VM read it


class Run:
    def __init__(self, o):
        self.o, self.b = o, o.b
        self.mu = self.b.mu
        self.ds = o.ds
        self.known = {}
        self.base = None
        self.inside = False
        self.stack = []                                 # Ctx, the innermost last
        self.count = collections.Counter()
        self.gaps = collections.Counter()
        self.left = collections.Counter()
        self.engine = collections.Counter()             # the engine's functions called by the ops
        self.shown = []
        self.hooks = []
        self.rnd3 = o.lin(0x16AAA)
        self.mu.hook_add(UC_HOOK_CODE, lambda *_: setattr(self, "inside", True), None, o.lin(0x5c5d), o.lin(0x5c5d))
        self.mu.hook_add(UC_HOOK_CODE, lambda *_: setattr(self, "inside", False), None, o.lin(0x5c62), o.lin(0x5c62))
        self.mu.hook_add(UC_HOOK_BLOCK, self.block)
        self.mu.hook_add(UC_HOOK_MEM_WRITE, self.write)
        self.mu.hook_add(UC_HOOK_MEM_READ, self.read, None, self.ds + vm.CLOCK, self.ds + vm.CLOCK + 3)
        self.skip = set()
        for a, n in ISR:
            self.skip.update(range(self.ds + a, self.ds + a + n))
        for a, n in ISR_LIN:
            self.skip.update(range(a, a + n))

    def live(self, a):
        return self.mu.mem_read(a, 1)[0]

    def sp(self):
        return self.b.r("ss") * 16 + self.b.r("sp")

    def write(self, mu, access, a, size, value, _):
        if not self.stack:
            return
        top = self.stack[-1]
        if top.pending is not None and not top.mask:
            pc = (mu.reg_read(UC_X86_REG_CS) * 16 + mu.reg_read(UC_X86_REG_IP)) & 0xFFFFF
            if not (self.base <= pc < self.base + VM_END or self.rnd3 <= pc < self.rnd3 + 0x40):
                return                                  # (an interrupt)
        for c in self.stack:
            if c.pending is None:
                continue
            for k in range(size):
                x = (a + k) & 0xFFFFF
                if x not in c.old:
                    c.old[x] = self.live(x)
                if c.mask:
                    c.mask[1][2][x] = None
                else:
                    c.unmasked.add(x)

    def read(self, mu, access, a, size, value, _):
        """The clock read by the op (not inside an engine call) : the model reads the same values."""
        if self.stack and self.stack[-1].pending is not None and not self.stack[-1].mask:
            pc = (mu.reg_read(UC_X86_REG_CS) * 16 + mu.reg_read(UC_X86_REG_IP)) & 0xFFFFF
            if self.base <= pc < self.base + VM_END:
                c = self.stack[-1]
                c.clock.append((a - self.ds, int.from_bytes(mu.mem_read(a, 2), "little")))

    def code(self, mu, a, size, _):
        """In 0x4d320 : an engine call of the innermost op : its arguments, the writes inside it masked until it
        returns (block : the overlay may come back elsewhere)."""
        if not self.stack or not self.inside:
            return
        c = self.stack[-1]
        if c.pending is None or c.mask:
            return
        site = SITES.get(a - self.base)
        if site and site[0] not in HELPERS:
            sp = self.sp()
            args = [int.from_bytes(mu.mem_read(sp + 2 * k, 2), "little") for k in range(site[2], site[2] + 8)]
            rec = [site[0], args, {}, 0, 0]
            c.calls.append(rec)
            c.mask = (a - self.base + site[1], rec, sp)

    def returned(self, mu, a, c):
        """The masked call of c back : at its return address in the overlay, wherever the overlay is now."""
        ret, rec, sp = c.mask
        if self.sp() < sp - 4:
            return
        if a != self.base + ret:
            if bytes(mu.mem_read(a, 6)) != EXE[0x4ab30 + ret:0x4ab30 + ret + 6] or \
                    bytes(mu.mem_read(a - ret + DISPATCH, 28)) != SIG:
                return
            self.rebase(mu, a - ret)
        for x in rec[2]:
            rec[2][x] = self.live(x)
        rec[3], rec[4] = self.b.r("ax"), self.b.r("dx")
        c.mask = None

    def rebase(self, mu, base):
        self.base = base
        for h in self.hooks:
            mu.hook_del(h)
        self.hooks = [mu.hook_add(UC_HOOK_CODE, self.event, True, base + DISPATCH, base + DISPATCH),
                      mu.hook_add(UC_HOOK_CODE, self.code, None, base + VM_START, base + VM_END),
                      mu.hook_add(UC_HOOK_CODE, self.event, False, base + EXIT, base + EXIT)]

    def block(self, mu, a, size, _):
        """Finds the overlay (where 0x4d5f4 is, again after each move) : hooks on the dispatch, the calls and the return
        (a dispatch is not always a block's start)."""
        if not self.inside:
            return
        if self.stack and self.stack[-1].mask:
            self.returned(mu, a, self.stack[-1])
            if self.stack[-1].mask is None:
                return
        k = self.known.get(a)
        if k is None:
            k = self.known[a] = bytes(mu.mem_read(a, 28)) == SIG
        elif k:
            k = bytes(mu.mem_read(a, 28)) == SIG
        if k and a - DISPATCH != self.base:
            self.rebase(mu, a - DISPATCH)               # (its dispatch hook fires on this instruction too)

    def event(self, mu, a, size, dispatch):
        """A dispatch (dispatch True) or the return of 0x4d320 : the op before it closed ; a call of 0x4d320 inside an
        engine call (op 89 : a scene) : a new context."""
        if not self.inside:
            return
        bp = self.b.r("ss") * 16 + self.b.r("bp")
        while self.stack and self.stack[-1].bp != bp and self.stack[-1].mask is None:
            self.stack.pop()                            # (left without its return seen)
        if not self.stack or self.stack[-1].bp != bp:
            self.stack.append(Ctx(bp))
        c = self.stack[-1]
        if c.pending is not None:
            self.close(c, None if dispatch else self.b.r("ax") & 0xFF)
        c.pending, c.old, c.calls, c.unmasked, c.clock = None, {}, [], set(), []
        if dispatch:
            ip = mu.mem_read(bp - 4, 4)
            seg, off = ip[2] | ip[3] << 8, ip[0] | ip[1] << 8
            c.pending = (mu.mem_read((seg * 16 + off) & 0xFFFFF, 1)[0], (seg, off))
        else:
            self.stack.pop()

    def ignored(self, x, bp):
        if x in self.skip:
            return True
        if bp - 0x1000 <= x < bp - 0x30:
            return True
        if bp - 0x1C <= x < bp and not (bp - 4 <= x < bp or bp - 0xE <= x < bp - 0xA):
            return True
        return False

    def close(self, c, ret):
        """The op of c over : at the next dispatch (ret None) or at the return of 0x4d320 (ret : al)."""
        bp = c.bp
        op, ip = c.pending
        self.count[op] += 1
        for x in c.calls:
            self.engine[x[0]] += 1
        m = vm.Mem(lambda a: c.old[a] if a in c.old else self.live(a), self.ds)
        m.bench_calls = [list(x) for x in c.calls]
        m.now = lambda: self.mu.mem_read(self.ds + vm.CLOCK, 4)
        m.clock_reads = list(c.clock)
        try:
            r = vm.step(m, bp)
        except vm.NotModelled as e:
            self.left[f"{op:02x} {e}"] += 1
            return
        bad = []
        if r != ret:
            bad.append(("return", r, ret))
        if len(m.calls) != len(c.calls) or any(x[0] != mc[0] or x[1][:len(mc[1])] != mc[1] for x, mc in zip(c.calls, m.calls)):
            bad.append(("calls", " ".join(f"{x[0]:x}{x[1]}" for x in m.calls), " ".join(f"{x[0]:x}{x[1][:5]}" for x in c.calls)))
        for x in sorted(set(m.writes) | c.unmasked):
            if self.ignored(x, bp):
                continue
            want = m.writes[x] if x in m.writes else m.after.get(x, c.old.get(x))
            got = self.live(x)
            if want is not None and want != got:
                bad.append((x, want, got))
        if bad and os.environ.get("DEBUG") and int(os.environ["DEBUG"], 16) == op:
            print(f"op {op:02x} at {ip[0]:04x}:{ip[1]:04x} bp {bp:05x} kind {m.w(bp + 6)} obj {[hex(vm.obj(m, k)) for k in range(3)]}")
            print("   model writes", " ".join(f"{x:05x}:{v:02x}" for x, v in sorted(m.writes.items()) if not self.ignored(x, bp)))
            print("   bench", " ".join(f"{x:05x}:{c.old[x]:02x}>{self.live(x):02x}" for x in sorted(c.unmasked) if not self.ignored(x, bp)))
            print("   calls", [(hex(x[0]), x[1][:4], x[3]) for x in c.calls])
        if bad:
            self.gaps[op] += 1
            if len(self.shown) < int(os.environ.get("SHOW", 5)):
                self.shown.append(f"op {op:02x} at {ip[0]:04x}:{ip[1]:04x} (bp {bp:05x}, ds {self.ds:05x}) : " + " ".join(
                    f"{x} {w} / {g}" if x in ("calls", "return") else
                    f"{x:05x}{'(ds+' + format(x - self.ds, '04x') + ')' if 0 <= x - self.ds < 0x10000 else ''} {w:02x}/{g:02x}"
                    for x, w, g in bad[:8]))


def start(n):
    """The original ready for script n (test_weapons.start) ; -1 : the introduction of a new game, with its speech (BENCH_EMS, from INTRO_AT ticks) ;
    -2 to -5 : the end of the first mission by that B0 (2 ejected, 3 the home ship lost, 4 died, 5 given up), from END_AT ticks."""
    if n >= 0:
        return t.start()
    if n < -1:
        import start_state
        start_state.use("m010")
        b = start_state.run()
        o = t.Original(b)
        b.mu.mem_write(o.ds + 0xB0, bytes([-n, 0]))
        while b.ticks < int(os.environ.get("END_AT", 1400)):
            b.tick()
        return o
    os.environ["BENCH_EMS"] = "1"
    b = t.bench.Bench()
    b.play("700 key esc\n800 key esc\n1700 click 160 137\n")
    camp = int(os.environ.get("CAMPAIGN", "0"))         # CAMPAIGN=1 : Special Operations 1's introduction (W[C9AE] kept at 1 : make_scene.py)
    if camp:
        c9ae = (b.base + t.bench.DGROUP) * 16 + 0xC9AE

        def keep(mu, *_):
            if int.from_bytes(mu.mem_read(c9ae, 2), "little") != camp:
                mu.mem_write(c9ae, camp.to_bytes(2, "little"))
        b.mu.hook_add(UC_HOOK_BLOCK, keep)
    while b.ticks < int(os.environ.get("INTRO_AT", 4100)):
        b.tick()
    o = t.Original(b)
    if os.environ.get("NO_AHEAD"):
        no_ahead(o)
    return o


def no_ahead(o):
    """NO_AHEAD=1 : no expanded memory for the lines read ahead (0x86df without a destination) : each said from its file (op B0 : 0x88c2), as on
    the Falcon. W[A92A] 0 during that call only : the images already there stay."""
    mu, at, back = o.b.mu, o.lin(0x86DF), []

    def word(a):
        return int.from_bytes(mu.mem_read(a, 2), "little")

    def enter(*_):
        sp = o.b.r("ss") * 16 + o.b.r("sp")
        if word(sp + 10) | word(sp + 12) == 0 and not back:     # (far return, name far, block, destination far)
            back.append((bytes(mu.mem_read(o.ds + 0xA92A, 2)), word(sp + 2) * 16 + word(sp)))
            mu.mem_write(o.ds + 0xA92A, b"\0\0")

    def leave(_, a, *__):
        if back and a == back[0][1]:
            mu.mem_write(o.ds + 0xA92A, back.pop()[0])

    mu.hook_add(UC_HOOK_CODE, enter, None, at, at)
    mu.hook_add(UC_HOOK_BLOCK, leave)


def play(o, run, n, ticks):
    b = o.b
    if n < 0:
        run.inside, t0 = True, b.ticks
        b.mu.ctl_remove_cache(0, 0x100000)              # (the scene's code already run, translated without the hooks)
        for k in filter(None, os.environ.get("KEYS", "").split(",")):     # (KEYS : as below, from INTRO_AT)
            at, name, *held = k.split(":")
            b.press(name, int(held[0]) if held else 4, when=t0 + int(at))
        while b.ticks < t0 + ticks:
            b.tick()
        return
    m = f.Mem(b.dgroup(), None)
    m.sb(0x7D9A, n)
    m.sw(0x7D9F, 1)
    m.sw(0x7DA3, 38)
    b.mu.mem_write(o.ds, bytes(m.d))
    t0 = b.ticks
    for k in filter(None, os.environ.get("KEYS", "").split(",")):     # KEYS=tick:name,... : keys pressed (ticks from the start)
        at, name, *held = k.split(":")                  # (tick:name:held ; 4 ticks : often between two polls, its release seen only)
        b.press(name, int(held[0]) if held else 4, when=t0 + int(at))
    while b.ticks < t0 + ticks and not (b.ticks > t0 + 50 and not run.inside):
        b.tick()


def main():
    ns = [int(x, 0) for x in sys.argv[1:]] or CAMPAIGN
    ticks = int(os.environ.get("TICKS", 3000))
    total = 0
    for n in ns:
        o = start(n)
        run = Run(o)
        play(o, run, n, ticks)
        done = sum(v for k, v in run.count.items() if not isinstance(k, tuple))
        left = sum(run.left.values())
        g = sum(run.gaps.values())
        total += g
        print(f"script {n} : {done} ops, {done - left} compared, {g} gap(s), {left} not modelled")
        for s in run.shown:
            print("   ", s)
        for k, v in run.gaps.most_common():
            print(f"    gaps op {k:02x} : {v}")
        for k, v in run.left.most_common(12):
            print(f"    left {k} : {v}")
        if os.environ.get("CALLS"):
            print("    engine :", " ".join(f"{k:x}:{v}" for k, v in sorted(run.engine.items())))
        if os.environ.get("OPS"):
            print("   ", sorted((f"{k:02x}" if isinstance(k, int) else str(k), v) for k, v in run.count.items()))
    print("total :", total, "gap(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
