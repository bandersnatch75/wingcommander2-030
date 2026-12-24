"""The autopilot of Wing Commander II (docs/analysis.md "Autopilot") : key A (0x6658 -> 0x66e9), the check and its message (0x9409),
the autopilot itself (0x2948c, overlay) : the ships of the player's wing follow him, the view from outside for 120 images (13, the
jump's), leaps of 400 towards the navigation point aimed at, then the wing in formation behind him and the cockpit again.
Checked against WC2.EXE by test_autopilot.py.
Left out (written in ai.asked) : the file auto.$$$ (93A3 : 0x234a, 0x4ad87, 0x203e), the sound effects stopped (0x1436f : the
sequencer), the scene of an event (0x52fc3), the flight recorder (0x43bc0 : BDA2 = 0 in a flight)."""
import ai
import fields
import flight as f
import instruments
import jumps
import loop
import mission
import radio
import weapons as w
from flight import POS, SPEED, FRONT, TYPE, STATE, SIDE, SETPOINT, CLASS, CLASSES, RECORD, PITCH, YAW, ROLL, m16, s32
from flight import AIM_PITCH, AIM_YAW, AIM_ROLL
from loop import VIEW, RADIUS

GOING = 0x79A0                  # 1 : the autopilot going on (left at 1 by a refusal, as the original)
MODE = 0xAE                     # 4 : the autopilot's leaps
COUNT = 0x799E                  # the followers that are not the wingman (the last of the line : in the middle)
POINTS, NPOINTS, LIST, CHOICE, AIMED = 0x44F9, 0x44E1, 0x44E3, 0x44E2, 0x4426
GOAL = 0x6568                   # 12 bytes per ship : the point its AI flies to
ORDER, WINGMAN, SECTOR, SECTORS = 0x6EC8, 0x468B, 0x441C, 0x71FB
NAVIGATION = 5

# texts (offsets of the data segment)
JUMP_POINT, WAIT_FOR, ALREADY_NEAR, ENEMY_NEAR, HAZARD_NEAR = 0x96E, 0x979, 0x985, 0x992, 0x99D


def key(m, alt, out):
    """0x66e9, key A just pressed (not with Alt) : DC = 0 ; screen 1 to the navigation (0xd694(1, 5)) ; the autopilot."""
    if alt:
        return
    m.sw(0xDC, 0)
    if radio.slot(m, 1) != NAVIGATION:
        import vidcom
        vidcom.screen_mode(m, 1, NAVIGATION)
    start(m, out)


def point(m):
    return POINTS + 26 * (m.b(AIMED) & 0xFF)


def check(m, out, say):
    """0x9409 : may the autopilot start ? Not without points, an enemy player, in the first 8 images (8F1) ; the point aimed at
    out of the system (0x93a1 : out, given by start_state.py) : "Jump Point" ; a big ship of order 6 in this sector not yet at
    the point : "Wait for %s" ; then (each in the place of the others) near the point (1F40) : "Already Near", an enemy near
    (3E80) : "Enemy Near", asteroids : "Hazard Near". say : the text said at the bottom of the centre screen (0x9304 : not if
    it is already there)."""
    if m.b(NPOINTS) == 0 or m.w(SIDE) == 1 or m16(m.w(0x8F1)) < 8:
        return 0
    text = 0
    if out[m.b(AIMED) & 0xFF]:
        text = JUMP_POINT
    p = m.vec(point(m))
    d = w.way_to(m, 0, p)
    for i in range(1, 10):
        k = 2 * i
        if m16(m.w(TYPE + k)) >= 13 and m.w(ORDER + k) == 6 and m.w(0x6EDC + k) == m.w(SECTOR) \
                and m.vec(GOAL + 12 * i) != p:
            a = m.w(0x8F3)
            c = m.w(0x6EA0 + k)
            name = bytes(m.d[c:m.d.index(0, c)]) if c else b"(null)"
            text_ = b"Wait for " + name + b"\0"
            m.d[a:a + len(text_)] = text_                   # (sprintf, 0x2d01)
            text = a
            break
    if d < 0x1F40:
        text = ALREADY_NEAR
    elif w.enemy_near(m, 0, 0x3E80):
        text = ENEMY_NEAR
    elif m.w(loop.ASTEROIDS):
        text = HAZARD_NEAR
    if say and text and (m.w(0xB21C) != radio.DSEG or m.w(0xB21A) != text):
        radio.say_centre(m, text, m.b(0x8A85), 3)
    return int(text == 0)


