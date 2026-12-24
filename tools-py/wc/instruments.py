#!/usr/bin/env python3
# Instruments of the cockpit of WC2.EXE (0xd584, called after each image of the flight ; docs/analysis.md, "Instruments") :
# choice of the target, gauges, lights, speeds, radar, the screen (navigation, target), sight and box around the target. The
# original draws an instrument when it changes, over the cockpit of the screen ; here the whole front view is drawn from the
# state, each image : same pixels. Two parts : logic(m) changes the state, draw(m, pictures, screen) only reads it.
# Left out : the damage screen, the damaged instruments ; the radio : radio.py (its queue and the face, called here). The weapons screen : ships with two screens (not the Ferret) ; the
# lock of the missiles, the lead sight : lock.py, drawn here. Checked against the original by test_instruments.py ; reference of src/instr.i.
import numpy as np
import flight as f
import lock
import loop
import radio
import scale
import sounds
import weapons
from flight import POS, SPEED, SETPOINT, FUEL, TYPE, STATE, CLASSES, RECORD, CLASS, SIDE, W641E, m16, fmul
from images import collection, image
from loop import CAM, SCREEN_X, SCREEN_Y, DEPTH, VIEW, STEPS, POINT, POINTS, HIDDEN, RADIUS, frame, spherical, sub

TARGET, LOCKED = 0x6FF4, 0x46D8             # bytes per ship : its target (-1 : none) ; 1 : kept (key L)
SEEN_N, SEEN, SEEN_D = 0x71BC, 0x71BD, 0x71C7      # ships in sight, nearest first : number, objects, distances
PULSE = 0x43C5                              # images since the start
SLOT, SLOT_N = 0x46A6, 0x46BE               # stack of the modes of the two screens (8 bytes each), tops ; screen 1 is the Ferret's
NAVIGATION, TARGETS, COMMS = 5, 3, 4
RANGE, CHOICE, NCHOICE, ORDER = 0x4422, 0x44E2, 0x44E1, 0x44E3
GAUGES, LIGHT_X, LIGHT_Y, LIGHT_OFF, LIGHT_ON, LIGHTS = 0x792, 0x768, 0x776, 0x784, 0x78B, 0xB172
NGAUGES, NLIGHTS = 8, 7
RADAR = 0x832                               # centre x, y, then limits x0, y0, x1, y1
DOT_X, DOT_Y, DOT_TARGET = 0xB1A6, 0xB1BC, 0x909
COLOURS = 0x8A82
C = {"black": 0, "nav": 1, "own": 2, "unknown": 3, "enemy": 4, "back": 5, "text": 6, "title": 12, "big": 7, "gone": 9}
ARMOUR, SHIELD, ENERGY, KNOWN, NAMES, GONE = 0x66A8, 0x6680, 0x66F8, 0x70E4, 0x6EA0, 0x70A8
MARGIN = 0x7AD8                             # four clipping rectangles of the target's picture
SIGHT_X, SIGHT_Y = 0xB1A, 0xB1C
SCREEN = 0xB46C                             # descriptor of the screen : x0, y0, x1, y1 at +4
FIELDS = 0xB346                             # 8 bytes each : descriptor of the text, x, y, last x
FONT_COLOUR = 10
INK = 0xB450                                # colour of the texts of the screen : what the last mode left
NPOINTS = 8
WEAPONS_SCREEN = 0xB458                     # descriptor of the first screen : x0, y0, x1, y1 at +4
PLACES, OUTLINE_X, OUTLINE_Y = 0xB132, 0xC234, 0xC236      # of the weapons on the outline of the ship ; its place
GOING, GOING_X, GOING_Y = 0x8FD, 0xB1A0, 0xB1A2    # missile leaving (bytes : picture or -1, speed, drawn) ; its place


