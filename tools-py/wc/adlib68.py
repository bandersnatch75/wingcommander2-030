#!/usr/bin/env python3
# src/adlib.i (the AdLib driver, 68030) executed in Unicorn, for test_adlib.py -6 : its state (ad_st : the driver's
# first CV_ADLIB bytes, the PC's byte order) compared with the original's block, its writes (ad_buf) with the
# OPL's. Raw binary at $1000 in build/u68/adlib_u.bin.
import struct
import subprocess
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68030, UC_M68K_REG_A0, UC_M68K_REG_A7, UC_M68K_REG_D0,
                                UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_PC)

sys.path.insert(0, str(Path(__file__).parent))
import make_music  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "build/u68"
DATA = 0x100000                 # the AdLib's data of MUSIC.DAT
STACK = 0x3F0000
RET = 0xF00
ENTRY = {"start": "ad_start", "silence": "ad_silence", "tick": "ad_tick", "note": "ad_note",
         "control": "ad_ctl", "bend": "ad_bend", "program": "ad_prog"}


def assemble():
    FOLDER.mkdir(parents=True, exist_ok=True)
    text, bss, in_bss = [], [], False
    for line in (ROOT / "src/adlib.i").read_text().splitlines():
        s = line.split(";")[0].split()
        if s[:1] == ["section"] or (len(s) > 1 and s[1] == "section"):
            in_bss = s[-1] == "bss"
            continue
        (bss if in_bss else text).append(line)
    src = (f"CV_ADLIB\tequ\t${make_music.ADLIB_STATE:x}\n\torg\t$1000\n" + "\n".join(text) + "\n\teven\n"
           + "\n".join(bss) + "\n\teven\nend_binary:\n")
    (FOLDER / "adlib_u.s").write_text(src)
    r = subprocess.run([str(ROOT / "tools/bin/vasmm68k_mot"), "-m68030", "-Fbin", "-quiet",
                        "-L", str(FOLDER / "adlib_u.lst"), "-o", str(FOLDER / "adlib_u.bin"),
                        str(FOLDER / "adlib_u.s")], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-4000:], r.stderr[-4000:])
        sys.exit(1)
    syms, inside = {}, False
    for line in (FOLDER / "adlib_u.lst").read_text(errors="replace").splitlines():
        if line.startswith("Symbols by value:"):
            inside = True
        elif inside and len(line) > 9 and line[8] == " ":
            syms[line[9:].strip()] = int(line[:8], 16)
    return (FOLDER / "adlib_u.bin").read_bytes(), syms


class AdLib68:
    def __init__(self, drv, tim):
        code, self.syms = assemble()
        u = self.u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68030)
        u.mem_map(0, 0x400000)
        u.mem_write(0x1000, code)
        u.mem_write(DATA, bytes(drv[:make_music.ADLIB_STATE]) + bytes(tim))
        self.call("start", (), a0=DATA)

    def call(self, name, d=(), a0=None):
        u = self.u
        head = struct.unpack(">H", u.mem_read(self.syms["ad_head"], 2))[0]
        for r, v in zip((UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2), d):
            u.reg_write(r, v & 0xFFFFFFFF)
        if a0 is not None:
            u.reg_write(UC_M68K_REG_A0, a0)
        u.mem_write(STACK - 4, struct.pack(">I", RET))
        u.reg_write(UC_M68K_REG_A7, STACK - 4)
        u.emu_start(self.syms[ENTRY[name]], RET, count=5_000_000)
        if u.reg_read(UC_M68K_REG_PC) != RET:
            raise RuntimeError(f"{name} : not over (pc {u.reg_read(UC_M68K_REG_PC):x})")
        if u.reg_read(UC_M68K_REG_A7) != STACK:
            raise RuntimeError(f"{name} : the stack {u.reg_read(UC_M68K_REG_A7):x}")
        new = struct.unpack(">H", u.mem_read(self.syms["ad_head"], 2))[0]
        size = 2 * 1024
        n = (new - head) % size
        raw = bytes(u.mem_read(self.syms["ad_buf"], size))
        raw = (raw + raw)[head:head + n]
        return [(raw[k], raw[k + 1]) for k in range(0, n, 2)]

    def block(self):
        return bytes(self.u.mem_read(self.syms["ad_st"], 0x26A))

    def regs(self):
        return [self.u.reg_read(r) for r in (UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2)]
