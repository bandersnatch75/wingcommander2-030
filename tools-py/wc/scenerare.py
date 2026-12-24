#!/usr/bin/env python3
# The scenes' functions called now and then (docs/analysis.md, "The scenes' rare functions") : the music's list (0x4b7fc, 0x4b9be,
# 0x4bb30), the films (kind 4 : 0x4cb1a, 0x4cc2c, 0x4cb80), a text at x, y (0x4afb7), the windows made and freed (0x4d09b, 0x4d0bb ;
# 0x15f10, 0x161d5), a scene run (0x4c023, 0x4bd44), a level's end (0x51a7c and its own), the first level's start (0x4bbbc), and small ones.
# Each function takes the original's arguments (words) and works on a scenevm.Mem. The log (9512) : never there (the flag 93A3).
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sceneheap as heap
import scenesay as say
from scenevm import CLOCK, LEVEL, M16, NotModelled, SKIP, SKIPPING, DONE, entry, files2_ptr, m16

LOG = 0x9512
MODE = 0xA488                                           # the screen's mode : 13h (320 x 200, 256 colours)
HEAD = 0x93C2                                           # the music's list (far)


def far_at(m, a):
    """The far pointer at a (linear) -> (offset, segment)."""
    return m.w(a), m.w(a + 2)


def set_far(m, a, p):
    m.sw(a + 2, p[1])
    m.sw(a, p[0])


def there(m, p):
    """0x4accc : a far pointer that holds something (DS:0 : nothing)."""
    return bool(p[0] | p[1]) and not (p[1] == m.ds >> 4 and p[0] == 0)


def no_log(m):
    if m.dw(LOG):
        raise NotModelled("the log (9512)")


# --- the pieces of music : a list, +0 the piece (byte), +1 its data (far), +5 the one before, +9 the next ; head : 93C2, the last loaded
def music_load(m, n, head):
    """0x4b7fc : piece n read (0x4ff76, mode 2) into the list, unless it is there. Only with a card and expanded memory."""
    if m.dw(0xA52C) not in (1, 2) or m.dw(heap.EMS) == 0 or head == 0:
        return
    first = p = far_at(m, m.ds + head)

    def made(fatal):
        q = m.call(0x1CD9, 1, 0xD)[0]
        if q == 0:
            m.call(0x4B381, fatal)
        else:
            no_log(m)
        return q

    def read(q):
        m.dsb(q, n)
        set_far(m, m.ds + q + 1, m.call(0x4FF76, 2, n, *files2_ptr(m, 0x9D3E)))

    if not there(m, p):
        q = made(0x987E)
        read(q)
        set_far(m, m.ds + head, (q, m.ds >> 4))
        return
    while there(m, far_at(m, heap.linear(*p) + 9)):
        p = far_at(m, heap.linear(*p) + 9)
    while True:
        before = far_at(m, heap.linear(*p) + 5)
        if m.b(heap.linear(*p)) == n:
            return
        if not there(m, before):
            break
        p = before
    q = made(0x98B5)
    if q == 0:
        return
    set_far(m, heap.linear(*p) + 5, (q, m.ds >> 4))
    set_far(m, m.ds + head, (q, m.ds >> 4))
    set_far(m, m.ds + q + 9, p)
    read(q)


def music_free(m, n, head):
    """0x4b9be : piece n out of the list (FFh : all)."""
    p = far_at(m, m.ds + head)
    if m.dw(0xA52C) not in (1, 2) or not there(m, p):
        return
    while there(m, far_at(m, heap.linear(*p) + 5)):
        p = far_at(m, heap.linear(*p) + 5)
    set_far(m, m.ds + head, p)
    while there(m, p):
        a = heap.linear(*p)
        nxt = far_at(m, a + 9)
        if m.b(a) == n or n == 0xFF:
            if there(m, nxt):
                set_far(m, heap.linear(*nxt) + 5, far_at(m, a + 5))
            if there(m, far_at(m, a + 5)):
                set_far(m, m.far(a + 5) + 9, nxt)
            if far_at(m, m.ds + head) == p:
                set_far(m, m.ds + head, nxt)
            m.call(0x5024D, m.b(a), *files2_ptr(m, 0x9D3E))
            m.call(0x508D, p[0])
            no_log(m)
            if n != 0xFF:
                return
        p = nxt


