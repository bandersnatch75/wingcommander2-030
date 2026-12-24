#!/usr/bin/env python3
# The joypad's records of a -DPAD_LOG version (VOLJL.PRG : PADLOG.BIN, inputs.i pl_step) : at each step, the VBL's
# samples since the previous step, those with a direction, their directions or'ed / and'ed, the step's own read,
# the keyboard's arrows. Summary : steps with a direction held (pad or keyboard), the samples per step, how often a
# held direction was missed by a sample or by the step's read, and the runs of the held direction (flicker).
# Usage : padlog.py PADLOG.BIN [-v]
import struct
import sys
from collections import Counter

d = open(sys.argv[1], "rb").read()
n = struct.unpack(">L", d[:4])[0]
recs = [d[4 + 6 * k:10 + 6 * k] for k in range(n)]
DIRS = "UDLR"


def dirs(b):
    return "".join(c for i, c in enumerate(DIRS) if b >> i & 1) or "-"


print(f"{n} steps")
print("samples per step :", sorted(Counter(r[0] for r in recs).items()))
pad = [r for r in recs if (r[2] | r[4]) & 0x0F]
kb = [r for r in recs if r[5] & 0x0F]
print(f"steps with a joypad direction : {len(pad)} ; with a keyboard arrow : {len(kb)}")
if pad:
    part = sum(1 for r in pad if r[1] < r[0])
    own = sum(1 for r in pad if not r[4] & 0x0F)
    flick = sum(1 for r in pad if (r[2] & 0x0F) != (r[3] & 0x0F))
    print(f"  steps where some samples saw no direction : {part} ({100 * part // len(pad)} %)")
    print(f"  steps where the step's own read saw none : {own} ({100 * own // len(pad)} %)")
    print(f"  steps where the samples' directions differ (or != and) : {flick} ({100 * flick // len(pad)} %)")
    runs, cur, length = Counter(), None, 0
    for r in recs:
        v = (r[2] | r[4]) & 0x0F
        if v == cur:
            length += 1
        else:
            if cur:
                runs[length] += 1
            cur, length = v, 1
    print("  runs of the same direction (steps : how many) :", sorted(runs.items())[:20])
if "-v" in sys.argv:
    for k, r in enumerate(recs):
        print(f"{k:5d} n {r[0]:2d} seen {r[1]:2d} or {dirs(r[2]):4s} and {dirs(r[3]):4s} step {dirs(r[4]):4s}"
              f"{' A' if r[4] & 0x80 else '  '} kb {dirs(r[5])}")
