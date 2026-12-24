#!/usr/bin/env python3
# The scene engine of WC2.EXE (the overlay at file 0x4ab30, with the VM 0x4d320 : scenevm.py) : the objects' turns and their
# drawing. docs/analysis.md, "The scene engine". Each function takes the original's arguments (words, as pushed) and works
# on a scenevm.Mem ; the functions it calls that are not modelled here are asked (Mem.call) ; DF16 : the far pointer to the
# sprite drawer (SUPERTM.DRV's scaler = scale.draw), DEE6 : the screen copy.
#
# Objects (far pointers ; their tables 93C6 sprites, 93CA planes, 93CE sequences) :
#   sprite  +0 shown, +1 on, +2 drawn count (byte), +3 (signed : >= 0 : 0x4cad4 first), +4 kind (0-4), +6 image (far),
#           +A frame, +E frame count, +18 its script's ip, +1C/+1E/+20 wait (word ticks, long start), +22 count down,
#           +28/+29/+2A speeds (bytes) of +2B x, +2D y, +2F, +31 angle, +33 size (100h = 1), +35 flags, +37 first frame (kind 4),
#           +43/+45 (-> CF72/CF74, kind 4).
#   plane   +0 shown, +1 on, +6 its script's ip, +E sprites, +10 their numbers (far), +14/+15/+16 speeds of +17 x, +19 y, +1B,
#           +1D angle, +1F size, +21 flags (added / xored to its sprites'), +23 level, +25/+27/+29 wait.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from scenevm import M16, m16, sbyte, SKIP, SKIPPING, CLOCK, LowByte

DF16 = 0xDF16                                           # (far pointer) the sprite drawer
SCREEN = 0xB3F8                                         # the scene's window : the drawer's descriptor
CUR_SPRITE, CUR_PLANE = 0x93F5, 0x93F9                  # the current objects (far pointers)
LEVEL = 0x950B
SPRITES, PLANES = 0x93C6, 0x93CA                        # tables of far pointers
PLANE_NOW = 0x963C                                      # (far) the plane being shown (its sprites are drawn relative to it)


def lin(off, seg):
    return (seg * 16 + off) & 0xFFFFF


def waiting(m, o, at):
    """A wait (word ticks at +at, long start at +at+2) not over : the clock (hi, then lo if equal) before start + ticks.
    Its clock words as the original read them (Mem.clock_word)."""
    v = m16(m.w(o + at)) + (m.w(o + at + 2) | m.w(o + at + 4) << 16)
    hi, lo = (v >> 16) & M16, v & M16
    c = m16(m.clock_word(CLOCK + 2))
    if m16(hi) != c:
        return m16(hi) > c
    return lo > m.clock_word(CLOCK)


def sprite_show(m, off, seg):
    """0x4c24f : draws a sprite into the window (the drawer DF16), relative to the plane being shown (963C)."""
    if off | seg == 0:
        m.call(0x4B381, 0x9A14)
    o = lin(off, seg)
    if m.db(0x93E0) == 0 and m.db(SKIP):
        return
    if m.b(o) == 0 or m.b(o + 1) == 0 or (m.w(o + 6) | m.w(o + 8)) == 0 or m.db(SKIPPING):
        return
    x, y, a, s, fl = (m.w(o + k) for k in (0x2B, 0x2D, 0x31, 0x33, 0x35))
    if m.dw(PLANE_NOW) | m.dw(PLANE_NOW + 2):
        p = m.dfar(PLANE_NOW)
        x, y, a, s = x + m.w(p + 0x17), y + m.w(p + 0x19), a + m.w(p + 0x1D), s + m.w(p + 0x1F)
        fl ^= m.w(p + 0x21)
    a = m16(a)
    a = a - int(a / 360) * 360                          # (idiv : towards 0)
    if a < 0:
        a += 360
    s = m16(s)
    s = 0 if s < 0 else min(s, 0x4000)
    if fl & 1:
        if fl & 0x10:
            x = 0xA0 - x + 0xA0
        if fl & 0x20:
            y = 0x64 - y + 0x64
        fl &= 0xFFFE
    m.dsw(0x93B1, m.dw(0x93B1) + 1)
    m.dsw(0xCF74, 0)
    m.dsw(0xCF72, 0)
    kind = m.w(o + 4)
    if kind > 4:
        return
    draw = lambda frame: m.call(DF16, SCREEN, x, y, m.w(o + 6), m.w(o + 8), frame, a, s, fl)
    if kind == 4:
        if m.dw(0xB2) == 0:
            draw(m.w(o + 0xE) - m.w(o + 0x37))
        m.sw(o + 0xE, m.w(o + 0xE) + 1)
        m.dsw(0xCF74, m.w(o + 0x45))
        m.dsw(0xCF72, m.w(o + 0x43))
        m.call(0x4CC2C, off, seg)
        return
    if m.dw(0xB2) == 0:
        if kind in (0, 2):
            draw(m.w(o + 0xA))
            draw(m.w(o + 0xA) + m.w(o + 0xE) + 1)
        else:
            draw(m.w(o + 0xA) + m.w(o + 0xE))
    m.sb(o + 2, m.b(o + 2) + 1)


