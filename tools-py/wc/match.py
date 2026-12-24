#!/usr/bin/env python3
# Correspondence of the functions of WC.EXE (Wing Commander, already analysed and ported) with those of WC2.EXE :
# each function (prologue 55 8B EC to the next one) is reduced to its instructions with the numbers masked
# (the addresses of the DGROUP and the segments changed) ; candidates by common 4-grams, then
# difflib's ratio. A guide for the analysis, not a proof : read both listings before reusing a model.
# Usage : match.py WC.EXE WC2.EXE [output.txt] : address in WC, size, address in WC2, size, ratio (file offsets).
import difflib, re, struct, sys
from collections import Counter, defaultdict
from pathlib import Path
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
sys.path.insert(0, str(Path(__file__).parent))
NUM = re.compile(r"0x[0-9a-f]+|\b\d+\b")

def functions(path):
    d = Path(path).read_bytes()
    begin = struct.unpack("<H", d[8:10])[0] * 16
    starts = [m.start() for m in re.finditer(b"\x55\x8b\xec", d) if m.start() >= begin]
    md = Cs(CS_ARCH_X86, CS_MODE_16)
    res = {}
    for a, b in zip(starts, starts[1:] + [len(d)]):
        code = d[a:min(b, a + 12000)]
        ins, last = [], 0
        for i in md.disasm(code, a):
            ins.append(i.mnemonic + " " + NUM.sub("N", i.op_str))
            last = i.address + i.size - a
        while ins and ins[-1].split()[0] not in ("ret", "retf", "iret", "jmp"):   # (data, padding after it)
            ins.pop()
        if len(ins) >= 8:
            res[a] = ins
    return res

def grams(t, n=4):
    return Counter(tuple(t[i:i + n]) for i in range(len(t) - n + 1))

def match(A, B):
    gb = {b: grams(t) for b, t in B.items()}
    index = defaultdict(set)
    for b, g in gb.items():
        for k in g:
            index[k].add(b)
    out = []
    for a, t in A.items():
        g, score = grams(t), Counter()
        for k, n in g.items():
            hit = index.get(k, ())
            if len(hit) < 150:
                for b in hit:
                    score[b] += min(n, gb[b][k]) / len(hit)
        best = max(((difflib.SequenceMatcher(None, t, B[b], False).ratio(), b) for b, _ in score.most_common(6)),
                   default=(0, 0))
        out.append((a, len(t), best[1], len(B.get(best[1], ())), best[0]))
    return out

if __name__ == "__main__":
    A, B = functions(sys.argv[1]), functions(sys.argv[2])
    r = match(A, B)
    lines = [f"{a:06x} {n:5d}  {b:06x} {m:5d}  {q:.2f}" for a, n, b, m, q in r]
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text("\n".join(lines) + "\n")
    tot = sum(x[1] for x in r)
    for lo in (0.95, 0.85, 0.7, 0.5, 0):
        s = [x for x in r if x[4] >= lo]
        print(f"ratio >= {lo:.2f} : {len(s):4d} functions of {len(r)}, {sum(x[1] for x in s) / tot:.0%} of the instructions")