def music_find(m, n):
    """0x4bb30 : the data of piece n (far), 0 : not in the list."""
    p = far_at(m, m.ds + HEAD)
    if not there(m, p):
        return 0
    while there(m, far_at(m, heap.linear(*p) + 5)):
        p = far_at(m, heap.linear(*p) + 5)
    while there(m, p):
        a = heap.linear(*p)
        if m.b(a) == n:
            return m.w(a + 1) | m.w(a + 3) << 16
        p = far_at(m, a + 9)
    return 0


music_find.returns = 0xFFFFFFFF


# --- the films : a sprite of kind 4 : 15 blocks of a file in memory (CE58 + 8 k), read again when they are over ------------------------
FILMS = 0xCE58


def film_frames(m, off, seg):
    """0x58190 : the images of a block (its first offset / 4 - 1)."""
    return (m.w(heap.linear(off, seg) + 4) >> 2) - 1 & M16


def film_start(m, off, seg, n, rec_off, rec_seg):
    """0x4cb1a : sprite off:seg plays film n of the record : +3B its file's name, +3F its first block ; 0x4cc2c."""
    a, rec = heap.linear(off, seg), heap.linear(rec_off, rec_seg)

    def byte(k):
        return m.b(heap.linear(m.w(rec + k) + n & M16, m.w(rec + k + 2)))

    set_far(m, a + 0x3B, heap.image_name(m, byte(4), rec_off, rec_seg))
    m.sw(a + 0x3F, byte(8))
    for k in (0x37, 0x39, 0xE):
        m.sw(a + k, 0)
    m.sw(a + 0x41, m.dw(0x93D8))
    m.call(0x4CC2C, off, seg)


def film_next(m, off, seg):
    """0x4cc2c : the sprite's image +E past its block's last (+39) : the next block (+6 ; +37 its first image) ; past the film's (+C) : the end."""
    a, ds = heap.linear(off, seg), m.ds >> 4
    name, local = m.sp - 0x4A & M16, m.sp - 6 & M16      # (its locals)
    m.sw(a + 0x45, 0)
    m.sw(a + 0x43, 0)
    if m16(m.w(a + 0xE)) < m16(m.w(a + 0x39)):
        return
    if m16(m.w(a + 0xE)) >= m16(m.w(a + 0xC)):
        m.sb(a, 0)
        m.call(0x4CB80)
        set_far(m, a + 6, (0, 0))
        return
    if m.w(a + 0xE):
        m.call(0xDEE6, 0xB3F8, 0xCE08)
    src, k = m.far(a + 0x3B), 0
    while True:
        m.dsb(name + k, m.b(src + k))
        if not m.b(src + k):
            break
        k += 1
    if m.db(0x93D6) == 0xD:
        raise NotModelled("4febb : EGA")

    def slot(i):
        return far_at(m, m.ds + FILMS + 8 * i)

    p = far_at(m, a + 6)
    set_far(m, m.ds + local, p)
    if p != (0, 0) and p in [slot(i) for i in range(15)]:
        m.call(0x50550, local, ds)
    again = True
    while again:
        if slot(0) == (0, 0):
            set_far(m, a + 6, (0, 0))
            for i in range(15):
                set_far(m, m.ds + FILMS + 8 * i + 4, (0, 0))
                r = m.call(0x1361A, 0, 0, 0xC, 0, 0, m.w(a + 0x3F) + i, name, ds)
                set_far(m, m.ds + FILMS + 8 * i, r)
                if r == (0, 0):
                    if i == 0:
                        m.call(0x263C, 0x9A2D, name, m.w(a + 0x3F))
                        m.call(0x4B28A)
                        m.sw(a + 0x39, 0)
                        m.sw(a + 0xE, m.w(a + 0xC))
                    break
                no_log(m)
            again = False
        if slot(0) == (0, 0):
            continue                                    # (the first block there already is never 0 here : no endless loop)
        i = 0
        if far_at(m, a + 6) != (0, 0):
            while i < 15:
                i += 1
                if slot(i - 1) == far_at(m, a + 6):
                    break
        if slot(i) != (0, 0):                           # (i = 15 : CED0, CED2 : the original reads past its table)
            set_far(m, a + 6, slot(i))
            m.sw(a + 0x45, 0)
            m.sw(a + 0x43, 0)
            set_far(m, m.ds + FILMS + 8 * i + 4, (0, 0))
            m.sw(a + 0x37, m.w(a + 0xE))
            m.sw(a + 0x39, m.w(a + 0xE) + film_frames(m, *far_at(m, a + 6)))
            m.sw(a + 0x3F, m.w(a + 0x3F) + 1)
            again = False
        else:
            for k in range(i):
                m.call(0x50550, FILMS + 8 * k, ds)
            set_far(m, a + 6, (0, 0))
    m.call(0xDEE6, 0xCE08, 0xB3F8)


