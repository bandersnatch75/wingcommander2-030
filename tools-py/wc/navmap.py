#!/usr/bin/env python3
"""The navigation map of the flight (overlay 0x32e10, its main 0x34599 : the second N with COMP NAVIGATION on screen 1) : the original in
the bench (mission 1, expanded memory), the PC's memory at 0x34599's entry (MAPT.IN, as SCENE.IN : DS, sp, the DAC, 0-A0000) and each
picture it shows (the VGA's 64000 bytes and the DAC, at each poll 0x1209e) ; the 68030 (src/navmap.i, MAPT.PRG) against them.

  navmap.py trace [KEYS]   : the original : KEYS in the map (default "n n n esc"), -> build/navmap/trace.pkl, MAPT.IN, pictures
  navmap.py png [N...]     : the original's pictures -> shots/navmap_N.png"""
import os
import pickle
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("BENCH_EMS", "1")
import bench  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/navmap"
HDR = 0x1A00
MAIN, POLL = 0x34599, 0x1209E
OVERLAY = 0x32E10                   # (the overlay's code : 6849 bytes)
STEPS = {"start": 0x34599, "panel0": 0x3464A,       # (0x34599's places : before and after its drawings)
         "panel1_in": 0x3470A, "panel1": 0x34710, "loop_in": 0x34711, "loop": 0x34798}


def trace(keys):
    b = bench.Bench()
    ds = (b.base + bench.DGROUP) * 16
    script = (ROOT / "tools-py/wc/scripts/mission1_ems.txt").read_text() + "\n+60 key n\n+30\n"   # (the map opens at the second N)
    b.play(script)
    exe = (ROOT / "orig/gog/WC2.EXE").read_bytes()
    sign = exe[MAIN:MAIN + 24]
    got, pics, steps = [], [], []
    at = [None]

    def hide(*_):
        """0x12a70 : its caller in the overlay -> 0x34599's place (the overlay is copied in when called)."""
        try:
            hide1()
        except Exception as e:
            print("hide :", repr(e))

    def hide1():
        if at[0] is None:
            sp = b.r("ss") * 16 + b.r("sp")
            ip, cs = struct.unpack("<HH", b.mu.mem_read(sp, 4))
            base = cs * 16 + MAIN - OVERLAY               # (the overlay at cs:0)
            if bytes(b.mu.mem_read(base + MAIN - MAIN, 24)) == sign:
                at[0] = base
                b.mu.hook_add(UC_HOOK_CODE, entry, None, base, base)
                for name, a in STEPS.items():
                    t = base + a - MAIN
                    b.mu.hook_add(UC_HOOK_CODE, step, name, t, t)
                b.mu.ctl_flush_tb()
                print("0x34599 at", hex(base), "(found by 0x12a70)")

    def entry(*_):
        if not got:
            got.append(struct.pack(">HH", b.r("ds"), b.r("sp")) + bytes(b.dac) + bytes(b.mu.mem_read(0, 0xA0000)))

    def step(mu, addr, size, name):
        """the map's steps : DS and the screen before / after them (the first ones)."""
        if got and sum(1 for s in steps if s[0] == name) < 40:
            steps.append((name, len(pics), bytes(b.mu.mem_read(ds, 0x10000)), bytes(b.mu.mem_read(0xA0000, 64000))))

    def poll(*_):
        if got:
            px = bytes(b.mu.mem_read(0xA0000, 64000))
            c = zlib.crc32(px + bytes(b.dac))
            if not pics or pics[-1][1] != c:
                pics.append((b.ticks, c, px, bytes(b.dac)))
    h = b.base * 16 + 0x12A70 - HDR
    b.mu.hook_add(UC_HOOK_CODE, hide, None, h, h)
    a = b.base * 16 + POLL - HDR
    b.mu.hook_add(UC_HOOK_CODE, poll, None, a, a)
    b.mu.ctl_flush_tb()
    b.press("n")
    for _ in range(200):
        b.tick()
    if not at[0]:
        b.scrn()[0].save(ROOT / "shots/navmap_fail.png")
    assert at[0], "0x34599 not called"
    if not got:                                       # (the first time : the map again, its entry seen)
        b.press("esc")
        for _ in range(200):
            b.tick()
        b.press("n")
        for _ in range(200):
            b.tick()
        pics.clear()
    assert got, "0x34599 not entered"
    for k in keys:
        b.press(k)
        for _ in range(120):
            b.tick()
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "build/navmap/MAPT.IN").write_bytes(got[0])
    with open(OUT / "trace.pkl", "wb") as fo:
        pickle.dump({"pics": pics, "keys": keys, "steps": steps}, fo)
    print("steps :", [(n, k) for n, k, _, _ in steps][:30])
    print(f"0x34599 at {at[0]:05x} ; {len(pics)} pictures :", [(t, f"{c:08x}") for t, c, _, _ in pics])


