#!/usr/bin/env python3
# WC2.EXE's addresses -> SO1.EXE's (or SO2.EXE's) : Special Operations is the same engine revised (docs/analysis.md "Special
# Operations"). Functions (file offsets) : match.py's pairs, an offset inside a function by its instructions aligned. DGROUP
# offsets : read from the code itself : in every pair of functions, the instructions aligned (difflib) that address memory
# ([0x...] , [bx + 0x...]) give a pair (WC2's offset, SO1's) ; the pairs make a map by pieces (the same shift from one offset to
# the next pair's), so the variables that are not in the file (no initial value) are mapped too.
# Usage : somap.py [-2] func ADR...  |  somap.py [-2] data ADR...  |  somap.py [-2] pieces  |  somap.py [-2] diff
#   (-2 : SO2.EXE ; pieces : the map ; diff : the functions whose code differs, the instructions that differ, cited in src/ or not)
import bisect, difflib, re, sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
import match as M

ROOT = Path(__file__).resolve().parents[2]
WC2 = ROOT / "orig/gog/WC2.EXE"
MEM = re.compile(r"\[(?:[a-z]{2} \+ )*(0x[0-9a-f]+)\]")


def other_exe():
    return ROOT / ("orig/gog/SO2.EXE" if "-2" in sys.argv else "orig/gog/SO1.EXE")


@lru_cache(None)
def listing(path):
    """file offset of each function -> [(address, mnemonic, operands)] (as match.functions : 55 8B EC to the next one)"""
    d = Path(path).read_bytes()
    begin = int.from_bytes(d[8:10], "little") * 16
    starts = [m.start() for m in re.finditer(b"\x55\x8b\xec", d) if m.start() >= begin]
    md = Cs(CS_ARCH_X86, CS_MODE_16)
    res = {}
    for a, b in zip(starts, starts[1:] + [len(d)]):
        res[a] = [(i.address, i.mnemonic, i.op_str) for i in md.disasm(d[a:min(b, a + 12000)], a)]
    return res


@lru_cache(None)
def pairs(other):
    """[(WC2's function, the other's, ratio)] (match.py)"""
    A, B = M.functions(WC2), M.functions(other)
    return [(a, b, r) for a, n, b, m, r in M.match(A, B)]


def norm(i):
    return i[1] + " " + M.NUM.sub("N", i[2])


@lru_cache(None)
def aligned(other):
    """[(WC2's instruction, the other's)] for every pair of functions, the instructions in 'equal' blocks"""
    LA, LB = listing(WC2), listing(other)
    out = []
    for a, b, r in pairs(other):
        x, y = LA.get(a, []), LB.get(b, [])
        sm = difflib.SequenceMatcher(None, [norm(i) for i in x], [norm(i) for i in y], autojunk=False)
        for t, i1, i2, j1, j2 in sm.get_opcodes():
            if t == "equal":
                out += list(zip(x[i1:i2], y[j1:j2]))
    return out


@lru_cache(None)
def data_pieces(other):
    """sorted [(WC2's offset, shift)] : the shift most seen at each offset, then the pieces where it changes"""
    seen = defaultdict(Counter)
    for i, j in aligned(other):
        ma, mb = MEM.findall(i[2]), MEM.findall(j[2])
        if len(ma) == len(mb) and "ptr" in i[2]:
            for p, q in zip(ma, mb):
                p, q = int(p, 16), int(q, 16)
                if p >= 0x100:                                   # (small ones : fields of a record, [bx + 4]...)
                    seen[p][q - p] += 1
    pts = sorted((p, c.most_common(1)[0][0]) for p, c in seen.items())
    pieces = []
    for p, s in pts:
        if not pieces or pieces[-1][1] != s:
            pieces.append((p, s))
    return pieces, pts


def data(adr, other):
    pieces, pts = data_pieces(other)
    k = bisect.bisect_right([p for p, s in pieces], adr) - 1
    exact = [s for p, s in pts if p == adr]
    s = exact[0] if exact else pieces[max(k, 0)][1]
    return adr + s, bool(exact)


def func(adr, other):
    """a file offset of WC2.EXE (a function's start or inside it) -> the other's, by the aligned instructions"""
    for i, j in aligned(other):
        if i[0] == adr:
            return j[0], True
    starts = sorted(a for a, b, r in pairs(other))
    k = bisect.bisect_right(starts, adr) - 1
    a, b, r = [p for p in pairs(other) if p[0] == starts[k]][0]
    return b + (adr - a), False


def diff(other):
    """the functions whose code differs (instructions with the numbers masked, before the last common return)"""
    import subprocess
    src = subprocess.run("cat src/*.i src/*.s", shell=True, capture_output=True, text=True, cwd=ROOT).stdout.lower()
    LA, LB = listing(WC2), listing(other)
    total = 0
    for a, b, r in sorted(pairs(other)):
        if r >= 1.0:
            continue
        x, y = [norm(i) for i in LA[a]], [norm(i) for i in LB[b]]
        ops = difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes()
        last = max([k for t, i1, i2, j1, j2 in ops if t == "equal" for k in range(i1, i2)
                    if x[k].split()[0] in ("ret", "retf")], default=-1)
        n = sum(max(i2 - i1, j2 - j1) for t, i1, i2, j1, j2 in ops if t != "equal" and i1 <= last)
        if n:
            total += 1
            cited = len(re.findall(r"0x0*%x\b" % a, src))
            print(f"0x{a:05x} -> 0x{b:05x} : {n:4d} instructions differ ; cited in src/ {cited}")
    print(f"{total} functions differ")


def main():
    args = [x for x in sys.argv[1:] if x != "-2"]
    other = other_exe()
    if not args:
        print(open(__file__).read().split("\n")[6]); return
    if args[0] == "pieces":
        pieces, pts = data_pieces(other)
        print(f"{len(pts)} offsets seen, {len(pieces)} pieces")
        for p, s in pieces:
            print(f"  from {p:04x} : {s:+#x}")
    elif args[0] == "diff":
        diff(other)
    else:
        f = data if args[0] == "data" else func
        for x in args[1:]:
            v, sure = f(int(x, 16), other)
            print(f"{int(x, 16):x} -> {v:x}{'' if sure else '  (by the piece : to check)'}")


if __name__ == "__main__":
    main()
