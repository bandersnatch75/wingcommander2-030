#!/usr/bin/env python3
# The views from outside of the flight in WC2.EXE (the keys of 0x6658 ; the views' change 0x48451 and camera 0x47a0e : loop.py) :
# F5 the camera chasing the player (view 5 ; again : the slow camera, 938B), F6 the wing (view 15, 0x2b6c0 : the whole screen with
# enough memory), F7 beside the player at his target (view 8, 0x47f2e ; no target : the front view), F9 the camera chasing the next
# ship of 0-9 (0x5afd, 0x483ce(5, it)). Checked by test_views.py ; reference of src/views.i.
import flight as f
import loop
import weapons as w
from flight import s32, m16, POS, SPEED, TOP, FRONT, RIGHT, TYPE
from loop import CAM, VIEW

SEEN = 0x43C7                       # (byte : the object the views from outside look at)
LEVEL = 0x7C5C                      # (a vector : the right and top the wing's camera starts from)
TEMP = 69                           # (an object the wing's camera is placed with)
SHIP = 12                           # (types 12 and above : ships)


def ships(m):
    return [i for i in range(10) if m.w(TYPE + 2 * i) >= SHIP]


def ldiv(a, n):
    """A long divided by an int, as C (towards zero)."""
    q = abs(a) // abs(n)
    return s32(q if (a < 0) == (n < 0) else -q)


def next_ship(m):
    """0x5afd : SEEN = the next object of 0-9 after it that is a ship."""
    k = m.b(SEEN)
    while True:
        k = k + 1 if k + 1 <= 9 else 0
        if m.w(TYPE + 2 * k) >= SHIP:
            m.sb(SEEN, k)
            return


def offset(m, obj, a, b, c):
    """0xda64 : the place of obj + a, b, c along its right, top, front."""
    v = m.vec(POS + 12 * obj)
    for axis, n in ((RIGHT, a), (TOP, b), (FRONT, c)):
        if n:
            v = loop.add(v, loop.times(f.normalise(m.t, m.vec(axis + 12 * obj)), s32(n << 8)))
    return v


def wing(m, start):
    """0x2b6c0(start) : the camera on the ships of 0-9 : their centre, beside it at 9/8 of the farthest's distance + 700 (the
    player's if the farthest is beyond 8000 ; one ship : 400 right, top and front of the player, 1200), a quarter of it to the right,
    150 up, looking at the player first, then at the centre (the player beyond 10000). start : the cockpit's picture (6 : the whole
    screen ; 4 with little memory : not here), the camera still."""
    level = m.vec(LEVEL)
    if start:
        import radio
        if radio.talking(m):                                # (0x5a47 : the talk ends ; its sound buffer given back)
            radio.talk_end(m)
        loop.cockpit(m, 6)
        m.svec(SPEED + 12 * CAM, [0, 0, 0])
    them = ships(m)
    n = len(them)
    if n > 1:
        centre = [0, 0, 0]
        for i in them:
            centre = [s32(c + ldiv(p, n)) for c, p in zip(centre, m.vec(POS + 12 * i))]
        most, player = 0x4B000, None
        for i in reversed(them):
            d = s32(m.t.length(loop.sub(m.vec(POS + 12 * i), centre)))
            if d > most:
                most = d
            if i == 0:
                player = d
        assert player is not None, "0x2b6c0 : the player is not a ship"
        far = player if most > 0x1F4000 else most
    else:
        most = far = 0x4B000
        centre = offset(m, 0, 400, 400, 400)
    far = s32((far >> 3) * 9 + 0x2BC00)
    t = 12 * TEMP
    m.svec(POS + t, centre)
    m.svec(RIGHT + t, level)
    m.svec(TOP + t, level)
    w.look_at(m, TEMP, m.vec(POS))
    m.svec(POS + t, loop.add(m.vec(POS + t), loop.times(m.vec(RIGHT + t), far >> 2)))
    m.svec(POS + t, loop.add(m.vec(POS + t), loop.times(m.vec(TOP + t), 0x9600)))
    m.svec(POS + t, loop.add(m.vec(POS + t), loop.times(m.vec(FRONT + t), far)))
    k = 12 * CAM
    m.svec(POS + k, m.vec(POS + t))
    m.svec(RIGHT + k, level)
    m.svec(TOP + k, level)
    w.look_at(m, CAM, centre if most < 0x271000 else m.vec(POS))


def at_target(m):
    """0x47f2e : the camera 300 right of the player, then 600 back from his target, looking at it ; no target : the front view
    (0x48451(0, 0))."""
    t = m.b(w.TARGET)
    if t == -1:
        loop.change_view(m, 0, 0)
        return
    k = 12 * CAM
    m.svec(POS + k, loop.add(m.vec(POS), loop.times(m.vec(RIGHT), 0x12C00)))
    v = f.normalise(m.t, loop.sub(m.vec(POS + 12 * t), m.vec(POS + k)))
    m.svec(FRONT + k, v)
    m.svec(POS + k, loop.add(m.vec(POS + k), loop.times(v, s32(0xFFFDA800))))
    for a, u in zip((RIGHT, TOP, FRONT), f.reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, u)


def key(m, k, new):
    """0x6658's F5, F6, F7 (a turret left first, 0x45600 ; F7 : with a target) and F9 (once : the next ship chased, 0x483ce)."""
    if k != 0x43 and m.w(0x90C7) == 1:
        import jumps
        jumps.turret_off(m)
    if k == 0x41 and m.b(w.TARGET) == -1:
        return
    if k == 0x43:
        if not new:
            return
        m.sw(0xDC, 0)
        next_ship(m)
        if m16(m.w(0x8F1)) >= 8:                            # (0x483ce)
            m.sw(VIEW, -1)
            loop.change_view(m, 5, m.b(SEEN))
        return
    m.sw(0xDC, 0)
    loop.change_view(m, {0x3F: 5, 0x40: 15, 0x41: 8}[k], 0)
