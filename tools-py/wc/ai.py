#!/usr/bin/env python3
# Model of the AI of the ships of WC2.EXE (docs/analysis.md, "AI of the ships") : reaction to the threats, orders (flight
# plan, escort, attack, patrol, wingman...), choice of a target, situation, aggressiveness, choice of a manoeuvre, the 50
# manoeuvres, shooting of the fighters, turrets and flak of the big ships, tail turrets. Works on a flight.Mem ; addresses
# in comments : offsets in WC2.EXE. Checked against the original by test_ai.py ; reference of src/ai.i.
# Jumps : jumps.py. Left out (written in "asked") : list of the navigation points (0xa60a, 0xa715), next wave (0x2dbb6), sounds, radio (its orders are written, 6E96).
import flight as f
import loop
import weapons as w
from flight import (s32, m16, div16, fmul, fdiv, dot, normalise, random3, record, flag, set_state, setpoint_towards, change_setpoint,
                    acceleration, difficulty, speed_max, POS, SPEED, RIGHT, TOP, FRONT, TYPE, STATE, TIMER, SIDE, FLAGS, VMAX, YAW,
                    AIM_PITCH, AIM_YAW, AIM_ROLL, SPIN, HELD, SKILL, W641E, SETPOINT, CLASS)
from loop import SCREEN_X, RADIUS, HIDDEN, VIEW, STEPS, OWNER, HULL, add, sub, times, neg, copy_frame, random_sign
from weapons import (ARMOUR, SLOTS, SLOT, S_KIND, S_OFF, S_CLASS, TARGET, TO, TO_N, AHEAD, SEEN_FROM, RANGE, WINGMAN, NERVES, asked, rand, rec,
                     whole, length, fighter, radio, remove, div32, sound, near, way_to, distance, facing, half_turn, aim, look_at, fire,
                     shot_slot, mount, component, passes, escort, destroy)

# per ship : words (2 x i)
ORDER, MODE, LEADER, WHO, PILOT, STYLE = 0x6EC8, 0x6FE0, 0x6EB4, 0x6EDC, 0x6E1E, 0x6E46
MANOEUVRE, COUNT, SITUATION, HOLD, CLOAK, CLOAK_WAIT, AFRAID = 0x7012, 0x708A, 0x8E2A, 0x7062, 0x70A8, 0x70BC, 0x7152
NO_FIRE, SHELL, SHELL_WARN, MISSILES_WAIT = 0x70F8, 0xC9B2, 0xC9C6, 0xC9DA
# per ship : bytes
STAGE, NERVE, CLOCK, PERIOD, TURNS, THREAT, BUSY, NAVPOINT = 0x7080, 0x715C, 0x6766, 0x6770, 0x7076, 0x7058, 0x709E, 0x7026
GOAL, DEST = 0x6568, 0x6EF0                             # vectors (12 x i) : point aimed at ; end of the order
NEAREST, SOON, SECTOR, ENEMIES = 0x440A, 0xCC9C, 0x441C, 0x441E    # ship found ; time before the collision ; sector ; its enemies
GROUP, GROUP_D = 0x718C, 0x719C                         # list of ships (bytes, FF) and their distances (words)
STAY, MARGIN, BETTER = 0xCCA0, 0xCCA2, 0x8E7C           # chance of ending the manoeuvre ; safety distance ; wingman jealous
CALM, SINCE, DISCIPLINE = 0x717A, 0x717C, 0x7184        # wingman : free to attack, countdown of his patience
PILOTS, SECTORS, NAVS = 0x75CE, 0x71DC, 0x44F0          # records : 60, 101, 26 bytes
NAV_LIST, NAV_NOW, NAV_N = 0x44E3, 0x44E2, 0x44E1


def W(m, a, i):
    return m.w((a + 2 * i) & 0xFFFF)


def B(m, a, i):
    return m.b((a + i) & 0xFFFF)


def V(m, a, i):
    return m.vec((a + 12 * i) & 0xFFFF)


def out_of(m, n):
    """Draw of the C library, 0 to n - 1."""
    return rand(m) * n // 0x8000


def field(m, i, o):
    return m.w((record(m, i) + o) & 0xFFFF)


def alive(m, i):
    return W(m, TYPE, i) >= 12 and W(m, STATE, i) != 9


def foe(m, i, j):
    """j : a ship alive of another side than i."""
    return alive(m, j) and W(m, SIDE, j) != W(m, SIDE, i)


# --- speeds -------------------------------------------------------------------------------------------
def stop(m, i):                     # 0x40dbd
    setpoint_towards(m, i, 0)


def slow(m, i):                     # 0x40dce
    setpoint_towards(m, i, 0x500)


def half_speed(m, i):
    """0x40de0 : half of the cruising speed (class, +2C)."""
    setpoint_towards(m, i, (field(m, i, 0x2C) >> 1) << 8)


def cruise(m, i):                   # 0x40e0c
    setpoint_towards(m, i, field(m, i, 0x2C) << 8)


def full(m, i):                     # 0x40e36
    setpoint_towards(m, i, W(m, VMAX, i) << 8)


def speed_of(m, i, j):              # 0x40e58
    setpoint_towards(m, i, m.l((SETPOINT + 4 * j) & 0xFFFF))


def speed(m, i):
    """0x2c93f : speed of i, integer."""
    return whole(length(m, m.vec(SPEED + 12 * i)))


def may_burn(m, i):
    """0x4046b : no afterburner yet, and not above the maximum speed."""
    return m.w(STATE + 2 * i) != 1 and speed(m, i) <= m.w(VMAX + 2 * i)


def burn(m, i, n):                  # 0x2f945
    f.afterburner(m, i, n)


# --- angles -------------------------------------------------------------------------------------------
def steady(m, i):
    """0x2c919 : nothing left to turn."""
    for a in (AIM_YAW, AIM_PITCH, AIM_ROLL):
        m.sw(a + 2 * i, 0)


def turned(m, i):                   # 0x409d1
    return int(not (m.w(AIM_ROLL + 2 * i) or m.w(AIM_YAW + 2 * i) or m.w(AIM_PITCH + 2 * i)))


def ready(m, i):
    """0x40998 : may change its mind : turn finished, or the enemy at its best."""
    return difficulty(m) > 120 or turned(m, i)


def ahead(m, i, p):
    """0xea43 : distance of the point p, cosine from the front of i."""
    m.sw(RANGE, way_to(m, i, p) - m.w(RADIUS + 2 * i))
    v = normalise(m.t, m.vec(TO))
    m.svec(TO_N, v)
    m.sw(AHEAD, m16(m16(dot(v, m.vec(FRONT + 12 * i))) * 100) >> 8)
    m.sl(0xAB0, m.l(0xAB0) + 1)


def look(m, i, j):
    """0xeaaf : weapons.facing, j may be -1 (the original reads before its tables)."""
    ahead(m, i, V(m, POS, j))
    m.sw(RANGE, m.w(RANGE) - W(m, RADIUS, j))
    v = neg(m.vec(TO_N))
    m.svec(TO_N, v)
    m.sw(SEEN_FROM, m16(m16(dot(v, V(m, FRONT, j))) * 100) >> 8)


def gap(m, i, j):
    """0xea1c : distance from edge to edge, j may be -1."""
    return m16(way_to(m, i, V(m, POS, j)) - W(m, RADIUS, j))


def turn_to(m, i, p):
    """0xed47 : towards the point p."""
    aim(m, i, sub(p, m.vec(POS + 12 * i)))


def turn_at(m, i, j):               # 0xed7b
    turn_to(m, i, V(m, POS, j))


def turn_away(m, i, j):             # 0xed96
    aim(m, i, sub(m.vec(POS + 12 * i), V(m, POS, j)))


def beside(m, i, p):
    """0xedd3 : a quarter of a turn away from the point p : round it."""
    turn_to(m, i, p)
    a = AIM_YAW + 2 * i
    m.sw(a, m.w(a) + (90 if m.w(a) < 0 else -90))


def along(m, i, j):
    """0xeee2 : the same direction as j."""
    if j != -1:
        aim(m, i, V(m, FRONT, j))


def shift(m, p, axis, n):
    """0xda1c : p moved by n along the axis (normalised)."""
    return add(p, times(normalise(m.t, axis), m16(n) << 8)) if n else p


def behind(m, i, j):
    """0xee07 : towards a point behind j."""
    turn_to(m, i, shift(m, V(m, POS, j), V(m, FRONT, j), -(W(m, RADIUS, j) + 500)))


def above(m, i, j):
    """0xee68 : towards a point above j."""
    turn_to(m, i, shift(m, V(m, POS, j), V(m, TOP, j), W(m, RADIUS, j) + 500))


def bank(m, i, j):
    """0xeb63 : roll that brings the top of i on that of j."""
    top = m.vec(TOP + 12 * i)
    v = normalise(m.t, [dot(top, V(m, RIGHT, j)), dot(top, V(m, TOP, j)), 0])
    a = loop.acos(m, v[1])
    return half_turn(a if v[0] < 0 else 360 - a)


def some_turn(m, i, n):
    """0x3f188 : n degrees, of one of the four ways."""
    k = m.random(3)
    m.sw((AIM_YAW if k < 2 else AIM_PITCH) + 2 * i, -n if k & 1 else n)


def limit(m, i, n):
    """0x40789 : yaw and pitch between -n and n."""
    for a in (AIM_YAW + 2 * i, AIM_PITCH + 2 * i):
        m.sw(a, max(-n, min(n, m.w(a))))


def danger_at(m, i, p):
    """The point p on the axes of i : right, top."""
    m.sw(AIM_ROLL + 2 * i, 0)
    return loop.frame(m, sub(p, m.vec(POS + 12 * i)), i)[:2]


def escape(m, i, j, n):
    """0x3ed50 : n degrees away from where j will be."""
    x, y = danger_at(m, i, add(V(m, POS, j), V(m, SPEED, j)))
    if abs(x) < abs(y):
        m.sw(AIM_YAW + 2 * i, -n if x > 0 else n)
    else:
        m.sw(AIM_PITCH + 2 * i, -n if y > 0 else n)


def avoid(m, i, j, after, n):
    """0x3ee20 : n degrees away from the place of j after so many steps."""
    x, y = danger_at(m, i, add(times(V(m, SPEED, j), after << 8), V(m, POS, j)))
    if abs(y) > abs(x):
        m.sw(AIM_YAW + 2 * i, -n if x < 0 else n)
    else:
        m.sw(AIM_PITCH + 2 * i, -n if y > 0 else n)


# --- state of the AI ----------------------------------------------------------------------------------
def manoeuvre(m, i, n):
    """0x40d22."""
    m.sw(MANOEUVRE + 2 * i, n)
    m.sb(STAGE + i, 0)
    m.sw(COUNT + 2 * i, 0)


def done(m, i):
    """0x41af7 : end of the manoeuvre."""
    set_state(m, i, -1)
    manoeuvre(m, i, -1)


def stage(m, i):
    """0x41bfd : next stage."""
    if m.w(MANOEUVRE + 2 * i) != -1:
        m.sb(STAGE + i, m.b(STAGE + i) + 1)


def count(m, i, d=1):
    v = m16(m.w(COUNT + 2 * i) + d)
    m.sw(COUNT + 2 * i, v)
    return v


def step(m, i, n):
    """0x40cdd : step n of its order, no more target."""
    manoeuvre(m, i, -1)
    m.sw(HELD + 2 * i, n)
    m.sb(TARGET + i, -1)


def step_keep(m, i, n):
    """0x40d02 : the same, the target kept."""
    manoeuvre(m, i, -1)
    m.sw(HELD + 2 * i, n)


def mode(m, i, n):
    """0x40c91."""
    steady(m, i)
    step(m, i, -1)
    m.sw(MODE + 2 * i, n)


def attack_mode(m, i, j, n):
    """0x416c6 : mode n, target j (the aces say it : 0x40360)."""
    if m.w(MODE + 2 * i) != n:
        mode(m, i, n)
        if m.w(SKILL + 2 * i) == 5 and m.w(SIDE + 2 * i) == 1 and m.w(0x8E7E) == 0:
            radio(m, i, 0x17)
            m.sw(0x8E7E, 1)
    m.sb(TARGET + i, j)


