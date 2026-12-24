#!/usr/bin/env python3
"""The opening of WC2.EXE (0x469e0, called by the title 0x38e51 the first time : the orchestra before the Earth, the ORIGIN FX
logo, its fireworks) and the title's own animation (0x38e51 up to its menu, 0x38d6f) : the original in the bench, a trace of each
picture it makes (the window B3F8 when 0x5b45 shows it, or the screen at the menu) ; the 68030 (src/opening.i) against it.

  opening.py trace [OUT.pkl]   : the original from its start, no key : its pictures (crc32 of the window's 320 x 128 bytes and the DAC),
                                 the music's position A530 and the random state at each key check (0x7cfa), ~10 s
  opening.py input OUT.BIN     : OPENT's input from the trace (big-endian words : the random state at 0x469e0 (2), A52C, W[B4], the
                                 count of key checks, A530 at each)
  opening.py compare OUT.BIN   : OPENT.PRG's pictures (crc32 : longs, after a count) against the trace's

The window : its descriptor B3F8 (segment, lines' table, x0 y0 x1 y1) ; the lines through the table (as en_row)."""
import os
import pickle
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("BENCH_EMS", "1")
import bench  # noqa: E402
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ  # noqa: E402
from unicorn.x86_const import UC_X86_REG_CS, UC_X86_REG_IP  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TRACE = ROOT / "build/data/opening.pkl"
HDR = 0x1A00
WIN = 0xB3F8
MUSIC, SHOW, KEY, MENU = 0x153F0, 0x5B45, 0x7CFA, 0x12E0B     # (resident : 0x469e0 and 0x38e51 are in overlays)


class Probe:
    def __init__(self):
        self.b = b = bench.Bench()
        self.ds = (b.base + bench.DGROUP) * 16
        self.part = None                # 0 the opening, 1 the title's animation
        self.pics, self.keys, self.start, self.reads = [], [], None, []
        self.keep, self.kept = set(), {}
        b.mu.hook_add(UC_HOOK_MEM_READ, lambda mu, acc, a, n, v, u: self.read(), None, self.ds + 0xA530, self.ds + 0xA531)
        for off, f in ((MUSIC, self.opening), (SHOW, self.show), (KEY, self.key), (MENU, self.menu)):
            a = b.base * 16 + off - HDR
            b.mu.hook_add(UC_HOOK_CODE, lambda mu, x, n, u, f=f: f(), None, a, a)

    def w(self, a):
        return struct.unpack("<H", self.b.mu.mem_read(self.ds + a, 2))[0]

    def window(self):
        seg, table = self.w(WIN), self.w(WIN + 2)
        x0, y0, x1, y1 = (self.w(WIN + 4 + 2 * k) for k in range(4))
        out = bytearray()
        for y in range(y0, y1 + 1):
            out += self.b.mu.mem_read(seg * 16 + self.w(table + 2 * y) + x0, x1 - x0 + 1)
        return bytes(out)

    def opened(self, name):
        return any(k == "ouvrir" and n.lower() == name for k, n in self.b.log)

    def opening(self):
        """0x153f0 : the opening's music (the first piece played once TITLE.VGA is read)."""
        if self.start is None and self.opened("title.vga"):
            self.part = 0
            self.start = (self.w(0xA904), self.w(0xA906), self.w(0xA52C), self.w(0xB4))

    def menu(self):
        if self.part == 1:
            self.part = None
            self.pics.append((2, self.b.ticks, zlib.crc32(bytes(self.b.mu.mem_read(0xA0000, 64000)) + bytes(self.b.dac)), 0))

    def show(self):
        if self.part == 0 and self.opened("wc2logo.vga"):
            self.part = 1
        if self.part is not None:
            if self.part == 0 and len(self.pics) in self.keep:
                self.kept[len(self.pics)] = self.window() + bytes(self.b.dac)
            self.pics.append((self.part, self.b.ticks, zlib.crc32(self.window() + bytes(self.b.dac)), self.w(0xA530)))

    def read(self):
        """A530 read (the music's position) : by the opening's code (its overlay : not the sequencer's interrupt)."""
        if self.part == 0:
            mu = self.b.mu
            cs = mu.reg_read(UC_X86_REG_CS)
            self.reads.append((len(self.pics), self.w(0xA530), cs, mu.reg_read(UC_X86_REG_IP)))

    def key(self):
        if self.part is not None:
            self.keys.append((self.part, len(self.pics), self.w(0xA530), self.w(0xA904), self.w(0xA906)))


