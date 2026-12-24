#!/usr/bin/env python3
# The PC's memory where the original starts a scene (0x4be0d, the gameflow's file loaded), for SCENE.PRG (src/play.s) : data of the player's
# copy : never distributed. Usage : make_scene.py N OUT (N : an incident, as scene_trace.py ; -1 : the introduction of a new game).
# OUT : DS, sp (big-endian words), the DAC (768 bytes), the memory 0-A0000. CAMPAIGN=1 (-1 only) : WC2.EXE on Special Operations 1's
# files (W[C9AE], the campaign's number, kept at 1 from the click on : STARTGLB.001, GAMEFLOW.S01... ; SO1.EXE sets 1 there) : the
# memory in WC2's layout (docs/analysis.md "Special Operations 1").
import os
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import test_weapons as t
import flight as f
from unicorn import UC_HOOK_BLOCK


def main():
    n, out = int(sys.argv[1]), Path(sys.argv[2])
    if n >= 0:
        o = t.start()
        b = o.b
    else:
        b = t.bench.Bench()
        o = None
    got, sign = [], t.EXE[0x4BE0D:0x4BE0D + 12]

    camp = int(os.environ.get("CAMPAIGN", "0"))
    clicked = []
    C9AE = (b.base + t.bench.DGROUP) * 16 + 0xC9AE

    def block(mu, a, size, _):
        if camp and clicked and int.from_bytes(mu.mem_read(C9AE, 2), "little") != camp:
            mu.mem_write(C9AE, camp.to_bytes(2, "little"))
        if not got and bytes(mu.mem_read(a, 12)) == sign:
            ds = b.r("ds")
            got.append(struct.pack(">HH", ds, b.r("sp")) + bytes(b.dac) + bytes(mu.mem_read(0, 0xA0000)))

    b.mu.hook_add(UC_HOOK_BLOCK, block)
    if n >= 0:
        m = f.Mem(b.dgroup(), None)
        m.sb(0x7D9A, n)
        m.sw(0x7D9F, 1)
        m.sw(0x7DA3, 38)
        b.mu.mem_write(o.ds, bytes(m.d))
        end = b.ticks + 2000
    else:
        b.play("700 key esc\n800 key esc\n1700 click 160 137\n")
        clicked.append(1)
        end = b.ticks + 4000
        if got:
            print("(a scene before the click)")
    while not got and b.ticks < end:
        b.tick()
    assert got, "0x4be0d not called"
    out.write_bytes(got[0])
    print(n, out, "DS %04x sp %04x" % struct.unpack(">HH", got[0][:4]), "clock", [int.from_bytes(b.mu.mem_read((b.base + t.bench.DGROUP) * 16 + 0xD130, 4), "little"), b.ticks])


main()