def order(m, i, n):
    """0x40c2a : a new order ; 5 (flight) : an enemy left ? else the next wave."""
    if n == 5 and m.w(SIDE + 2 * i) == 1:
        enemies_near(m)
    mode(m, i, -1)
    m.sw(ORDER + 2 * i, n)


def order_later(m, i, n):
    """0x40c64 : an attack goes on."""
    if m.w(MODE + 2 * i) == 8:
        m.sw(ORDER + 2 * i, n)
    else:
        order(m, i, n)


def enemies_near(m):
    """0x407f4 with 1 : is one within 16000 ? None : the next wave."""
    for j in range(10):
        if alive(m, j) and m.w(SIDE + 2 * j) == 1 and m.w(ORDER + 2 * j) != 5 and gap(m, 0, j) < 16000:
            return True
    if m.w(ENEMIES) != -1:
        if loop.MISSION:
            import mission
            mission.wave_over(m, 1)
        else:
            asked.append(("wave",))
    return False


# --- who, where ---------------------------------------------------------------------------------------
def gone(m, i):
    """0x40736 : no target there any more."""
    return i == -1 or W(m, TYPE, i) < 12 or W(m, MANOEUVRE, i) == 9


def ship_of(m, p):
    """0x408aa : ship of the pilot p."""
    if p == -1:
        m.sw(0xCC90, -1)
        return -1
    return escort(m, p)


def has(m, i, kind):
    """Slot of the first weapon of this kind, -1 (0x2bb21, 0x2f7d8)."""
    a = SLOTS + SLOT * i
    return next((j for j in range(m.b(a)) if m.w(a + 10 * j + S_KIND) == kind), -1)


def target_for(m, i, j):
    """0x4170c : j, an enemy that i sees and can hurt."""
    if j == -1 or W(m, CLOAK, j) == 1:
        return False
    if has(m, i, 19) == -1 and not passes(m, j, i):
        return False
    return not gone(m, j) and W(m, SIDE, j) != W(m, SIDE, i)


def nearest(m, i, d):
    """0x40f21 : nearest target nearer than d : 440A, 4408."""
    m.sw(RANGE, 0)
    m.sw(NEAREST, -1)
    for j in range(10):
        if not foe(m, i, j) or not target_for(m, i, j):
            continue
        n = way_to(m, j, m.vec(POS + 12 * i))
        if n & 0xFFFF < d and (m.w(NEAREST) == -1 or n < m.w(RANGE)):
            m.sw(NEAREST, j)
            m.sw(RANGE, n)
    j = m.w(NEAREST)
    if j != -1:
        look(m, i, j)
        m.sw(RANGE, gap(m, i, j))
    return j


def any_foe(m, i, d):
    """0x40fd5 : the first enemy nearer than d : 440A."""
    m.sw(NEAREST, -1)
    for j in range(10):
        if foe(m, i, j):
            n = gap(m, i, j)
            m.sw(RANGE, n)
            if n < d:
                m.sw(NEAREST, j)
                return True
    return False


def attacker(m, i, d):
    """0x410ca : the first enemy that aims at i, nearer than d."""
    for j in range(10):
        if foe(m, i, j) and m.b(TARGET + j) == i:
            n = gap(m, j, i)
            m.sw(RANGE, n)
            if n & 0xFFFF < d:
                m.sw(NEAREST, j)
                return True
    m.sw(NEAREST, -1)
    return False


def nearest_attacker(m, i):
    """0x41134."""
    m.sw(NEAREST, -1)
    for j in range(10):
        if foe(m, i, j) and m.b(TARGET + j) == i:
            n = gap(m, j, i)
            if m.w(NEAREST) == -1 or n & 0xFFFF < m.w(RANGE) & 0xFFFF:
                m.sw(NEAREST, j)
                m.sw(RANGE, n)
    return m.w(NEAREST) != -1


def on_my_tail(m, i):
    """0x40a2c : an enemy that aims at i and sits behind it (0x409fc), -1."""
    for j in range(10):
        if foe(m, i, j) and m.b(TARGET + j) == i:
            look(m, i, j)
            if m.w(AHEAD) < -70 and m.w(SEEN_FROM) > 90 and m.w(RANGE) < 4000:
                return j
    return -1


def missile_after(m, i):
    """0x40ab5 : missile that aims at i, 0."""
    return next((j for j in range(10) if m.w(TYPE + 2 * j) == 11 and m.b(TARGET + j) == i), 0)


def health(m, i):
    """0x41826 : shape of the ship in percent : its four armours, its hull."""
    if W(m, TYPE, i) < 12:
        return 100
    r = record(m, i)
    n = 0
    for k, part in enumerate((0x17, 0x1B, 0xC, 0xC)):
        n += div32(s32(part * m.w(ARMOUR + 8 * i + 2 * k)), m.w(r + 0xE3 + 2 * k))
    return m16(n + 26 - div16(m16(m.b(0x67C0 + i) * 26), m.w(r + 0x26)))


def lost(m, p):
    """0x41398 : pilot dead or out."""
    return p == -1 or m.b(PILOTS + 0x37 + 60 * p) in (2, 3)


def unwilling(m, i):
    """Too weak for its duty ? 70 % less 15 per degree of skill (0 to 4)."""
    h = health(m, i)
    return h <= 70 - max(0, min(4, m.w(SKILL + 2 * i))) * 15


def sector_of(m, i):
    """0x722b : sector where i is."""
    for k in range(10):
        s = SECTORS + 101 * k
        if m.b(s + 0x1E) == 1 and m.b(s + 0x2D) == m.w(0xC5F8):
            if whole(length(m, sub(m.vec(s + 0x1F), m.vec(POS + 12 * i)))) < m.w(s + 0x2B):
                return k
    return m.w(SECTOR)


def strays(m, i):
    """0x4165c : a friend far away, in a sector with enemies, is lost : 1."""
    if m.b(TURNS + i) & 7 or m.w(SIDE + 2 * i) == 1 or m.random(8):
        return False
    k = sector_of(m, i)
    if k == m.w(SECTOR):
        return False
    for j in range(10):                                 # (0x4160d)
        p = m.w(SECTORS + 101 * k + 0x51 + 2 * j)
        if p != -1 and m.w(PILOTS + 0x17 + 60 * p) != m.w(SIDE + 2 * i):
            break
    else:
        return False
    if gap(m, i, 0) <= 10000:
        return False
    destroy(m, i, -1)
    return True


# --- destinations -------------------------------------------------------------------------------------
def next_place(m, i, a):
    """0x414f9 : next point of the flight plan -> vector a."""
    if m.w(SIDE + 2 * i) == 1:
        m.svec(a, m.vec(SECTORS + 0x1F + 101 * m.w(WHO + 2 * i)))
        return
    for n in range(m.b(NAVPOINT + i) + 1, 8):
        k = m.b(NAV_LIST + n)
        p = (NAVS + 26 * k) & 0xFFFF
        if m.w(p) == 0:
            m.svec(a, m.vec(p + 9))
        elif m.w(p) == 1:
            who = m.b(p + 2)
            j = ship_of(m, who)
            m.svec(a, m.vec(POS + 12 * j) if j != -1 else m.vec(SECTORS + 0x1F + 101 * who))
        else:
            continue
        m.sb(NAVPOINT + i, n)
        return


def first_place(m, i, a):
    """0x415e4."""
    if m.w(SIDE + 2 * i) == 0:
        m.sb(NAVPOINT + i, m.b(NAV_NOW) - 1)
    next_place(m, i, a)


def where_is(m, p, a):
    """0x41473 : place of the pilot p -> vector a."""
    j = ship_of(m, p)
    if j != -1:
        m.svec(a, m.vec(POS + 12 * j))
        return
    if p == -1 or m.b(PILOTS + 0x37 + 60 * p) == 3:
        return
    k = None                                            # (0x41401 : its sector)
    for n in range(10):
        s = SECTORS + 101 * n
        if any(m.w(s + 0x51 + 2 * q) == p for q in range(10)):
            if m.b(s + 0x1E) == 1:
                k = n
                break
            k = n if k is None else k
    if k is None:
        m.svec(a, [0, 0, 0])
        return
    while m.b(SECTORS + 0x1E + 101 * k) > 1:
        k -= 1
    m.svec(a, add(m.vec(SECTORS + 0x1F + 101 * k), m.vec(PILOTS + 0x1E + 60 * p)))


def mark(m, n):
    """0xa253(n, 1) : navigation point seen."""
    m.sb(NAVS + 4 + 26 * n, m.b(NAVS + 4 + 26 * n) | 1)


# --- formation ----------------------------------------------------------------------------------------
def group(m, i):
    """0x40ae5 : i and those that follow it."""
    g = [i] + [j for j in range(10) if m.w(LEADER + 2 * j) == i]
    for k, j in enumerate(g + [-1]):
        m.sb(GROUP + k, j)
    return g


def scatter(m, i):
    """0x40b74 : the group breaks up : each away from the centre (0x40b1f)."""
    g = group(m, i)
    c = [0, 0, 0]
    for j in g:
        c = add(c, m.vec(POS + 12 * j))
    c = [fdiv(x, len(g) << 8) for x in c]
    for j in g:
        p = m.vec(POS + 12 * j)
        m.svec(GOAL + 12 * j, add(times(sub(p, c), 0xA00), p))
        steady(m, j)
        mode(m, j, 11)


def speed_by(m, i, d, v):
    """0x3f2ca : speed on the way to a place that moves at the speed v : brakes in time."""
    n = (d & 0xFFFF) // (max(whole(m.l(SETPOINT + 4 * i)), 1) & 0xFFFF)
    a = acceleration(m, i)
    e = s32(s32(n * a) - abs(s32(v - m.l(SETPOINT + 4 * i))))
    if e <= 0:
        setpoint_towards(m, i, v)
    else:
        change_setpoint(m, i, 0x100 if e < 0x3200 else a)


def formation(m, i):
    """0x3f6f5 : to its place beside its leader (65E0 : right, top, front)."""
    j = m.w(LEADER + 2 * i)
    a = 0x65E0 + 6 * i
    p = V(m, POS, j)                                    # (0x3f1e4)
    for o, axis in ((4, FRONT), (2, TOP), (0, RIGHT)):
        p = shift(m, p, V(m, axis, j), m.w(a + o))
    for _ in range(3):                                  # (0x3f270)
        p = add(p, V(m, SPEED, j))
    m.svec(GOAL + 12 * i, p)
    ahead(m, i, add(m.vec(POS + 12 * i), V(m, FRONT, j)))                 # 0x3f5be
    same = m.w(AHEAD)
    ahead(m, i, p)
    d = m.w(RANGE)
    if m.w(AHEAD) < 40:
        slow(m, i)
    elif d > 2000:
        full(m, i)
        if d > 3000 and m.w(AHEAD) > 70 and may_burn(m, i):
            burn(m, i, 5)
    elif d > 200:
        speed_by(m, i, d, m.l((SETPOINT + 4 * j) & 0xFFFF))
    else:
        speed_of(m, i, j)
    if d < 200:
        steady(m, i)
        if same > 90:
            copy_frame(m, j, i)
            return
        along(m, i, j)
    elif ready(m, i):
        aim(m, i, m.vec(TO))
    if d < 700:
        limit(m, i, 10)
        if same > 90:
            m.sw(AIM_ROLL + 2 * i, bank(m, i, j))


def take_over(m, i):
    """0x412a3 : the order of its leader becomes its own."""
    j = m.w(LEADER + 2 * i)
    if j == -1 or m.w(TYPE + 2 * i) < 12:
        return
    m.sw(ORDER + 2 * i, W(m, ORDER, j))
    m.sw(WHO + 2 * i, W(m, WHO, j))
    m.svec(DEST + 12 * i, V(m, DEST, j))
    m.sw(LEADER + 2 * i, -1)


def succeed(m, i):
    """0x41311 : its leader is gone : i leads the others."""
    j = m.w(LEADER + 2 * i)
    if j == -1 or m.w(TYPE + 2 * i) < 12:
        return
    take_over(m, i)
    m.sw(LEADER + 2 * i, W(m, LEADER, j))
    for k in range(10):
        if m.w(LEADER + 2 * k) == j:
            m.sw(LEADER + 2 * k, i)


