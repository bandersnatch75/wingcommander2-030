#!/usr/bin/env python3
# Asteroid and mine fields (overlay 0x48610, stub 0x121b) : areas recorded by a
# wave (0x49150 : table CDF6, 0x14 bytes : type 0x16 asteroids / 0x17 mines, centre, radius (+0xE,
# +0x10), number (+0x12) ; BFF6 areas), area where the player is (C362, 0x49196, every 16
# steps), objects created around him and replaced along the flight (0x490b7, from the scenery 0x2a9a6 :
# 20 places 6610, objects 10-60), given back when he moves away (0x48fcb). Mines (ship_class 0x21) : they
# rush at the player (0x48f3e).
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402
from ia import (POS, SPEED, RIGHT, TOP, FRONT, TYPE, CLASS, SCREEN_X, pv, random,  # noqa: E402
                percent, maxi, mini, fmul, s32, m16, v_plus, v_times)

ZONES, NZONES, ZONE = 0xCDF6, 0xBFF6, 0xC362
PLACES = 0x6610                          # 20 bytes : objects of the field (-1 : free)
PLAYER_SPEED, NUMBER = 0x39A2, 0x39A4  # speed of the player (0x2d1ed), objects of the field
O3F = 0x3F                               # computation object (place of a new object)


def F_49150(m, typ, v, r, n):
    """Area of the wave : type, centre v, radius r (twice), number n ; 7 at most."""
    if m.w(NZONES) >= 7:
        return
    z = ZONES + 0x14 * m.w(NZONES)
    m.sw(z, typ)
    m.svec(z + 2, v)
    m.sw(z + 0x10, r)
    m.sw(z + 0xE, r)
    m.sw(z + 0x12, n)
    m.sw(NZONES, m.w(NZONES) + 1)


def F_4879a(m, s):                       # object of the field given back
    ia.F_286e6(m, s)
    m.sw(NUMBER, maxi(0, m16(m.w(NUMBER) - 1)))


def F_487be(m):                          # area left : objects of the field given back
    for k in range(20):
        F_4879a(m, m.b(PLACES + k))
        m.sb(PLACES + k, -1)
    m.sw(ZONE, 0)


def F_487e5(m):
    return abs(0x19 - m.w(PLAYER_SPEED)) * 2


def F_487f8(m):
    return mini(0x14, m16(random(m, 7) + 0xA))


def F_48818(m, s, go_back):
    """Axes of s permuted at random (one chance in two in each direction), front flipped one time
    in two if asked."""
    d, h, a = m.vec(RIGHT + 12 * s), m.vec(TOP + 12 * s), m.vec(FRONT + 12 * s)
    if percent(m) < 0x32:
        d, a, h = a, h, d
    else:
        h, a, d = a, d, h
    m.svec(RIGHT + 12 * s, d)
    m.svec(TOP + 12 * s, h)
    m.svec(FRONT + 12 * s, a)
    if go_back and percent(m) < 0x32:
        ia.v_neg(m, FRONT + 12 * s)


def F_48964(m, a, n):                    # word a brought to a multiple of n (signed remainder)
    v = m.w(a)
    r = abs(v) % n * (1 if v >= 0 else -1)
    m.sw(a, m16(v - r))


def F_4897a(m, s, v, ahead):
    """New object s of the field at v : asteroid (ship_class 0x22-0x26 at random) or mine (0x21).
    ahead : place ahead of the player (heading towards his future position, speed to meet him there) ;
    else heading towards the centre of the area, random axes, moved back by at most 1000 x front."""
    z = m.w(ZONE)
    t = random(m, 5) + 0x22 if m.w(z) == 0x16 else 0x21
    ia.F_2cacc(m, s, t, -1)
    m.svec(pv(s), v)
    if t == 0x21:
        ahead = 0
        ia._orient(m, s, m.vec(POS))
        F_48818(m, s, 1)
        di = 2
    elif ahead:
        a = random(m, 0xF)
        c = m.b(0xBFF4)
        b = m.b(0x39A6 + c) if c < 4 else 0x41
        n = m16(a + b)
        x = random(m, F_487e5(m))
        n = maxi(0x2D if m.w(0x660E) else 7, m16(n - x))
        p = [fmul(c_, s32(n << 8)) for c_ in m.vec(SPEED)]
        p = [s32(a_ + b_) for a_, b_ in zip(m.vec(POS), p)]
        ia._orient(m, s, p)
        d = ia.en_word(m.t.length([s32(b_ - a_) for a_, b_ in zip(p, m.vec(pv(s)))]))   # (0x27db2)
        q = maxi(3, m16(n - percent5(m)))
        di = int(d / q)
    else:
        ia._orient(m, s, m.vec(z + 2))
        F_48818(m, s, 1)
        di = 0 if percent(m) < 0x14 else F_487f8(m)
    if F_21bfa(m, 0, 0x3E80):
        di = 0
    m.svec(SPEED + 12 * s, [fmul(c_, s32(di << 8)) for c_ in m.vec(FRONT + 12 * s)])
    if not ahead:
        k = m16(random(m, 0x3E8) << 8)
        t_ = [fmul(c_, k) for c_ in m.vec(FRONT + 12 * s)]
        m.svec(pv(s), [s32(a_ - b_) for a_, b_ in zip(m.vec(pv(s)), t_)])
    if t == 0x21:
        for k in range(3):
            F_48964(m, pv(s) + 4 * k, 200)
    m.sb(0xAE75 + s, 0)
    m.so(0xBB8E, s, 0)
    m.sw(NUMBER, m.w(NUMBER) + 1)


