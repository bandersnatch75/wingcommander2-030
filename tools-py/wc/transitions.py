#!/usr/bin/env python3
"""The ten transitions of the scenes (op A5h : 0x4b1bb -> 0x47750 begin, 0x47846 step, 0x478cd end ; the kinds' overlays 0x53920 ...
0x57040). A transition shows the scene's window (B3F8, the source) on the picture (CE08 : the VGA screen) part by part, in a time (var
390 : 40 ticks of the clock D130) : 0x4b1bb begins it, steps it until it is done (each step waits for the clock to move), ends it.

Kinds (doshow in CAMPAIGN.S0x : var 388 1-10 -> 8 9 3 1 0 2 7 4 5 6) : 0 rows from the top, 1 columns from the right, 2 rows from the
bottom, 3 columns from the left, 4 to 7 a rectangle growing from a corner (top-left, top-right, bottom-right, bottom-left), 8 a circle
growing from the centre, 9 a circle shrinking to it. The block (0x82 bytes, the near heap ; ST) :
  +00 the source's descriptor, +10 the picture's (12 bytes each, copied), +20, +30 their copies whose rectangles (+24, +34 : x0, y0, x1,
  y1) each step sets to what it copies (DEE6, the copy of TM.DRV : from one corner to the other) ; +40 the kind, +44 the mode (0x4b1bb :
  1 ; 0 : each step copies everything shown so far, the end the whole picture), +46/+48/+4A a DDA (units for ticks : columns),
  +4C/+4E/+50 another (rows), +52/+54/+56 the circle's, +58/+5A/+5C the steps', +5E width - 1, +60 height - 1, +62 the larger, +64 the
  units done, +66 their number, +68/+69 which is the larger, +6A/+6C the circle's two tables (near), +6E/+70 the corner's new x, y,
  +72/+74 the last ones, +76 the tables' length, +78/+7A the clock at the last step.
The kinds' own functions are the same code with their constants : one model a family. The mode 0's steps : not modelled (the game never
uses that mode ; its end : the whole picture copied).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import scenesay as say
from scenevm import NotModelled

M16 = 0xFFFF
CLOCK = 0xD130                                          # (DS, long) the scenes' clock
A280 = 0xA280                                           # (DS) 0 : the circle's copies left out (kind 8 only)
COPY = 0xDEE6


def s16(v):
    v &= M16
    return v - 0x10000 if v & 0x8000 else v


class Block:
    """The transition's block at st (DS) : words by offset."""

    def __init__(self, m, st):
        self.m, self.st = m, st

    def __getitem__(self, o):
        return s16(self.m.dw(self.st + o))

    def __setitem__(self, o, v):
        self.m.dsw(self.st + o, v & M16)

    def rect(self, d):
        """The rectangle of the descriptor at +d : x0, y0, x1, y1."""
        return [self[d + 4 + 2 * k] for k in range(4)]

    def set(self, d, *r):
        for k, v in enumerate(r):
            self[d + 4 + 2 * k] = v


# --- the parts shared by the kinds -------------------------------------------------------------------------------------------------------
def common(m, b, src, dst, kind, mode):
    for o, d in ((0, src), (0x10, dst), (0x20, src), (0x30, dst)):
        for k in range(0, 12, 2):
            m.dsw(b.st + o + k, m.dw(d + k))
    b[0x40], b[0x44], b[0x64] = kind, mode, 0
    x0, y0, x1, y1 = b.rect(0x10)
    b[0x5E], b[0x60] = x1 - x0, y1 - y0
    larger = b[0x5E] >= b[0x60]
    m.dsb(b.st + 0x68, int(larger))
    m.dsb(b.st + 0x69, int(not larger))
    b[0x62] = b[0x5E] if larger else b[0x60]


def dda(b, acc, add, lim, n, t):
    """(units n for t ticks) : the DDA at acc / add / lim and the steps' (58, 5A, 5C)."""
    if n > t:
        b[lim], b[add], b[0x5A], b[0x58] = n, t, 1, 1
    else:
        b[lim], b[add], b[0x5A], b[0x58] = 1, 1, t, n
    b[acc] = b[add] >> 1
    b[0x5C] = b[0x58] >> 1


def clock_start(m, b):
    b[0x7A], b[0x78] = m.dw(CLOCK + 2), m.dw(CLOCK)