# --- threats : collisions ahead -----------------------------------------------------------------------
def collision_time(m, i, j):
    """0x40497 : steps before i and j touch (30 and more : no danger)."""
    r = m16(m.w(RADIUS + 2 * i) + m.w(RADIUS + 2 * j) + 30)
    p = sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i))
    d = length(m, p)
    v = sub(m.vec(SPEED + 12 * j), m.vec(SPEED + 12 * i))
    n = length(m, v)
    if n == 0:
        return 0x7FBC
    t = whole(fdiv(d, n))
    if t >= 30:
        return t
    at = lambda k: whole(length(m, add(p, times(v, k << 8))))
    q = at(t)
    if q > r:
        return 25 if m16(2 * r) >> 4 > q else 0x7D00
    k = 0
    while k < t:
        k += max(1, (t - k) >> 1)
        if at(k) <= r:
            break
    return k


def threat(m, i):
    """0x40678 : what i is about to hit, -1 ; its time : CC9C."""
    m.sw(SOON, 1000)
    best, who = 30, -1
    rocks = m.w(0x44C9)
    for j in range(67 if rocks else 10):
        t = m.w(TYPE + 2 * j)
        if t == 0 or j == i or t == 11 or (rocks and t < 9):
            continue
        if t == 9 and m16(HIDDEN) in (m.w(SCREEN_X + 2 * j), m.w(SCREEN_X + 2 * i)):
            continue                                    # (0x40638 : an asteroid only if it is seen, and i too)
        n = collision_time(m, i, j)
        if n < best:
            best, who = n, j
    if who != -1:
        m.sw(SOON, best)
    return who


def calm(m, i):                     # 0x403ce
    m.sw(FLAGS + 2 * i, 0)
    m.sb(THREAT + i, -1)
    m.sw(HOLD + 2 * i, 0)


def reaction(m, i):
    """0x3eff4 : 1 : busy with a danger."""
    j = threat(m, i)
    if j != -1:                                         # (0x403f1)
        if m.b(THREAT + i) != j:
            m.sb(THREAT + i, j)
            steady(m, i)
        m.sw(HOLD + 2 * i, 3)
        m.sw(FLAGS + 2 * i, m.w(FLAGS + 2 * i) | 1)
        m.sw(TIMER + 2 * i, 0)
        set_state(m, i, -1)
    if flag(m, i, 1):
        danger(m, i)
    return flag(m, i, 1)


def danger(m, i):
    """0x3ef0a."""
    j, t = m.b(THREAT + i), m.w(SOON)
    if j == -1:
        calm(m, i)
        return
    if t >= 30:                                         # gone : three more steps (0x4043b)
        full(m, i)
        m.sw(HOLD + 2 * i, m.w(HOLD + 2 * i) - 1)
        if m.w(HOLD + 2 * i) > 0:
            m.sw(FLAGS + 2 * i, m.w(FLAGS + 2 * i) | 2)
        else:
            calm(m, i)
        return
    ahead(m, i, m.vec(POS + 12 * j))
    if m.w(AHEAD) > 75 and m.w(SEEN_FROM) < -70:
        stop(m, i)
    elif m.w(AHEAD) < -70 and may_burn(m, i):
        burn(m, i, 8)
    else:
        full(m, i)
    if not ready(m, i):
        return
    if m.w(AHEAD) < -60 and m.w(SEEN_FROM) > 60:
        some_turn(m, i, 14)
    else:
        avoid(m, i, j, t >> 1, max(0, min(m.w(AHEAD), 25)))


def wait(m, i):
    """0x3f06b : 1 : nothing to decide at this step."""
    k = 2 * i
    if m.w(STATE + k) == 9:
        return True
    m.sb(CLOCK + i, m.b(CLOCK + i) - 1)
    if m.w(TYPE + k) < 13 and reaction(m, i):
        return True
    if m.w(STEPS) & 1 and i == m.w(WINGMAN) and m.w(BETTER) == 0:
        return True
    if m.w(TYPE + k) == 12 and difficulty(m) >= 120:
        others = sum(m.w(TYPE + 2 * j) == 12 and m.w(SIDE + 2 * j) != m.w(SIDE) for j in range(10))    # (0x3f03a)
        if others < 3 and m.w(SIDE + k) != m.w(SIDE):
            m.sb(CLOCK + i, 0)
    if m.b(CLOCK + i) > 0:
        return True
    m.sb(TURNS + i, m.b(TURNS + i) + 1)
    m.sb(CLOCK + i, m.b(PERIOD + i))
    return False


# --- targets ------------------------------------------------------------------------------------------
def new_target(m, i):
    """0x3f116 : the player now and then, else the nearest."""
    if m.w(SIDE + 2 * i) == 1 and out_of(m, 100) < 50 and not attacker(m, 0, 16000) and gap(m, i, 0) < 5000:
        m.sb(TARGET + i, 0)
    else:
        m.sb(TARGET + i, nearest(m, i, 16000))


def choose(m, i):
    """0x3c98a : the one on its tail, else its target, else a new one."""
    j = on_my_tail(m, i)
    if j != -1 and m.b(TARGET + i) != j:
        m.sb(TARGET + i, j)
    elif not target_for(m, i, m.b(TARGET + i)):
        new_target(m, i)
    return m.b(TARGET + i)


def choose_ordered(m, i):
    """0x3c9d9 : the target of its order first."""
    j = ship_of(m, m.w(WHO + 2 * i))
    if j == -1:
        m.sb(TARGET + i, choose(m, i))
    elif m.w(TYPE + 2 * j) == 1 or lost(m, m.w(WHO + 2 * i)):
        choose(m, i)
    elif not unwilling(m, i):
        m.sb(TARGET + i, -1 if m.w(SIDE + 2 * j) == m.w(SIDE + 2 * i) else j)
    elif target_for(m, i, m.b(TARGET + i)) and out_of(m, 100) > 3:
        choose(m, i)
    else:
        m.sb(TARGET + i, j)
    if m.b(TARGET + i) == -1:
        choose(m, i)
    return m.b(TARGET + i)


# --- fight : situation, aggressiveness, manoeuvre -----------------------------------------------------
def combat(m, i, j):
    """0x3cae1."""
    m.sb(TARGET + i, j)
    assess(m, i)
    execute(m, i)


def level(m, i):
    """0x3f7b1."""
    n = m.b(NERVE + i)
    return 0 if n < 15 else 1 if n < 30 else 2


def by_skill(m, i):
    """0x3f7d5 : one of the list of its skill (8E66)."""
    p = W(m, 0x8E66, min(m.w(SKILL + 2 * i), 4)) & 0xFFFF
    n = 0
    while m.b(p + n) != -1:
        n += 1
    return m.b(p + m.random((n - 1) & 0xFFFF))


def by_table(m, p, i, s):
    """0x3f981 : three bytes : chance of the first, two manoeuvres."""
    now = m.w(MANOEUVRE + 2 * i)
    a, b = m.b(p + 1), m.b(p + 2)
    change = now == -1
    if not ((a == now or b == now or out_of(m, 100) >= 10) and m.w(SITUATION + 2 * i) == s):
        if a < 48 and b < 48:
            change = True
    if not change and m.random(100) < 5:
        change = True
    if change:
        return a if m.random(99) < m.b(p) else b
    return now


def entry(m, i, s):
    """Entry of the table C9EE : style of the pilot, situation, level of aggressiveness."""
    return (0xC9EE + 81 * m.w(STYLE + 2 * i) + 9 * s + 3 * level(m, i)) & 0xFFFF


def by_style(m, i, s):
    """0x3fa39."""
    n = by_table(m, entry(m, i, s), i, s)
    if n == 48:
        return 40 if s == 5 else 29
    return by_skill(m, i) if n == 49 else n


def by_situation(m, i, s):
    """0x3f81c : the friends without a name."""
    change = m.random(100) < 3 or m.w(MANOEUVRE + 2 * i) == -1
    if level(m, i) == 2:
        return 21
    if m.w(SITUATION + 2 * i) == s or m.random(100) < 20:
        if s in (0, 3, 4, 7) and not change:
            return m.w(MANOEUVRE + 2 * i)
    if s in (0, 1):
        if m.w(TYPE + 2 * m.b(TARGET + i)) >= 13:
            return 29
        return 40 if out_of(m, 100) < m.w(SKILL + 2 * i) * 5 + 60 else by_skill(m, i)
    if s == 2:
        return 39
    if s in (3, 7):
        return by_skill(m, i)
    if s == 4:
        return 29 if m.random(100) < m.w(SKILL + 2 * i) * 20 + 30 else by_skill(m, i)
    if s == 5:
        return 26
    if s == 6:
        return 15 if m.w(SKILL + 2 * i) >= 2 else 13
    return 42 if s == 8 else 14


def decide(m, i, s):
    """0x3faf9 : the manoeuvre for the situation s."""
    k = 2 * i
    m.sw(BETTER, 0)
    wing = i == m.w(WINGMAN)
    if m.w(SKILL + k) >= 5 and (m.w(SIDE + k) != 0 or wing):
        n = by_table(m, entry(m, i, s), i, s)
    elif m.w(SIDE + k) == 1:
        n = by_style(m, i, s)
    else:
        n = by_situation(m, i, s)
    if m.w(SIDE + k) == 1 and m.w(AHEAD) > 97 and m.w(RANGE) < 4000:
        shoot(m, B(m, TARGET, i), i)
    if wing:                                            # more kills than him : he goes at every step
        p = next((j for j in range(8) if m.w(0xC1B6 + 2 * j) == m.w(PILOT + k)), 8)
        m.sw(BETTER, int(m.b(0xCC92 + p) < m.b(0xCC88)))
    if s in (3, 7) and m.w(RANGE) < 2000 and m.w(SEEN_FROM) > 94:
        burn(m, i, 10)
    other = m.w(SIDE + k) != m.w(SIDE)
    if difficulty(m) > 120 if other else m.w(BETTER):
        t = m.b(TARGET + i)
        if t != -1 and s != 4 and m.w(STATE + 2 * t) == 1:
            burn(m, i, 10)
        if s != 5 and m.w(CLOAK_WAIT + k) == 0 and m.w(CLOAK + k) == 0:
            n = 47
    if m.w(AFRAID + k) > 0:
        n = 46
    if n == 40 and crowd(m, i) > 1:
        n = 46 if s == 5 else 18
    if m.w(MANOEUVRE + k) != n:
        manoeuvre(m, i, n)
    elif f.CAMPAIGN == 2:                               # (SO2 : 0x40d22 written in place, its stage and count cleared even then)
        m.sb(STAGE + i, 0)
        m.sw(COUNT + k, 0)


def crowd(m, i):
    """0x3faac : friends before it already on the same target (if it is itself in situation 5 : a slip of the original,
    kept)."""
    if m.w(SITUATION + 2 * i) != 5:
        return 0
    return sum(m.w(TYPE + 2 * j) == 12 and m.w(SIDE + 2 * j) == m.w(SIDE + 2 * i) and m.b(TARGET + j) == m.b(TARGET + i)
               for j in range(1, i))


def mood(m, i, s):
    """0x3fcda : aggressiveness after the situation s (0 : calm ; the higher, the more it flees)."""
    skill, a = m.w(SKILL + 2 * i), NERVE + i
    n = B(m, 0x8E70, skill)
    if s in (-1, 2):
        m.sb(a, m.b(a) - B(m, 0x8E76, skill))
    elif s in (3, 4, 7):
        m.sb(a, m.b(a) + n)
    elif s == 5:
        m.sb(a, m.b(a) - n)
    elif s == 6:
        m.sb(a, m.b(a) + 2 * n)
    elif s == 8:
        m.sb(a, div16(m.b(a), 2))
    h = health(m, i)
    m.sb(a, m.b(a) + 2 * n if h < 40 else min(28, m.b(a) + n) if h < 75 else min(7, m.b(a)))
    if s == 6 and m.b(a) >= 30:
        m.sb(a, 29)
    if m.b(a) < 0:
        m.sb(a, 0)


