#!/usr/bin/env python3
# Checks the text area's scrolling (0xd996) and the paragraph (0xd596, justified 0xd72f) : the original
# called directly in the bench (bench.py, led to the title menu : the current text context, its font) against
# the model (wctext.py), then the 68030 (aff68.Aff68 : tx_scroll, txt_paragraph) against the model, on random
# clippings, texts, alignments (3, 4 : justified) and colours ; the screen and the variables of the DGROUP
# compared. The generated texts never put a space after a new line : a line made of a space then a word wider
# than the area would loop for ever, in the original as in the port (0xd6a2 : no progress, no new line).
# Usage : check_text.py [scroll|para|scroll68|para68|all] [N [SEED]]
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pc  # noqa: E402
import wctext  # noqa: E402

WORDS = [b"the", b"Kilrathi", b"a", b"Tiger's", b"Claw", b"wingman", b"to", b"base", b"Hornet", b"x", b"VEGA"]
WVARS = [0x80DA, 0x80DC, 0x80E2, 0x80E4, 0x80E6, 0x80E8, 0x80EA, 0x80EC, 0x80EE, 0x80F3, 0x80F5]
BVARS = [0x80F0, 0x80F1, 0x80F2]


def text(rnd):
    t = b""
    for _ in range(rnd.randint(1, 25)):
        t += b" " * rnd.choice((1, 1, 1, 2, 0)) + rnd.choice(WORDS)
        if rnd.random() < 0.08:
            t += b"\n"
    if rnd.random() < 0.3:
        t = b" " * rnd.randint(1, 3) + t
    while b"\n " in t:
        t = t.replace(b"\n ", b"\n")
    return t + b"\0"