def elapsed(m, b):
    """The ticks since the last step (the original waits for the clock to move : the model's caller moves it), +1 when more than one ;
    the clock kept. None : the steps' DDA says not yet."""
    now = m.dw(CLOCK) | m.dw(CLOCK + 2) << 16
    last = (b[0x78] & M16) | (b[0x7A] & M16) << 16
    e = (now - last) & 0xFFFFFFFF
    e = e - (1 << 32) if e & 0x80000000 else e
    if e > 1:
        e += 1
    b[0x7A], b[0x78] = now >> 16, now
    b[0x5C] = b[0x5C] + b[0x58]
    if b[0x5C] < b[0x5A]:
        return None
    b[0x5C] = b[0x5C] - b[0x5A]
    return e


def advance(b, e, x, y=None):
    """The units done in e ticks : x = (acc, add, lim) the units' DDA (64 counted), y the second one (4 to 7) -> (di, v2)."""
    acc, add, lim = x
    di = v2 = count = 0
    while count < e and b[0x64] < b[0x66]:
        while b[acc] < b[lim] and b[0x64] < b[0x66]:
            b[acc] = b[acc] + b[add]
            di += 1
            b[0x64] = b[0x64] + 1
        b[acc] = b[acc] - b[lim]
        if y:
            ya, yd, yl = y
            while b[ya] < b[yl]:
                b[ya] = b[ya] + b[yd]
                v2 += 1
            b[ya] = b[ya] - b[yl]
        count += 1
    return di, v2


def copy(m, b, a=0x20, c=0x30):
    m.call(COPY, b.st + a, b.st + c)


def finish(b):
    b[0x72], b[0x74] = b[0x6E], b[0x70]
    return int(b[0x64] == b[0x66])


# --- kinds 0 to 3 : rows or columns from a side ------------------------------------------------------------------------------------------
# (kind : the axis (0 x, 1 y), the side (0 low, 1 high))
SIDES = {0: (1, 0), 1: (0, 1), 2: (1, 1), 3: (0, 0)}
X_DDA, Y_DDA = (0x4A, 0x46, 0x48), (0x50, 0x4C, 0x4E)


def side_begin(m, b, kind, t):
    axis, high = SIDES[kind]
    for d in (0x20, 0x30):
        r = b.rect(d - 0x20)
        v = r[axis + 2] + 1 if high else r[axis] - 1
        r[axis] = r[axis + 2] = v
        b.set(d, *r)
    b[0x66] = (b[0x60] if axis else b[0x5E]) + 1
    dda(b, *(Y_DDA if axis else X_DDA), b[0x66], t)


def side_grow(b, d, axis, high, di):
    r = b.rect(d)
    if high:
        r[axis], r[axis + 2] = r[axis] - di, r[axis] - 1
    else:
        r[axis], r[axis + 2] = r[axis + 2] + 1, r[axis + 2] + di
    b.set(d, *r)


def side_step(m, b):
    axis, high = SIDES[b[0x40]]
    e = elapsed(m, b)
    if e is None:
        return 0
    di, _ = advance(b, e, Y_DDA if axis else X_DDA)
    if b[0x44] & 1:
        for d in (0x20, 0x30):
            side_grow(b, d, axis, high, di)
        copy(m, b)
    else:
        raise NotModelled("a transition's mode 0")
    return finish(b)


def side_end(m, b):
    if b[0x64] == b[0x66]:
        return
    if b[0x44] == 0:
        copy(m, b, 0, 0x10)
        return
    axis, high = SIDES[b[0x40]]
    for d in (0x20, 0x30):
        side_grow(b, d, axis, high, b[0x66] - b[0x64])
    copy(m, b)


# --- kinds 4 to 7 : a rectangle growing from a corner ------------------------------------------------------------------------------------
# (kind : right (x from x1), bottom (y from y1))
CORNERS = {4: (0, 0), 5: (1, 0), 6: (1, 1), 7: (0, 1)}


