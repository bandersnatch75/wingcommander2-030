#!/usr/bin/env python3
# The far heap of WC2.EXE, the blocks read from the player's files and the scenes' images (docs/analysis.md, "The scenes' images and
# their memory"). The heap : one area, linear, from DF50 (its size DF54) ; at its end a table of 8-byte records, DF58 the first, the
# heap's end after the last, in the order of the addresses : +0 the linear address, +4 the size (20 bits), +6 bits 4-7 of the high
# byte : 80 used, 10 aligned on 2, 20 on 16, 40 a mark (flag 10h). Each function takes the original's arguments (words) and works
# on a scenevm.Mem ; a far pointer returned : offset | segment << 16 ; what it calls and that is not here : asked (Mem.call).
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import container
from scenevm import M16, m16, LEVEL, NotModelled

BASE, SIZE, TABLE, READY, RESERVED = 0xDF50, 0xDF54, 0xDF58, 0xA92C, 0xA92E    # (longs ; words)
EMS, GUARD = 0xA92A, 0xA934                             # (EMS : another heap, none here ; GUARD : a far pointer no block may hold)
ERROR, RESULT = 0xA51A, 0xDD34                          # (files : the error, the block's far pointer)
M20 = 0xFFFFF


def dl(m, a):
    return m.dw(a) | m.dw(a + 2) << 16


def dsl(m, a, v):
    m.dsw(a, v)
    m.dsw(a + 2, v >> 16)


def ml(m, a):
    return m.w(a) | m.w(a + 2) << 16


def msl(m, a, v):
    m.sw(a, v)
    m.sw(a + 2, v >> 16)


def pointer(lin):
    """0x58850 : a linear address -> offset (0-15) | segment << 16."""
    return lin & 0xF | (lin >> 4 & M16) << 16


def linear(off, seg):
    return (seg * 16 + off) & M20


# --- the heap ---------------------------------------------------------------------------------------------------------------
def move(m, src, dst):
    for k in range(0, 8, 2):
        m.sw(dst + k, m.w(src + k))


def take(m, size, flags):
    """0x17c54 (from the low addresses), 0x178fb (flag 20h : from the high ones) : size (long), flags (1 : aligned on 2, 2 : on 16)."""
    if size == 0 or size & 0x80000000:
        return 0
    high = 0x8000
    if flags & 3 == 1:
        high, size = high | 0x1000, size + 1
    elif flags & 3 == 2:
        high, size = high | 0x2000, size + 15
    if flags & 0x10:
        high |= 0x4000
    end, top = dl(m, BASE) + dl(m, SIZE), bool(flags & 0x20)
    p, step, addr = (end - 8, -8, 0) if top else (dl(m, TABLE), 8, 0)
    while dl(m, TABLE) <= p if top else p < end:
        there = ml(m, p + 4) & M20
        if m.w(p + 6) & 0x8000 or size > there:
            p += step
            continue
        if size == there:
            m.sw(p + 6, m.w(p + 6) | high)
            addr = ml(m, p)
            break
        room = end - m16(m.dw(RESERVED)) * 8            # (a record more : the table may grow down to there)
        if room >= dl(m, TABLE):
            q = end - 8                                 # (the last block, just under the table, gives 8 bytes if it can)
            if not m.w(q + 6) & 0x8000 and ml(m, q) + (ml(m, q + 4) & M20) == dl(m, TABLE) and ml(m, q + 4) & M20 > 8:
                msl(m, q + 4, ml(m, q + 4) - 8)
                m.dsw(RESERVED, m.dw(RESERVED) + 1)
                room -= 8
        if room >= dl(m, TABLE):
            p += step
            continue
        dsl(m, TABLE, dl(m, TABLE) - 8)
        for q in range(dl(m, TABLE), p, 8):
            move(m, q + 8, q)
        p -= 8                                          # (the block split : its record twice, p and p + 8)
        if top:
            msl(m, p + 4, ml(m, p + 4) - size)
            rest = ml(m, p + 4)
            msl(m, p + 8, ml(m, p + 8) + (rest & 0xFFFFFF))
            m.sw(p + 14, (size >> 16) + high)
            m.sw(p + 12, size)
            addr = ml(m, p + 8)
        else:
            m.sw(p + 6, (size >> 16) + high)
            m.sw(p + 4, size)
            msl(m, p + 8, ml(m, p + 8) + size)
            msl(m, p + 12, ml(m, p + 12) - size)
            addr = ml(m, p)
        break
    if addr and flags & 3 == 1:
        addr = addr + 1 & ~1
    elif addr and flags & 3 == 2:
        addr = addr + 15 & ~15
    return pointer(addr)


