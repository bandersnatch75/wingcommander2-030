#!/usr/bin/env python3
# Addresses of WC.EXE -> WC2.EXE : the functions paired by match.py are aligned instruction by instruction (difflib on
# the masked instructions) ; each pair of equal instructions gives votes : memory displacement of the DGROUP -> displacement,
# far call target -> target. A guide : read the listings (pair), then check in the bench.
# Usage : addrmap.py data ADR...   : addresses of WC1's DGROUP (hex) -> candidates in WC2 (votes)
#         addrmap.py func ADR...   : functions of WC1 (file, hex) -> match.py's, votes of the call sites
#         addrmap.py pair ADR [ADR2] : the two listings side by side (ADR2 : another function of WC2)
import difflib, re, struct, sys
from collections import Counter, defaultdict
from pathlib import Path
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
sys.path.insert(0, str(Path(__file__).parent))
import overlays as ov
from match import NUM, match

ROOT = Path(__file__).resolve().parents[2]
EXE1 = ROOT.parent / "wingcommander-falcon/orig/gog/WC.EXE"
EXE2 = ROOT / "orig/gog/WC2.EXE"


class Exe:
    def __init__(self, path):
        self.d = d = Path(path).read_bytes()
        self.hdr = struct.unpack("<H", d[8:10])[0] * 16
        ov.HDR = self.hdr
        self.ovs, self.segs = ov.overlays(d), ov.segments(d)
        self.F = d.index(b"FBOV", self.hdr)
        self.md = Cs(CS_ARCH_X86, CS_MODE_16)
        starts = [m.start() for m in re.finditer(b"\x55\x8b\xec", d) if m.start() >= self.hdr]
        self.ends = dict(zip(starts, starts[1:] + [len(d)]))
        self.cache = {}

    def target(self, at, sel, off):
        ov.HDR = self.hdr
        if at > self.F:
            if sel // 8 < len(self.segs) and sel % 8 == 0:
                return ov.target(self.d, sel, off, self.ovs, self.segs)
            return None
        for o in self.ovs:                     # (resident code : paragraph of the stub)
            if o["seg"] == sel and off >= 0x20 and (off - 0x20) // 5 < len(o["entries"]):
                return o["file_off"] + o["entries"][(off - 0x20) // 5]
        return self.hdr + sel * 16 + off

    def ins(self, a, over=None):
        """[(address, text, masked, numbers)] ; a far call : its target (file)."""
        if a not in self.cache:
            res = []
            for i in self.md.disasm(self.d[a:min(over or self.ends.get(a, a + 3000), a + 12000)], a):
                t = i.mnemonic + " " + i.op_str
                mask, nums = NUM.sub("N", t), NUM.findall(t)
                if i.mnemonic == "lcall" and i.bytes[0] == 0x9A:
                    off, sel = struct.unpack("<HH", i.bytes[1:5])
                    c = self.target(a, sel, off)
                    t, mask = f"lcall {c or 0:06x}", "lcall F"
                    nums = [("f", c)]
                elif i.mnemonic == "call" and i.bytes[0] == 0xE8:
                    c = int(i.op_str, 16)
                    t, mask, nums = f"call {c:06x}", "call F", [("f", c)]
                res.append((i.address, t, mask, nums))
            while res and res[-1][1].split()[0] not in ("ret", "retf", "iret", "jmp"):
                res.pop()
            self.cache[a] = res
        return self.cache[a]


def pairs(e1, e2, ratio=0.8):
    A = {a: [x[2] for x in e1.ins(a)] for a in e1.ends}
    B = {b: [x[2] for x in e2.ins(b)] for b in e2.ends}
    A = {a: t for a, t in A.items() if len(t) >= 8}
    B = {b: t for b, t in B.items() if len(t) >= 8}
    return match(A, B)


def votes(e1, e2, table, ratio=0.75):
    data, func = defaultdict(Counter), defaultdict(Counter)
    for a, n, b, m, q in table:
        if q < ratio:
            continue
        x, y = e1.ins(a), e2.ins(b)
        for i, j, k in difflib.SequenceMatcher(None, [v[2] for v in x], [v[2] for v in y], False).get_matching_blocks():
            for p, r in zip(x[i:i + k], y[j:j + k]):
                for u, v in zip(p[3], r[3]):
                    if isinstance(u, tuple):
                        if u[1] and v[1]:
                            func[u[1]][v[1]] += 1
                    elif p[1].split()[0][0] != "j" and u.startswith("0x") and v.startswith("0x"):
                        s, t = int(u, 16), int(v, 16)
                        neg = re.search(r"- " + u + r"\b", p[1]), re.search(r"- " + v + r"\b", r[1])
                        if s >= 0x80:
                            data[(-s if neg[0] else s) & 0xFFFF][(-t if neg[1] else t) & 0xFFFF] += 1
    return data, func


if __name__ == "__main__":
    e1, e2 = Exe(EXE1), Exe(EXE2)
    mode, args = sys.argv[1], [int(x, 16) for x in sys.argv[2:]]
    if mode == "pair":
        if len(args) < 2:
            args.append(next(b for a, n, b, m, q in pairs(e1, e2) if a == args[0]))
        x, y = e1.ins(args[0]), e2.ins(args[1])
        sm = difflib.SequenceMatcher(None, [v[2] for v in x], [v[2] for v in y], False)
        print(f"WC {args[0]:06x} / WC2 {args[1]:06x} : ratio {sm.ratio():.2f}")
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            for k in range(max(i2 - i1, j2 - j1)):
                p = x[i1 + k] if i1 + k < i2 else None
                r = y[j1 + k] if j1 + k < j2 else None
                print(f"{f'{p[0]:06x} {p[1]}' if p else '':46s} {' ' if tag == 'equal' else '|'} {f'{r[0]:06x} {r[1]}' if r else ''}")
        sys.exit()
    T = pairs(e1, e2)
    data, func = votes(e1, e2, T)
    best = {a: (b, q) for a, n, b, m, q in T}
    for a in args:
        if mode == "data":
            print(f"{a:04x} :", ", ".join(f"{b:04x} x{n}" for b, n in data[a].most_common(4)) or "no vote")
        else:
            b, q = best.get(a, (0, 0))
            print(f"{a:06x} : match {b:06x} {q:.2f} ; calls", ", ".join(f"{b:06x} x{n}" for b, n in func[a].most_common(3)) or "none")