def wingman(m, i):
    """0x2936b : i is the player's wingman (6EB4 = 0)."""
    return i != -1 and m.w(0x6EB4 + 2 * i) == 0


def setpoint(m, i, v):
    """0x2938c : the setpoint v (an integer), the speed along the front (0x2c963)."""
    m.sl(SETPOINT + 4 * i, s32(m16(v) << 8))
    m.svec(SPEED + 12 * i, loop.times(m.vec(FRONT + 12 * i), m.l(SETPOINT + 4 * i)))


def place(m, i, rank):
    """0x293b4 : i behind the player : the wingman at his place in the formation (65E0) ; the others in a line behind, at +-650 in
    turn (the last one in the middle), 1800 further back each two, 500 higher if the wingman is in the way. Returns the count."""
    if wingman(m, i):
        a = 0x65E0 + 6 * i
        jumps.offset(m, POS + 12 * i, 0, m16(m.w(a)), m16(m.w(a + 2)), m16(m.w(a + 4)))
        return rank
    rank += 1
    x = 0x28A if rank & 1 else -0x28A
    if rank == m.w(COUNT):
        x = 0
    z = m16(max(1, m16(rank) >> 1) * -0x708)
    y = 0
    j = m16(m.w(WINGMAN))
    if j != -1 and abs(m16(m.w(0x65E4 + 6 * j) - z)) < m16(m.w(RADIUS + 2 * i) + m.w(RADIUS + 2 * j)):
        y = 0x1F4
    jumps.offset(m, POS + 12 * i, 0, x, y, z)
    return rank


def in_wing(m, pilot):
    """0x3276c : the pilot is the player's (C1B4) or one of his wing's (C1B6, 8)."""
    return pilot == m.w(0xC1B4) or any(m.w(0xC1B6 + 2 * k) == pilot for k in range(8))


def enemy_close(m):
    """0x407f4(1) : an enemy fighter or ship (not of order 5) within 3E80 of the player."""
    return any(m16(m.w(TYPE + 2 * i)) >= 12 and m.w(STATE + 2 * i) != 9 and m.w(SIDE + 2 * i) == 1
               and m.w(ORDER + 2 * i) != 5 and w.distance(m, 0, i) < 0x3E80 for i in range(10))


def frame(m, out):
    """0x5b68 then 0x7139 : a step, an image (0x7031), the radio line's time (0x9a6a), the cockpit's logic (0xd584 : outside view 0,
    the aim and the repairs)."""
    loop.step(m)
    loop.image(m)
    radio.tick(m)
    instruments.logic(m, out)


def view(m, n):
    """0x483ce(n, 0) : nothing in the first 8 images ; else the view n again (0x48451)."""
    if m16(m.w(0x8F1)) < 8:
        return
    if n == 13:
        jumps.jump_view(m)
    else:
        m.sw(VIEW, -1)
        loop.change_view(m, n)


