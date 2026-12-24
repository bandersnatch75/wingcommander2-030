#!/usr/bin/env python3
# Lock of the guided missiles, lead sight (ITTS), light of a missile that comes, of WC2.EXE (docs/analysis.md, "Missile lock").
# 0xc144, each image of the front view, after the projection and before the instruments (0xd584) : the state here, the drawing in
# instruments.draw_sight. Missiles 10h (heat) : behind the target, 12 steps ; 12h (image) : 22 steps ; 13h (torpedo) : ships of type
# 13 and more, 300 steps, the target kept in front. Checked by test_lock.py ; reference of src/lock.i.
# Left out : turrets (90C7, view 4), talking ship, message MISSILE LOCKED, torpedo's music ; sounds : in "asked". ITTS ENGAGED, OUT OF RANGE : radio.line.
import flight as f
import loop
import radio
import weapons as w
from flight import POS, SPEED, FRONT, TYPE, SIDE, m16, fmul, fdiv, s32
from loop import CAM, HIDDEN, RADIUS, SCREEN_X, SCREEN_Y

TARGET, TARGET_LOCKED = 0x6FF4, 0x46D8
LOCK = 0x46CF                           # -1 : none ; > 0 : steps left ; 0 : locked ; < -1 : jammed, comes back to -1
ENDED, TURN, DONE = 0x46CD, 0x46D1, 0x46D6      # 1 : just ended ; angle of the symbol ; 1 : just locked
AIMED = 0xB19A                          # torpedo : best cosine (x 100) so far
BLINK = 0x90D
SYMBOL_X, SYMBOL_Y = 0x91A, 0xB180      # (HIDDEN : none)
LEAD, ALIGNED, LEAD_X, LEAD_Y, ITTS = 0x74A, 0x92C, 0x892, 0xB1D2, 0x88D       # LEAD_X 7FFF : none
COMPUTER = 0x4692                       # damage of the targeting system (5)
SIGHT_X, SIGHT_Y, WIDTH = 0xB1A, 0xB1C, 0xB16
NONE = 0x7FFF


