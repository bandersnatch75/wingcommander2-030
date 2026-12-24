#!/usr/bin/env python3
# The scenes' speech and sound effects (docs/analysis.md, "The scenes' speech and sound effects") : the speech's eight slots
# (0x4b6ce, 0x4bdc8 ; said by the VM's op B0), the list of the effects played (0x4b587, 0x4b626), the near heap its records live in
# (0x1cd9, 0x508d : the C library's malloc) and the size of a file's block (0x577f0). The effects themselves : music.py (0x13f4d,
# 0x14324, 0x1436f). Each function takes the original's arguments (words) and works on a scenevm.Mem.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import container
import sceneheap as heap
from scenevm import M16, m16, files2_ptr

SPEECH_ON, PLAYING = 0xC9A8, 0x738                      # (speech wanted ; the blocks of a speech playing : 0 at its end, by the interrupt)
COPY_AT, SIZE, NAME, BLOCK = 0xCE1E, 0xCF88, 0xCF3E, 0xCF76     # by slot : the line read (far), its size, its file's name (far), its block
EFFECTS = 0x93BB                                        # the effects played (near) : +0 the next, +2 its number, +4 its handle (far)
CARD = 0xA52C
FIRST, LAST, FREE, BREAK = 0xAD60, 0xAD62, 0xAD64, 0x9C   # the near heap : its first and last blocks, the free ones' ring, its end


# --- the near heap : blocks of words ; +0 the size | 1 used, +2 the block before ; free : +4 the one before in the ring, +6 the next ----
def sbrk(m, n):
    """0x3029 : the heap's end moved by n -> its place before, or None (within 200h of the stack)."""
    a = m.dw(BREAK) + n
    if a + 0x200 > M16 or a + 0x200 >= m.sp:
        m.dsw(0x94, 8)
        return None
    old = m.dw(BREAK)
    m.dsw(BREAK, a)
    return old


def unlink(m, b):
    """0x511d : out of the ring."""
    nxt = m.dw(b + 6)
    if nxt == b:
        m.dsw(FREE, 0)
        return
    m.dsw(FREE, nxt)
    before = m.dw(b + 4)
    m.dsw(nxt + 4, before)
    m.dsw(before + 6, nxt)


def malloc(m, n):
    """0x515c -> a near pointer, or 0."""
    n = m16(n) & M16
    if n == 0 or n + 5 > M16:
        return 0
    n = max(8, n + 5 & 0xFFFE)
    if m.dw(FIRST) == 0:                                # (the first : 0x51bc, the end made even)
        odd = sbrk(m, 0)
        if odd is not None and odd & 1:
            sbrk(m, 1)
        b = sbrk(m, n)
        if b is None:
            return 0
        m.dsw(FIRST, b)
        m.dsw(LAST, b)
        m.dsw(b, n + 1)
        return b + 4
    b = start = m.dw(FREE)
    while b:
        if m.dw(b) >= n:
            if m.dw(b) >= n + 8:                        # (0x5225 : the end of the block)
                m.dsw(b, m.dw(b) - n)
                s = b + m.dw(b)
                m.dsw(s, n + 1)
                m.dsw(s + 2, b)
                m.dsw(s + n + 2, s)
                return s + 4
            unlink(m, b)
            m.dsw(b, m.dw(b) + 1)
            return b + 4
        b = m.dw(b + 6)
        if b == start:
            break
    b = sbrk(m, n)                                      # (0x51fc : at the end)
    if b is None:
        return 0
    m.dsw(b + 2, m.dw(LAST))
    m.dsw(LAST, b)
    m.dsw(b, n + 1)
    return b + 4


def calloc(m, count, size):
    """0x1cd9 -> a near pointer to count x size bytes of 0, or 0."""
    n = (count & M16) * (size & M16)
    if n > M16:
        return 0
    p = malloc(m, n)
    if p:
        for k in range(n):
            m.dsb(p + k, 0)
    return p


calloc.returns = M16


def near_free(m, p):
    """0x508d : joined with the block before and the one after if they are free ; the last one : given back (the heap's end)."""
    if p < 4:
        return
    b = p - 4
    if b == m.dw(LAST):
        if b != m.dw(FIRST):
            before = m.dw(b + 2)
            if m.dw(before) & 1:
                m.dsw(LAST, before)
                m.dsw(BREAK, b)
                return
            b = before
            if b != m.dw(FIRST):
                unlink(m, b)
                m.dsw(LAST, m.dw(b + 2))
                m.dsw(BREAK, b)
                return
        for a in (FIRST, LAST, FREE):
            m.dsw(a, 0)
        m.dsw(BREAK, b)
        return
    m.dsw(b, m.dw(b) - 1)
    before = m.dw(b + 2)
    if b != m.dw(FIRST) and not m.dw(before) & 1:
        m.dsw(before, m.dw(before) + m.dw(b))
        m.dsw(b + m.dw(b) + 2, before)
        b = before
    else:                                               # (0x5139 : into the ring, after its head)
        head = m.dw(FREE)
        if head:
            nxt = m.dw(head + 6)
            m.dsw(head + 6, b)
            m.dsw(nxt + 4, b)
            m.dsw(b + 6, nxt)
            m.dsw(b + 4, head)
        else:
            m.dsw(FREE, b)
            m.dsw(b + 4, b)
            m.dsw(b + 6, b)
    a = b + m.dw(b)
    if not m.dw(a) & 1:
        n = m.dw(a)
        m.dsw(b, m.dw(b) + n)
        m.dsw(a + n + 2, b)
        unlink(m, a)