def situation(m, i, j):
    """First part of 0x3fdc0 : -1 nothing, 0 ordinary, 1 slow target, 2 far, 3 on its tail, 4 face to face, 5 behind the
    target, 6 missile, 7 hurt, 8 target dying."""
    look(m, i, m.b(TARGET + i))
    if m.w(STATE + 2 * j) == 9:
        return 8
    a, b, d = m.w(AHEAD), m.w(SEEN_FROM), m.w(RANGE)
    if d > 8000:
        return 2
    if a > 55 and b < -55:
        return 5
    if a > 75 and b > 75 and d < 5000:
        return 7 if m.b(BUSY + i) > 0 and m.w(HULL + 2 * i) > 0 else 4
    if missile_after(m, i):
        return 6
    if m.b(BUSY + i) > 0:
        return 7
    if a < -70 and b > 90 and d < 4000:
        return 0 if m.w(SIDE + 2 * i) == 1 and difficulty(m) <= 30 else 3
    return 1 if m.l(SETPOINT + 4 * j) < 0x1400 else 0


def assess(m, i):
    """0x3fdc0."""
    j, before_, alone = m.b(TARGET + i), m.b(NERVE + i), False
    if not gone(m, j):
        s = situation(m, i, j)
    elif missile_after(m, i):
        s = 6
    elif m.b(BUSY + i) > 0:
        s = 7
    else:
        s, alone = -1, True
    mood(m, i, s)
    if s != -1:
        decide(m, i, s)
    elif alone:
        if any_foe(m, i, 16000):
            new_target(m, i)
        else:
            mode(m, i, -1)
    if i == m.w(WINGMAN) and m.w(TYPE) == 12 and B(m, 0x6E96, i) == -1:
        wing_says(m, i, before_)
    m.sw(SITUATION + 2 * i, s)


def wing_says(m, i, was):
    if was < 15 <= m.b(NERVE + i) and m.random(3) == 0:
        radio(m, i, 4)
        return
    h = health(m, 0)
    if out_of(m, 1000) >= 4 or h >= 35:
        return
    radio(m, i, 10 if health(m, i) > h else 4)


def execute(m, i):
    """0x42c9a : one step of its manoeuvre."""
    k, j = 2 * i, m.b(TARGET + i)
    if m.w(SITUATION + k) == 6:                         # a decoy
        n = has(m, i, 20)
        if n != -1:
            fire(m, n, i)
    m.sw(0x7C68, 1)
    now = m.w(MANOEUVRE + k)
    m.sb(STAY, B(m, 0x8E80, now))
    m.sw(MARGIN, m.w(RADIUS + k) * (4 if m.w(SEEN_FROM) < 0 else 6) + W(m, RADIUS, j))
    if gone(m, j):
        {2: tail, 25: swing, 42: ram}.get(now, lambda m, i, j: done(m, i))(m, i, j)
    elif 0 <= now < 50:
        MANOEUVRES[now](m, i, j)
    else:
        done(m, i)
    if m.w(MANOEUVRE + k) == now and m.random(100) < m.b(STAY):
        done(m, i)


# --- the manoeuvres -----------------------------------------------------------------------------------
def approach(m, i, d):
    """0x41a93 : to the distance d of its target, then its speed."""
    n = m.w(RANGE)
    if n > d:
        full(m, i)
        if m16(2 * d) < n:
            burn(m, i, 2)
    elif n < d:
        stop(m, i)
    else:
        speed_of(m, i, m.b(TARGET + i))


def chase(m, i, j):
    """0x4248b : on the target, shooting."""
    if ready(m, i):
        turn_at(m, i, j)
    approach(m, i, m16(m.w(RADIUS + 2 * i) * 6 + W(m, RADIUS, j)))
    shoot(m, j, i)


def attack(m, i, j):
    """0x424d5 : behind the target (over it when they are face to face), then the chase."""
    if gone(m, j):
        done(m, i)
        return
    if m.w(RANGE) < m.w(RADIUS + 2 * j) + 2000 and m.w(SEEN_FROM) < -50:        # (0x40f06)
        chase(m, i, j)
        return
    full(m, i)
    if m.w(RANGE) > 3000 and m.w(AHEAD) > 75:
        burn(m, i, 3)
    if ready(m, i):
        if m.w(SEEN_FROM) > 80:
            above(m, i, j)
        else:
            behind(m, i, j)


def double_loop(m, i, j):
    """0x41c7a : half a loop, twice."""
    cruise(m, i)
    s = m.b(STAGE + i)
    if s in (0, 2):
        m.sw(AIM_PITCH + 2 * i, 180)
        stage(m, i)
    elif s == 1:
        if turned(m, i):
            stage(m, i)
        cruise(m, i)
    elif s != 3 or turned(m, i):
        done(m, i)


def skid(m, i, n=10):
    """0x2f9bf : stops dead, 10 steps."""
    m.sw(TIMER + 2 * i, n)
    set_state(m, i, 3)


def drift(m, i, j):
    """0x41cf9."""
    s, on = m.b(STAGE + i), True
    if s == 0:
        set_state(m, i, 5)
    elif s == 2:
        skid(m, i)
    elif s in (1, 3):
        on = count(m, i) > 3
        if on and s == 1:
            m.sw(COUNT + 2 * i, 0)
        elif on:
            done(m, i)
    if on:
        stage(m, i)


def shadow(m, i, j):
    """0x41d92 : ahead of the target at its speed, a drift turned towards it, shooting."""
    s, on = m.b(STAGE + i), 1
    if s == 0:
        if count(m, i) < 4:
            speed_of(m, i, j)
            turn_to(m, i, add(m.vec(POS + 12 * j), times(m.vec(FRONT + 12 * j), m16(2 * m.w(RANGE)))))
            on = 0
        else:
            m.sw(COUNT + 2 * i, 0)
    elif s == 1:
        steady(m, i)
    elif s == 3:
        if abs(s32(m.l(SETPOINT + 4 * i) - m.l(SETPOINT + 4 * j))) < 0x200:
            speed_of(m, i, j)
            on = 0
    elif s == 4:
        set_state(m, i, 5)
    elif s == 5:
        steady(m, i)
        turn_at(m, i, j)
    elif s in (6, 9):
        on = turned(m, i)
    elif s == 7:
        if m.w(AHEAD) > 85:
            shoot(m, j, i)
        on = count(m, i) > 5
    elif s == 8:
        some_turn(m, i, 35)
    elif s == 10:
        set_state(m, i, -1)
        manoeuvre(m, i, 14)
    if on:
        stage(m, i)


def turn_drift(m, i, j):
    """0x41f30."""
    s, on = m.b(STAGE + i), True
    if s == 0:
        some_turn(m, i, 90)
    elif s == 1:
        on = count(m, i) > 2
    elif s == 2:
        on = m.w(SEEN_FROM) <= 80
        if on:
            set_state(m, i, 5)
            turn_at(m, i, j)
        else:
            done(m, i)
    elif s == 3 and turned(m, i):
        done(m, i)
    if on:
        stage(m, i)


def one_way(m, n):
    """One way or the other (three draws : -n, n, 3 n)."""
    return m16((m.random(2) * 2 - 1) * n)


def break_turn(m, i, j):
    """0x41fd0."""
    s = m.b(STAGE + i)
    if s == 0:
        burn(m, i, 10)
        stage(m, i)
    elif s == 1:
        m.sw(AIM_YAW + 2 * i, one_way(m, 90))
        stage(m, i)
    elif turned(m, i):
        done(m, i)


def dash(m, i, j):
    """0x4202c."""
    if m.b(STAGE + i) == 0:
        burn(m, i, 10)
        stage(m, i)
    elif m.w(STATE + 2 * i) == -1:
        done(m, i)


def shake_missile(m, i, j):
    """0x42062 : across the way of the missile, then flat out."""
    s = m.b(STAGE + i)
    if s == 0:
        k = next((k for k in range(10) if m.w(TYPE + 2 * k) == 11 and m.b(TARGET + k) == i), -1)
        if k != -1:
            beside(m, i, m.vec(POS + 12 * k))
        else:
            some_turn(m, i, 90)
        stage(m, i)
    elif s == 1:
        if turned(m, i):
            burn(m, i, 10)
            stage(m, i)
        else:
            full(m, i)
    elif s == 2 and m.w(STATE + 2 * i) == -1:
        done(m, i)


def zigzag(m, i, j):
    """0x41b6b : flat out, turns at random."""
    if count(m, i) > 20:
        done(m, i)
        return
    burn(m, i, 20)
    if not ready(m, i):
        return
    k = m.random(2)
    m.sw((AIM_YAW, AIM_PITCH, AIM_ROLL)[k] + 2 * i, random_sign(m, 6 if k < 2 else 10) * 5)


def roll(m, i, j):
    """0x42106."""
    if m.b(STAGE + i) == 0:
        stage(m, i)
        m.sw(AIM_ROLL + 2 * i, one_way(m, 180))
    elif m.w(AIM_ROLL + 2 * i) == 0:
        done(m, i)
    else:
        full(m, i)


def about(m, i, j):
    """0x42153 : about turn."""
    full(m, i)
    if m.b(STAGE + i) == 0:
        m.sw(AIM_YAW + 2 * i, one_way(m, 180))
        stage(m, i)
    elif turned(m, i):
        done(m, i)


def hook(m, i, j):
    """0x421a3 : turns flat out, stops dead, turns again, goes."""
    s, on = m.b(STAGE + i), 1
    if s == 0:
        m.sw(AIM_YAW + 2 * i, one_way(m, 120))
        burn(m, i, 5)
    elif s == 1:
        on = turned(m, i)
        full(m, i)
    elif s == 2:
        skid(m, i)
        m.sw(AIM_YAW + 2 * i, one_way(m, 45))
    elif s == 3:
        on = speed(m, i) <= field(m, i, 0x2C)
    elif s == 4:
        on = turned(m, i)
    elif s == 5:
        burn(m, i, 10)
    elif may_burn(m, i):
        done(m, i)
    if on:
        stage(m, i)


def flank(m, i, j):
    """0x42284 : from far : flat out towards a point on the left of the target."""
    if not gone(m, j):
        turn_to(m, i, shift(m, m.vec(POS + 12 * j), m.vec(RIGHT + 12 * j), -(m.w(RADIUS + 2 * j) + 1000)))
        burn(m, i, 10)
        if m.w(STATE + 2 * i) != -1 and m.w(RANGE) >= 8000:
            return
    done(m, i)


def side_turn(m, i, n):
    full(m, i)
    s = m.b(STAGE + i)
    if s == 0:
        m.sw(AIM_YAW + 2 * i, n)
        stage(m, i)
        return
    if s == 1:
        burn(m, i, 10)
        stage(m, i)
    if turned(m, i) and m.w(STATE + 2 * i) == -1:
        done(m, i)


def left(m, i, j):                  # 0x4231a
    side_turn(m, i, 90)


def right(m, i, j):                 # 0x4237a
    side_turn(m, i, -90)


def swing(m, i, j):
    """0x423da : drifts, nose up and down."""
    s = m.b(STAGE + i)
    if s == 0:
        set_state(m, i, 5)
        stage(m, i)
        return
    m.sw(AIM_PITCH + 2 * i, 15 if s == 1 else -30)
    if out_of(m, 100) >= 50:
        return
    if s == 1:
        stage(m, i)
    elif count(m, i) >= 10:
        done(m, i)
    else:
        m.sb(STAGE + i, 1)


def vanish(m, i, j):
    """0x42563 : cloaks, then attacks."""
    if m.w(CLOAK_WAIT + 2 * i) == 0 and m.w(CLOAK + 2 * i) == 0:
        done(m, i)
        cloak(m, i)
    else:
        attack(m, i, j)


def cloak(m, i):                    # 0x41a24
    if m.w(CLOAK + 2 * i) == 1:
        return
    m.sw(CLOAK + 2 * i, 1)
    w.speed_limit(m, i)
    m.sw(0x70D0 + 2 * i, 0)
    if m.w(SCREEN_X + 2 * i) != m16(HIDDEN):
        sound(m, 0x2C, i, 9)


def uncloak(m, i):                  # 0x41a75
    m.sw(CLOAK + 2 * i, 0)
    m.sw(CLOAK_WAIT + 2 * i, 40)


def panic(m, i, j):
    """0x425b2 : roll and turn, flat out."""
    if m.b(STAGE + i) == 0:
        m.sw(AIM_ROLL + 2 * i, one_way(m, 180))
        m.sw(AIM_YAW + 2 * i, one_way(m, 60))
        full(m, i)
        burn(m, i, 10)
        stage(m, i)
        return
    full(m, i)
    if turned(m, i):
        m.sw(AFRAID + 2 * i, 0)
        done(m, i)


