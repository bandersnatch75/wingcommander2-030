#!/usr/bin/env python3
# Model of the weapons of WC2.EXE (docs/analysis.md, "Weapons") : guns and missiles fired, shots and missiles in flight,
# collisions, shields, armour, damaged systems, explosions, debris, smoke ; then the timers (0x48e4b) and the step of the
# objects (0x4942a), which hold all of it. Works on a flight.Mem ; addresses in comments : offsets in WC2.EXE.
# Checked against the original by test_weapons.py ; reference of src/weapons.i.
# Left out (later stages) : AI of the ships and their turrets, radio (its orders are written, 6E96), sounds, messages of the
# cockpit, end of a wave, ejection of a wingman, ships that leave or enter.
import flight as f
import sounds
import loop
import radio as rd
from flight import (s32, m16, div16, fmul, fdiv, dot, normalise, reorthonormalise, random3, record, POS, SPEED, RIGHT, TOP, FRONT,
                    TYPE, STATE, SIDE, PITCH, YAW, ROLL, W641E, SPIN, HELD, SKILL, CLASS, CLASSES, RECORD, DRAW, SETPOINT, FUEL,
                    VMAX, DAMAGE, AIM_PITCH, AIM_YAW, AIM_ROLL, FLAGS)
from loop import (SCREEN_X, DEPTH, ANGLE, MIRROR, IMAGE, LOADED, RADIUS, SIZE, HIDDEN, VIEW, STEPS, NAV, OWNER, TOUCHED,
                  HULL, POINTER, CAM, NVIEW, add, sub, times, neg, copy_frame, random_vector, random_sign, free_slot, countdown)

SHIELD, SHIELD_MAX, ARMOUR = 0x6680, 0x6658, 0x66A8     # words : front, rear ; armour : front, rear, left, right
ENERGY, SLOTS, SLOT = 0x66F8, 0x67D4, 0xA1             # weapons of a ship : number, then 10 bytes each :
S_KIND, S_AT, S_OFF, S_CLASS = 1, 3, 9, 10              # kind (word), place (3 words), not chosen (byte), class (byte)
TARGET, LAUNCHED, BORN = 0x6FF4, 0x5EEC, 0xC432
GAP, TO, TO_N = 0x43EC, 0x43F8, 0xB39A                  # vectors : to the object touched ; to the object aimed at, the same normalised
AHEAD, SEEN_FROM, RANGE = 0x4404, 0x4406, 0x4408       # cosines x 100, distance
MISSILE, WINGMAN = 0x4689, 0x468B                       # missile of the player in flight ; wingman of the player
GUN, MISSILES = 0x46C7, 0x46C9                          # gun chosen (80h : all), slot of the missile chosen
NERVES = 0xC52C                                         # 0 to 10 : the better the player does, the stronger the enemies
SCREEN_MODE = 0x46AE                                    # stack of the modes of the screen (instruments.py)
END, SCRIPT, DELAY = 0xB0, 0x5E1A, 0x5EA6
AUTO = 0xAE                                         # 4 : the autopilot's leaps (autopilot.MODE)
asked = loop.asked                                      # what the display and the sound have to do


def pilot(m, i):
    """AI of the ships : ai.py, once imported, puts its functions in the place of these three."""


buoy = tail_turret = no_pilot = pilot
TAIL_DI = 0                                             # (ai.tail_turret : a register that the original never wrote)


box_of = None      # (m, i, clip) -> the box of object i's image (scale.box), None : outside ; None here : the tests without images


def seen(m, i):
    """0x42f60 : is the image of object i in the view ? Projected, and its box (SUPERTM's entry DF1E : the image at the place of
    the screen + B1A, B1C ; IMAGE, 4C0E scale, 4880 angle, 4B82 flags) inside the clip of BD34 (the view's window). Without
    box_of (no images) : projected only."""
    if m.w(SCREEN_X + 2 * i) == m16(HIDDEN):
        return False
    if box_of is None:
        return True
    return box_of(m, i, tuple(m.w(0xBD38 + 2 * k) for k in range(4))) is not None


sound = f.play_at


def rand(m):
    """0x28e4 : generator of the C library (ABBA), 0 to 7FFF."""
    e = ((m.l(0xABBA) & f.M) * 0x15A4E35 + 1) & f.M
    m.sl(0xABBA, e)
    return (e >> 16) & 0x7FFF


def rand100(m):
    return rand(m) * 100 // 0x8000


def s8(x):
    return ((x + 0x80) & 0xFF) - 0x80


def rec(c):
    return (CLASSES + RECORD * c) & 0xFFFF


def whole(v):
    """0xdae6 : 24.8 -> integer, bounded."""
    if v < -0x7FFF00:
        return -0x8000
    return 0x7FFF if v > 0x7FFF00 else v >> 8


def length(m, v):
    return s32(m.t.length(v))


def fighter(m, i):
    return m.w(TYPE + 2 * i) == 12


def radio(m, i, n):
    """0xcb81 : message n asked of the ship i (said later by the radio)."""
    k = 2 * i
    if not 0 <= i < 10:
        return
    if m.w(TYPE + k) == 0 or m.w(0xAE):
        return
    if m.w(WINGMAN) != -1 and i == m.w(WINGMAN) and m.b(0x7B76):
        m.sb(0x6E96 + i, -1)
        return
    if m.w(TYPE + k) < 12:
        return
    if m.b(0x6E8C + i) != -1 or m.w(0x6E1E + k) in (m.w(0xB1D4), m.w(0x6EDC)) or m.w(SIDE + k) == 1:
        m.sb(0x6E96 + i, n)


# --- objects : birth, end -----------------------------------------------------------------------------
def remove(m, i):
    """0xf227."""
    k = 2 * i
    t, what = m.w(TYPE + k), m.w(W641E + k)
    m.sw(SCREEN_X + k, HIDDEN)
    m.sw(DEPTH + k, 0)
    for a in (NAV, WINGMAN):
        if m.w(a) == i:
            m.sw(a, -1)
    for j in range(20):
        if m.b(0x44CD + j) == i:
            m.sb(0x44CD + j, -1)
            break
    if i < 10:
        if t >= 13 or (t == 12 and what == 0x33):
            m.sl(POINTER + 4 * i, 0)                    # (0x7598 : its image given back)
        m.sw(SIDE + k, 2)
        m.sb(0x6E8C + i, -1)
        m.sb(0x6E96 + i, -1)
        m.sw(0x7012 + k, -1)
        m.sw(FLAGS + k, 0)                              # (0x403ce)
        m.sb(0x7058 + i, -1)
        m.sw(0x7062 + k, 0)
        for a in (LOADED, 0x6E46, 0x6E5A):
            m.sw(a + k, -1)
    m.sw(TYPE + k, 0)
    m.sl(POINTER + 4 * i, 0)


# class without image in memory -> the one that stands in for it
STAND_IN = {0x17: 0x16, 0x19: 0x18, 0x1B: 0x1A, 0x1F: 0x1D, 0x20: 0x23, 0x25: 0x24, 0x26: 0x24}


def create(m, s, c, owner, mission=False):
    """0x2bf7c(mission, owner, c, s) : object s becomes one of class c (mission : the class slot of the file c, 0x312fd) ;
    its place and speed are the caller's."""
    k = 2 * s
    m.sw(BORN + k, m.w(STEPS))
    m.sb(0x710C + s, 0)
    if mission:
        n = next((j for j in range(5) if m.w(rec(j) + 0x16) == c), 5)
        m.sb(CLASS + s, n)
        r = rec(n)
        m.sl(0x6536 + 4 * s, m.l(r + 0x2E))
        m.sl(POINTER + 4 * s, m.l(r + 0xEB))
        made(m, s, r, owner, c)
        return
    if c == 0x2E:
        m.sw(W641E + k, 0x2E)
        m.sw(TYPE + k, 4)
        return
    so2 = f.CAMPAIGN == 2
    if m.l(rec(c - 0xF if so2 and c == 0x41 else c) + 0xEB) == 0:   # (SO2 : kind 41h, its images those of 32h)
        c = 0x24 if so2 and c == 0x41 else STAND_IN.get(c, c)
    own = 0x2E if c == 0x3D else m.b(0x7C6E) if c == 0x3E else m.b(0x7C70) if c == 0x3F else c
    if so2 and c in (0x40, 0x41):                       # (SO2 : kinds 40h, 41h of the classes 31h, 32h)
        own = c - 0xF
    m.sb(CLASS + s, own)
    r = record(m, s)
    image = 0x1E3A if c == 14 else 0x1C54 if c == 13 else r
    m.sl(POINTER + 4 * s, m.l((image + 0xEB) & 0xFFFF) if c != 0x1C else m.l(0x2A89))
    made(m, s, r, owner, c)


def made(m, s, r, owner, c):
    """The rest of 0x2bf7c, from the record r of its class."""
    k = 2 * s
    t = m.w(r + 0x14)
    m.sw(W641E + k, m.w(r + 0x18))
    m.sw(TYPE + k, t)
    if t == 11:
        other = (m.w((SIDE + 2 * owner) & 0xFFFF) == 1 and owner != 0 and m.l(0x89C5) and m.l(0x89C9) and m.w(W641E + k) != 0x14)
        if other:
            m.sl(POINTER + 4 * s, m.l(0x89C5))
        m.sl(0x6536 + 4 * s, m.l(0x89C9) if other else m.l(r + 0x2E))
    for a, e in zip((RIGHT, TOP, FRONT), ((256, 0, 0), (0, 256, 0), (0, 0, 256))):      # (0xe6db)
        m.svec(a + 12 * s, e)
    for a in (PITCH, YAW, ROLL):
        m.sw(a + k, 0)
    m.sw(RADIUS + k, m.w(r + 0x1A))
    size = m.w(r + 0x1E)
    m.sw(SIZE + k, size * 8 if c in (13, 14) else size)
    for a in (HULL, MIRROR, ANGLE):
        m.sw(a + k, 0)
    m.sb(OWNER + s, owner)
    m.sb(TOUCHED + s, -1)
    if t < 11:
        if m.w(r + 0x2E) == 0:
            m.sw(IMAGE + k, m.w(r + 0x38))
        else:
            m.sb(DELAY + s, 1)
            m.sw(SCRIPT + k, 0)
            animate(m, s)
        return
    m.sw(IMAGE + k, 0)
    m.sb(TARGET + s, -1)
    if t < 12:
        return
    arm(m, s, r)


