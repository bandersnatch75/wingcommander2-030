#!/usr/bin/env python3
# WC2.EXE's addresses -> SO1.EXE's (or SO2.EXE's) : Special Operations is the same engine revised (docs/analysis.md "Special
# Operations"). Functions (file offsets) : match.py's pairs, an offset inside a function by its instructions aligned. DGROUP
# offsets : read from the code itself : in every pair of functions, the instructions aligned (difflib) that address memory
# ([0x...] , [bx + 0x...]) give a pair (WC2's offset, SO1's) ; the pairs make a map by pieces (the same shift from one offset to
# the next pair's), so the variables that are not in the file (no initial value) are mapped too.
# Usage : somap.py [-2] func ADR...  |  somap.py [-2] data ADR...  |  somap.py [-2] pieces  |  somap.py [-2] diff  |  somap.py [-2] show ADR...
#   (-2 : SO2.EXE ; pieces : the map ; diff : the functions whose code differs, the instructions that differ, cited in src/ or not ;
#   show : a function of WC2.EXE and the other's, the instructions that differ, then those alike once the numbers are masked whose
#   numbers do not follow : a constant changed (#), a DGROUP offset that is not the map's (@ : another variable, or the map wrong))
import bisect, difflib, re, sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
import match as M

ROOT = Path(__file__).resolve().parents[2]
WC2 = ROOT / "orig/gog/WC2.EXE"
OTHER_SEG = re.compile(r"\b(cs|es):\[|\[bp|\[[a-z]{2} \+ [a-z]{2} \+")   # (another segment than DS ; [bp + X], two registers :
                                                                        #  another segment's data almost always, measured)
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
    """[(WC2's function, the other's, ratio)] (match.py) ; twins (the same code but a number : 0x4231a, 0x4237a) that match
    one function are shared out in order with the identical functions near it left unmatched"""
    A, B = M.functions(WC2), M.functions(other)
    res = [(a, b, r) for a, n, b, m, r in M.match(A, B)]
    LB = listing(other)
    same = lambda x, y: [norm(i) for i in LB.get(x, [])] == [norm(i) for i in LB.get(y, [])]
    taken = Counter(b for a, b, r in res)
    free = sorted(set(LB) - set(taken))
    for b in [b for b, k in taken.items() if k > 1]:
        mine = sorted(p for p in res if p[1] == b)
        near = sorted([b] + [x for x in free if abs(x - b) < 0x1000 and same(x, b)])
        if len(near) == len(mine):
            res = [p for p in res if p[1] != b] + [(a, x, r) for (a, _, r), x in zip(mine, near)]
    return res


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
        if len(ma) == len(mb) and "ptr" in i[2] and not OTHER_SEG.search(i[2]):
            for p, q in zip(ma, mb):
                p, q = int(p, 16), int(q, 16)
                if p >= 0x100:                                   # (small ones : fields of a record, [bx + 4]...)
                    seen[p][q - p] += 1
    allp = sorted((p, c.most_common(1)[0][0], sum(c.values())) for p, c in seen.items() if sum(c.values()) >= 2)
    for _ in range(2):                                   # (an outlier : another shift than both neighbours', which agree, seen
        allp = [allp[k] for k in range(len(allp))         #  less than 3 times or than one of them : data read as code, another
                if k == 0 or k == len(allp) - 1           #  segment's [bx + si + 7601h]...)
                or allp[k][1] in (allp[k - 1][1], allp[k + 1][1])
                or allp[k - 1][1] != allp[k + 1][1]
                or allp[k][2] >= max(3, allp[k - 1][2], allp[k + 1][2])]
        allp = [allp[k] for k in range(len(allp))         # (and one far from both neighbours, which are close : 0xc9b0 at
                if k == 0 or k == len(allp) - 1           #  -3D50h between -12Eh and -130h ; a table's base with another index)
                or abs(allp[k - 1][1] - allp[k + 1][1]) >= 0x100
                or min(abs(allp[k][1] - allp[k - 1][1]), abs(allp[k][1] - allp[k + 1][1])) < 0x800]
    pts = [(p, sh) for p, sh, n in allp]
    pieces = []
    for p, s in pts:
        if not pieces or pieces[-1][1] != s:
            pieces.append((p, s))
    return pieces, pts


DGROUPS = {"WC2.EXE": 0x19760, "SO1.EXE": 0x19890, "SO2.EXE": 0x19240}     # (file, past the header 1A00h)