def plane_show(m, off, seg):
    """0x4c470 : a plane's sprites drawn (963C = the plane)."""
    if off | seg == 0:
        m.call(0x4B381, 0x9A18)
    o = lin(off, seg)
    if m.db(0x93E0) == 0 and m.db(SKIP):
        return
    if m.b(o) == 0 or m.b(o + 1) == 0 or m.db(SKIPPING):
        return
    m.dsw(PLANE_NOW + 2, seg)
    m.dsw(PLANE_NOW, off)
    i = 0
    while m16(m.w(o + 0xE)) > i:
        t = m.dfar(SPRITES) + 4 * m.b(m.far(o + 0x10) + i)
        m.call(0x4C24F, m.w(t), m.w(t + 2))
        i += 1


def sprite_run(m, off, seg):
    """0x4c9ee : a sprite's turn : its count down (+22) or its wait (+1C) ; else its script (the VM, kind 0), then its
    speeds added."""
    if off | seg == 0:
        m.call(0x4B381, 0x9A29)
    o = lin(off, seg)
    held = 0
    if m.w(o + 0x22):
        m.sw(o + 0x22, m.w(o + 0x22) - 1)
        held += 1
    if m.w(o + 0x1C):
        if m.db(SKIPPING) == 0 and m.db(SKIP) == 0 and waiting(m, o, 0x1C):
            held += 1
        else:
            m.sw(o + 0x1C, 0)
    if held & 0xFF:
        return
    keep = (m.dw(CUR_SPRITE), m.dw(CUR_SPRITE + 2))
    m.dsw(CUR_SPRITE + 2, seg)
    m.dsw(CUR_SPRITE, off)
    if sbyte(m.b(o + 3)) >= 0:
        m.call(0x4CAD4, 0, off, seg)
    m.call(0x4D320, 0, off + 0x18, seg)
    for sp, at in ((0x28, 0x2B), (0x29, 0x2D), (0x2A, 0x2F)):
        m.sw(o + at, m.w(o + at) + sbyte(m.b(o + sp)))
    m.dsw(CUR_SPRITE + 2, keep[1])
    m.dsw(CUR_SPRITE, keep[0])


def plane_run(m, show, off, seg):
    """0x4c8e1 : a plane's turn : its wait (+25) ; else its script (the VM, kind 1) ; show : its sprites' turns, then its
    speeds added. The level (950B) : the plane's (+23) meanwhile."""
    level = m.dw(LEVEL)
    keep = (m.dw(CUR_PLANE), m.dw(CUR_PLANE + 2))
    if off | seg == 0:
        m.call(0x4B381, 0x9A25)
    o = lin(off, seg)
    held = 0
    if m.w(o + 0x25):
        if m.db(SKIPPING) == 0 and m.db(SKIP) == 0 and waiting(m, o, 0x25):
            held = 1
        else:
            m.sw(o + 0x25, 0)
    m.dsw(CUR_PLANE + 2, seg)
    m.dsw(CUR_PLANE, off)
    m.dsw(LEVEL, m.w(o + 0x23))
    if not held:
        m.call(0x4D320, 1, off + 6, seg)
    if show & 0xFF:
        i = 0
        while m16(m.w(o + 0xE)) > i:
            n = m.b(m.far(o + 0x10) + i)
            t = m.dfar(SPRITES) + 4 * n
            m.call(0x4C9EE, m.w(t), m.w(t + 2))
            i += 1
        for sp, at in ((0x14, 0x17), (0x15, 0x19), (0x16, 0x1B)):
            m.sw(o + at, m.w(o + at) + sbyte(m.b(o + sp)))
    m.dsw(CUR_PLANE + 2, keep[1])
    m.dsw(CUR_PLANE, keep[0])
    m.dsw(LEVEL, level)