def arm(m, s, r):
    """The rest of 0x2bf7c, for a ship : shields, armour, fuel, weapons."""
    for n, a in ((0xDF, 0), (0xE1, 2)):
        m.sw(SHIELD + 4 * s + a, m.w(r + n))
        m.sw(SHIELD_MAX + 4 * s + a, m.w(r + n))
    for j, n in enumerate((0xE3, 0xE5, 0xE7, 0xE9)):
        m.sw(ARMOUR + 8 * s + 2 * j, m.w(r + n))
    m.sl(FUEL + 4 * s, m.l(r + 0x22))
    m.sb(0x67CA + s, 0)
    m.sb(0x67C0 + s, 0)
    speed_limit(m, s)
    m.sb(0x6E82 + s, 4)
    a = SLOTS + SLOT * s
    m.d[a:a + SLOT] = m.d[r + 0x3E:r + 0x3E + SLOT]
    for j in range(m.b(r + 0x3E)):                      # (0x2bf24 ; SO2 : the kind 40h of the class 31h)
        kind = m.w(a + S_KIND + 10 * j)
        m.sb(a + S_CLASS + 10 * j, 0x31 if kind == 0x40 and f.CAMPAIGN == 2 else kind)
    if s == 0:
        m.sw(MISSILES, -1)
        m.sw(GUN, -1)
        for n in range(m.b(a) - 1, -1, -1):
            if m.b(a + S_OFF + 10 * n):
                continue
            kind = m.w(a + S_KIND + 10 * n)
            if m.w(rec(m.b(a + S_CLASS + 10 * n)) + 0x14) != 8:
                m.sw(MISSILES, n)
            else:
                m.sw(GUN, 0x80 if m.w(GUN) not in (-1, kind) else kind)
    m.sw(0x9129 + 2 * s, turret(m, s))
    m.sw(ENERGY + 2 * s, 100)
    m.sb(0x6720 + s, -1)


def turret(m, i):
    """0x2badc : has the ship a turret (kind 11) ?"""
    a = SLOTS + SLOT * i
    return int(any(m.w(a + S_KIND + 10 * j) == 11 for j in range(m.b(a))))


def animate(m, s):
    """0x499c0 : script of the class (+2E) : a word per image : bits 0-5 image or change of size (bit 10 : larger, 11 :
    smaller, by 64ths), bits 6-7 mirrors ; 9xxx : goes to word xxx ; Axxx : end of the object. (A far pointer for the
    ships : never called for them.)"""
    k = 2 * s
    r = record(m, s)
    p = m.w(r + 0x2E) & 0xFFFF
    if p == 0:
        return
    m.sb(DELAY + s, m.b(DELAY + s) - 1)
    if m.b(DELAY + s) > 0:
        return
    m.sb(DELAY + s, m.b(r + 0x38))
    w = m.w(p + 2 * m.w(SCRIPT + k)) & 0xFFFF
    if w & 0xF000 == 0x9000:
        m.sw(SCRIPT + k, w & 0xFFF)
        w = m.w(p + 2 * (w & 0xFFF)) & 0xFFFF
        if m.w(SCREEN_X + k) != m16(HIDDEN) and m.w(W641E + k) in (0x20, 0x1F, 0x3D):
            sound(m, 0xD, s, -1)
    elif w & 0xF000 == 0xA000:
        remove(m, s)
        return
    size = m.w(SIZE + k) & 0xFFFF
    if w & 0xC00 == 0x400:
        m.sw(SIZE + k, size + (w & 63) * (size >> 6))
    elif w & 0xC00 == 0x800:
        m.sw(SIZE + k, size - (w & 63) * (size >> 6))
    else:
        w &= 63                                             # (the original loses the mirrors here)
        m.sw(IMAGE + k, w)
    m.sw(MIRROR + k, (w & 0xC0) >> 2)
    m.sw(SCRIPT + k, m.w(SCRIPT + k) + 1)


def animations(m, s):
    """0x49b09 : script of the explosions, debris, asteroids, mines ; a fighter whose hull is near its end smokes."""
    k = 2 * s
    t = m.w(TYPE + k)
    if t in (5, 6, 7, 9, 10):
        animate(m, s)
    if t != 12 or m.w(SCREEN_X + k) == m16(HIDDEN) or m.w(0x43C5) & 3:
        return
    if m.w(HULL + k) < (m.w(record(m, s) + 0x26) >> 1) - 1:
        return
    j = free_slot(m)
    if j < 0:
        return
    behind = times(m.vec(FRONT + 12 * s), -(m.w(RADIUS + k) << 8))
    m.svec(POS + 12 * j, add(add(m.vec(POS + 12 * s), behind), random_vector(m, 20)))
    m.svec(SPEED + 12 * j, [0, 0, 0])
    create(m, j, 0x28 + random3(m, 0, 2), s)
    m.sw(SIZE + 2 * j, m.w(SIZE + k))
    if random3(m, 0, 3) == 0:
        sound(m, 7, s, -2)


# --- speeds, forces -----------------------------------------------------------------------------------
def speed_limit(m, i):
    """0xd7ff : maximum speed (7030) : a quarter less for each damage of the engines ; 5 without fuel ; the set point
    follows."""
    old = m.w(VMAX + 2 * i)
    v = 5 if m.l(FUEL + 4 * i) <= 0 else m16((4 - m.b(0x67CA + i)) * f.speed_max(m, i)) >> 2
    m.sw(VMAX + 2 * i, v)
    if v != old:
        f.change_setpoint(m, i, 0)


def component(m, v, axis):
    """0xe211 : part of v along the axis."""
    k = fmul(length(m, v), dot(axis, normalise(m.t, v)))
    return times(axis, k)


def limit30(m, a):
    """0xf839."""
    m.sw(a, max(-30, min(30, m.w(a))))


def spin_lost(m, i):
    """0x2c6d7 : rotations beyond those of the ship : it may lose control (state 8), 5 to 11 steps."""
    k = 2 * i
    if i == 0 or m.w(STATE + k) == 9:
        return
    p = min(180, max(100, f.difficulty(m))) if f.scaled(m, i) else 100
    r = record(m, i)
    n = 0
    for o in (f.C_YAW, f.C_PITCH, f.C_ROLL):
        n = m16(n + div16(m16(m.w(r + o) * p), 100))
    v = m16(sum(abs(m.w(a + k)) for a in (PITCH, YAW, ROLL)))
    if recovers(m, i, div16(v, n)):
        return
    f.set_state(m, i, 8)
    m.sw(SPIN + k, m.random(6) + 5)


def recovers(m, i, _=0):
    """0x413ce : skill 5 and more : always ; else not once in skill + 5."""
    s = m.w(SKILL + 2 * i)
    return s >= 5 or m.random(s + 4) != 0


def turned(m, i, terms):
    for a, n in zip((ROLL, YAW, PITCH), terms):
        m.sw(a + 2 * i, m.w(a + 2 * i) + (n >> 8))
    for a in (PITCH, YAW, ROLL):
        limit30(m, a + 2 * i)


def push(m, at, force, i):
    """0xf36f : force on the object i at the vector at from its centre : rotations, then speed."""
    g = loop.frame(m, force, i)
    p = loop.frame(m, at, i)
    r = record(m, i)
    mass = m.w(r + 0x1C)
    k = fdiv(m.w(r + 0x3C) << 8, m.w(RADIUS + 2 * i) << 8)
    (x, y, z), (a, b, c) = p, g
    turned(m, i, [fdiv(s32(u), k) for u in (fmul(x, b) - fmul(y, a), fmul(x, c) - fmul(z, a), fmul(z, b) - fmul(y, c))])
    # in the original : 1.414 (16A) - distance of the point from each axis
    mass = s32(mass << 8)
    over = fmul(0x16A, mass)
    q = [fdiv(fmul(s32(0x16A - loop.hypot(m, u, v)), w), over) for u, v, w in ((y, z, a), (x, z, b), (x, y, c))]
    m.svec(SPEED + 12 * i, add(m.vec(SPEED + 12 * i), q))
    if fighter(m, i):
        spin_lost(m, i)


def twist(m, at, force, i):
    """0xf65e : the rotations only."""
    g = loop.frame(m, force, i)
    p = loop.frame(m, at, i)
    k = fdiv(m.w(record(m, i) + 0x3C) << 8, fmul(m.w(RADIUS + 2 * i) << 8, 0x123C))
    (x, y, z), (a, b, c) = p, g
    turned(m, i, [fdiv(s32(u), k) for u in (fmul(x, b) - fmul(y, a), fmul(x, c) - fmul(z, a), fmul(z, b) - fmul(y, c))])
    if fighter(m, i):
        spin_lost(m, i)


def blow(m, force, i):
    """0xf319 : speed + force / mass."""
    mass = s32(m.w(record(m, i) + 0x1C) << 8)
    m.svec(SPEED + 12 * i, add(m.vec(SPEED + 12 * i), [fdiv(c, mass) for c in force]))


def fit(v):
    """0x10952 : halved, at least once, until each component is within -F00 and F00."""
    while True:
        v = [c >> 1 for c in v]
        if all(-0xF00 <= c <= 0xF00 for c in v):
            return v


def look_at(m, i, p):
    """0xd9a5 : front of object i towards the point p."""
    k = 12 * i
    m.svec(FRONT + k, fit(sub(p, m.vec(POS + k))))
    for a, v in zip((RIGHT, TOP, FRONT), reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, v)


# --- distances and directions --------------------------------------------------------------------------
def near(m, v, r):
    """0x1085c : |v| <= r (integer)."""
    r = (r & 0xFFFF) << 8
    m.sw(0x10B2, r)
    m.sw(0x10B4, r >> 16)
    return all(abs(c) & f.M <= r for c in v) and m.t.length(v) <= r


def way_to(m, i, p):
    """0xe9df : vector from i to p (43F8), distance from the edge of i."""
    v = sub(p, m.vec(POS + 12 * i))
    m.svec(TO, v)
    return m16(whole(length(m, v)) - m.w(RADIUS + 2 * i))


def distance(m, i, j):
    """0xea1c : from edge to edge."""
    return m16(way_to(m, i, m.vec(POS + 12 * j)) - m.w(RADIUS + 2 * j))


def facing(m, i, j):
    """0xeaaf : distance (the radius of i counted twice : kept), cosine (x 100) of j seen from i, of i seen from j."""
    d = m16(way_to(m, i, m.vec(POS + 12 * j)) - m.w(RADIUS + 2 * i))
    v = normalise(m.t, m.vec(TO))
    m.sw(AHEAD, m16(m16(dot(v, m.vec(FRONT + 12 * i))) * 100) >> 8)
    m.sl(0xAB0, m.l(0xAB0) + 1)
    m.sw(RANGE, d - m.w(RADIUS + 2 * j))
    v = neg(v)
    m.svec(TO_N, v)
    m.sw(SEEN_FROM, m16(m16(dot(v, m.vec(FRONT + 12 * j))) * 100) >> 8)


def half_turn(a):
    """0xdbc6 : angle brought to -180..180."""
    a = a - int(a / 360) * 360
    a = a + 360 if a < -180 else a
    return a - 360 if a > 180 else a


def aim(m, i, v):
    """0xed1d : angles left to turn (6630, 661C) to face the direction v."""
    c = loop.frame(m, v, i)
    n, az, el = loop.spherical(m, c)
    if n == 0:
        return
    m.sw(AIM_YAW + 2 * i, half_turn(m16(-az)))
    m.sw(AIM_PITCH + 2 * i, half_turn(m16(-el)))


def full_ahead(m, i):
    m.sl(SETPOINT + 4 * i, m16(f.speed_max(m, i) + 10) << 8)