def missile_run(m, i, j):
    """0x42635."""
    full(m, i)
    if ready(m, i):
        turn_at(m, i, j)
    if m.w(AHEAD) > 75 and m.w(RANGE) < 6000:
        w.fire_missile(m, i)
        done(m, i)


def jink(m, i, j):
    """0x4267b."""
    s = m.b(STAGE + i)
    if s == 0:
        some_turn(m, i, 10)
        stage(m, i)
    elif s == 1:
        if ready(m, i):
            burn(m, i, 10)
            stage(m, i)
        else:
            full(m, i)
    elif m.w(STATE + 2 * i) == -1:
        done(m, i)
    elif m.w(AHEAD) > 95:
        some_turn(m, i, 10)


def pass_shooting(m, i, j):
    """0x426f6 : straight at the target."""
    turn_at(m, i, j)
    if m.w(W641E + 2 * i) == 0x33 and (m.w(ORDER + 2 * i) == 2 or W(m, TYPE, j) >= 13):
        if m.w(RANGE) < 3000:
            stop(m, i)
        else:
            cruise(m, i)
    if m.w(RANGE) > 5000:
        burn(m, i, 10)
    shoot(m, j, i)
    done(m, i)


def face(m, i, j):
    """0x42766."""
    if m.w(SEEN_FROM) < 80:
        pass_shooting(m, i, j)
    else:
        attack(m, i, j)


def charge(m, i, j):
    """0x4278d."""
    s = m.b(STAGE + i)
    if s == 0:
        turn_at(m, i, j)
        stage(m, i)
    elif s == 1:
        if ready(m, i):
            burn(m, i, 10)
            stage(m, i)
    elif s == 2:
        pass_shooting(m, i, j)
        stage(m, i)
    elif s == 3 and turned(m, i) and m.w(STATE + 2 * i) != -1:
        done(m, i)


def wait_shooting(m, i, j):
    """0x42811."""
    if ready(m, i):
        turn_at(m, i, j)
    if m.w(RANGE) > 3000:
        cruise(m, i)
    else:
        stop(m, i)
    shoot(m, j, i)


def corkscrew(m, i, j):
    """0x42855 : rolls while its guns load."""
    if m.w(SPIN + 2 * i) > 0:
        m.sw(AIM_ROLL + 2 * i, 45)
    else:
        pass_shooting(m, i, j)


def missile_behind(m, i, j):
    """0x42881."""
    if not missile_after(m, i):
        done(m, i)
        return
    look(m, i, m.w(NEAREST))
    if m.w(AHEAD) < 0:
        manoeuvre(m, i, 16)
        hook(m, i, j)
    elif m.w(AHEAD) < 80:
        manoeuvre(m, i, 12)
        break_turn(m, i, j)
    else:
        turn_at(m, i, m.w(NEAREST))
        if m.w(RANGE) < 8000:
            shoot(m, m.b(TARGET + i), i)


def long_burn(m, i, j):
    """0x4290d."""
    turn_at(m, i, j)
    burn(m, i, 160)


def keep_off(m, i, j):
    """0x4292c."""
    if m.w(RANGE) > 2000:
        done(m, i)
        return
    if m.w(RANGE) < 700 and may_burn(m, i):
        burn(m, i, 10)
    else:
        full(m, i)
    if m.w(AHEAD) > 0 and ready(m, i):
        escape(m, i, j, min(20, m.w(AHEAD)))


def weave(m, i, n):
    """0x4299b."""
    s = m.b(STAGE + i)
    k, on = (s % 6 if s >= 0 else -1), 1
    if k in (0, 3):
        burn(m, i, 10)
        m.sw(AIM_YAW + 2 * i, 60 if k else -60)
        m.sw(AIM_PITCH + 2 * i, -n if k else n)
    elif k in (1, 4):
        on = turned(m, i)
        m.sw(COUNT + 2 * i, 0)
    elif k in (2, 5):
        on = count(m, i) >= 2
    if m.b(STAGE + i) >= 12 and m.w(STATE + 2 * i) == -1 and turned(m, i):
        done(m, i)
    if on:
        stage(m, i)


def weave_flat(m, i, j):            # 0x42a6f
    weave(m, i, 0)


def weave_high(m, i, j):            # 0x42a83
    weave(m, i, 35)


def snake(m, i, j):
    """0x42a97."""
    full(m, i)
    if turned(m, i) and count(m, i, -1) <= 0:
        k = m.b(STAGE + i) % 4 if m.b(STAGE + i) >= 0 else -1
        if k in (0, 2):
            m.sw(AIM_YAW + 2 * i, 20 if k else -20)
        elif k != -1:
            m.sw(AIM_ROLL + 2 * i, 20)
        m.sw(COUNT + 2 * i, 4)
        stage(m, i)
    if m.b(STAGE + i) > 8:
        done(m, i)


def tail(m, i, j):
    """0x42b21 : away from the target."""
    if m.b(STAGE + i) == 0:
        escape(m, i, j, 40 if m.w(AHEAD) > 80 else 10)
        stage(m, i)
        return
    if m16(W(m, RADIUS, j) * 3) < m.w(RANGE):
        some_turn(m, i, 8)
        done(m, i)
        return
    if turned(m, i):
        if m.w(AHEAD) > 80:
            escape(m, i, j, 40)
        elif m.w(AHEAD) < -65 or m.random(100) < 4:
            some_turn(m, i, 16)
    if (m.w(RANGE) <= m.w(MARGIN) or m.random(100) < 10) and may_burn(m, i):
        burn(m, i, 10)
    else:
        full(m, i)


def ram(m, i, j):
    """0x41b17 : rolls towards the place of the target."""
    if ready(m, i):
        turn_to(m, i, V(m, POS, j))
        m.sw(AIM_ROLL + 2 * i, 360)


def brave(m, i, j):
    """0x42bf5."""
    m.sb(NERVE + i, 0)
    done(m, i)


def flee(m, i, j):
    """0x40900 : near a big ship of its side : it stays (False) ; else the order of flight (True)."""
    if any_foe(m, i, 10000) and any(m.w(TYPE + 2 * k) >= 13 and m.w(STATE + 2 * k) != 9 and m.w(SIDE + 2 * k) == m.w(SIDE + 2 * i)
                                    for k in range(10)):
        m.sb(NERVE + i, 0)
        done(m, i)
        return False
    order(m, i, 5)
    if i == m.w(WINGMAN):
        m.sb(0xCC89, m.b(0xCC89) | 4)
        radio(m, i, 11)
    return True


def close_in(m, i, j):
    """0x42c42."""
    if gone(m, j):
        done(m, i)
        return
    full(m, i)
    turn_at(m, i, j)
    if m.w(AHEAD) > 80:
        burn(m, i, 10)


def nothing(m, i, j):               # 0x42c87
    pass


def finished(m, i, j):              # 0x42c8c
    done(m, i)


MANOEUVRES = [nothing, nothing, tail, attack, attack, attack, missile_run, shake_missile, double_loop, drift,               # 0
              shadow, turn_drift, break_turn, zigzag, roll, about, hook, left, wait_shooting, dash,                         # 10
              shake_missile, flee, attack, right, weave_flat, swing, chase, attack, attack, pass_shooting,                  # 20
              face, corkscrew, missile_behind, long_burn, weave_high, attack, charge, keep_off, snake, flank,               # 30
              attack, jink, ram, attack, brave, close_in, panic, vanish, face, finished]                                    # 40


# --- shooting of the fighters -------------------------------------------------------------------------
def shoot(m, j, i):
    """0x2e854 : i shoots at j if it faces it : guns by kind, a missile now and then."""
    k = 2 * i
    loaded, d = m.w(SPIN + k) <= 0, m.w(RANGE)
    if m.w(NO_FIRE + k) > 0:
        return
    if sum(m.w(TYPE + 2 * s) == 8 and m.b(OWNER + s) == i for s in range(70)) > m.w(NERVES):     # (0x2ba20)
        return
    missile = m.random(19) == 0 and m.random(7000) > d
    if missile and W(m, TYPE, j) >= 13 and i == m.w(WINGMAN) and random3(m, 0, 100) > 10:
        missile = False
    if missile and any(m.b(OWNER + s) == i and m.w(TYPE + 2 * s) == 11 and (j == -1 or m.b(TARGET + s) == j) for s in range(10)):
        missile = False                                 # (0x2e793 : one is already on its way)
    if m.w(0x7C68) == 0:
        missile = False
    n = 0
    a = SLOTS + SLOT * i
    while n < m.b(a):
        p = a + 10 * n
        kind, r = m.w(p + S_KIND), rec(m.b(p + S_CLASS))
        reach = d < m16(m.w(r + 0x2A) * m.l(r + 0x22))
        t = m.w(r + 0x14)
        if t == 8:
            at = {7: 70, 8: 80, 9: 85, 10: 80, 12: 10, 13: 55}.get(kind)
            go = passes(m, j, i) and loaded and reach and at is not None and m.w(AHEAD) > at
            m.sb(p + S_OFF, 0 if go else 1)
            if go:
                s = fire(m, n, i)
                if m.w(CLOAK + k) == 1:
                    uncloak(m, i)
                if kind == 12:                          # a turret : its shot goes to the target (0x2e7db) ; no shot : the
                                                        # original writes the speed of the object -1 (place of the 69)
                    v = normalise(m.t, sub(V(m, POS, j), m.vec(POS + 12 * s)))
                    n_ = speed(m, s)
                    m.svec(SPEED + 12 * s, add(times(v, m16(n_) << 8), component(m, m.vec(SPEED + 12 * i), v)))
        elif t == 11:
            if missile and reach and worth(m, i, j, kind):
                if m.w(CLOAK + k) == 1:
                    uncloak(m, i)
                fire(m, n, i)
                missile = False
        n += 1


def worth(m, i, j, kind):
    """Second part of 0x2e854 : may this missile go ?"""
    if kind == 15:
        if not (m.w(AHEAD) > 97 and passes(m, j, i)):
            return False
        go = True
        if m.w(SIDE + 2 * i) == 1:                      # no friend in the way
            d = m.w(RANGE)
            for s in range(1, 10):
                if m.w(TYPE + 2 * s) == 12 and m.w(SIDE + 2 * s) == 1:
                    look(m, i, s)
                    if m.w(AHEAD) > 95 and m.w(RANGE) < d:
                        go = False
                        break
            look(m, i, j)
        return go
    if kind == 16:
        return m.w(AHEAD) > 40 and m.w(SEEN_FROM) < -60 and passes(m, j, i)
    if kind == 17:
        return passes(m, j, i)
    if kind == 18:
        return m.w(AHEAD) > 40 and passes(m, j, i)
    return kind == 19 and W(m, TYPE, j) >= 13 and m.w(AHEAD) > 80


# --- turrets of the big ships -------------------------------------------------------------------------
def seen_angle(m, u, v):
    """0xe053 : cosine x 100 of the angle of two vectors."""
    return div16(m16(m16(dot(normalise(m.t, v), normalise(m.t, u))) * 100), 256)


def off_target(m, lead, spread):
    """0x2ed2f."""
    n = min(1000, m16(m.random(spread & 0xFFFF) + lead))
    return (n if m.random(1) else -n) << 8


def shot_to(m, s, p, v):
    """0x2e719 : object s leaves for the point p at the speed v."""
    m.svec(SPEED + 12 * s, times(normalise(m.t, sub(p, m.vec(POS + 12 * s))), s32(v << 8)))


def flak(m, sure, at, d, i):
    """0x2ed61 : shell of i, from the point at, to its target ; sure : against a torpedo. Else it may burst near the target
    at once."""
    j = m.b(TARGET + i)
    s = shot_slot(m, i, 0x24)
    if s == -1:
        return
    v = [0, 0, 0]
    if not sure:
        spread = max(400, d >> 3)
        lead = m16(W_speed(m, j) * 8)
        v = [off_target(m, lead, spread) for _ in range(3)]
    p = add(v, m.vec(POS + 12 * j))
    luck = m.random(100)
    loading = m.w(SPIN + 2 * i) > 0
    if sure:
        if loading:
            return
        p = add(p, times(m.vec(SPEED + 12 * j), max(0, min(20, div16(d, 70))) << 8))
    if sure or luck < (8 if loading else 40):
        m.svec(POS + 12 * s, at)
        shell(m, sure, p, d, s, i)
        m.sw(SPIN + 2 * i, out_of(m, 10) + 7)
    elif W(m, W641E, j) != 0x13:
        m.svec(POS + 12 * s, p)
        w.blast(m, m.w(0x2048), s)