KNOWN = {"SO1.EXE": ((0x8854, 0x88E4, -282),), "SO2.EXE": ((0x8854, 0x88E4, 394), (0x1401, 0x427E, 192), (0xC9B0, 0xCC88, 358), (0x1170, 0x1229, 76))}          # pieces checked by hand (WC2 from, to, shift) : the mission start's tables of
                                                            #  objects.vga (mstart 0x88ac, 0x8854 : the strings before them mislead difflib)
                                                            #  ; SO2's records of the classes (0x14bc, 0xf3 bytes each, zeros in the file :
                                                            #  code points into them paired with other variables ; the BSS from C9B0 : 0x48e4b's
                                                            #  timers C9B2, C9DA ; the views' mirrors 0x1170 : SO2 puts a new table of 3Eh bytes
                                                            #  in front of it)


def stack_shift(other):
    """WC2's stack segment (its offset in DGROUP, from the header's SS) and the other's shift there."""
    at = lambda path: int.from_bytes(Path(path).read_bytes()[0xE:0x10], "little") * 16 - DGROUPS[Path(path).name.upper()]
    return at(WC2), at(other) - at(WC2)


@lru_cache(None)
def shifts(other):
    """WC2's DGROUP offset -> the other's shift (numpy, 64 K) and 'sure' (1 : by the bytes or a code point) : the code's
    pieces, then the initial data aligned byte by byte (blocks of 8 bytes at least, half of them not 0 : zeros align
    anywhere) ; cached in build/somap/ (the alignment : minutes)."""
    import numpy as np
    cache = ROOT / f"build/somap/{Path(other).stem}.npy"
    if cache.exists() and cache.stat().st_mtime > Path(__file__).stat().st_mtime:
        a = np.load(cache)
        return a[0], a[1]
    pieces, pts = data_pieces(other)
    shift = np.zeros(0x10000, int)
    sure = np.zeros(0x10000, int)
    for i, (p, sh) in enumerate(pieces):
        e = pieces[i + 1][0] if i + 1 < len(pieces) else 0x10000
        shift[p if i else 0:e] = sh
    size = defaultdict(lambda: 1)                         # (the access's size : the variable's bytes, all sure)
    for i, j in aligned(other):
        n = 4 if "dword ptr" in i[2] else 2 if "word ptr" in i[2] else 1
        for p in MEM.findall(i[2]):
            size[int(p, 16)] = max(size[int(p, 16)], n)
    for p, sh in pts:
        if p >= 0x600:                                    # (lower : record fields as often as variables)
            shift[p:p + size[p]] = sh
            sure[p:p + size[p]] = 1
    w = WC2.read_bytes()[0x1A00 + DGROUPS["WC2.EXE"]:][:0x10000]
    o = Path(other).read_bytes()[0x1A00 + DGROUPS[Path(other).name.upper()]:][:0x10000]
    W = np.frombuffer(w, np.uint8)
    votes = defaultdict(Counter)                          # (every code point, even seen once : a block they contradict is dropped)
    for i, j in aligned(other):
        ma, mb = MEM.findall(i[2]), MEM.findall(j[2])
        if len(ma) == len(mb) and "ptr" in i[2] and not OTHER_SEG.search(i[2]):
            for p, q in zip(ma, mb):
                if int(p, 16) >= 0x600:
                    votes[int(p, 16)][int(q, 16) - int(p, 16)] += 1
    for blk in difflib.SequenceMatcher(None, w, o, autojunk=False).get_matching_blocks():
        d = blk.b - blk.a                                 # (a block cut at the code points that contradict it : the bytes
        cuts = [blk.a] + [p for p in range(blk.a, blk.a + blk.size)    #  equal around variables moved elsewhere)
                          if votes.get(p) and votes[p].most_common(1)[0][0] != d] + [blk.a + blk.size]
        for a0, a1 in zip(cuts, cuts[1:]):
            a0 += a0 != blk.a and size[a0]
            if a1 <= a0:
                continue
            nz = int((W[a0:a1] != 0).sum())
            agree = sum(votes.get(p, {}).get(d, 0) for p in range(a0, a1))
            if not agree and shift[min(a0, 0xFFFF)] != d:   # (no code point in it : the points near, 100h around)
                near = Counter(sh for p, sh in pts if a0 - 0x100 <= p < a1 + 0x100)
                if near and near.get(d, 0) == 0:
                    continue
            if a1 - a0 >= 8 and (agree or nz >= (a1 - a0) // 2 and nz >= 6):     # (zeros : only where the code agrees)
                shift[a0:a1] = d
                sure[a0:a1] = 1
    for a0, a1, d in KNOWN.get(Path(other).name.upper(), ()):
        shift[a0:a1] = d
        sure[a0:a1] = 1
    top, high = stack_shift(other)                        # (the stack segment, past the BSS : not data ; the file's bytes there are
    keep = np.zeros(0x10000, bool)                        #  the overlays', matched by chance : its own shift, but the code's points)
    for p, sh in pts:
        if p >= top:
            keep[p:p + size[p]] = True
    shift[top:][~keep[top:]] = high
    sure[top:][~keep[top:]] = 0
    dst = np.arange(0x10000) + shift                      # (two of WC2's bytes on one of the other's : the sure one keeps it,
    order = np.lexsort((-sure, dst))                      #  the others unmapped (2) ; a reordered BSS keeps its own places)
    d_sorted = dst[order]
    dup = np.zeros(0x10000, bool)
    dup[1:] = d_sorted[1:] == d_sorted[:-1]
    lost = order[dup]
    sure[lost[sure[lost] != 1]] = 2
    sure[(dst < 0) | (dst >= 0x10000)] = 2
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, np.array([shift, sure]))
    return shift, sure