FUNCS = {0x4C24F: sprite_show, 0x4C470: plane_show, 0x4C9EE: sprite_run, 0x4C8E1: plane_run}


COPY = 0xDEE6                                           # (far pointer) a window copied to another : (to, from) descriptors
MEMCPY = 0x504A                                         # (far) copy : (from off, from seg, to off, to seg), cx bytes
NEXT = 0xCE04                                           # long : the clock at the next image
RATE = 0x9407
TEXT_ON = 0x950D                                        # the subtitle window to show at the next image


def clock_at(m, lo_at, hi_at):
    """The clock (D132 then D130, both read) not before the long at lo_at / hi_at (DS) ; False : still before."""
    hi = m16(m.clock_word(CLOCK + 2))
    lo = m.clock_word(CLOCK)
    if hi != m16(m.dw(hi_at)):
        return hi > m16(m.dw(hi_at))
    return lo >= m.dw(lo_at)


def wait_next(m):
    """Waits for the next image's time (NEXT), or a key skipping."""
    while not m.db(SKIP):
        if m.clock_reads is not None and not m.clock_reads:
            raise RuntimeError("the wait : the original's clock reads all used")
        if clock_at(m, NEXT, NEXT + 2):
            return


def frame_bp(m):
    """bp of the function being modelled : its entry sp - 2 (m.sp : DS offset of sp at the entry, the return on top)."""
    return (m.sp - 2) & M16


def image_show(m, dst, src):
    """0x4b3ea : the image of the window shown : palette (0x4b4aa), the window copied to the screen (COPY), 0x4b3ab ;
    only in the scene modes (93D6 13h or 0Dh) ; 9639 : a recording of the images (a debug)."""
    if m.db(0x93D6) not in (0x13, 0x0D):
        return
    bp = frame_bp(m)
    if m.db(0x9639):
        loc = bp - 0x10
        m.call(MEMCPY, 0xBD56, m.ds >> 4, loc, m.ds >> 4)
        m.sw(m.ds + bp - 6, 0x17)
        m.call(MEMCPY, 0xCEE0, m.ds >> 4, 0xCF1E, m.ds >> 4)
        m.dsw(0xCF1E, loc)
        m.dsb(0xCF2E, 0)
        m.dsw(0xCF22, 0)
        m.dsw(0xCF20, 0)
        m.call(0x158B0, 0xCF1E)
        n = m.dw(0x963A)
        m.dsw(0x963A, n + 1)
        hi = m.clock_word(CLOCK + 2)
        lo = m.clock_word(CLOCK)
        m.call(0x15C07, 0x9819, m.ds >> 4, 0, 0, n, m.dw(RATE), m.dw(0x93B1), sbyte(m.db(0xCE3E)), lo, hi)
    if m.dw(0xB2) == 0:
        m.call(0x4B4AA, 1, 0x100, 0)
        m.call(COPY, src, dst)
        m.call(0x4B3AB)
    m.call(0x158B0, 0xCEE0)


def text_window(m):
    """0x4c517 : the subtitle (950D) : CF0E's descriptor copied, its first line centred for the font (A83A : its height
    at +4) ; the text drawn (0x4c4ed) ; the copy put on the screen's window CF5E."""
    if m.db(TEXT_ON) == 0:
        return
    bp = frame_bp(m)
    loc = (bp - 0x12) & M16
    m.call(MEMCPY, 0xCF0E, m.ds >> 4, loc, m.ds >> 4)
    h = (m.dw(0xCF18) - m.dw(0xCF14) + 1) & M16
    m.sw(m.ds + bp - 2, h)
    f = m.dw(0xA83A)
    v = m16(h - m.dw(f + 4))
    m.sw(m.ds + bp - 0xC, int(v / 4) + m.dw(0xCF14))
    m.call(0x4C4ED, 0xCF0E, m.db(f + 0xB))
    m.call(COPY, 0xCF5E, loc)
    m.dsb(TEXT_ON, 0)


