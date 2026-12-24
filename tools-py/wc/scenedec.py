#!/usr/bin/env python3
"""The scenes' scripts read as expressions (compact ; scene.py is the reference) : scenedec.py FILE [BLOCK...]
V[n] variables ; L[n] a sequence's locals ; goto kept as in the code ; "op.." with the operands popped as written for the ops not named."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import scene as s

BIN = {0: "+", 1: "-", 2: "*", 3: "/", 4: "%", 5: "&&", 6: "||", 9: "<<", 0xA: ">>", 0xB: "&", 0xC: "|", 0xD: "^",
       0x17: "<", 0x18: ">", 0x19: "<=", 0x1A: ">=", 0x1B: "==", 0x1C: "!="}


def dec(code, start, labels):
    st, out, at = [], [], start
    ops = []
    while at < len(code):
        op, a, n = s.decode(code, at)
        ops.append((at, op, a))
        at = n
    targets = {a[0] for _, op, a in ops if 0xE <= op <= 0x16}
    pop = lambda: st.pop() if st else "?"
    for at, op, a in ops:
        if at in labels:
            out.append(f"{labels[at]}:")
            st.clear()
        if at in targets:
            out.append(f"  @{at:04x}:" + (f"   (stack {st})" if st else ""))
        w = lambda t: out.append("      " + t)
        if op in (0x24, 0x25):
            st.append(str(a[0]))
        elif op == 0x26:
            st.append(f"V[{a[0]}]")
        elif op == 0x27:
            i = pop()
            st.append(f"V[{a[0] + int(i)}]" if i.lstrip('-').isdigit() else f"V[{a[0]} + {i}]")
        elif op == 0x28:
            w(f"V[{a[0]}] = {pop()}")
        elif op == 0x29:
            i = pop()
            w((f"V[{a[0] + int(i)}]" if i.lstrip('-').isdigit() else f"V[{a[0]} + {i}]") + f" = {pop()}")
        elif op == 0x70:
            st.append(f"L[{a[0]}]")
        elif op == 0x71:
            w(f"L[{a[0]}] = {pop()}")
        elif op in BIN:
            y, x = pop(), pop()
            st.append(f"({x} {BIN[op]} {y})")
        elif op in (7, 0x1D):
            st.append(f"!{pop()}")
        elif op == 8:
            st.append(f"random({pop()})")
        elif op == 0xE:
            w(f"goto {a[0]:04x}")
        elif op == 0xF:
            w(f"if not {pop()} goto {a[0]:04x}")
        elif 0x10 <= op <= 0x16:
            w(f"if {pop()} goto {a[0]:04x}")
        elif op == 0x89:
            w(f"SCENE {a[0]}" + (f"   <{st}>" if st else ""))
        else:
            w(f"{s.NAMES.get(op, 'op%02x' % op)} {' '.join(map(str, a))}" + (f"   <{', '.join(st)}>" if st else ""))
            if op not in (0x22, 0x23, 0xB9):
                st.clear() if 0x2C > op or op > 0x3C else st.append("f%02x" % op)
            elif op == 0xB9:
                pop()
    return out


def main():
    bl = list(s.blocks((s.GAMEDAT / sys.argv[1]).read_bytes()))
    for k in [int(x) for x in sys.argv[2:]] or range(len(bl)):
        d = bytes(bl[k][3])
        if d[:4] != b"FORM":
            continue
        res, files = s.scripts(d)
        print(f"== block {k} : " + " ".join(f"{f} {b[4:].split(bytes(1))[0].decode('latin-1')}" for f, b in files.items()))
        for kind, (code, syms, start) in res.items():
            print(f" {kind} : imported " + " ".join(x for x, v in syms.items() if v is None))
            print("\n".join(dec(code, start, {v: x for x, v in syms.items() if v is not None})))


main()
