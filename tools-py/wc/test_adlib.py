#!/usr/bin/env python3
# The AdLib driver (STRAX.DRV block 1) run alone in Unicorn against adlib.py : random calls (programs among
# all the timbres, the rhythm one and the layer included ; notes, velocities, controllers 1 / 7 / 121 / 123,
# bends, the 60 Hz interrupt, the silence), the OPL's writes and the driver's block compared after each.
# Covers the branches the game's runs do not reach (check_adlib.py : the rhythm mode, the layer) ; never reached
# with these timbres : rhythm voices 7-10 (only the bass drum, 6), the level's clamps (no sensitivity that high),
# a bend on a voice without a timbre.
# -6 : src/adlib.i (the 68030, adlib68.py) too, against the original : the same writes and state.
# Usage : test_adlib.py [-6] [N [SEED]]
import random
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_INSN, UC_MODE_16, Uc
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS,
                               UC_X86_REG_DX, UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

sys.path.insert(0, str(Path(__file__).parent))
import adlib as A  # noqa: E402
from container import block  # noqa: E402

DRV, TIM, STK, STUB = 0x1000, 0x2000, 0x3000, 0x0F00    # segments
ENTRY = {"start": 0x28D, "silence": 0x379, "tick": 0xDDD, "note": 0x74D, "control": 0xB61, "bend": 0xA75,
         "program": 0xCAC}


class Orig:
    def __init__(self, drv, tim):
        u = self.u = Uc(UC_ARCH_X86, UC_MODE_16)
        u.mem_map(0, 0x40000)
        u.mem_write(DRV * 16, drv)
        u.mem_write(TIM * 16, tim)
        u.mem_write(STUB * 16, b"\xf4\xcf")               # hlt (the return) ; iret (the chained vector)
        u.mem_write(DRV * 16 + 0x1C, struct.pack("<HH", 1, STUB))
        self.out, self.reg, self.pit, self.lo = [], 0, 0xFFFF, 0
        u.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        u.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    def _in(self, u, port, size, _):
        if port == 0x40:                                  # (the waits : the counter, low then high byte, runs
            self.lo ^= 1                                  #  fast)
            if self.lo:
                self.pit = (self.pit - 0x100) & 0xFFFF
                return self.pit & 0xFF
            return self.pit >> 8
        return 0xFF

    def _out(self, u, port, size, value, _):
        if port == 0x388:
            self.reg = value & 0xFF
        elif port == 0x389:
            self.out.append((self.reg, value & 0xFF))

    def call(self, off, args, interrupt=False):
        """A far call (pascal : the arguments pushed in order) ; the interrupt : flags, cs, ip."""
        u = self.u
        sp = 0xFFF0
        words = list(args)
        for w in words:
            sp -= 2
            u.mem_write(STK * 16 + sp, struct.pack("<H", w & 0xFFFF))
        if interrupt:
            sp -= 2
            u.mem_write(STK * 16 + sp, struct.pack("<H", 0x0002))
        sp -= 4
        u.mem_write(STK * 16 + sp, struct.pack("<HH", 0, STUB))
        for r, v in ((UC_X86_REG_SS, STK), (UC_X86_REG_SP, sp), (UC_X86_REG_DS, 0x777), (UC_X86_REG_ES, 0x777),
                     (UC_X86_REG_CS, DRV), (UC_X86_REG_IP, off)):
            u.reg_write(r, v)
        self.out = []
        u.emu_start(DRV * 16 + off, STUB * 16, count=2_000_000)
        assert u.reg_read(UC_X86_REG_CS) == STUB, "not back"
        return self.out

    def block(self):
        return bytes(self.u.mem_read(DRV * 16, 0x26A))


