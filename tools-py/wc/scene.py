"""Scenes of WC2 (IFF files GAMEFLOW.Snn, SERIES.Snn, INCIDENT.Snn, CAMPAIGN.Snn ... : FORM CSCP) and their scripts' bytecode.

The interpreter : WC2.EXE 0x4d320 (overlay 0x4ab30), one op per loop (0x4d5f4), table of 0xBA handlers at cs:51D0 ; an
expression stack of words (bp-1C .. bp-0E), the variables at the far pointer CF3A (the gameflow's globals : 0x52fc3 sets
var 2 = 1000, var 3 = the incident's number, vars 0Ch, 0Dh = 467F, 4681).

A CSCP : FORM SHAP (FILE : the images' file), FORM FILM (FILE : the file whose symbols are imported, e.g. series.s00), then
FORMs SPRT, PLNE, SEQU, SCNE (and others), each a FORM SCRP : OFST (count, then count longs : the entry of each symbol,
-1 = imported ; relative to 2 + 4 * (count - 1)) and SYMB (the symbols' names, zero ended).

Usage : scene.py FILE [BLOCK...]    (the blocks' scripts disassembled)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from container import blocks

ROOT = Path(__file__).resolve().parents[2]
GAMEDAT = ROOT / "orig/gog/GAMEDAT"

# Operands of each op : b byte, s signed byte, w word, r relative word (from the operand), v a variable (bytes FF added, then
# one more), x a byte whose value chooses (7A, 7B : a byte more). Ops not listed : no operand.
OPERANDS = {0x0E: "r", **{k: "r" for k in range(0x0F, 0x17)}, 0x1F: "b", 0x20: "b", 0x21: "b", 0x24: "s", 0x25: "w",
            0x26: "v", 0x27: "w", 0x28: "v", 0x29: "w", 0x3D: "b", 0x4F: "b", 0x57: "b", 0x63: "b", 0x6C: "b", 0x6D: "b",
            0x6E: "b", 0x6F: "w", 0x70: "b", 0x71: "b", 0x74: "b", 0x75: "b", 0x77: "b", 0x78: "bbbv", 0x79: "bb",
            0x7A: "bb", 0x7B: "bb", 0x7F: "b", 0x82: "bb", 0x83: "bbb", 0x84: "b", 0x85: "b", 0x87: "wb", 0x88: "b",
            0x89: "b", 0x8A: "b", 0x8F: "w", 0x90: "b", 0x91: "b", 0x92: "w", 0x93: "b", 0x94: "b", 0x95: "b", 0x97: "b",
            0x99: "v", 0x9E: "b", 0xA2: "b", 0xA5: "b", 0xA6: "bw", 0xA8: "bb", 0xAC: "bb", 0xAD: "b", 0xAE: "b",
            0xAF: "b", 0xB1: "w", 0xB2: "b", 0xB3: "w", 0xB9: "w"}
NAMES = {0x00: "add", 0x01: "sub", 0x02: "mul", 0x03: "div", 0x04: "mod", 0x05: "and", 0x06: "or", 0x07: "not",
         0x08: "random", 0x09: "shl", 0x0A: "sar", 0x0B: "band", 0x0C: "bor", 0x0D: "bxor", 0x0E: "jmp", 0x0F: "jz", **{k: "jnz" for k in range(0x10, 0x17)},
         0x17: "lt", 0x22: "noskip", 0x23: "yield", 0x24: "push", 0x25: "push", 0x26: "load", 0x27: "loadi",
         0x28: "store", 0x29: "storei"}
END = (0x72, 0x73, 0x76, 0xA0)                          # (no handler : an error)


def iff(d, out=None, path=()):
    """[(path of FORM names, tag, body)] of an IFF block."""
    out = [] if out is None else out
    i = 0
    while i + 8 <= len(d):
        tag, n = d[i:i + 4].decode("latin-1"), struct.unpack(">I", d[i + 4:i + 8])[0]
        if tag == "FORM":
            iff(d[i + 12:i + 8 + n], out, path + (d[i + 8:i + 12].decode("latin-1"),))
        else:
            out.append((path, tag, d[i + 8:i + 8 + n]))
        i += 8 + n + (n & 1)
    return out


def scripts(d):
    """{kind (SPRT, PLNE ...) : (code, {symbol : entry or None}, base)} of a CSCP block, and its files (SHAP, FILM)."""
    res, files = {}, {}
    chunks = iff(d)
    for path, tag, body in chunks:
        if tag == "FILE":
            files[path[-1]] = body
    for k, (path, tag, body) in enumerate(chunks):
        if tag == "OFST":
            n = struct.unpack("<H", body[:2])[0]
            offs = struct.unpack(f"<{n}i", body[2:2 + 4 * n])
            names = chunks[k + 1][2].split(b"\0")[:n] if k + 1 < len(chunks) and chunks[k + 1][1] == "SYMB" else []
            base = 2 + 4 * (n - 1)
            res[path[-2]] = (body, {nm.decode("latin-1"): (None if o < 0 else base + o) for nm, o in zip(names, offs)},
                             2 + 4 * n)
    return res, files


def decode(code, at):
    """(op, operands, next) at code[at]."""
    op = code[at]
    i = at + 1
    args = []
    for c in OPERANDS.get(op, ""):
        if c in "bx":
            args.append(code[i])
            i += 1
        elif c == "s":
            args.append(code[i] - (code[i] >= 128) * 256)
            i += 1
        elif c in "wr":
            v = struct.unpack("<h", code[i:i + 2])[0]
            args.append(i + v if c == "r" else v)
            i += 2
        elif c == "v":
            v = 0
            while code[i] == 0xFF:
                v += 0xFF
                i += 1
            v += code[i]
            i += 1
            args.append(v)
    return op, args, i


def listing(code, start, labels=None):
    """Lines of the code from start to the end of the chunk."""
    labels = labels or {}
    out = []
    at = start
    while at < len(code):
        op, args, nxt = decode(code, at)
        name = NAMES.get(op, f"op{op:02x}")
        if op in (0x0E,) + tuple(range(0x0F, 0x17)):
            a = f"@{args[0]:04x}"
        else:
            a = " ".join(str(x) for x in args)
        out.append(f"{labels.get(at, ''):>16} {at:04x}  {code[at:nxt].hex(' '):<20} {name} {a}")
        if op in END:
            out.append("   (no handler)")
        at = nxt
    return out


def check(code, start):
    """Linear decoding from start : (ends exactly at the end, ops without handler met, jumps outside)."""
    at, bad, out = start, [], []
    while at < len(code):
        op, args, nxt = decode(code, at)
        if op in END or op > 0xB9:
            bad.append((at, op))
        if op in range(0x0E, 0x17) and not start <= args[0] < len(code):
            out.append((at, args[0]))
        at = nxt
    return at == len(code), bad, out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    name = sys.argv[1]
    bl = list(blocks((GAMEDAT / name).read_bytes()))
    ks = [int(x, 0) for x in sys.argv[2:]] or range(len(bl))
    for k in ks:
        d = bytes(bl[k][3])
        if d[:4] != b"FORM":
            continue
        res, files = scripts(d)
        print(f"== block {k} : " + " ".join(f"{f} {b[4:].split(bytes(1))[0].decode('latin-1')}" for f, b in files.items()))
        for kind, (code, syms, start) in res.items():
            labels = {v: s for s, v in syms.items() if v is not None}
            print(f"  {kind} : imported " + " ".join(s for s, v in syms.items() if v is None))
            for line in listing(code, start, labels):
                print("   " + line)


if __name__ == "__main__":
    main()
