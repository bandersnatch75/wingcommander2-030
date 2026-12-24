#!/usr/bin/env python3
# Compact reading of functions of WC2.EXE (16-bit C code) : registers followed inside each block, so that a statement holds
# on one line : W[6306+2*a6], B[] signed byte as compared, L[] far pointer ; a6, a8... : arguments ([bp + n]) ; v2, v4... :
# locals ([bp - n]) ; si, di : variables ; A(x, n) : address of vector x of the array n (12 bytes each) ; R(c) : record of
# class c (14BC + F3 c). A help to read : the listing (addrmap.Exe) is the reference.
# Usage : decomp.py ADR... (file offsets of functions, hex)
import re
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from addrmap import EXE2, Exe

NEG = {"je": "==", "jne": "!=", "jl": "<", "jle": "<=", "jg": ">", "jge": ">=", "jb": "<u", "jbe": "<=u", "ja": ">u", "jae": ">=u",
       "js": "<", "jns": ">="}
E = Exe(os.environ.get("DECOMP_EXE", EXE2))   # (DECOMP_EXE=orig/gog/SO1.EXE : Special Operations 1's ; NAMES, KNOWN : WC2's)
VECTORS = {0x56FE: "POS", 0x5A46: "SPEED", 0x4D26: "RIGHT", 0x506E: "TOP", 0x53B6: "FRONT"}
NAMES = {0x64AA: "TYPE", 0x6752: "STATE", 0x670C: "TIMER", 0x672A: "SIDE", 0x641E: "W641E", 0x5D8E: "SPIN", 0x6FFE: "HELD", 0x4B3C: "CLASS",
         0x4768: "SCREEN_X", 0x6392: "OWNER", 0x6306: "HULL", 0x627A: "RADIUS", 0x5F32: "SIZE", 0x46DC: "IMAGE", 0x43C3: "STEPS",
         0x9389: "VIEW", 0x60D6: "PITCH", 0x6162: "YAW", 0x61EE: "ROLL", 0x6680: "SHIELD", 0x66A8: "ARMOUR", 0x66F8: "ENERGY",
         0x6FF4: "TARGET", 0x63D8: "TOUCHED", 0x5FBE: "SETPOINT"}
KNOWN = {0x16AC7: "rnd3", 0x1014C: "rnd", 0xDD5F: "sub", 0xDCD1: "add", 0xDDA6: "times", 0xDC71: "zero", 0xDC90: "neg", 0xE14E: "normalise",
         0xE8C3: "frame", 0xDF2D: "spherical", 0x107BD: "length", 0x10442: "fmul", 0x103B4: "fdiv", 0x4DEF: "lmul", 0x4E2A: "ldiv",
         0x2BF7C: "create", 0xF227: "remove", 0xF1F9: "free_slot", 0x8595: "sound", 0x504A: "copy", 0xE7C7: "copy_frame", 0xDEEA: "random_vector",
         0x1085C: "near", 0xDD18: "sub2", 0x4ED8: "lshl", 0x4EF9: "lsar", 0xE6DB: "identity", 0xEA1C: "distance"}


def num(s):
    return int(s, 0)


def h(n):
    return str(n) if -10 < n < 10 else ("-" if n < 0 else "") + f"{abs(n):X}h"


def par(x):
    return x if re.fullmatch(r"[\w.$]+(\[.*\])?(\(.*\))?", x) else f"({x})"


def plus(a, b):
    if a == "0":
        return b
    if b == "0":
        return a
    return f"{a} - {b[1:]}" if b.startswith("-") and " " not in b else f"{a} + {b}"


def times(x, n):
    if n == 1:
        return x
    m = re.fullmatch(r"(.+)\*(\d+)", x)
    if m and "(" not in m[1][1:-1]:
        return f"{m[1]}*{int(m[2]) * n}"
    return str(int(x) * n) if re.fullmatch(r"-?\d+", x) else f"{par(x)}*{n}"