def sequence_run(m, show, toff, tseg, off, seg):
    """0x4c704 : a sequence played (its script : the VM, kind 2, once an image) ; show : its planes' turns and their
    drawing, the image shown (palette, window, subtitle), the next image's time ; its text (toff:tseg) set up first."""
    level = m.dw(LEVEL)
    keep = (m.dw(0x93FD), m.dw(0x93FF))
    if off | seg == 0:
        m.call(0x4B381, 0x9A1C)
    o = lin(off, seg)
    m.dsw(LEVEL, m.w(o + 0x1D))
    m.dsw(0x93FF, seg)
    m.dsw(0x93FD, off)
    m.dsb(0xCE3E, 0)
    started = 0
    while True:
        if not started and toff | tseg:
            started = 1
            m.call(0x4C57B)
            m.call(0x4C5B1, toff, tseg, m.dw(0xCED2), m.ds >> 4)
            if m.call(0x4AF91)[0] & 0xFF == 0:
                m.call(0x15C76, 0x9A20, m.ds >> 4, m.dw(0xCED2))
            m.dsw(0x9510, m.ds >> 4)
            m.dsw(0x950E, m.dw(0xCED2))
            m.dsb(TEXT_ON, 1)
        wait_next(m)
        m.dsw(0xB2, 0)
        more = m.call(0x4D320, 2, off + 0xF, seg)[0] & 0xFF
        m.dsw(0x93FF, seg)
        m.dsw(0x93FD, off)
        if show & 0xFF == 0:
            more = 0
        elif more == 0 or m.w(o + 1) == 0 or m.db(0xCE3E):
            m.dsb(0xCE3E, 0)
        else:
            i = 0
            while m16(m.w(o + 1)) > i:
                t = m.dfar(PLANES) + 4 * m.b(m.far(o + 3) + i)
                m.call(0x4C8E1, 1, m.w(t), m.w(t + 2))
                i += 1
            i = 0
            while m16(m.w(o + 1)) > i:
                t = m.dfar(PLANES) + 4 * m.b(m.far(o + 3) + i)
                m.call(0x4C470, m.w(t), m.w(t + 2))
                i += 1
            if not (m.db(SKIP) or m.db(SKIPPING)):
                m.call(0x4B4AA, 1, 0x100, 0)
                m.call(0x4B3EA, 0xCE08, 0xB3F8)
                m.call(0x4C517)
                if m.dw(RATE):
                    hi = m.clock_word(CLOCK + 2)
                    v = (m.clock_word(CLOCK) | hi << 16) + m.dw(RATE)
                    m.dsw(NEXT + 2, v >> 16)
                    m.dsw(NEXT, v)
        if not more:
            break
    m.dsw(0x93FF, keep[1])
    m.dsw(0x93FD, keep[0])
    m.dsw(LEVEL, level)


def vm_run(m, kind, off, seg):
    """0x4d320 : the script of an object (kind 0 a sprite, 1 a plane, 2 a sequence, 3 a scene ; its ip kept at off:seg)
    run (scenevm.step) till a yield : its value (al). The frame : bp-2/-4 the ip, -0B and -0C 1, the stack empty (bp-1C) ;
    no ip : an error ; no current sprite, plane or sequence : the first of its file's table (0x4b300) ; the head (0x4d408)
    before the first op."""
    import scenevm as vm
    bp = m.ds + frame_bp(m)
    p = lin(off, seg)
    m.sw(bp - 2, m.w(p + 2))
    m.sw(bp - 4, m.w(p))
    m.sb(bp - 0xB, 1)
    m.sb(bp - 0xC, 1)
    m.sw(bp - 0xE, (bp - 0x1C - m.ds) & M16)
    if m.w(bp - 4) | m.w(bp - 2) == 0:
        raise vm.NotModelled("4d320 : no script (an error)")
    for k in range(3):
        if m.dw(vm.OBJ[k]) | m.dw(vm.OBJ[k] + 2) == 0:
            f = vm.files(m, vm.LISTS[k][0])
            a = m.dfar(vm.LISTS[k][1]) + 4 * m.w(m.far(f + 0x26))
            m.dsw(vm.OBJ[k], m.w(a))
            m.dsw(vm.OBJ[k] + 2, m.w(a + 2))
    r = vm.head(vm.Frame(m, bp))
    if r is not None:
        return int(r)
    while True:
        r = vm.step(m, bp)
        if r is not None:
            return r


