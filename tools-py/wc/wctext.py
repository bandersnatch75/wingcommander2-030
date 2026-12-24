#!/usr/bin/env python3
# Texts of WC2.EXE (fonts, printf of the game) on the memory of the PC (pc.MemPC) : WC1's model (0xd8f2 ...), its addresses moved
# (WC1 -> WC2 : 0xd8f2 -> 0x15928 a character, 0xd955 -> 0x1598b a new line, 0xd996 -> 0x15d7e the scroll, 0xd596 -> 0x15626 a
# paragraph, 0xd72f -> 0x157bf justified, 0x1074e -> 0x159d4 the format, 0xd8bc -> 0x158f2 into the buffer, 0xd820 -> 0x158b0 the
# context ; the data : WC1's 80CC-80F5 + 276Eh). Context of the current text : [0xA83A] = address in the DGROUP of : +0 descriptor
# of the buffer, +2 x, +4 y, +6 font (far pointer), +0xA colour 1, +0xB colour 2, +0xC buffer of a string, +0xE its end, +0x10
# alignment (%P). Font : +0 height, +2 / +3 colours 1 and 2 of the drawing, +4 + c width of character c, +0x104 + c / +0x204 + c
# low / high bytes of the position of its drawing (lines of width bytes, height lines).
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402

def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


CTX = 0xA83A
WIDTH_GLOBAL = 0xA84C     # word added to x for the right edge test (0x15928)


def ctx(m):
    return m.w(CTX) & 0xFFFF


def font(m):
    return m.l(ctx(m) + 6) & 0xFFFFFFFF


def F_d820(m, c):
    m.sw(CTX, c)


def F_d83e(m, y, x):
    """Position of the text (x, y) (arguments pushed : x then y : y first on the stack)."""
    c = ctx(m)
    m.sw(c + 2, x)
    m.sw(c + 4, y)


def _glyph(m, c, ch, height, width, y):
    """TM.DRV [A844] (cs:0x2bfb ; WC1 entry 0, 0x4925) : drawing of character ch at (x of the context, y). Colours of the context
    = those of the font : direct copy ; else recolouring table of the driver (cs:0x2aef, colours
    1 and 2 of the font replaced by those of the context for the time of the drawing), 0xFF transparent.
    Then x += width, bounded by x1 of the descriptor."""
    pol = font(m)
    desc = m.w(c) & 0xFFFF
    seg = m.w(desc) & 0xFFFF
    table = m.w(desc + 2) & 0xFFFF
    off = m.fb(pol, 0x104 + ch) | (m.fb(pol, 0x204 + ch) << 8)
    src = m.lin(pol) - (pol & 0xFFFF) + (((pol & 0xFFFF) + off) & 0xFFFF)
    c1, c2 = m.b(c + 0xA) & 0xFF, m.b(c + 0xB) & 0xFF
    p1, p2 = m.fb(pol, 2), m.fb(pol, 3)
    x = m.w(c + 2)
    if (c1, c2) == (p1, p2):
        for r in range(height):
            d = seg * 16 + ((m.w(table + 2 * (y + r)) + x) & 0xFFFF)
            m.ram[d:d + width] = m.ram[src:src + width]
            src += width
    else:
        tm = m.lin(m.l(0xA844)) - 0x2BFB + 0x2AEF     # (the glyph's function [A844] : TM.DRV's 0x2bfb ; its table cs:0x2aef)
        rec = bytearray(m.ram[tm:tm + 256])
        rec[p1] = c1
        rec[p2] = c2
        for r in range(height):
            d = seg * 16 + ((m.w(table + 2 * (y + r)) + x) & 0xFFFF)
            for k in range(width):
                v = rec[m.ram[src + k]]
                if v != 0xFF:
                    m.ram[d + k] = v
            src += width
    x = x + width
    if x > m.w(desc + 8):
        x = m.w(desc + 8)
    m.sw(c + 2, x)


def retour(m):
    c = ctx(m)
    m.sw(c + 2, m.w((m.w(c) & 0xFFFF) + 4))


