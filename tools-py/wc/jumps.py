"""Jumps of Wing Commander II (docs/analysis.md "Jumps") : a ship that jumps out (0x30607) or in (0x30489, 0x30536), the end of
its life once its flash is over (part of 0x48e4b : 0x4932a) ; the player's jump : key J (0x3071f), its view (0x483ce(13)), the jump
going on and the arrival in the next sector (0x308e0). Checked against WC2.EXE by test_jumps.py.
Left out (written in ai.asked) : the white flash of the view (0xdeea : drawing), the fades of the palette (0x40220, 0x5790f), the
cockpit's pictures (0x39b67), the navigation list made again when the point aimed at is the jump point (0xa60a), the flight recorder
(0x43f9a, 0x43bc0 : BDA2 = 0 in a flight), the scene of an event (0x52fc3)."""
import ai
import flight as f
import loop
import radio
import sounds
import weapons as w
from flight import POS, SPEED, RIGHT, TOP, FRONT, SPIN, SIDE, SETPOINT, CLASS, CLASSES, RECORD, HELD, TYPE, W641E, FUEL, m16, s32
from loop import OWNER, VIEW, CAM, SIZE

JUMP = 0x7012                   # words : 1 jumping out (its size halved each step), -1 coming in, 0 none
FILE = 0x7026                   # bytes : the ship file of a ship that became its own flash
ORDER, VMAX, PILOT, WINGMAN = 0x6EC8, 0x7030, 0x6E1E, 0x468B
FLASH = 0x2D                    # the class of the flash (type 5)
POINTS, NPOINTS, LIST, AIMED, SECTOR = 0x44F0, 0x44E1, 0x44E3, 0x4426, 0x441C


def flash_view(m):
    """0xdeea(BD34h, 8A83) : the view filled with white (drawing), B8 = 1."""
    ai.asked.append(("flash",))
    m.sw(0xB8, 1)


def recorder(m, i, kind):
    """0x43f9a : the flight recorder (BDA2) ; not in a flight."""
    if m.w(0xBDA2) and not m.w(0x8FCB):
        ai.asked.append(("recorder", i, kind))


def point_of(m, kind, sector):
    """0x30440 : the first navigation point of this kind (and of this sector : -1 any) ; -1 : none."""
    for p in range(m.b(NPOINTS)):
        if m.w(POINTS + 26 * p) == kind and (sector == -1 or m.b(POINTS + 2 + 26 * p) == sector):
            return p
    return -1


def copy_place(m, i, s):
    m.svec(POS + 12 * s, m.vec(POS + 12 * i))
    m.svec(SPEED + 12 * s, m.vec(SPEED + 12 * i))


def jump_out(m, i):
    """0x30607 : the flash of a jump at ship i (its owner's), i shrinks for 6 steps (JUMP = 1) ; no free place : i becomes the flash.
    An enemy : 7D4E + 1."""
    flash_view(m)
    f.play_at(m, 0x34, i, 10)
    s = loop.free_slot(m)
    if s != -1:
        w.create(m, s, FLASH, m.b(OWNER + i))
        copy_place(m, i, s)
        m.sw(JUMP + 2 * i, 1)
        m.sw(SPIN + 2 * i, 6)
        recorder(m, s, 0)
    else:
        w.create(m, i, FLASH, m.b(OWNER + i))
        recorder(m, i, 0)
    if m.w(SIDE + 2 * i) == 1:
        m.sw(0x7D4E, m.w(0x7D4E) + 1)


def arrive(m, i):
    """0x30536 : the flash of a jump at ship i (its own), i grows (JUMP = -1, 6 steps) ; no free place : its file kept (7026), i becomes
    the flash. The player : JUMP = 0."""
    flash_view(m)
    f.play_at(m, 0x34, i, 10)
    s = loop.free_slot(m)
    if s != -1:
        w.create(m, s, FLASH, i)
        copy_place(m, i, s)
        m.sw(JUMP + 2 * i, -1)
        m.sw(SPIN + 2 * i, 6)
        recorder(m, s, 0)
    else:
        m.sb(FILE + i, m.b(CLASSES + 0x16 + RECORD * m.b(CLASS + i)))
        w.create(m, i, FLASH, i)
        recorder(m, i, 0)
    if i == 0:
        m.sw(JUMP, 0)


def jump_in(m, i):
    """0x30489 (order 7, step 7) : the jump point of this sector visited (0xa253 : unless the point in its place in the list is of
    kind 1 ; the point aimed at : the list made again, 0xa60a) ; i placed at random 2000 to 5000 from the player (0x322ca), order 9
    (side 0 : home) or 0 ; the player : order and step -1. Then its flash, its set point its maximum, its speed along its front."""
    import mission
    p = point_of(m, 0, m.w(SECTOR))
    if i:
        if p != -1:
            if m.w(POINTS + 26 * m.b(LIST + p)) != 1:
                m.sb(POINTS + 4 + 26 * p, m.b(POINTS + 4 + 26 * p) | 1)
            if m.b(AIMED) == p:
                ai.asked.append(("next point",))       # (0xa60a, left out)
        mission.place(m, i, 2000, 5000)
        ai.order(m, i, 9 if m.w(SIDE + 2 * i) == 0 else 0)
    else:
        m.sw(ORDER, -1)
        m.sw(HELD, -1)
    arrive(m, i)
    m.sl(SETPOINT + 4 * i, s32(m16(m.w(VMAX + 2 * i)) << 8))
    m.svec(SPEED + 12 * i, loop.times(m.vec(FRONT + 12 * i), m.l(SETPOINT + 4 * i)))     # (0x2c963)