# --- the Falcon's expanded memory : the 256 KB of the PC's memory that nothing uses there (C0000-FFFFF : its ROM), as a second heap (2026-12-20).
# The original pages its own through E000 ; here a pointer of it (segment C000 and above, as the original's : 0x18426 tells them so) is
# a plain address. HIGH : asked by the tests of the Falcon's own (the bench's original has real pages : not modelled).
# A block : +0 its size (long, with this header : 16 bytes, aligned on 16), +4 its mark : 1 used, 0 free ; one after the other.
HIGH = False
HIGH_AT, HIGH_END = 0xC0000, 0x100000


def high_make(m):
    """The heap made : one free block."""
    msl(m, HIGH_AT, HIGH_END - HIGH_AT)
    msl(m, HIGH_AT + 4, 0)


def high_take(m, size):
    """The first free block large enough (the free ones that follow each other joined on the way) -> a far pointer, or 0."""
    if not 0 < size <= HIGH_END - HIGH_AT - 16:
        return 0
    need, p = size + 31 & ~15, HIGH_AT
    while p < HIGH_END:
        n = ml(m, p)
        if not ml(m, p + 4):
            while p + n < HIGH_END and not ml(m, p + n + 4):
                n += ml(m, p + n)
                msl(m, p, n)
            if n >= need:
                if n > need:
                    msl(m, p + need, n - need)
                    msl(m, p + need + 4, 0)
                    msl(m, p, need)
                msl(m, p + 4, 1)
                return pointer(p + 16)
        p += n
    return 0


def high_give(m, off, seg):
    """The block that starts there (another address : nothing)."""
    at, p = linear(off, seg) - 16, HIGH_AT
    while p < HIGH_END and p < at:
        p += ml(m, p)
    if p == at:
        msl(m, p + 4, 0)


def alloc(m, lo, hi, flags):
    """0x18351 (size : long, flags ; 4 : in EMS, 8 : the other heap if none) -> a far pointer, or 0 (none, or across GUARD)."""
    if not m.dw(READY):
        raise NotModelled("17757 : the heap made")
    if m.dw(EMS) and flags & 4 and not HIGH:
        raise NotModelled("16ee2 : the EMS heap")
    size = lo | hi << 16
    p = (high_take(m, size) if m.dw(EMS) else 0) if flags & 4 else take(m, size, flags)
    if not p and flags & 8 and flags & 4:
        p = take(m, size, flags)
    g_off, g_seg = m.dw(GUARD), m.dw(GUARD + 2)
    off, seg = p & M16, p >> 16
    if g_off | g_seg and not (g_seg < seg or g_seg == seg and g_off < off):
        if linear(g_off, g_seg) < linear(off, seg) + size:
            return 0
    return p


alloc.returns = 0xFFFFFFFF


def merge(m, p):
    """0x174d3 : the records p and p + 8 made one if both are free and their blocks touch."""
    if (m.w(p + 6) | m.w(p + 14)) & 0x8000 or ml(m, p) + (ml(m, p + 4) & M20) != ml(m, p + 8):
        return False
    msl(m, p + 8, ml(m, p))
    msl(m, p + 12, ml(m, p + 12) + (ml(m, p + 4) & M20))
    while p > dl(m, TABLE):
        p -= 8
        move(m, p, p + 8)
    dsl(m, TABLE, dl(m, TABLE) + 8)
    return True


def give(m, off, seg):
    """0x18426 : the block that holds this address, freed (0x17fad, 0x175d3) ; a segment C000 and above : the EMS heap's, none."""
    if seg & 0xC000 == 0xC000:
        if m.dw(EMS) and not HIGH:
            raise NotModelled("171b3 : the EMS heap")
        if m.dw(EMS):
            high_give(m, off, seg)
        return
    lin, end = linear(off, seg), dl(m, BASE) + dl(m, SIZE)
    p = end - 8
    while p >= dl(m, TABLE):
        a = ml(m, p)
        if a <= lin < a + (ml(m, p + 4) & M20):
            m.sw(p + 6, m.w(p + 6) & 0x7FFF)
            if p + 8 < end and merge(m, p):
                p += 8
            if p > dl(m, TABLE):
                merge(m, p - 8)
            return
        p -= 8


def free_blocks(m):
    """[(start, end)] of the free blocks (linear) : what they hold means nothing."""
    end = dl(m, BASE) + dl(m, SIZE)
    return [(ml(m, p), ml(m, p) + (ml(m, p + 4) & M20)) for p in range(dl(m, TABLE), end, 8) if not m.w(p + 6) & 0x8000]


def free(m, off, seg):
    """0x50550 (a pointer to a far pointer) : its block freed (in DS : the near heap, 0x508d), the pointer 0."""
    a = linear(off, seg)
    if not off | seg:
        return
    o, s = m.w(a), m.w(a + 2)
    if o | s:
        if s == m.ds >> 4:
            m.call(0x508D, o)
        else:
            give(m, o, s)
    m.sw(a + 2, 0)
    m.sw(a, 0)


