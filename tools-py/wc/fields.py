#!/usr/bin/env python3
# Areas of asteroids and mines (overlay 0x42f60 ; WC1's asteroids.py, checked function by function against WC2.EXE) : a
# sector's pilot of kind 5 (asteroids) or 6 (mines) records an area (0x43a43 : 20 bytes at 4429, 7 at most : +0 kind, +2
# centre, +E and +10 radius, +12 the pilot's order). Every 16 steps (0x43a8b) the player enters the area whose radius + 10CCh
# holds him (0x43a16 : three objects), or leaves the one he is in (0x43118 : its objects taken out). Each image, inside an
# area (0x439ae, from the scenery 0x48b27) : 20 places (44CD) followed, one in 20 images each (0x438cf : taken out when far,
# a mine near and slow rushes at the player) ; a free place : a new object, the more often the faster the player goes.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import flight as f  # noqa: E402
import loop  # noqa: E402
import weapons as w  # noqa: E402
import ai  # noqa: E402
from flight import m16, s32, POS, SPEED, RIGHT, TOP, FRONT, W641E, SPIN  # noqa: E402
from loop import SCREEN_X, HIDDEN, DEPTH, WORK, VIEW, add, sub, times  # noqa: E402

FIELDS, NFIELDS, FIELD = 0x4429, 0x4427, 0x44C9         # areas (20 bytes x 7), their number, the one the player is in
DEMO = 0x44CB                                           # (the credits' field : the camera's)
PLACES = 0x44CD                                         # 20 bytes : objects of the area (-1 : free)
PSPEED, NUMBER = 0x8FB0, 0x8FB2                         # speed of the player ; objects of the areas
IMAGES = 0x43C5                                         # images drawn


class NotModelled(Exception):
    pass


def interp(x0, x1, x, y0, y1):
    """0x417ed : bounded linear interpolation (the product on 16 bits)."""
    if x < x0:
        return y0
    if x > x1:
        return y1
    p, q = m16((y1 - y0) * (x - x0)), m16(x1 - x0)
    return m16(int(p / q) + y0)


def within(m, a, b, r):
    """0xef44 : point b nearer than r to point a."""
    return w.near(m, sub(b, a), r)


def inside(m, area, p, margin=0):
    """0x435a6 (margin 10CCh), 0x435c7 : p inside the area."""
    return within(m, m.vec(area + 2), p, m.w(area + 0xE) + margin)


def recorder(m):
    """0x43f9a : the flight recorder (BDA2) ; not modelled."""
    if m.w(0xBDA2):
        raise NotModelled("0x43f9a : the flight recorder")


def gone(m, s):
    """0x430e6 : object s of an area taken out."""
    w.remove(m, s)
    m.sw(NUMBER, max(0, m16(m.w(NUMBER) - 1)))
    recorder(m)


def leave(m):
    """0x43118 : the area left : its objects taken out."""
    for k in range(20):
        b = m.b(PLACES + k)
        if b != -1:
            gone(m, b)
            m.sb(PLACES + k, -1)
    m.sw(FIELD, 0)


def far_ahead(m):
    """0x43146."""
    return m16(abs(m16(0x19 - m.w(PSPEED))) * 2)


def drift(m):
    """0x43159."""
    return min(0x14, m16(m.random(7) + 10))


def turn(m, s, back):
    """0x43175 : the axes of s turned at random, one way or the other ; its front reversed one time in two if asked."""
    k = 12 * s
    r, t, a = m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k)
    if w.rand100(m) < 50:
        r, a, t = a, t, r
    else:
        t, a, r = a, r, t
    m.svec(RIGHT + k, r)
    m.svec(TOP + k, t)
    m.svec(FRONT + k, a)
    if back and w.rand100(m) < 50:
        m.svec(FRONT + k, loop.neg(m.vec(FRONT + k)))


def snap(m, a, n):
    """0x432bb : the word at a brought to a multiple of n (the remainder with its sign)."""
    v = m.w(a)
    r = abs(v) % n * (1 if v >= 0 else -1)
    m.sw(a, m16(v - r))