def W_speed(m, j):
    return whole(length(m, V(m, SPEED, j)))


def shell(m, sure, p, d, s, i):
    """0x2ec90."""
    v = m.w(0x204A)
    w.create(m, s, 12, i)
    if sure:
        v = 220
        life = div16(d, v)
    else:
        life = min(55, max(5, m16(div16(d, v) - 5 - m.random(8))))
    m.sw(SPIN + 2 * s, life)
    shot_to(m, s, p, v)


def turrets(m, i):
    """0x2efb5 : flak and turrets of a big ship, against the torpedoes first."""
    near_ = targets(m, i, 5000 if m.w(SIDE + 2 * i) == 0 else 10000)
    a = SLOTS + SLOT * i
    guns = sum(m.w(a + 10 * j + S_KIND) == 12 for j in range(m.b(a)))
    n = -1
    while (n := n + 1) < m.b(a):
        kind = m.w(a + 10 * n + S_KIND)
        if kind in (13, 14):
            continue
        if m.w(SIDE + 2 * i) == 1:
            r = random3(m, 0, 200)
            if not r & 0xFFFF < difficulty(m):
                continue
        elif m.w(SIDE + 2 * i) != 0 or m.random(2):
            continue
        at = mount(m, i, n)
        if kind == 12:
            for j in range(1, 10):
                if m.w(TYPE + 2 * j) == 0 or m.w(W641E + 2 * j) != 0x13 or m.b(TARGET + j) != i or m.w(0xC518 + 2 * j) == 0:
                    continue
                if m.random((guns * 4 - 1) & 0xFFFF) == 0:
                    m.sb(TARGET + i, j)
                    m.sw(SPIN + 2 * i, 0)
                    flak(m, 1, at, gap(m, i, j), i)
        if near_:
            turret(m, i, n, kind, at, near_)


def turret(m, i, n, kind, at, near_):
    k = first = m.random(near_ - 1)
    here = m.vec(POS + 12 * i)
    while True:
        j = m.b(GROUP + k)
        c = seen_angle(m, sub(here, at), sub(here, m.vec(POS + 12 * j)))
        if kind != 12 and m.w(TYPE + 2 * j) >= 12:
            if (c > 60 and m.random((200 - difficulty(m)) & 0xFFFF) == 0
                    and not any(m.w(TYPE + 2 * s) == 11 and m.b(OWNER + s) == i for s in range(10))          # (0x2ef84)
                    and (kind != 19 or m.w(TYPE + 2 * j) >= 13)):
                m.sb(TARGET + i, j)
                fire(m, n, i)
            return
        if m.random(2) == 0:
            m.sb(TARGET + i, j)
            flak(m, 0, at, m.w(GROUP_D + 2 * k), i)
            return
        k = k + 1 if k + 1 <= near_ - 1 else 0
        if k == first:
            return


def targets(m, i, d):
    """0x411f5 : enemy fighters, torpedoes that aim at i, nearer than d : 718C, 719C."""
    n = 0
    for j in range(10):
        if not (foe(m, i, j) and m.w(TYPE + 2 * j) == 12):
            if m.w(TYPE + 2 * j) != 11 or m.w(W641E + 2 * j) != 0x13 or m.b(TARGET + j) != i:
                continue
        g = gap(m, i, j)
        if g < d:
            m.sb(GROUP + n, j)
            m.sw(GROUP_D + 2 * n, g)
            n += 1
    m.sb(GROUP + n, -1)
    return n


def tail_turret(m, i, di=0):
    """0x44bc3 : turrets of a fighter (kind 11) : rear, sides : two shots at an enemy fighter in their line. di : the original
    looks at the side of a ship whose number it never wrote (what the register held)."""
    n = sum(m.w(SLOTS + SLOT * i + 10 * j + S_KIND) == 11 for j in range(m.b(SLOTS + SLOT * i)))
    foe_ = -1
    for k in range(n):
        wait_ = 0xCD6C + 6 * i + 2 * k
        if i == 0 and m.w(VIEW) == 4 and m.w(0xCD6A) == k:
            continue
        if W(m, SIDE, di) == 0 and random3(m, 0, 10) & 0xFFFF < 8:
            continue
        if W(m, SIDE, di) == 1 and random3(m, 0, 10) & 0xFFFF < 5:
            continue
        if m.w(wait_) > 0:
            continue
        r, t, e = (m.vec(a + 12 * i) for a in (RIGHT, TOP, FRONT))
        r, e = (neg(r) if k in (0, 2) else r), (neg(e) if k in (0, 1) else e)
        side = 0 if k == 0 else 1
        r, t, e = (normalise(m.t, v) for v in (r, t, e))
        for j in range(10):
            if m.w(TYPE + 2 * j) != 12 or m.w(SIDE + 2 * j) == m.w(SIDE + 2 * i) or m.w(CLOAK + 2 * j) == 1:
                continue
            m.sw(RANGE, way_to(m, i, m.vec(POS + 12 * j)) - m.w(RADIUS + 2 * i))
            v = normalise(m.t, m.vec(TO))
            m.svec(TO_N, v)
            axis = m.vec(RIGHT + 12 * i) if k == 2 else neg(m.vec(RIGHT + 12 * i)) if k == 1 else e
            m.sw(AHEAD, m16(m16(dot(v, axis)) * 100) >> 8)
            if m.w(AHEAD) > 85 and m.w(RANGE) < 4000:
                foe_ = j
        if foe_ == -1:
            continue
        at = m.vec(POS + 12 * i)
        for q, a in enumerate((RIGHT, TOP, FRONT)):
            z = m.w(0x90F7 + 6 * k + 2 * q)
            at = [s32(x + z * c) for x, c in zip(at, m.vec(a + 12 * i))]
        miss = [s32(((random3(m, 0, 500) & 0xFFFF) - 250) << 8) for _ in range(3)]
        g = rec(8)
        for b in range(2):
            s = di = shot_slot(m, i, 8)
            if s == -1:
                continue
            for a, v in ((RIGHT, r), (TOP, t), (FRONT, e)):
                m.svec(a + 12 * s, v)
            m.sw(HULL + 2 * s, m.w(g + 0x26))
            p = at
            for q, a in enumerate((r, t, e)):
                z = m.w(0x9109 + 12 * side + 6 * b + 2 * q)
                p = [s32(x + z * c) for x, c in zip(p, a)]
            m.svec(POS + 12 * s, p)
            m.sw(SPIN + 2 * s, m.w(g + 0x22))
            look_at(m, s, add(miss, m.vec(POS + 12 * foe_)))
            m.svec(SPEED + 12 * s, times(m.vec(FRONT + 12 * s), m.w(record(m, s) + 0x2A) << 8))
            sound(m, 8, s, 9)
            m.sw(wait_, 12 if i == 0 or m.w(SIDE + 2 * i) else 18)
        if i:
            return


# --- steps of the orders ------------------------------------------------------------------------------
def unknown(m, i):
    """0x3c779."""
    mode(m, i, -1)


def travel(m, i):
    """0x3c610 : along its flight plan, flat out (a friend that leaves the player behind goes away)."""
    if strays(m, i) or m.b(TURNS + i) & 7 != 5:
        return
    k, goal = 2 * i, GOAL + 12 * i
    if m.w(TYPE + k) == 12 and m.w(SIDE + k) == m.w(SIDE) and gap(m, i, 0) > 16000:
        remove(m, i)
        return
    if m.w(TYPE + k) == 13 or m.w(W641E + k) == 0x33:
        cruise(m, i)
    elif may_burn(m, i):
        burn(m, i, 10)
    if ready(m, i):
        turn_to(m, i, m.vec(goal))
    d = way_to(m, i, m.vec(goal))
    if m.vec(goal) == m.vec(DEST + 12 * i):
        if d < 5000:
            step(m, i, 8)
            set_state(m, i, 5)
            m.svec(SPEED + 12 * i, [0, 0, 0])
    elif d < 1500:
        n = B(m, NAV_LIST, m.b(NAVPOINT + i))
        if m.w(NAVS + 26 * n) != 1:
            mark(m, n)
        next_place(m, i, goal)


def home(m, i):
    """0x3c78b (order 9) : back to its base, where it disappears."""
    k, h = 2 * i, m.w(HELD + 2 * i)
    if h == 0:
        travel(m, i)
    elif h == 8:
        j = ship_of(m, m.w(0xC1B2))
        d, r = gap(m, i, j), m16(m.w(RADIUS + k) + 800)
        if r >= d:
            speed_of(m, i, j)
        else:
            cruise(m, i)
        behind(m, i, j)
        if m.w(TYPE + k) == 12 and r > d:
            remove(m, i)
    elif h == -1:
        step(m, i, 0)
        if m.w(SIDE + k) == 0 and m.w(ORDER + k) == 5:
            n = next((n for n in range(m.b(NAV_N)) if m.w(NAVS + 26 * n) == 1), -1)         # (0x30440)
            m.svec(GOAL + 12 * i, m.vec(NAVS + 9 + 26 * n))
        else:
            first_place(m, i, GOAL + 12 * i)
    else:
        unknown(m, i)


def flight(m, i):
    """0x3c895 (order 5)."""
    j = m.w(LEADER + 2 * i)
    if not gone(m, j) and W(m, ORDER, j) == 5:
        formation(m, i)
    elif m.w(SIDE + 2 * i) == 0:
        home(m, i)
    else:
        aim(m, i, [0, -256 if i & 1 else 256, 0])
        if may_burn(m, i) and (out_of(m, 100) < 50 or any_foe(m, i, 16000)):
            burn(m, i, 40)
        else:
            full(m, i)
        if gap(m, i, 0) > 16000:
            remove(m, i)


def away(m, i):
    """0x3cb02 (mode 11) : from the centre of its group, 10 steps, then the attack."""
    full(m, i)
    if ready(m, i):
        aim(m, i, m.vec(GOAL + 12 * i))
    if count(m, i) > 9:
        attack_mode(m, i, m.b(TARGET + i), 4 if m.w(ORDER + 2 * i) == 2 else 8)


def patience(m, i):
    """0x3cb83 : the wingman asks to attack, or goes."""
    if i != m.w(WINGMAN) or m.w(DISCIPLINE) == 1 or (m.w(DISCIPLINE) == 2 and m.random(100) < 50):
        m.sw(CALM, 1)                                   # (0x3cb72)
        m.sw(SINCE, -1)
    else:
        m.sw(SINCE, -40)


def follow(m, i):
    """0x3cbc5 (mode 10) : a friend in formation."""
    k, wing = 2 * i, i == m.w(WINGMAN)
    j = m.w(LEADER + k)
    j = i if j == -1 else j
    formation(m, i)
    if attacker(m, j, 12000):
        if wing or m.w(WINGMAN) == -1:
            n = m.w(SINCE)
            if n < -1:
                m.sw(SINCE, n + 1)
            elif f.CAMPAIGN >= 1 and not wing:          # (SO1, SO2 : no wingman, the others at once)
                patience(m, i)
            elif n > -1:
                m.sw(SINCE, n - 1)
                if n == 1:
                    patience(m, i)
        if m.w(CALM):
            attack_mode(m, i, m.w(NEAREST), 8)
        elif wing and m.w(SINCE) == -1:
            radio(m, i, 3)
            m.sw(SINCE, 40)
    elif wing and m.w(0x8E12) != m.w(ENEMIES) and any_foe(m, i, 16000) and m.w(0xB17A) == 0 and m.w(VIEW) == 0:
        radio(m, i, 2)
        m.sw(0x8E12, m.w(ENEMIES))
    if m.w(STATE + k) != -1 or gap(m, i, j) <= 9000:
        return
    v = normalise(m.t, sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i)))      # (0xeb0c)
    c = m16(m16(dot(v, m.vec(FRONT + 12 * i))) * 100) >> 8
    m.sw(AHEAD, c)
    if c > 85 and speed(m, i) < 110:
        burn(m, i, 10)
    else:
        turn_at(m, i, j)
        speed_of(m, i, j)


