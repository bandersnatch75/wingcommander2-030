#!/usr/bin/env python3
# Profile of the memory accesses of the flight in 68030 (Unicorn, the same binary as aff68.py) : per routine,
# 16-bit words read and written per turn (bus of the Falcon's ST-RAM : an access of 4 bytes = 2
# words), and instructions executed. On the real Falcon, each word costs ~15 cycles (16-bit bus,
# bus stealing of the Videl in true colour : measure 2026-10-24), the instructions almost nothing : this profile
# predicts the real 030 better than Hatari's.
#   memprof68.py [OPPONENT [TURNS [SKIP]]] (SKIP=n : one frame every n turns ; default 1)
# DEFS=A,B : symbols defined for the assembly (variants, e.g. SCORE_SCREEN).
# CACHE=1 : data cache of the 68030 modelled (256 bytes, 16 lines of 16 bytes, direct
# mapping, one valid bit per long, write-through with allocation : CACR $3111 of the
# TOS 4.04) ; a read found in the cache costs nothing, every write goes on the bus.
# With the cache, estimated cost = 12.4 cycles per word + 4.9 per instruction : fitted on the real 030
# (kit of 2026-10-25 00:43, 8 placements : 54.0 ms per drawn turn, 17.16 without a frame) ; the
# routines are then sorted by this cost. MISSES=n : the n longs most often read outside the
# cache (nearest variable) : conflicts to avoid when placing the variables. With the cache, cost
# PLACEMENTS=n (default 8) : the cache is simulated for n relative placements drawn at random of the
# binary, the DGROUP, the stack and the buffers (offsets modulo 256 : on the Falcon they depend on
# the loading address and on the allocations) ; the words counted are the average : a change
# is no longer judged on a cache conflict specific to the placement of the trial bench.
# Cost also per display (hook disp_hook_r, subroutines included) and for the logic ;
# SUB=r1,r2... : the same for these routines (cost counted at the innermost one).
# The turns of the stage (launch) are not counted. Fake true colour screen (disp_tc) : the
# copy of the view takes the direct path, like VOL.PRG.
import bisect
import os
import random
import struct
import sys
from collections import Counter
from pathlib import Path

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.m68k_const import UC_M68K_REG_A7, UC_M68K_REG_D0, UC_M68K_REG_PC

sys.path.insert(0, str(Path(__file__).parent))
import aff68  # noqa: E402
import state68  # noqa: E402
import start_state  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import world  # noqa: E402
import test_ia68  # noqa: E402
import flight  # noqa: E402


CW, CI = 12.4, 4.9                                         # cycles per word, per instruction