def main():
    argv = [a for a in sys.argv[1:] if a != "-6"]
    m68 = "-6" in sys.argv
    n = int(argv[0]) if argv else 20000
    rnd = random.Random(int(argv[1]) if len(argv) > 1 else 1)
    drv, tim = block("STRAX.DRV", 1), block("WING2.TIM", 1)
    o = Orig(drv, tim)

    def fb(seg, off):
        return o.u.mem_read((seg * 16 + off) & 0xFFFFF, 1)[0]

    o.call(ENTRY["start"], [TIM, 0])         # (a far pointer : the segment pushed first, then the offset)
    m = A.Drv(o.u.mem_read(DRV * 16, len(drv)), fb)
    m.out = []
    u = None
    if m68:
        import adlib68
        u = adlib68.AdLib68(drv, tim)
    progs = [tim[1 + 48 * k + 0x2F] for k in range(tim[0])]
    rare = [44, 127, 1]
    counts = {}

    def step(i, name, args):
        counts[name] = counts.get(name, 0) + 1
        got = o.call(ENTRY[name], args, interrupt=(name == "tick"))
        m.out = []
        if name == "tick":
            A.tick(m)
        elif name == "silence":
            A.silence(m)
        else:
            getattr(A, name)(m, *args)
        now = o.block()
        gap = [x for x in range(0x2E, 0x237) if now[x] != m.d[x]]
        out68, gap68 = None, []
        if u:
            d = {"note": args, "control": args, "bend": args, "program": args}.get(name, ())
            out68 = u.call(name, d)
            b68 = u.block()
            gap68 = [x for x in range(0x2E, 0x237) if now[x] != b68[x]]
            if list(u.regs()[:len(d)]) != [x & 0xFFFFFFFF for x in d] and d:
                gap68.append(-1)
        if got != m.out or gap or (u and (out68 != got or gap68)):
            print(f"call {i} {name} {args} : gap")
            print("  OPL original : " + " ".join(f"{r:02x}={v:02x}" for r, v in got))
            print("  OPL model    : " + " ".join(f"{r:02x}={v:02x}" for r, v in m.out))
            if gap:
                print("  state : " + ", ".join(f"{x:03x} {now[x]:02x}/{m.d[x]:02x}" for x in gap[:24]))
            if u:
                print("  OPL 68030    : " + " ".join(f"{r:02x}={v:02x}" for r, v in out68))
                if gap68:
                    print("  68030 : " + ", ".join(f"{x:03x} {now[x]:02x}/{b68[x]:02x}" if x >= 0
                                                    else "registers not kept" for x in gap68[:24]))
            return False
        if name == "silence":                             # (the silence leaves no voice : start again)
            o.call(ENTRY["start"], [TIM, 0])
            m.d[:] = o.u.mem_read(DRV * 16, len(drv))
            if u:                                         # (the 68030's start : once, from the file ; here
                u.u.mem_write(u.syms["ad_st"], bytes(m.d[:adlib68.make_music.ADLIB_STATE]))  # the state)
        return True

    # directed first : the rhythm mode entered (program 44), the bass drum, notes off : the mode left (0xbe6)
    for name, args in (("program", (2, 44)), ("note", (2, 36, 100)), ("tick", ()), ("note", (2, 36, 0)),
                       ("control", (2, 0x7B, 0)), ("note", (3, 60, 90)), ("tick", ())):
        if not step(-1, name, args):
            return 1
    for i in range(n):
        k = rnd.random()
        c = rnd.choice([1, 2, 3, 4, 5, 6, 10, 11, 12, 16, 20])
        if k < 0.12:
            p = rnd.choice(rare) if rnd.random() < 0.3 else rnd.choice(progs + [0x7F, 200])
            name, args = "program", (c, p)
        elif k < 0.55:
            name, args = "note", (c, rnd.choice([0, 12, 24, 36, 48, 60, 72, 96, 108, 127, rnd.randrange(128)]),
                                  rnd.choice([0, 0, 1, 40, 64, 100, 127, rnd.randrange(128)]))
        elif k < 0.65:
            name, args = "control", (c, rnd.choice([1, 7, 7, 0x79, 0x7B, 10]), rnd.randrange(128))
        elif k < 0.72:
            name, args = "bend", (c, rnd.randrange(128), rnd.choice([0, 0x20, 0x40, 0x60, 0x7F, rnd.randrange(128)]))
        elif k < 0.999:
            name, args = "tick", ()
        else:
            name, args = "silence", ()
        if not step(i, name, args):
            return 1
    print(f"{n} calls ({', '.join(f'{k} {v}' for k, v in sorted(counts.items()))}) : 0 gap")
    return 0


if __name__ == "__main__":
    sys.exit(main())
