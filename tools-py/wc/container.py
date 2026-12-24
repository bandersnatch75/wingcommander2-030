#!/usr/bin/env python3
# Container of the files of Wing Commander II (that of Wing Commander, other flags ; checked on GAMEDAT, see docs/analysis.md) :
#   +0 : size of the file (32-bit little-endian)
#   +4 : table of 32-bit entries : offset on 24 bits + flags byte ; the table stops
#        at the offset of the first entry ; flags 20 = LZW block (lzw.py), C1 = raw graphics, E0 = raw data, FF = empty entry (same offset as the
#        next one).
# Usage : container.py FILE... (summary) ; -x FOLDER : extracts the blocks (decompressed).
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lzw import lzw

def read(d):
    size = int.from_bytes(d[:4], "little")
    if size != len(d):
        return None
    ent, i = [], 4
    while True:
        v = int.from_bytes(d[i:i + 4], "little")
        off, ind = v & 0xFFFFFF, v >> 24
        if off < 4 or off > len(d):
            return None
        ent.append((off, ind))
        i += 4
        if i >= ent[0][0]:
            break
    return ent

def blocks(d):
    ent = read(d)
    if ent is None:
        return None
    res = []
    fins = sorted({o for o, _ in ent} | {len(d)})
    for off, ind in ent:
        over = fins[fins.index(off) + 1] if off < len(d) else off
        raw = d[off:over]
        if ind == 0xFF:
            res.append((off, ind, 0, b"", True))
        elif ind in (0x01, 0x20) and raw:
            t, s, _ = lzw(d, off)
            res.append((off, ind, len(raw), s, t == len(s)))
        else:
            res.append((off, ind, len(raw), raw, True))
    return res

GAMEDAT = Path(__file__).resolve().parents[2] / "orig/gog/GAMEDAT"
_BLOCKS = {}


def block(name, n):
    """Block n (decompressed) of file name of GAMEDAT (the player's copy)."""
    if name not in _BLOCKS:
        _BLOCKS[name] = [b[3] for b in blocks((GAMEDAT / name).read_bytes())]
    return _BLOCKS[name][n]


if __name__ == "__main__":
    args = sys.argv[1:]
    dest = None
    if args and args[0] == "-x":
        dest = Path(args[1]); args = args[2:]
    for f in args:
        d = Path(f).read_bytes()
        try:
            b = blocks(d)
        except Exception as e:
            print(f"{Path(f).name:14s} ERROR {e}"); continue
        if b is None:
            print(f"{Path(f).name:14s} not a container ({len(d)} bytes, start {d[:8].hex()})"); continue
        inds = sorted({x[1] for x in b})
        ok = all(x[4] for x in b)
        tot = sum(len(x[3]) for x in b)
        print(f"{Path(f).name:14s} {len(b):4d} blocks, flags {[hex(i) for i in inds]}, "
              f"{len(d):7d} -> {tot:7d} bytes{'' if ok else ' WRONG SIZES'}")
        if dest:
            dd = dest / Path(f).name; dd.mkdir(parents=True, exist_ok=True)
            for n, (off, ind, lb, s, _) in enumerate(b):
                (dd / f"{n:03d}.bin").write_bytes(s)