def life_end(m, i):
    """0x4932a : ship i at the end of its life (SPIN at 0), not dying. JUMP = 1 : gone (its pilot's record + 37h = 2 ; the wingman
    stays ; the player : his jump, 0x308e0) ; JUMP = 0 (not order 7 step 7) : the flash of another removed, its own flash : the ship
    made again from its file (0x40d22 : JUMP = -1)."""
    k = 2 * i
    j = m16(m.w(JUMP + k))
    if j == 1:
        if m.w(SIDE + k) == 2:
            return
        if i != 0 and i != m16(m.w(WINGMAN)):
            m.sb((0x7605 + 60 * m.w(PILOT + k)) & 0xFFFF, 2)
            w.remove(m, i)
            if not m.w(0x8FCB):
                recorder(m, i, 1)
        elif i == 0:
            player_jump(m)
    elif j == 0:
        if m16(m.w(HELD + k)) == 7:
            return
        if m.b(OWNER + i) != i:
            w.remove(m, i)
        else:
            w.create(m, i, m.b(FILE + i), -1, mission=True)
            m.sw(JUMP + k, -1)                          # (0x40d22)
            m.sb(0x7080 + i, 0)
            m.sw(0x708A + k, 0)


# --- the player's jump -----------------------------------------------------------------------------------
GOING, STEPS_GONE, SPENT, PLAYER_LIFE, WING_LIFE = 0x7D52, 0x7D54, 0xC532, 0xC538, 0xC52E
SECTORS, SECTOR_SIZE, SYSTEM = 0x71FA, 101, 0xC5F8           # (mission.sector(n) + 1Eh : its wave +0, system +0Fh, jump point +10h,
#                                                             place +1, x more +0Dh)


def offset(m, p, obj, a, b, c):
    """0xda64 : p = the place of obj + a, b, c along its right, top, front (each : 0 none)."""
    v = m.vec(POS + 12 * obj)
    for axis, n in ((RIGHT, a), (TOP, b), (FRONT, c)):
        if n:
            v = loop.add(v, loop.times(f.normalise(m.t, m.vec(axis + 12 * obj)), s32(n << 8)))      # (0xda1c)
    m.svec(p, v)


def turret_off(m):
    """0x45600 : out of a turret (90C7)."""
    ai.asked.append(("stop", m.w(0x90D1), m.w(0x90D3)))
    if m16(m.w(0x9020)) != -1:
        m.svec(SPEED + 12 * m16(m.w(0x9020)), [0, 0, 0])
    m.sw(0x90D3, 0)
    m.sw(0x90D1, 0)
    for a in (0x9125, 0x9127):
        if m16(m.w(a)) != -1:
            w.remove(m, m16(m.w(a)))
    for a in (0x9125, 0x9127, 0x9020):
        m.sw(a, -1)
    for a in (0x90C7, 0x90C5, 0x90C9, 0x90CB):
        m.sw(a, 0)
    m.sb(w.TARGET, 0xFF)


def jump_view(m):
    """0x483ce(13) : the view of the jump, outside, 2000 in front of the player looking at him (0x48451(13, 0)) ; nothing in the first
    8 images of a flight (8F1, counted by 0xcf87)."""
    if m16(m.w(0x8F1)) < 8:
        return
    m.sw(VIEW, -1)
    if m.w(0x90C7) == 1:
        turret_off(m)
    m.sb(0x43C7, 0)
    m.sw(0x74A, 0)
    m.sw(VIEW, 13)
    m.sw(loop.NEAR, max(m16(m.w(loop.RADIUS)), 10))
    loop.cockpit(m, 4)
    loop.copy_frame(m, 0, CAM)
    offset(m, POS + 12 * CAM, 0, 0, 0, 0x7D0)
    m.svec(SPEED + 12 * CAM, [0, 0, 0])
    w.look_at(m, CAM, m.vec(POS))                        # (0xd9f9(0))
    loop.camera(m)
    loop.scenery_start(m)


def say(m, text):
    radio.say_centre(m, text, m.b(0x8A85), 3)