def scroll(m):
    """0xd996 : the area of the descriptor goes up by the height h of the font : each line y from y0 + h to y1
    copied to y - h (TM entry 1, 0x4a66 : x0 to x1), then the lines from y1 - h + 1 filled with colour 2 of the
    context (0x10a00 : TM entry 2, 0x4a3f), h of them cut at y1 : the last line (y1) is not cleared."""
    from pc import Surface
    c = ctx(m)
    d = m.w(c) & 0xFFFF
    s = Surface(m, d)
    x0, y0, x1, y1 = (s16(v) for v in s.clip)
    h = m.fw(font(m))
    n = x1 - x0 + 1
    y = y0 + h
    while y <= y1:
        a, b = s.addr(x0, y), s.addr(x0, y - h)
        m.ram[b:b + n] = m.ram[a:a + n]
        y += 1
    y = y1 - h + 1
    k = h - 1 if y + h > y1 else h
    col = m.b(c + 0xB) & 0xFF
    for _ in range(k):
        a = s.addr(x0, y)
        m.ram[a:a + n] = bytes([col]) * n
        y += 1
    m.sw(0xA848, y)                       # (its variables : the line, the lines left)
    m.sw(0xA84A, 0)


def new_line(m):
    """0xd955 : x = x0 ; y += height of the font, or (the bottom of the area reached) the area scrolls (0xd996),
    y kept."""
    retour(m)
    c = ctx(m)
    y = m.w(c + 4) + m.fw(font(m))
    if y >= m.w((m.w(c) & 0xFFFF) + 0xA):
        scroll(m)
        return
    m.sw(c + 4, y)


def chr_(m, ch):
    """0xd8f2 : one character (13 : return, 10 : next line). Goes to the next line if x + [80DE] - 1
    exceeds x1 ; not drawn if y + height exceeds y1."""
    ch &= 0xFF
    if ch == 13:
        retour(m)
        return
    if ch == 10:
        new_line(m)
        return
    pol = font(m)
    height = m.fw(pol)
    width = m.fb(pol, 4 + ch)
    while True:
        c = ctx(m)
        desc = m.w(c) & 0xFFFF
        if s16(m.w(c + 2) + m.w(WIDTH_GLOBAL) - 1) <= m.w(desc + 8):
            break
        new_line(m)
    y = m.w(c + 4)
    if s16(y + height) > m.w(desc + 0xA):
        return
    _glyph(m, c, ch, height, width, y)


def string_near(m, a):
    s = bytearray()
    while m.d[a & 0xFFFF]:
        s.append(m.d[a & 0xFFFF])
        a += 1
    return bytes(s)


def string_far(m, p):
    s = bytearray()
    while m.fb(p, len(s)):
        s.append(m.fb(p, len(s)))
    return bytes(s)


def _output_buffer(m):
    def f(ch):                          # 0xd8bc : character appended to the buffer [ctx + 0xE]
        c = ctx(m)
        a = m.w(c + 0xE) & 0xFFFF
        m.sw(c + 0xE, a + 1)
        m.d[a] = ch & 0xFF
        m.d[(a + 1) & 0xFFFF] = 0
    return f