def place(m, s, v, ahead):
    """0x432d1 : new object s of the area at v : an asteroid (classes 16h-1Bh at random) or a mine (15h). Ahead of the
    player : towards where he will be, fast enough to meet him there ; else towards the area's centre, its axes at random,
    moved back by up to 1000 along its front."""
    area = m.w(FIELD)
    c = m.random(5) + 0x16 if m.w(area) == 5 else 0x15
    w.create(m, s, c, -1)
    m.svec(POS + 12 * s, v)
    if c == 0x15:
        ahead = 0
        w.look_at(m, s, m.vec(POS))
        turn(m, s, 1)
        sp = 2
    elif ahead:
        di = m16(m.b(0x84A) + m.random(0xF))
        x = m.random(far_ahead(m))
        di = max(0x2D if m.w(DEMO) else 7, m16(di - x))
        p = add(m.vec(POS), times(m.vec(SPEED), s32(di << 8)))
        w.look_at(m, s, p)
        d = w.whole(w.length(m, sub(p, m.vec(POS + 12 * s))))
        q = max(3, m16(di - w.rand(m) * 5 // 0x8000))
        sp = m16(int(d / q))
    else:
        w.look_at(m, s, m.vec(area + 2))
        turn(m, s, 1)
        sp = 0 if w.rand100(m) < 0x14 else drift(m)
    if w.enemy_near(m, 0, 0x3E80):
        sp = 0
    m.svec(SPEED + 12 * s, times(m.vec(FRONT + 12 * s), s32(sp << 8)))
    if not ahead:
        k = m16(m.random(0x3E8) << 8)                   # (c is never 5 : 5DCh never taken)
        m.svec(POS + 12 * s, sub(m.vec(POS + 12 * s), times(m.vec(FRONT + 12 * s), k)))
    if c == 0x15:
        for j in range(3):
            snap(m, POS + 12 * s + 4 * j, 200)
    m.sb(w.LAUNCHED + s, 0)
    m.sw(SPIN + 2 * s, 0)
    m.sw(NUMBER, m.w(NUMBER) + 1)


def spot(m):
    """0x435e4 : where a new object goes : ahead of the player (the work frame : his axes turned at random, more on the side
    he turns to), at BEAh ; beyond 3000 from him and inside the area -> (ok, v, ahead) ; ahead : the front view's cone (84B,
    84C) or 5 to 20 degrees, at random."""
    loop.copy_frame(m, 0, WORK)
    m.svec(POS + 12 * WORK, m.vec(POS))
    si = loop.random_sign(m, 0x14)
    di = loop.random_sign(m, 0x23)
    if m.w(VIEW) == 0:
        ahead = m.b(0x84B) < si < m.b(0x84C) and abs(di) < 0x13 and w.rand100(m) < 0x3C
    else:
        ahead = 5 < abs(si) < 0x14 and 5 < abs(di) < 0x14 and w.rand100(m) < 0x1E
    si = m16(si + interp(-15, 15, m.w(0x60D6), -150, 150))
    di = m16(di + interp(-15, 15, m.w(0x6162), -150, 150))
    k = 12 * WORK
    r, a = f.rotate(m.t, di, m.vec(RIGHT + k), m.vec(FRONT + k), yaw=True)
    m.svec(RIGHT + k, r)
    m.svec(FRONT + k, a)
    t, a = f.rotate(m.t, si, m.vec(TOP + k), m.vec(FRONT + k))
    m.svec(TOP + k, t)
    m.svec(FRONT + k, a)
    v = ai.shift(m, m.vec(POS + k), m.vec(FRONT + k), 0xBEA)
    ok = not within(m, m.vec(POS), v, 0xBB8) and inside(m, m.w(FIELD), v)
    return ok, v, 1 if ahead else 0


def new(m):
    """0x437c6 : a new object of the area -> its number, -1 if none."""
    s = loop.free_slot(m)
    if s == -1:
        return -1
    ok, v, ahead = spot(m)
    if not ok:
        return -1
    place(m, s, v, ahead)
    recorder(m)
    return s


def keep(m, s):
    """0x4378b : s still near enough the player (nearer if not seen, the more so as he goes fast)."""
    r = interp(0, 0x14, m.w(PSPEED), 0x10CC, 0xC1C) if m.w(SCREEN_X + 2 * s) == m16(HIDDEN) else 0x10CC
    return within(m, m.vec(POS), m.vec(POS + 12 * s), r)


def rush(m, s):
    """0x43838 : a mine towards where the player will be."""
    w.look_at(m, s, add(m.vec(POS), times(m.vec(SPEED), 0x1400)))
    m.svec(SPEED + 12 * s, add(m.vec(SPEED + 12 * s), times(m.vec(FRONT + 12 * s), 0x1400)))
    if m.w(0x8FCB) == 0:
        recorder(m)


def follow(m, s, k):
    """0x438cf : place k, object s : one image in 20 ; taken out when far ; a mine seen, near and slow : rushes."""
    c = m.w(IMAGES)
    if c - int(c / 20) * 20 != k:
        return
    if not keep(m, s):
        gone(m, s)
    elif (m.w(W641E + 2 * s) == 0x15 and m.w(SCREEN_X + 2 * s) != m16(HIDDEN) and m.w(DEPTH + 2 * s) & 0xFFFF > 0x5DC
          and ai.speed(m, s) < 0x14):
        rush(m, s)


def step(m):
    """0x439ae : each image inside an area (scenery 0x48b27)."""
    if m.w(DEMO):
        raise NotModelled("0x43935 : the credits' field")
    m.sw(PSPEED, ai.speed(m, 0))
    di = -1
    for k in range(20):
        b = m.b(PLACES + k)
        if b != -1:
            follow(m, b, k)
        else:
            di = k
    if di != -1 and m.random(0xD7) < m16(m.w(PSPEED) + 0x1E):
        m.sb(PLACES + di, new(m))


def enter(m, k):
    """0x43a16 : the player enters area k : three objects (places 1 to 3)."""
    leave(m)
    m.sw(FIELD, FIELDS + 20 * k)
    for j in (1, 2, 3):
        m.sb(PLACES + j, new(m))


def areas(m):
    """0x43a8b : every 16 steps, the area the player enters or leaves."""
    if m.w(DEMO):
        return
    if m.w(FIELD) == 0:
        for k in range(m.w(NFIELDS)):
            if inside(m, FIELDS + 20 * k, m.vec(POS), 0x10CC):
                enter(m, k)
                return
    elif not inside(m, m.w(FIELD), m.vec(POS), 0x10CC):
        leave(m)


def dust_fades(m, s):
    """0x43819 : inside an area, the dust is not put back."""
    if m.w(loop.TYPE + 2 * s) == 4:
        m.sw(loop.TYPE + 2 * s, 0)
