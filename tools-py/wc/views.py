#!/usr/bin/env python3
# The views from outside of the flight in WC2.EXE (the keys of 0x6658 ; the views' change 0x48451 and camera 0x47a0e : loop.py) :
# F5 the camera chasing the player (view 5 ; again : the slow camera, 938B), F6 the wing (view 15, 0x2b6c0 : the whole screen with
# enough memory), F7 beside the player at his target (view 8, 0x47f2e ; no target : the front view), F9 the camera chasing the next
# ship of 0-9 (0x5afd, 0x483ce(5, it)), F8 the missile camera on or off (46DA ; on : a missile fired by Return is followed, view 7,
# 0x487f2 and 0x47ddc, until 20 steps after its end). Checked by test_views.py ; reference of src/views.i.
import flight as f
import loop
import weapons as w
from flight import s32, m16, fdiv, POS, SPEED, TOP, FRONT, RIGHT, TYPE, W641E, HELD
from loop import CAM, VIEW

SEEN = 0x43C7                       # (byte : the object the views from outside look at)
LEVEL = 0x7C5C                      # (a vector : the right and top the wing's camera starts from)
TEMP = 69                           # (an object the wing's camera is placed with)
SHIP = 12                           # (types 12 and above : ships)
MCAM = 0x46DA                       # (the missile camera on, F8)
CLOSING, GONE = 0xCDF2, 0xCDF6      # (view 7 : the divisor of the camera's move to the missile / 2 ; steps since its end)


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
    """0x6658's F5, F6, F7 (a turret left first, 0x45600 ; F7 : with a target), F8 (once : the missile camera on or off, its message)
    and F9 (once : the next ship chased, 0x483ce)."""
    if k != 0x43 and m.w(0x90C7) == 1:
        import jumps
        jumps.turret_off(m)
    if k == 0x42:
        if new:
            import radio
            m.sw(0xDC, 0)
            m.sw(MCAM, m.w(MCAM) ^ 1)
            on = m.w(MCAM) != 0
            radio.line(m, radio.cstr(m, 0x314 if on else 0x326), m.b(0x8A86 if on else 0x8A88) & 0xFF, 20)
        return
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


def missile_start(m):
    """0x487f2 (0x48451(7), its own part) : the camera 600 right of the player's missile, looking at it, the player's top, still."""
    i, k = m16(m.w(w.MISSILE)), 12 * CAM
    p = m.vec(POS + 12 * i)
    m.svec(POS + k, loop.add(p, loop.times(m.vec(RIGHT + 12 * i), 0x25800)))
    m.svec(TOP + k, m.vec(TOP))
    m.svec(FRONT + k, loop.sub(p, m.vec(POS + k)))
    for a, u in zip((RIGHT, TOP, FRONT), f.reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, u)
    m.svec(SPEED + k, [0, 0, 0])
    m.sw(CLOSING, 0x20)
    m.sw(GONE, 0)


def missile_camera(m):
    """0x47ddc, the camera of view 7 : at the missile (still guided, 6FFE) : beyond 300 (850 for class 13h) a fraction of the way
    (CLOSING / 2, from 16 down to 4), else to 250 (800) from it ; its end : still, the front view 21 steps later."""
    i, k = m16(m.w(w.MISSILE)), 12 * CAM
    if i == -1:
        m.svec(SPEED + k, [0, 0, 0])
        gone = m16(m.w(GONE))
        m.sw(GONE, gone + 1)
        if gone > 20:
            loop.change_view(m, 0, 0)
    else:
        near = 800 if m.w(W641E + 2 * i) == 0x13 else 250
        v = loop.sub(m.vec(POS + 12 * i), m.vec(POS + k))
        if m.w(HELD + 2 * i):
            if s32(m.t.length(v)) > (near + 50) << 8:
                d = s32((m16(m.w(CLOSING)) >> 1) << 8)
                m.svec(SPEED + k, [fdiv(c, d) for c in v])
                m.sw(CLOSING, max(m16(m.w(CLOSING)) - 1, 8))
            else:
                u = loop.times(f.normalise(m.t, v), s32(-near << 8))
                m.svec(SPEED + k, loop.add(v, u))
        m.svec(FRONT + k, v)
        for a, u in zip((RIGHT, TOP, FRONT), f.reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
            m.svec(a + k, u)
    m.svec(POS + k, loop.add(m.vec(POS + k), m.vec(SPEED + k)))