def div(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def colour(m, name):
    return m.b(COLOURS + C[name]) & 0xFF


def slot(m):
    """0x98ad(1) : mode of the screen."""
    return m.w(SLOT + 8 + 2 * m.b(SLOT_N + 1))


def whole(v):
    """0xdae6 : 24.8 -> integer, bounded."""
    v = f.s32(v)
    return -0x7FFF if v < -0x7FFF00 else 0x7FFF if v > 0x7FFF00 else v >> 8


def distance(m, i, p):
    """0xe9df : from object i to a point, less its radius."""
    return m16(whole(m.t.length(sub(p, m.vec(POS + 12 * i)))) - m.w(RADIUS + 2 * i))


# --- logic ----------------------------------------------------------------------------------------------
def in_sight(m):
    """0xc568 : ships on the screen, nearer than 0x2EE0, nearest first ; 1 if one is of another side than the player."""
    other, n = 0, 0
    for i in range(1, 10):
        d = m.w(DEPTH + 2 * i) & 0xFFFF
        if m.w(TYPE + 2 * i) < 12 or m.w(STATE + 2 * i) == 9 or m.w(SCREEN_X + 2 * i) & 0xFFFF == HIDDEN or d >= 0x2EE0:
            continue
        m.sb(SEEN + n, i)
        m.sw(SEEN_D + 2 * n, d)
        n += 1
        if m.w(SIDE + 2 * i) != m.w(SIDE):
            other = 1
    m.sb(SEEN_N, n)
    for a in range(n - 1):                                  # 0x2c99a
        for b in range(a + 1, n):
            if m.w(SEEN_D + 2 * b) < m.w(SEEN_D + 2 * a):
                x, y = m.w(SEEN_D + 2 * a), m.b(SEEN + a)
                m.sw(SEEN_D + 2 * a, m.w(SEEN_D + 2 * b))
                m.sb(SEEN + a, m.b(SEEN + b))
                m.sw(SEEN_D + 2 * b, x)
                m.sb(SEEN + b, y)
    return other


def same_side(m, i):
    return m.w(SIDE + 2 * i) == m.w(SIDE)


def aim(m):
    """0xc7e7 : target of the player, each image : kept while in sight (an enemy) or locked ; otherwise the nearest enemy, or
    the nearest ship."""
    t = m.b(TARGET)
    if t != -1 and m.w(STATE + 2 * t) == 9:
        m.sb(TARGET, 0xFF)
        t = -1
    if m.w(LOCKED) and m.w(PULSE) % 8 == 0 and f.damaged(m, 5):
        m.sw(LOCKED, 0)
        m.sw(0x74A, 0)
        f.play(m, 0x638, pan=0x64)                          # (0x9b7c)
    if t != -1 and (m.w(LOCKED) or m.w(SCREEN_X + 2 * t) & 0xFFFF != HIDDEN):
        if m.w(LOCKED) or not same_side(m, t):
            return
    if t == -1:
        m.sw(LOCKED, 0)
    other = in_sight(m)
    n = m.b(SEEN_N)
    if n == 0:
        m.sb(TARGET, 0xFF)
    elif other or t == -1 or not same_side(m, t) or m.w(SCREEN_X + 2 * t) & 0xFFFF == HIDDEN:
        k = 0
        while k < n and same_side(m, m.b(SEEN + k)):
            k += 1
        m.sb(TARGET, m.b(SEEN + k % n))
    now = m.b(TARGET)
    if now != t:
        if t != -1 and (now == -1 or not same_side(m, t)):
            m.sw(LOCKED, 0)
        m.sw(0x46CF, -1)


def next_target(m):
    """0xc75f (T on the target screen) : the next one in sight ; the enemies only, if there is one."""
    old = m.b(TARGET)
    other = in_sight(m)
    n = m.b(SEEN_N)
    if n == 0:
        m.sb(TARGET, 0xFF)
    else:
        k = 0
        while k < n and m.b(SEEN + k) != m.b(TARGET):
            k += 1
        while True:
            k = (k + 1) % n
            m.sb(TARGET, m.b(SEEN + k))
            if not other or not same_side(m, m.b(SEEN + k)):
                break
    if m.b(TARGET) != old:
        m.sw(0x46CF, -1)


def blink(m, k, period):
    """0x9539 : light k blinks, faster as the period falls ; from 20 on : out."""
    if period >= 20:
        m.sb(LIGHTS + k, 0)
    elif period == 0 or f.m16(m.w(STEPS)) % period == 0:
        m.sb(LIGHTS + k, m.b(LIGHTS + k) ^ 1)


def percent(v, full):
    return div(100 * v, full)


def autopilot(m, out):
    """0x9409 : may the autopilot start ? Not near the point (0x1F40), an enemy (0x3E80) or asteroids, nor out of the system.
    out : points out of the system (0x93a1, depends on the mission : given by start_state.py)."""
    if m.b(NCHOICE) == 0 or m.w(SIDE) == 1 or m.w(0x8F1) < 8 or out[m.b(POINT)]:
        return 0
    if distance(m, 0, m.vec(POINTS + 26 * m.b(POINT))) < 0x1F40 or m.w(loop.ASTEROIDS):
        return 0
    for i in range(1, 10):                                  # (a ship that jumps, not on the point yet)
        if m.w(TYPE + 2 * i) >= 13 and m.w(0x6EC8 + 2 * i) == 6 and m.w(0x6EDC + 2 * i) == m.w(0x441C) \
                and m.vec(0x6568 + 12 * i) != m.vec(POINTS + 26 * m.b(POINT)):
            return 0
    for i in range(1, 10):
        if m.w(TYPE + 2 * i) >= 12 and m.w(SIDE + 2 * i) == 1 \
                and m.t.length(sub(m.vec(POS + 12 * i), m.vec(POS))) <= 0x3E80 << 8:
            return 0
    return 1


def in_danger(m):
    """0x7405, reduced to the hull and the wear : 3 or more."""
    r = CLASSES + RECORD * m.b(CLASS)
    return m.w(0x6306) * 5 + div(m.b(0x67C0) * 30, m.w(r + 0x26)) >= 0x46


def shield_alarm(m):
    """0x9689 : last light, its alarm every 10 steps."""
    if in_danger(m) and m.w(SHIELD) + m.w(SHIELD + 2) < 10 or m.w(0x8F7):
        blink(m, 3, 2)
        if m.l(f.ALARM) == 0 or f.m16(m.w(STEPS)) % 10 == 0:
            m.sl(f.ALARM, f.play(m, 0x640))
    else:                                                   # (the original leaves the light ; the port puts it out, seen the same)
        sounds.alarm_off(m)
        m.sb(LIGHTS + 3, 0)


def logic(m, out):
    """The part of 0xd584 that changes the state, in its order."""
    aim(m)
    weapons.repair(m)
    if m.w(VIEW):
        sounds.alarm_off(m)
        return
    r = CLASSES + RECORD * m.b(CLASS)
    blink(m, 6, percent(m.l(FUEL), m.l(CLASSES + 0x22)))
    n = lock.warning(m)
    blink(m, 2, 20 if n is None else n)
    shield_alarm(m)
    radar(m)
    if slot(m) == NAVIGATION and not out[m.b(POINT)]:
        to_point(m)
    if slot(m) == TARGETS:
        m.sb(INK, colour(m, "title"))
    blink(m, 0, percent(m.w(SHIELD), m.w(r + 0xDF)))
    blink(m, 1, percent(m.w(SHIELD + 2), m.w(r + 0xE1)))
    if m.w(PULSE) % 4 == 0:
        m.sb(LIGHTS + 4, autopilot(m, out))
    radio.queue(m)                                          # (0xcc08)
    screens(m)
    leaving(m)


def shown(m, s):
    """0x9a00 : screen s in another mode than the one drawn : cleared (0x99a0 : with no mode, its noise), the mode now drawn -> 1."""
    now = radio.slot(m, s)
    if now == m.w(radio.SLOT_SHOWN + 2 * s):
        return 0
    if now == 0:
        radio.switch(m, s, 1, m.b(0x8A87) & 0xFF, 0x17, 0)
    m.sw(radio.SLOT_SHOWN + 2 * s, now)
    return 1


def screens(m):
    """0xd428, what changes the state : the screens' messages, the target screen, the face (0x9389 = 4 : nothing)."""
    if m.w(0x9389) == 4:
        return
    shown(m, 0)
    if radio.slot(m, 0) == 0:                               # (0xd2ae : a screen with no mode, its noise)
        radio.switch(m, 0, 1, m.b(0x8A87) & 0xFF, 0x17, 0)
    radio.field_of(m, 0)                                    # (the message of the weapons screen)
    changed = shown(m, 1)
    if slot(m) == 0:
        radio.switch(m, 1, 1, m.b(0x8A87) & 0xFF, 0x17, 0)
    if slot(m) == TARGETS:                                  # (the screen just changed : 0x2a020, drawn whole ; else 0x2a318, its end :
        if changed:                                         #  what the target screen wipes)
            target_first(m)
        else:
            target_screen(m)
    elif slot(m) == radio.FACE_MODE:                        # (0xd068 : the talking pilot's face)
        radio.face(m)
    elif slot(m) == COMMS:                                  # (the VID-COM : drawn if the screen changed, else its options made again)
        import vidcom
        if changed:
            vidcom.draw(m)
        else:
            vidcom.refresh(m)
    radio.field_of(m, 1)                                    # (the message of the centre screen)


def target_first(m):
    """0x2a020, what changes the state (its texts, the field they end in, 46D3 : the display, draw_target) : a target gone (type
    below 12, state 9 ; 4696 : the wingman's, 468B) : none, 4696 = 0. (Not shown, 70A8 / 70D0 : kept.) The lock's words untouched."""
    t = m.b(TARGET)
    if t != -1 and m.w(0x70A8 + 2 * t) == 1:
        k = m.w(0x70D0 + 2 * t)
        if k >= 0x28 or (k >= 0x14 and m.w(0xA8C + 2 * k) == 1):
            t = -1
    if m.w(0x4696):
        t = m.w(0x468B)
    if t != -1 and (m.w(TYPE + 2 * t) < 12 or m.w(STATE + 2 * t) == 9):
        m.sb(TARGET, 0xFF)
        m.sw(0x4696, 0)


def target_screen(m):
    t = m.b(TARGET)
    if t != -1 and m.w(TYPE + 2 * t) < 12:
        m.sb(TARGET, 0xFF)
        t = -1
    if t == -1:
        return
    if m.w(lock.LOCK) == 0:
        if m.w(lock.DONE) == 1:
            m.sw(lock.DONE, 0)
    elif m.w(lock.ENDED):
        m.sw(lock.ENDED, 0)


def leaving(m):
    """0x9d84 : the missile just fired goes up the weapons screen, faster and faster."""
    if m.b(GOING) == -1:
        return
    if m.w(WEAPONS_SCREEN + 6) - 10 < m.w(GOING_Y) < m.w(WEAPONS_SCREEN + 10):
        m.sw(GOING_Y, m.w(GOING_Y) - m.b(GOING + 1))
        m.sb(GOING + 1, m.b(GOING + 1) + 1)
        m.sb(GOING + 2, int(m.w(VIEW) == 0 and weapons_shown(m)))
    else:
        m.sb(GOING, 0xFF)
        m.sb(GOING + 2, 0)


def weapons_shown(m):
    """Is the first screen there, on the weapons ?"""
    return m.w(SLOT + 2 * m.b(SLOT_N)) == 1 and m.l(0xBD7A) != 0


def place(m, k, az, el):
    """0xaa7c : place on the radar."""
    cx, cy, x0, y0, x1, y1 = (m.w(RADAR + 2 * j) for j in range(6))
    m.sw(DOT_X + 2 * k, max(x0, min(x1, cx + div(az, 4 if abs(az) < 45 else 6))))
    m.sw(DOT_Y + 2 * k, max(y0, min(y1, cy + div(-el, 3))))


def radar(m):
    """0xae64 : places of the ships."""
    for i in range(11):
        m.sw(DOT_X + 2 * i, 0)
    t = m.b(TARGET)
    m.sw(DOT_TARGET, t if t != -1 and m.w(TYPE + 2 * t) >= 12 else -1)
    for i in range(1, 10):
        if m.w(GONE + 2 * i) == 1 or dot_colour(m, i) is None:
            continue
        d, az, el = spherical(m, frame(m, sub(m.vec(POS + 12 * i), m.vec(POS + 12 * CAM)), CAM))
        if d < 0xEA6000:
            place(m, i, az, el)


def to_point(m):
    """0xacd8 : the navigation point on the radar (seen from the ship), its distance."""
    d, az, el = spherical(m, frame(m, sub(m.vec(POINTS + 26 * m.b(POINT)), m.vec(POS)), 0))
    place(m, 10, az, el)
    m.sl(RANGE, d >> 8)


def dot_colour(m, i):
    """0xadb6."""
    t, side = m.w(TYPE + 2 * i), m.w(SIDE + 2 * i)
    if t and m.w(W641E + 2 * i) in (0x3D, 0x2C):
        return colour(m, "unknown")
    if t < 11:
        return None
    if t == 12:
        return colour(m, {1: "enemy", 0: "own"}.get(side, "text"))
    if t > 12:
        return colour(m, "big" if side == 1 else "nav" if m.w(0x6E1E + 2 * i) == m.w(0xB1D4) else "gone")
    return colour(m, "unknown") if m.b(TARGET + i) == 0 else None


def shade(m, c, d):
    """0xad5d : the dot darker with the distance."""
    if m.w(0x8A80) == 1:
        return c
    if c == colour(m, "nav"):
        c = 0xA0
    step = 1 if c == colour(m, "unknown") else 2
    return c + (0 if d < 0x138800 else step if d < 0x61A800 else 2 * step)


def keys(m, k, skip):
    """A key of the instruments just pressed (0x6658) : N navigation, T target then the next one, L target kept or not. skip : points not
    offered (0xa37f, given by start_state.py). The original opens its map at the second N, left out : here the next point. (The original drops a key pressed while another one repeats : not kept.)"""
    if k in (0x31, 0x14) and m.w(VIEW):
        return
    if k in (0x31, 0x14):
        f.play(m, 0x608, m.w(0x890))                        # (0xd647)
    if k == 0x31:
        if slot(m) != NAVIGATION:
            set_slot(m, NAVIGATION)
        else:
            next_point(m, skip)
    elif k == 0x14:
        if slot(m) != TARGETS:
            set_slot(m, TARGETS)
        else:
            next_target(m)
    elif k == 0x26:
        m.sw(LOCKED, int(m.w(LOCKED) == 0))
        f.play(m, 0x608)
    if m.b(TARGET) == -1:                                   # (0xc144)
        m.sw(LOCKED, 0)


def set_slot(m, mode):
    """0xd694 (the instrument not damaged) -> 0x98c9 : one mode in the stack."""
    m.sb(SLOT_N + 1, 0)
    m.sw(SLOT + 8, mode)


def next_point(m, skip):
    """0xa5c0, 0xa538 : next point of the list that is offered."""
    n = m.b(NCHOICE)
    c = m.b(CHOICE)
    for _ in range(n + 1):
        c += 1
        if c >= n or m.b(ORDER + c) == -1:
            c = 0
        if not skip[m.b(ORDER + c)]:
            m.sb(CHOICE, c)
            m.sb(POINT, m.b(ORDER + c))
            return


# --- drawing --------------------------------------------------------------------------------------------
class Screen:
    """320 x 200 colour numbers."""
    def __init__(self, px):
        self.px = px

    def picture(self, block, n, x, y, clip=(0, 0, 319, 199)):
        offs = collection(block)
        if not 0 <= n < len(offs):
            return
        img, left, top, _ = image(block, offs[n])
        x, y = x - left, y - top
        x0, y0, x1, y1 = max(x, clip[0]), max(y, clip[1]), min(x + img.shape[1] - 1, clip[2]), min(y + img.shape[0] - 1, clip[3])
        if x0 > x1 or y0 > y1:
            return
        part = img[y0 - y:y1 - y + 1, x0 - x:x1 - x + 1]
        to = self.px[y0:y1 + 1, x0:x1 + 1]
        to[part >= 0] = part[part >= 0]

    def rect(self, x0, y0, x1, y1, c, clip=(0, 0, 319, 199)):
        """Filled, bounds included, any order of the bounds."""
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        x0, y0, x1, y1 = max(x0, clip[0]), max(y0, clip[1]), min(x1, clip[2]), min(y1, clip[3])
        if x0 <= x1 and y0 <= y1:
            self.px[y0:y1 + 1, x0:x1 + 1] = c

    def text(self, font, x, y, s, c, area, back=0):
        """0x15928 : characters from (x, y) in the area (x0, y0, x1, y1) ; returns the place after. back : colour of the
        font's background (0xFF : none)."""
        high = font[0] | font[1] << 8
        for ch in s:
            if ch == 10:
                x, y = area[0], y + high
                continue
            wide = font[4 + ch]
            if x + wide - 1 > area[2]:
                x, y = area[0], y + high
            if y + high <= area[3]:
                at = font[0x104 + ch] | font[0x204 + ch] << 8
                g = np.frombuffer(font[at:at + high * wide], np.uint8).reshape(high, wide).astype(int)
                g = np.where(g == font[2], c, np.where(g == font[3], back, g))
                to = self.px[y:y + high, x:x + wide]
                to[g != 0xFF] = g[g != 0xFF]
            x += wide
        return x, y


def string(m, a):
    a &= 0xFFFF
    return bytes(m.d[a:m.d.index(0, a)])


def gauge(m, pic, scr, k, pct):
    """0x8e4c."""
    kind, x, y, x1, y1, n, full, empty = (m.w(GAUGES + 16 * k + 2 * j) for j in range(8))
    if x == -99:
        return
    v = div(pct * n, 100)
    if kind in (1, 3):
        v, full, empty = n - v, empty, full
    # kinds 0, 1 : from the bottom ; 2, 3 : from the right. "full" : the picture before the limit, "empty" : after it
    if kind < 2:
        a, b = (x, y, x1, y1 - v), (x, y1 - v + 1, x1, y1)
    else:
        a, b = (x, y, x1 - v, y1), (x1 - v + 1, y, x1, y1)
    for c, p in ((a, full), (b, empty)):
        if c[0] <= c[2] and c[1] <= c[3]:
            scr.picture(pic.gauges, p, x, y, c)


def field(m, pic, scr, k, s):
    """0x9026 : number in a field of the cockpit."""
    t, x, y = (m.w(FIELDS + 8 * k + 2 * j) for j in range(3))
    if x != -99:
        scr.text(pic.font, x, y, s, m.b((t & 0xFFFF) + FONT_COLOUR) & 0xFF, (0, 0, 319, 199))


def draw_gauges(m, pic, scr):
    r = CLASSES + RECORD * m.b(CLASS)
    gauge(m, pic, scr, 0, percent(m.l(FUEL), m.l(CLASSES + 0x22)))
    gauge(m, pic, scr, 1, m.w(ENERGY))
    for k, a, full in ((2, ARMOUR, 0xE3), (3, ARMOUR + 2, 0xE5), (4, ARMOUR + 4, 0xE9), (5, ARMOUR + 6, 0xE7),
                       (6, SHIELD, 0xDF), (7, SHIELD + 2, 0xE1)):
        gauge(m, pic, scr, k, percent(m.w(a), m.w(r + full)))


def draw_lights(m, pic, scr, ever=None):
    """0x957d : a light's picture drawn when its state differs from the one drawn last (B184 : 0 when the cockpit is drawn) ; a light
    never lit : the cockpit as it is. ever : per light, lit since the cockpit was drawn (None : none)."""
    for k in range(NLIGHTS):
        x = m.w(LIGHT_X + 2 * k)
        if x != -99 and (m.b(LIGHTS + k) or ever is not None and ever[k]):
            scr.picture(pic.gauges, m.b((LIGHT_ON if m.b(LIGHTS + k) else LIGHT_OFF) + k), x, m.w(LIGHT_Y + 2 * k))


def draw_radar(m, pic, scr, out):
    for i in range(1, 10):
        if m.w(DOT_X + 2 * i) and i != m.w(DOT_TARGET):
            d = s_length(m, i)
            scr.rect(*[m.w(a + 2 * i) for a in (DOT_X, DOT_Y)] * 2, shade(m, dot_colour(m, i), d))
    if slot(m) == NAVIGATION and not out[m.b(POINT)]:
        scr.picture(pic.cross, 2, m.w(DOT_X + 20), m.w(DOT_Y + 20))
    t = m.w(DOT_TARGET)
    if t != -1 and dot_colour(m, t) is not None:
        d = s_length(m, 10)                                 # (the original takes the distance of object 10, its counter)
        c = dot_colour(m, t)
        if d < 0xEA6000:
            c = shade(m, c, d)
        x, y = m.w(DOT_X + 2 * t), m.w(DOT_Y + 2 * t)
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            if 0 <= x + dx < 320 and 0 <= y + dy < 200:
                scr.px[y + dy, x + dx] = c & 0xFF


def s_length(m, i):
    """Distance as 0xdf2d computes it : of the vector in the frame of the camera."""
    return f.s32(m.t.length(frame(m, sub(m.vec(POS + 12 * i), m.vec(POS + 12 * CAM)), CAM)))


def draw_navigation(m, pic, scr, out):
    """0xa326 ; 0xa269 : the distance."""
    x0, y0, x1, y1 = area = [m.w(SCREEN + 4 + 2 * j) for j in range(4)]
    scr.rect(*area, colour(m, "black"))
    c = m.b(INK) & 0xFF
    title = string(m, 0xA04)
    x, y = scr.text(pic.font, x0 + centred(pic, title, x1 - x0 + 1), y0, title, c, area)
    p = m.b(POINT)
    name = string(m, m.w(0x44F5 + 26 * p)) if p < m.b(NCHOICE) else string(m, 0x9F7)
    if p < m.b(NCHOICE) and m.d[m.w(0x44F7 + 26 * p) & 0xFFFF] == 0x3F and m.b(0x44F4 + 26 * p) & 4:
        name = string(m, 0x9FC)
    x, y = scr.text(pic.font, x, y, string(m, 0xA14).replace(b"%s", name) + string(m, 0xA26), c, area)
    if out[p]:
        s = string(m, 0x9DC)
    elif m.l(RANGE) <= 0:
        s = string(m, 0x9E7)
    else:
        s = b"%d" % m.l(RANGE) + string(m, 0x9F3)
    scr.text(pic.font, x, y, s, c, area)
    scr.text(pic.font, x, y, string(m, 0xA30), c, area)


def centred(pic, s, wide):
    n = sum(pic.font[4 + ch] for ch in s)
    return (wide - n + 1) >> 1 if n <= wide else 0


def draw_target(m, pic, scr):
    """0x2a020, 0x2a318 : mode, name and distance of the target, its picture."""
    x0, y0, x1, y1 = area = [m.w(SCREEN + 4 + 2 * j) for j in range(4)]
    scr.rect(*area, colour(m, "black"))
    title = colour(m, "enemy") if m.w(LOCKED) else colour(m, "title")
    x, y = scr.text(pic.font, x0, y0, string(m, 0x7B00 if m.w(LOCKED) else 0x7B16), title, area)
    c = colour(m, "title")
    t = m.b(TARGET)
    if t != -1 and (m.w(STATE + 2 * t) == 9 or m.w(TYPE + 2 * t) < 12):
        t = -1
    if t == -1:
        scr.text(pic.font, x, y, string(m, 0x7B28) + string(m, 0x7B31), c, area)
        return
    known = m.w(KNOWN + 2 * t)
    name = string(m, m.w(NAMES + 2 * t)) if known else string(m, 0x7B3F)
    x, y = scr.text(pic.font, x, y, string(m, 0x7B28) + b" " + name + string(m, 0x7B47), c, area)
    d = m.w(DEPTH + 2 * t) & 0xFFFF
    hidden = m.w(SCREEN_X + 2 * t) & 0xFFFF == HIDDEN
    if hidden:
        s = string(m, 0x7B5C)
    elif d > 0x7530:
        s = string(m, 0x7B51)
    else:
        s = b"%d" % d + string(m, 0x7B59)
    scr.text(pic.font, x, y, s, c, area)
    if hidden or not known:
        return
    cls = m.b(CLASS + t)
    nn = loop.fighter_file(m, cls)                          # (a fighter : the target picture of its file, block 1)
    r, block = CLASSES + RECORD * cls, loop.ship_block(nn, 1) if nn is not None else pic.classes.get(cls)
    if block is None:
        return
    x, y = x0 + 0x25, y0 + 0x26
    arcs = [2 * (3 - min(3, div(6 * m.w(SHIELD + 4 * t + 2 * k), m.w(r + 0xDF + 2 * k)))) for k in (0, 1)]
    if pic.arcs and arcs[1] < 6:                            # (three strengths of the shields ; not in the Ferret)
        scr.picture(pic.arcs, arcs[1], x, y, area)
    for k in range(4):                                      # (a picture per side : 0 sound, 1 half gone)
        gone = m.w(ARMOUR + 8 * t + 2 * k) <= m.w(r + 0xE3 + 2 * k) >> 1
        dx0, dy0, dx1, dy1 = (m.w(MARGIN + 8 * k + 2 * j) for j in range(4))
        scr.picture(block, int(gone), x, y, (x + dx0, y + dy0, x + dx1, y + dy1))
    scr.picture(block, 2, x, y, area)
    if pic.arcs and arcs[0] < 6:
        scr.picture(pic.arcs, arcs[0] + 1, x, y, area)


def box(m, scr, box_of, t, c, margin, whole, clip):
    """0xb7c0 : the corners (whole : the frame) around object t's drawing, margin pixels out ; False : not drawn."""
    if t == 0xFF or m.w(SCREEN_X + 2 * t) & 0xFFFF == HIDDEN:
        return False
    b = box_of(t)
    if b is None:
        return False
    x0, y0, x1, y1 = b[0] - margin, b[1] - margin, b[2] + margin, b[3] + margin
    if whole:
        nx, ny = x1 - x0, y1 - y0
    else:
        nx, ny = div(x1 - x0, 6) + 1, div(y1 - y0, 6) + 1
    for y in (y0, y1):
        scr.rect(x0, y, x0 + nx, y, c, clip)
        scr.rect(x1, y, x1 - nx, y, c, clip)
    for x in (x0, x1):
        scr.rect(x, y0, x, y0 + ny, c, clip)
        scr.rect(x, y1, x, y1 - ny, c, clip)
    return True


def draw_sight(m, pic, scr, box_of):
    """0xc144 : over the windows : brackets around the ship that talks, box around the target (corners ; a whole frame when locked), sight. box_of(i) : bounds of
    the drawing of object i (0xdf1e), or None."""
    cx, cy, h = m.w(SIGHT_X), m.w(SIGHT_Y), 135
    t = m.b(TARGET)
    clip = (0, 0, 319, h)
    if m.b(lock.ITTS) and m.w(lock.LEAD_X) != lock.NONE:
        scr.picture(pic.cross, 5, m.w(lock.LEAD_X), m.w(lock.LEAD_Y), clip)
    talker = m.w(radio.TALKER)
    if m.w(radio.LINE_TIME) and talker != -1:               # (0xc221 : white brackets around the ship that talks)
        box(m, scr, box_of, talker & 0xFF, colour(m, "nav"), 2, False, clip)
    if t != -1 and lock.boxed(m):
        c = colour(m, "unknown" if m.w(KNOWN + 2 * t) == 0 else "own" if m.w(SIDE + 2 * t) == 0 else "enemy")
        if box(m, scr, box_of, t, c, 1, m.w(LOCKED), clip) and m.w(lock.SYMBOL_X) != m16(HIDDEN):   # (only with the box)
            scr.picture(pic.cross, 1, m.w(lock.SYMBOL_X), m.w(lock.SYMBOL_Y), clip)
    if m.w(lock.ALIGNED):
        scr.picture(pic.cross, 4, cx + 1, cy, clip)
    else:
        scr.picture(pic.cross, 0, cx, cy, clip)


def shield_number(m, k):
    """End of 0x9723."""
    return div(m.w(SHIELD + 2 * k), 10) if m.w(W641E) == 0x33 else m.w(SHIELD + 2 * k)


def draw_weapons(m, pic, scr):
    """0x9e5f : missile and gun chosen, outline of the ship with its weapons ; 0x9d84 : the missile that leaves."""
    x0, y0, x1, y1 = area = [m.w(WEAPONS_SCREEN + 4 + 2 * j) for j in range(4)]
    scr.rect(*area, colour(m, "black"))
    c = m.b(0xB42E) & 0xFF
    s = string(m, 0x9B0)
    at = scr.text(pic.font, x0 + centred(pic, s, x1 - x0 + 1), y0, s, c, area)
    scr.rect(x0 + 2, y0 + 5, x1 - 2, y0 + 5, colour(m, "text"), area)
    now, gun = m.w(weapons.MISSILES), m.w(weapons.GUN)
    a = weapons.SLOTS + 10 * now
    missile = 0x900 if now == -1 else weapons.rec(m.b(a + weapons.S_CLASS))
    guns = 0x900 if gun == -1 else 0x9BF if gun == 0x80 else weapons.rec(gun)
    for text, name in ((0x9C9, missile), (0x9D4, guns)):
        at = scr.text(pic.font, *at, string(m, text).replace(b"%s", string(m, name)), c, area)
    x, y = x0 + m.w(0x750), y0 + m.w(0x752)
    scr.picture(pic.outline, 0, x, y, area)
    for n in range(m.b(weapons.SLOTS)):
        p = weapons.SLOTS + 10 * n
        r, kind = weapons.rec(m.b(p + weapons.S_CLASS)), m.w(p + weapons.S_KIND)
        px, py = m.w(PLACES + 4 * n), m.w(PLACES + 2 + 4 * n)
        if m.w(r + 0x18) == 0xB:
            k = 0x1A + (2 if px > 0x29 else 0) + (1 if px < 0x1F else 0)
        elif m.w(r + 0x14) == 8:
            k = 2 * (kind - 7) + m.b(p + weapons.S_OFF) + 3
        else:
            k = 1 if kind == m.w(a + weapons.S_KIND) else 2
        if m.w(r + 0x18) != 0x14:
            scr.picture(pic.outline, k, x + px, y + py, area)
        elif n == now:
            for dx in (0xA, 0x3C):
                scr.picture(pic.outline, kind + 4, x + dx, y + 0xD, area)
    if m.b(GOING) != -1 and m.b(GOING + 2):
        scr.picture(pic.outline, m.b(GOING), m.w(GOING_X), m.w(GOING_Y), area)


def draw_field(m, pic, scr, s):
    """0x90f7 : the message of screen s (radio.field_of), in its colour now (black : it blinks), centred on its bottom line, the
    characters on black."""
    text, c = radio.field_text(m, s)
    if text is None or m.w(VIEW):
        return
    a = radio.FIELD + 15 * s
    box = [m.w((0xB45C if s == 0 else 0xB470) + 2 * j) for j in range(4)]
    radio.layout(scr, pic.font, box, m.w(a + 2), m.w(a + 4), text, c, back=0)     # (the characters' background : black)


def comms_text(m, n):
    """Option n of the VID-COM menu : a message of COMMUNIC.YOU (its far pointer) or a text of the data (a callsign)."""
    import vidcom
    v = m.b(vidcom.VALUES + n)
    a = m.w(vidcom.TEXTS + 2 * n)
    if 0 <= v < 32 and a == m.w(vidcom.MESSAGES + 4 * v) and (m.w(vidcom.MESSAGES + 4 * v + 2) != radio.DSEG or a >= vidcom.FAKE):
        return radio.block("COMMUNIC.YOU", v).split(b"\0")[0]
    return string(m, a)


def draw_comms(m, pic, scr):
    """0x2aaf3 : the VID-COM menu (screen 1 in mode 4) : the screen black (0x99a0), its title centred from the top (0x7c82, mode 2),
    then the options "\n%d.%s" from there (0x15c07, the text's own mode)."""
    import vidcom
    area = [m.w(SCREEN + 4 + 2 * j) for j in range(4)]
    scr.rect(*area, colour(m, "black"))
    c = m.b(INK) & 0xFF
    x, y = radio.layout(scr, pic.font, area, area[0], area[1], string(m, m.w(vidcom.TITLE)), c, mode=2)
    for n in range(m.w(vidcom.COUNT)):
        x, y = radio.layout(scr, pic.font, area, x, y, b"\n%d.%s" % (n + 1, comms_text(m, n)), c, mode=m.b(0xB456))


def draw_panel(m, pic, scr, out):
    """The instruments over the cockpit (front view)."""
    draw_gauges(m, pic, scr)
    draw_radar(m, pic, scr, out)
    field(m, pic, scr, 2, b"%d" % m16((m.l(SETPOINT) >> 8) * 10))
    field(m, pic, scr, 3, b"%d" % m16(fmul(m.t.length(m.vec(SPEED)), 0xA00) >> 8))
    for k in (0, 1):                                        # (black up to the widest number of two digits : the original leaves it there
        x, y = m.w(FIELDS + 34 + 8 * k), m.w(FIELDS + 36 + 8 * k)     #  behind a number wider than the present one)
        if x != -99:
            scr.rect(x, y, x + 2 * max(pic.font[0x34:0x3E]), y + pic.font[0] - 1, 0)
        field(m, pic, scr, 4 + k, b"%d" % shield_number(m, k))
    draw_lights(m, pic, scr)
    if weapons_shown(m):
        draw_weapons(m, pic, scr)
    draw_field(m, pic, scr, 0)
    if slot(m) == NAVIGATION:
        draw_navigation(m, pic, scr, out)
    elif slot(m) == TARGETS:
        draw_target(m, pic, scr)
    elif slot(m) == COMMS:
        draw_comms(m, pic, scr)
    draw_field(m, pic, scr, 1)