def div(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def kind(m):
    return m.w(w.SLOTS + 10 * m.w(w.MISSILES) + w.S_KIND)


def fails(m):
    """0x9b97(5) : the more it is damaged."""
    return loop.random3(m, 0, 15) < m.b(COMPUTER) ** 2


def begin(m, n):
    """0xb218 : 1 if a lock of n steps starts."""
    if m.w(LOCK) != -1:
        return 0
    m.sw(AIMED, -100)
    m.sw(LOCK, n)
    m.sw(ENDED, 0)
    m.sw(TURN, m.random(0x167))
    return 1


def end(m):
    """0xb232."""
    if m.w(LOCK) > -1:
        m.sw(ENDED, 1)
        if kind(m) == 0x13:
            m.sw(TARGET_LOCKED, 0)
    m.sw(LOCK, -1)
    m.sw(AIMED, -98)


def jammed(m):
    """0xb27a."""
    if not fails(m):
        return False
    m.sw(LEAD, 0)
    end(m)
    m.sw(LOCK, -(m.random(0x1E) + 10))
    f.play(m, 0x578, ident=2, prio=-1)
    return True


def count(m, x):
    """0xb2c4 : one step nearer ; x : sound on that side."""
    if m.w(LOCK) <= 0 or fails(m):
        return
    m.sw(LOCK, m.w(LOCK) - 1)
    m.sw(DONE, int(m.w(LOCK) == 0))
    pan = div(2 * x, 5)
    if m.w(DONE):
        if not jammed(m):
            f.play(m, 0x5F0, pan, 2, -1)
    elif kind(m) != 0x13:
        f.play(m, 0x5E8, pan, 2, -1)


def shielded(m, o):
    """not 0x2ba89 : a shield that nothing goes through."""
    return m.w(TYPE) == 12 and (m.w(w.SHIELD + 4 * o) >= 1000 or m.w(w.SHIELD + 4 * o + 2) >= 1000)


def track(m, o):
    """0xb376."""
    if o == -1 or m.w(SIDE + 2 * o) == m.w(SIDE) or m.b(COMPUTER) >= 4:
        m.sw(LEAD, 0)
        return end(m)
    x, y = m.w(SCREEN_X + 2 * o), m.w(SCREEN_Y + 2 * o)
    if x == m16(HIDDEN):
        return
    if m.w(LOCK) < -1:
        return m.sw(LOCK, m.w(LOCK) + 1)
    if m16(x * x + y * y) > 60 * 60:
        return end(m)
    k = kind(m)
    if k == 0x10:
        w.facing(m, 0, o)
        if m.w(w.SEEN_FROM) > -0x41 or shielded(m, o):
            return end(m)
        n = 12
    elif k == 0x12:
        if shielded(m, o):
            return end(m)
        n = 22
    elif k == 0x13:
        if m.w(TYPE + 2 * o) < 13:
            return end(m)
        w.facing(m, 0, o)
        if m.w(TARGET_LOCKED) == 0 or m16(m.w(AIMED) - m.w(w.AHEAD)) > 4:
            return end(m)
        m.sw(AIMED, min(m.w(w.AHEAD), 100))
        n = 300
    else:
        return end(m)
    if not begin(m, n):
        count(m, x)


def guns(m):
    """Records of the classes of the guns that shoot, last slot first."""
    for s in range(m.b(w.SLOTS) - 1, -1, -1):
        p = w.SLOTS + 10 * s
        r = w.rec(m.b(p + w.S_CLASS))
        if m.b(p + w.S_OFF) == 0 and m.w(r + 0x14) == 8:
            yield r


def in_range(m, d):
    """0xbd68 : is a gun's range (life x speed) over d ?"""
    return any(s32(m.l(r + 0x22) * m.w(r + 0x2A)) > d for r in guns(m))


def lead(m, o):
    """0xbe07 : where to shoot to hit the target : its place after the time of flight of the fastest shot."""
    if m.b(ITTS) == 0:
        return
    d = w.distance(m, 0, o)
    v = max([100] + [m.w(r + 0x2A) for r in guns(m)])
    v = loop.add(loop.times(m.vec(FRONT), v << 8), w.component(m, m.vec(SPEED), m.vec(FRONT)))
    t = div(d, m16((m.t.length(v) >> 8) + 1))
    p = m.vec(POS + 12 * o)
    if t > 0:
        p = loop.add(p, loop.times(m.vec(SPEED + 12 * o), t << 8))
    if not in_range(m, w.way_to(m, 0, p)):
        radio.line(m, b"OUT OF RANGE", m.b(0x8A86) & 0xFF, 20)
        return m.sw(LEAD, 0)
    v = loop.sub(p, m.vec(POS))
    n = s32(m.t.length(v))
    if n > m.w(RADIUS + 2 * 67) << 8:
        x, y, z = loop.frame(m, v, CAM)
        if z >= m.w(RADIUS) << 8 and fdiv(z, n) >= 0x94:
            half = m.w(WIDTH) >> 1 << 8
            m.sw(LEAD_X, (fdiv(fmul(half, x), z) >> 8) + m.w(SIGHT_X))
            m.sw(LEAD_Y, (fdiv(fmul(half, y), z) >> 8) + m.w(SIGHT_Y))
    if not (10 <= m.w(LEAD_X) <= 310 and 5 <= m.w(LEAD_Y) <= 190):
        m.sw(LEAD_X, NONE)


def symbol(m, o):
    """End of 0xb7c0 : the symbol turns around the target, nearer as the lock comes ; with the ship's rotations."""
    if o == -1 or m.w(SCREEN_X + 2 * o) == m16(HIDDEN) or m.w(LOCK) <= -1:
        return
    m.sw(TURN, m.w(TURN) + m.w(f.PITCH) + m.w(f.ROLL))
    r = m16(2 * m.w(LOCK)) >> (3 if kind(m) == 0x13 else 0)
    a = m.w(TURN) % 360                                     # (the original reads out of its table beyond 359)
    m.sw(SYMBOL_X, m.w(SCREEN_X + 2 * o) + m.w(SIGHT_X) + (m.t.cos(a) * r >> 8))
    m.sw(SYMBOL_Y, m.w(SCREEN_Y + 2 * o) + m.w(SIGHT_Y) + (m.t.sin(a) * r >> 8))


def boxed(m):
    """Is the box around the target shown ? (It blinks once locked.)"""
    return m.w(LOCK) != 0 or m.b(BLINK) == 1


def step(m):
    """0xc144, with what wipes the image before (0xb768, 0xc105)."""
    if m.w(loop.VIEW):
        return
    m.sw(SYMBOL_X, HIDDEN)
    if m.b(ITTS):
        m.sw(LEAD_X, NONE)
    o = m.b(TARGET)
    track(m, o)
    if o != -1 and m.w(TYPE + 2 * o) < 13 and m.w(LEAD) == 0 and m.b(COMPUTER) < 4 and m.w(TARGET_LOCKED) \
            and in_range(m, w.distance(m, 0, o)) and m.b(ITTS):
        m.sw(LEAD, 1)
        radio.line(m, b"ITTS ENGAGED", m.b(0x8A86) & 0xFF, 20)
    if o == -1 or (m.w(0x70A8 + 2 * o) == 1 and m.w(0x70D0 + 2 * o) >= 0x28):
        m.sw(LEAD, 0)
        m.sw(TARGET_LOCKED, 0)
    if m.w(LEAD):
        lead(m, o)
    if m.w(LOCK) == 0 and m.w(0x43C5) % 2 == 0:
        m.sb(BLINK, m.b(BLINK) ^ 1)
    if boxed(m):
        symbol(m, o)
    on = abs(m.w(LEAD_X) - m.w(SIGHT_X)) <= 7 and abs(m.w(LEAD_Y) - m.w(SIGHT_Y)) <= 7
    m.sw(ALIGNED, m16(m.w(ALIGNED) + 1) if on else 0)
    m.sw(0x46CB, 0)


def warning(m):
    """0xc9e2 : period of the light 2 : the nearest missile after the player ; None : no missile."""
    best = 0
    for i in range(1, 10):
        if m.w(TYPE + 2 * i) == 11 and m.b(TARGET + i) == 0:
            d = w.distance(m, i, 0)
            if best == 0 or w.distance(m, best, 0) > d:
                best = i
    if best == 0:
        return None
    d = w.distance(m, 0, best)
    return 6 - sum(d >= x for x in (500, 1000, 2000, 4000, 8000))
