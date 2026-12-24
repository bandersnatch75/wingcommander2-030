#!/usr/bin/env python3
"""Check that a program's startup runs on a 68000 (src/machcheck.i), up to its refusal.

Usage: tools-py/check68000.py PROG.PRG [...]

Disassembles the TEXT segment from its first byte as a 68000 (capstone) and stops at the
refusal's Pterm0 (`move.w #8,-(sp)` Cnecin, `trap #1`, `addq.l #2,sp`, `clr.w -(sp)`, `trap #1`).
Every instruction on the way must be a 68000 one: no bsr.l / bra.l (opcode $61ff / $60ff), no
68020+ instruction or addressing mode. Exit code 1 if one is found (or no refusal is found).
"""
import struct
import sys

import capstone

MAX = 0x800   # bytes looked at: the check is near the start


def check(path):
    d = open(path, 'rb').read()
    if struct.unpack('>H', d[:2])[0] != 0x601a:
        print(f'{path}: not a TOS program')
        return False
    text = struct.unpack('>I', d[2:6])[0]
    code = d[28:28 + min(text, MAX)]
    md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_BIG_ENDIAN | capstone.CS_MODE_M68K_000)
    md.skipdata = False
    seq = []
    off = 0
    while off < len(code):
        ins = next(md.disasm(code[off:], off, 1), None)
        word = struct.unpack('>H', code[off:off + 2])[0]
        if ins is None or word in (0x61ff, 0x60ff):
            print(f'{path}: text+${off:x}: not a 68000 instruction (${word:04x})')
            return False
        seq.append(f'{ins.mnemonic} {ins.op_str}')
        if seq[-5:] == ['move.w #$8, -(a7)', 'trap #$1', 'addq.l #$2, a7', 'clr.w -(a7)', 'trap #$1']:
            print(f'{path}: 68000 code up to the refusal (text+${off:x}), {len(seq)} instructions')
            return True
        off += ins.size
    print(f'{path}: no refusal (Cnecin, Pterm0) in the first ${MAX:x} bytes')
    return False


if __name__ == '__main__':
    ok = all([check(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)
