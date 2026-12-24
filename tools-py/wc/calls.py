#!/usr/bin/env python3
# Far calls (9A off seg) to an address of WC.EXE (file offset), in the image and in
# the overlays (segments not relocated : linear address = seg*16 + off = file - HDR) ; an
# overlay function is called through its stub (seg of the stub, offset of the entry point).
# Usage : calls.py FILE_ADDRESS...
import re, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from overlays import HDR, overlays, find

def calls_to(d, ovs, target):
    lin = target - HDR
    targets = set()
    o = find(ovs, target)
    if o:  # overlay function : called through its stub
        rel = target - o["file_off"]
        targets |= {(o["seg"], 0x20 + 5 * k) for k, e in enumerate(o["entries"]) if e == rel}
    res = []
    for m in re.finditer(re.escape(b"\x9a"), d):
        a = m.start()
        off, seg = struct.unpack("<HH", d[a + 1:a + 5])
        if (not o and seg < 0x2000 and seg * 16 + off == lin) or (seg, off) in targets:
            oa = find(ovs, a)
            res.append((a, f"ovl {oa['seg']:04x}" if oa else "resident"))
    return res

if __name__ == "__main__":
    d = open("orig/gog/WC2.EXE", "rb").read()
    ovs = overlays(d)
    for c in sys.argv[1:]:
        r = calls_to(d, ovs, int(c, 0))
        print(c, ":", ", ".join(f"{a:06x} ({w})" for a, w in r) or "no far call")