# --- firing -------------------------------------------------------------------------------------------
def steal_slot(m):
    """0x2bc26 : place for a shot of the player : a grain of dust, debris, a shot of another not seen, an asteroid or a mine
    not seen."""
    hidden = lambda i: m.w(SCREEN_X + 2 * i) == m16(HIDDEN)
    for ok in (lambda i, t: t == 4, lambda i, t: t == 6, lambda i, t: t == 8 and m.b(OWNER + i) != 0 and hidden(i),
               lambda i, t: t in (9, 10) and hidden(i)):
        for i in range(10, NVIEW):
            if ok(i, m.w(TYPE + 2 * i)):
                m.sw(SCREEN_X + 2 * i, HIDDEN)
                return i
    return -1


def appear(m, s, owner, c):
    """0x2bbe0."""
    if s != -1:
        create(m, s, c, owner)
        m.svec(POS + 12 * s, [0, 0, 0])
        m.svec(SPEED + 12 * s, [0, 0, 0])
    return s


def shot_slot(m, owner, c):
    """0x2bcee."""
    s = free_slot(m)
    if s < 0 and owner == 0 and 7 <= c < 11:
        s = steal_slot(m)
    return appear(m, s, owner, c)


def ship_slot(m):
    """0xf1d5."""
    return next((i for i in range(1, 10) if m.w(TYPE + 2 * i) == 0), -1)


def mount(m, i, slot):
    """0xefff : place of a weapon of ship i."""
    a = SLOTS + SLOT * i + 10 * slot + S_AT
    p = m.vec(POS + 12 * i)
    for j, axis in enumerate((RIGHT, TOP, FRONT)):
        n = m.w(a + 2 * j)
        p = [s32(x + n * c) for x, c in zip(p, m.vec(axis + 12 * i))]
    return p


def fire(m, slot, i):
    """0x2f267 : weapon slot of ship i ; returns the object fired, -1 if none."""
    a = SLOTS + SLOT * i + 10 * slot
    kind, c = m.w(a + S_KIND), m.b(a + S_CLASS)
    t, fired = m.w((rec(c if f.CAMPAIGN == 2 else kind) + 0x14) & 0xFFFF), kind    # (SO2 : the type of the slot's class)
    if kind == 12:
        fired, t = 7, 8
    if t == 11:
        if ship_slot(m) == -1:
            for j in range(1, 10):                      # (its decoys give their place)
                if m.w(TYPE + 2 * j) == 11 and m.w(W641E + 2 * j) == 0x14 and m.b(OWNER + j) == i:
                    destroy(m, j, j)
        s = ship_slot(m)
        if s != -1:
            appear(m, s, i, fired)
            m.sw(SIDE + 2 * s, 2)
    else:
        s = shot_slot(m, i, fired)
    if s == -1:
        return -1
    r, k, q = rec(c), 2 * s, 12 * s
    copy_frame(m, i, s)
    speed = 10
    if t == 8:
        m.sw(HULL + k, m.w(r + 0x26))
        speed = m.w(record(m, s) + f.C_SPEED)
        m.sw(ENERGY + 2 * i, m.w(ENERGY + 2 * i) - m.w(r + 0x20))
    m.svec(POS + q, mount(m, i, slot))
    m.sb(OWNER + s, i)
    m.sw(SPIN + k, m.w(r + 0x22))
    m.svec(SPEED + q, component(m, m.vec(SPEED + 12 * i), m.vec(FRONT + q)))
    if t == 8:                                          # the shots of both wings meet : at the target, else at full range
        if i == 0 and m.w(0x74A) and m.w(0x92C):
            d = m16(distance(m, 0, m.b(TARGET)) + 100)
        else:
            d = m16(m.w(r + 0x2A) * (m.l(r + 0x22) + 5))
        look_at(m, s, add(m.vec(POS + 12 * i), times(m.vec(FRONT + 12 * i), d << 8)))
    m.svec(SPEED + q, add(times(m.vec(FRONT + q), speed << 8), m.vec(SPEED + q)))
    if t == 11:
        launch(m, s, i, kind, slot)
    if i == 0:
        if t == 8:
            m.sw(SPIN, m.b(0x7D11 + kind) if kind != 12 else m.b(0x7D11 + fired))
            if m.w(W641E) == 0x33:
                m.sw(SPIN, m.w(SPIN) * 2)
    elif i == m.w(WINGMAN):
        m.sw(SPIN + 2 * i, 10 - (m.w(NERVES) >> 1))
    else:
        m.sw(SPIN + 2 * i, 14 - m.w(NERVES))
    n = {7: 8, 8: 8, 13: 8, 9: 5, 12: 5, 20: 5, 10: 0x27, 15: 1, 16: 1, 17: 1, 18: 1, 19: 1}.get(fired)
    if n:
        sound(m, n, s, 9)
    return s


def launch(m, s, i, kind, slot):
    """The missile part of 0x2f267 : thrown upwards, held 5 steps, its target."""
    k, q = 2 * s, 12 * s
    m.svec(SPEED + q, add(times(m.vec(TOP + 12 * i), 0xA00), m.vec(SPEED + q)))
    if i == 0 and kind != 0x14:
        leave(m, slot)
    lose_weapon(m, slot, i)
    m.sw(STATE + k, -1)
    m.sw(0x7012 + k, -1)
    m.sw(HELD + k, 1)
    m.sw(SKILL + k, -1)
    m.sb(0x7170 + s, 0)
    m.sw(SPIN + k, 5)
    m.sb(LAUNCHED + s, 20)
    if not 15 <= kind <= 20:
        return
    t = m.b(TARGET + i)
    if kind == 15:                                      # dumbfire : straight to where the target will be
        for a in (AIM_YAW, AIM_PITCH, AIM_ROLL):
            m.sw(a + k, 0)
        m.sb(TARGET + s, t)
        m.sw(SPIN + k, 1)
        v = f.speed_max(m, s)
        m.sl(SETPOINT + 4 * s, v << 8)
        if t != -1:
            n = div32(length(m, sub(m.vec(POS + 12 * t), m.vec(POS + 12 * i))), v)
            look_at(m, s, add(m.vec(POS + 12 * t), times(m.vec(SPEED + 12 * t), n)))
    elif kind in (16, 18):
        m.sb(TARGET + s, t)
    elif kind == 17:
        m.sw(SPIN + k, 15)
        m.sb(TARGET + s, -1)
    elif kind == 19:                                    # torpedo : not always seen by the defence
        if m.w(VIEW) == 4:
            t = m.b(0x9121)
        m.sb(TARGET + s, t)
        n = div16(distance(m, i, t), 1000)
        m.sw(0xC518 + k, 1 if n > 9 or (random3(m, 0, 15) & 0xFFFF) < (n & 0xFFFF) else 0)
    else:                                               # decoy : left behind
        m.sw(SPIN + k, 120)
        m.sb(TARGET + s, -1)
        m.svec(SPEED + q, sub(m.vec(SPEED + 12 * i), times(m.vec(FRONT + 12 * i), 0xA00)))


def div32(a, b):
    """Long division of the original (0x4e2a) : towards 0."""
    q = abs(a) // abs(b)
    return s32(q if (a < 0) == (b < 0) else -q)


def leave(m, slot):
    """0x9d15 : the lock ends ; the missile is seen leaving on the weapons screen, if the ship has one (instruments.leaving)."""
    lock.end(m)
    m.sw(0xB182, m.w(SLOTS + 10 * slot + S_KIND))
    m.sw(0xB1A0, m.w(0xC234) + m.w(0xB132 + 4 * slot))
    m.sw(0xB1A2, m.w(0xC236) + m.w(0xB134 + 4 * slot))
    m.sb(0x8FE, 3)
    m.sb(0x8FF, 0)
    m.sb(0x8FD, 1 if m.l(0x8F9) else -1)


def lose_weapon(m, slot, i):
    """0x2bdae : slot taken out of ship i, the following ones brought closer ; the player's choice follows."""
    a = SLOTS + SLOT * i
    kind, t = m.w(a + 10 * slot + S_KIND), m.w(rec(m.b(a + 10 * slot + S_CLASS)) + 0x14)
    n = m.b(a)
    if n - 1 > slot:
        for j in range(slot, n - 1):
            p = a + 10 * j
            for e in range(1, 11):
                m.sb(p + e, m.b(p + e + 10))
            if i == 0:
                m.sl(0xB132 + 4 * j, m.l(0xB136 + 4 * j))
        if n < 16:
            m.sb(a + 10 * n + S_OFF, 1)
    m.sb(a, n - 1)
    if i:
        return
    if not any(m.w(rec(m.b(a + 10 * j + S_CLASS)) + 0x14) == t and m.b(a + 10 * j + S_OFF) == 0 for j in range(n - 1)):
        if t == 8:
            next_gun(m)
        else:
            m.sw(MISSILES, -1)
            next_missile(m, kind)
    weapons_changed(m)


def weapons_changed(m):
    """The weapons screen of the cockpit, if it is the one shown : drawn again (0x9a31)."""
    if m.w(0x46A6 + 2 * m.b(0x46BE)) == 1:
        m.sw(0x46C1, 0)


def is_gun(m, kind):
    return m.w(rec(kind) + 0x14) == 8 and kind != 11


def next_gun(m):
    """0x29b40 (G) : the next kind of gun, then all (80h)."""
    n, now = m.b(SLOTS), m.w(GUN)                       # (0x29a40)
    kinds = [m.w(SLOTS + 10 * j + S_KIND) for j in range(n)]
    first, found, after = -1, False, None
    for g in kinds:
        if not is_gun(m, g):
            continue
        if first == -1:
            first = g
        if not found:
            found = g == now
        elif g != now:
            after = g
            break
    gun = after if after is not None else 0x80 if found and first != now else first
    any_gun = False                                     # (0x29ad3)
    for j, g in enumerate(kinds):
        if m.w(rec(g) + 0x14) == 8:
            on = g == gun or gun == 0x80
            m.sb(SLOTS + 10 * j + S_OFF, 0 if on else 1)
            any_gun |= on
    m.sw(GUN, gun if any_gun else -1)
    weapons_changed(m)


def next_missile(m, kind=-1):
    """0x29b6f (W) : the next missile of another kind ; after a launch : the same kind first."""
    n, now = m.b(SLOTS), m.w(MISSILES)
    off, what = (lambda j: SLOTS + 10 * j + S_OFF), (lambda j: m.w(SLOTS + 10 * j + S_KIND))
    gun = lambda j: m.w(rec(m.b(SLOTS + 10 * j + S_CLASS)) + 0x14) == 8

    def choose(j):
        m.sb(off(j), 0)
        m.sw(MISSILES, j)
    if now == -1:
        if kind != -1:
            for j in range(n):
                if what(j) == kind:
                    choose(j)
                    break
        if m.w(MISSILES) == -1:
            for j in range(n):
                if not gun(j):
                    choose(j)
                    break
    else:
        j = start = now + 1 if now + 1 < n else 0
        while j != now:
            if not gun(j) and what(j) != what(now):
                m.sb(off(now), 1)
                choose(j)
                break
            j = j + 1 if j + 1 < n else 0
            if j == start:
                break
    weapons_changed(m)


def fire_guns(m, i):
    """0x2f8e3 : the guns chosen, all together."""
    a = SLOTS + SLOT * i
    for j in range(m.b(a)):
        kind = m.w(a + 10 * j + S_KIND)
        if m.w(rec(m.b(a + 10 * j + S_CLASS)) + 0x14) == 8 and kind != 11 and m.b(a + 10 * j + S_OFF) == 0:
            if fire(m, j, i) == -1:
                break


