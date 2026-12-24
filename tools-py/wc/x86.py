#!/usr/bin/env python3
# 16-bit x86 disassembly of an area of a file (capstone), for the analysis of WC.EXE.
# Usage : x86.py FILE START LENGTH   (offsets in the file ; for WC.EXE the image of the
# program starts at 0x1200 : address = offset - 0x1200)
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
f, begin, n = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
d = open(f, "rb").read()[begin:begin + n]
for i in Cs(CS_ARCH_X86, CS_MODE_16).disasm(d, begin):
    print(f"{i.address:06x}  {i.bytes.hex():16s} {i.mnemonic} {i.op_str}")
