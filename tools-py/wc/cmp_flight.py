#!/usr/bin/env python3
# FLIGHT.DAT made by the installer (src/install.i in_flight) against make_flight.py's : its head, then each region from a named piece to
# the next one (its unnamed pieces with it : images, texts), byte for byte. COCKPITS : reported apart (the cockpits' files fill it).
# Usage : cmp_flight.py REF.DAT OTHER.DAT ; exit code 1 on a gap.
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_fly as mf


def main():
    a, b = (Path(x).read_bytes() for x in sys.argv[1:3])
    ha = struct.unpack_from(f">{len(mf.PIECES)}I", a, 8)
    hb = struct.unpack_from(f">{len(mf.PIECES)}I", b, 8)
    bad = 0
    if a[:8] != b[:8] or ha != hb:
        print("head differs :", [(n, x, y) for n, x, y in zip(mf.PIECES, ha, hb) if x != y], a[:8], b[:8])
        bad = 1
    at = sorted([(x, n) for n, x in zip(mf.PIECES, ha) if x] + [(ha[mf.PIECES.index("COCKPITS")] + 64 * mf.COCKPIT_SIZE, "(sets)")])
    marks = [(mf.HEAD, "PAL16")] + at[1:] + [(len(a), "end")]
    for (s, n), (e, _) in zip(marks, marks[1:]):
        x, y = a[s:e], b[s:e]
        if x != y:
            d = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
            print(f"{n} ({s:#x}..{e:#x}) : differs at +{d:#x} ({s + d:#x})" + ("  (filled by the cockpits)" if n == "COCKPITS" else ""))
            bad |= n != "COCKPITS"
        else:
            print(f"{n} : same ({e - s} bytes)")
    if len(a) != len(b):
        print(f"length : {len(a)} against {len(b)}")
        bad = 1
    sys.exit(bad)


if __name__ == "__main__":
    main()
