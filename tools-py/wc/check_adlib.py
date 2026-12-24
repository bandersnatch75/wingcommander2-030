#!/usr/bin/env python3
# Checks adlib.py (the AdLib driver, STRAX.DRV block 1) against the original : the bench plays the game with
# the AdLib (WC2.CFG "v a904", GOG's : A52C = 2 ; bench.opl records the writes to 388h / 389h) ; each
# call of a driver's entry from outside the driver (the game's sound, the 60 Hz interrupt) is replayed on
# the model with the same arguments, in order ; after each : the OPL's writes since the previous one and the
# driver's state (its block, 0x2E-0x237) compared. The model starts from the original's block at the first
# call after the driver's start. The 60 Hz interrupt is held while the driver runs (its calls atomic, as on
# the Falcon). Usage : check_adlib.py [-s SCRIPT] [-v] TICKS
import argparse
import os
import struct
import sys
from pathlib import Path

from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("BENCH_CFG", "v a904")
import bench  # noqa: E402
import adlib as A  # noqa: E402

NOTE_PTR = 0xAE54                            # DGROUP : the driver's entry 5 (far), set when it is loaded
ENTRY_NOTE = 0x74D
# entry -> name, arguments (words from sp + 4 : the last pushed first)
ENTRIES = {0x28D: ("start", 2), 0x379: ("silence", 0), 0xDDD: ("tick", 0), 0x74D: ("note", 3),
           0xB61: ("control", 3), 0xA75: ("bend", 3), 0xCAC: ("program", 2), 0x2DF: ("port", 1)}
COMPARED = range(0x2E, 0x237)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticks", type=int)
    ap.add_argument("-s", "--script")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    b = bench.Bench()
    ds = b.base + bench.DGROUP
    st = {"m": None, "k": 0, "ev": None, "n": 0, "calls": {}, "gap": None, "seg": None, "base": None}
    opl = b.opl

    def word(o):
        return struct.unpack("<H", b.mu.mem_read(b.mu.reg_read(bench.UC_X86_REG_SS) * 16
                                                 + ((b.r('sp') + o) & 0xFFFF), 2))[0]

    def fb(seg, off):
        return b.mu.mem_read((seg * 16 + off) & 0xFFFFF, 1)[0]

    def block():
        return bytes(b.mu.mem_read(st["base"], 0xEFE))

    def verify():
        m, ev = st["m"], st["ev"]
        if ev is None:
            return True
        now = block()
        sent = opl[st["k"]:]
        sent = [(r, v) for _, r, v in sent]
        gap = [x for x in COMPARED if m.d[x] != now[x]]
        if m.out == sent and not gap:
            return True
        name, args, t = ev
        lines = [f"event {st['n'] - 1} (tick {t}) {name} {[hex(x) for x in args]} : gap",
                 "  OPL original : " + " ".join(f"{r:02x}={v:02x}" for r, v in sent),
                 "  OPL model    : " + " ".join(f"{r:02x}={v:02x}" for r, v in m.out)]
        if gap:
            lines.append("  state : " + ", ".join(f"{x:03x} {now[x]:02x}/{m.d[x]:02x}" for x in gap[:24]))
        st["gap"] = "\n".join(lines)
        b.done = "gap"
        b.mu.emu_stop()
        return False

    def arrive(name, args):
        st["calls"][name] = st["calls"].get(name, 0) + 1
        if name in ("start", "port"):
            st["init"] = True                    # (the model starts after : from the original's block)
            st["m"] = None
            st["ev"] = None
            return
        if st["m"] is None:
            st["m"] = A.Drv(block(), fb)
        elif not verify():
            return
        m = st["m"]
        m.out = []
        st["ev"], st["k"] = (name, args, b.ticks), len(opl)
        st["n"] += 1
        try:
            if name == "tick":
                A.tick(m)
            elif name == "silence":
                A.silence(m)
            elif name == "program":
                A.program(m, args[1], args[0])
            else:                                # note (c, n, vel), control (c, n, val), bend (c, lo, hi)
                getattr(A, name)(m, args[2], args[1], args[0])
            if a.verbose:
                print(f"event {st['n'] - 1} (tick {b.ticks}) {name} {[hex(x) for x in args]}")
        except (AttributeError, AssertionError, RuntimeError, IndexError) as ex:
            st["gap"] = f"event {st['n'] - 1} (tick {b.ticks}) {name} : not modelled ({ex!r})"
            b.done = "gap"
            b.mu.emu_stop()

    def entry(mu, addr, size, off):
        if word(2) != st["seg"]:                 # (a call from the driver itself : nested)
            name, n = ENTRIES[off]
            arrive(name, [word(4 + 2 * k) for k in range(n)])

    def at_tick(b):
        if st["seg"] is None:
            o, sg = struct.unpack("<HH", b.mu.mem_read(ds * 16 + NOTE_PTR, 4))
            if sg and o >= ENTRY_NOTE:
                base = sg * 16 + o - ENTRY_NOTE
                st["seg"], st["base"] = sg if o == ENTRY_NOTE else None, base
                for off in ENTRIES:
                    b.mu.hook_add(UC_HOOK_CODE, entry, off, base + off, base + off)
                print(f"driver at {sg:04x}:{o - ENTRY_NOTE:04x} (tick {b.ticks})")

    b.at_tick.append(at_tick)
    deliver = b.deliver

    def atomic():
        """The 60 Hz interrupt waits while the driver runs."""
        if not (8 in b.pending and st["seg"] is not None and b.r('cs') == st["seg"]):
            deliver()

    b.deliver = atomic
    if a.script:
        b.play(Path(a.script).read_text())
    while b.ticks < a.ticks and b.done is None:
        b.tick()
    if st["gap"] is None and st["m"] is not None:
        verify()
    print("  " + ", ".join(f"{k} {v}" for k, v in sorted(st["calls"].items())))
    if st["gap"]:
        print(st["gap"])
        return 1
    print(f"AdLib : {st['n']} events, {len(opl)} OPL writes (tick {b.ticks}) : 0 gap")
    return 0


if __name__ == "__main__":
    sys.exit(main())