def percent5(m):                        # (rand() x 5) / 0x8000
    return ia.c_rand(m) * 5 // 0x8000


def F_21bfa(m, i, r):
    import instruments
    return instruments.F_21bfa(m, i, r)


def F_48c7b(m, z, p):                    # point p inside the area z (radius + 0x10CC) ?
    return ia.F_2840a(m, z + 2, p, m16(m.w(z + 0xE) + 0x10CC))


def F_48c9c(m, z, p):                    # point p inside the area z ?
    return ia.F_2840a(m, z + 2, p, m.w(z + 0xE))


def F_48cb9(m):
    """Place of a new object : ahead of the player (object 0x3F : his axes, turned at random and
    according to his rotation speeds), at 0xBEA ; beyond 3000 from him and inside the area -> (v, ahead) ;
    ahead : cone of the player's ship_class (39AA) or frame 5-20, at random -> encounter."""
    ia.F_27bc4(m, 0, O3F)
    m.svec(pv(O3F), m.vec(POS))
    si = ia.F_44de3(m, 0x14)
    di = ia.F_44de3(m, 0x23)
    c = m.b(0xBFF4)
    if m.w(0x6624) == 0 and c <= 3:
        ahead = (m.b(0x39AA + 2 * c) < si and m.b(0x39AB + 2 * c) > si and abs(di) < 0x13
                  and percent(m) < 0x3C)
    else:
        ahead = (5 < abs(si) < 0x14 and 5 < abs(di) < 0x14 and percent(m) < 0x1E)
    ahead = 1 if ahead else 0
    si = m16(si + ia.F_46435(m, -15, 15, m.w(0xBF42), -150, 150))
    di = m16(di + ia.F_46435(m, -15, 15, m.w(0xBD9A), -150, 150))
    import flight
    d, a = flight.rotate(m.t, di, m.vec(0xB1AA), m.vec(0xB7AA), yaw=True)
    m.svec(0xB1AA, d)
    m.svec(0xB7AA, a)
    h, a = flight.rotate(m.t, si, m.vec(0xB4AA), m.vec(0xB7AA))
    m.svec(0xB4AA, h)
    m.svec(0xB7AA, a)
    v = ia._shift(m, m.vec(pv(O3F)), m.vec(FRONT + 12 * O3F), 0xBEA)
    ok = not ia.F_8ee0(m, [s32(b - a) for a, b in zip(m.vec(POS), v)], 0xBB8)
    if ok:
        ok = ia.F_8ee0(m, [s32(b - a) for a, b in zip(m.vec(m.w(ZONE) + 2), v)],
                       m.w(m.w(ZONE) + 0xE))
    return (1 if ok else 0), v, ahead


def F_48ed8(m):                          # new object of the field -> its number, -1 else
    s = ia.F_286b8(m)
    if s == -1:
        return -1
    ok, v, ahead = F_48cb9(m)
    if not ok:
        return -1
    F_4897a(m, s, v, ahead)
    return s


def F_48e80(m):                          # radius kept according to the speed
    return ia.F_46435(m, 0, 0x14, m.w(PLAYER_SPEED), 0x10CC, 0xC1C)


def F_48ea0(m, s):                       # s still close enough to the player ?
    r = F_48e80(m) if m.o(SCREEN_X, s) == -0x7FFF else 0x10CC
    return ia.F_2840a(m, POS, pv(s), r)


def F_48f3e(m, s):                       # mine : heading at the future position of the player
    p = [s32(a + b) for a, b in zip(m.vec(POS), [fmul(c, 0x1400) for c in m.vec(SPEED)])]
    ia._orient(m, s, p)
    t = [fmul(c, 0x1400) for c in m.vec(FRONT + 12 * s)]
    m.svec(SPEED + 12 * s, [s32(a + b) for a, b in zip(m.vec(SPEED + 12 * s), t)])