def corner_begin(m, b, kind, t):
    right, bottom = CORNERS[kind]
    x0, y0, x1, y1 = b.rect(0)
    b[0x72] = x1 - x0 + 1 if right else -1
    b[0x74] = y1 - y0 + 1 if bottom else -1
    b[0x66] = b[0x5E] + 1
    if b[0x66] > t:
        b[0x48], b[0x46], b[0x4E], b[0x4C], b[0x5A], b[0x58] = b[0x5E] + 1, t, b[0x60] + 1, t, 1, 1
    else:
        b[0x48], b[0x46], b[0x4E], b[0x4C], b[0x5A], b[0x58] = 1, 1, b[0x60], b[0x5E], t, b[0x66]
    b[0x4A] = b[0x46] >> 1
    b[0x50] = b[0x4C] >> 1
    b[0x5C] = b[0x58] >> 1


def corner_rects(b, d, kind, cols, rows):
    """The two strips (columns new over the old rows, rows new over the new columns) of the corner (6E, 70) from (72, 74) ; d : the
    descriptor's offset (0 the source, 10h the picture) -> [(x0, y0, x1, y1)] of those asked."""
    x0, y0, x1, y1 = b.rect(d)
    n6e, n70, n72, n74 = b[0x6E], b[0x70], b[0x72], b[0x74]
    out = []
    if kind == 4:
        if cols:
            out.append((x0 + n72 + 1, y0, x0 + n6e, y0 + n74))
        if rows:
            out.append((x0, y0 + n74 + 1, x0 + n6e, y0 + n70))
    elif kind == 5:
        if cols:
            out.append((x0 + n6e, y0, x0 + n72 - 1, y0 + n74))
        if rows:
            out.append((x0 + n6e, y0 + n74 + 1, x1, y0 + n70))
    elif kind == 6:
        if cols:
            out.append((x0 + n6e, y0 + n74, x0 + n72 - 1, y1))
        if rows:
            out.append((x0 + n6e, y0 + n70, x1, y0 + n74 - 1))
    else:
        if cols:
            out.append((x0 + n72 + 1, y0 + n74, x0 + n6e, y1))
        if rows:
            out.append((x0, y0 + n70, x0 + n6e, y0 + n74 - 1))
    return out


def corner_copy(m, b, kind, cols, rows):
    for k, (sr, dr) in enumerate(zip(corner_rects(b, 0, kind, cols, rows), corner_rects(b, 0x10, kind, cols, rows))):
        b.set(0x20, *sr)
        b.set(0x30, *dr)
        copy(m, b)


def corner_step(m, b):
    kind = b[0x40]
    right, bottom = CORNERS[kind]
    e = elapsed(m, b)
    if e is None:
        return 0
    di, v2 = advance(b, e, X_DDA, Y_DDA)
    b[0x6E] = b[0x72] - di if right else b[0x72] + di
    b[0x70] = b[0x74] - v2 if bottom else b[0x74] + v2
    if b[0x44] & 1:
        y0, y1 = b.rect(0)[1], b.rect(0)[3]
        old = b[0x74] >= 0 if not bottom else not (y1 - y0 < b[0x74])
        if old and di:
            corner_copy(m, b, kind, True, False)
        if v2:
            corner_copy(m, b, kind, False, True)
    else:
        raise NotModelled("a transition's mode 0")
    return finish(b)


def corner_end(m, b):
    if b[0x64] == b[0x66]:
        return
    kind = b[0x40]
    if b[0x44] == 0:
        copy(m, b, 0, 0x10)
        return
    x0, y0, x1, y1 = b.rect(0)
    b[0x6E] = {4: x1 - x0, 5: 0, 6: 0, 7: x1 - x0}[kind]
    b[0x70] = {4: y1 - y0, 5: y1 - y0, 6: 0, 7: 0}[kind]
    if b[0x74] >= 0:
        corner_copy(m, b, kind, True, False)
    # the rows' strip : kinds 6, 7 end one row lower than their steps (y0 + 74 + 1, as the original)
    if kind in (6, 7):
        b[0x74] = b[0x74] + 2
        rs = corner_rects(b, 0, kind, False, True), corner_rects(b, 0x10, kind, False, True)
        b[0x74] = b[0x74] - 2
        for sr, dr in zip(*rs):
            b.set(0x20, *sr)
            b.set(0x30, *dr)
    else:
        for sr, dr in zip(corner_rects(b, 0, kind, False, True), corner_rects(b, 0x10, kind, False, True)):
            b.set(0x20, *sr)
            b.set(0x30, *dr)
    copy(m, b)