def fire_missile(m, i):
    """0x2f821 ; the player's guided missiles need a target locked (46CF)."""
    a = SLOTS + SLOT * i
    j = 0
    while j < m.b(a):
        p = a + 10 * j
        kind = m.w(p + S_KIND)
        if m.w(rec(m.b(p + S_CLASS)) + 0x14) == 11:
            if i:
                if kind != 19 or m.w(TYPE + 2 * m.b(TARGET + i)) >= 13:
                    return fire(m, j, i)
            elif m.b(p + S_OFF) == 0:
                if kind in (16, 18, 19) and m.w(0x46CF) != 0:
                    if m.w(0x46A6 + 2 * m.b(0x46BE)) == 1:
                        rd.say_weapons(m, rd.cstr(m, 0x7D44), m.b(0x8A85) & 0xFF, 3)     # (Need Lock)
                    return -1
                return fire(m, j, i)
        j += 1
    return -1


def trigger(m):
    """0x612e (Space)."""
    if m.w(SPIN) == -1 and m.w(ENERGY) > 0:
        fire_guns(m, 0)
        if m.b(TARGET) != -1 and m.w(SCREEN_MODE + 2 * m.b(0x46BF)) == 5 and m.w(VIEW) == 0:     # navigation -> target
            m.sb(0x46BF, 0)
            m.sw(SCREEN_MODE, 3)


def missile_key(m):
    """Return (0x6ac9) ; the missile camera on (46DA, F8) : the missile followed (view 7, views.py)."""
    if m.w(MISSILES) == -1 or m.w(MISSILE) != -1:
        return
    s = fire_missile(m, 0)
    m.sw(MISSILE, -1 if s != -1 and m.w(W641E + 2 * s) == 0x14 else s)
    if s != -1 and m.w(W641E + 2 * s) == 0x14:
        return
    if m.w(0x46DA) == 1 and m.w(MISSILE) != -1:
        import loop
        loop.change_view(m, 7, m16(m.w(MISSILE)))


def weapon_key(m, k):
    """G, W (0x6bb7, 0x6c81 -> 0xd694) : the weapons screen already shown : next gun, next missile. (Its first appearance : left
    out ; the ships whose cockpit has a single screen, the Ferret for one, have none : the keys do nothing.)"""
    if m.l(0xBD7A) == 0 or m.w(VIEW):
        return
    if f.damaged(m, 3):                                 # (0xd694(0, 1 or 2) : the screen may fail, a random draw each time)
        import vidcom
        vidcom.screen_fails(m, 0)
        return
    f.play(m, 0x608, m.w(0x88E))                            # (0xd647)
    if m.w(0x46A6 + 2 * m.b(0x46BE)) != 1:
        return
    if k == 0x22:
        next_gun(m)
    else:
        lock.end(m)
        next_missile(m)


# --- destruction --------------------------------------------------------------------------------------
class chain:
    """Explosions that cause one another. In the original, two missiles side by side can destroy each other without end (the
    flags C4D2 are cleared by each end of chain) until the stack goes over the data : here, the
    chain stops as a whole at the depth DEEPEST."""
    depth, cut, ever, unset = 0, False, False, False


DEEPEST = 24


def destroy(m, i, by):
    """0x2e530 : end of object i ; by : what destroyed it (-1 : nothing known). 1 : it is the end of it."""
    m.sw(0x70A8 + 2 * i, 2)
    so = f.CAMPAIGN >= 1                                # (SO1, SO2 : 7D16 counts the depth of the destructions ; the marks cleared
    if (m.w(0x7D16) == 0) if so else m.w(0x7D16):       #  at the first, an object already exploding (state 9) left alone)
        for j in range(70):
            m.sb(0xC4D2 + j, 0)
    m.sw(0x7D16, m.w(0x7D16) + 1 if so else 0)
    if m.b(0xC4D2 + i) or (so and m.w(STATE + 2 * i) == 9):
        if so:
            m.sw(0x7D16, m.w(0x7D16) - 1)
        return 1                                        # (already at it : a chain of explosions)
    if chain.depth == 0:
        chain.cut = False
    if chain.cut or chain.depth >= DEEPEST:
        chain.cut = chain.ever = True
        return 1
    m.sb(0xC4D2 + i, 1)
    chain.depth += 1
    out = destroyed(m, i, by)
    chain.depth -= 1
    m.sw(0x7D16, m.w(0x7D16) - 1 if so else 1)
    return out


def destroyed(m, i, by):
    """0x2e589."""
    k = 2 * i
    if i < 10 and m.w(SKILL + k) == 5:                  # ace : a second life, then one chance in two each time
        if m.b(0x7166 + i) == 0:
            m.sb(0x7166 + i, 1)
            m.sb(0x715C + i, -25)
            if m.w(SIDE + k) == 0:
                m.sw(0x7012 + k, 0x15)                  # (0x40d22)
            if m.w(SIDE + k) == 0 or f.CAMPAIGN == 2:   # (SO2 : 0x40d22 written in place, its stage and count cleared for all)
                m.sb(0x7080 + i, 0)
                m.sw(0x708A + k, 0)
            m.sb(0x67C0 + i, div16(m.b(0x67C0 + i), 2))
            if m.w(SIDE + k) == 1:
                radio(m, i, 0x1D)
            return 0
        if m.random(1) == 0:
            return 0
    if m.w(STATE + k) == 9 and m.w(TYPE + k) >= 12:
        return 0
    if i == 0:
        if m.w(0xC0) == 0:
            return 0
        m.sw(0xCC9E, 1)
        if m.w(0x86E6) == 0:
            m.sw(END, 4)
        return 1
    if i == m.w(MISSILE):
        m.sw(MISSILE, -1)
    if m.b((OWNER + by) & 0xFFFF) != -1:
        by = m.b((OWNER + by) & 0xFFFF)
    if by != -1 and m.w(TYPE + k) >= 12:
        credit(m, i, by)
        for j in range(8):
            p = 0x44F0 + 26 * j
            if m.w(p) == 4 and m.b(p + 2) == m.w(0x6E1E + k):
                m.sb(p + 3, m.b(0x6E1E + 2 * by))
    if i < 10 and m.w(SIDE + k) != 1 and m.b(0x7170 + i) and m.w(TYPE + k) >= 12:
        if m.w(TYPE + k) >= 13:
            return 0
        import eject                                    # (0x46890 : its pilot ejects)
        eject.wingman(m, i)
        return 1
    explode(m, i)
    return 1


VALUE = {0x30: 1, 0x31: 2, 0x32: 3, 0x34: 5, 0x35: 5, 0x36: 4, 0x37: 4, 0x38: 6, 0x39: 6}
POINTS_OF = {0: None, 1: 7, 2: 10, 3: 15, 4: 15, 5: 25, 6: 50, 7: 75, 8: 25, 9: 25, 10: 25}


def credit(m, i, by):
    """0x2dfbf : who destroyed whom : the player's score, victories of the pilots. Its piece of music."""
    sounds.kill(m, by, i)
    if m.w(SIDE + 2 * by) == m.w(SIDE + 2 * i):
        return
    if m.w(SIDE + 2 * i) == 1:                          # (0x2df3a, 0x2ded2)
        what = m.w(W641E + 2 * i)
        n = 7 if m.w(TYPE + 2 * i) == 14 or what == 0x3A else VALUE.get(what)
        if n is None:
            asked.append(("score", what))               # (the original leaves the number at random)
        else:
            m.sw(0x4683, m.w(0x4683) + POINTS_OF[n])
    if by == 0:
        m.sb(0xCC88, m.b(0xCC88) + 1)
        return
    for j in range(8):
        if m.w(0xC1B6 + 2 * j) == m.w(0x6E1E + 2 * by):
            m.sb(0xCC92 + j, m.b(0xCC92 + j) + 1)


def explode(m, i):
    """0x2e2e7 : a ship begins to die (state 9) ; anything else becomes an explosion at once."""
    k = 2 * i
    t = m.w(TYPE + k)
    r = record(m, i)
    if t < 12:
        if t == 9:
            m.sw(SIZE + k, 0x380)
        blast(m, m.w(r + 0x28), i)
        what = m.w(W641E + k)                           # (SO2 : a missile 40h becomes an explosion 41h)
        create(m, i, 0x26 if what == 0x13 else 0x41 if what == 0x40 and f.CAMPAIGN == 2 else 0x24, m.b(OWNER + i))
    else:
        mother = -1
        if t >= 13:                                     # (0x408aa : the fighter that has this one for escort)
            mother = escort(m, i)
        if i < 10:
            if (m.w(SKILL + k) == 5 or (mother != -1 and m.w(0x6EDC + k) == mother) or t >= 13 or rand100(m) < 0x28):
                radio(m, i, 0x1E if m.w(SIDE + k) == 1 else 8)
        for j in range(8):
            if m.w(0xC1B6 + 2 * j) == m.w(0x6E1E + k):
                m.sb(0xCC89 + j, m.b(0xCC89 + j) | 1)
                if i == m.w(WINGMAN):
                    m.sw(WINGMAN, -1)
        f.set_state(m, i, 9)
        n = 8 if m.l(0x39B9) else 4
        m.sw(SPIN + k, n)
        m.sw(0xC406 + k, n)
        m.sb((0x7605 + 60 * m.w(0x6E1E + k)) & 0xFFFF, 3)   # (16 bits : a ship without pilot, -1, writes 75C9h)
        if t >= 13:
            for _ in range(4):
                small_explosion(m, i)
            m.sw(SPIN + k, (m.w(r + 0x26) >> 2) + n)
            m.sw(0xC406 + k, max(2 * n, m.w(0xB17A)))
        else:
            fireball(m, i)
            blast(m, m.w(record(m, i) + 0x28), i)       # (the class may have changed : the ship is its own explosion)
    if m.w(SCREEN_X + k) != m16(HIDDEN):
        sound(m, 4, i, 10)


def escort(m, i):
    """0x408aa."""
    m.sw(0xCC90, -1)
    for j in range(10):
        t = m.w(TYPE + 2 * j)
        if (t == 1 or (t >= 12 and m.w(STATE + 2 * j) != 9)) and m.w(0x6E1E + 2 * j) == i:
            m.sw(0xCC90, j)
            return j
    return -1


def fireball(m, i):
    """0x2e1dc : explosion of ship i, its size in proportion (the ship itself becomes it if no object is free)."""
    size = m.w(SIZE + 2 * i) & 0xFFFF
    big = m.w(TYPE + 2 * i) >= 13
    s = free_slot(m)
    if s < 0:
        if big:
            m.sl(POINTER + 4 * i, 0)
        m.sw(LOADED + 2 * i, -1)
        s = i
    else:
        copy_frame(m, i, s)
        m.svec(POS + 12 * s, m.vec(POS + 12 * i))
        m.svec(SPEED + 12 * s, m.vec(SPEED + 12 * i))
        m.sb(OWNER + s, i)
    if big:
        sound(m, 0x31, i, 10)
    create(m, s, 0x25 if big else 0x26, m.b(OWNER + s))
    m.sw(SIZE + 2 * s, s32(size * (m.w(SIZE + 2 * s) & 0xFFFF)) >> 8)
    return s