def address(x):
    """Text of an address expression : vectors, classes."""
    m = re.fullmatch(r"(.+)\*12 \+ ([0-9A-F]+)h", x)
    if m and int(m[2], 16) in VECTORS:
        return f"{VECTORS[int(m[2], 16)]}[{m[1]}]"
    m = re.fullmatch(r"([0-9A-F]+)h", x)
    if m:
        for k, v in VECTORS.items():
            if k <= int(m[1], 16) < k + 840 and (int(m[1], 16) - k) % 12 == 0:
                return f"{v}[{(int(m[1], 16) - k) // 12}]"
    return x


class Function:
    def __init__(self, a, b=None):
        self.lines = [(x[0], x[1].replace("word ptr ", "").replace("dword ptr ", "").replace("byte ptr ", "b:")) for x in E.ins(a, b)]
        self.a = a
        self.targets = {}
        for k, (at, t) in enumerate(self.lines):
            m = re.match(r"(j\w+|loop) 0x([0-9a-f]+)$", t)
            if m:
                self.targets.setdefault(int(m[2], 16), []).append(at)
        self.tables()
        self.out, self.n = [], 0
        self.run()

    def tables(self):
        """Jump tables : jmp cs:[bx + N], after a cmp bx, max."""
        self.jump = {}
        base = None
        for k, (at, t) in enumerate(self.lines):
            m = re.match(r"jmp cs:\[bx \+ 0x([0-9a-f]+)\]", t)
            if m:
                top = next((num(x.split(", ")[1]) for _, x in reversed(self.lines[:k]) if x.startswith("cmp bx, ")), None)
                if top is None:                         # (a table searched by a loop : left as it is)
                    self.jump[at] = []
                    continue
                first = int(m[1], 16)
                inside = {x for x, _ in self.lines}
                for seg in range(at & ~15, at - 0x10000, -16):
                    v = [int.from_bytes(E.d[seg + first + 2 * j:seg + first + 2 * j + 2], "little") + seg for j in range(top + 1)]
                    if all(x in inside for x in v):
                        base = v
                        break
                self.jump[at] = base or []
                for x in base or []:
                    self.targets.setdefault(x, []).append(at)

    def emit(self, s):
        self.out.append("    " + s)

    # --- operands
    def mem(self, t):
        byte = t.startswith("b:")
        t = t[2:] if byte else t
        seg = re.match(r"(es|ss|cs|ds):(.*)", t)
        if seg:
            t = seg[2]
        inner = t[1:-1]
        base, disp = "0", 0
        for sign, part in re.findall(r"([+-]?)\s*(\w+)", inner):
            if part in self.r or part in ("bp", "bx", "si", "di"):
                if part == "bp":
                    base = "bp"
                else:
                    base = plus(base, self.r.get(part, part))
            else:
                disp += -num(part) if sign == "-" else num(part)
        if base == "bp":
            return (f"a{disp}" if disp > 0 else f"v{-disp:X}") + (".b" if byte else ""), None
        m = re.fullmatch(r"(.*?)(?: ([+-]) )?(-?[0-9A-F]+h|-?\d+)", base)
        if m and (m[1] == "" or m[2]):
            v = m[3]
            v = int(v[:-1], 16) if v.endswith("h") else int(v)
            disp += -v if m[2] == "-" else v
            base = m[1] or "0"
        disp &= 0xFFFF
        k = "B" if byte else "W"
        if seg and seg[1] == "es":
            return f"{k}{{{self.r.get('es', 'es')}:{plus(base, h(disp))}}}", None
        m = re.fullmatch(r"(.+)\*243", base)
        if m:
            return f"{k}R({m[1]})+{(disp - 0x14BC) & 0xFFFF:X}", None
        for a, v in VECTORS.items():
            m = re.fullmatch(r"(.+)\*12", base)
            if m and a <= disp < a + 12:
                return f"{v}[{m[1]}].{disp - a}", None
        name = NAMES.get(disp)
        if base == "0":
            return f"{k}[{name or f'{disp:04X}'}]", None
        return f"{k}[{name or f'{disp:04X}'} + {base}]", None

    def val(self, t):
        if "[" in t:
            return self.mem(t)[0]
        if t in self.r:
            return self.r[t]
        if re.fullmatch(r"-?(0x[0-9a-f]+|\d+)", t):
            return h(num(t))
        if t in ("al", "cl", "bl", "dl"):
            return self.r.get(t[0] + "x", t) + (".b" if not self.r.get(t[0] + "x", "").startswith("B") else "")
        return t

    def set(self, t, v):
        if "[" in t:
            self.emit(f"{self.mem(t)[0]} = {v}")
            return
        if t in ("al", "cl", "bl", "dl"):
            self.r[t[0] + "x"] = v
        elif t in ("ah", "bh", "ch", "dh"):
            pass
        elif t in ("si", "di"):
            self.emit(f"{t} = {v}")
            self.r.pop(t, None)
        else:
            self.r[t] = v

    def live(self, at):
        """Registers ax, dx, bx, cx read at the start of a block before being written."""
        i = next((k for k, (a, _) in enumerate(self.lines) if a == at), None)
        need, done, hops = set(), set(), 0
        while i is not None and i < len(self.lines) and len(done) < 4:
            t = self.lines[i][1]
            op, _, rest = t.partition(" ")
            parts = rest.split(", ")
            for reg in ("ax", "bx", "cx", "dx"):
                used = re.search(rf"\b({reg}|{reg[0]}[lh])\b", ", ".join(parts[1:]) if op in ("mov", "lea") and "[" not in parts[0] else rest)
                if (used or op in ("cdq", "cwde") and reg == "ax") and reg not in done and not (op in ("xor", "sub") and parts[0] == parts[-1]):
                    need.add(reg)
                if re.match(rf"({reg}|{reg[0]}[lh])$", parts[0]) and op in ("mov", "lea", "xor", "pop"):
                    done.add(reg)
            if op in ("ret", "retf") and "ax" not in done:
                need.add("ax")                          # (value returned, perhaps)
            if op == "jmp" and re.match(r"0x[0-9a-f]+$", rest) and hops < 4:
                i = next((k for k, (a, _) in enumerate(self.lines) if a == int(rest, 16)), None)
                hops += 1
                continue
            if op[0] == "j" or op in ("call", "lcall", "ret", "retf"):
                break
            i += 1
        return need

    def leave(self, to):
        s = [f"{x}={self.r[x]}" for x in ("ax", "dx", "bx", "cx") if x in self.live(to) and self.r.get(x, x) != x]
        return "   {" + ", ".join(s) + "}" if s else ""

    def run(self):
        self.r, self.stack, self.flag = {}, [], ("?", "0")
        k, dead = 0, False
        while k < len(self.lines):
            at, t = self.lines[k]
            if at in self.targets:
                if not dead and self.leave(at):
                    self.emit(self.leave(at).strip())
                self.r = {x: v for x, v in self.r.items() if x == "es" and False}
                self.out.append(f"{at:05x}:")
                dead = False
            if dead:
                k += 1
                continue
            op, _, rest = t.partition(" ")
            p = rest.split(", ") if rest else []
            nxt = self.lines[k + 1][1] if k + 1 < len(self.lines) else ""
            if op in ("nop", "leave", "cld", "pushf", "popf") or t in ("push bp", "mov bp, sp", "pop bp") or (op == "sub" and p[0] == "sp"):
                pass
            elif op == "push" and (p[0] in ("cs", "ds", "ss") or p[0] in ("si", "di") and k < 8 and not any(
                    re.match(r"(mov|xor|lea|sub) [sd]i, ", x) for _, x in self.lines[:k])):
                pass
            elif op == "pop" and p[0] in ("si", "di", "ds", "es") and "ret" in " ".join(x for _, x in self.lines[k:k + 5]):
                pass
            elif op == "mov":
                self.set(p[0], self.val(p[1]))
            elif op == "lea":
                m = re.match(r"\[bp ([+-]) (\w+)\]", p[1])
                self.set(p[0], f"&{'a' if m[1] == '+' else 'v'}{num(m[2]):X}" if m else self.mem(p[1])[0] + "@")
            elif op in ("les", "lds"):
                x = self.mem(p[1].replace("ptr ", ""))[0]
                self.r[p[0]], self.r["es"] = "0", f"*{x}"
            elif op == "push":
                self.stack.append(address(self.val(p[0])))
            elif op == "pop":
                self.set(p[0], self.stack.pop() if self.stack else "pop")
            elif op in ("cwde", "cbw"):
                pass
            elif op in ("cdq", "cwd"):
                self.r["dx"] = f"sgn({self.r.get('ax', 'ax')})"
            elif op in ("shl", "sal"):
                self.set(p[0], times(self.val(p[0]), 1 << num(p[1])) if p[1] != "cl" else f"{par(self.val(p[0]))} << cl")
            elif op in ("sar", "shr"):
                self.set(p[0], f"{par(self.val(p[0]))} {'>>' if op == 'sar' else '>>u'} {self.val(p[1])}")
                self.flag = (self.val(p[0]), "0")
            elif op in ("xor", "sub") and len(p) == 2 and p[0] == p[1]:
                self.set(p[0], "0")
            elif op == "sbb" and p[0] == p[1] == "ax" and nxt == "inc ax":
                x = self.r.get("ax", "ax")
                self.r["ax"] = f"({x[1:] if x.startswith('-') else x} == 0)"
                k += 1
            elif op in ("add", "sub", "and", "or", "xor", "adc", "sbb"):
                if p[0] == "sp":
                    pass
                elif op == "or" and p[0] == p[1]:
                    self.flag = (self.val(p[0]), "0")
                else:
                    a, b = self.val(p[0]), self.val(p[1])
                    if op == "sub" and nxt[:3] != "sbb" and a.startswith("(") and b == "sgn(" + a + ")":
                        v = f"abs({a})"
                    else:
                        v = plus(a, b) if op == "add" else f"{par(a)} {dict(sub='-', xor='^', adc='+c', sbb='-c').get(op, {'and': '&', 'or': '|'}.get(op))} {par(b)}"
                    if op == "sub" and re.fullmatch(r"\((.+) \^ sgn\(\1\)\)|(.+) \^ sgn\(\2\)", a):
                        v = f"abs({a.split(' ^ ')[0]})"
                    if "[" in p[0]:
                        self.emit(f"{a} {dict(add='+', sub='-', xor='^', adc='+c', sbb='-c').get(op, {'and': '&', 'or': '|'}.get(op))}= {b}")
                        self.flag = (a, "0")
                    else:
                        self.set(p[0], v)
                        self.flag = (v if p[0] not in ("si", "di") else p[0], "0")
            elif op in ("inc", "dec"):
                if p[0] != "sp":
                    if "[" in p[0] or p[0] in ("si", "di"):
                        a = self.val(p[0])
                        self.emit(f"{a} {'+' if op == 'inc' else '-'}= 1")
                        self.flag = (a, "0")
                        self.r.pop(p[0], None)
                    else:
                        self.r[p[0]] = plus(self.val(p[0]), "1" if op == "inc" else "-1")
                        self.flag = (self.r[p[0]], "0")
            elif op == "neg":
                x = self.val(p[0])
                self.set(p[0], x[1:] if re.fullmatch(r"-\w+", x) else "-" + par(x))
            elif op in ("imul", "mul"):
                x = self.val(p[0])
                a = self.r.get("ax", "ax")
                m = re.fullmatch(r"(\d+)|([0-9A-F]+)h", x)
                self.r["ax"] = times(a, int(m[1]) if m[1] else int(m[2], 16)) if m else f"{par(a)}*{par(x)}"
                self.r["dx"] = f"hi({self.r['ax']})"
            elif op in ("idiv", "div"):
                a, x = self.r.get("ax", "ax"), self.val(p[0])
                self.r["ax"], self.r["dx"] = f"{par(a)} / {par(x)}", f"{par(a)} % {par(x)}"
            elif op in ("cmp", "test"):
                self.flag = (self.val(p[0]), self.val(p[1])) if op == "cmp" else (f"{self.val(p[0])} & {self.val(p[1])}", "0")
            elif op in ("call", "lcall"):
                m = re.match(r"(?:0x)?([0-9a-f]+)$", p[0])
                to = int(m[1], 16) if m else 0
                n = 0
                if nxt.startswith("add sp, "):
                    n = num(nxt.split(", ")[1]) // 2
                elif nxt in ("inc sp", "pop cx"):
                    n = 1
                elif to:
                    for _, x in E.ins(to) and [(x[0], x[1]) for x in E.ins(to)]:
                        if x.startswith("ret"):
                            n = num(x.split()[1]) // 2 if " " in x.strip() else 0
                            break
                n = min(n, len(self.stack))
                args = self.stack[len(self.stack) - n:][::-1]
                del self.stack[len(self.stack) - n:]
                name = KNOWN.get(to, f"F{to:05x}" if to else f"({p[0]})")
                if name in ("lmul", "ldiv", "lshl", "lsar"):
                    a = f"{self.r.get('dx', 'dx')}:{self.r.get('ax', 'ax')}" if name != "ldiv" else ""
                    b = f"{self.r.get('cx', 'cx')}:{self.r.get('bx', 'bx')}" if name == "lmul" else ", ".join(args) if name == "ldiv" else self.r.get("cx", "cx")
                    self.n += 1
                    self.emit(f"r{self.n} = {name}({a}{', ' if a else ''}{b})")
                else:
                    self.n += 1
                    if name == "copy" and len(args) >= 2:
                        args.append(self.r.get("cx", "cx"))
                    self.emit(f"r{self.n} = {name}({', '.join(args)})")
                self.r.update(ax=f"r{self.n}", dx=f"r{self.n}h")
                self.r.pop("bx", None)
                self.r.pop("cx", None)
                self.flag = (f"r{self.n}", "0")
            elif op == "jmp":
                m = re.match(r"0x([0-9a-f]+)$", p[0])
                if at in self.jump:
                    self.emit(f"switch {self.r.get('bx', 'bx')}/2 : " + " ".join(f"{i}:{x:05x}" for i, x in enumerate(self.jump[at])))
                else:
                    self.emit(f"goto {int(m[1], 16):05x}{self.leave(int(m[1], 16))}" if m else t)
                dead = True
            elif op in NEG:
                to = int(p[0], 16)
                a, b = self.flag
                c = NEG[op]
                if nxt.startswith("jmp 0x") and to == (self.lines[k + 2][0] if k + 2 < len(self.lines) else 0):
                    inv = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
                    c = inv[c.rstrip("u")] + ("u" if c.endswith("u") else "")
                    to = int(nxt[6:], 16)
                    over = self.lines[k + 2][0]
                    keep = self.targets.get(over, [])
                    if at in keep:
                        keep.remove(at)
                        if not keep:
                            del self.targets[over]
                    k += 1
                self.emit(f"if {a} {c} {b} goto {to:05x}{self.leave(to)}")
            elif op.startswith("ret"):
                x = self.r.get("ax")
                self.emit("return" + (f" {x}" if x and x != "ax" else "") + (f"   [{rest}]" if rest else ""))
                dead = True
            else:
                self.emit(f"?? {t}")
            k += 1


if __name__ == "__main__":
    for x in sys.argv[1:]:
        a = int(x, 16)
        g = Function(a)
        print(f"== F{a:05x}")
        print("\n".join(g.out))
