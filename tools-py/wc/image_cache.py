#!/usr/bin/env python3
# The reads of the image cache (pilots.i img_get) in a mission, by aff68 with DEFS=IMG_STRESS=SIZE : how many, how
# big, before the flight (what handle_l preloads, like the original's loading) and during it. A lower bound for the
# flight : aff68's quiet flight, the arrivals forced (NAV).
# Usage : image_cache.py SIZE SERIES MISSION TURNS
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
size, series, mission, turns = sys.argv[1:5]
os.environ.update(SERIES=series, MISSION=mission, NAV="150", QUIET="1", DEFS=f"IMG_STRESS={size}")
sys.argv = ["aff68.py", "c", turns]
import aff68  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.m68k_const import UC_M68K_REG_A2  # noqa: E402

phase, reads = ["start"], {}
cls = [c for c in vars(aff68).values() if isinstance(c, type) and hasattr(c, "function")][0]
orig_init, orig_call = cls.__init__, cls.call


def init(self, *a, **k):
    orig_init(self, *a, **k)
    syms = {n: ad for ad, n in aff68.symbols()}

    def fetch(mu, addr, sz, _):
        file, block, _k, _z, _o, n = struct.unpack(">HHHHLL", bytes(mu.mem_read(mu.reg_read(UC_M68K_REG_A2), 16)))
        reads.setdefault(phase[0], []).append((file, block, n))
    self.mu.hook_add(UC_HOOK_CODE, fetch, None, syms["img_fetch"], syms["img_fetch"])


def call(self, name, *a, **k):
    phase[0] = name
    return orig_call(self, name, *a, **k)


cls.__init__, cls.call = init, call
try:
    aff68.main()
except SystemExit:
    pass
for name, r in reads.items():
    print(f"{name} : {len(r)} reads, {sum(x[2] for x in r) // 1024} KB, largest {max(x[2] for x in r)}"
          + ("  " + " ".join(f"{f}:{b}" for f, b, _ in r[:30]) if name not in ("init", "stage", "mission") else ""))