def small_explosion(m, i):
    """0x2d11b : on a big ship, somewhere on it."""
    s = free_slot(m)
    if s < 0:
        return 0
    create(m, s, 0x26, i)
    m.sw(SIZE + 2 * s, m.w(SIZE + 2 * s) * 2)
    m.svec(SPEED + 12 * s, m.vec(SPEED + 12 * i))
    m.sw(SPIN + 2 * s, 6)
    r = m.w(RADIUS + 2 * i)
    m.svec(POS + 12 * s, add(m.vec(POS + 12 * i), scattered(m, r >> 2, r >> 1)))
    return 1


def scattered(m, lo, hi):
    """0xde8b."""
    out = []
    for _ in range(3):                                  # (0xde5c : bounds the other way round if the radius is 0 or less)
        v = random3(m, lo, hi)
        out.append(m16(-v if random3(m, 0, 1) else v) << 8)
    return out


def blast(m, strength, i):
    """0x2e034 : the explosion of object i hurts the ships and missiles near it : strength / distance2."""
    for j in range(10):
        if j == i or m.w(TYPE + 2 * j) < 11:
            continue
        v = sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i))
        d = max(0, m16(whole(length(m, v)) - m.w(RADIUS + 2 * j)))
        t = m.w(TYPE + 2 * j)
        if d > 1000 or (t == 11 and (m16((m.w(0xC518 + 2 * j) + 1) * 100) < d or m.w(HELD + 2 * j) != 4)):
            n = 0
        else:
            d = 40 if d > 750 else 30 if d > 500 else div16(m16((25 - 8) * d), 500) + 8
            n = div16(div16(strength, d), d)
            if i != -1 and t >= 13 and m.w(TYPE + 2 * i) == 11 and m.w(W641E + 2 * i) != 0x13:
                n = 0                                   # (only the torpedoes hurt the big ships)
            if j == 0:
                n = max(1, m16(n * 3) >> 2)
        if n > 1:
            v = normalise(m.t, v)
            blow(m, times(v, n << 8), j)
            torpedo = m.w((W641E + 2 * i) & 0xFFFF) == 0x13
            damage(m, v, min(2500, m16(n * 4)) if torpedo else min(200, n), j, i)


def death(m, i):
    """0x2dc86 : the ship leaves 7 pieces, 8 sparks."""
    r = m.w(record(m, i) + 0x16)
    n = next((j for j in range(5) if m.w(0x45BB + 22 * j) == r), 5)
    remove(m, i)
    which = m.random(3)
    for j in range(7):
        s = free_slot(m)
        if s < 0:
            break
        create(m, s, m.w(0x7CD8 + 14 * which + 2 * j), -1)
        if m.w(W641E + 2 * s) == 0x20:
            m.sl(POINTER + 4 * s, m.l(0x45CD + 22 * n))
        m.sw(SPIN + 2 * s, 40)
        scatter(m, s, i, 50, 25)
    sparks = 0
    for j in range(8):
        s = free_slot(m)
        if s < 0:
            break
        sparks += 1
        scatter(m, s, i, 50, 25)
        m.sw(ANGLE + 2 * s, m.random(3) + 16)
        m.sw(TYPE + 2 * s, 4)
        m.sw(W641E + 2 * s, 0x2F)
        m.sb(CLASS + s, 0x2F)
        m.sw(SPIN + 2 * s, 40)
    asked.append(("ship dead", i))
    if loop.MISSION:
        import mission
        mission.wave_over(m, sparks)


def scatter(m, s, i, gap, speed):
    m.svec(POS + 12 * s, add(m.vec(POS + 12 * i), random_vector(m, gap)))
    v = random_vector(m, speed)
    m.svec(SPEED + 12 * s, add([fdiv(c, 0x200) for c in m.vec(SPEED + 12 * i)], v))


def debris(m, n, at):
    """0x2dab3 : n pieces at the place of object at."""
    for _ in range(n):
        s = free_slot(m)
        if s < 0:
            return
        create(m, s, m.w(0x7D10 + 2 * m.random(2)), -1)
        m.sw(SPIN + 2 * s, 40)
        m.svec(POS + 12 * s, add(m.vec(POS + 12 * at), random_vector(m, 10)))
        m.svec(SPEED + 12 * s, random_vector(m, 6))


def asteroid_hit(m, i, n):
    """0x49c6b : one chance in n of breaking up ; else a splinter, one time in 8."""
    if m.random(n - 1) == 0:
        for _ in range(m.random(1) + 2):
            splinter(m, i, m.vec(SPEED + 12 * i))
        destroy(m, i, -1)
    elif m.random(7) == 0:
        splinter(m, i, m.vec(GAP))


def splinter(m, i, way):
    """0x42fdc."""
    s = free_slot(m)
    if s < 0:
        return
    create(m, s, 0x1C, i)
    m.sw(SPIN + 2 * s, 40)
    m.sb(OWNER + s, i)
    v = times(normalise(m.t, way), (m.w(RADIUS + 2 * i) >> 1) << 8)
    m.svec(POS + 12 * s, add(m.vec(POS + 12 * i), v))
    m.svec(FRONT + 12 * s, v)
    k = 12 * s
    for a, u in zip((RIGHT, TOP, FRONT), reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(a + k, u)
    f.turn(m, s, random_sign(m, 20), RIGHT, FRONT, True)
    f.turn(m, s, random_sign(m, 20), TOP, FRONT, False)
    n = whole(length(m, m.vec(SPEED + 12 * i))) + random3(m, 0, 5)
    m.svec(SPEED + k, times(normalise(m.t, m.vec(FRONT + k)), m16(n) << 8))


# --- damage -------------------------------------------------------------------------------------------
def nerves(m, n):
    """0x2bb94, 0x2bbbd : + 1 or - 1, 0 to 10, at most every 20 steps."""
    if m16(m.w(STEPS) - m.w(0x7C6C)) >= 20:
        m.sw(NERVES, max(0, min(10, m.w(NERVES) + n)))
        m.sw(0x7C6C, m.w(STEPS))


def passes(m, i, by):
    """0x2ba89 : the guns of a fighter do nothing to shields of 1000 and more (capital ships)."""
    return not (m.w(TYPE + 2 * by) == 12 and (m.w(SHIELD + 4 * i) >= 1000 or m.w(SHIELD + 4 * i + 2) >= 1000))


def damage(m, v, n, i, by):
    """0x2cb48 : n of damage to object i, by the object by, coming along v : shield (front or rear), armour (one side), then
    the systems. Returns 1 if it is destroyed."""
    W = lambda a, j=by: m.w((a + 2 * j) & 0xFFFF)
    k, owner = 2 * i, m.b((OWNER + by) & 0xFFFF)
    if m.w(0x939F) and m.w(SIDE + k) == 1 and owner == 0 and m.random(9) == 0:
        nerves(m, 1)
    if m.w(0x939F) and i == 0 and owner != -1 and m.w(SIDE + 2 * owner) == 1 and m.random(5) == 0:
        nerves(m, -1)
    if m.w(0xC0) == 0 and i == 0:
        return 0
    shield = SHIELD + 4 * i
    if (m.w(shield) >= 1000 or m.w(shield + 2) >= 1000) and by != -1 and W(W641E) not in (13, 14, 0x13):
        return 0
    if by != -1 and W(TYPE) == 8 and not passes(m, i, owner):
        return 0
    if n == 0 or m.w(STATE + k) == 9 or m.w(TYPE + k) < 11:
        return 0
    if m.w(TYPE + k) == 11:                             # a missile
        m.sw(HULL + k, m.w(HULL + k) + n)
        most = m.w(record(m, i) + 0x26)
        return destroy(m, i, by) if most != -1 and m.w(HULL + k) >= most else 0
    if (by != -1 and owner != -1 and m.w(SIDE + k) == 1 and m.w(SIDE + 2 * owner) == 1 and m.w(TYPE + 2 * owner) >= 13):
        return 0
    if i == 0 and m.w(VIEW) <= 4:
        m.sw(0xB41E, 0x30)                              # (the picture flashes red)
    if owner != -1 and m.w(TYPE + 2 * owner) == 12 and m.w(SIDE + 2 * owner) == m.w(SIDE + k):
        m.sw(0x70F8 + 2 * owner, 40)
    wing = m.w(WINGMAN)
    if owner == wing:
        m.sw(0xC41E + k, m.w(0xC41E + k) + 1)
    if owner == 0:
        m.sw(0xC4BE + k, m.w(0xC4BE + k) + 2)
    if by == wing and i == 0 or by == 0 and i == wing:
        radio(m, wing, 12)
    if (W(BORN) != m.w(0x7C72) and by != -1 and m.w(SIDE + k) == 0 and owner == 0
            and (W(TYPE) != 11 or m.b(TARGET + by) == i)):
        friendly_fire(m, i, by)
    return hurt(m, v, n, i, by, owner)


def friendly_fire(m, i, by):
    """The player shoots at his own side : warned, then he is an enemy (the ships of his side turn on him)."""
    born = m.w(BORN + 2 * by)
    if enemy_near(m, 0, 30000):
        radio(m, i, 12)
        m.sw(0x7C72, born)
    elif m.w(SIDE) == 1:
        pass
    elif m.w(0x7C6A) == 0:
        m.sw(0x7C6A, 1)
        radio(m, i, 13)
        m.sw(0x7C72, born)
    else:
        radio(m, i, 14)
        m.sw(0x7C72, born)
        m.sw(SIDE, 1)
        m.sw(WINGMAN, -1)
        for j in range(1, 10):
            if m.w(SIDE + 2 * j):
                continue
            if fighter(m, j):
                m.sw(0x6EC8 + 2 * j, 2)
                m.sw(0x6EDC + 2 * j, m.w(0x6E1E))
                m.sw(0x6FE0 + 2 * j, 4)
                m.sb(TARGET + j, 0)
            elif m.w(TYPE + 2 * j) >= 13:
                m.sw(0x6EC8 + 2 * j, -1)
                m.sw(HELD + 2 * j, 16)


def enemy_near(m, i, d):
    """0x934c."""
    return any(m.w(TYPE + 2 * j) >= 12 and m.w(SIDE + 2 * j) == 1
               and near(m, sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i)), d) for j in range(1, 10))


def hurt(m, v, n, i, by, owner):
    k, gun = 2 * i, by != -1 and m.w((TYPE + 2 * by) & 0xFFFF) == 8
    side = 1 if dot(v, m.vec(FRONT + 12 * i)) > 0 else 0
    if (m.w(0x70A8 + k) != 1 and m.w((W641E + 2 * by) & 0xFFFF) != 0x13 and m.w(SHIELD + 4 * i) < 1000
            and m.w(SHIELD + 4 * i + 2) < 1000):
        a = SHIELD + 4 * i + 2 * side
        n = m16(n - m.w(a))
        if n <= 0:
            m.sw(a, -n)
            if gun:
                sound(m, 10, i, 1 if i else 10)
            return 0
        m.sw(a, 0)
    if gun:
        sound(m, 9, i, 2 if i else 10)
    r = dot(v, m.vec(RIGHT + 12 * i))
    side = 3 if r > 0xB5 else 2 if r < -0xB5 else side
    a = ARMOUR + 8 * i + 2 * side
    n = m16(n - m.w(a))
    if n <= 0:
        m.sw(a, -n)
        return 0
    m.sw(a, 0)
    if m.w(SCREEN_X + k) != m16(HIDDEN) and m.w(TYPE + k) < 13 and m.random(1) == 0:
        debris(m, 1, by)
    if m.random(99) == 0:                               # once in a hundred : a fatal hit of the player
        if owner:
            chain.unset = True                          # (the original returns a word that it never wrote : 0 here)
            return 0
        if m.w(SIDE + k) == 1:
            radio(m, i, 0x1D)
        out = destroy(m, i, by)
    else:
        out = systems(m, side, n, i, owner, by)
    if out == 1:
        victory(m, i, by)
        if m.w(SIDE + k) == 1 and m.b((OWNER + by) & 0xFFFF) == 0:
            nerves(m, 1)
        if i == m.w(WINGMAN):
            nerves(m, -1)
    return out