def start(m, out):
    """0x2948c, the autopilot."""
    saved = m.w(MODE)
    rank = 0
    restore = 1
    m.sw(GOING, 1)
    target = m.vec(POINTS + 26 * (m.b(LIST + (m.b(CHOICE) & 0xFF)) & 0xFF))
    if not check(m, out, True):
        return
    if m.w(0x93A3):
        ai.asked.append(("file", "auto.$$$"))
    if m.b(0x7D9A) & 0xFF != 0xFF and m.w(0x7D9F):
        m.sw(0x7DA3, 0)
        m.sw(0x7D9F, 0)
        ai.asked.append(("scene", m.b(0x7D9A) & 0xFF))      # (0x52fc3)
        m.sb(0x7D9A, 0xFF)
        if m.w(0xB0) == 1:
            return
    r = SECTORS + 101 * m.w(SECTOR)
    if w.whole(m.t.length(loop.sub(m.vec(r), m.vec(point(m))))) < m16(m.w(r + 0xC) + 0x19):
        restore = 0
    for i in range(10):
        if m.w(TYPE + 2 * i) == 0xB:
            w.remove(m, i)
    m.sw(0x46D8, 0)                                         # (0x306e7 : no target)
    m.sb(ai.TARGET, -1)
    if m.w(WINGMAN) != -1:
        m.sb(ai.TARGET + m.w(WINGMAN), -1)
        m.sw(0x717C, -1)
        ai.mode(m, m.w(WINGMAN), 10)
    for a in (0xB20B, 0xB20D, 0xB21A, 0xB21C):              # (0x9241)
        m.sw(a, 0)
    m.sb(0xB20A, 0)
    m.sb(0xB219, 0)
    ai.asked.append(("silence",))                           # (0x84dc : 0x1436f)
    for a in (0xC41C, 0xC41A, 0xB17E, 0xB17C):
        m.sw(a, 0)
    m.sw(COUNT, 0)
    follow = [0] * 10
    for i in range(10):
        k = 2 * i
        m.sl(SETPOINT + 4 * i, 0)
        m.svec(SPEED + 12 * i, [0, 0, 0])
        if m16(m.w(TYPE + k)) < 12 or m.w(STATE + k) == 9 or m.w(SIDE + k) != 0:
            continue
        if in_wing(m, m.w(0x6E1E + k)):
            if w.enemy_near(m, i, 0x2710):
                continue
            follow[i] = -1
            for a in (AIM_ROLL, ROLL, AIM_PITCH, PITCH, AIM_YAW, YAW):
                m.sw(a + k, 0)
            m.sw(STATE + k, -1)
            if i != 0 and i != m.w(WINGMAN):
                m.sw(COUNT, m.w(COUNT) + 1)
        elif restore:
            w.remove(m, i)
    d0 = w.way_to(m, 0, target)
    w.look_at(m, 0, target)
    setpoint(m, 0, 0x3C)
    follow[0] = 1
    rank = 0
    for i in range(1, 10):
        if follow[i] != -1:
            continue
        same = m.vec(GOAL + 12 * i) == target
        if m16(w.distance(m, i, 0)) > 0x4E20:
            follow[i] = 1 if wingman(m, i) else 2 if same and m.w(SIDE + 2 * i) == m.w(SIDE) else 3
        else:
            follow[i] = 1 if wingman(m, i) or same else 3
        if follow[i] == 1 and m.w(SIDE + 2 * i) == m.w(SIDE):
            rank = place(m, i, rank)
            m.svec(SPEED + 12 * i, loop.times(m.vec(FRONT), 0x3C00))
            loop.copy_frame(m, 0, i)
            m.sl(SETPOINT + 4 * i, m.l(SETPOINT))
            m.svec(SPEED + 12 * i, m.vec(SPEED))
    m.sw(MODE, 4)
    view(m, 13)                                             # (0x29340(13, 0, 120))
    for _ in range(120):
        frame(m, out)
    leap = [0, 0, 0]
    while m.w(MODE) == 4:
        leap = loop.times(f.normalise(m.t, loop.sub(target, m.vec(POS))), 0x19000)
        m.svec(POS, loop.add(m.vec(POS), leap))
        mission.check_sector(m)
        fields.areas(m)
        d = w.way_to(m, 0, target)
        near = 0x7FFF
        for i in range(10):
            if m16(m.w(TYPE + 2 * i)) >= 12 and follow[i] == 0:
                near = min(near, m16(w.distance(m, 0, i)))
        if d & 0xFFFF < 0x3E8 or m.w(loop.ASTEROIDS) or near < 0xFA0 or enemy_close(m):
            m.sw(MODE, saved)
    m.svec(POS, loop.sub(m.vec(POS), leap))
    v = m16(m.w(f.VMAX))
    for i in range(10):
        if follow[i]:
            v = min(v, m16(m.w(CLASSES + RECORD * (m.b(CLASS + i) & 0xFF) + 0x2C)))
    rank = 0
    for i in range(10):
        if not follow[i] or m.w(SIDE + 2 * i) != m.w(SIDE):
            continue
        setpoint(m, i, v)
        if i == 0:
            continue
        if follow[i] in (1, 2):
            rank = place(m, i, rank)
        elif follow[i] == 3 and m16(w.way_to(m, i, m.vec(GOAL + 12 * i))) < d0:
            m.svec(POS + 12 * i, m.vec(GOAL + 12 * i))
    loop.step(m)
    if m.w(0xBDA2):
        ai.asked.append(("recorder end",))                  # (0x43bc0)
    view(m, 0)
    m.sw(GOING, 0)