def alloc_clear(m, name, flags, size, lo, hi):
    """0x5081e (name, flags, size, count long) : size x count bytes of 0 (0x589b0) ; none : the fatal message 9D42 (name)."""
    n = (m16(size) * (lo | hi << 16)) & 0xFFFFFFFF
    p = alloc(m, n & M16, n >> 16, flags)
    if p:
        a = linear(p & M16, p >> 16)
        for k in range(n):
            m.sb(a + k, 0)
    else:
        m.call(0x4B381, 0x9D42, name)
    return p


alloc_clear.returns = 0xFFFFFFFF


# --- the files --------------------------------------------------------------------------------------------------------------
def string(m, off, seg):
    out = bytearray()
    while m.b(linear(off + len(out) & M16, seg)):
        out.append(m.b(linear(off + len(out) & M16, seg)))
    return out.decode("latin1")


def file_of(name):
    """A name as the original opens it (GAMEDAT\\...) -> the player's file, or None."""
    p = container.GAMEDAT / name.replace("/", "\\").split("\\")[-1].upper()
    return p if p.is_file() else None                   # (an empty name : the folder, not a file)


def block_read(m, to_off, to_seg, flags, dest_off, dest_seg, n, name_off, name_seg):
    """0x1361a (a work buffer or 0 ; the heap's flags ; the destination or 0 : allocated ; the block ; the file's name) : the block
    read (its flags C0 : 0 LZW, C0 or no flag : raw) -> its far pointer ; 0 : W[A51A] : 3 no such block, 4 no memory, 8 empty."""
    path = file_of(string(m, name_off, name_seg))
    if path is None:
        m.dsw(ERROR, 2)
        return 0
    m.dsw(ERROR, 0)
    d = path.read_bytes()
    first = int.from_bytes(d[4:8], "little") & 0xFFFFFF
    count = (first >> 2) - 1
    if m16(n) >= count:
        m.dsw(ERROR, 3)
        return 0
    at = [int.from_bytes(d[4 + 4 * k:8 + 4 * k], "little") for k in (m16(n), m16(n) + 1) if k < count]
    start, kind = at[0] & 0xFFFFFF, at[0] >> 24
    end = at[1] & 0xFFFFFF if len(at) > 1 else int.from_bytes(d[:4], "little")
    raw = kind & 0xC0 == 0xC0 or not kind & 0x3F
    if not raw and kind & 0xC0:
        raise NotModelled(f"1361a : a block of kind {kind:02x}")
    if raw and end == start:
        m.dsw(ERROR, 8)
        return 0
    data = d[start:end] if raw else container.lzw(d, start)[1]
    if not raw:
        dsl(m, RESULT, 0)
    p = dest_off | dest_seg << 16
    if not p:
        p = alloc(m, len(data) & M16, len(data) >> 16, flags)
        dsl(m, RESULT, p)
        if not p:
            m.dsw(ERROR, 4)
            return 0
    elif not raw:
        dsl(m, RESULT, p)
    a = linear(p & M16, p >> 16)
    for k, v in enumerate(data):
        m.sb(a + k, v)
    return p


block_read.returns = 0xFFFFFFFF


# --- the images (a level's resource record : +0 the level, +2 the count, +4 far : the file of each, +8 far : its block, +0Ch far :
#     the files' names one after the other, +10h far : the far pointers of what is loaded, +14h the next record) -----------------
def image_name(m, k, off, seg):
    """0x4fe74 : the k-th name of the record -> (offset, segment)."""
    a, s = m.w(linear(off, seg) + 0xC), m.w(linear(off, seg) + 0xE)
    for _ in range(max(0, k)):
        while m.b(linear(a, s)):
            a = a + 1 & M16
        a = a + 1 & M16
    return a, s


