#!/usr/bin/env python3
# Bench of the original : WC.EXE (the player's copy) executed entirely in Unicorn (16-bit x86, real
# mode), with a minimal DOS and BIOS written here : exact reference for the reimplementation of
# the logic (docs/analysis.md, "Bench of the original"). Deterministic : clock at 60 Hz injected
# every INSTR_TICK instructions (like the DOSBox of GOG at 4000 cycles), scripted inputs.
#
# Disk C: = fresh copy of orig/gog in emu/bench/cPID at each launch (the game writes there).
# Usage : bench.py [TICKS] [-s script] [-i images_folder] [-p states.npz]
#   TICKS : ticks of 60 Hz after the script ; -s : inputs (Bench.play ; tools-py/wc/scripts/) ;
#   -i : a PNG capture every 60 ticks ; -p : DGROUP at the entry of each flight step
#   (reading : state.py). Example : bench.py -s tools-py/wc/scripts/simulator.txt -p states.npz
#   WC_ARGS : command line of WC.EXE ("Origin" : debugging options ; s n : series, m n : mission, 300C = 1).
import atexit
import os
import struct
import sys
import shutil
from pathlib import Path
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_HOOK_INSN, UC_HOOK_CODE
from unicorn.x86_const import *

ROOT = Path(__file__).resolve().parents[2]
DGROUPS = {"WC2.EXE": 0x1976, "SO1.EXE": 0x1989, "SO2.EXE": 0x1924}   # data segments (relative to the image)
DGROUP = DGROUPS[os.environ.get("BENCH_EXE", "WC2.EXE").upper()]   # (the other offsets below : WC2.EXE's ; SO1 : somap.py)
EXE = os.environ.get("BENCH_EXE", "WC2.EXE").upper()
# x, y of the cursor (words ; copy at 0xD0F0) ; update of a flight step (file 0x5B68 ; WC.EXE : 0x5515) ; SO1, SO2 : somap.py
CURSOR = {"WC2.EXE": 0xCFDE, "SO1.EXE": 0xCEAE, "SO2.EXE": 0xD4D6}[EXE]
FLIGHT_UPDATE = {"WC2.EXE": 0x5B68, "SO1.EXE": 0x5B5A, "SO2.EXE": 0x5B5A}[EXE] - 0x1A00
SEG_BIOS = 0xF000          # initial vectors : F000:4n -> iret (services written in Python)
SEG_PSP = 0x0820           # (DOSBox + loadfix -1 : first free block at 0x0800)
END_MEM = 0xA000           # 640 KB
EMS_FRAME = 0xE000         # BENCH_EMS : page frame,
EMS_STUB = 0xD800          #  segment of the driver's name,
EMS_PAGES = 960            #  15 MB (GOG's DOSBox : memsize 16)
INSTR_TICK = 66_666        # instructions per tick of 60 Hz (4 000 000 instructions / s)

R16 = {'ax': UC_X86_REG_AX, 'bx': UC_X86_REG_BX, 'cx': UC_X86_REG_CX, 'dx': UC_X86_REG_DX,
       'si': UC_X86_REG_SI, 'di': UC_X86_REG_DI, 'bp': UC_X86_REG_BP, 'sp': UC_X86_REG_SP,
       'cs': UC_X86_REG_CS, 'ds': UC_X86_REG_DS, 'es': UC_X86_REG_ES, 'ss': UC_X86_REG_SS,
       'ip': UC_X86_REG_IP, 'fl': UC_X86_REG_EFLAGS}


# key codes of the PC (set 1)
KEYS = {'esc': 0x01, 'enter': 0x1C, 'space': 0x39, 'up': 0x48, 'down': 0x50,
           'left': 0x4B, 'right': 0x4D, 'tab': 0x0F, 'backspace': 0x0E, 'ctrl': 0x1D, 'alt': 0x38,
           'shift': 0x2A, 'f1': 0x3B, 'f2': 0x3C, 'f3': 0x3D, 'f4': 0x3E, 'f5': 0x3F, 'f6': 0x40, 'f7': 0x41,
           'f8': 0x42, 'f9': 0x43, 'f10': 0x44, 'f11': 0x57, 'f12': 0x58, '+': 0x0D, 'equal': 0x0D,
           '-': 0x0C, '.': 0x34, ',': 0x33, 'insert': 0x52, 'delete': 0x53, 'pad5': 0x4C,
           'pad7': 0x47, 'pad9': 0x49, 'pad1': 0x4F, 'pad3': 0x51}
for _i, _c in enumerate("1234567890"):
    KEYS[_c] = 0x02 + _i
for _line, _start in (("qwertyuiop", 0x10), ("asdfghjkl", 0x1E), ("zxcvbnm", 0x2C)):
    for _i, _c in enumerate(_line):
        KEYS[_c] = _start + _i


ASCII = {0x01: 0x1B, 0x1C: 0x0D, 0x39: 0x20, 0x0F: 0x09, 0x0E: 0x08, 0x0D: ord('='),
         0x0C: ord('-')}
for _n, _c in KEYS.items():
    if len(_n) == 1 and _n.isalnum():
        ASCII[_c] = ord(_n)


class Stop(Exception):
    pass