def first_gaps(a, b):
    d = [i for i in range(len(a)) if a[i] != b[i]]
    return len(d), [(i % 320, i // 320) for i in d[:3]]


class Orig:
    """The bench at the title menu ; call(off, words, before) : test_flight.Calls.call."""
    def __init__(self):
        import bench
        import test_flight
        self.b = b = bench.Bench()
        b.play("400 key esc\n+150 key esc\n+150 key esc\n+100 key esc\n")
        self.c = test_flight.Calls.__new__(test_flight.Calls)
        self.c.b, self.c.ds = b, b.base + bench.DGROUP
        self.ds = self.c.ds
        dg = bytes(b.dgroup())
        self.ctx = struct.unpack_from("<H", dg, 0x80CC)[0]
        self.desc = struct.unpack_from("<H", dg, self.ctx)[0]
        self.seg = struct.unpack_from("<H", dg, self.desc)[0]

    def write(self, off, data):
        self.b.mu.mem_write(self.ds * 16 + off, data)

    def font(self):
        dg = bytes(self.b.dgroup())
        off, seg = struct.unpack_from("<HH", dg, self.ctx + 6)
        return bytes(self.b.mu.mem_read(seg * 16 + off, 0x4000))


def scroll(o, n, rnd):
    """0xd996 against wctext.scroll."""
    bad = 0
    for _ in range(n):
        x0, y0 = rnd.randint(0, 200), rnd.randint(0, 120)
        x1, y1 = rnd.randint(x0, 319), rnd.randint(y0, 199)
        col = rnd.randint(0, 255)
        o.b.mu.mem_write(o.seg * 16, bytes(rnd.randrange(256) for _ in range(64000)))

        def before():
            o.write(o.desc + 4, struct.pack("<4h", x0, y0, x1, y1))
            o.write(o.ctx + 0xB, bytes([col]))
        before()
        ram = bytearray(o.b.mu.mem_read(0, 0x100000))
        m = pc.MemPC(ram, o.ds)
        wctext.scroll(m)
        _, after = o.c.call(0xd996, [], before)
        orig = bytes(o.b.mu.mem_read(o.seg * 16, 64000))
        dv = [hex(a) for a in (0x80DA, 0x80DC) if after[a:a + 2] != bytes(m.d[a:a + 2])]
        if orig != bytes(ram[o.seg * 16:o.seg * 16 + 64000]) or dv:
            bad += 1
            if bad <= 5:
                print("  gap", (x0, y0, x1, y1), first_gaps(orig, ram[o.seg * 16:]), dv)
    print(f"scroll (original / model) : {n} cases, {bad} different")
    return bad


def para(o, n, rnd):
    """0xd596 against wctext.paragraph."""
    bad, TSEG = 0, 0x9F00
    for _ in range(n):
        x0, y0 = rnd.randint(0, 100), rnd.randint(0, 100)
        x1, y1 = rnd.randint(x0 + 60, 319), rnd.randint(y0 + 20, 199)
        al = rnd.choice((3, 3, 3, 4, 0, 1, 2))
        t = text(rnd)
        x, y = rnd.randint(x0, x0 + 20), rnd.randint(y0, y0 + 10)

        def before():
            o.write(o.desc + 4, struct.pack("<4h", x0, y0, x1, y1))
            o.write(o.ctx + 2, struct.pack("<hh", x, y))
            o.write(o.ctx + 0x10, bytes([al]))
        o.b.mu.mem_write(o.seg * 16, bytes(rnd.randrange(256) for _ in range(64000)))
        o.b.mu.mem_write(TSEG * 16, t)
        before()
        ram = bytearray(o.b.mu.mem_read(0, 0x100000))
        m = pc.MemPC(ram, o.ds)
        wctext.paragraph(m, TSEG << 16)
        _, after = o.c.call(0xd596, [0, TSEG], before)
        orig = bytes(o.b.mu.mem_read(o.seg * 16, 64000))
        dv = [hex(a) for a in list(range(0x80CC, 0x80F8)) + list(range(o.ctx, o.ctx + 0x12)) if after[a] != m.d[a]]
        if orig != bytes(ram[o.seg * 16:o.seg * 16 + 64000]) or dv:
            bad += 1
            if bad <= 5:
                print("  gap al", al, (x0, y0, x1, y1), (x, y), t, first_gaps(orig, ram[o.seg * 16:]), dv[:6])
    print(f"paragraph (original / model) : {n} cases, {bad} different")
    return bad


class M68:
    """The 68030 (aff68) with a context, its descriptor (the screen, 320 x 200) and the model's PC memory alike."""
    CTX, DESC, TABLE, DS = 0x8A38, 0x8A1E, 0x9000, 0x1231

    def __init__(self):
        import aff68
        self.a = aff68
        self.u = aff68.Aff68(bytes(0x10000))
        self.u.function("txg_clear")             # (init_display : the reserve of the compiled glyphs)

    def setup(self, noise, clip, xy, font, fseg, c1, c2, al):
        """-> model memory ; the 68030's DGROUP, screen, heap written alike (the far pointer of the font :
        segment first on the 68030)."""
        a, u = self.a, self.u
        ram = bytearray(0x100000)
        m = pc.MemPC(ram, self.DS)
        ram[0xA0000:0xA0000 + 64000] = noise
        ram[fseg * 16:fseg * 16 + len(font)] = font
        for y in range(200):
            m.sw(self.TABLE + 2 * y, 320 * y)
        for i, v in enumerate((0xA000, self.TABLE) + clip):
            m.sw(self.DESC + 2 * i, v)
        m.sw(0x80CC, self.CTX)
        for i, v in enumerate((self.DESC,) + xy + (0, fseg)):
            m.sw(self.CTX + 2 * i, v)
        d = self.DS * 16
        ram[d + self.CTX + 0xA], ram[d + self.CTX + 0xB], ram[d + self.CTX + 0x10] = c1, c2, al
        mu = u.mu
        mu.mem_write(a.DGROUP, bytes(0x10000))
        mu.mem_write(a.SCREEN, noise)
        mu.mem_write(a.HEAP + (fseg - 0x8000) * 16, font)
        mu.mem_write(a.DGROUP + self.TABLE, struct.pack(">200H", *[320 * y for y in range(200)]))
        mu.mem_write(a.DGROUP + self.DESC, struct.pack(">6H", 0xA000, self.TABLE, *clip))
        mu.mem_write(a.DGROUP + 0x80CC, struct.pack(">H", self.CTX))
        mu.mem_write(a.DGROUP + self.CTX, struct.pack(">5H", self.DESC, *xy, fseg, 0) + bytes([c1, c2]))
        mu.mem_write(a.DGROUP + self.CTX + 0x10, bytes([al]))
        return m, ram

    def compare(self, m, ram):
        mu, a = self.u.mu, self.a
        o68 = bytes(mu.mem_read(a.SCREEN, 64000))
        d68 = bytes(mu.mem_read(a.DGROUP, 0x10000))
        dv = [hex(v) for v in WVARS + [self.CTX + 2, self.CTX + 4]
              if struct.unpack_from(">H", d68, v)[0] != (m.w(v) & 0xFFFF)]
        dv += [hex(v) for v in BVARS if d68[v] != (m.b(v) & 0xFF)]
        mod = bytes(ram[0xA0000:0xA0000 + 64000])
        return (o68 == mod and not dv), first_gaps(o68, mod), dv


def scroll68(t, n, rnd):
    """tx_scroll against wctext.scroll (font heights 2 to 16)."""
    bad = 0
    for _ in range(n):
        x0, y0 = rnd.randint(0, 200), rnd.randint(0, 120)
        clip = (x0, y0, rnd.randint(x0, 319), rnd.randint(y0, 199))
        h, col = rnd.randint(2, 16), rnd.randint(0, 255)
        font = bytes([h, 0]) + bytes(0x302)
        m, ram = t.setup(bytes(rnd.randrange(256) for _ in range(64000)), clip, (0, 0), font, 0x8100, 0, col, 0)
        wctext.scroll(m)
        t.u.function("tx_scroll", a1=t.a.DGROUP + t.CTX, a2=t.a.HEAP + 0x100 * 16)
        ok, g, dv = t.compare(m, ram)
        if not ok:
            bad += 1
            if bad <= 5:
                print("  gap", clip, "h", h, g, dv)
    print(f"scroll (68030 / model) : {n} cases, {bad} different")
    return bad


def para68(t, n, rnd, font):
    """txt_paragraph against wctext.paragraph (the bench's font)."""
    bad, FSEG, TSEG = 0, 0x8100, 0x8800
    for _ in range(n):
        x0, y0 = rnd.randint(0, 100), rnd.randint(0, 100)
        clip = (x0, y0, rnd.randint(x0 + 60, 319), rnd.randint(y0 + 20, 199))
        al = rnd.choice((3, 3, 3, 4, 0, 1, 2))
        c1, c2 = rnd.choice((0, 15, 7)), rnd.choice((15, 0, 3))
        tx = text(rnd)
        xy = (rnd.randint(x0, x0 + 20), rnd.randint(y0, y0 + 10))
        m, ram = t.setup(bytes(rnd.randrange(256) for _ in range(64000)), clip, xy, font, FSEG, c1, c2, al)
        ram[TSEG * 16:TSEG * 16 + len(tx)] = tx
        t.u.mu.mem_write(t.a.HEAP + (TSEG - 0x8000) * 16, tx)
        wctext.paragraph(m, TSEG << 16)
        t.u.function("txt_paragraph", d0=TSEG << 16)
        ok, g, dv = t.compare(m, ram)
        if not ok:
            bad += 1
            if bad <= 5:
                print("  gap al", al, clip, xy, tx, g, dv)
    print(f"paragraph (68030 / model) : {n} cases, {bad} different")
    return bad


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    rnd = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    bad, font = 0, None
    if what in ("scroll", "para", "para68", "all"):
        o = Orig()
        font = o.font()
        if what in ("scroll", "all"):
            bad += scroll(o, n, rnd)
        if what in ("para", "all"):
            bad += para(o, n, rnd)
    if what in ("scroll68", "para68", "all"):
        t = M68()
        if what in ("scroll68", "all"):
            bad += scroll68(t, n, rnd)
        if what in ("para68", "all"):
            bad += para68(t, n, rnd, font)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