def _write(m, fmt, args, output):
    """0x1074e : interpreter of the format (codes after % : X, Y position ; F, B colours 1 and 2 ; J
    alignment ; d, u integers ; D, U longs ; x hexadecimal (upper case) ; c character ; s near
    string ; S far string ; P paragraph (outside the model) ; other : the code itself)."""
    args = list(args)

    def word():
        v = args.pop(0)
        return v if isinstance(v, bytes) else v & 0xFFFF

    def wctext(s):
        for ch in s:
            output(ch)
    i = 0
    while i < len(fmt):
        ch = fmt[i]
        i += 1
        if ch != 0x25:
            output(ch)
            continue
        k = fmt[i] if i < len(fmt) else 0
        i += 1
        c = ctx(m)
        if k == 0x58:
            m.sw(c + 2, word())
        elif k == 0x59:
            m.sw(c + 4, word())
        elif k == 0x63:
            output(word() & 0xFF)
        elif k == 0x64:
            wctext(b"%d" % s16(word()))
        elif k == 0x75:
            wctext(b"%d" % word())
        elif k == 0x78:
            wctext(b"%X" % word())
        elif k == 0x73:
            a = word()                   # (bytes : string of a local buffer of the original)
            wctext(a if isinstance(a, bytes) else string_near(m, a))
        elif k == 0x42:
            m.sb(c + 0xB, word())
        elif k == 0x46:
            m.sb(c + 0xA, word())
        elif k == 0x4A:
            m.sb(c + 0x10, word())
        elif k == 0x44:
            lo = word()
            wctext(b"%d" % s32((word() << 16) | lo))
        elif k == 0x55:
            lo = word()
            wctext(b"%d" % ((word() << 16) | lo))
        elif k == 0x53:
            lo = word()
            wctext(string_far(m, (word() << 16) | lo))
        elif k == 0x50:
            c = ctx(m)
            paragraph(m, (m.ds << 16) | (m.w(c + 0xC) & 0xFFFF))
        else:
            output(k)


def justified(m, c, chr__, width):
    """0xd72f : a justified line (not the last one of the paragraph, nor one that does not fit) : the spaces at
    its start, then its first word, written as they are (80E8 advances, 80F5 minus their widths) ; the room
    left (x1 - x + 1 - 80F5) shared between the spaces of the rest : each one gets the quotient (80F2) more,
    the first ones (remainder, 80F1) one more pixel. -> False : the line written as it is by the caller (no
    space left, or a line not to justify)."""
    end = m.w(0xA858) & 0xFFFF
    if (m.w(0xA863) & 0xFFFF) >= (m.w(0xA861) & 0xFFFF) or chr__(end - 1) in (0, 10):
        return False
    for stop in (False, True):            # (the spaces, then the word)
        while True:
            si = m.w(0xA856) & 0xFFFF
            al = chr__(si)
            if (al == 0x20) == stop:
                break
            chr_(m, al)
            m.sw(0xA863, m.w(0xA863) - width(al))
            m.sw(0xA856, si + 1)
    dx = (m.w(0xA85C) - m.w(c + 2) + 1 - m.w(0xA863)) & 0xFFFF
    begin = m.w(0xA856) & 0xFFFF
    n = sum(1 for i in range(begin, end) if chr__(i) == 0x20) & 0xFFFF
    if n == 0:
        return False
    q, r = dx // (n & 0xFF), dx % (n & 0xFF)          # (div cl : a quotient beyond 255 would stop the PC)
    m.sb(0xA85F, r)
    m.sb(0xA860, q)
    for i in range(begin, end):
        al = chr__(i)
        if al == 0:
            break
        chr_(m, al)
        if al == 0x20:
            m.sw(c + 2, m.w(c + 2) + (q & 0xFF))
            if m.b(0xA85F) & 0xFF:
                m.sb(0xA85F, m.b(0xA85F) - 1)
                m.sw(c + 2, m.w(c + 2) + 1)
    return True


