#!/usr/bin/env python3
# Sounds of the flight that depend on the situation, not on an event (those : flight.play, play_at, called by weapons.py, ai.py,
# lock.py, instruments.py, flight.py) : the engine of a ship that passes by (0x8388), the alarm cut in the other views (0x5c74).
# The music : the piece that suits the situation (0x8293, 0x817c), asked of the sequencer (0x806d : music.py).
# Left out : the explosion of an instrument (0xcf44, record 618h), the screens of the cockpit (0xc505).
import flight as f
import loop
from flight import POS, SPEED, TYPE, s32

PASSING, WAIT = 0x718, 0x71A                                # ship whose engine is heard (-1 : none), steps before the next one
ENGINE = 2                                                  # its effect ; its record is written each time
NEAR = 0x4F6


def director(m):
    """0x8388, each step : the music ; a ship near and in the view, that will be behind the camera (or on it) in 20 steps : its engine."""
    music(m)
    if m.w(f.SOUND_ON) == 0:
        return
    for i in range(70):
        k = 2 * i
        t = m.w(TYPE + k)
        if m.w(PASSING) == i and t < 12:
            m.sw(PASSING, -1)
        if t not in (12, 13, 14) or m.w(loop.SCREEN_X + k) == f.m16(loop.HIDDEN) or m.w(loop.DEPTH + k) & 0xFFFF >= NEAR:
            continue
        if m.w(PASSING) == -1:
            cam, at = m.vec(POS + 12 * loop.CAM), m.vec(POS + 12 * i)
            later = loop.add(at, loop.times(m.vec(SPEED + 12 * i), 20 << 8))
            if f.dot(loop.sub(later, cam), loop.sub(at, cam)) >= 0xDD or i == 0 and m.w(0x7D52):
                continue
            m.sw(PASSING, i)
            m.sw(WAIT, 6)
            r = f.EFFECTS + 8 * ENGINE
            m.sb(r + 2, 12)                                 # (note, time, target)
            m.sw(r + 4, 2)
            m.sb(r + 6, 0x70)
            f.play_at(m, ENGINE, i, 8)
        elif m.w(PASSING) == i:
            m.sw(WAIT, m.w(WAIT) - 1)
            if m.w(WAIT) == 0:
                m.sw(PASSING, -1)


def alarm_off(m):
    """0x5ccb : the player looks elsewhere."""
    if m.l(f.ALARM):
        f.stop(m, m.l(f.ALARM), 1)
        m.sl(f.ALARM, 0)
        m.sb(0xB175, 0)


# --- music ----------------------------------------------------------------------------------------------
MUSIC_ON, COMBAT, OVER = 0x714, 0x712, 0xA801               # music on ; a fight ; the sequencer : the piece is over
NEXT, THEN_BACK = 1, 3                                      # modes : after the piece being played, then back to it


def piece(m, n, mode, fade=0):
    """0x806d."""
    m.music.append((n, mode, fade))


def music(m):
    """0x8293, each step : one step in 16, or when a piece is over."""
    if m.w(MUSIC_ON) == 0:
        return
    n = -1
    due = m.w(0x43C3) & 15 == 0 or m.w(OVER) != 0
    if due and m.w(COMBAT):
        m.sw(0x710, 0)
        if ai.missile_after(m, 0):
            n = 3
        elif ai.on_my_tail(m, 0) != -1:
            n = 1
        elif on_his_tail(m):
            n = 2
        else:
            n = {0: 0, 1: 5}.get(danger(m), 4)
        if m.w(0x718A):
            n = m.w(0x718A)
        if not ai.enemies_near(m):
            m.sw(COMBAT, 0)
    elif due:
        n = 0x2F if m.w(0x7D52) else situation(m)
        if any(ai.alive(m, j) and m.w(f.SIDE + 2 * j) == 1 and m.w(0x6FE0 + 2 * j) in (4, 8) for j in range(10)):     # (0x407f4 with 2)
            m.sw(COMBAT, 1)
    piece(m, n, NEXT)


def on_his_tail(m):
    """0x40a87 : the player behind his target."""
    t = m.b(ai.TARGET)
    if ai.gone(m, t):
        return False
    ai.look(m, t, 0)
    return m.w(ai.AHEAD) < -70 and m.w(ai.SEEN_FROM) > 90 and m.w(ai.RANGE) < 4000


def danger(m):
    """0x7405 : wear of the player's ship, 0 to 3. (Its armours, always full or less : nothing.)"""
    r = f.CLASSES + f.RECORD * m.b(f.CLASS)
    n = m.w(0x6306) * 5 + ai.div16(m.b(0x67C0) * 30, m.w(r + 0x26))
    return sum(n >= k for k in (5, 0x28, 0x46))


def situation(m):
    """0x8224 : piece of a flight without enemies, by the player's order (6EC8)."""
    order = m.w(ai.ORDER)
    n = {1: 0x12, 2: 0x11, 3: 0x10, 8: 0x10}.get(order, 0xF)
    if m.w(0x44F0 + 26 * m.b(0x4426)) == 1:                 # (towards the base)
        return 0xC if not done(m, order) else 0xE if order else 0xD
    return n


def done(m, order):
    """0x41778 : the player's order carried out ?"""
    if order == 0:
        return True
    p = m.w(0x6EDC)
    dead = p == -1 or m.b(0x75CE + 60 * p + 0x37) == 3
    return not dead if order in (1, 3, 4) else dead if order == 2 else False


def kill(m, by, i):
    """0x817c : ship i destroyed by the ship by : a few bars, then back to the piece."""
    if m.w(MUSIC_ON) == 0:
        return
    side = m.w(f.SIDE + 2 * i)
    if side == 1:
        if not ai.enemies_near(m):
            piece(m, 10, NEXT)                              # (the last one)
        elif by == 0:
            piece(m, 9 if m.b(0x6E8C + i) != -1 or f.random3(m, 0, 3) == 0 else 6, THEN_BACK)
    elif i == m.w(ai.WINGMAN):
        piece(m, 8, THEN_BACK)
    elif side == 0:
        piece(m, 11 if m.w(ai.ORDER) in (1, 3) and m.w(0x6E1E + 2 * i) == m.w(0x6EDC) else 7, THEN_BACK)


import ai                                                   # noqa : E402 (it uses loop.py, that uses this file)