def victory(m, i, by):
    """0x2ca0d : what the winner says."""
    owner = m.b((OWNER + by) & 0xFFFF)
    if owner == -1 or m.w(TYPE + 2 * owner) < 12:
        return
    other = m.w(SIDE + 2 * i) != m.w(SIDE + 2 * owner)
    alive = m.w(STATE + 2 * owner) != 9
    if m.w(SIDE + 2 * owner) == 0 and other:
        if m.w(TYPE + 2 * i) >= 13 and alive:
            radio(m, owner, 6)
        if owner != m.w(WINGMAN) and m.random(100) >= 0x46:
            return
        if not alive or m.w(TYPE + 2 * i) != 12:
            return
        if (owner == m.w(WINGMAN) and m.w(0xC41E + 2 * i) < m.w(0xC4BE + 2 * i) and m.w(TYPE + 2 * by) != 11):
            return
        radio(m, owner, 5)
    elif m.w(SIDE + 2 * owner) != 0 and other and alive:
        radio(m, owner, 0x1C)


def systems(m, side, n, i, owner, by):
    """0x2d23b : the armour is through : damage to the systems of a ship. 1 : destroyed."""
    if i == 0:
        return systems_player(m, side, n, owner, by)
    k, what = 2 * i, m.w((W641E + 2 * by) & 0xFFFF)
    r = record(m, i)
    hull = m.w(r + 0x26)
    if m.w(TYPE + k) >= 13:                             # a big ship : only its hull
        if m.w(SIDE + k) == 1:
            if owner == 0:
                nerves(m, 1)
            extra = n if what in (13, 14) else m.w(0xC53E + k) if what == 0x13 and n > 100 else max(1, n >> 3)
            m.sw(HULL + k, m.w(HULL + k) + extra)
            who = owner if owner != -1 else by
            if who != -1 and who < 10 and not enemy_ship_near(m, who, 10000):
                rally(m, who)
        else:
            m.sw(HULL + k, m.w(HULL + k) + (n if what in (13, 14) else max(1, div16(n, 10))))
            if m.random(1000) < 35 and by != 0 and owner != 0:
                radio(m, i, 4)
        if m.w(HULL + k) >= hull:
            return destroy(m, i, by)
        small_explosion(m, i)
        return 0
    if m.w(SKILL + k) == 5:
        n = max(1, div16(n, 40))
        n = min(n, random3(m, 3, 4))
    else:
        n = max(1, div16(n, 6))
    m.sw(HULL + k, m.w(HULL + k) + n)
    while n > 0:
        s = 4 if n == 1 and m.b(0x6E8C + i) != -1 else m.random(9)
        if s == 8 and side == 0 and m.b(0x67B6 + i) != -1:
            n -= 1
            m.sb(0x67B6 + i, -1)
        elif s == 0:
            if lose_control(m, i) or f.CAMPAIGN < 1:    # (SO1, SO2 : a hit that finds no stabiliser left does not count)
                n -= 1
        elif s == 6 and side == 0 and m.b(0x67AC + i) < 5:
            n -= 1
            m.sb(0x67AC + i, m.b(0x67AC + i) + 1)
        elif s == 5 and side == 0 and m.b(SLOTS + SLOT * i) > 0:
            lose_weapon(m, m.random((m.b(SLOTS + SLOT * i) - 1) & 0xFFFF), i)
            n -= 1
        elif s == 2 and side == 1:
            return destroy(m, i, by)
        elif s == 3:
            for a in (SHIELD_MAX, SHIELD, SHIELD_MAX + 2, SHIELD + 2):
                m.sw(a + 4 * i, 0)
        elif s == 4:
            n -= 1
            m.sb(0x67C0 + i, m.b(0x67C0 + i) + 1)
            if m.w(SIDE + k) == 1 and owner == 0:
                nerves(m, 1)
            if m.b(0x67C0 + i) > hull:
                return destroy(m, i, by)
        elif s == 7 and side == 1:
            n -= 1
            f.burn(m, i, m16(div32(m.l(r + 0x22), 4)))
            if m.random(1) != 0 or m.l(FUEL + 4 * i) < 0:
                return destroy(m, i, by)
        elif s == 1 and side == 1:
            n -= 1
            engine_damage(m, i)
    return 0


def enemy_ship_near(m, i, d):
    """0x40fd5."""
    m.sw(0x440A, -1)
    for j in range(10):
        if m.w(TYPE + 2 * j) < 12 or m.w(STATE + 2 * j) == 9 or m.w(SIDE + 2 * j) == m.w(SIDE + 2 * i):
            continue
        n = distance(m, i, j)
        m.sw(RANGE, n)
        if n < d:
            m.sw(0x440A, j)
            return True
    return False


def rally(m, i):
    """0x2d1d3 : half of the ships of the other side take i as target."""
    for j in range(10):
        if (m.w(TYPE + 2 * j) >= 12 and m.w(STATE + 2 * j) != 9 and m.w(SIDE + 2 * j) != m.w(SIDE + 2 * i)
                and rand100(m) < 50):
            m.sb(TARGET + j, i)


def lose_control(m, i):
    """0x2d0a9 : a stabiliser lost (6E82 : 4 of them) ; the ship may spin, 30 to 50 steps ; the player without any left :
    the end. Its result (SO1 looks at it) : 0 when none was left."""
    a = 0x6E82 + i
    if m.b(a) <= 0:
        return m.b(a)
    m.sb(a, m.b(a) - 1)
    if m.b(a) == 0:
        if i:
            return 0                                    # (another ship : the count read, 0)
        if m.w(0xC0) and m.w(0x86E6) == 0:
            m.sw(END, 4)
        return -1
    if not recovers(m, i) and i:
        m.sw(SPIN + 2 * i, m.random(20) + 30)
        f.set_state(m, i, 8)
    return m.b(a)


def engine_damage(m, i, n=1):
    """0xd899(i, n, 3)."""
    m.sb(0x67CA + i, max(0, min(3, m.b(0x67CA + i) + n)))
    speed_limit(m, i)


def player_damage(m, s, n, most):
    """0x9c63 : damage of the player's system s, + n up to most (words of the damage screen : instruments.py). Its message,
    the interference of the screens : asked of the display ; its message (radio.say_weapons)."""
    m.sb(DAMAGE + s, min(m.b(DAMAGE + s) + n, most))
    if f.damaged(m, s) and s == 3:
        asked.append(("interference",))
    asked.append(("damaged", s))
    if rd.slot(m, 0) in (1, 2):
        rd.say_weapons(m, rd.cstr(m, m.w(0x79D6 + 2 * s)) + b" HIT", m.b(0x8A86) & 0xFF, 5)
    return m.b(DAMAGE + s)


def systems_player(m, side, n, owner, by):
    """0x2d6c9 : the player's ship : systems drawn from a table (7C74 : 10 words per kind of hit)."""
    t = m.w((TYPE + 2 * by) & 0xFFFF)
    if t == 8:
        row, n = 2 if side == 1 else 0, n >> 4
    elif t == 9 or t >= 12:
        row, n = 4, n >> 7
    else:
        row, n = 3 if side == 1 else 1, n >> 5
    n = max(1, n)
    luck = s8(m.random(10))
    m.sw(HULL, m.w(HULL) + n)
    if n > 1:
        nerves(m, -1)
        asked.append(("cockpit hit", m.random(3)))
    r = record(m, 0)
    while n > 0:
        n -= 1
        s = m.b(0x7C74 + 20 * row + 2 * m.random(9))
        wrong = 1 if s in (8, 6, 5) else 0 if s in (2, 1) else None     # (a system of the other side : drawn again)
        if wrong is not None and (side == 0) != (wrong == 1):
            n += 1
        elif s == 8:
            if luck < 7:
                player_damage(m, 4, 2, 3)
                if m.b(DAMAGE + 4) >= 4:
                    m.sb(0x67B6, -1)
            else:
                player_damage(m, 5, 4, 4)
        elif s == 0:
            if luck < 4:
                lose_control(m, 0)
            else:
                player_damage(m, *((7, 2, 4) if luck < 7 else (6, 4, 4)))
        elif s == 6:
            if m.b(0x67AC) < 5:
                m.sb(0x67AC, m.b(0x67AC) + 1)
                player_damage(m, 3, 1, 3)
        elif s == 5:
            if m.b(SLOTS) > 1:
                j = m.random(m.b(SLOTS) - 1)
                if not last_gun(m, 0, j):
                    lose_weapon(m, s8(j), 0)
                    rd.say_weapons(m, rd.cstr(m, 0x7D1C), m.b(0x8A86) & 0xFF, 8)     # (Weapon destroyed)
        elif s == 2:
            if m.random(3) == 0 or player_damage(m, 1, 1, 4) == 4:
                return destroy(m, 0, by)
        elif s == 3:
            if luck < 9:
                player_damage(m, 2, 1, 4)
                weaker_shields(m, 0)
            else:
                player_damage(m, 8, 2, 4)
        elif s == 4:
            m.sb(0x67C0, m.b(0x67C0) + 1)
            if m.b(0x67C0) == 1:
                if lose_control(m, 0) or f.CAMPAIGN < 1:    # (SO1, SO2 : as in systems)
                    n -= 1
            elif m.w(r + 0x26) < m.b(0x67C0):
                return destroy(m, 0, by)
        elif s == 7:
            f.burn(m, 0, m16(div32(m.l(r + 0x22), 4)))
            if m.random(1) != 0 or m.l(FUEL) < 0:
                return destroy(m, 0, by)
            rd.say_weapons(m, rd.cstr(m, 0x7D2D), m.b(0x8A86) & 0xFF, 8)     # (Fuel tanks hit)
        elif s == 1:
            player_damage(m, 0, 1, 3)
            engine_damage(m, 0)
    return 0




def last_gun(m, i, slot):
    """0x2d63f : a gun, and the count of the other guns (which looks at the slot itself each time, so never 0 : kept)."""
    a = SLOTS + SLOT * i
    t = lambda j: m.w(rec(m.b(a + 10 * j + S_CLASS)) + 0x14)
    if t(slot) != 8:
        return False
    return not any(j != slot and t(slot) == 8 for j in range(m.b(a)))