def png(which):
    from PIL import Image
    d = pickle.loads((OUT / "trace.pkl").read_bytes())
    for k, (t, c, px, dac) in enumerate(d["pics"]):
        if which and k not in which:
            continue
        im = Image.frombytes("P", (320, 200), px)
        im.putpalette(bytes(min(255, v * 4 + v // 16) for v in dac))
        im.save(ROOT / f"shots/navmap_{k}.png")


# --- the model (WC2.EXE's overlay 0x32e10, on the PC's memory : pc.MemPC ; texts : wctext.py ; TM.DRV : pilots.py) -------------
import pc  # noqa: E402
import pilots  # noqa: E402
import wctext  # noqa: E402
import radio  # noqa: E402

SCREEN, WINDOW = 0xB3C6, 0xB3F8      # the screen's descriptor (A000), the map's window (260 x 156)
PANEL, NAMES = 0xC6C6, 0xC6B4        # text contexts : the panel (font 1), the names (font 2)
NAV = 0x44EB                          # the points : +0 x, +2 y (the map's), +5 type, +7 sector / ship, +9 flags, +A name, +C note,
REC = 0x1A                            #  +E position (3 longs)
N_POINTS, CHOICE, POINT = 0x44E1, 0x44E2, 0x4426
SECTORS, SECTOR = 0x71DC, 0x65        # 10 sectors : +1E in use, +1F position, +2D sector number, +51 its ships (10 words)
SHIPS, SHIP = 0x75CE, 0x3C            # ship records : +15 kind, +1E position, +31 radius, +37 (7605) gone
POS = 0x56FE                          # the flying ships' positions (12 bytes) ; the player's : 0
MAPPED, SCALE, CX, CY = 0x7F4E, 0x7F50, 0xC5F4, 0xC5F6
XMIN, XMAX, YMIN, YMAX = 0xC60E, 0xC60A, 0xC610, 0xC60C
N_NAMES, N_BOXES, NAME_AT, BOX_AT = 0x7FCE, 0x7FD0, 0xC554, 0xC612
SHAPES = 0x7F52                       # by type : shape, size, colour of the dot, of the shape, of the name (pointers)
FAKE_WINDOW = 0xB000                  # (the model : the window's pixels, with the screen's line table)
BLOCK1, BLOCK2 = 0xC0000000, 0xD0000000   # (the model : COCKPIT.VGA blocks 1 and 2 put there)
TABLE = 0xDB9A                        # (the screen's line table : y * 320)


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def tdiv(a, b):
    """idiv : truncated towards 0."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


class Map(pc.MemPC):
    """The PC's memory (MAPT.IN's, a step's DS and screen) ; COCKPIT.VGA's blocks 1 and 2 at C000:0 and D000:0."""
    def __init__(self, ram, ds):
        r = bytearray(0x100000)
        r[:len(ram)] = ram
        for p, n in ((BLOCK1, 1), (BLOCK2, 2)):
            b = radio.block("COCKPIT.VGA", n)
            a = (p >> 16) * 16
            r[a:a + len(b)] = b
        super().__init__(r, ds)

    def uw(self, a):
        return self.w(a) & 0xFFFF

    def ub(self, a):
        return self.b(a) & 0xFF

    def string(self, a):
        return wctext.string_near(self, a & 0xFFFF)


def nav(si, k):
    return NAV + REC * si + k


def ntype(m, si):
    return m.w(nav(si, 5))


def nsector(m, si):
    return m.b(nav(si, 7))


def set_clip(m, d, x0, y0, x1, y1):
    """0xb4fc."""
    for k, v in enumerate((x0, y0, x1, y1)):
        m.sw(d + 4 + 2 * k, v)


def fill(m, d, c):
    pilots.tm_fill(m, d, c)


def point(m, d, x, y, c):
    pilots.tm_point(m, d, s16(x), s16(y), c)


def line(m, d, xa, ya, xb, yb, c):
    pilots.tm_line(m, d, s16(xa), s16(ya), s16(xb), s16(yb), c)


def frame(m, d, xa, ya, xb, yb, c):
    pilots.tm_frame(m, d, s16(xa), s16(ya), s16(xb), s16(yb), c)


def ellipse(m, d, x, y, rx, ry, c):
    pilots.tm_ellipse(m, d, s16(x), s16(y), s16(rx), s16(ry), c)


def copy(m, src, dst):
    """DEE6 : from the source's corner to the destination's, the smaller width and height."""
    a, b = pc.Surface(m, src), pc.Surface(m, dst)
    sx0, sy0, sx1, sy1 = a.clip
    dx0, dy0, dx1, dy1 = b.clip
    w = min((sx1 - sx0 + 1) & 0xFFFF, (dx1 - dx0 + 1) & 0xFFFF)
    h = min((sy1 - sy0 + 1) & 0xFFFF, (dy1 - dy0 + 1) & 0xFFFF)
    for k in range(h):
        o, t = a.addr(sx0, sy0 + k), b.addr(dx0, dy0 + k)
        m.ram[t:t + w] = m.ram[o:o + w]


# the game's helpers (resident)
def ab1f(m, si):
    return ntype(m, si) in (1, 2, 3, 4)


def a1f9(m, si):
    return m.ub(nav(si, 9)) & 1 == 1


def a1d6(m, si):
    return m.ub(nav(si, 9)) & 4 == 4


def a21c(m, si):
    return m.ub(nav(si, 9)) & 2 == 2 or ntype(m, si) == -1


def a2e1(m, si):
    """The point's name : NONE beyond the list, UNKNOWN if its note starts with '?' and it is not known (flag 4)."""
    if m.b(N_POINTS) <= si:
        return 0x9F7
    if m.ub(m.uw(nav(si, 0xC))) == 0x3F and not a1d6(m, si):
        return 0x9FC
    return m.uw(nav(si, 0xA))


def p3276c(m, n):
    return n == m.w(0xC1B4) or any(m.w(0xC1B6 + 2 * k) == n for k in range(8))


def p408aa(m, n):
    """The flying ship whose record is n (-> CC90), -1."""
    m.sw(0xCC90, -1)
    if n == -1:
        return -1
    for si in range(10):
        t = m.w(0x64AA + 2 * si)
        if (t >= 0xC and m.w(0x6752 + 2 * si) != 9) or t == 1:
            if m.w(0x6E1E + 2 * si) == n:
                m.sw(0xCC90, si)
                return si
    return m.w(0xCC90)


def p41401(m, n):
    """The sector holding the ship record n (one in use first), -1."""
    first = -1
    for di in range(10):
        for si in range(10):
            if m.w(SECTORS + SECTOR * di + 0x51 + 2 * si) == n:
                if m.b(SECTORS + SECTOR * di + 0x1E) == 1:
                    return di
                if first == -1:
                    first = di
    if first == -1:
        return -1
    di = first
    while m.b(SECTORS + SECTOR * di + 0x1E) > 1:
        di -= 1
    return di


def p41473(m, n, dst):
    """The position of ship record n -> dst : flying, or its sector's + its own ; 0 (none) ; unchanged if it is gone (41372)."""
    i = p408aa(m, n)
    if i != -1:
        m.d[dst:dst + 12] = m.d[POS + 12 * i:POS + 12 * i + 12]
        return 1
    if n == -1 or m.b(0x7605 + SHIP * n) == 3:
        return 0
    k = p41401(m, n)
    if k != -1:
        a, b = SECTORS + SECTOR * k + 0x1F, SHIPS + SHIP * n + 0x1E
        for c in range(3):
            m.sl(dst + 4 * c, m.l(a + 4 * c) + m.l(b + 4 * c))
        return 1
    m.d[dst:dst + 12] = bytes(12)
    return 0


def a683(m, si):
    if ab1f(m, si):
        p41473(m, nsector(m, si), nav(si, 0xE))


def a37f(m, si):
    """1 : a point not offered."""
    t, di = ntype(m, si), 0
    if t in (0, 5):
        if m.b(SECTORS + 0x1E + SECTOR * nsector(m, si)) == 0:
            return 1
    if ab1f(m, si) and not p3276c(m, nsector(m, si)):
        di = 1
        for k in range(10):
            if m.b(SECTORS + 0x1E + SECTOR * k):
                if any(m.w(0x722D + SECTOR * k + 2 * j) == nsector(m, si) for j in range(10)):
                    di = 0
                    break
    di = di or m.ub(m.uw(nav(si, 0xA))) == 0x2E
    di = di or m.ub(m.uw(nav(si, 0xC))) == 0x2E
    di = di or (ab1f(m, si) and m.b(0x7605 + SHIP * nsector(m, si)) != 0)
    if not di and ab1f(m, si) and ntype(m, m.b(N_POINTS)) == 0:
        v = p408aa(m, nsector(m, si))
        if m.w(0x75E9 + SHIP * nsector(m, si)) == 7 and v != -1:
            di = 1
    return 1 if di else 0


def p33987(m, si):
    """1 : the point is in the sector shown (C6B2)."""
    if ntype(m, si) in (0, 5):
        return m.b(SECTORS + 0x2D + SECTOR * nsector(m, si)) == m.w(0xC6B2)
    k = p41401(m, nsector(m, si))
    return k == -1 or m.b(SECTORS + 0x2D + SECTOR * k) == m.w(0xC6B2)


# --- the map's coordinates
def p32ec7(m, x, z):
    """A position (longs x, z) -> the map's (x / 100 >> 8 ; mapped by 32e94 once the scale is known)."""
    mx, my = s16(tdiv(x, 100) >> 8), s16(tdiv(z, 100) >> 8)
    if m.w(MAPPED):
        return p32e94(m, mx, my)
    return mx, my


def p32e94(m, x, y):
    k = m.w(SCALE)
    return s16(tdiv(s16(x - m.w(CX)), k) + 0x4B), s16(0x43 - tdiv(s16(y - m.w(CY)), k))


def extend(m, x, y):
    """0x32f1a."""
    m.sw(XMIN, min(x, m.w(XMIN)))
    m.sw(XMAX, max(x, m.w(XMAX)))
    m.sw(YMIN, min(y, m.w(YMIN)))
    m.sw(YMAX, max(y, m.w(YMAX)))


def p32f94(m):
    """The points' and the player's extent -> the centre, the scale (100 if 0)."""
    m.sw(MAPPED, 0)
    m.sw(XMIN, m.w(NAV))
    m.sw(XMAX, m.w(NAV))
    m.sw(YMIN, m.w(NAV + 2))
    m.sw(YMAX, m.w(NAV + 2))
    for si in range(m.b(N_POINTS)):
        if ab1f(m, si):
            i = p408aa(m, nsector(m, si))
            if i != -1:
                m.d[nav(si, 0xE):nav(si, 0xE) + 12] = m.d[POS + 12 * i:POS + 12 * i + 12]
        x, y = p32ec7(m, m.l(nav(si, 0xE)), m.l(nav(si, 0x16)))
        m.sw(nav(si, 0), x)
        m.sw(nav(si, 2), y)
        extend(m, m.w(nav(si, 0)), m.w(nav(si, 2)))
    extend(m, *p32ec7(m, m.l(POS), m.l(POS + 8)))
    di = s16(m.w(XMAX) - m.w(XMIN))
    v2 = s16(m.w(YMAX) - m.w(YMIN))
    m.sw(CX, m.w(XMIN) + tdiv(di, 2))
    m.sw(CY, m.w(YMIN) + tdiv(v2, 2))
    k = max(tdiv(s16(di + tdiv(di, 2)), 0x96), tdiv(s16(v2 + tdiv(v2, 2)), 0x87))
    m.sw(SCALE, k if k else 100)
    m.sw(MAPPED, 1)


# --- the labels : placed where they do not cross the boxes taken (the points' shapes, the labels before)
def inside(x, y, w, h):
    """0x332ec."""
    return x > 0 and y > 0 and s16(x + w) < 0x96 and s16(y + h) < 0x87


def free(m, x, y, w, h):
    """0x3331e."""
    si = inside(x, y, w, h)
    k = 0
    while si and k < m.w(N_BOXES):
        b = BOX_AT + 8 * k
        xx = x
        while s16(x + w) > xx and si:
            yy = y
            while s16(y + h) > yy and si:
                si = not (m.w(b) <= xx <= m.w(b + 4) and m.w(b + 2) <= yy <= m.w(b + 6))
                yy += 1
            xx += 1
        k += 1
    return si


def take(m, x, y, w, h):
    """0x333ac."""
    b = BOX_AT + 8 * m.w(N_BOXES)
    m.sw(b, x)
    m.sw(b + 2, y)
    m.sw(b + 4, x + w)
    m.sw(b + 6, y + h)
    m.sw(N_BOXES, m.w(N_BOXES) + 1)


def try_at(m, x, y, w, force):
    """0x33400."""
    x, y = s16(x), s16(y)
    if free(m, x, y, w, 6) or (force and inside(x, y, w, 6)):
        n = NAME_AT + 8 * m.w(N_NAMES)
        m.sw(n, x)
        m.sw(n + 2, y)
        return 1
    return 0


def label(m, x, y, colour, text):
    """0x3345e : the name near (x, y) : right, below centred, left, below, above centred, further and further (12 tries)."""
    di = len(m.string(text)) * 4 + 2
    n = NAME_AT + 8 * m.w(N_NAMES)
    m.sw(n + 4, colour)
    m.sw(n + 6, text)
    si = 0
    while True:
        f = 1 if si == 0xC else 0
        if (try_at(m, x + si + 4, y, di, 0) or try_at(m, x - tdiv(di, 2), y + si + 5, di, f)
                or try_at(m, x - di - 3 - si, y, di, f) or try_at(m, x, y + si + 5, di, f)
                or try_at(m, x - tdiv(di, 2), y - 9 - si, di, f) or si == 0xC):
            break
        si += 1
    take(m, m.w(n), m.w(n + 2), di, 6)
    m.sw(N_NAMES, m.w(N_NAMES) + 1)


def same_kind(m, a, b):
    """0x3358f."""
    return (ntype(m, a) in (0, 5)) == (ntype(m, b) in (0, 5))


def p335ed(m, x, y, colour, text, count, sector):
    """A point's label, unless one before it in the same sector, of the same kind, has one."""
    if sector != -1:
        for si in range(count):
            if not a37f(m, si) and nsector(m, si) == sector and same_kind(m, count, si):
                return
    label(m, x, y, colour, text)


def names(m):
    """0x336ac."""
    for k in range(m.w(N_NAMES)):
        n = NAME_AT + 8 * k
        wctext.F_10990(m, b"%X%Y%F%s", m.w(n), m.w(n + 2), m.w(n + 4), m.w(n + 6))


# --- shapes (on the names' context's window)
def square(m, x, y, s, colour, box):
    """0x337a1 : 2 x 2 points (size 0), else a frame."""
    d = m.uw(NAMES)
    if s == 0:
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            point(m, d, x + dx, y + dy, colour)
    else:
        frame(m, d, x - s, y - s, x + s, y + s, colour)
    if box and s < 5:
        take(m, x - s, y - s, 2 * s + 1, 2 * s + 1)


def oval(m, x, y, r, colour, box):
    """0x336ee (outline)."""
    ellipse(m, m.uw(NAMES), x, y, r, tdiv(r * 7, 8), colour)
    if box and r < 5:
        take(m, x - r, y - r, 2 * r + 1, 2 * r + 1)


def triangle(m, x, y, s, colour, box):
    """0x338bb."""
    d = m.uw(NAMES)
    line(m, d, x, y - s, x + s, y + s, colour)
    line(m, d, x + s, y + s, x - s, y + s, colour)
    line(m, d, x - s, y + s, x, y - s, colour)
    if box and s < 5:
        take(m, x - s, y - s, 2 * s + 1, 2 * s + 1)


def cross(m, x, y, s, colour, box):
    """0x33907."""
    d = m.uw(NAMES)
    line(m, d, x - s, y - s, x + s, y + s, colour)
    line(m, d, x - s, y + s, x + s, y - s, colour)
    if box and s < 5:
        take(m, x - s, y - s, 2 * s + 1, 2 * s + 1)


SHAPE = {1: square, 2: oval, 3: triangle, 4: cross}


def player(m, colour, box):
    """0x33a8e : the player's 2 x 2 points, on the names' context's window, from its corner."""
    x, y = p32ec7(m, m.l(POS), m.l(POS + 8))
    d = m.uw(NAMES)
    x, y = s16(x + m.w(d + 4)), s16(y + m.w(d + 6))
    point(m, d, x, y, colour)
    square(m, x, y, 0, colour, box)


def area(m, sector_pos, ship_pos, radius, colour, name_colour, name):
    """0x33a24 : an area of asteroids or mines : its ellipse, its name."""
    x = m.l(sector_pos) + m.l(ship_pos)
    z = m.l(sector_pos + 8) + m.l(ship_pos + 8)
    r = s16(tdiv(radius, m.w(SCALE) * 100))
    x, y = p32ec7(m, x, z)
    oval(m, x, y, r, colour, 1)
    label(m, x, y, name_colour, name)


def stars(m):
    """0x33af1 : the list C0D0 (records of 25h bytes, ended by +24 = 0) : a point, a square, a name."""
    si = 0xC0D0
    while m.b(si + 0x24):
        x, y = p32ec7(m, m.l(si + 1), m.l(si + 9))
        x, y = p32e94(m, x, y)
        point(m, WINDOW, x, y, m.ub(0x8A8D))
        square(m, x, y, 2, m.ub(0x8A88), 1)
        p335ed(m, x, y, m.ub(0x8A8E), si + 0x10, 0, -1)
        si += 0x25


def font_context(m, c, font, c1, c2):
    """0x7bd2 (the font loaded : B3D6 + 4 n)."""
    m.sw(c + 6, m.w(0xB3D6 + 4 * font))
    m.sw(c + 8, m.w(0xB3D8 + 4 * font))
    m.sb(c + 0xA, c1)
    m.sb(c + 0xB, c2)
    wctext.F_d820(m, c)


def map_draw(m, si):
    """0x33b89 : the map (the window's left part)."""
    set_clip(m, WINDOW, 1, 1, 0x99, 0x8A)
    pilots.tm_image(m, WINDOW, 1, 1, (m.uw(0x7FCC) << 16) | m.uw(0x7FCA), 0)
    set_clip(m, WINDOW, 2, 2, 0x98, 0x89)
    m.sw(NAMES, WINDOW)
    m.sw(NAMES + 0xC, 0xBDB9)
    font_context(m, NAMES, 2, m.ub(0x8A88), 0xFF)
    m.sb(NAMES + 0x10, 0)
    wctext.F_d820(m, NAMES)
    m.sw(N_NAMES, 0)
    m.sw(N_BOXES, 0)
    p32f94(m)
    stars(m)
    for k in range(10):
        v2 = SECTORS + SECTOR * k
        if m.b(v2 + 0x1E) == 0 or m.b(v2 + 0x2D) != m.w(0xC6B2):
            continue
        for j in range(10):
            n = m.w(v2 + 0x51 + 2 * j)
            if n == -1:
                continue
            rec = SHIPS + SHIP * n
            kind = m.w(rec + 0x15)
            if kind == 5:
                area(m, v2 + 0x1F, rec + 0x1E, m.w(rec + 0x31), m.ub(0x8A90), m.ub(0x8A90), 0x8023)
            elif kind == 6:
                area(m, v2 + 0x1F, rec + 0x1E, m.w(rec + 0x31), m.ub(0x8A86), m.ub(0x8A86), 0x802D)
    for p in range(m.b(N_POINTS)):
        if ab1f(m, p) and (m.b(0x7605 + SHIP * nsector(m, p)) != 0 or a21c(m, p)):
            continue
        x, y = p32e94(m, m.w(nav(p, 0)), m.w(nav(p, 2)))
        if a37f(m, p) or not p33987(m, p):
            continue
        di = SHAPES + 10 * ntype(m, p)
        if not a1f9(m, p):
            point(m, WINDOW, x, y, m.ub(m.uw(di + 4)))
        f = SHAPE.get(m.w(di))
        if f:
            f(m, x, y, m.w(di + 2), m.ub(m.uw(di + 6)), 1)
        c = m.ub(0x8A85) if m.b(POINT) == p else m.ub(m.uw(di + 8))
        m.sw(0xC5FA + 2 * p, m.w(N_NAMES))
        p335ed(m, x, y, c, a2e1(m, p), p, nsector(m, p))
    if si and m.w(0xC6B2) == m.w(0xC5F8):
        player(m, m.ub(0x8A83), 1)
        x, y = p32ec7(m, m.l(POS), m.l(POS + 8))
        label(m, x, y, m.ub(0x8A8C), 0x465B)
    names(m)
    set_clip(m, WINDOW, 0, 0, 0x103, 0x9B)


def para(m, align, colour, fmt, *args):
    """0x32e10 : formatted into the context's buffer, then a paragraph."""
    c = wctext.ctx(m)
    m.sb(c + 0xA, colour)
    m.sb(c + 0x10, align)
    wctext.F_109b2(m, m.string(fmt) if isinstance(fmt, int) else fmt, *args)
    wctext.paragraph(m, (m.ds << 16) | m.uw(c + 0xC))


def note(m, si):
    """0x3402a."""
    if not p33987(m, si):
        return 0x7FEE
    a = m.uw(nav(si, 0xC))
    if m.ub(a) == 0x3F:
        return a + 1
    if m.ub(a) == 0x2E:
        return a + len(m.string(a))
    return a


def flight_path(m):
    """0x33fd8 : by the first point not reached, by the last."""
    si = 0
    while si < m.b(N_POINTS) and (a1f9(m, si) or a37f(m, si)):
        si += 1
    wctext.F_d83e(m, 0x78, m.w(WINDOW + 4))
    for text, p in ((0x80C3, si), (0x80D7, m.b(N_POINTS) - 1)):
        if m.b(CHOICE) == p:
            para(m, 0, m.ub(0x8A85), text)
            para(m, 0, m.ub(0x8A85), 0x80C1)


def screen(m, title, si):
    """0x3409c : the window : the panel's texts, the map ; then copied to the screen's corner."""
    t = m.ub(0x8A8E)
    fill(m, WINDOW, m.ub(0x8A82))
    set_clip(m, WINDOW, 0x9B, 2, 0x103, 0x9B)
    m.sw(PANEL, WINDOW)
    m.sw(PANEL + 0xC, 0xBDB9)
    font_context(m, PANEL, 1, m.ub(0x8A88), m.ub(0x8A82))
    m.sb(PANEL + 0x10, 0)
    m.sw(PANEL + 2, 0)
    m.sw(PANEL + 4, 0)
    wctext.F_d820(m, PANEL)
    para(m, 0, t, 0x80E1)
    para(m, 2, t, 0x80E3, title)
    if m.w(0x7FD2) == 0:
        raise NotImplementedError("the sector's file not loaded")
    para(m, 0, t, 0x80E8, m.uw(0x7FD2))
    para(m, 0, t, 0x80F4, 0xC1C6)
    para(m, 2, t, 0x8101, 0xBEA2)
    para(m, 2, t, 0x8109, m.uw(0x7FD4 + 2 * m.w(0x75E9 + SHIP * m.w(0xC1B4))))
    para(m, 2, t, 0x8111)
    para(m, 0, t, 0x8119, note(m, m.b(POINT)))
    if si:
        flight_path(m)
    map_draw(m, si)
    if si:
        set_clip(m, WINDOW, 0, 0, 0x103, 0x9B)
        wctext.F_d820(m, PANEL)
        para(m, 0, t, 0x811D, 8, 0x8E, *(m.uw(POS + 2 * k) for k in range(6)))
    copy(m, WINDOW, SCREEN)


def panel(m):
    """0x344de."""
    set_clip(m, SCREEN, 0x1E, 0x16, 0x121, 0xB1)
    screen(m, 0x8172, 1)
    set_clip(m, SCREEN, 0, 0, 0x13F, 0xC7)


def fake_window(m):
    """(the model) the window's pixels at B000:0, the screen's line table ; COCKPIT.VGA block 2 at D000:0."""
    m.sw(WINDOW, FAKE_WINDOW)
    m.sw(WINDOW + 2, TABLE)
    m.sw(0x7FCA, BLOCK2 & 0xFFFF)
    m.sw(0x7FCC, BLOCK2 >> 16)


def start(m):
    """0x34599 to its first panel : the frame (block 1), the window (34291), the panel (344de)."""
    fill(m, SCREEN, m.ub(0x8A82))
    pilots.tm_image(m, SCREEN, 0, 0, BLOCK1, 0)
    m.sw(0xC6B2, m.w(0xC5F8))
    set_clip(m, WINDOW, 0, 0, 0x103, 0x9B)
    fake_window(m)
    fill(m, WINDOW, m.ub(0x8A82))
    for si in range(m.b(N_POINTS)):
        a683(m, si)
    panel(m)


def clock(m, blink):
    """0x33edf : the time (its colon blinking)."""
    wctext.F_d820(m, PANEL)
    t = m.uw(0xC0CC)
    d = m.uw(PANEL)
    wctext.F_10990(m, b"%X%YStandard time %s", m.w(d + 4) + 2, m.w(d + 6) + 0x8C, b"%02d" % m.ub(t))
    vc = m.w(PANEL + 2)
    if not blink:
        wctext.F_10990(m, b" ")
    else:
        m.sw(PANEL + 2, vc + 4)
    wctext.F_10990(m, b"%02d  " % m.ub(t + 1))
    m.sw(PANEL + 2, vc)
    if blink:
        wctext.F_10990(m, b":")


def cursor(m):
    """0x129c8 : the mouse's picture (A328 : +0 x, +2 y, +B image far, +F its number) on the descriptors of the list D386."""
    a = m.uw(0xA328)
    si = 0xD386
    while si:
        d = m.uw(si + 2)
        if m.w(d):
            pilots.tm_image(m, d, m.w(a), m.w(a + 2), (m.uw(a + 0xD) << 16) | m.uw(a + 0xB), m.w(a + 0xF))
        si = m.uw(si)


def loop_draw(m):
    """0x34711 - 0x34797 : the player's point (blinking), the time."""
    set_clip(m, SCREEN, 0x20, 0x18, 0x121, 0xB1)
    v = m.l(0xD130) // 15
    m.sw(NAMES, SCREEN)
    player(m, m.ub(0x8A83) if v % 2 else m.ub(0x8A8B), 0)   # (its box : the word 0 left by 4e39)
    m.sw(PANEL, SCREEN)
    clock(m, (v // 4) % 2)


def check(show=False):
    """The model against the original's steps (trace) : the screen after each."""
    import numpy as np
    raw = (OUT / "MAPT.IN").read_bytes()
    ds = struct.unpack(">H", raw[:2])[0]
    ram = bytearray(raw[4 + 768:])
    steps = pickle.loads((OUT / "trace.pkl").read_bytes())["steps"]

    def make(k):
        m = Map(ram, ds)
        m.d[:] = steps[k][2]
        m.ram[0xA0000:0xA0000 + 64000] = steps[k][3]
        return m
    bad = 0
    for k, (name, pic, d, vga) in enumerate(steps):
        if name not in ("start", "panel1_in", "loop_in") or k + 1 >= len(steps):
            continue
        m = make(k)
        if name == "start":
            start(m)
        elif name == "panel1_in":
            fake_window(m)
            panel(m)
            cursor(m)
        else:
            after = steps[k + 1][2]
            t = struct.unpack_from("<H", after, 0xC0CC)[0]
            m.d[t:t + 2] = after[t:t + 2]
            loop_draw(m)
        got = np.frombuffer(bytes(m.ram[0xA0000:0xA0000 + 64000]), np.uint8).reshape(200, 320)
        want = np.frombuffer(steps[k + 1][3], np.uint8).reshape(200, 320)
        diff = np.argwhere(got != want)
        if len(diff):
            bad += 1
        if len(diff) or show:
            print(f"{k:3d} {name:10s} -> {steps[k + 1][0]:8s} : {len(diff)} pixels", diff[:6].tolist())
            if len(diff) and bad == 1:
                from PIL import Image
                dac = pickle.loads((OUT / "trace.pkl").read_bytes())["pics"][0][3]
                pal = bytes(min(255, v * 4 + v // 16) for v in dac)
                for nm, a in (("model", got), ("orig", want)):
                    im = Image.fromarray(np.ascontiguousarray(a))
                    im.putpalette(pal)
                    im.save(ROOT / f"shots/navmap_{nm}.png")
    print("steps with a gap :", bad)


def mapt_cases():
    """The recorded steps as MAPT's cases : (kind, v, time, ds, vga before), and the model's screen after each (the original's, the
    cursor left out)."""
    import numpy as np
    import state68
    raw = (OUT / "MAPT.IN").read_bytes()
    ds = struct.unpack(">H", raw[:2])[0]
    ram = bytearray(raw[4 + 768:])
    steps = pickle.loads((OUT / "trace.pkl").read_bytes())["steps"]
    cases = []
    for k, (name, pic, d, vga) in enumerate(steps):
        if name not in ("start", "panel1_in", "loop_in") or k + 1 >= len(steps):
            continue
        m = Map(ram, ds)
        m.d[:] = d
        m.ram[0xA0000:0xA0000 + 64000] = vga
        v = tm = 0
        if name == "start":
            kind = 0
            start(m)
        elif name == "panel1_in":
            kind = 1
            fake_window(m)
            panel(m)
        else:
            kind = 2
            after = steps[k + 1][2]
            t = struct.unpack_from("<H", after, 0xC0CC)[0]
            m.d[t:t + 2] = after[t:t + 2]
            v = (m.l(0xD130) // 15) & 0xFFFF
            tm = after[t] << 11 | after[t + 1] << 5
            loop_draw(m)
        got = bytes(m.ram[0xA0000:0xA0000 + 64000])
        cases.append((k, name, kind, v, tm, bytes(d), bytes(vga), got))
    return cases


def mapt(part):
    """MAPT.PRG (src/navmap.i, -DMAPT) on the recorded steps, against the model : "in" writes emu/hd/MAPT.IN, "compare" reads
    MAPT.OUT (scripts/map_test.sh)."""
    import numpy as np
    import state68
    cases = mapt_cases()
    hd = ROOT / "emu/hd"
    if part == "in":
        with open(hd / "MAPT.IN", "wb") as f:
            for k, name, kind, v, tm, d, vga, _ in cases:
                f.write(struct.pack(">4H", kind, v, tm, 0) + state68.convert(d) + vga)
        (hd / "MAPT.OUT").unlink(missing_ok=True)
        return 0
    out = (hd / "MAPT.OUT").read_bytes() if (hd / "MAPT.OUT").exists() else b""
    bad = 0
    for i, (k, name, kind, v, tm, d, vga, want) in enumerate(cases):
        got = out[64000 * i:64000 * (i + 1)]
        if len(got) < 64000:
            print(f"{k:3d} {name:10s} : no output")
            bad += 1
            continue
        a = np.frombuffer(got, np.uint8).reshape(200, 320)
        b = np.frombuffer(want, np.uint8).reshape(200, 320)
        diff = np.argwhere(a != b)
        if len(diff):
            bad += 1
            print(f"{k:3d} {name:10s} : {len(diff)} pixels", diff[:6].tolist())
            if bad == 1:
                from PIL import Image
                dac = pickle.loads((OUT / "trace.pkl").read_bytes())["pics"][0][3]
                pal = bytes(min(255, x * 4 + x // 16) for x in dac)
                for nm, arr in (("68030", a), ("model", b)):
                    im = Image.fromarray(np.ascontiguousarray(arr))
                    im.putpalette(pal)
                    im.save(ROOT / f"shots/mapt_{nm}.png")
    print(len(cases), "cases,", bad, "with a gap")
    if not os.environ.get("KEEP"):
        (hd / "MAPT.IN").unlink(missing_ok=True)
        (hd / "MAPT.OUT").unlink(missing_ok=True)
    return bad


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "trace"
    if cmd == "trace":
        trace(sys.argv[2:] or ["n", "n", "n", "esc"])
    elif cmd == "check":
        check("-v" in sys.argv)
    elif cmd == "mapt":
        sys.exit(1 if mapt(sys.argv[2]) else 0)
    elif cmd == "png":
        png([int(x) for x in sys.argv[2:]])