def peel(m, i):
    """0x3ccfa : leaves the formation, then attacks."""
    s = m.b(STAGE + i)
    if s == 0:
        steady(m, i)
        for a, n in ((AIM_YAW, -30), (AIM_ROLL, -45), (AIM_PITCH, -20)):
            m.sw(a + 2 * i, n)
        m.sb(STAGE + i, 1)
    elif s == 1:
        if ready(m, i):
            attack_mode(m, i, m.b(TARGET + i), 8)
    else:
        m.sb(STAGE + i, 0)


def wingman(m, i):
    """0x3cd68 (order 4, side 0)."""
    n = m.w(MODE + 2 * i)
    if n == 10:
        follow(m, i)
    elif n == 11:
        peel(m, i)
    elif n == 8:
        combat(m, i, choose(m, i))
    elif n == 4:
        combat(m, i, choose_ordered(m, i))
    elif n == -1:
        mode(m, i, 10)
    else:
        unknown(m, i)


def member(m, i):
    """0x3cde7 (order 4, other sides) : follows its leader, attacks with it."""
    k = 2 * i
    j = m.w(LEADER + k)
    if j == -1:
        order_later(m, i, 0)
        return
    if gone(m, j):
        succeed(m, i)
        return
    if m.w(MODE + 2 * j) in (4, 8) and m.w(MODE + k) != m.w(MODE + 2 * j):
        attack_mode(m, i, m.b(TARGET + i), m.w(MODE + 2 * j))
    n = m.w(MODE + k)
    if n == 10:
        formation(m, i)
    elif n == 11:
        away(m, i)
    elif n in (4, 8):
        combat(m, i, choose(m, i))
    elif n == -1:
        mode(m, i, 10)
    else:
        unknown(m, i)


def found(m, i, n):
    """0x3cf07 : an enemy nearer than 14000 : step n."""
    j = nearest(m, i, 14000)
    m.sb(TARGET + i, j)
    if j != -1:
        m.sw(HELD + 2 * i, n)
    return j != -1


def guard(m, i):
    """0x3cf41 : around a place, towards the enemies."""
    j, h, p = m.b(TARGET + i), m.w(HELD + 2 * i), DEST + 12 * i
    if h == 10:
        cruise(m, i)
        if not found(m, i, 11) and way_to(m, i, m.vec(p)) > 8000:
            step(m, i, 8)
    elif h == 8:
        cruise(m, i)
        if found(m, i, 11):
            return
        ahead(m, i, m.vec(p))
        if m.w(RANGE) < 3000:
            step(m, i, 10)
        else:
            turn_to(m, i, m.vec(p))
            limit(m, i, 7)
    elif h == 11:
        full(m, i)
        if gone(m, j):
            if not found(m, i, 11):
                step_keep(m, i, 10)
            return
        look(m, i, j)
        if m.w(RANGE) < 10000:
            scatter(m, i)
        elif ready(m, i):
            turn_at(m, i, j)
    elif h == -1:
        step(m, i, 11)
    else:
        unknown(m, i)


def lone(m, i):
    """0x3d095 (order 0) : a fighter on its own."""
    n = m.w(MODE + 2 * i)
    if n == 11:
        away(m, i)
    elif n in (7, 10):
        guard(m, i)
    elif n == 8:
        combat(m, i, choose(m, i))
    elif n == -1:
        m.sw(MODE + 2 * i, 7)
        m.sw(HELD + 2 * i, 11)
    else:
        unknown(m, i)


def voyage(m, i):
    """0x3d10b : along the flight plan, its turrets at work."""
    if strays(m, i):
        return
    k, goal, dest = 2 * i, GOAL + 12 * i, DEST + 12 * i
    if m.b(TURNS + i) & 7 == 6:
        m.sb(TARGET + i, nearest(m, i, 15000))
    if m.b(TARGET + i) == -1:
        cruise(m, i)
    else:
        turrets(m, i)
        look(m, i, m.b(TARGET + i))
        if m.w(AHEAD) > 65:
            half_speed(m, i)
        else:
            full(m, i)
    if m.b(TURNS + i) & 7 != 2:
        return
    if m.w(WHO + k) == m.w(SECTOR):
        m.sb(0x655E + i, m.b(SECTOR))
        m.svec(goal, m.vec(dest))
    if ready(m, i):
        turn_to(m, i, m.vec(goal))
    if way_to(m, i, m.vec(goal)) >= 1500:
        return
    if m.w(SIDE + k) == 0:
        asked.append(("navigation", B(m, NAV_LIST, m.b(NAVPOINT + i))))     # (0xa715)
    if m.vec(goal) == m.vec(dest):
        step(m, i, 1)
        set_state(m, i, 5)
    else:
        next_place(m, i, goal)


def arrived(m, i):
    """0x3d271 : waits, then gets ready to jump."""
    k = 2 * i
    if m.l(SETPOINT + 4 * i):
        set_state(m, i, 6)
        return
    n, most = count(m, i), 250 if m.w(SIDE + k) == 1 else 25
    if n <= most:
        return
    look(m, i, 0)
    if m.w(AHEAD) > 90 and ready(m, i):
        m.sw(AIM_YAW + k, random_sign(m, 30))
        return
    if n <= most + 20 and (m.w(SEEN_FROM) <= 80 or m.w(RANGE) >= 6000):
        return
    step(m, i, 6)
    burn(m, i, 10)


def jump_out(m, i):
    """0x3d35d (order 6)."""
    h = m.w(HELD + 2 * i)
    if h == 0:
        voyage(m, i)
    elif h == 1:
        arrived(m, i)
    elif h == 6:                                        # (0x3d332)
        full(m, i)
        if count(m, i) == 5:                            # (count++ == 4)
            import jumps
            jumps.jump_out(m, i)                        # (0x30607)
    elif h == -1:
        step(m, i, 0)
        first_place(m, i, GOAL + 12 * i)
    else:
        unknown(m, i)


def landing(m, i):
    """0x3d3c9 (order 12) : follows the player without a leader in the sector of its order."""
    if m.w(WHO + 2 * i) == m.w(SECTOR):
        m.sw(LEADER + 2 * i, -1)
        m.sb(0x655E + i, m.b(SECTOR))
    m.sw(MODE + 2 * i, 10)
    wingman(m, i)


def jump_in(m, i):
    """0x3d403 (order 7)."""
    if m.w(HELD + 2 * i) == 7:
        import jumps
        jumps.jump_in(m, i)                             # (0x30489)
    else:
        step(m, i, 7)


def protect(m, i):
    """0x3d4ad (order 1) : beside the ship it protects."""
    k = 2 * i
    j = ship_of(m, m.w(WHO + k))
    if gone(m, j):
        order_later(m, i, 0)
        return
    if m.b(TURNS + i) & 3 == 0 and nearest_attacker(m, j) and m.w(RANGE) < 3000:
        attack_mode(m, i, m.w(NEAREST), 8)
    if m.w(MODE + k) != 1 and m.b(TURNS + i) & 7 == 4 and gap(m, i, j) > 5000:
        mode(m, i, 1)
    n = m.w(MODE + k)
    if n == 7:                                          # (0x3d47e)
        speed_of(m, i, j)
        if ready(m, i):
            along(m, i, j)
    elif n == 1:                                        # (0x3d42d)
        cruise(m, i)
        if ready(m, i):
            turn_at(m, i, j)
        if gap(m, i, j) < 1000:
            mode(m, i, 7)
            along(m, i, j)
    elif n == 8:
        combat(m, i, choose(m, i))
    elif n == -1:
        mode(m, i, 7)
    else:
        unknown(m, i)


def go_to(m, i, j, d):
    """0x3d5d4."""
    if ready(m, i):
        if out_of(m, 100) < 95:
            turn_at(m, i, j)
        else:
            some_turn(m, i, 20)
    burns = d > 2000 and may_burn(m, i)
    full(m, i)
    if burns:
        burn(m, i, 10)


def hunt(m, i, j):
    """0x3d652 : towards the ship it must destroy."""
    reach = 8000 if m.w(W641E + 2 * i) == 0x33 else 5000
    d = gap(m, i, j) & 0xFFFF
    if W(m, TYPE, j) == 1 or unwilling(m, i) or d <= reach:
        t = nearest(m, i, 10000)
        if t != -1 and (m16(m.w(RANGE) * 3) & 0xFFFF < d or W(m, TYPE, j) == 1):
            scatter(m, i)
            m.sb(TARGET + i, t)
            return
        if d < reach:
            attack_mode(m, i, j, 4)
            return
    go_to(m, i, j, m16(d))


def destroyer(m, i):
    """0x3d732 (order 2) : destroy the ship 6EDC."""
    k = 2 * i
    who = m.w(WHO + k)
    j = ship_of(m, who)
    if j == -1 or m.w(TYPE + 2 * j) == 1:
        if not (m.w(PILOT + k) == m.w(0xC1B4) or any(m.w(0xC1B6 + 2 * q) == m.w(PILOT + k) for q in range(8))):   # (0x3276c)
            order(m, i, 5 if lost(m, who) else 0)       # (0x3d5a8)
        elif m.b((PILOTS + 0x37 + 60 * who) & 0xFFFF) == 3:
            order_later(m, i, 9)                        # done : home
            m.sw(HELD + k, 0)
            if m.w(0x8E14) == 0:
                mark(m, m.b(0x4426))
                asked.append(("next navigation point",))         # (0xa60a)
                m.sw(0x8E14, m.w(0x8E14) + 1)
            where_is(m, m.w(0xC1B2), DEST + 12 * i)
            m.svec(GOAL + 12 * i, m.vec(DEST + 12 * i))
            return
        else:
            m.sw(0x8E14, 0)
            if m.w(HELD + k) == -1:
                step(m, i, 0)
                first_place(m, i, GOAL + 12 * i)
            elif m.w(HELD + k) == 0:
                voyage(m, i)
            return
    n = m.w(MODE + k)
    if n == 11:
        away(m, i)
    elif n in (1, 10):
        hunt(m, i, j)
    elif n in (4, 8):
        combat(m, i, choose_ordered(m, i))
    elif n == -1:
        mode(m, i, 1)
    else:
        unknown(m, i)


def patrol(m, i):
    """0x3d90c (order 3) : around a ship."""
    k = 2 * i
    j = ship_of(m, m.w(WHO + k))
    if j == -1:
        order_later(m, i, 0)
        return
    if m.b(TURNS + i) % 10 == 0 and nearest_attacker(m, j) and m.w(RANGE) < 6000 and m.w(MODE + k) != 8:
        attack_mode(m, i, m.w(NEAREST), 8)
    if m.w(MODE + k) != 1 and m.b(TURNS + i) & 7 == 4 and gap(m, i, j) > 10000:
        mode(m, i, 1)
    n = m.w(MODE + k)
    if n == 7:
        t = nearest(m, i, 7000)
        m.sb(TARGET + i, t)
        if t != -1:
            attack_mode(m, i, t, 8)
            return
        half_speed(m, i)
        if ready(m, i):
            beside(m, i, m.vec(POS + 12 * j))
    elif n == 1:                                        # (0x3d8c6)
        d = gap(m, i, j)
        go_to(m, i, j, d)
        if d < 5000:
            mode(m, i, 7)
            beside(m, i, m.vec(POS + 12 * j))
    elif n == 8:
        combat(m, i, choose(m, i))
    elif n == -1:
        mode(m, i, 7)
    else:
        unknown(m, i)


def join(m, i):
    """0x3da4f (order 8)."""
    j = ship_of(m, m.w(WHO + 2 * i))
    if gone(m, j):
        order_later(m, i, 0)
        return
    n = m.w(MODE + 2 * i)
    if n == 3:
        if attacker(m, i, 3500):
            attack_mode(m, i, m.w(NEAREST), 8)
        if gap(m, i, j) < 2500:
            order(m, i, 3)
            return
        if attacker(m, j, 9000):
            full(m, i)
        else:
            cruise(m, i)
        if ready(m, i):
            turn_at(m, i, j)
    elif n == 8:
        combat(m, i, choose(m, i))
    else:
        mode(m, i, 3)


# --- big ships ----------------------------------------------------------------------------------------
def circle(m, i):
    """0x3dbde : around the centre of the sector."""
    s = SECTORS + 101 * m.w(SECTOR)
    r, p = m.w(s + 0x2B) >> 1, m.vec(s + 0x1F)
    d = way_to(m, i, p)
    if ready(m, i) and m16(r - 750) < d:
        if d > r:
            turn_to(m, i, p)
        else:
            beside(m, i, p)
    limit(m, i, 10)