def films_free(m):
    """0x4cb80 : the films' blocks freed, the sprites that had one : off, without images."""
    for i in range(15):
        p = far_at(m, m.ds + FILMS + 8 * i)
        if p == (0, 0):
            continue
        for k in range(0x80):
            t = far_at(m, m.dfar(0x93C6) + 4 * k)
            a = heap.linear(*t)
            if t != (0, 0) and m.w(a + 4) == 4 and far_at(m, a + 6) == p:
                set_far(m, a + 6, (0, 0))
                m.sb(a, 0)
                break
    for i in range(15):
        m.call(0x50550, FILMS + 8 * i, m.ds >> 4)
        m.call(0x50550, FILMS + 8 * i + 4, m.ds >> 4)


# --- a text, a scene ------------------------------------------------------------------------------------------------------
WINDOWS = (0xCE08, 0xB3F8, 0xCF0E, 0xCF5E, 0xBD56)


def copy_near(m, src, dst, n):
    """0x504a (cx = n)."""
    for k, v in enumerate([m.db(src + k) for k in range(n)]):
        m.dsb(dst + k, v)


def text_at(m, x, y, k, text):
    """0x4afb7 : a string at x, y (-1 : where the text is) in window k, with the texts' font and colours : a context at CE40, 0x15c76 (unless a
    line is being said and it is its own) ; the clip 9631 (if 9630) for this one."""
    copy_near(m, 0xCEE0, 0xCE40, 0x11)
    if k <= 4:
        m.dsw(0xCE40, WINDOWS[k])
    m.call(0x158B0, 0xCE40)
    w = m.dw(0xCE40)
    box = [m.db(w + 4 + i) for i in range(8)]
    if m.db(0x9630):
        for i, f in enumerate((max, max, min, min)):
            v = f(m16(m.dw(0x9631 + 2 * i)), m16(m.dw(m.dw(0xCE40) + 4 + 2 * i)))
            m.dsw(m.dw(0xCE40) + 4 + 2 * i, v)
    ctx = m.dw(0xA83A)
    for i, v in enumerate((x, y)):
        if m.db(0xA866) or m16(v) > -1:
            m.dsw(ctx + 2 + 2 * i, m.dw(m.dw(ctx) + 4 + 2 * i) + v)
    if m.call(0x4AF91)[0] & 0xFF == 0 or m.dw(0xCEDE) == text & M16:
        m.call(0x15C76, 0x97D6, m.ds >> 4, text)
    m.dsb(0x950D, 1)
    m.call(0x158B0, 0xCEE0)
    w = m.dw(0xCE40)
    for i, v in enumerate(box):
        m.dsb(w + 4 + i, v)
    m.dsb(0x9630, 0)


def windows_ready(m):
    """0x4bd44 : the picture's window and the text's context, the first time."""
    if m.dw(0xCE08) == 0:
        copy_near(m, 0xBD56, 0xCF0E, 0x10)
        copy_near(m, 0xCF0E, 0xCE08, 0x10)
    if m.dw(0xCEE0) == 0:
        m.dsw(0xCEE0, 0xCF5E)
        m.dsw(0xCEEC, 0xB238)
        m.dsb(0xCEEA, 0xF)
        m.dsb(0xCEEB, 0)
        m.dsb(0xCEF0, 2)
        m.call(0x158B0, 0xCEE0)