def data(adr, other):
    shift, sure = shifts(other)
    return adr + int(shift[adr]), sure[adr] == 1


@lru_cache(None)
def _inverse(other):
    import numpy as np
    shift, _ = shifts(other)
    inv = np.full(0x10000, -1, int)
    dst = np.arange(0x10000) + shift
    ok = (dst >= 0) & (dst < 0x10000) & (shifts(other)[1] != 2)
    inv[dst[ok]] = np.arange(0x10000)[ok]
    last = -1                                                # (no WC2 byte there : the one before, plus the distance)
    for k in range(0x10000):
        if inv[k] >= 0:
            last = k
        elif last >= 0:
            inv[k] = inv[last] + k - last
    return inv


def back(off, other):
    """the other's DGROUP offset -> WC2's"""
    return int(_inverse(other)[off & 0xFFFF])


POINTERS = ((0xA328,)       # WC2's words that hold a DGROUP offset (translated too ; found by the gaps : here)
            + tuple(0x8E66 + 2 * k for k in range(5))        # (the AI's lists of manoeuvres by skill, 0x3f7d5)
            + tuple(0x6EA0 + 2 * k for k in range(10))       # (each of the first 10 ship's callsign : its pilot's record + 0)
            + (0xB200, 0xB20F)                                # (the screens' fields : their text's context, radio.field_set)
            + (0xCF98,)                                       # (the gameflow's variables, mission.py 0x30b38)
            + (0x44C9,)                                       # (the area the player is in : fields.FIELD)
            + (0xB22,)                                        # (the view's window, loop.cockpit)
            + (0x8F3,)                                        # (a text's buffer : jumps.jump_key's "wait for", autopilot)
            + tuple(a + 26 * k for k in range(8) for a in (0x44F5, 0x44F7))   # (the navigation points' names)
            + tuple(0xB346 + 8 * k for k in range(8)))        # (the cockpit's number fields : their text's descriptor)
FAR = (tuple(0x14BC + 0xF3 * c + 0x2E for c in range(48))      # far pointers (offset, segment) : translated when their segment
       + tuple(0x6536 + 4 * i for i in range(70))              #  is the data segment's (the classes' records + 2Eh, each
       + (0xB20B, 0xB21A))                                     #  object's copy : the animation's script or the flames ; the
                                                                #  screens' fields' texts)


TABLES = (0x8854, 0x88AC, 0x8914, 0x893C, 0x897C)    # the mission start's tables of 8 bytes (where, far name, block ; 0 : the end :
                                                    #  mstart.load_table 0x399f0) : their where and their far name translated


def _tables(d):
    out = []
    for t in TABLES:
        while int(d[t]) | int(d[t + 1]) << 8:
            out.append(t)
            t += 8
    return out


STACK_POINTERS = (0xCF98,)                                  # (pointers into the stack segment : the gameflow's table, mstart.GAMEFLOW)


def _near(seg):
    """the WC2 offsets of the words holding a DGROUP offset, in the data d (WC2's layout), seg : the data segment's"""
    def f(d):
        t = _tables(d)
        far = list(FAR) + [a + 2 for a in t]
        return list(POINTERS) + t + [p for p in far if seg is not None and (int(d[p + 2]) | int(d[p + 3]) << 8) == seg]
    return f