vm_run.returns = 0xFF
FUNCS.update({0x4C704: sequence_run, 0x4B3EA: image_show, 0x4C517: text_window, 0x4D320: vm_run})


# --- TM.DRV (block 0) : windows. A descriptor (near, DS) : the buffer's segment, its table of lines (near, offsets in the
# buffer), x0, y0, x1, y1 (included).

def desc(m, d):
    """(buffer linear, table linear, x0, y0, x1, y1)."""
    return ((m.dw(d) << 4) & 0xFFFFF, m.ds + m.dw(d + 2), *(m16(m.dw(d + 4 + 2 * k)) for k in range(4)))


def fill(m, d, colour):
    """TM.DRV 0x1930 (DEEA) : the descriptor's box filled with a colour."""
    buf, tab, x0, y0, x1, y1 = desc(m, d)
    for y in range(y0, y1 + 1):
        row = buf + (m.w(tab + 2 * y) + x0 & M16)
        for x in range(x1 - x0 + 1):
            m.sb(row + x, colour)


def copy(m, src, dst):
    """TM.DRV 0x1990 (DEE6) : from the source's corner (x0, y0) to the destination's, the smaller width and height."""
    sb, st, sx0, sy0, sx1, sy1 = desc(m, src)
    db, dt, dx0, dy0, dx1, dy1 = desc(m, dst)
    w = min((sx1 - sx0 + 1) & M16, (dx1 - dx0 + 1) & M16)
    h = min((sy1 - sy0 + 1) & M16, (dy1 - dy0 + 1) & M16)
    for k in range(h):
        s = sb + ((m.w(st + 2 * (sy0 + k)) + sx0) & M16)
        t = db + ((m.w(dt + 2 * (dy0 + k)) + dx0) & M16)
        line = [m.b(s + x) for x in range(w)]
        for x, v in enumerate(line):
            m.sb(t + x, v)


# --- the engine's helpers (2026-12-20) ---------------------------------------------------------------------------------
TEXT_CTX = 0xA83A                                       # (near) the text context : +0 its window, +2 x, +4 y, +6 font (far),
                                                        # +A colour, +B background, +C its format buffer, +10 the mode
FILL = 0xDEEA                                           # (far pointer) a window filled : (descriptor, colour)


def text_context(m, ctx):
    """0x158b0 : the text context A83A = ctx (returned)."""
    m.dsw(TEXT_CTX, ctx)
    return ctx


text_context.returns = 0xFFFF


def text_fill(m, d, colour):
    """0x4c4ed : the window d filled (FILL) with the colour (the byte ; mode 0Dh : through the table 9409)."""
    c = colour & 0xFF
    if m.db(0x93D6) == 0x0D:
        c = m.db(0x9409 + c)
    m.call(FILL, d, c)


def text_reset(m):
    """0x4c57b : the context's window filled with its background (0x4c4ed), its x, y back to the window's x0, y0."""
    ctx = m.dw(TEXT_CTX)
    m.call(0x4C4ED, m.dw(ctx), LowByte(m.db(ctx + 0xB)))
    d = m.dw(ctx)
    m.dsw(ctx + 2, m.dw(d + 4))
    m.dsw(ctx + 4, m.dw(d + 6))