def scene_run(m, off, seg):
    """0x4c023 : a scene's script run (0x4d320, kind 3) at its level ; the level, the current sprite and plane back after it."""
    level, kept = m.dw(LEVEL), [m.dw(a) for a in (0x93F5, 0x93F7, 0x93F9, 0x93FB)]
    if off | seg == 0:
        m.call(0x4B381, 0x9A10)
    m.call(0x4BD44)
    m.dsw(LEVEL, m.w(heap.linear(off, seg) + 0x17))
    if not (m.db(SKIP) or m.db(SKIPPING)):
        hi = m.clock_word(CLOCK + 2)
        t = (hi << 16 | m.clock_word(CLOCK)) + m.dw(0x9407)
        m.dsw(0xCE06, t >> 16)
        m.dsw(0xCE04, t)
    if m.db(DONE) == 0:
        m.call(0x4D320, 3, off + 0xF, seg)
    for a, v in zip((0x93F5, 0x93F7, 0x93F9, 0x93FB), kept):
        m.dsw(a, v)
    m.dsw(LEVEL, level)


# --- the windows : a descriptor (DS) : +0 the pixels' segment, +2 the table of the lines (near), +4 the box, +C the block (far) -----------
def window_make(m, flags, colour, d):
    """0x15f10 : the pixels (0x18351) and the lines' table (malloc) of the box, filled with a colour (-1 : not). 0 : no memory."""
    if m.dw(MODE) != 0x13:
        raise NotModelled("15f10 : another mode")
    x0, y0, x1, y1 = (m.dw(d + 4 + 2 * k) for k in range(4))
    h, w = y1 - y0 + 1 & M16, x1 - x0 + 1 & M16
    p = heap.alloc(m, w * h & M16, w * h >> 16, flags + 2 & M16)
    m.dsw(d + 0xE, p >> 16)
    m.dsw(d + 0xC, p)
    if p == 0:
        return 0
    m.dsw(d, p >> 16)
    t = say.malloc(m, 2 * h + 2 * y0 & M16)
    m.dsw(d + 2, t)
    if t == 0:
        return 0
    at = p & M16
    for k in range(h):
        m.dsw(t + 2 * k + 2 * y0 & M16, at - x0)
        at = at + w & M16
    if colour & M16 != M16:
        m.call(0xDEEA, d, colour)
    return 1


window_make.returns = M16


def window_end(m, d):
    """0x161d5 : the lines' table and the pixels freed."""
    if m.dw(MODE) != 0x13:
        raise NotModelled("161d5 : another mode")
    p = m.dw(d + 0xC), m.dw(d + 0xE)
    if m.dw(d + 2):
        say.near_free(m, m.dw(d + 2))
        m.dsw(d + 2, 0)
    heap.give(m, *p)
    for k in (0, 0xE, 0xC):
        m.dsw(d + k, 0)


def window_new(m, d, colour, flags):
    """0x4d09b : 0x15f10, or the fatal message."""
    if m.call(0x15F10, flags, colour, d)[0] == 0:
        m.call(0x4B381, 0x9AB3)


def window_free(m, d):
    """0x4d0bb : 0x161d5 if there is one (its count never 0 : the screen's too)."""
    if m.dw(d):
        m.call(0x161D5, d)
        m.dsw(d, 0)


# --- the levels ---------------------------------------------------------------------------------------------------------------
KINDS = {0x9D0E: (0x93C6, 0x80, 0x47, (0x24,)), 0x9D12: (0x93CA, 0x40, 0x23, (0xA, 0x10)),   # list : the table of its objects, their number,
         0x9D16: (0x93CE, 0x100, 0x1D, (0x13, 3)), 0x9D1A: (0x93D2, 0x20, 0x17, (0x13, 3))}     #  where their level is, what they have
TAGS = {0x9D0E: (0x5053, 0x5452), 0x9D12: (0x4C50, 0x454E), 0x9D16: (0x4553, 0x5551), 0x9D1A: (0x4353, 0x454E)}


def record_parts_free(m, off, seg):
    """0x51617 : the eight tables of a kind's record."""
    for k in (2, 6, 0xC, 0x10, 0x18, 0x1C, 0x22, 0x26):
        m.call(0x50550, off + k, seg)
    return 1


record_parts_free.returns = 0xFF