# --- kinds 8, 9 : a circle ---------------------------------------------------------------------------------------------------------------
def isqrt(v):
    """0x291f0 : the square root of a long (bit by bit, a 16-bit remainder)."""
    ax, dx, bx, di = v & M16, (v >> 16) & M16, 0, 0
    for _ in range(16):
        for _ in range(2):
            c = ax >> 15
            ax = (ax << 1) & M16
            c2 = dx >> 15
            dx = ((dx << 1) | c) & M16
            bx = ((bx << 1) | c2) & M16
        di = (di << 1) & M16
        si = ((di << 1) + 1) & M16
        if not si > bx:
            bx = (bx - si) & M16
            di = (di + 1) & M16
    return di


def circle_table(m, t, r, n):
    """0x535f0 (table, radius, rows) : the circle's half width at each row from the centre (midpoint) ; FFFF past it."""
    r, n = s16(r), s16(n)
    di, si, cx = 0, r, s16((1 - r) * 2)
    put = lambda y, v: m.dsw(t + 2 * y, v & M16)
    if si < n:
        put(si, di)
    last = si
    while si > 0:
        if cx < 0:
            if s16((cx + si) * 2 - 1) <= 0:
                di += 1
                cx = s16(cx + di * 2 + 1)
            else:
                di, si = di + 1, si - 1
                cx = s16(cx + (di - si + 1) * 2)
        elif cx > 0 and s16((cx - di) * 2 - 1) > 0:
            si -= 1
            cx = s16(cx + 1 - si * 2)
        else:
            di, si = di + 1, si - 1
            cx = s16(cx + (di - si + 1) * 2)
        if si == last:
            continue
        if si < n:
            put(si, di)
        last = si
    if r == 0:
        put(0, M16)
    for k in range(r + 1, n):
        put(k, M16)


def ring(m, a, c, small, large, n):
    """0x536c0 (source, picture, the smaller circle's table, the larger's, rows) : on each row from the centre, down then up, the
    pixels between the two circles, right then left (the copies byte by byte as the original's rep movsw, forward then backward) ; the
    larger's FFFF ends it."""
    sb = (m.dw(a) << 4) & 0xFFFFF
    db = (m.dw(c) << 4) & 0xFFFFF

    # (the sizes : the source's, for both ; each its own corner and lines' table)
    w, h = (m.dw(a + 8) - m.dw(a + 4) + 1) & M16, (m.dw(a + 10) - m.dw(a + 6) + 1) & M16
    half = (w + 1) >> 1

    def geo(d):
        st, x0, y0 = m.dw(d + 2), m.dw(d + 4), m.dw(d + 6)
        return dict(e=(half - 1 + x0) & M16, f=((w >> 1) + x0) & M16, hh=(h + 1) >> 1,
                    up=(2 * (((h + 1) >> 1) - 1 + y0) + st) & M16, down=(2 * ((h >> 1) + y0) + st) & M16)
    s, d = geo(a), geo(c)

    def run(si, di, cnt, back):
        """rep movsw (cnt >> 1 words) then movsb if odd ; back : DF set."""
        words, odd = cnt >> 1, cnt & 1
        for _ in range(words):
            m.sb(db + di, m.b(sb + si))                 # (a word at offset FFFF : its high byte past the segment, linear)
            m.sb(db + di + 1, m.b(sb + si + 1))
            si, di = (si - 2 if back else si + 2) & M16, (di - 2 if back else di + 2) & M16
        if odd:
            if back:
                si, di = (si + 1) & M16, (di + 1) & M16
            m.sb(db + di, m.b(sb + si))

    rows = s["hh"]
    k = 0
    while True:
        cx = s16(m.dw(large + 2 * k))
        if cx < 0:
            break
        if cx >= s16(half):
            cx = s16(half) - 1
        ax = s16(m.dw(small + 2 * k))
        if ax < s16(half):
            dx = ax & M16
            cnt = (cx - ax) & M16
            for pick in ("down", "up"):
                off = 2 * k if pick == "down" else -2 * k
                srow = m.dw((s[pick] + off) & M16)
                drow = m.dw((d[pick] + off) & M16)
                run((srow + s["f"] + dx + 1) & M16, (drow + d["f"] + dx + 1) & M16, cnt, False)
                run((srow + s["e"] - 2 - dx) & M16, (drow + d["e"] - 2 - dx) & M16, cnt, True)     # (stc ; sbb : - dx - 1)
        k += 1
        rows -= 1
        if rows & M16 == 0:
            break