# --- the effects ------------------------------------------------------------------------------------------------------------
def effect_third(m, n):
    """0x4b54e : effect n played three times already : the third one found stopped -> its record ; else 0."""
    p, seen = m.dw(EFFECTS), 0
    while p:
        if m.dw(p + 2) == n:
            seen += 1
            if seen == 3:
                m.call(0x14324, m.dw(p + 4), m.dw(p + 6), 0)
                return p
        p = m.dw(p)
    return 0


def effect_kept(m, n, off, seg):
    """0x4b587 (the effect's number, its handle) : into the list (0x4b626 stops it by its number)."""
    if m.dw(CARD) not in (1, 2) or m.db(0x93DA) or m.db(0x93D7) or m.db(0x93DB):
        return
    p = effect_third(m, n)
    if p == 0:
        p = m.call(0x1CD9, 1, 8)[0]
        if p == 0:
            m.call(0x4B381, 0x984E)
        m.dsw(p + 2, n)
        m.dsw(p + 6, seg)
        m.dsw(p + 4, off)
        m.dsw(p, m.dw(EFFECTS))
        m.dsw(EFFECTS, p)
        return
    m.dsw(p + 6, seg)
    m.dsw(p + 4, off)


def effects_stop(m, n):
    """0x4b626 : the last effect n stopped, out of the list (-1 : all)."""
    if m.dw(CARD) not in (1, 2):
        return
    p, before = m.dw(EFFECTS), 0
    if n & M16 == M16:
        while p:
            m.call(0x14324, m.dw(p + 4), m.dw(p + 6), 0)
            nxt = m.dw(p)
            m.call(0x508D, p)
            p = nxt
        m.dsw(EFFECTS, 0)
        return
    while p:
        if m.dw(p + 2) == n & M16:
            m.call(0x14324, m.dw(p + 4), m.dw(p + 6), 0)
            m.dsw(before or EFFECTS, m.dw(p))
            m.call(0x508D, p)
            return
        before, p = p, m.dw(p)


# --- the speech -------------------------------------------------------------------------------------------------------------
def speech_wait(m):
    """The speech that plays, to its end (738 : the sound card's interrupt)."""
    if m.dw(PLAYING):
        m.dsw(PLAYING, 0)


def line_load(m, n, slot):
    """0x4b6ce : line n of the level's SPCH record into a slot : its file and block (nothing there : an empty slot), and the line
    itself ahead if there is expanded memory (0x86df ; else 0 : read when it is said, 0x88c2)."""
    if not m.dw(SPEECH_ON) or m.db(0x93D7) or m.db(0x93DB):
        return
    off, seg = files2_ptr(m, 0x9D26)
    rec, ds = heap.linear(off, seg), m.ds >> 4
    speech_wait(m)
    m.call(0x50550, COPY_AT + 4 * slot, ds)
    m.dsw(SIZE + 2 * slot, 0)

    def byte(k):
        return m.b(heap.linear(m.w(rec + k) + m16(n) & M16, m.w(rec + k + 2)))

    no, ns = heap.image_name(m, byte(4), off, seg)
    m.dsw(NAME + 4 * slot + 2, ns)
    m.dsw(NAME + 4 * slot, no)
    b = byte(8)
    m.dsw(BLOCK + 2 * slot, b)
    lo, hi = m.call(0x577F0, b, no, ns)
    if m16(hi) < 0 or lo | hi == 0:
        for a in (NAME + 4 * slot, NAME + 4 * slot + 2, BLOCK + 2 * slot):
            m.dsw(a, 0)
        return
    po, ps = m.call(0x86DF, no, ns, b, 0, 0)
    m.dsw(COPY_AT + 4 * slot + 2, ps)
    m.dsw(COPY_AT + 4 * slot, po)
    if po | ps:
        m.dsw(SIZE + 2 * slot, lo)


def lines_free(m):
    """0x4bdc8 : the eight slots emptied."""
    for k in range(8):
        m.call(0x50550, COPY_AT + 4 * k, m.ds >> 4)
        for a in (NAME + 4 * k + 2, NAME + 4 * k, BLOCK + 2 * k, SIZE + 2 * k):
            m.dsw(a, 0)


def block_size(m, n, off, seg):
    """0x577f0 (the block, the file's name) -> its size once read (a long ; -1 : no file, no such block)."""
    path = heap.file_of(heap.string(m, off, seg))
    if path is None:
        m.dsw(heap.ERROR, 2)
        return 0xFFFFFFFF
    d = path.read_bytes()
    e = container.read(d)
    if n >= len(e):
        m.dsw(heap.ERROR, 3)
        return 0xFFFFFFFF
    m.dsw(heap.ERROR, 0)
    start, kind = e[n]
    if kind & 0xC0 or not kind & 0x3F:
        return (e[n + 1][0] if n + 1 < len(e) else int.from_bytes(d[:4], "little")) - start
    return int.from_bytes(d[start:start + 4], "little")


block_size.returns = 0xFFFFFFFF

NEAR = {0x1CD9: calloc, 0x508D: near_free}
FUNCS = {0x4B587: effect_kept, 0x4B626: effects_stop, 0x4B6CE: line_load, 0x4BDC8: lines_free}