def paragraph(m, p):
    """0xd596 / 0xd5a9 : string p (far pointer) in lines cut at the spaces before x1 of the
    descriptor ; alignment [ctx + 0x10] : 0 left, 1 right, 2 centre, other : justified
    (0xd72f). Work variables of the original : 80E2 (string), 80E6 (position), 80E8 / 80EA (start,
    end of the line), 80EC / 80EE (x0, x1), 80F0 (alignment), 80F3 (room), 80F5 (width)."""
    c = ctx(m)
    m.sw(0xA850, p)
    m.sw(0xA852, p >> 16)
    m.sw(0xA854, 0)
    m.sb(0xA85E, m.b(c + 0x10))
    desc = m.w(c) & 0xFFFF
    m.sw(0xA85C, m.w(desc + 8))
    m.sw(0xA85A, m.w(desc + 4))

    def chr__(i):
        return m.fb(p, i & 0xFFFF)

    def width(ch):
        return m.fb(font(m), 4 + ch)
    while True:
        si = m.w(0xA854) & 0xFFFF
        m.sw(0xA856, si)
        if chr__(si) != 0:
            while True:
                al = chr__(si)
                si += 1
                if al in (0, 10):
                    break
                if al == 0x20:
                    si -= 1
                    break
        m.sw(0xA858, si)
        cx = m.w(c + 2) & 0xFFFF
        si = m.w(0xA854) & 0xFFFF
        while True:
            al = chr__(si)
            if al in (0, 10):
                si += 1
                m.sw(0xA858, si)
                break
            if al == 0x20:
                m.sw(0xA858, si)
            si += 1
            cx = (cx + width(al)) & 0xFFFF
            if cx >= (m.w(0xA85C) & 0xFFFF):
                break
        m.sw(0xA861, m.w(0xA85C) - m.w(c + 2) + 1)
        cx = 0
        for i in range(m.w(0xA856) & 0xFFFF, m.w(0xA858) & 0xFFFF):
            cx = (cx + width(chr__(i))) & 0xFFFF
        m.sw(0xA863, cx)
        al = m.b(0xA85E) & 0xFF
        place, span = m.w(0xA861) & 0xFFFF, m.w(0xA863) & 0xFFFF
        begin = m.w(0xA856) & 0xFFFF
        if al == 1:
            if chr__(begin) != 0 and span <= place:
                m.sw(c + 2, m.w(0xA85C) - span + 1)
            else:
                m.sw(c + 2, m.w(0xA85A))
        elif al == 2:
            if chr__(begin) != 0 and span <= place:
                m.sw(c + 2, m.w(c + 2) + ((place - span + 1) & 0xFFFF) // 2)
        elif al != 0 and justified(m, c, chr__, width):
            begin = None
        if begin is not None:
            for i in range(m.w(0xA856) & 0xFFFF, m.w(0xA858) & 0xFFFF):
                if chr__(i) == 0:
                    break
                chr_(m, chr__(i))
        si = m.w(0xA858) & 0xFFFF
        m.sw(0xA854, si)
        al = chr__(si - 1)
        if al == 0:
            return
        if al != 10:
            new_line(m)
            while chr__(m.w(0xA854)) == 0x20:
                m.sw(0xA854, m.w(0xA854) + 1)


def F_7597(m, c, x, y, string, align):
    """Paragraph string (near) at context c at (x, y), alignment align ; +0xC and +0x10 of the
    context given back afterwards."""
    di, al = m.w(c + 0xC), m.b(c + 0x10)
    F_d820(m, c)
    F_d83e(m, y, x)
    m.sw(c + 0xC, string)
    m.sb(c + 0x10, align)
    paragraph(m, (m.ds << 16) | (string & 0xFFFF))
    m.sw(c + 0xC, di)
    m.sb(c + 0x10, al)


def F_10990(m, fmt, *args):
    """printf of the game to the screen (characters by 0xd8de) ; fmt : string (bytes)."""
    _write(m, fmt, args, lambda ch: chr_(m, ch))


def F_109b2(m, fmt, *args):
    """Like 0x10990, to the buffer of the context (+0xC, end at +0xE)."""
    c = ctx(m)
    m.sw(c + 0xE, m.w(c + 0xC))
    _write(m, fmt, args, _output_buffer(m))


def sprintf(m, dest, fmt, *args):
    """0x2746 (printf of the library, 0x3dcf) : formats met only. dest None :
    buffer on the stack of the original, the string is returned."""
    if fmt == b"%0ld" or fmt == b"%ld":
        s = b"%d" % s32(((args[1] & 0xFFFF) << 16) | (args[0] & 0xFFFF))
    elif fmt == b"%d":
        s = b"%d" % s16(args[0])
    else:
        raise ia.NotModelled("format %r (0x2746)" % fmt)
    if dest is None:
        return s
    m.d[dest:dest + len(s) + 1] = s + b"\0"