def jump_key(m):
    """0x3071f, key J : a ship that can jump (641E = 33h), none going on ; not with an enemy fighter near, the capacitors of this system
    spent (C532 + C5F8), a big ship of order 6 in this sector not yet at the point aimed at, no jump point here. Then its music, its
    view, the player's AI flies him to the jump (order 6, step 1), the wingman too."""
    if (m.w(W641E) != 0x33 or m.w(GOING)) and not (f.CAMPAIGN == 2 and m.w(f.CLASSES + 0x16) == 0x29):
        return                                          # (SO2 : the player's class of file 29h, PCSHIP.V41's ship, always)
    if any(m.w(TYPE + 2 * i) == 12 and m.w(SIDE + 2 * i) == 1 for i in range(10)):
        return say(m, 0x7D56)
    if m.b(SPENT + m.w(SYSTEM)):
        return say(m, 0x7D61)
    p = POINT_POS + 26 * (m.b(AIMED) & 0xFF)
    for i in range(1, 10):
        k = 2 * i
        if m16(m.w(TYPE + k)) >= 13 and m.w(ORDER + k) == 6 and m.w(0x6EDC + k) == m.w(SECTOR) \
                and bytes(m.d[p:p + 12]) != bytes(m.d[ai.GOAL + 12 * i:ai.GOAL + 12 * i + 12]):
            a = m.w(0x8F3)
            c = m.w(0x6EA0 + k)                            # (a callsign : 0 -> "(null)", the C library's)
            text = b"Wait for " + (bytes(m.d[c:m.d.index(0, c)]) if c else b"(null)") + b"\0"
            m.d[a:a + len(text)] = text                    # (sprintf, 0x2d01 : the format at 7D72)
            return say(m, a)
    if m.b(SECTORS + 0x10 + SECTOR_SIZE * m16(m.w(SECTOR))) == 0:
        return say(m, 0x7D7E)
    if m.b(0x7D9A) & 0xFF != 0xFF and m.w(0x7D9F):
        m.sw(0x7DA3, 0)
        m.sw(0x7D9F, 0)
        ai.asked.append(("scene", m.b(0x7D9A) & 0xFF))          # (0x52fc3)
        m.sb(0x7D9A, 0xFF)
    sounds.piece(m, 0x2F, 1, 0)
    jump_view(m)
    m.sw(0x7D50, 1)
    m.sb(SPENT + m.w(SYSTEM), m.b(SPENT + m.w(SYSTEM)) + 1)
    m.sw(GOING, 1)
    m.sw(STEPS_GONE, 0)
    for i, life, sign in ((0, PLAYER_LIFE, 0xC53A), (m16(m.w(WINGMAN)), WING_LIFE, 0xC530)):
        if i == -1:
            break
        n = m16(m.w(SPIN + 2 * i))
        m.sw(sign, -1 if n < 0 else 0)
        m.sw(life, n)
        m.sw(ORDER + 2 * i, 6)
        m.sw(0x708A + 2 * i, 0)
        m.sw(HELD + 2 * i, 1)


def half_fuel(m, i):
    v = s32(m.l(FUEL + 4 * i))
    m.sl(FUEL + 4 * i, s32(v - int(v / 2)))


def player_jump(m):
    """0x308e0 : the player gone (his life over, JUMP = 1) : 75 steps, then the first sector of another system with a jump point (0x32021 ;
    none : sector 10, a fatal error of the original),
    half his fuel, his place the sector's (its x + 7207), his view and his life back ; the wingman beside him, half his fuel too."""
    m.sw(STEPS_GONE, m.w(STEPS_GONE) + 1)
    if m16(m.w(STEPS_GONE)) <= 0x4B:                       # (7D54++ < 75 : the count before its increment)
        m.sw(SPIN, 1)
        return
    ai.asked.append(("fade",))                          # (0x40220, 0xdeea(B3C6), 0x5790f)
    si = 0
    while si < 10:
        r = SECTORS + SECTOR_SIZE * si
        if m.b(r) and radio.s8(m.b(r + 0xF)) != m16(m.w(SYSTEM)) and m.b(r + 0x10):
            break
        si += 1
    half_fuel(m, 0)
    m.sw(TYPE, 12)
    loop.change_view(m, 0)
    import mission
    m.sw(0x79A0, 1)
    mission.enter(m, si)
    m.sw(0x79A0, 0)
    r = SECTORS + SECTOR_SIZE * si
    m.d[POS:POS + 12] = m.d[r + 1:r + 13]
    m.sl(POS, s32(m.l(POS) + m16(m.w(r + 0xD))))
    m.sw(SIZE, m.w(CLASSES + RECORD * m.b(CLASS) + 0x1E))
    m.sw(0x7D50, 0)
    m.sw(JUMP, -1)
    m.sw(SPIN, m.w(PLAYER_LIFE))
    j = m16(m.w(WINGMAN))
    if j != -1:
        half_fuel(m, j)
        m.sw(SPIN + 2 * j, m.w(WING_LIFE))
        m.sw(ORDER + 2 * j, 4)
        m.sw(ai.MODE + 2 * j, 10)
        m.svec(POS + 12 * j, m.vec(POS))
        m.sl(SETPOINT + 4 * j, m.l(SETPOINT))
        m.sw(SIZE + 2 * j, m.w(CLASSES + RECORD * m.b(CLASS + j) + 0x1E))
    flash_view(m)                                       # (0xdeea(BD34), B8 = 1)
    m.sw(GOING, 0)
    if m.w(0xBDA2):
        ai.asked.append(("recorder end",))               # (0x43bc0)


POINT_POS = 0x44F9