def kind_free(m, lo, hi, head, level):
    """0x51706 : the first record of a kind, if it is the level's : its tables, its objects, itself."""
    p = far_at(m, m.ds + head)
    a = heap.linear(*p)
    if m.w(a + 0x2C) != level:
        return
    m.call(0x51617, *p)
    k = next((h for h, t in TAGS.items() if t == (lo, hi)), None)
    if k:
        table, count, at, parts = KINDS[k]
        for i in range(count):
            o, s = far_at(m, m.dfar(table) + 4 * i)
            if m.w(heap.linear(o, s) + at) == level:
                for b in parts:
                    m.call(0x50550, o + b, s)
                m.call(0x50550, m.dw(table) + 4 * i, m.dw(table + 2))
    set_far(m, m.ds + head, far_at(m, a + 0x2E))
    heap.give(m, *p)


def resources_free(m, head, level):
    """0x519c0 : the first record of a resource, if it is the level's : its images, their table, itself."""
    p = far_at(m, m.ds + head)
    a = heap.linear(*p)
    if m.w(a) != level:
        return
    for k in range(m.w(a + 2) - 1, -1, -1):
        m.call(0x5024D, k, *p)
    m.call(0x50550, p[0] + 0x10, p[1])
    set_far(m, m.ds + head, far_at(m, a + 0x14))
    heap.give(m, *p)


def texts_free(m, head, level):
    """0x51a2c : the same for the texts."""
    p = far_at(m, m.ds + head)
    a = heap.linear(*p)
    if m.w(a) != level:
        return
    m.call(0x50550, p[0] + 2, p[1])
    set_far(m, m.ds + head, far_at(m, a + 6))
    heap.give(m, *p)


def level_end(m, level):
    """0x51a7c : all that a level has (the first : its music stays)."""
    for h in (0x9D0E, 0x9D12, 0x9D16, 0x9D1A):
        m.call(0x51706, *TAGS[h], h, level)
    if level:
        m.call(0x519C0, 0x9D3E, level)
    for h in (0x9D3A, 0x9D22, 0x9D26, 0x9D2A, 0x9D2E, 0x9D32, 0x9D36):
        m.call(0x519C0, h, level)
    m.call(0x51A2C, 0x9D1E, level)


def first_level(m):
    """0x4bbbc : before the first scene file (9509 0) : the tables of the objects, the texts' buffers."""
    if m.dw(0x9509):
        return
    if m.db(0x93A3) and m.dw(say.SPEECH_ON) == 0:
        raise NotModelled("4bbbc : the log opened")
    m.dsb(0x93E0, 0)
    m.dsb(0x93A2, 1)
    m.call(0x4ADB6)
    m.dsb(0x93A2, 0)
    m.call(0x399C3)
    m.dsw(0x9405, 0)
    m.dsw(0x9407, 0)
    for f, a in ((0x18174, 0xCDFA), (0x18201, 0xCE54)):
        set_far(m, m.ds + a, m.call(f))
    m.dsb(0xCE3F, 0)
    for a, name, n in ((0x93C6, 0x98DE, 0x80), (0x93CA, 0x98F8, 0x40), (0x93CE, 0x9911, 0x100), (0x93D2, 0x992C, 0x20)):
        if m.dw(a) | m.dw(a + 2) == 0:
            set_far(m, m.ds + a, m.call(0x5081E, name, 0, 4, n, 0))
    for a, fatal in ((0xCED2, 0x9945), (0xCEDC, 0x996A)):
        if m.dw(a) == 0:
            m.call(0x4ADB6)
            m.dsw(a, m.call(0x1CD9, 0x100, 1)[0])
            if m.dw(a) == 0:
                m.call(0x4B381, fatal)
            no_log(m)


# --- the others ---------------------------------------------------------------------------------------------------------------
def pictures_put(m, y, unused):
    """0x4b161 : the pictures k of 93A5 whose B18E + 2 k is 1, at their places (0758 + 4 k), y lower (DED6 : a shape drawn)."""
    if m.dw(0x93A5) | m.dw(0x93A7) == 0:
        return
    for k in range(4):
        if m.dw(0xB18E + 2 * k) == 1:
            m.call(0xDED6, 0xB3F8, m.dw(0x758 + 4 * k), m.dw(0x75A + 4 * k) + y, m.dw(0x93A5), m.dw(0x93A7), k)


