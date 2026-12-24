#!/usr/bin/env python3
# The input of WC2.EXE as the scenes use it (docs/analysis.md, "The scenes' input") : the event queue in DS and its routines.
# A ring of 16-byte records from D12E to CFE6 (20 records) : CFE4 the oldest, CFEA the next free, D11E the count. A record : +0
# its kind (4 a key down, 5 a key up, 1 / 2 the mouse buttons down / up), +2 cx (a key : its character), +4 dx (a key : its scan
# code), +6 / +8 the clock (D130 / D132), +A the shift state (D148), +C / +E two words through A328 (the mouse). The poll
# (0x120cd) empties the queue, then, at its rate, calls the drivers (far pointers D124, D13A, D112, D10E) that queue what came ;
# the keyboard's (0x11b00) : a key down : kind 4 (character, scan code) ; Escape (1Bh) also sets the flag 1801:1BA (linear
# 181CA : the scene ends) ; a key up : kind 5. 1801:1BC (181CC) : busy while the queue is changed (the interrupts wait).
# Each function takes the original's arguments (words) and works on a scenevm.Mem ; what it calls : asked (Mem.call).
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from scenevm import M16, m16, CLOCK, NotModelled

QUEUE_START, QUEUE_END, OLDEST, NEXT_FREE, COUNT = 0xD12E, 0xCFE6, 0xCFE4, 0xCFEA, 0xD11E
SHIFTS, SHIFTS_SEEN, MOUSE = 0xD148, 0xD146, 0xA328
BUSY = 0x181CC                                          # (linear : 1801:1BC)
END_KEY = 0x181CA                                       # (linear : 1801:1BA) Escape seen : the scene ends
RATE, NEXT_POLL = 0xA316, 0xA354                        # the poll : every RATE ticks ; the next one (long)
KINDS = {"key down": 4, "key up": 5, "button down": 1, "button up": 2}


def queue_clear(m):
    """0x1206c : the queue emptied ; D146 = the shift state."""
    m.sw(BUSY, 1)
    m.dsw(COUNT, 0)
    m.dsw(NEXT_FREE, m.dw(QUEUE_START))
    m.dsw(OLDEST, m.dw(QUEUE_START))
    m.dsw(SHIFTS_SEEN, m.dw(SHIFTS))
    m.sw(BUSY, 0)


def queue_find(m, kind):
    """0x12330 : the first event of that kind (its near address) or 0 (then BUSY is left 1, as the original)."""
    m.sw(BUSY, 1)
    si, n = m.dw(OLDEST), m.dw(COUNT)
    while n:
        if m.dw(si) == kind & M16:
            m.sw(BUSY, 0)
            return si
        si = (si + 0x10) & M16
        if si == m.dw(QUEUE_END):
            si = m.dw(QUEUE_START)
        n -= 1
    return 0


queue_find.returns = 0xFFFF


def queue_add(m, kind, cx, dx):
    """0x119f0 (ax, cx, dx) : an event queued at NEXT_FREE (full : over the oldest, both moved on)."""
    m.sw(BUSY, m.w(BUSY) + 1)
    si = m.dw(NEXT_FREE)
    m.dsw(si, kind)
    m.dsw(si + 6, m.dw(CLOCK))
    m.dsw(si + 8, m.dw(CLOCK + 2))
    m.dsw(si + 0xA, m.dw(SHIFTS))
    m.dsw(si + 2, cx)
    m.dsw(si + 4, dx)
    a = c = 0
    p = m.dw(MOUSE)
    if p:
        a, c = m.dw(p), m.dw(p + 2)
    m.dsw(si + 0xC, a)
    m.dsw(si + 0xE, c)
    p = m.dw(NEXT_FREE)
    if m.dw(COUNT) and p == m.dw(OLDEST):
        p = (p + 0x10) & M16
        if p >= m.dw(QUEUE_END):
            p = m.dw(QUEUE_START)
        m.dsw(OLDEST, p)
        m.dsw(NEXT_FREE, p)
    else:
        p = (p + 0x10) & M16
        if p >= m.dw(QUEUE_END):
            p = m.dw(QUEUE_START)
        m.dsw(NEXT_FREE, p)
        m.dsw(COUNT, m.dw(COUNT) + 1)
    m.sw(BUSY, m.w(BUSY) - 1)


def poll(m, mask):
    """0x120cd (mask) : the queue emptied (0x1206c) ; the clock before the next poll : 0. Else the drivers of the mask (2 D124, 1
    D13A, 4 D112 ; 8 : D10E if the clock is past D116 (long), then D116 = the clock + CFC2) ; the next poll = the clock + RATE ;
    1."""
    m.call(0x1206C)

    def clock():                                        # (the high word read first, then the low one)
        hi = m.clock_word(CLOCK + 2)
        return hi, m.clock_word(CLOCK)

    hi, lo = clock()
    if m16(hi) < m16(m.dw(NEXT_POLL + 2)) or hi == m.dw(NEXT_POLL + 2) and lo < m.dw(NEXT_POLL):
        return 0
    m.sw(BUSY, 1)
    for bit, p in ((2, 0xD124), (1, 0xD13A), (4, 0xD112)):
        if mask & bit:
            m.call(p)
    if mask & 8:
        hi, lo = clock()
        if m16(hi) > m16(m.dw(0xD118)) or hi == m.dw(0xD118) and lo > m.dw(0xD116):
            m.call(0xD10E)
            hi, lo = clock()
            v = (lo | hi << 16) + m16(m.dw(0xCFC2))
            m.dsw(0xD118, v >> 16)
            m.dsw(0xD116, v)
    m.sw(BUSY, 0)
    hi, lo = clock()
    v = (lo | hi << 16) + m16(m.dw(RATE))
    m.dsw(NEXT_POLL + 2, v >> 16)
    m.dsw(NEXT_POLL, v)
    return 1


poll.returns = 0xFFFF


def reinstall(m):
    """0x1168b : the drivers put back when CFE2 or CFE8 (another program ran) ; else nothing."""
    if m.dw(0xCFE2) & 0xFF or m.dw(0xCFE8) & 0xFF:
        raise NotModelled("1168b : the drivers put back")


def wait_release(m):
    """0x4b28a : till a key or a button is released : a button up queued ; else polls (0x120cd(-1)) till one says an event
    came, 0x1168b, then a button up or a key up queued."""
    if m.call(0x12330, 2)[0]:
        return
    while True:
        while not m.call(0x120CD, -1)[0]:
            pass
        m.call(0x1168B)
        if m.call(0x12330, 2)[0] or m.call(0x12330, 5)[0]:
            return


FUNCS = {0x1206C: queue_clear, 0x12330: queue_find, 0x119F0: queue_add, 0x120CD: poll, 0x1168B: reinstall,
         0x4B28A: wait_release}