def trace(out=TRACE, ticks=2400):
    p = Probe()
    for _ in range(ticks):
        p.b.tick()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pickle.dumps({"start": p.start, "pics": p.pics, "keys": p.keys, "reads": p.reads}))
    n0 = sum(1 for x in p.pics if x[0] == 0)
    print(f"start (A904, A906, A52C, B4) = {tuple(hex(x) for x in p.start)} ; {n0} pictures of the opening (ticks {p.pics[0][1]}-"
          f"{p.pics[n0 - 1][1]}), {len(p.pics) - n0} of the title ; {len(p.keys)} key checks")
    pos = [(i, k[2]) for i, k in enumerate(p.keys) if i == 0 or k[2] != p.keys[i - 1][2]]
    print("A530 changes (key check, value) :", pos)


def write_input(out):
    """OPENT.IN : A904, A906, A52C, B4, the count of changes of A530 as the opening's code read it, then each : the pictures shown
    before (word), the reads of A530 since the last of them (long), the value (word) ; FFFF : the end."""
    t = pickle.loads(TRACE.read_bytes())
    a904, a906, card, b4 = t["start"]
    ch, last, rel, prev = [], None, 0, 0
    for k, v, *_ in t["reads"]:
        rel = rel + 1 if k == last else 0
        last = k
        if v != prev:
            ch.append((k, rel, v))
            prev = v
    data = struct.pack(">5H", a904, a906, card, b4, len(ch)) + b"".join(struct.pack(">HIH", *c) for c in ch) + b"\xff\xff"
    Path(out).write_bytes(data)
    print(f"{out} : {len(ch)} changes of A530 : {ch}")


def compare(path):
    t = pickle.loads(TRACE.read_bytes())
    d = Path(path).read_bytes()
    n = struct.unpack(">I", d[:4])[0]
    got = struct.unpack(f">{n}I", d[4:4 + 4 * n])
    want = [x[2] for x in t["pics"] if x[0] == 0]
    bad = [i for i in range(min(n, len(want))) if got[i] != want[i]]
    print(f"the 68030 : {n} pictures, the original : {len(want)} ; {len(bad)} different" + (f" (first : {bad[:10]})" if bad else ""))
    return 0 if not bad and n == len(want) else 1


def png(data, out):
    """320 x 128 bytes, then the DAC -> a PNG (x2)."""
    from PIL import Image
    im = Image.frombytes("P", (320, 128), data[:320 * 128])
    im.putpalette(bytes(min(255, v * 4 + v // 16) for v in data[320 * 128:320 * 128 + 768]))
    im.convert("RGB").resize((640, 256), Image.NEAREST).save(out)


def pictures(numbers, folder):
    """The original's pictures (their numbers, from 0) -> folder/oNNN.png"""
    p = Probe()
    p.keep = set(numbers)
    while len(p.kept) < len(p.keep) and p.b.ticks < 2400:
        p.b.tick()
    for n, d in p.kept.items():
        png(d, Path(folder) / f"o{n:03d}.png")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "trace"
    if cmd == "trace":
        trace(Path(sys.argv[2]) if len(sys.argv) > 2 else TRACE)
    elif cmd == "input":
        write_input(sys.argv[2])
    elif cmd == "pictures":                             # pictures FOLDER N... : the original's
        pictures([int(x) for x in sys.argv[3:]], sys.argv[2])
    elif cmd == "png":                                  # png OPENT.WIN OUT.png : the 68030's (OPEN_SAVE)
        png(Path(sys.argv[2]).read_bytes(), sys.argv[3])
    elif cmd == "compare":
        sys.exit(compare(sys.argv[2]))