def F_48fcb(m, s, k):
    """Place k, object s : once every 20 frames (C752), given back if it is too far ; mine
    on screen big enough (B862 > 1500) and slow : heading at the player."""
    c = m.w(0xC752)
    if c - int(c / 0x14) * 0x14 != k:
        return
    if not F_48ea0(m, s):
        F_4879a(m, s)
    elif (m.o(CLASS, s) == 0x21 and m.o(SCREEN_X, s) != -0x7FFF and m.o(0xB862, s) & 0xFFFF > 0x5DC
          and ia.F_2d1ed(m, s) < 0x14):
        F_48f3e(m, s)


def F_49033(m):
    """The field of the attract demo's credits (660E) : the player at the camera's place, with its axes,
    the speed 100 forwards ; the area's centre at the camera (the field follows it)."""
    k = ia.CAMERA_OBJECT
    m.sw(PLAYER_SPEED, 0x64)
    m.svec(pv(0), m.vec(pv(k)))
    for a in (RIGHT, TOP, FRONT):
        m.svec(a, m.vec(a + 12 * k))
    m.svec(SPEED, [fmul(c, 0x64 << 8) for c in m.vec(FRONT)])
    m.svec((m.w(ZONE) + 2) & 0xFFFF, m.vec(pv(k)))


def F_490b7(m):
    """Each scenery frame inside an area : places of the field followed (0x48fcb) ; a free place :
    new object, all the more often as the player goes fast."""
    di = -1
    if m.w(0x660E):
        F_49033(m)
    else:
        m.sw(PLAYER_SPEED, ia.F_2d1ed(m, 0))
    for k in range(20):
        b = m.b(PLACES + k)
        if b != -1:
            F_48fcb(m, b, k)
        else:
            di = k
    if di != -1 and random(m, 0xD7) < m16(m.w(PLAYER_SPEED) + 0x1E):
        m.sb(PLACES + di, F_48ed8(m))


def F_49123(m, k):                       # entering area k : first three objects
    F_487be(m)
    m.sw(ZONE, ZONES + 0x14 * k)
    for si in (1, 2, 3):                 # (indices 1 to 3 : increment before the write)
        m.sb(PLACES + si, F_48ed8(m))


def F_49196(m):
    """Every 16 steps : entering an area (0x49123), or leaving the area (0x487be)."""
    if m.w(0x660E):
        return
    if m.w(ZONE) == 0:
        for k in range(m.w(NZONES)):
            if F_48c7b(m, ZONES + 0x14 * k, POS):
                F_49123(m, k)
                return
    elif not F_48c7b(m, m.w(ZONE), POS):
        F_487be(m)


def F_48f22(m, s):                       # inside an area, the dust (type 4) fades out
    if m.o(TYPE, s) == 4:
        m.so(TYPE, s, 0)


def F_283ee(m, a, n):                    # vector a brought to length n (integer)
    ia.v_norm(m, a)
    v_times(m, a, s32(n << 8), a)


def F_4868f(m, j, v):
    """Fragment (ship_class 0x28) of asteroid j, shot by j : at the edge of j in the direction v (half
    radius), heading v turned at random (yaw then pitch, +-20), speed of j + 0 to 5."""
    s = ia.F_286b8(m)
    if s == -1:
        return
    ia.F_2cacc(m, s, 0x28, j)
    m.so(0xBB8E, s, 0x28)
    m.sb(0xC30E + s, j)
    r = m.o(ia.RADIUS, j) >> 1
    v = [fmul(c, s32(r << 8)) for c in ia.flight.normalise(m.t, v)]      # (0x283ee)
    m.svec(pv(s), [s32(a + b) for a, b in zip(m.vec(pv(j)), v)])
    m.svec(FRONT + 12 * s, v)
    ia.F_27c33(m, s)
    ia._rotate_object(m, s, ia.F_44de3(m, 0x14), "yaw")
    ia._rotate_object(m, s, ia.F_44de3(m, 0x14), "pitch")
    m.svec(SPEED + 12 * s, m.vec(FRONT + 12 * s))
    n = m16(ia.F_2d1ed(m, j) + ia.F_ae23(m, 5, 0))
    F_283ee(m, SPEED + 12 * s, n)


def F_2b816(m, j, n):
    """Asteroid j hit : one chance in n, it breaks into 2 or 3 fragments (speed of j) and
    explodes ; else one chance in 8, one fragment (along the impact C6B2)."""
    if random(m, m16(n - 1)) == 0:
        for _ in range(random(m, 1) + 2):
            F_4868f(m, j, m.vec(SPEED + 12 * j))
        ia.F_2e7c5(m, -1, j)
    elif random(m, 7) == 0:
        F_4868f(m, j, m.vec(0xC6B2))