def text_expand(m, soff, sseg, doff, dseg):
    """0x4c5b1 : the string soff:sseg copied to doff:dseg (100h bytes cleared first) ; '@' : the number CEDA ; 85h, 86h, 89h : the
    strings 9658, 9640, 9670 ; 87h, 88h : the numbers of the gameflow +6C, +6E (CF3A) ; 8Ah and above : a byte skipped."""
    if doff | dseg == 0:
        return
    m.call(0x586D0, 0, 0x100, doff, dseg)               # (memset : 100h bytes 0)
    bp = frame_bp(m)
    buf = (bp - 0x16) & M16

    def put(s, doff):                                   # (0x58710 : copied with its 0 ; the end, at the 0)
        for k, ch in enumerate(s + b"\0"):
            m.sb(lin((doff + k) & M16, dseg), ch)
        return (doff + len(s)) & M16

    def number(v):                                      # (itoa 0x38d5, base 10 : signed, into the locals bp-16h)
        s = str(m16(v)).encode()
        for k, ch in enumerate(s + b"\0"):
            m.sb(m.ds + ((buf + k) & M16), ch)
        return s

    while True:
        c = m.b(lin(soff, sseg))
        soff = (soff + 1) & M16
        m.sw(m.ds + ((m.sp + 4) & M16), soff)          # (its argument incremented in place)
        if c == 0:
            return
        if c == 0x40:
            doff = put(number(m.dw(0xCEDA)), doff)
        elif c < 0x85:
            m.sb(lin(doff, dseg), c)
            doff = (doff + 1) & M16
        elif c - 0x85 > 4:
            doff = (doff + 1) & M16
        elif c in (0x85, 0x86, 0x89):
            a = {0x85: 0x9658, 0x86: 0x9640, 0x89: 0x9670}[c]
            s = bytearray()
            while m.db(a + len(s)):
                s.append(m.db(a + len(s)))
            doff = put(bytes(s), doff)
        else:
            doff = put(number(m.w(m.dfar(0xCF3A) + (0x6C if c == 0x87 else 0x6E))), doff)


def shown_reset(m):
    """0x4b3ab : every sprite's drawn count (+2) 0 ; 93B1 (the drawings) 0."""
    for i in range(0x80):
        a = m.dfar(SPRITES) + 4 * i
        if m.w(a) | m.w(a + 2):
            m.sb(m.far(a) + 2, 0)
    m.dsw(0x93B1, 0)


def voices_on(m):
    """0x4af91 : 1 if a voice is playing (one of the 8 far pointers CF3E not null)."""
    return int(any(m.dw(0xCF3E + 4 * i) | m.dw(0xCF40 + 4 * i) for i in range(8)))


voices_on.returns = 0xFF


def palette_check(m, free):
    """0x4b4aa : the resource at CF72 (if any) : a FORM "PAL " (0x50668) whose first chunk is CMAP of 256 x 3 bytes, else the
    fatal message 984B ; free (its byte) : the resource freed (0x50550). The palette is not set here."""
    if m.dw(0xCF72) | m.dw(0xCF74) == 0:
        return
    bp = frame_bp(m)
    ax, dx = m.call(0x50668, (bp - 4) & M16, 0xCF72)
    if (dx, ax) == (0x204C, 0x4150):
        bad = True
        a = m.dfar(0xCF72)
        m.dsw(0xCF72, m.dw(0xCF72) + 4)
        if m.w(a + 2) == 0x5041 and m.w(a) == 0x4D43:
            b = m.dfar(0xCF72)
            raw = bytes(m.b(b + k) for k in range(4))
            m.dsw(0xCF72, m.dw(0xCF72) + 4)
            size = int.from_bytes(raw, "big")          # (0x505aa : the long's bytes reversed, in the locals bp-8)
            for k, v in enumerate(raw[::-1]):
                m.sb(m.ds + ((bp - 8 + k) & M16), v)
            q = (size - (1 << 32) if size & 0x80000000 else size)
            q = int(q / 3)
            bad = q != 0x100
        if bad:
            m.call(0x4B381, 0x984B)
    if free & 0xFF:
        m.call(0x50550, 0xCF72, m.ds >> 4)


def kind_run(m, already, off, seg):
    """0x4cad4 : already 0 : the sprite's kind handler (its byte +3 : the far pointer 93DC + 4 x it) called (off, seg) ; its
    result. Else already."""
    if already:
        return already
    ax, dx = m.call(0x93DC, off, seg)                   # (an indirect far call through a local : the table's address)
    return ax


kind_run.returns = 0xFFFF
FUNCS.update({0x158B0: text_context, 0x4C4ED: text_fill, 0x4C57B: text_reset, 0x4C5B1: text_expand, 0x4B3AB: shown_reset,
              0x4AF91: voices_on, 0x4B4AA: palette_check, 0x4CAD4: kind_run})