def weaker_shields(m, i):
    """0x2d5b8 : a quarter of the shields of the class less ; (the second line starts from the first word : kept)."""
    r = record(m, i)
    a = SHIELD_MAX + 4 * i
    m.sw(a, max(0, m16(m.w(a) - (m.w(r + 0xDF) >> 2))))
    m.sw(a + 2, max(0, m16(m.w(a) - (m.w(r + 0xE1) >> 2))))


# --- collisions ---------------------------------------------------------------------------------------
def touched(m, i):
    """0xef6c : first object touched by i, -1 if none ; 43EC : vector to it (to the last one looked at)."""
    for j in range(NVIEW):
        if j == i or m.w(TYPE + 2 * j) < 8:
            continue
        v = sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i))
        m.svec(GAP, v)
        r = m16(m.w(RADIUS + 2 * j) + m.w(RADIUS + 2 * i))
        if fighter(m, i) and fighter(m, j):
            r >>= 1
        if near(m, v, r):
            return j
    return -1


def collision(m, i):
    """0x49ce9."""
    j = touched(m, i)
    if j == -1:
        m.sb(TOUCHED + i, -1)
        return
    if m.w(0xC2) == 0 and (j == 0 or i == 0):
        return
    m.svec(GAP, normalise(m.t, m.vec(GAP)))
    v = normalise(m.t, sub(m.vec(SPEED + 12 * i), m.vec(SPEED + 12 * j)))
    t, u, owner = m.w(TYPE + 2 * i), m.w(TYPE + 2 * j), m.b(OWNER + i)
    if t == 8:
        if owner != j and u != 8:
            shot_hits(m, i, j, v, u)
    elif t == 9:
        if u == 9:
            if m.w(SCREEN_X + 2 * i) == m16(HIDDEN):
                remove(m, i)
            else:
                asteroid_hit(m, i, 0)
    elif t == 10:
        if owner == j or m.b(LAUNCHED + i) > 0:
            return
        if not seen(m, i) and (m.w(VIEW) == 0 or j != 0):
            remove(m, i)
        else:
            destroy(m, i, i)
    elif t == 11:
        if owner == j and m.b(LAUNCHED + i) > 0:
            return
        force = times(m.vec(SPEED + 12 * i), m.w(record(m, i) + 0x1C) << 8)
        m.svec(GAP, neg(m.vec(GAP)))
        push(m, m.vec(GAP), force, j)
        destroy(m, i, i)
        m.svec(SPEED + 12 * i, [0, 0, 0])
    elif 12 <= t <= 14:
        if u == 9 or (u == 10 and m.b(OWNER + j) == -1):
            if not seen(m, j) and (m.w(VIEW) == 0 or i != 0):
                remove(m, j)
        if m.w(TYPE + 2 * j) in (9, 12) or m.w(TYPE + 2 * j) >= 13:
            if m.b(TOUCHED + i) != j:
                bounce(m, i, j, v)


LIGHTS = 0xBD7E                                         # lights of the hits around the cockpit : 6 x 3 words, the first : 38h at the hit


def hit_light(m, i):
    """Which of the lights : above, below, behind, front, left, right of the player (angles from the camera)."""
    _, az, el = loop.spherical(m, loop.frame(m, sub(m.vec(POS + 12 * i), m.vec(POS + 12 * CAM)), CAM))
    if abs(el) < 45:
        n = 1 if abs(az) < 45 else 0 if abs(az) > 135 else 3 if az < 0 else 5
    else:
        n = 2 if el < 0 else 4
    m.sw(LIGHTS + 6 * n, 0x38)


def shot_hits(m, i, j, v, u):
    """A shot (i) on object j : damage in proportion to the time it has left ; it becomes a flash."""
    k, owner = 2 * i, m.b(OWNER + i)
    if u >= 11:
        if j == 0:
            hit_light(m, i)
        m.sb(0x6720 + j, owner)
        m.sb(0x709E + j, m.b(0x709E + j) + 4)
        if m.b(0x710C + i):
            m.sw(0x7152 + 2 * j, m.w(0x7152 + 2 * j) + 4)
        n = m.w(HULL + k)
        if m.w(W641E + k) not in (9, 14):
            n = m16((n >> 1) * (div16(m.w(SPIN + k), m.w(record(m, i) + 0x22)) + 1))
        p = min(150, max(70, f.difficulty(m)))
        if m.w(SIDE + 2 * j) == 0:
            n = div16(m16(n * p), 100)
        force = times(normalise(m.t, m.vec(SPEED + 12 * i)), n << 8)
        m.svec(GAP, neg(m.vec(GAP)))
        push(m, m.vec(GAP), force, j)
        m.sw(0x939F, 1)
        damage(m, v, n, j, i)
        m.sw(0x939F, 0)
    size = m.w(SIZE + k)
    create(m, i, 0x27, owner)
    m.sw(SIZE + k, size * 2)
    m.svec(SPEED + 12 * i, m.vec(SPEED + 12 * j))
    if m.w(TYPE + 2 * j) == 9:
        asteroid_hit(m, j, 3)


def bounce(m, i, j, v):
    """Two ships, or a ship and an asteroid : they part, exchange speed, turn, hurt each other."""
    V = lambda a, n: m.vec(a + 12 * n)
    a, b = m.w(record(m, i) + 0x1C), m.w(record(m, j) + 0x1C)
    sound(m, 0x1C, i, 10)
    m.sb(TOUCHED + j, i)
    m.sb(TOUCHED + i, j)
    gap = m.vec(GAP)
    d = min(fdiv(s32((m.w(RADIUS + 2 * i) + m.w(RADIUS + 2 * j)) << 8), length(m, gap)), 0x7D000)
    m.svec(POS + 12 * j, add(V(POS, i), times(gap, d)))
    along_i = component(m, V(SPEED, i), gap)
    across_i = sub(V(SPEED, i), along_i)
    along_j = component(m, V(SPEED, j), gap)
    rel = sub(along_i, along_j)
    n = m16(length(m, rel) >> 8)
    n = m16(n * n) >> 1                                 # damage
    q = min(max(0x40, div32(s32((a - b) << 8), a + b)), 0x400)
    push_i = add(times(rel, q), along_j)
    turn = s32(fmul(0x600 * a, length(m, push_i)) + 0xA00)
    if m.w(VMAX + 2 * i) > m16(length(m, V(SPEED, i)) >> 8):
        m.svec(SPEED + 12 * i, add(push_i, V(SPEED, i)))
    if fighter(m, i):
        across_i = times(neg(normalise(m.t, across_i)), turn)
        twist(m, gap, across_i, i)
        v = neg(v)
        if m.w(W641E + 2 * i) == 0x33 and m.w(TYPE + 2 * j) == 9:
            n = div16(n, 2)
        damage(m, v, n, i, j)
        v = neg(v)
    across_j = sub(V(SPEED, j), along_j)
    q = min(max(0x40, div32(s32((2 * a) << 8), a + b)), 0x400)
    push_j = add(times(rel, q), along_j)
    if m.w(VMAX + 2 * j) > m16(length(m, V(SPEED, i)) >> 8):
        m.svec(SPEED + 12 * j, add(push_j, V(SPEED, j)))
    if fighter(m, j):
        across_j = times(neg(normalise(m.t, across_j)), turn)
        gap = neg(m.vec(GAP))
        m.svec(GAP, gap)
        twist(m, gap, across_j, j)
        damage(m, v, n, j, i)
    if m.w(TYPE + 2 * j) >= 13:                         # a wall
        m.svec(POS + 12 * i, sub(V(POS, i), V(SPEED, i)))
        m.sl(SETPOINT + 4 * i, 0)
        m.svec(SPEED + 12 * i, V(SPEED, j))


# --- missiles, mines in flight -------------------------------------------------------------------------
def pilot_missile(m, i):
    """0x4a6e0 : one step in 4, each step for the player's : angles to its target ; its set point."""
    if m.w(STEPS) % 4 and i != m.w(MISSILE):
        return
    t = m.b(TARGET + i)
    if t != -1:
        facing(m, i, t)
    what = m.w(W641E + 2 * i)
    if what == 0x0F:
        full_ahead(m, i)
    elif what == 0x10:
        heat_seeker(m, i)
    elif what == 0x11:
        friend_or_foe(m, i)
    elif what in (0x12, 0x13):
        aim(m, i, m.vec(TO))
        full_ahead(m, i)
    elif what == 0x14:
        decoy(m, i)


def decoy_near(m, i, foe):
    """First decoy within 3000 (foe : of the other side than the missile's owner)."""
    for j in range(10):
        if (m.w(TYPE + 2 * j) and m.w(W641E + 2 * j) == 0x14
                and not (foe and m.w(SIDE + 2 * m.b(OWNER + i)) == m.w(SIDE + 2 * m.b(OWNER + j)))
                and distance(m, i, j) < 3000):
            m.sb(TARGET + i, j)
            return j
    return -1


def sort_found(m):
    """0x2c99a : objects found (71BC : number, 71BD : objects, 71C7 : distances), the nearest first."""
    n = m.b(0x71BC)
    for a in range(n - 1):
        for b in range(a + 1, n):
            if m.w(0x71C7 + 2 * b) < m.w(0x71C7 + 2 * a):
                x, y = m.w(0x71C7 + 2 * a), m.w(0x71C7 + 2 * b)
                m.sw(0x71C7 + 2 * a, y)
                m.sw(0x71C7 + 2 * b, x)
                x, y = m.b(0x71BD + a), m.b(0x71BD + b)
                m.sb(0x71BD + a, y)
                m.sb(0x71BD + b, x)


def found(m, j):
    n = m.b(0x71BC)
    m.sb(0x71BD + n, j)
    m.sw(0x71C7 + 2 * n, m.w(RANGE))
    m.sb(0x71BC, n + 1)


def heat_seeker(m, i):
    """0x3e702 : a decoy, else its target while it is ahead, else the hottest engine seen from behind."""
    j = decoy_near(m, i, False)
    if j >= 0:
        aim(m, i, sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i)))
    elif m.w(AHEAD) >= 0 and m.b(TARGET + i) != -1:
        aim(m, i, m.vec(TO))
    else:
        m.sb(TARGET + i, -1)
        m.sb(0x71BC, 0)
        for j in range(10):
            if j != i and m.w(TYPE + 2 * j) >= 12:
                facing(m, i, j)
                if m.w(RANGE) < 9000 and m.w(AHEAD) > 0 and m.w(SEEN_FROM) < 0:
                    found(m, j)
        sort_found(m)
        n = m.b(0x71BC)
        if n > 0:
            hot = 3
            while hot > 0:
                for a in range(n):
                    j = m.b(0x71BD + a)
                    if m.w(TYPE + 2 * j) == 13 or m.b(DRAW + j) == hot:
                        m.sb(TARGET + i, j)
                        hot = 0
                        break
                hot -= 1
        if m.b(TARGET + i) == -1:
            destroy(m, i, i)
        return
    full_ahead(m, i)