def pictures_load(m, unused):
    """0x4b135 : block 8 of the file named at C944 -> 93A5."""
    if m.dw(0x93A5) | m.dw(0x93A7) == 0:
        set_far(m, m.ds + 0x93A5, m.call(0x1361A, 0, 0, 0, 0, 0, 8, 0xC944, m.ds >> 4))


def bytes_out(m, v, off, seg, n):
    """0x4b341 : byte v out of a buffer of n : what follows it (to 15 bytes) copied to the buffer's start (as the original) -> the count."""
    a, i = heap.linear(off, seg), 0
    while i < m16(n):
        if m.b(a + i) == v & 0xFF:
            src = heap.linear(off + i + 1 & M16, seg)
            for k, x in enumerate([m.b(src + k) for k in range(0xF - i)]):
                m.sb(a + k, x)
            n = m16(n) - 1
        i += 1
    return n & M16


bytes_out.returns = M16


def sprite_copy(m, dst, src):
    """0x4c0ca : sprite dst takes the kind and images of sprite src (its own freed)."""
    s = heap.linear(*entry(m, 0, src & 0xFF)[:2])
    to = entry(m, 0, dst & 0xFF)[:2]
    m.call(0x501A5, *to)
    for k in (4, 8, 6, 0xA, 0xC, 0xE):
        m.sw(heap.linear(*to) + k, m.w(s + k))


def sprite_script(m, dst, src):
    """0x4c199 : sprite dst runs the script of sprite src, at the current level ; its own script and level kept (+10, +49)."""
    s = heap.linear(*entry(m, 0, src & 0xFF)[:2])
    d = heap.linear(*entry(m, 0, dst & 0xFF)[:2])
    m.sw(d + 0x49, m.w(d + 0x47))
    set_far(m, d + 0x10, far_at(m, d + 0x14))
    set_far(m, d + 0x18, far_at(m, s + 0x14))
    set_far(m, d + 0x14, far_at(m, s + 0x14))
    m.sw(d + 0x47, m.dw(LEVEL))


def font_free(m):
    """0x4cf5a : the texts' font freed, at its level (CED0)."""
    level = m.dw(LEVEL)
    m.dsw(LEVEL, m.dw(0xCED0))
    m.call(0x4CED1, m.dw(0xCEE6), m.dw(0xCEE8), m.dw(0x9D22), m.dw(0x9D24))
    m.dsw(0xCEE8, 0)
    m.dsw(0xCEE6, 0)
    m.dsw(LEVEL, level)


def lzw_buffer(m):
    """0x4aee4 : the LZW's work buffer (A524) : the hidden window's first line, if there is one."""
    o = s = 0
    if m.dw(0xB3F8) and m.db(0x93D6) == 0x13 and m.db(SKIPPING) == 0:
        s, o = m.dw(0xB3F8), m.dw(m.dw(0xB3FA))
        m.call(0x4ADB6)
        m.call(0x50550, 0x93AD, m.ds >> 4)
        no_log(m)
        m.call(0x4ADB6)
    m.dsw(0xA526, s)
    m.dsw(0xA524, o)


def heap_check(m):
    """0x4acf2 : the near heap walked, for the log only."""
    if m.db(0x93A2):
        no_log(m)


def memory_log(m):
    """0x4adb6 : the memory left, for the log only."""
    m.call(0x4ACF2)
    no_log(m)


FUNCS = {0x4B7FC: music_load, 0x4B9BE: music_free, 0x4BB30: music_find, 0x4CB1A: film_start, 0x4CC2C: film_next, 0x4CB80: films_free, 0x4AFB7: text_at,
         0x4BD44: windows_ready, 0x4C023: scene_run, 0x4D09B: window_new, 0x4D0BB: window_free, 0x51617: record_parts_free, 0x51706: kind_free,
         0x519C0: resources_free, 0x51A2C: texts_free, 0x51A7C: level_end, 0x4BBBC: first_level, 0x4B161: pictures_put, 0x4B135: pictures_load,
         0x4B341: bytes_out, 0x4C0CA: sprite_copy, 0x4C199: sprite_script, 0x4CF5A: font_free, 0x4AEE4: lzw_buffer, 0x4ACF2: heap_check, 0x4ADB6: memory_log}
NEAR = {0x15F10: window_make, 0x161D5: window_end}        # (resident code)