class Bench:
    def __init__(self, exe=None, disk=None, trace=False):
        self.trace = trace
        exe = exe or os.environ.get("BENCH_EXE", "WC2.EXE")
        # disk C: : fresh copy of orig/gog at each bench (the game writes scores and saves there :
        # a run never depends on the previous one), unless a disk is given
        if disk is None:
            # (one folder per process : several benches can run together)
            self.disk = ROOT / f"emu/bench/c{os.getpid()}"
            shutil.rmtree(self.disk, ignore_errors=True)
            self.disk.mkdir(parents=True)
            atexit.register(shutil.rmtree, self.disk, True)
            src = ROOT / "orig/gog"
            shutil.copytree(src / "GAMEDAT", self.disk / "GAMEDAT")
            for f in list(src.glob("*.EXE")) + list(src.glob("*.[cC][fF][gG]")):
                shutil.copy(f, self.disk)
            for f in os.environ.get("BENCH_NO", "").split(","):   # BENCH_NO=F1,F2 : files of
                if f:                                              #  GAMEDAT removed (SAVEGAME.WLD)
                    (self.disk / "GAMEDAT" / f).unlink()
            for f in os.environ.get("BENCH_ADD", "").split(","):  # BENCH_ADD=FILE=DIR/NAME,... : files
                if f:                                              #  added to C: (a WC1 save)
                    a, b = f.split("=")
                    (self.disk / b).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(a, self.disk / b)
            if "BENCH_CFG" in os.environ:                           # BENCH_CFG="v a904" : WC2.CFG
                (self.disk / "WC2.CFG").write_text(os.environ["BENCH_CFG"])   # (without z : no
                                                                                    #  Secret Missions)
        else:
            self.disk = Path(disk)
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 0x110000)
        # vectors -> F000:4n (iret) ; BIOS data area
        for n in range(256):
            mu.mem_write(4 * n, struct.pack("<HH", 4 * n, SEG_BIOS))
            mu.mem_write(SEG_BIOS * 16 + 4 * n, b"\xcf")
        # int 9 of an AT BIOS : in al,60h ; int 15h AH=4F (CF=1 in ; WC2 reads the keyboard there) ; CF=1 out :
        # int F9h (Python : the buffer of int 16h) ; end of interrupt ; iret
        mu.mem_write(SEG_BIOS * 16 + 0x800, bytes.fromhex("50 e4 60 b4 4f f9 cd 15 73 02 cd f9 b0 20 e6 20 58 cf"))
        mu.mem_write(4 * 9, struct.pack("<HH", 0x800, SEG_BIOS))
        # int 15h AH=C0 : configuration table (feature byte 1, bit 4 : keyboard intercept)
        mu.mem_write(SEG_BIOS * 16 + 0x840, bytes.fromhex("08 00 fc 01 00 70 00 00 00 00"))
        mu.mem_write(0x410, struct.pack("<H", 0x0021))         # equipment (VGA colour)
        mu.mem_write(0x413, struct.pack("<H", 640))
        mu.mem_write(0x449, b"\x03")                           # text mode 3
        mu.mem_write(0x463, struct.pack("<H", 0x3D4))         # base of the CRTC (colour)
        mu.mem_write(0x44A, struct.pack("<H", 80))
        self.ticks = 0              # ticks of 60 Hz injected
        self.instr = 0
        self.dac = bytearray(768)
        self.dac_i = 0              # write index (3C8), read index (3C7) : x 3 + component
        self.dac_l = 0
        self.dac_r = 0
        self.port60 = 0
        self.mpu = []               # MPU-401 (Roland) : (tick, byte) written to 330h
        self.mpu_ack = 0            # a command written to 331h : 0xFE to read at 330h
        self.opl = []               # AdLib (OPL2) : (tick, register, value) written to 388h / 389h
        self.opl_reg = 0
        self.p64 = 0x1C             # state of the keyboard controller (bit 0 : byte to read)
        self.pit = 0xFFFF           # counter of channel 0 : goes down at each read (waits)
        self.pit_byte = 0
        self.keys = []           # queue of int 16h : (scan << 8) | ascii
        self.files = {}          # handle -> [path, contents (bytearray), position, written]
        self.dta = (0, 0x80)
        self.cwd = ""               # current folder (relative to the disk, without C:)
        self.blocks = {}             # segment -> paragraphs (DOS allocations)
        self.done = None
        self.planned = []           # (tick, key code) : presses and releases to inject
        self.mouse_state = [160, 100, 0]  # x, y, buttons
        self.mouse_n = [[0, 0], [0, 0]]
        self.mouse_calls = {}
        self.pending = {}        # hardware interrupts waiting : n -> code (keyboard)
        self.unknowns = set()
        self.log = []
        self.load(exe)
        mu.hook_add(UC_HOOK_INTR, self._int)
        self.ems = None
        self.sb_read, self.sb_reset, self.sb_cmd, self.sb_rate, self.sb_due, self.speech, self.dma = [], 0, None, 0, [], [], {}
        if os.environ.get("BENCH_EMS"):              # the driver EMMXXXX0 (name at vector's segment:000A), whose
            self.ems = dict(free=EMS_PAGES, next=1, handles={}, map=[None] * 4, saved={})   # code jumps to F000:019C
            mu.mem_write(EMS_STUB * 16 + 0x0A, b"EMMXXXX0\xea" + struct.pack("<HH", 4 * 0x67, SEG_BIOS))
            mu.mem_write(4 * 0x67, struct.pack("<HH", 0x12, EMS_STUB))
        mu.hook_add(UC_HOOK_CODE, self._bios, None, SEG_BIOS * 16, SEG_BIOS * 16 + 0x3FF)
        self.step = 0                # flight step (calls of the update)
        self.at_step = []            # functions called at each step (bench) before the update
        self.at_tick = []           # functions called at the end of each tick (bench)
        self.after_read = []     # f(bench, path, position, linear address, size) after
                                    #  each DOS read (overlays loaded : check_ia.py)
        if FLIGHT_UPDATE is not None:
            a = self.base * 16 + FLIGHT_UPDATE
            mu.hook_add(UC_HOOK_CODE, self._step, None, a, a)
        mu.hook_add(UC_HOOK_INSN, self._in, None, 1, 0, UC_X86_INS_IN)
        mu.hook_add(UC_HOOK_INSN, self._out, None, 1, 0, UC_X86_INS_OUT)

    # --- registers ------------------------------------------------------------------------------------
    def r(self, n):
        return self.mu.reg_read(R16[n]) & 0xFFFF

    def w(self, n, v):
        self.mu.reg_write(R16[n], v & 0xFFFF)

    def lin(self, seg, off):
        return ((seg << 4) + off) & 0xFFFFF

    def read_mem(self, seg, off, n):
        return bytes(self.mu.mem_read(self.lin(seg, off), n))

    def string(self, seg, off, over=0):
        a, s = self.lin(seg, off), b""
        while True:
            c = self.mu.mem_read(a, 1)[0]
            if c == over:
                return s.decode("latin-1")
            s += bytes([c])
            a += 1

    def carry(self, v):
        fl = self.mu.reg_read(UC_X86_REG_EFLAGS)
        self.mu.reg_write(UC_X86_REG_EFLAGS, (fl | 1) if v else (fl & ~1))

    def zf(self, v):
        fl = self.mu.reg_read(UC_X86_REG_EFLAGS)
        self.mu.reg_write(UC_X86_REG_EFLAGS, (fl | 0x40) if v else (fl & ~0x40))

    # --- MZ loading -----------------------------------------------------------------------------------
    def load(self, exe):
        d = (self.disk / exe).read_bytes()
        (sig, last, pages, nrel, header, minalloc, maxalloc, ss, sp, _, ip, cs, trel) = \
            struct.unpack("<13H", d[:26])
        assert sig == 0x5A4D
        size = pages * 512 - (512 - last if last else 0) - header * 16
        image = d[header * 16: header * 16 + size]
        base = SEG_PSP + 0x10
        self.mu.mem_write(base * 16, image)
        for k in range(nrel):
            o, s = struct.unpack("<HH", d[trel + 4 * k: trel + 4 * k + 4])
            a = (base + s) * 16 + o
            v = struct.unpack("<H", self.mu.mem_read(a, 2))[0]
            self.mu.mem_write(a, struct.pack("<H", (v + base) & 0xFFFF))
        # PSP : int 20h, end of the memory, environment (COMSPEC + path of the program)
        env = SEG_PSP - 0x10
        e = b"COMSPEC=C:\\COMMAND.COM\0PATH=C:\\\0\0\x01\0C:\\" + exe.encode() + b"\0"
        self.mu.mem_write(env * 16, e)
        psp = bytearray(256)
        psp[0:2] = b"\xcd\x20"
        struct.pack_into("<H", psp, 2, END_MEM)
        struct.pack_into("<H", psp, 0x2C, env)
        args = __import__("os").environ.get("WC_ARGS", "")   # WC_ARGS : command line (e.g. "Origin s1 m1" :
        tail = (" " + args if args else "").encode()          #  debugging mode, series 1, mission 1)
        psp[0x80] = len(tail)
        psp[0x81:0x81 + len(tail) + 1] = tail + b"\r"
        self.mu.mem_write(SEG_PSP * 16, bytes(psp))
        self.blocks[SEG_PSP] = END_MEM - SEG_PSP      # the program has all the memory (DOS)
        self.dta = (SEG_PSP, 0x80)
        for n, v in (('ds', SEG_PSP), ('es', SEG_PSP), ('ss', base + ss), ('sp', sp),
                     ('cs', base + cs), ('ip', ip)):
            self.w(n, v)
        self.mu.reg_write(UC_X86_REG_EFLAGS, 0x0202)
        self.base = base

    # --- interrupts -----------------------------------------------------------------------------------
    def vector(self, n):
        return struct.unpack("<HH", self.mu.mem_read(4 * n, 4))

    def to(self, n, ip_return):
        """Interrupt n to the handler of the program (stack : flags, cs, ip)."""
        off, seg = self.vector(n)
        sp = (self.r('sp') - 6) & 0xFFFF
        fl = self.mu.reg_read(UC_X86_REG_EFLAGS) & 0xFFFF
        self.mu.mem_write(self.lin(self.r('ss'), sp), struct.pack("<HHH", ip_return, self.r('cs'), fl))
        self.w('sp', sp)
        self.mu.reg_write(UC_X86_REG_EFLAGS, fl & ~0x0300)
        self.w('cs', seg)
        self.w('ip', off)

    def _int(self, mu, n, _):
        """Instruction int n : always through the table of the vectors (like the processor)."""
        self.to(n, self.r('ip'))

    def _bios(self, mu, address, size, _):
        """Execution arrived at F000:4n (initial vector, called by int or by a handler
        of the program that chains the old vector) : service n in Python, then return like DOS /
        BIOS (ip, cs popped, current flags kept except IF taken back from the caller)."""
        n = (address - SEG_BIOS * 16) >> 2
        self.waiting = False
        f = getattr(self, f"int{n:02x}", None)
        if f is None:
            self.unknown(f"int {n:02x}h ax={self.r('ax'):04x}")
        else:
            f()
        if self.waiting:                     # blocking service : we stay here, interrupts allowed
            self.mu.reg_write(UC_X86_REG_EFLAGS, self.mu.reg_read(UC_X86_REG_EFLAGS) | 0x200)
            self.w('ip', address - SEG_BIOS * 16)
            self.mu.emu_stop()
            return
        sp = self.r('sp')
        ip, cs, fl = struct.unpack("<HHH", self.mu.mem_read(self.lin(self.r('ss'), sp), 6))
        self.w('sp', sp + 6)
        cur = self.mu.reg_read(UC_X86_REG_EFLAGS)
        self.mu.reg_write(UC_X86_REG_EFLAGS, (cur & ~0x200) | (fl & 0x200))
        self.w('cs', cs)
        self.w('ip', ip)

    def unknown(self, what):
        if what not in self.unknowns:
            self.unknowns.add(what)
            print(f"[bench] non gere : {what} a {self.r('cs'):04x}:{self.r('ip'):04x}", file=sys.stderr)

    def hw(self, n):
        """Hardware interrupt (if IF)."""
        if not (self.mu.reg_read(UC_X86_REG_EFLAGS) & 0x200):
            return False
        self.to(n, self.r('ip'))
        return True

    def int08(self):
        self.bios_tick()

    def intf9(self):
        """Keyboard of the BIOS (called by the handler of the game that chains the old vector) :
        press -> buffer of int 16h (code << 8 | ascii)."""
        self.int09_seen = getattr(self, 'int09_seen', 0) + 1
        c = self.port60
        if c & 0x80:
            return
        self.keys.append((c << 8) | ASCII.get(c, 0))

    def bios_tick(self):
        t = struct.unpack("<I", self.mu.mem_read(0x46C, 4))[0] + 1
        self.mu.mem_write(0x46C, struct.pack("<I", t))

    # --- ports ----------------------------------------------------------------------------------------
    def _in(self, mu, port, size, _):
        if port == 0x3DA:                       # vertical retrace : alternates
            self.dac_r ^= 0x09
            return self.dac_r
        if port == 0x60:
            self.p64 = 0x1C
            return self.port60
        if port == 0x64:
            return self.p64
        if port == 0x40:                        # channel 0 of the PIT : low byte then high
            if self.pit_byte == 0:
                self.pit = (self.pit - 12) & 0xFFFF
                v = self.pit & 0xFF
            else:
                v = self.pit >> 8
            self.pit_byte ^= 1
            return v
        if self.ems is not None and 0x220 <= port <= 0x22F:   # Sound Blaster (with BENCH_EMS : the speech)
            return self.sb_in(port)
        if port == 0x201:                       # joystick absent
            return 0xFF
        if port == 0x331:                       # MPU-401 status : ready to write (bit 6 = 0),
            return 0x00 if self.mpu_ack else 0x80   # a byte to read (bit 7 = 0) after a command
        if port == 0x330:
            self.mpu_ack = 0
            return 0xFE
        if port == 0x3C9:
            v = self.dac[self.dac_l % 768]
            self.dac_l += 1
            return v
        if port in (0x42, 0x61, 0x21, 0xA1, 0x3C7, 0x3C8, 0x3C4, 0x3C5, 0x3CE, 0x3CF):
            return 0
        self.unknown(f"in {port:x}")
        return 0xFF

    def _out(self, mu, port, size, value, _):
        if self.ems is not None and 0x220 <= port <= 0x22F:
            self.sb_out(port, value & 0xFF)
        elif self.ems is not None and port in (0x02, 0x03, 0x83):        # DMA channel 1 : address, count, page
            self.dma[port] = self.dma.get(port, []) + [value & 0xFF]
        elif self.ems is not None and port in (0x0A, 0x0B, 0x0C):
            if port == 0x0C:
                self.dma[0x02], self.dma[0x03] = [], []
        elif port == 0x3C8:
            self.dac_i = (value & 0xFF) * 3
        elif port == 0x3C7:
            self.dac_l = (value & 0xFF) * 3
        elif port == 0x3C9:
            self.dac[self.dac_i % 768] = value & 0x3F
            self.dac_i += 1
        elif port == 0x43:
            self.pit_byte = 0
        elif port == 0x331:
            self.mpu_ack = 1
        elif port == 0x330:
            self.mpu.append((self.ticks, value & 0xFF))
        elif port == 0x388:
            self.opl_reg = value & 0xFF
        elif port == 0x389:
            self.opl.append((self.ticks, self.opl_reg, value & 0xFF))
        elif port in (0x20, 0x21, 0xA0, 0xA1, 0x40, 0x41, 0x42, 0x61, 0x3C4, 0x3C5,
                      0x3CE, 0x3CF, 0x3D4, 0x3D5, 0x3C2, 0x3C0, 0x201):
            pass
        else:
            self.unknown(f"out {port:x}")

    # --- Sound Blaster (BENCH_EMS) : reset, commands 40 (time constant), 14 (8-bit DMA, its end : IRQ 5 after the
    #     time of the samples at the rate of the time constant), D1 / D3 (speaker) ; self.speech : (tick, linear
    #     address, samples, rate) of each block played --------------------------------------------------------
    def sb_in(self, port):
        if port == 0x22E:
            return 0x80 if self.sb_read else 0x00
        if port == 0x22A:
            return self.sb_read.pop(0) if self.sb_read else 0xFF
        if port == 0x22C:
            return 0x00                          # ready to write
        self.unknown(f"in {port:x}")
        return 0xFF

    def sb_out(self, port, v):
        if port == 0x226:
            if v == 0 and self.sb_reset:
                self.sb_read = [0xAA]
            self.sb_reset = v & 1
        elif port == 0x22C:
            if self.sb_cmd:
                self.sb_cmd[1].append(v)
                if len(self.sb_cmd[1]) == self.sb_cmd[0]:
                    c, args = self.sb_cmd[2], self.sb_cmd[1]
                    self.sb_cmd = None
                    if c == 0x40:
                        self.sb_rate = 1000000 // (256 - args[0])
                    elif c == 0x14:
                        n = args[0] + 256 * args[1] + 1
                        a = (self.dma[0x83][-1] << 16) + self.dma[0x02][0] + (self.dma[0x02][1] << 8) \
                            if len(self.dma.get(0x02, [])) >= 2 and self.dma.get(0x83) else None
                        self.speech.append((self.ticks, a, n, self.sb_rate))
                        self.sb_due.append(self.ticks + max(1, n * 60 // self.sb_rate))
            elif v in (0x40, 0x14):
                self.sb_cmd = ({0x40: 1, 0x14: 2}[v], [], v)
            elif v == 0xE1:
                self.sb_read = [2, 0]
            elif v in (0xD1, 0xD3, 0xD0, 0xD4):
                pass
            else:
                self.unknown(f"SB command {v:02x}")
        else:
            self.unknown(f"out {port:x}")

    # --- BIOS -----------------------------------------------------------------------------------------
    def int10(self):
        ah = self.r('ax') >> 8
        if ah == 0x00:
            self.mu.mem_write(0x449, bytes([self.r('ax') & 0x7F]))
        elif ah == 0x0F:
            self.w('ax', 0x2800 | self.mu.mem_read(0x449, 1)[0])
            self.w('bx', self.r('bx') & 0xFF)
        elif ah == 0x1A:                        # VGA colour
            self.w('ax', 0x001A)
            self.w('bx', 0x0008)
        elif ah == 0x12:
            self.w('bx', 0x0003)
            self.w('cx', 0x0009)
        elif ah == 0x10:
            al = self.r('ax') & 0xFF
            if al == 0x12:                       # block of colours of the DAC
                a = self.lin(self.r('es'), self.r('dx'))
                i, n = self.r('bx'), self.r('cx')
                self.dac[3 * i: 3 * (i + n)] = self.mu.mem_read(a, 3 * n)
            elif al == 0x10:
                i = self.r('bx')
                self.dac[3 * i: 3 * i + 3] = bytes([self.r('dx') >> 8, self.r('cx') >> 8, self.r('cx') & 0xFF])
        elif ah in (0x01, 0x02, 0x03, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0B, 0x0E, 0x11):
            pass
        else:
            self.unknown(f"int 10h ah={ah:02x}")

    def int11(self):
        self.w('ax', 0x0021)

    def int12(self):
        self.w('ax', 640)

    def int15(self):
        if self.r('ax') >> 8 == 0xC0:
            self.w('es', SEG_BIOS)
            self.w('bx', 0x840)
            self.w('ax', self.r('ax') & 0xFF)
            self.carry(False)
            return
        self.carry(True)
        if self.r('ax') >> 8 == 0x4F:          # the code goes on to the BIOS
            return
        self.w('ax', (self.r('ax') & 0xFF) | 0x8600)

    def int16(self):
        ah = self.r('ax') >> 8
        if ah in (0x00, 0x10):
            if not self.keys:                 # waiting : we give control back to the clock
                self.waiting = True
                return
            self.w('ax', self.keys.pop(0))
        elif ah in (0x01, 0x11):
            self.zf(not self.keys)
            if self.keys:
                self.w('ax', self.keys[0])
        elif ah in (0x02, 0x12):
            self.w('ax', 0)
        else:
            self.unknown(f"int 16h ah={ah:02x}")

    def int1a(self):
        ah = self.r('ax') >> 8
        if ah == 0:
            t = struct.unpack("<I", self.mu.mem_read(0x46C, 4))[0]
            self.w('cx', t >> 16)
            self.w('dx', t)
            self.w('ax', 0)
        else:
            self.unknown(f"int 1ah ah={ah:02x}")

    def int2f(self):
        self.w('ax', self.r('ax') & 0xFF00)       # nothing installed (XMS, ...)

    def int33(self):
        """Mouse : position in pixels (x from 0 to 639 like the driver in mode 13h), buttons
        (bit 0 left, bit 1 right) placed by the script."""
        ax = self.r('ax')
        self.mouse_calls[ax] = self.mouse_calls.get(ax, 0) + 1
        if ax == 0:
            self.w('ax', 0xFFFF)
            self.w('bx', 2)
        elif ax == 3:
            self.w('bx', self.mouse_state[2])
            self.w('cx', self.mouse_state[0] * 2)
            self.w('dx', self.mouse_state[1])
        elif ax == 4:
            self.mouse_state[0] = self.r('cx') // 2
            self.mouse_state[1] = self.r('dx')
        elif ax == 5 or ax == 6:                  # counters of presses / releases
            button = self.r('bx')
            n = self.mouse_n[ax - 5][button] if button < 2 else 0
            self.mouse_n[ax - 5][button & 1] = 0
            self.w('ax', self.mouse_state[2])
            self.w('bx', n)
            self.w('cx', self.mouse_state[0] * 2)
            self.w('dx', self.mouse_state[1])
        elif ax == 0x0B:                          # move since the last call
            self.w('cx', 0)
            self.w('dx', 0)
        elif ax in (1, 2, 7, 8, 0x0A, 0x0F, 0x10, 0x13, 0x1A, 0x1D):
            pass
        else:
            self.unknown(f"int 33h ax={ax:04x}")

    def press_button(self, x, y, button=1):
        self.mouse_state[0], self.mouse_state[1] = x, y
        self.mouse_state[2] = button
        self.mouse_n[0][button - 1] += 1

    def _step(self, mu, address, size, _):
        self.step += 1
        for f in self.at_step:
            f(self)

    def dgroup(self):
        """Data segment of the game (64 KB)."""
        return bytes(self.mu.mem_read((self.base + DGROUP) * 16, 0x10000))

    def cursor(self):
        return struct.unpack("<hh", self.mu.mem_read((self.base + DGROUP) * 16 + CURSOR, 4))

    def aim_at(self, x, y, max_ticks=120):
        """Brings the cursor of the game to (x, y) : the game puts the mouse back at each image ; we
        give the position again until its cursor is there."""
        for _ in range(max_ticks):
            if self.cursor() == (x, y):
                return True
            self.mouse_state[0], self.mouse_state[1] = x, y
            self.tick()
        return False

    def click(self, x, y, duration=6):
        self.aim_at(x, y)
        self.press_button(x, y)
        for _ in range(duration):
            self.mouse_state[0], self.mouse_state[1] = x, y
            self.tick()
        self.release()

    def release(self):
        if self.mouse_state[2]:
            self.mouse_n[1][self.mouse_state[2] - 1] += 1
        self.mouse_state[2] = 0

    def int67(self):
        """EMS 4.0 (BENCH_EMS=1 : the speech pack's faces and speech, the full music ; else no EMS, as the
        other tests expect). Page frame E000, 4 pages of 16 KB ; logical pages kept in Python, copied in
        and out of the frame at each mapping."""
        if not self.ems:
            self.w('ax', 0x8400)                  # no EMS
            return
        ah, al, bx, dx = self.r('ax') >> 8, self.r('ax') & 0xFF, self.r('bx'), self.r('dx')
        e = self.ems
        ok = lambda: self.w('ax', self.r('ax') & 0xFF)
        if ah == 0x40:
            ok()
        elif ah == 0x41:
            self.w('bx', EMS_FRAME); ok()
        elif ah == 0x42:
            self.w('bx', e["free"]); self.w('dx', EMS_PAGES); ok()
        elif ah == 0x43:
            if bx > e["free"]:
                self.w('ax', 0x8700); return
            h = e["next"]; e["next"] += 1
            e["handles"][h] = [None] * bx; e["free"] -= bx
            self.w('dx', h); ok()
        elif ah == 0x44:
            self.ems_flush(al)
            if bx == 0xFFFF:
                e["map"][al] = None
            elif dx not in e["handles"]:
                self.unknown(f"EMS handle {dx} (ax={self.r('ax'):04x} bx={bx:04x})")
                self.w('ax', 0x8300)
                return
            else:
                pages = e["handles"][dx]
                if pages[bx] is None:
                    pages[bx] = bytearray(0x4000)
                e["map"][al] = (dx, bx)
                self.mu.mem_write((EMS_FRAME << 4) + 0x4000 * al, bytes(pages[bx]))
            ok()
        elif ah == 0x45:
            for k in range(4):
                if e["map"][k] and e["map"][k][0] == dx:
                    e["map"][k] = None
            e["free"] += len(e["handles"].pop(dx, [])); ok()
        elif ah == 0x46:
            self.w('ax', 0x0040)
        elif ah == 0x47:
            e["saved"][dx] = list(e["map"]); ok()
        elif ah == 0x48:
            for k, m in enumerate(e["saved"].pop(dx, e["map"])):
                self.ems_flush(k)
                e["map"][k] = m
                if m:
                    self.mu.mem_write((EMS_FRAME << 4) + 0x4000 * k, bytes(e["handles"][m[0]][m[1]]))
            ok()
        else:
            self.unknown(f"int 67h ax={self.r('ax'):04x}")
            self.w('ax', 0x8400)

    def ems_flush(self, k):
        m = self.ems["map"][k]
        if m and m[0] in self.ems["handles"]:
            self.ems["handles"][m[0]][m[1]] = bytearray(self.mu.mem_read((EMS_FRAME << 4) + 0x4000 * k, 0x4000))

    # --- DOS ------------------------------------------------------------------------------------------
    def path(self, name):
        name = name.replace("\\", "/")
        if len(name) > 1 and name[1] == ":":
            name = name[2:]
        if not name.startswith("/"):
            name = self.cwd + "/" + name
        p = self.disk
        for part in [x for x in name.split("/") if x and x != "."]:
            found = None
            if p.is_dir():
                for e in p.iterdir():
                    if e.name.upper() == part.upper():
                        found = e
                        break
            p = found if found is not None else p / part.upper()
        return p

    def handle_free(self):
        h = 5
        while h in self.files:
            h += 1
        return h

    def int21(self):
        ax = self.r('ax')
        ah, al = ax >> 8, ax & 0xFF
        ok = lambda: self.carry(False)
        err = lambda e: (self.carry(True), self.w('ax', e))
        if self.trace:
            print(f"[dos] {ah:02x} al={al:02x} bx={self.r('bx'):04x} cx={self.r('cx'):04x} "
                  f"dx={self.r('dx'):04x}", file=sys.stderr)
        if ah == 0x30:
            self.w('ax', 0x0005)                  # DOS 5.0
            self.w('bx', 0)
            self.w('cx', 0)
        elif ah == 0x25:
            self.mu.mem_write(4 * al, struct.pack("<HH", self.r('dx'), self.r('ds')))
        elif ah == 0x35:
            off, seg = self.vector(al)
            self.w('bx', off)
            self.w('es', seg)
        elif ah == 0x4A:
            seg, n = self.r('es'), self.r('bx')
            free = self.max_free(seg)
            if n <= free:
                self.blocks[seg] = n
                ok()
            else:
                err(8)
                self.w('bx', free)
        elif ah == 0x48:
            n = self.r('bx')
            seg = self.alloc(n)
            if seg is None:
                err(8)
                self.w('bx', self.largest())
            else:
                ok()
                self.w('ax', seg)
        elif ah == 0x49:
            self.blocks.pop(self.r('es'), None)
            ok()
        elif ah == 0x3D:
            name = self.string(self.r('ds'), self.r('dx'))
            p = self.path(name)
            if self.trace:
                print(f"[dos] ouvrir {name} (tick {self.ticks})", file=sys.stderr)
            if not p.is_file():
                self.log.append(("ouvrir?", name))
                err(2)
                return
            h = self.handle_free()
            self.files[h] = [p, bytearray(p.read_bytes()), 0, False]
            self.log.append(("ouvrir", name))
            ok()
            self.w('ax', h)
        elif ah == 0x3C:
            name = self.string(self.r('ds'), self.r('dx'))
            p = self.path(name)
            h = self.handle_free()
            self.files[h] = [p, bytearray(), 0, True]
            self.log.append(("creer", name))
            ok()
            self.w('ax', h)
        elif ah == 0x3E:
            f = self.files.pop(self.r('bx'), None)
            if f and f[3]:
                f[0].write_bytes(bytes(f[1]))
            ok()
        elif ah == 0x3F:
            h, n = self.r('bx'), self.r('cx')
            if h == 0:
                ok()
                self.w('ax', 0)
                return
            f = self.files[h]
            data = f[1][f[2]: f[2] + n]
            lin = self.lin(self.r('ds'), self.r('dx'))
            self.mu.mem_write(lin, bytes(data))
            if data:                         # (overlays read over code already translated by Unicorn)
                self.mu.ctl_remove_cache(lin, lin + len(data))
            for g in self.after_read:
                g(self, f[0], f[2], lin, len(data))
            f[2] += len(data)
            ok()
            self.w('ax', len(data))
        elif ah == 0x40:
            h, n = self.r('bx'), self.r('cx')
            data = self.read_mem(self.r('ds'), self.r('dx'), n)
            if h in (1, 2):
                sys.stderr.write(data.decode("latin-1"))
            else:
                f = self.files[h]
                f[1][f[2]: f[2] + n] = data
                f[2] += n
                f[3] = True
            ok()
            self.w('ax', n)
        elif ah == 0x42:
            f = self.files[self.r('bx')]
            d = (self.r('cx') << 16) | self.r('dx')
            if d & 0x80000000:
                d -= 1 << 32
            f[2] = (0, f[2], len(f[1]))[al] + d
            ok()
            self.w('ax', f[2] & 0xFFFF)
            self.w('dx', f[2] >> 16)
        elif ah == 0x44:
            if al == 0:
                h = self.r('bx')
                self.w('dx', 0x80D3 if h < 5 else 0x0002)
                ok()
            else:
                self.w('ax', 0)
                ok()
        elif ah == 0x19:
            self.w('ax', (ax & 0xFF00) | 2)        # C:
        elif ah == 0x0E:
            self.w('ax', (ax & 0xFF00) | 3)
        elif ah == 0x47:
            self.mu.mem_write(self.lin(self.r('ds'), self.r('si')),
                              self.cwd.strip("/").replace("/", "\\").upper().encode() + b"\0")
            ok()
        elif ah == 0x3B:
            name = self.string(self.r('ds'), self.r('dx'))
            p = self.path(name)
            if p.is_dir():
                self.cwd = "/" + str(p.relative_to(self.disk)).replace(".", "")
                self.log.append(("cd", name))
                ok()
            else:
                err(3)
        elif ah in (0x07, 0x08, 0x01):          # read of a key (DOS)
            if not self.keys:
                self.waiting = True
                return
            k = self.keys.pop(0)
            self.w('ax', (ax & 0xFF00) | (k & 0xFF))
        elif ah == 0x1A:
            self.dta = (self.r('ds'), self.r('dx'))
        elif ah == 0x2F:
            self.w('es', self.dta[0])
            self.w('bx', self.dta[1])
        elif ah == 0x2A:
            self.w('cx', 1990)
            self.w('dx', 0x0901)
            self.w('ax', (ax & 0xFF00) | 6)
        elif ah == 0x2C:
            c = self.ticks // 60
            self.w('cx', ((c // 3600 % 24) << 8) | (c // 60 % 60))
            self.w('dx', ((c % 60) << 8) | (self.ticks % 60 * 100 // 60))
        elif ah == 0x33:
            self.w('dx', self.r('dx') & 0xFF00)
        elif ah == 0x4E:
            name = self.string(self.r('ds'), self.r('dx'))
            p = self.path(name)
            if "*" in name or "?" in name or not p.exists():
                self.log.append(("chercher?", name))
                err(18)
                return
            dta = bytearray(43)
            dta[21] = 0x20
            struct.pack_into("<I", dta, 26, p.stat().st_size)
            dta[30:30 + len(p.name)] = p.name.upper().encode()
            self.mu.mem_write(self.lin(*self.dta), bytes(dta))
            ok()
        elif ah == 0x43:                        # attributes of a file
            p = self.path(self.string(self.r('ds'), self.r('dx')))
            if p.exists():
                ok()
                self.w('cx', 0x20)
            else:
                err(2)
        elif ah == 0x4F:
            err(18)
        elif ah == 0x09:
            sys.stderr.write(self.string(self.r('ds'), self.r('dx'), ord('$')))
        elif ah in (0x02, 0x06):
            sys.stderr.write(chr(self.r('dx') & 0xFF))
        elif ah == 0x4C or ah == 0x00:
            self.done = al
            self.waiting = True
        elif ah == 0x0B:                        # key waiting ? (kbhit)
            self.w('ax', (ax & 0xFF00) | (0xFF if self.keys else 0))
        elif ah == 0x29:
            self.w('ax', ax & 0xFF00)
        elif ah == 0x58:
            ok()
            self.w('ax', 0)
        else:
            self.unknown(f"int 21h ah={ah:02x} al={al:02x}")
            err(1)

    def max_free(self, seg):
        over = END_MEM
        for s in self.blocks:
            if s > seg:
                over = min(over, s)
        return over - seg

    def largest(self):
        occ = sorted(self.blocks.items())
        best, cur = 0, None
        for i, (s, n) in enumerate(occ):
            begin = s + n + 1
            over = occ[i + 1][0] if i + 1 < len(occ) else END_MEM
            best = max(best, over - begin - 1)
        return max(best, 0)

    def alloc(self, n):
        occ = sorted(self.blocks.items())
        for i, (s, m) in enumerate(occ):
            begin = s + m + 1                     # (a paragraph of MCB)
            over = occ[i + 1][0] - 1 if i + 1 < len(occ) else END_MEM
            if over - begin >= n:
                self.blocks[begin] = n
                return begin
        return None

    # --- running --------------------------------------------------------------------------------------
    def band(self, n=INSTR_TICK):
        a = self.lin(self.r('cs'), self.r('ip'))
        try:
            self.mu.emu_start(a, 0xFFFFFFFF, count=n)
        except UcError as e:
            raise Stop(f"{e} a {self.r('cs'):04x}:{self.r('ip'):04x}")

    def tick(self):
        """A period of 60 Hz, in slices of 2 000 instructions ; the interrupts
        waiting (like the PIC : one per line) are delivered as soon as IF = 1 (clock first)."""
        if self.planned and self.planned[0][0] <= self.ticks and 9 not in self.pending:
            t, code = self.planned.pop(0)
            self.pending[9] = code
        for _ in range(INSTR_TICK // 2000):
            self.deliver()
            self.band(2000)
            if self.done is not None:
                return
        self.ticks += 1
        self.pending[8] = None
        if self.sb_due and self.sb_due[0] <= self.ticks:   # end of a block of speech : IRQ 5
            self.sb_due.pop(0)
            self.pending[0x0D] = None
        self.deliver()
        for f in self.at_tick:
            f(self)

    def deliver(self):
        if not self.pending or not (self.mu.reg_read(UC_X86_REG_EFLAGS) & 0x200):
            return
        n = min(self.pending)
        code = self.pending.pop(n)
        if code is not None:
            self.port60 = code
            self.p64 = 0x1D
        self.hw(n)

    def press(self, name, duration=4, when=None):
        """Key name (KEYS) pressed at tick when (default : now), released duration
        ticks later."""
        code = KEYS[name.lower()]
        t = self.ticks if when is None else when
        self.planned += [(t, code), (t + duration, code | 0x80)]
        self.planned.sort()

    def play(self, script):
        """Script : lines 'TICK key NAME [DURATION]', 'TICK text WORD', 'TICK click X Y',
        'TICK mouse X Y', 'TICK image FILE' (absolute tick ; '+N' : relative to the previous
        line ; a long command shifts the following ones), '#' : comment."""
        t = 0
        for line in script.splitlines():
            line = line.split("#")[0].split()
            if not line:
                continue
            t = self.ticks + int(line[0][1:]) if line[0].startswith("+") else int(line[0])
            while self.ticks < t and self.done is None:
                self.tick()
            if len(line) < 2:
                continue
            if line[1] == "key":
                self.press(line[2], int(line[3]) if len(line) > 3 else 4)
            elif line[1] == "until":              # until FILE KEY PERIOD : the key every PERIOD ticks
                begin = len(self.log)             #  until the game opens FILE (60 times at most)
                for _ in range(60):
                    self.press(line[3])
                    for _ in range(int(line[4])):
                        self.tick()
                    if line[2] == "flight" and self.step or \
                            any(n.lower() == line[2] for _, n in self.log[begin:]):   # "flight" : the first step
                        break
                else:
                    raise Stop(f"{line[2]} never opened")
            elif line[1] == "text":               # letters and digits, 8 ticks each
                for c in line[2]:
                    self.press(c)
                    for _ in range(8):
                        self.tick()
            elif line[1] == "click":
                self.click(int(line[2]), int(line[3]))
            elif line[1] == "mouse":
                self.aim_at(int(line[2]), int(line[3]))
            elif line[1] == "image":
                self.scrn()[0].save(line[2])

    def scrn(self):
        from PIL import Image
        mode = self.mu.mem_read(0x449, 1)[0]
        pix = bytes(self.mu.mem_read(0xA0000, 64000))
        im = Image.frombytes("P", (320, 200), pix)
        im.putpalette(bytes(min(255, v * 4 + v // 16) for v in self.dac))
        return im, mode


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("ticks", type=int, nargs="?", default=600)
    ap.add_argument("-i", "--images", help="folder : one image every 60 ticks")
    ap.add_argument("-t", "--trace", action="store_true")
    ap.add_argument("-s", "--script", help="file of inputs (see Bench.play)")
    ap.add_argument("-p", "--step", help="file .npz : DGROUP at the entry of each flight step")
    a = ap.parse_args()
    import time
    t0 = time.time()
    b = Bench(trace=a.trace)
    states = []
    if a.step:
        b.at_step.append(lambda b: states.append((b.step, b.ticks, b.dgroup())))
    if a.images:
        Path(a.images).mkdir(parents=True, exist_ok=True)
        b.at_tick.append(lambda b: b.ticks % 60 or b.scrn()[0].save(f"{a.images}/t{b.ticks:05d}.png"))
    if a.script:
        b.play(Path(a.script).read_text())
    for t in range(a.ticks):
        if b.done is not None:
            print(f"end of the program ({b.done}) at tick {b.ticks}")
            break
        b.tick()
    print(f"{b.ticks} ticks in {time.time() - t0:.1f} s ; {b.step} flight steps ; "
          f"cs:ip {b.r('cs'):04x}:{b.r('ip'):04x}")
    if a.step:
        import numpy as np
        np.savez_compressed(a.step, step=np.array([e[0] for e in states]),
                            ticks=np.array([e[1] for e in states]),
                            dgroup=np.frombuffer(b"".join(e[2] for e in states), np.uint8)
                            .reshape(len(states), 0x10000))
        print(f"{len(states)} states -> {a.step}")
    if a.trace:
        for j in b.log:
            print(j)


if __name__ == "__main__":
    main()