def to_wc2(dg, other, seg=None):
    """the other's data segment (64 K) -> WC2's layout (what has no place : 0) ; seg : its segment (far pointers)"""
    import numpy as np
    shift, _ = shifts(other)
    src = np.arange(0x10000) + shift
    ok = (src >= 0) & (src < 0x10000) & (shifts(other)[1] != 2)
    out = np.zeros(0x10000, np.uint8)
    out[ok] = np.frombuffer(bytes(dg), np.uint8)[src[ok]]
    for p in _near(seg)(out):
        v = int(out[p]) | int(out[p + 1]) << 8
        if v and (back(v, other) < stack_shift(other)[0] or p in STACK_POINTERS):   # (a value into the stack segment : not a
                                                                                    #  pointer, a made-up one ; but those)
            v = back(v, other)
            out[p], out[p + 1] = v & 0xFF, v >> 8 & 0xFF
    return out.tobytes()


def to_other(dg2, base, other, seg=None):
    """WC2's layout -> the other's, over base (its own data segment : what WC2 has not is kept)"""
    import numpy as np
    shift, _ = shifts(other)
    dst = np.arange(0x10000) + shift
    ok = (dst >= 0) & (dst < 0x10000) & (shifts(other)[1] != 2)
    out = np.frombuffer(bytes(base), np.uint8).copy()
    out[dst[ok]] = np.frombuffer(bytes(dg2), np.uint8)[ok]
    for p in _near(seg)(bytes(dg2)):
        v = bytes(dg2)[p] | bytes(dg2)[p + 1] << 8
        if v and (v < stack_shift(other)[0] or p in STACK_POINTERS):   # (a value into the stack segment : not a pointer, a
                                                                        #  made-up one ; but those)
            q = p + int(shift[p])
            v = data(v, other)[0]
            out[q], out[q + 1] = v & 0xFF, v >> 8 & 0xFF
    return out.tobytes()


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


NUMS = re.compile(r"0x[0-9a-f]+|\b\d+\b")


@lru_cache(None)
def exe(path):
    from addrmap import Exe
    return Exe(path)


def target(path, i):
    """an lcall's target (file offset), as text"""
    if i[1] != "lcall" or "," not in i[2]:
        return ""
    sel, off = [int(v, 0) for v in i[2].split(",")]
    t = exe(str(path)).target(i[0], sel, off)
    return f"   -> 0x{t:05x}" if t is not None else ""


def show(adr, other):
    LA, LB = listing(WC2), listing(other)
    a = max(f for f in LA if f <= adr)
    b = dict((x, y) for x, y, r in pairs(other)).get(a)
    if b is None:
        return print(f"0x{a:x} : no pair")
    x, y = LA[a], LB[b]
    print(f"== 0x{a:05x} -> 0x{b:05x} ({len(x)} / {len(y)} instructions)")
    ops = difflib.SequenceMatcher(None, [norm(i) for i in x], [norm(i) for i in y], autojunk=False).get_opcodes()
    for t, i1, i2, j1, j2 in ops:
        if t != "equal":
            print(f"  -- at 0x{x[i1][0] if i1 < len(x) else x[-1][0]:05x} / 0x{y[j1][0] if j1 < len(y) else y[-1][0]:05x}")
            for i in x[i1:i2]:
                print(f"  - {i[0]:05x}  {i[1]} {i[2]}{target(WC2, i)}")
            for j in y[j1:j2]:
                print(f"  + {j[0]:05x}  {j[1]} {j[2]}{target(other, j)}")
            continue
        for i, j in zip(x[i1:i2], y[j1:j2]):
            if i[1] in ("call", "lcall") or i[1].startswith("j") or i[1] in ("loop", "jcxz"):
                continue
            na, nb = NUMS.findall(i[2]), NUMS.findall(j[2])
            ma = set(MEM.findall(i[2]))
            for p, q in zip(na, nb):
                if p == q:
                    continue
                if p in ma and int(p, 16) >= 0x100:
                    if data(int(p, 16), other)[0] != int(q, 16):
                        print(f"  @ {i[0]:05x} / {j[0]:05x}  {i[1]} {i[2]}  |  {j[2]}  (map : {data(int(p, 16), other)[0]:x})")
                elif not (int(p, 0) >= 0x100 and data(int(p, 0), other)[0] == int(q, 0)):
                    print(f"  # {i[0]:05x} / {j[0]:05x}  {i[1]} {i[2]}  |  {j[2]}")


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
    elif args[0] == "show":
        for x in args[1:]:
            show(int(x, 16), other)
    else:
        f = data if args[0] == "data" else func
        for x in args[1:]:
            v, sure = f(int(x, 16), other)
            print(f"{int(x, 16):x} -> {v:x}{'' if sure else '  (by the piece : to check)'}")


if __name__ == "__main__":
    main()
