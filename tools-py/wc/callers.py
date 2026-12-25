#!/usr/bin/env python3
"""Every call of a function of WC2.EXE (near and far, through the overlays' stubs) : callers.py ADR...  (file offsets).
Near calls : any E8 whose target is ADR (false hits possible) ; far calls : 9A resolved as calls.py / overlays.py do."""
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import overlays as ov

import os
D = (Path(__file__).resolve().parents[2] / "orig/gog" / os.environ.get("CALLERS_EXE", "WC2.EXE")).read_bytes()   # (SO1.EXE : its own)
OVS, SEGS = ov.overlays(D), ov.segments(D)
F = D.index(b"FBOV", ov.HDR)


def where(a):
    o = ov.find(OVS, a)
    return o["file_off"] if o else 0


def start(a):
    """The function a is in : the last prologue (55 8B EC / 55 89 E5 / 56 57 ... after a return) before it."""
    lo = where(a) or ov.HDR
    for x in range(a, max(lo, a - 0x3000) - 1, -1):
        if D[x:x + 3] in (b"\x55\x8b\xec", b"\x55\x89\xe5") and (x == lo or D[x - 1] in (0xCB, 0xC3, 0x90, 0) or D[x - 3] in (0xCA, 0xC2)):
            return x
    return 0


def callers():
    """{target : [call]}"""
    res = {}
    for o in OVS:
        for a, _, _, t in ov.calls(D, o):
            res.setdefault(t, []).append(a)
    entry = {(o["seg"], 0x20 + 5 * k): o["file_off"] + e for o in OVS for k, e in enumerate(o["entries"])}
    for a in range(ov.HDR, F - 4):
        if D[a] == 0x9A:
            off, seg = struct.unpack("<HH", D[a + 1:a + 5])
            t = entry.get((seg, off), ov.HDR + seg * 16 + off)
            if t < len(D):
                res.setdefault(t, []).append(a)
    for a in range(ov.HDR, len(D) - 3):
        if D[a] == 0xE8:
            t = a + 3 + struct.unpack("<h", D[a + 1:a + 3])[0]
            if where(t) == where(a):
                res.setdefault(t, []).append(a)
    return res


if __name__ == "__main__":
    c = callers()
    for t in sys.argv[1:]:
        t = int(t, 16)
        print("%06x :" % t, "  ".join("%06x (in %06x)" % (a, start(a)) for a in sorted(c.get(t, []))) or "none")