def friend_or_foe(m, i):
    """0x3e88b : once free (6FFE = 4) : a decoy of the enemy, else the nearest ship of the other side."""
    if m.w(HELD + 2 * i) != 4:
        return
    j = decoy_near(m, i, True)
    if j >= 0:
        aim(m, i, sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i)))
    elif m.b(TARGET + i) != -1:
        aim(m, i, m.vec(TO))
    else:
        m.sb(0x71BC, 0)
        for j in range(10):
            if j == i or m.w(TYPE + 2 * j) < 12:
                continue
            if m.w(SIDE + 2 * j) == m.w(SIDE + 2 * m.b(OWNER + i)) and m.b(0x67B6 + j) != -1:
                continue                                # (a friend whose transponder is broken : taken for an enemy)
            m.sw(RANGE, distance(m, i, j))
            if m.w(RANGE) < 9000:
                found(m, j)
        sort_found(m)
        if m.b(0x71BC) > 0:
            m.sb(TARGET + i, m.b(0x71BD))
        return
    full_ahead(m, i)


def decoy(m, i):
    """0x3e9f4 : the missiles within 3000 : the image recognition ones explode, the others come to it."""
    for j in range(1, 10):
        what = m.w(W641E + 2 * j)
        if m.w(TYPE + 2 * j) != 11 or what == 0x14 or distance(m, i, j) >= 3000:
            continue
        if what == 0x12:
            destroy(m, j, i)
        elif what in (0x10, 0x11):
            m.sb(TARGET + j, i)


def mine(m, i):
    """0x3ea5d : near a ship, it explodes."""
    if m.w(SPIN + 2 * i) != -1:
        return
    for j in range(10):
        if j == i or m.w(TYPE + 2 * j) < 12:
            continue
        d = distance(m, i, j)
        if m.w(record(m, i) + 0x1A) > d or (d < 50 and m.random(7) == 0):
            destroy(m, i, i)
            return


# --- a step -------------------------------------------------------------------------------------------
def lived(m, i):
    """0x48e24 : life of the object, - 1 each step ; -1 : no end."""
    a = SPIN + 2 * i
    if m.w(a) != -1:
        m.sw(a, m.w(a) - 1)
    return m.w(a)


def timers(m):
    """0x48e4b : life and end of each object."""
    for i in range(NVIEW):
        t = m.w(TYPE + 2 * i)
        if t in LIFE and LIFE[t](m, i) == "end":
            return


def life_spark(m, i):
    if m.w(W641E + 2 * i) == 0x2F and lived(m, i) == -1 and m.w(SCREEN_X + 2 * i) == m16(HIDDEN):
        remove(m, i)


def life_explosion(m, i):
    w, step = m.w(W641E + 2 * i), m.w(SCRIPT + 2 * i)
    so2 = f.CAMPAIGN == 2 and w == 0x41                 # (SO2's explosion 41h : a flash in its first 6 steps ; the 7th, the areas
    if so2 and step == 6:                               #  gone : the one the player is in left, 0x43118, and their number 0)
        import fields
        fields.leave(m)
        m.sw(fields.NFIELDS, 0)
        return
    if (w == 0x25 and step == 12 or so2 and 0 <= step <= 5) and m.w(SCREEN_X + 2 * i) != m16(HIDDEN):
        asked.append(("flash",))                        # (the whole picture flashes : palette of the original)
        m.sw(0xADBC, 0)
        for a, b in ((0xB41E, 0x110), (0xB420, 0x112), (0xB422, 0x114)):
            m.sw(a, m.w(b))
        m.sw(0x939D, m.w(0x939D) + 1)


def life_debris(m, i):
    if m.w(W641E + 2 * i) not in (0x3D, 0x2C) and lived(m, i) == -1 and m.w(SCREEN_X + 2 * i) == m16(HIDDEN):
        remove(m, i)


def life_flame(m, i):
    if m.w(W641E + 2 * i) in (0xC, 0x2B):
        remove(m, i)


def life_shot(m, i):
    what = m.w(W641E + 2 * i)
    hit = False
    if what == 12:                                      # flak : explodes near a torpedo that the defence has seen
        for j in range(10):
            if m.w(TYPE + 2 * j) == 11 and m.w(W641E + 2 * j) == 0x13 and m.w(0xC518 + 2 * j) and distance(m, i, j) < 200:
                destroy(m, i, m.b(OWNER + i))
                hit = True
    if not hit and lived(m, i) == 0:
        if what == 12:
            destroy(m, i, m.b(OWNER + i))
        else:
            remove(m, i)


def life_mine(m, i):
    if m.b(LAUNCHED + i) > 0:
        m.sb(LAUNCHED + i, m.b(LAUNCHED + i) - 1)
    if lived(m, i) == 0:
        destroy(m, i, i)


def life_missile(m, i):
    k = 2 * i
    what = m.w(W641E + k)
    m.sb(DRAW + i, 0)
    if what == 0x14:
        if lived(m, i) <= 0:
            destroy(m, i, i)
        return
    if m.b(LAUNCHED + i) > 0:
        m.sb(LAUNCHED + i, m.b(LAUNCHED + i) - 1)
    if what != 15 and m.w(HELD + k) == 4 and m.w(0x70A8 + 2 * m.b(TARGET + i)) == 1:
        destroy(m, i, i)                                # (its target has cloaked)
    elif m.w(HELD + k) == 1 and m.w(0x8FCB) == 0:
        if lived(m, i) <= 0:                            # thrown clear : its engine starts
            m.sw(HELD + k, 4)
            m.sw(SPIN + k, m.w(record(m, i) + 0x22))
            if what == 15 or f.CAMPAIGN == 2 and what == 0x40:     # (SO2 : its missile 40h too)
                m.svec(SPEED + 12 * i, component(m, m.vec(SPEED + 12 * i), m.vec(FRONT + 12 * i)))
    elif lived(m, i) <= 0:
        destroy(m, i, i)


def life_ship(m, i):
    k, t = 2 * i, m.w(TYPE + 2 * i)
    countdown(m, 0xC9DA + k)
    countdown(m, 0x7152 + k)
    if m.w(W641E + k) < 0x3A:
        countdown(m, 0xC9DA + k)
    countdown(m, 0xC9B2 + k)
    countdown(m, 0xC406 + k)
    for j in range(3):
        countdown(m, 0xCD6C + 6 * i + 2 * j)
    countdown(m, 0x70BC + k)
    m.sw(0x70D0 + k, m.w(0x70D0 + k) + 1)
    countdown(m, 0x70F8 + k)
    m.sb(DRAW + i, 0)
    n, dying = lived(m, i), m.w(STATE + k) == 9
    if n > 0:
        if m.w(0x7012 + k) == 1:
            m.sw(SIZE + k, (m.w(SIZE + k) & 0xFFFF) >> 1)
        if dying and t >= 13:                           # a big ship dies : explosions, then the great one
            if n == (8 if m.l(0x39B9) else 4) - 1:
                fireball(m, i)
                blast(m, m.w(record(m, i) + 0x28), i)
            else:
                while random3(m, 0, 100) < 0x32:
                    small_explosion(m, i)
    elif n == 0 and dying:
        if m.w(WINGMAN) != -1 and m.b(0x6720 + i) == 0 and m.w(SIDE + k) == 1 and m.random(100) < 20:
            radio(m, m.w(WINGMAN), 7)
        death(m, i)
        if m.w(0xB0):
            return "end"                                # (0x49304 : the flight over : the loop stops)
        if m.w(0x9180) and i == m.w(0xCDAA):            # (0x49318 : the one who ejected : his pod)
            import eject
            eject.pod(m, i)
        return None
    elif n == 0:                                        # (0x4932a : a jump over)
        import jumps
        jumps.life_end(m, i)
    import vidcom
    vidcom.landing(m, i)                                # (0x493c4)


LIFE = {4: life_spark, 5: life_explosion, 6: life_debris, 7: life_flame, 8: life_shot, 10: life_mine, 11: life_missile,
        12: life_ship, 13: life_ship, 14: life_ship}


def objects(m):
    """0x4942a : each object : its script, then what it touches, its rotations, its pilot, its motion ; ships : shields, fuel,
    energy."""
    m.sw(0xCCAC, m.w(0xCCAC) + 1)
    T = lambda i: m.w(TYPE + 2 * i)
    for i in range(NVIEW):
        if T(i) <= 3:
            if T(i) == 1 and m.w(AUTO) != 4:               # (0x4a663 : nothing while the autopilot leaps, AE = 4)
                buoy(m, i)
            continue
        animations(m, i)
        if T(i) >= 8:
            collision(m, i)
            f.rotations(m, i)
            if i >= 10 or m.w(STATE + 2 * i) != 9:
                if (i or m.w(0x7D52)) and m.w(AUTO) != 4:
                    if T(i) == 10:
                        mine(m, i)
                    elif T(i) == 11:
                        pilot_missile(m, i)
                    elif T(i) >= 12:
                        pilot(m, i)
                if T(i) == 12 and m.w(0x9129 + 2 * i):
                    tail_turret(m, i)
                if i < 10 and T(i) >= 11 and (i or m.w(VIEW) == 4):
                    f.actuator(m, i)
        f.motion(m, i)
        if T(i) >= 12:
            loop.shields(m, i)
            if m.l(SETPOINT + 4 * i) > 0:
                f.burn(m, i, 5)
            loop.energy(m, i)


def repair(m):
    """0x2da32, each image, from the instruments : now and then a system of the player gets better."""
    if m.random(500) >= 2:
        return
    n = m.random(2)
    if n == 0 and m.b(DAMAGE + 2) < 4:
        mend(m, 1, 2)
    elif n == 1 and m.b(DAMAGE) < 4:
        if mend(m, 2, 0):
            engine_damage(m, 0, -1)
    elif n == 2 and m.w(record(m, 0) + 0x26) - 3 < m.b(0x67C0):
        m.sb(0x67C0, m.b(0x67C0) - 1)


def mend(m, least, s):
    """0x2d9e2 : one degree less, down to least."""
    if m.b(DAMAGE + s) <= least:
        return False
    m.sb(DAMAGE + s, m.b(DAMAGE + s) - 1)
    asked.append(("mended", s))
    rd.say_weapons(m, rd.cstr(m, m.w(0x79D6 + 2 * s)) + b" FIXD", m.b(0x8A86) & 0xFF, 8)
    return True


def lights(m):
    """0x5baa (0x5c8b, each step, front view) : the lights of the hits fade : - 4."""
    if m.w(VIEW) in (0, 4):
        for n in range(6):
            a = LIGHTS + 6 * n
            if m.w(a):
                m.sw(a, m.w(a) - 4)
                m.sw(a + 4, 0)
            m.sw(a + 2, 0)


def flash(m):
    """0x7031, its first lines, each image : red of the hits (B41E : 30h, - 4 an image) ; flash of the great explosions (ADBC :
    table 0110, red, green, blue). B41E, B420, B422 : added to the palette."""
    if m.w(0x939D) == 0:
        if m.w(0xB41E):
            m.sw(0xB41E, m.w(0xB41E) - 4)
        return
    m.sw(0xADBC, m.w(0xADBC) + 1)
    n = m.w(0xADBC)
    if m.w(0x110 + 6 * n):
        for a in range(3):
            m.sw(0xB41E + 2 * a, m.w(0x110 + 6 * n + 2 * a))
    else:
        m.sw(0xB41E, 0)
        m.sw(0xB420, 0)
        m.sw(0xB422, 8)
        m.sw(0x939D, 0)


import lock                                              # noqa : E402 (it uses the functions above)