def image_load(m, mode, n, off, seg):
    """0x4ff76 (mode, n, the record) : resource n, read if it is not there yet -> its far pointer, kept in the record. Mode 2 : the
    speech's file of the card (its extension's first letter : A, or R ; A without the block : R). 93D8 : the heap's flags (40h : a
    failure is fatal), set back to 40h."""
    rec = linear(off, seg)
    if m.dw(0x9512):
        raise NotModelled("4ff76 : the log")
    slot = linear(m.w(rec + 0x10) + 4 * m16(n) & M16, m.w(rec + 0x12))
    if m.w(slot) | m.w(slot + 2):
        return ml(m, slot)
    if m.dw(0x93D8) == 4 and not m.dw(EMS):
        m.dsw(0x93D8, 0x40)
        return 0

    def byte(k):
        v = m.b(linear(m.w(rec + k) + m16(n) & M16, m.w(rec + k + 2)))
        return v - 256 if v & 0x80 else v

    so, ss = image_name(m, byte(4), off, seg)
    buf = (m.sp - 2 - 0x90) & M16                       # (the name : in its locals, on the stack)
    text = string(m, so, ss)
    dot = text.find(".")

    def letter(c):
        if 0 <= dot < len(text) - 1:
            m.dsb(buf + dot + 1, ord(c))

    for k, c in enumerate(text.encode("latin1") + b"\0"):
        m.dsb(buf + k, c)
    if mode == 1 and m.db(0x93D6) == 0x0D:
        raise NotModelled("4febb : EGA")
    if mode == 2:
        letter("A" if m.dw(0xA52C) == 2 else "R")
    blk, ds = byte(8) & M16, m.ds >> 4
    ask = lambda: m.call(0x1361A, 0, 0, m.dw(0x93D8) & 0x7F, 0, 0, blk, buf, ds)
    p = ask()
    if not (p[0] | p[1]):
        if m.dw(ERROR) == 8:
            if mode == 2:
                letter("R")
                p = ask()
            if not (p[0] | p[1]):
                m.call(0x4D25A)
        elif m.dw(0x93D8) & 0x40:
            m.call(0x4B381, 0x9C77, buf, ds, blk, m.dw(ERROR))
    if not (p[0] | p[1]):
        r = m.call(0x577F0, blk, buf, ds)
        m.call(0x4D25A, buf, ds, blk, *r)
    m.dsw(0x93D8, 0x40)
    msl(m, slot, p[0] | p[1] << 16)
    return p[0] | p[1] << 16


image_load.returns = 0xFFFFFFFF


def users(m, off, seg):
    """The sprites (128 far pointers at 93C6) whose images (+6) are this block : [(offset, segment)]."""
    t = m.dfar(0x93C6)
    for k in range(0x80):
        o, s = m.w(t + 4 * k), m.w(t + 4 * k + 2)
        if o | s and m.w(linear(o + 8 & M16, s)) == seg and m.w(linear(o + 6 & M16, s)) == off:
            yield o, s


def image_free(m, n, off, seg):
    """0x5024d (n, the record) : resource n freed ; the sprites that had it : without images."""
    rec = linear(off, seg)
    t = m.w(rec + 0x10) + 4 * m16(n) & M16, m.w(rec + 0x12)
    o, s = m.w(linear(*t)), m.w(linear(*t) + 2)
    m.call(0x50550, *t)
    if m.dw(0x9512) and o | s:
        raise NotModelled("5024d : the log")
    if o | s:
        for a, g in list(users(m, o, s)):
            m.sw(linear(a + 8 & M16, g), 0)
            m.sw(linear(a + 6 & M16, g), 0)


def sprite_images_free(m, off, seg):
    """0x501a5 (a sprite) : its images freed in its level's record (0x4ced1) unless another sprite has them ; +6 = 0."""
    a = linear(off, seg)
    o, s = m.w(a + 6), m.w(a + 8)
    m.dsw(0xCED8, m.dw(LEVEL))
    if not (o | s and any(u != (off, seg) for u in users(m, o, s))):
        m.dsw(LEVEL, m.w(a + 0x47))
        m.call(0x4CED1, o, s, m.dw(0x9D2A), m.dw(0x9D2C))
    m.dsw(LEVEL, m.dw(0xCED8))
    m.sw(a + 8, 0)
    m.sw(a + 6, 0)


def block_free(m, off, seg, rec_off, rec_seg):
    """0x4ced1 (a block, the first record of a kind) : found in the record of the current level (0x4b2c0) : freed there."""
    while True:
        if not rec_off | rec_seg:
            raise NotModelled("4b2c0 : no record of the level (an error)")
        rec = linear(rec_off, rec_seg)
        if m.w(rec) == m.dw(LEVEL):
            break
        rec_off, rec_seg = m.w(rec + 0x14), m.w(rec + 0x16)
    t, s = m.w(rec + 0x10), m.w(rec + 0x12)
    for _ in range(max(0, m16(m.w(rec + 2)))):
        if m.w(linear(t, s)) == off and m.w(linear(t, s) + 2) == seg:
            m.call(0x50550, t, s)
            if m.dw(0x9512):
                raise NotModelled("4ced1 : the log")
            return
        t = t + 4 & M16


FUNCS = {0x18351: alloc, 0x18426: give, 0x50550: free, 0x5081E: alloc_clear, 0x1361A: block_read, 0x4FF76: image_load,
         0x5024D: image_free, 0x501A5: sprite_images_free, 0x4CED1: block_free}
