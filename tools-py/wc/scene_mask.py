#!/usr/bin/env python3
# A SCENE.IN with parts replaced (scripts/scene_probe.sh : which parts the scenes read). Usage : scene_mask.py IN OUT [FROM-TO[:BYTE]]...
# (addresses in the PC's memory, hex ; the bytes replaced by BYTE, default 5A ; "exe" : where the memory equals WC2.EXE's image kept,
# the other bytes of the range only).
import sys
from pathlib import Path


def main():
    d = bytearray(Path(sys.argv[1]).read_bytes())
    for spec in sys.argv[3:]:
        r, _, v = spec.partition(":")
        a, b = (int(x, 16) for x in r.split("-"))
        val = int(v, 16) if v else 0x5A
        for i in range(a, b):
            d[772 + i] = val
    Path(sys.argv[2]).write_bytes(d)


if __name__ == "__main__":
    main()