def main():
    a = sys.argv[1:]
    opp = int(a[0]) if a else 0
    turns = int(a[1]) if len(a) > 1 else 100
    jump = int(a[2]) if len(a) > 2 else 1
    exe = (aff68.ROOT / "orig/gog/WC.EXE").read_bytes()
    m = world.World(start_state.state_falcon(exe, opp), flight.Tables.from_exe(exe))
    u = aff68.Aff68(state68.convert(bytes(m.d[:0x10000])))
    syms = aff68.symbols()
    names = {n: ad for ad, n in syms}
    adrs = [ad for ad, n in syms if "." not in n]
    nms = [n for ad, n in syms if "." not in n]
    u.mu.mem_write(0x600000, bytes(128000))              # fake true colour screen
    u.mu.mem_write(names["disp_tc"], struct.pack(">L", 0x600000))
    u.mu.mem_write(names["disp_tc_pal"], struct.pack(">L", 0x700000))
    lect, scr, ins = Counter(), Counter(), Counter()
    grp, gpile = Counter(), []                           # cost per display : (name, sp at the entry)
    sub = {names[r]: r for r in os.environ.get("SUB", "").split(",") if r}
    active = [False]

    def routine(pc):
        k = bisect.bisect_right(adrs, pc) - 1
        return nms[k] if k >= 0 else "?"

    cache = os.environ.get("CACHE") == "1"
    long_integer = os.environ.get("LONG") == "1"            # LONG=1 : a miss reads the whole long
    lacks = Counter()
    rng = random.Random(7)
    zones = (aff68.DGROUP, 0xF0000, 0x110000)              # (code, DGROUP, stack, the rest)

    class Cache:
        def __init__(self, shift):
            self.label, self.valid, self.shift = [-1] * 16, [0] * 16, shift

        def words(self, kind, ad, size, count):
            z = 2 if zones[1] <= ad < zones[2] else 0 if ad < zones[0] else 1 \
                if ad < aff68.DGROUP + 0x10000 else 3
            d = self.shift[z]
            words = 0
            a, over = ad, ad + size
            while a < over:
                ml = a & ~3
                n = min(over, ml + 4) - a
                mp = ml + d
                line, et, bit = (mp >> 4) & 15, mp >> 8, 1 << ((mp >> 2) & 3)
                if kind == 16:
                    if not (self.label[line] == et and self.valid[line] & bit):
                        words += 2 if long_integer else (n + 1) // 2
                        if count:
                            lacks[ml] += 1
                        if self.label[line] != et:
                            self.label[line], self.valid[line] = et, 0
                        self.valid[line] |= bit
                else:
                    words += (n + 1) // 2
                    if self.label[line] == et or (n == 4 and a == ml):
                        if self.label[line] != et:
                            self.label[line], self.valid[line] = et, 0
                        if n == 4 or self.valid[line] & bit:
                            self.valid[line] |= bit
                a += n
            return words

    nplac = int(os.environ.get("PLACEMENTS", "8"))
    caches = [Cache((0, 0, 0, 0))] + [Cache(tuple(4 * rng.randrange(64) for _ in range(4)))
                                      for _ in range(nplac - 1)]

    def in_cache(kind, ad, size):
        # 16-bit words going on the bus for this access (average of the placements)
        if not cache:
            return (size + 1) // 2
        return sum(c.words(kind, ad, size, i == 0) for i, c in enumerate(caches)) / len(caches)

    def access(mu, kind, ad, size, v, _):
        if active[0]:
            r = routine(mu.reg_read(UC_M68K_REG_PC))
            w = in_cache(kind, ad, size)
            (lect if kind == 16 else scr)[r] += w     # (UC_MEM_READ = 16)
            grp[gpile[-1][0] if gpile else "logique"] += CW * w

    def instr(mu, ad, size, _):
        if active[0]:
            ins[routine(ad)] += 1
            if gpile and mu.reg_read(UC_M68K_REG_A7) > gpile[-1][1]:
                gpile.pop()
            if ad == names["disp_hook_r"]:
                gpile.append((f"aff {mu.reg_read(UC_M68K_REG_D0) & 0xFFFF:04X}", mu.reg_read(UC_M68K_REG_A7)))
            elif ad in sub:
                gpile.append((sub[ad], mu.reg_read(UC_M68K_REG_A7)))
            grp[gpile[-1][0] if gpile else "logique"] += CI
    u.mu.hook_add(UC_HOOK_MEM_READ, access)
    u.mu.hook_add(UC_HOOK_MEM_WRITE, access)
    u.mu.hook_add(UC_HOOK_CODE, instr)
    world.init_screen(m)
    m.si_6e29 = m.w(0x8501) & 0xFFFF
    u.call("init")
    mission.F_stage_trainsim(m)
    u.call("stage")
    script = test_ia68.script_inputs(random.Random(1), turns)
    n = 0
    for t in range(turns):
        m.skip = t % jump != jump - 1
        u.mu.mem_write(u.addr["disp_skip"], bytes([1 if m.skip else 0]))
        m.turn(script[t])
        r = ia.loop_turn(m)
        active[0] = True
        u.call("turn", test_ia68.encode_script([script[t]]))
        active[0] = False
        n += 1
        if r:
            break
    tot = Counter()
    for c in (lect, scr):
        tot.update(c)
    T = sum(tot.values())
    I = sum(ins.values())
    print(f"{n} turns (one frame in {jump}) : {T / n:.0f} words per turn "
          f"(~{T / n * 15 / 16000:.1f} ms at 15 cycles a word, 16 MHz), {I / n:.0f} instructions")
    cost = Counter({r: CW * tot[r] + CI * ins[r] for r in set(tot) | set(ins)}) if cache else tot
    if cache:
        print(f"estimated cost : {(CW * T + CI * I) / n / 16000:.1f} ms per turn")
    print(f"{'routine':18s} {'words/turn':>9s} {'read':>7s} {'written':>7s} {'%':>5s} {'instr':>7s} {'ms':>6s}")
    if cache:
        print("per display (ms per turn) : " + ", ".join(
            f"{g} {v / n / 16000:.2f}" for g, v in grp.most_common(30)))
    nm = int(os.environ.get("MISSES", "0"))
    whole = sorted(syms)
    for ad, v in lacks.most_common(nm):
        k = bisect.bisect_right([a for a, _ in whole], ad) - 1
        print(f"  miss ${ad:06X} ({whole[k][1]}+{ad - whole[k][0]}, line {(ad >> 4) & 15}) {v / n:6.1f} per turn")
    C = sum(cost.values())
    for r, v in cost.most_common(40):
        print(f"{r:18s} {tot[r] / n:9.0f} {lect[r] / n:7.0f} {scr[r] / n:7.0f} {100 * v / C:5.1f} {ins[r] / n:7.0f}"
              f" {(CW * tot[r] + CI * ins[r]) / n / 16000:6.2f}")


if __name__ == "__main__":
    main()