def circle_begin(m, b, kind, t):
    b[0x56] = 0
    b[0x76] = int(b[0x60] / 2) + 1
    p = say.malloc(m, b[0x76] * 2)
    b[0x6A] = p
    if not p:
        return 0
    q = say.malloc(m, b[0x76] * 2)
    b[0x6C] = q
    if not q:
        m.call(0x508D, b[0x6A])
        return 0
    fill = M16 if kind == 8 else 0x12C
    for k in range(b[0x76]):
        m.dsw((b[0x6A] & M16) + 2 * k, fill)
        m.dsw((b[0x6C] & M16) + 2 * k, fill)
    w, h = b[0x5E], b[0x60]
    b[0x66] = int(isqrt((w * w + h * h) & 0xFFFFFFFF) / 2) + 1
    dda(b, 0x56, 0x52, 0x54, b[0x66], t)
    return 1


def circle_draw(m, b, kind):
    t6a, t6c, n = b[0x6A] & M16, b[0x6C] & M16, b[0x76]
    if kind == 8:
        circle_table(m, t6a, b[0x64], n)
        if m.dw(A280):
            ring(m, b.st + 0x20, b.st + 0x30, t6c, t6a, n)
    else:
        circle_table(m, t6c, b[0x66] - b[0x64], n)
        ring(m, b.st + 0x20, b.st + 0x30, t6c, t6a, n)


def circle_step(m, b):
    kind = b[0x40]
    e = elapsed(m, b)
    if e is None:
        return 0
    advance(b, e, (0x56, 0x52, 0x54))
    circle_draw(m, b, kind)
    if b[0x44] & 1:
        b[0x6A], b[0x6C] = b[0x6C], b[0x6A]
    b[0x72], b[0x74] = b[0x6E], b[0x70]
    if b[0x64] != b[0x66]:
        return 0
    m.call(0x508D, b[0x6C] & M16)
    m.call(0x508D, b[0x6A] & M16)
    b[0x6A] = b[0x6C] = 0
    return 1


def circle_end(m, b):
    if b[0x6C] == 0:
        return
    kind = b[0x40]
    if b[0x44] == 0:
        copy(m, b, 0, 0x10)
    else:
        b[0x64] = b[0x66]
        if kind == 8:
            circle_table(m, b[0x6A] & M16, b[0x64], b[0x76])
            ring(m, b.st + 0x20, b.st + 0x30, b[0x6C] & M16, b[0x6A] & M16, b[0x76])
        else:
            circle_table(m, b[0x6C] & M16, 0, b[0x76])
            ring(m, b.st + 0x20, b.st + 0x30, b[0x6C] & M16, b[0x6A] & M16, b[0x76])
    m.call(0x508D, b[0x6C] & M16)
    m.call(0x508D, b[0x6A] & M16)


# --- the entries -------------------------------------------------------------------------------------------------------------------------
def begin(m, src, dst, kind, t, mode, st):
    """0x47750 (source, picture, kind, time, mode, block) -> 1 begun (0 : no room for the circle's tables)."""
    kind = kind & M16
    if kind > 9:
        return 0
    b = Block(m, st)
    common(m, b, src, dst, kind, mode)
    t = s16(t)
    if kind < 4:
        side_begin(m, b, kind, t)
    elif kind < 8:
        corner_begin(m, b, kind, t)
    elif not circle_begin(m, b, kind, t):
        return 0
    clock_start(m, b)
    return 1


def step(m, st):
    """0x47846 (block) -> 1 done."""
    b = Block(m, st)
    kind = b[0x40] & M16
    if kind > 9:
        return 0
    return side_step(m, b) if kind < 4 else corner_step(m, b) if kind < 8 else circle_step(m, b)


def end(m, st):
    """0x478cd (block)."""
    b = Block(m, st)
    kind = b[0x40] & M16
    if kind < 4:
        side_end(m, b)
    elif kind < 8:
        corner_end(m, b)
    elif kind < 10:
        circle_end(m, b)


FUNCS = {0x47750: begin, 0x47846: step, 0x478CD: end}