def gunboat(m, i):
    """0x3dc68 : side 1, words 36, 37 of 641E : turns away from who attacks it, shooting."""
    if not attacker(m, i, 3000):
        cruise(m, i)
        circle(m, i)
        return
    full(m, i)
    look(m, i, m.w(NEAREST))
    m.sb(TARGET + i, m.b(NEAREST))
    shoot(m, m.w(NEAREST), i)
    if not ready(m, i):
        return
    if m.random(4) == 0:
        m.sw(AIM_YAW + 2 * i, random_sign(m, 90))
        m.sw(AIM_ROLL + 2 * i, random_sign(m, 90))
    else:
        turn_away(m, i, m.w(NEAREST))


def big(m, i):
    """0x3dd03."""
    turrets(m, i)
    m.sb(TARGET + i, -1)
    half_speed(m, i)
    circle(m, i)


def station(m, i):
    """0x3dd33 (type 14, order -1) : an enemy big ship : order 2."""
    if m.w(TYPE + 2 * i) == 14:
        m.sw(YAW + 2 * i, 2)
    turrets(m, i)
    for j in range(10):
        if m.w(TYPE + 2 * j) >= 13 and m.w(SIDE + 2 * j) != m.w(SIDE + 2 * i):
            m.sw(ORDER + 2 * i, 2)
            m.sb(TARGET + i, -1)


def big_shot(m, i, c, p, n):
    """End of 0x3dd90 : shot of the class c from i, on the side of its target, to the point p (none : the target)."""
    s = shot_slot(m, i, c)
    if s == -1:
        return -1
    if c == 14:
        m.sw(SHELL + 2 * i, random3(m, 0, 200) + 400)
    m.sb(OWNER + s, i)
    q = V(m, POS, m.b(TARGET + i))
    v = times(normalise(m.t, sub(q, m.vec(POS + 12 * i))), field(m, i, 0x1A) << 8)
    m.svec(POS + 12 * s, add(m.vec(POS + 12 * i), v))
    m.sw(HULL + 2 * s, m.w(n + 0x26))
    m.sw(SPIN + 2 * s, m.w(n + 0x22))
    shot_to(m, s, q if p is None else p, m.w(n + 0x2A))
    return s


def duel(m, i):
    """0x3de7f (order 2) : big ship against big ship : salvoes (weapon 13), big shot (weapon 14) announced 20 steps before."""
    k, a = 2 * i, TARGET + i
    j = m.b(a)
    if j != -1 and m.w(TYPE + 2 * j) < 13:
        big(m, i)
    if j == -1:
        m.sb(a, ship_of(m, m.w(WHO + k)))
        m.sb(STAGE + i, 0)
    j = m.b(a)
    if j == -1 or gone(m, j):
        others = [q for q in range(10) if m.w(TYPE + 2 * q) >= 13 and m.w(SIDE + 2 * q) != m.w(SIDE + k)]
        if not others:
            m.sb(a, -1)
            stop(m, i)
            turrets(m, i)
            return
        j = others[-1]
        m.sb(a, j)
    if m.w(TYPE + 2 * j) < 13:
        big(m, i)
    turrets(m, i)
    m.sb(a, j)
    look(m, i, j)
    if m.w(SHELL_WARN + k):
        m.sw(SHELL_WARN + k, m.w(SHELL_WARN + k) - 1)
        if m.w(SHELL_WARN + k) == 0:
            if big_shot(m, i, 14, None, rec(14)) != -1:
                sound(m, 0x29, i, 8)
            return
    d = gap(m, i, j)
    if d < 5000 or d > 10000 or m.b(STAGE + i) != 1:
        if d < 5000:
            m.sb(STAGE + i, 1)
            turn_away(m, i, j)
        else:
            m.sb(STAGE + i, 2)
            turn_at(m, i, j)
        setpoint_towards(m, i, random3(m, (m.w(VMAX + k) << 8) & 0xFFFF, 0x32) & 0xFFFF)
    if d < 10000 and salvo(m, i, j):
        if not any(m.w(SHELL_WARN + 2 * q) for q in range(10)):
            sound(m, 0x27, i, 5)
        m.sw(MISSILES_WAIT + k, random3(m, 0, 200) + 300)


def salvo(m, i, j):
    k, s, fired = 2 * i, SLOTS + SLOT * i, 0
    n = -1
    while (n := n + 1) < m.b(s):
        kind = m.w(s + 10 * n + S_KIND)
        if kind == 14 and m.w(SHELL + k) == 0 and m.w(SHELL_WARN + k) == 0 and m.w(AHEAD) > 20:
            sound(m, 0x28, i, 10)
            m.sw(SHELL_WARN + k, 20)
        if kind != 13 or m.w(MISSILES_WAIT + k):
            continue
        foes = sum(m.w(TYPE + 2 * q) == 12 and m.w(SIDE + 2 * q) != m.w(SIDE + k) for q in range(10))
        friends = sum(m.w(TYPE + 2 * q) == 12 and m.w(SIDE + 2 * q) == m.w(SIDE + k) for q in range(10))
        wide = foes > friends and m.random(2) == 0
        if m.w(HULL + k) > 0 and m.random(1) == 0:
            wide = True
        r = m16(m.w(RADIUS + 2 * j) * 3) << 8
        if fired % 8 == 0:
            v = sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i))
            m.svec(TO, v)
            d = m16(whole(length(m, v)) - m.w(RADIUS + k) - m.w(RADIUS + 2 * j))
            p = add(m.vec(POS + 12 * j), times(m.vec(SPEED + 12 * j), div16(d, 250) << 8))
            if wide:
                p = [s32(x + (div16(d, 3) << 8)) if m.random(1) == 0 else x for x in p]
            q = p
        else:
            x, y = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (0, -1), (-1, 1), (-1, -1))[fired % 8]
            q = [s32(p[0] + x * r), s32(p[1] + y * r), p[2]]
        big_shot(m, i, 13, q, rec(13))
        fired += 1
    return fired


LAUNCH_EVERY = {0x35: 300, 0x38: 250, 0x39: 150, 0x3A: 100, 0x3B: 75}


def launch(m, i):
    """0x533d6 : a carrier (641E 35h, 38h to 3Bh ; capital calls it from 39h) with an enemy among the first 10 ships
    (0x533a0) : every CFBE steps (its own count, CFAA + 2i) a fighter of the class of the first fighter of its side,
    with that fighter's pilot, from sector 441C, put radius + 500 ahead of the carrier, at its class's cruise speed."""
    import mission
    k, side = 2 * i, m.w(SIDE + 2 * i)
    if not any(m.w(TYPE + 2 * j) >= 12 and m.w(SIDE + 2 * j) != side for j in range(10)):
        return
    every = LAUNCH_EVERY.get(m.w(W641E + k))
    if every is None:
        return
    m.sw(0xCFBE, every)
    n = m.w(0xCFAA + k)
    m.sw(0xCFAA + k, n + 1)
    if n < every:                                       # (the count before its step)
        return
    m.sw(0xCFAA + k, 0)
    d = next((j for j in range(10) if m.w(TYPE + 2 * j) == 12 and m.w(SIDE + 2 * j) == side), 10)
    if d == 10:
        return
    r = f.CLASSES + f.RECORD * m.b(CLASS + d)
    c = m.w(r + 0x16)
    if c == 10:
        return
    s = w.ship_slot(m)                                  # (0x2bd2e(1, -1, c))
    if s == -1:
        return
    w.create(m, s, c, -1, mission=True)                 # (0x2bbe0 : the class slot of the file c)
    m.svec(POS + 12 * s, [0, 0, 0])
    m.svec(SPEED + 12 * s, [0, 0, 0])
    m.sw(SIDE + 2 * s, 2)
    mission.pilot_ship(m, s, m.w(0x6E1E + 2 * d), m.w(0x441C))
    q = 2 * s
    m.sw(0x6EC8 + q, 0)
    m.sb(TARGET + s, 0)
    m.sw(0x6FE0 + q, 8)
    m.sw(0x6EB4 + q, -1)
    m.sb(0x7170 + s, 0)
    m.sw(0x6EA0 + q, f.CLASSES + f.RECORD * m.b(CLASS + s))
    if m.w(0x6E6E + q) >= 5:
        m.sw(0x6E6E + q, 4)
    if m.w(SIDE + q) == 1:
        m.sb(0x6E8C + s, 0x1A)
    else:
        m.sb(0x6E8C + s, 0x14 if m.random(1) else 0x15)
    m.svec(POS + 12 * s, shift(m, m.vec(POS + 12 * s), m.vec(FRONT + 12 * i), m.w(RADIUS + k) + 500))
    n = s32(m.w(r + 0x2A) << 8)
    m.sl(SETPOINT + 4 * s, n)
    m.svec(SPEED + 12 * s, times(m.vec(FRONT + 12 * i), n))


def capital(m, i):
    """0x3e523 : ship of the type 13 (and bombers 33h)."""
    k = 2 * i
    if wait(m, i):
        return
    what = m.w(W641E + k)
    if what >= 0x39:
        launch(m, i)
    o = m.w(ORDER + k)
    if o in BIG_ORDERS:
        BIG_ORDERS[o](m, i)
    elif i == 0:
        cruise(m, i)
    elif m.w(SIDE + k) == 1:
        if what in (0x36, 0x37):
            gunboat(m, i)
        elif 0x34 <= what <= 0x3A:
            big(m, i)
    else:                                               # (SO2 : 0x40736 written in place, the target -1 gives 440A = 1)
        m.sw(NEAREST, 1 if f.CAMPAIGN == 2 and m.b(TARGET + i) == -1 else m.b(TARGET + i))
        if gone(m, m.b(TARGET + i)):
            nearest(m, i, 15000)
        if m.w(HELD + k) == 16:
            full(m, i)
            if not gone(m, m.b(TARGET + i)):
                turrets(m, i)
                return
            new_target(m, i)
            if gone(m, m.b(TARGET + i)):
                step(m, i, -1)
        elif m.w(NEAREST) != -1:
            full(m, i)
            m.sw(HELD + k, 16)
            m.sb(TARGET + i, m.b(NEAREST))
            turrets(m, i)
        else:
            cruise(m, i)


BIG_ORDERS = {-1: station, 2: duel, 5: flight, 6: jump_out, 7: jump_in, 9: home}


# --- the pilots ---------------------------------------------------------------------------------------
def follower(m, i):
    """0x3cec6 (order 4)."""
    (wingman if m.w(SIDE + 2 * i) == 0 else member)(m, i)


def idle(m, i):
    if i == 0:
        cruise(m, i)
    else:
        take_over(m, i)


ORDERS = {-1: idle, 0: lone, 1: protect, 2: destroyer, 3: patrol, 4: follower, 5: flight, 6: jump_out, 7: jump_in, 8: join, 9: home,
          12: landing}


def pilot_fighter(m, i):
    """0x3db1e."""
    if m.b(BUSY + i) > 0:
        m.sb(BUSY + i, m.b(BUSY + i) - 1)
    if not wait(m, i):
        ORDERS.get(m.w(ORDER + 2 * i), unknown)(m, i)


def buoy(m, i):
    """0x3e69c (type 1) : a ship not there yet : it appears when the player is near or after a while."""
    look(m, 0, i)
    n = m16(m.w(0x673E + 2 * i) + 1)
    m.sw(0x673E + 2 * i, n)
    d = m.w(RANGE)
    if d > 1000 and (n > 1000 or (n > 200 and d < 4000 and m.w(AHEAD) > 80)):
        m.sw(TYPE + 2 * i, m.w(SPIN + 2 * i))


def pilot(m, i):
    """0x4a663 for the types 12 to 14 (AE = 4, the autopilot's leaps : weapons.objects calls none)."""
    t = m.w(TYPE + 2 * i)
    if t == 14:
        station(m, i)
    elif t == 13 or (m.w(W641E + 2 * i) == 0x33 and (i == 0 or (m.w(0x7D52) and i == m.w(WINGMAN)))):
        capital(m, i)
    else:
        pilot_fighter(m, i)


w.pilot, w.buoy, w.tail_turret = pilot, buoy, tail_turret       # (weapons.objects calls them)
