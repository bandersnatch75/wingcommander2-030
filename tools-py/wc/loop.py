#!/usr/bin/env python3
# Model of the flight loop of WC2.EXE (docs/analysis.md, "Flight loop") : keys of the step, one step of the logic (timers,
# objects, camera), then what the rendering computes (projection of the 67 objects, view of each ship, scenery following
# the camera). The timers and the objects are in weapons.py. The AI, the radio and the mission are not in it (marked "left
# out"). Works on a flight.Mem, like flight.py ; addresses in comments : offsets in WC2.EXE.
# Checked against the original by test_loop.py ; reference of src/loop.i.
import flight as f
from flight import (s32, m16, div16, fmul, fdiv, dot, normalise, rotate, reorthonormalise, random3, record, KEY, PREVIOUS,
                    POS, SPEED, RIGHT, TOP, FRONT, TYPE, STATE, PITCH, YAW, ROLL, W641E, SPIN, CLASS, CLASSES, DRAW, SETPOINT,
                    STICK_P, STICK_Y, STICK_R, CURSOR_USED)

CAM, WORK = 67, 69                      # objects : the camera, a work frame
NVIEW = 0x43                            # objects drawn : 0-66
SCENERY, FAR, SCENERY_END = 0x28, 0x30, 0x37   # dust 0x28-0x2F, distant stars 0x30-0x36
SCREEN_X, SCREEN_Y, DEPTH, SCALE, ANGLE, MIRROR, IMAGE, LOADED = (0x4768, 0x47F4, 0x4C9A, 0x4C0E, 0x4880, 0x4B82, 0x46DC,
                                                                 0x6E32)
RADIUS, SIZE = 0x627A, 0x5F32
HIDDEN = 0x8001
VIEW, WIDTH, NEAR, STEPS, NAV = 0x9389, 0xB16, 0x6300, 0x43C3, 0x441A
OUT = None                              # navigation points out of the system (start_state's "out") : nav_cross
REF, REF_OLD = 0x43D4, 0x43E0           # reference point of the scenery, the previous one
FAR_YAW, FAR_PITCH = 0xCDF0, 0xCDF4
ASTEROIDS = 0x44C9
POINT, POINTS = 0x4426, 0x44F9          # navigation point aimed at ; the points, 26 bytes each, position first
ACOS, ROOT, ROOT_N = 0xC8A, 0xE8C, 0xE94
VIEW_IMAGE, VIEW_MIRROR, VIEW_A, VIEW_B = 0x10B6, 0x1170, 0xB47C, 0xB764
AXES = 0xADC                            # three vectors : the world's axes
C_ID = 0x16
FLAME = 0x2B                            # class of the engine flames, their word 641E
OWNER, TOUCHED, HULL, POINTER = 0x6392, 0x63D8, 0x6306, 0x4A24
# per class : words (list) of its table of flames (far pointer + 0x2E of the class in the original, 6536 + 4 i for a ship) ;
# given by the program (start_state.flame_tables) ; a class without table : no flame
flames_of = {}
FIGHTERS = (0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 36, 41, 50)          # SHIP.Vnn of the fighters (5 blocks ; 3 : the class's record)
_ship_blocks = {}


def fighter_file(m, c):
    """A fighter's class (0 to 6, type 12 in its record) : the number of its SHIP.Vnn (record + 16h ; 0x312fd loads blocks 0
    (images, +EB), 1 (target screen, +EF), 2 (flames, +2E), 3 (the record) when a wave arrives), else None. A file of type 12 laid
    out as a big ship's (a Broadsword's, SHIP.V02 : kind 33h, mission 072) : None, its class's own pointers (blocks 25h, 28h)."""
    r = f.CLASSES + f.RECORD * c
    nn = m.w(r + 0x16)
    return nn if c < 7 and m.w(r + 0x14) == 12 and nn in FIGHTERS else None


def ship_block(nn, k):
    """Block k of SHIP.Vnn (the player's copy)."""
    if nn not in _ship_blocks:
        from pathlib import Path
        from container import blocks
        g = Path(__file__).resolve().parents[2] / "orig/gog/GAMEDAT"
        _ship_blocks[nn] = [bytes(x[3]) for x in blocks((g / f"SHIP.V{nn:02d}").read_bytes())]
    return _ship_blocks[nn][k]


def ship_flames(nn):
    """The table of engine flames of SHIP.Vnn (block 2), as flames_of's."""
    b = ship_block(nn, 2)
    return [int.from_bytes(b[a:a + 2], "little", signed=True) for a in range(0, len(b), 2)]


def flame_table(m, c):
    """The table of engine flames of class c : its fighter's file, else flames_of (start_state.flame_tables)."""
    nn = fighter_file(m, c)
    return ship_flames(nn) if nn is not None else (flames_of or {}).get(c)
# what the display asks for outside this model : list of (what, arguments), emptied by the caller
asked = []
MISSION = True                                          # the sectors, waves, events (mission.py) ; off : as before that stage


# --- primitives not in flight.py ----------------------------------------------------------------------
def hypot(m, a, b):
    """0x106af : square root of a2 + b2 (64-bit sum, pairs of bits) ; its work area left at 0, its counter."""
    n = (a * a + b * b) & 0xFFFFFFFFFFFFFFFF
    m.d[ROOT:ROOT + 8] = bytes(8)
    m.sw(ROOT_N, m.w(ROOT_N) + 1)
    root, rest = 0, 0
    for _ in range(32):
        rest = ((rest << 2) | (n >> 62)) & f.M
        n = (n << 2) & 0xFFFFFFFFFFFFFFFF
        root = (root << 1) & f.M
        t = ((root << 1) | 1) & f.M
        if t <= rest:
            rest -= t
            root |= 1
    return s32(root)


def acos(m, x):
    """0x10593 : arc cosine in degrees (table of 257 words, 256 = 1) ; beyond 1 : |x| as it is."""
    x = m16(x)
    a = m16(abs(x))
    if a & 0xFFFF > 0x100:
        return a
    v = m.w(ACOS + 2 * a)
    return m16(180 - v) if x < 0 else v


def spherical(m, v):
    """0xdf2d : length, azimuth, elevation (a zero vector : angles not written, 0 here)."""
    n = s32(m.t.length(v))
    if n == 0:
        return 0, 0, 0
    az = acos(m, fdiv(v[2], hypot(m, v[0], v[2])))
    return n, m16(-az) if v[0] < 0 else az, m16(acos(m, fdiv(v[1], n)) - 90)


def frame(m, v, i):
    """0xe8c3 : components of v on the axes of object i."""
    return [dot(v, m.vec(a + 12 * i)) for a in (RIGHT, TOP, FRONT)]


def add(a, b):
    return [s32(x + y) for x, y in zip(a, b)]


def sub(a, b):
    return [s32(x - y) for x, y in zip(a, b)]


def times(v, k):
    """0xdda6."""
    return [fmul(c, s32(k)) for c in v]


def neg(v):
    return [s32(-c) for c in v]


def copy_frame(m, i, j):
    """0xe7c7 : axes of object i -> object j."""
    for a in (RIGHT, TOP, FRONT):
        m.svec(a + 12 * j, m.vec(a + 12 * i))


def random_sign(m, n):
    """0x4037f : from -n to n."""
    return m16(m.random(2 * n) - n)


def random_vector(m, n):
    """0xdeea : three components of 0 to n, random sign (units of 256)."""
    out = []
    for _ in range(3):
        v = random3(m, 0, n)
        out.append(s32((-v if random3(m, 0, 1) else v) << 8))
    return out


# --- keys ---------------------------------------------------------------------------------------------
class Keyboard:
    """Events of the keyboard driver, step by step : 4 at the press, nothing at the next step, 6 at each following step,
    5 at the release ; in the order of the PC codes."""

    def __init__(self):
        self.age = {}

    def step(self, held, taps=()):
        """taps : keys pressed and released since the previous step (the release only is seen)."""
        out = []
        for k in sorted(set(self.age) | set(held) | set(taps)):
            if k not in held:
                self.age.pop(k, None)
                out.append((5, k))
            else:
                n = self.age[k] = self.age.get(k, -1) + 1
                if n != 1:
                    out.append((4 if n == 0 else 6, k))
        return out


def events(m, ev):
    """0x6246, its keyboard part : key of the step, stick. Returns 1 if a key repeats."""
    m.sb(PREVIOUS, m.b(KEY))
    m.sw(0x4416, m.w(STICK_Y))
    m.sw(0x4414, m.w(STICK_P))
    m.sw(0x4418, m.w(STICK_R))
    m.sw(0xADB8, 0)
    m.sw(0xADB2, 0)
    m.sb(0x10B, 0)
    m.sb(KEY, m.b(KEY) | 0x80)
    if any(t == 5 for t, _ in ev) and not m.w(CURSOR_USED):
        for a in (STICK_R, STICK_P, STICK_Y):
            m.sw(a, 0)
    again = 0
    for t, k in ev:
        if t in (4, 6):
            again |= t == 6
            m.sw(0xEC, 0)
            m.sb(KEY, k)
            f.stick_keyboard(m)
    return int(again)


VIEWS = {0x3B: 0, 0x3C: 2, 0x3D: 1, 0x3E: 3}       # F1 front, F2 left, F3 right, F4 rear


def keys(m, ev, alt=False, ctrl=False):
    """0x6658, the keys that fly and shoot : stick, views F1-F4, + and -, Backspace (stop), Tab and keypad * (afterburner),
    Space (guns), Return (missile), G and W (next gun, next missile), Ctrl+E (ejection : eject.py), F5 F6 F7 F8 F9 (views.py). The others (targets, radio, screens of the cockpit,
    pause) : left out."""
    m.sb(0xA319, 1)
    m.sb(0xA318, 1)
    again = events(m, ev)
    f.rotations_player(m)
    k = m.b(KEY)
    new = not again and k != m.b(PREVIOUS)
    if k in VIEWS:
        m.sw(CURSOR_USED, 0)
        change_view(m, VIEWS[k])
    if k in (0x0C, 0x4A, 0x0D, 0x4E) and not alt and not ctrl:
        f.throttle(m, 1 if k in (0x0D, 0x4E) else -1)
    elif k == 0x0E:
        m.sl(SETPOINT, 0)
    elif k in (0x0F, 0x37) and m.w(W641E) != 0x33:
        f.afterburner_key(m)
    elif k == 0x39:
        weapons.trigger(m)
    elif k == 0x1C and new:
        weapons.missile_key(m)
    elif k in (0x22, 0x11) and new:
        weapons.weapon_key(m, k)
    elif k == 0x12 and new:                             # (0x675b : Ctrl+E, the ejection)
        import eject
        eject.key(m)
    elif k in (0x3F, 0x40, 0x41, 0x42, 0x43):           # (F5, F6, F7, F8, F9 : the views from outside, views.py)
        import views
        views.key(m, k, new)


# --- one step -----------------------------------------------------------------------------------------
def countdown(m, a):
    if m.w(a) > 0:
        m.sw(a, m.w(a) - 1)


def shields(m, i):
    """0x2fee8 : shields front and rear, + 1 every n steps (word + 0x20 of the class) ; slower when damaged."""
    n = m.b(0x468E)
    if i == 0 and n > 0 and m.w(STEPS) % (n + 1):
        return
    for k in (0, 2):
        now, most = 0x6680 + 4 * i + k, 0x6658 + 4 * i + k
        if m.w(now) > m.w(most):
            m.sw(now, m.w(most))
        if m.w(now) < m.w(most) and m.w(STEPS) % m.w(record(m, i) + 0x20) == 0:
            m.sw(now, m.w(now) + 1)


def energy(m, i):
    """0x2ffb4 : energy of the guns, up to 100 : + 1, + 2 with full shields, + 1 more below -5. (Cloaking : left out.)"""
    if i == 0 and m.b(0x468E) and random3(m, 0, 4) < m.b(0x468E):
        return
    a = 0x66F8 + 2 * i
    if m.w(a) >= 100:
        return
    full = m.w(0x6682 + 4 * i) + m.w(0x6680 + 4 * i) >= m.w(0x665A + 4 * i) + m.w(0x6658 + 4 * i)
    m.sw(a, min(100, m.w(a) + (2 if full else 1)))
    if m.w(a) < -5:
        m.sw(a, min(100, m.w(a) + 1))


def camera(m):
    """0x47a0e, the views from the cockpit : 0 front, 1 right, 2 left, 3 rear : axes, speed and position of object 67.
    (Views from outside : 13 the jump's, 5 chasing an object (F5, F9 ; the death's), 10 the death's, 8 the target (F7), 15 the wing (F6), 7 the missile (F8) ;
    the others left out : views.py.)"""
    if m.w(0x7D50):
        return
    k, view = 12 * CAM, m.w(VIEW)
    if view == 13:                                          # (0x47d99 : the jump's, beside the player, drifting to the left)
        m.svec(POS + k, add(m.vec(POS + k), times(m.vec(RIGHT + k), -0xA00)))
        m.svec(POS + k, add(m.vec(POS + k), m.vec(SPEED + k)))
        weapons.look_at(m, CAM, m.vec(POS))
        return
    if view == 5:                                           # (0x47a32 : chasing the player, the death's)
        import death
        death.chase(m)
        return
    if view == 7:                                           # (0x47ddc : the player's missile)
        import views
        views.missile_camera(m)
        return
    if view == 8:                                           # (0x47f2e : beside the player, at his target ; none : the front view)
        import views
        views.at_target(m)
        return
    if view == 15:                                          # (0x47f22 : the wing, 0x2b6c0(0))
        import views
        views.wing(m, False)
        return
    if view == 10:                                          # (0x48214 : behind the player, the death's)
        view = 3
    who = m.w(0xBA) if view == 0 else 0
    p = 12 * who
    assert 0 <= view <= 3
    if view in (0, 3):
        copy_frame(m, who, CAM)
        if view == 3:
            m.svec(RIGHT + k, neg(m.vec(RIGHT + k)))
            m.svec(FRONT + k, neg(m.vec(FRONT + k)))
    else:
        m.svec(RIGHT + k, m.vec(FRONT) if view == 2 else neg(m.vec(FRONT)))
        m.svec(TOP + k, m.vec(TOP))
        m.svec(FRONT + k, m.vec(RIGHT) if view == 1 else neg(m.vec(RIGHT)))
    m.svec(SPEED + k, m.vec(SPEED + p))
    m.svec(POS + k, m.vec(POS + p))


def step(m):
    """0x5b68. (B0 : the flight is over, 4 : the player is dead.) The 60 Hz clock (D130, the interrupt's in the original) : 4 ticks
    a step (the messages of the screens blink by it)."""
    m.sl(0xD130, (m.l(0xD130) + 4) & 0xFFFFFFFF)
    if MISSION:
        import mission
        mission.pending(m)
    weapons.lights(m)
    weapons.timers(m)
    if m.w(0xB0) == 0:
        weapons.objects(m)
        camera(m)
        sounds.director(m)
        m.sw(STEPS, m.w(STEPS) + 1)


# --- scenery ------------------------------------------------------------------------------------------
def dust(m, s, p, d, r, t):
    """0x48937 : grain s at p + d x front + r x right + t x top of the camera, + its position ; random speed, angle."""
    become_dust(m, s)
    for axis, n in ((FRONT, m16(d) << 8), (RIGHT, r), (TOP, t)):
        p = add(p, times(m.vec(axis + 12 * CAM), n))
    m.svec(POS + 12 * s, add(p, m.vec(POS + 12 * CAM)))
    m.svec(SPEED + 12 * s, random_vector(m, 2))
    a = random3(m, 0, 3)
    m.sw(ANGLE + 2 * s, a + (max(0, 1 - random3(m, 0, 3)) << 4))


def become_dust(m, s):
    """0x2bf7c(s, 0x2E) : born at this step, type 4."""
    m.sw(0xC432 + 2 * s, m.w(STEPS))
    m.sb(0x710C + s, 0)
    m.sw(W641E + 2 * s, 0x2E)
    m.sw(TYPE + 2 * s, 4)


def far(m, s, yaw_first):
    """Distant star s : front of the work frame turned by CDF4 (pitch) and CDF0 (yaw), at 0x3A98 ; random image."""
    k = 12 * WORK
    for yaw in (yaw_first, not yaw_first):
        a, g = (RIGHT, FAR_YAW) if yaw else (TOP, FAR_PITCH)
        u, v = rotate(m.t, m.w(g), m.vec(a + k), m.vec(FRONT + k), yaw)
        m.svec(a + k, u)
        m.svec(FRONT + k, v)
    m.svec(POS + 12 * s, times(m.vec(FRONT + k), 0x3A9800))
    m.sw(IMAGE + 2 * s, random3(m, 0, 5) + 0x20)


def scenery_start(m):
    """0x48a2c : all of it, when the view changes."""
    for s in range(SCENERY, FAR):
        d = random3(m, 0, 0x578)
        t = random_sign(m, d) << 8
        r = random_sign(m, d) << 8
        dust(m, s, m.vec(0x9391), d, r, t)
    for s in range(FAR, SCENERY_END):
        m.sw(TYPE + 2 * s, 2)
        m.sw(FAR_PITCH, random_sign(m, 45))
        m.sw(FAR_YAW, random_sign(m, 45))
        copy_frame(m, CAM, WORK)
        far(m, s, True)


def scenery(m):
    """0x48b27, each image : one hidden object at most is put back in front : a star on the side the ship turns to, a grain
    of dust ahead ; inside an area of asteroids or mines, the dust fades out (0x43819), then the area follows (0x439ae)."""
    import fields
    area = m.w(ASTEROIDS) != 0
    scenery_objects(m, area)
    if area and m.w(0x8FCB) == 0:
        fields.step(m)


def scenery_objects(m, area):
    import fields
    m.svec(REF_OLD, m.vec(REF))
    k = 12 * CAM
    base = add(times(m.vec(FRONT + k), 0xC800), times(m.vec(SPEED + k), 0x1400))
    m.svec(REF, base)
    rel = sub(base, m.vec(REF_OLD))
    for s in range(SCENERY, SCENERY_END):
        if m.w(SCREEN_X + 2 * s) != m16(HIDDEN):
            continue
        draw = random3(m, 0, 7)
        if not area:
            if m.w(TYPE + 2 * s) in (9, 0x15, 0):
                become_dust(m, s)
                draw = 0
        elif s < FAR:
            fields.dust_fades(m, s)
        t = m.w(TYPE + 2 * s)
        if t == 2 and draw == 0:
            pitch, yaw = m.w(PITCH), m.w(YAW)
            if pitch == 0 and yaw == 0:
                continue
            copy_frame(m, CAM, WORK)
            if pitch:
                m.sw(FAR_PITCH, -45 if pitch < 0 else 45)
                m.sw(FAR_YAW, random_sign(m, 45))
            if yaw and (pitch == 0 or random3(m, 0, 1)):
                m.sw(FAR_YAW, -45 if yaw < 0 else 45)
                m.sw(FAR_PITCH, random_sign(m, 45))
            far(m, s, False)
            return
        if t != 4 or draw >= 2:
            continue
        v = times(frame(m, m.vec(SPEED + k), CAM), 0xA00)
        if v[2] >= 0:
            d = 2 * random3(m, 0, (v[2] >> 8) & 0xFFFF) + 2 * m.w(NEAR)
            d += random3(m, 0, 0x15E)
        else:
            d = random3(m, 0, 0x28) + m.w(NEAR)
        d &= 0xFFFF
        sh = 8 if v[2] > 0 else 9
        if f.CAMPAIGN == 2:                             # (SO2 : (random(d & ~1) - d) / 2, the random number signed)
            r, t = (m16((m16(m.random(d & 0xFFFE)) - d) >> 1) for _ in range(2))
        else:
            r = random_sign(m, d >> 1)
            t = random_sign(m, d >> 1)
        dust(m, s, rel, d, s32((r << sh) + v[0]), s32((t << sh) + v[1]))
        return


WINDOWS = None                                              # the cockpit's views' windows (width, height, left, top), None : unchanged


def cockpit(m, n):
    """0x39b67(n) : the cockpit's picture n (4 : none, the views from outside) ; a talk ends (0x9a4c, 0x2ac6a). The picture : asked
    of the display ; B24 : the one there."""
    import radio
    if radio.talking(m):
        radio.talk_end(m)
    if m.b(0xB24) == n:                                     # (this picture there already : only the window BD34 drawn again, 0x5a69)
        return
    asked.append(("cockpit", n))
    m.sb(0xB24, 5 if n == 6 else n)                         # (6 : none, the whole screen's window, 0x1018d(5))
    if n in (4, 6):                                         # (0x1018e : the window of the views from outside, from 0B25 (320 x 128 at
        at = 0xB25 if n == 4 else 0xB35                     #  line 24) or 0B35 (the whole screen) ; the cockpit's : from its file)
        for k, a in enumerate((0xB16, 0xB18, 0xB1E, 0xB20)):
            m.sw(a, m.w(at + 2 * k))
        m.sw(0xB1A, (m.w(at) & 0xFFFF) >> 1)
        m.sw(0xB1C, (m.w(at + 2) & 0xFFFF) >> 1)
        m.sw(0xB22, at)
    elif n < 4 and WINDOWS:                                 # (a view of the cockpit : its window from the cockpit's file, given by the
        for a, v in zip((0xB16, 0xB18, 0xB1E, 0xB20), WINDOWS[n]):   #  tests : start_state.cockpit ; B22, a far place in it : not)
            m.sw(a, v)
        m.sw(0xB1A, (WINDOWS[n][0] & 0xFFFF) >> 1)
        m.sw(0xB1C, (WINDOWS[n][1] & 0xFFFF) >> 1)
    if n == 0:                                            # (the front cockpit : its screens drawn again, 0x9a31(0), 0x9a31(1),
        import instruments                                #  0xd428)
        m.sw(0x46C1, 0)
        m.sw(0x46C3, 0)
        instruments.screens(m)


def change_view(m, view, seen=0):
    """0x48451(view, seen) : nothing if it is already this one (view 5 again : the slow camera on or off, 938B) ; the object the
    views from outside look at (43C7) ; nearest distance = its radius, 10 at least (seen -1 : 10). (Image of the cockpit : asked of
    the display.) Views 0-3 (the cockpit's), 5 (chasing 43C7), 7 (the player's missile), 8 (beside the player at his target), 10 (the
    death's), 15 (the wing)."""
    if m16(m.w(0x8F1)) < 8:                                 # (0x8ded : nothing in the first 8 images of a flight)
        return
    if m.w(VIEW) == view:
        if view == 5:
            m.sw(0x938B, m16(1 - m.w(0x938B)))
        return
    if view <= 3 and m.b(0xB24) == view:                  # (its cockpit's picture already there : 0x39b67 not called)
        if m.w(VIEW) == -1:
            m.sw(VIEW, view)
        return
    if view == 7 and m.w(weapons.MISSILE) == -1:           # (the missile camera : a missile of the player)
        return
    if m.w(0x90C7) == 1:
        import jumps
        jumps.turret_off(m)
    m.sb(0x43C7, seen)
    m.sw(0x74A, 0)
    if view == 0:
        m.sw(0x9123, 0)
        for a in [weapons.LIGHTS + 6 * n for n in range(6)] + [0xB41E]:     # (0x39af0 : lights of the hits, flash : out)
            m.d[a:a + 6] = m.d[0x89A4:0x89AA]
        m.sw(0xB422, 8)
    m.sw(VIEW, view)
    m.sw(NEAR, 10 if seen == -1 else max(m.w(RADIUS + 2 * seen), 10))
    if view == 15:                                          # (0x2b6c0(1) : its cockpit's picture, the camera still)
        import views
        views.wing(m, True)
    else:
        cockpit(m, view if view <= 3 else 6 if view == 10 else 4)
    if view == 5:                                           # (0x48770)
        import death
        death.chase_start(m)
    if view == 8:                                           # (0x48890)
        copy_frame(m, 0, CAM)
        m.svec(SPEED + 12 * CAM, [0, 0, 0])
    if view == 7:                                           # (0x487f2)
        import views
        views.missile_start(m)
    camera(m)
    scenery_start(m)


# --- projection ---------------------------------------------------------------------------------------
def projection(m):
    """0xf857 : objects 0-66 in the frame of the camera : place on the screen from the centre of the view (or HIDDEN), depth,
    scale (8.8) ; then the view of the ships."""
    nav_cross(m)
    half = m.w(WIDTH) >> 1
    near = s32(m.w(NEAR) << 8)
    for i in range(NVIEW):
        k, t = 2 * i, m.w(TYPE + 2 * i)
        if t in (0, 7) or i == m.w(NAV):
            continue
        m.sw(DEPTH + k, 0)
        at = project(m, i, t, half, near)
        if at is None:
            m.sw(SCREEN_X + k, HIDDEN)
            continue
        v, c, d = at
        m.sw(DEPTH + k, 0xFFFE if d > 0xFFFE00 else d >> 8)
        m.sw(SCREEN_X + k, fdiv(fmul(half << 8, c[0]), c[2]) >> 8)
        m.sw(SCREEN_Y + k, fdiv(fmul(half << 8, c[1]), c[2]) >> 8)
        if t == 3:
            if m.w(SCALE + k) == 0xFF:
                angle_seen(m, i, v)
        elif t == 4:
            e = min(3, m16(fmul(0x900, fdiv(near, d)) >> 8))
            m.sw(IMAGE + k, (m.w(ANGLE + k) & 0x10) + (3 - e) * 4 + ((m.w(SPIN + k) + m.w(STEPS)) & 3))
        elif 11 <= t <= 14 and m.w(W641E + k) != 0x14:
            ship_view(m, i, v)


def nav_cross(m):
    """0xbb35 : object [441A] (type 3) on the navigation point aimed at, at a fixed depth ; only with screen 1 showing the
    navigation (46A6), not while the autopilot leaps (AE = 4), outside the flight (8FCB), in views other than 0 and 5, the
    point out of the system (0x93a1 : OUT, the mission's, None : never) : else taken away (0xbb1f) ; made again when they hold."""
    point = m.b(POINT) & 0xFF
    if (m.w(0x46A6 + 8 + 2 * m.b(0x46BF)) != 5 or m.w(0xAE) == 4 or m.w(0x8FCB) or m.w(VIEW) not in (0, 5)
            or (OUT is not None and OUT[point])):
        if m.w(NAV) != -1:
            weapons.remove(m, m.w(NAV))
        return
    if m.w(NAV) == -1:
        s = free_slot(m)
        m.sw(NAV, s)
        if s == -1:
            return
        k = 2 * s
        m.sw(TYPE + k, 3)
        m.sw(IMAGE + k, 3)
        m.sw(0x4880 + k, 0)
        m.sw(0x4C0E + k, 0x100)
        m.sl(0x4A24 + 4 * s, m.l(0xBD66))
        m.sb(OWNER + s, -1)
    i = m.w(NAV)
    m.sw(SCREEN_X + 2 * i, HIDDEN)
    m.sw(DEPTH + 2 * i, 0)
    v = sub(m.vec(POINTS + 26 * m16(m.b(POINT) | (0xFF00 if m.b(POINT) & 0x80 else 0))), m.vec(POS + 12 * CAM))
    d, near = s32(m.t.length(v)), s32(m.w(NEAR) << 8)
    c = frame(m, v, CAM)
    if near > d or near > c[2] or fdiv(c[2], d) < 0x94:
        return
    half = (m.w(WIDTH) >> 1) << 8
    m.sw(SCREEN_X + 2 * i, fdiv(fmul(half, c[0]), c[2]) >> 8)
    m.sw(SCREEN_Y + 2 * i, fdiv(fmul(half, c[1]), c[2]) >> 8)
    m.sw(DEPTH + 2 * i, 0x4A38)


def project(m, i, t, half, near):
    """Vector from the camera, the same in its frame, distance ; None : not drawn."""
    k = 2 * i
    if t == 1:
        return None
    if i < 10 and m.w(0x70A8 + k) == 1:                 # cloaked : seen during the first steps, by flashes
        n = m.w(0x70D0 + k)
        if n >= 0x14 or m.w(0xAB4 + 2 * n) == 1:
            return None
    v = m.vec(POS + 12 * i)
    if t not in (2, 3):
        v = sub(v, m.vec(POS + 12 * CAM))
    d = s32(m.t.length(v))
    if near > d or (t == 4 and d > 0x57800):
        return None
    c = frame(m, v, CAM)
    if near > c[2] or fdiv(c[2], d) < 0x94:
        return None
    r = s32(m.w(RADIUS + k) << 8)
    if r >= d:
        d = s32(r + 1)
    if t >= 5:
        e = m16(fmul(fdiv(s32(half << 16), s32(d - r)), m.w(SIZE + k) & 0xFFFF) >> 8)
        e = max(0, min(0x2000, e))
        m.sw(SCALE + k, e)
        if e <= 4:
            return None
    return v, c, d


def roll_seen(m, x, y):
    """Angle 0-359 of the direction (x, y)."""
    u = normalise(m.t, [x, y, 0])
    a = acos(m, u[1])
    return u[0], a


def angle_seen(m, i, v):
    """0xfc45 (nebulae, distant ships : type 3) : roll of the image."""
    _, az, el = spherical(m, neg(v))
    k = 12 * WORK
    for a, e in zip((RIGHT, TOP, FRONT), ((256, 0, 0), (0, 256, 0), (0, 0, 256))):      # (0xe6db)
        m.svec(a + k, e)
    for s in (PITCH, YAW, ROLL):
        m.sw(s + 2 * WORK, 0)
    f.turn(m, WORK, m16(-az), RIGHT, FRONT, True)
    f.turn(m, WORK, m16(-el), TOP, FRONT, False)
    top = m.vec(TOP + 12 * CAM)
    x, a = roll_seen(m, dot(top, m.vec(RIGHT + k)), dot(top, m.vec(TOP + k)))
    a = a - int(a / 360) * 360
    m.sw(ANGLE + 2 * i, 360 - a if x >= 0 else a)
    m.sw(SCALE + 2 * i, 0xFF)


def so2_views():
    """SO2's fourth part of the views' images (3Eh bytes after VIEW_IMAGE's three, SO2's 0x117e : SHIP.V48's ; their mirrors
    there : 0) : SO2.EXE's own data, not in WC2's layout."""
    global SO2_VIEWS
    if SO2_VIEWS is None:
        import somap
        SO2_VIEWS = (somap.ROOT / "orig/gog/SO2.EXE").read_bytes()[0x1A00 + somap.DGROUPS["SO2.EXE"] + 0x117E:][:0x3E]
    return SO2_VIEWS


SO2_VIEWS = None


def ship_view(m, i, v):
    """0xfd0a : elevation band and direction of the camera seen from the ship, by 30 degrees -> one of 62 views ; its image
    and its mirrors (tables 10B6, 1170 ; + 0x3E for the missiles, + 0x7C for the big ships), its roll (tables B47C,
    B764). Types 13, 14 : one image in memory, asked of the display when it changes."""
    a, b, c = (m.vec(AXES + 12 * j) for j in range(3))
    _, az, el = spherical(m, neg(v))
    a, c = rotate(m.t, m16(-az), a, c, yaw=True)
    b, c = rotate(m.t, m16(-el), b, c)
    c = normalise(m.t, c)
    w = frame(m, c, i)
    top = frame(m, m.vec(TOP + 12 * CAM), i)
    _, az, el = spherical(m, w)
    band = int(el / 30) + 3
    r = el - int(el / 30) * 30
    band = min(band + 1, 6) if r > 15 else max(band - 1, 0) if r < -15 else band
    way = (12 - int(az / 30)) % 12
    r = az - int(az / 30) * 30
    way = (way + 11) % 12 if r > 15 else (way + 1) % 12 if r < -15 else way
    n = 0 if band == 0 else 0x3D if band == 6 else (band - 1) * 12 + way + 1
    x, g = roll_seen(m, dot(top, m.vec(VIEW_A + 12 * n)), dot(top, m.vec(VIEW_B + 12 * n)))
    if x >= 0:
        g = 360 - g
    t = m.w(TYPE + 2 * i)
    w641e = m.w(W641E + 2 * i)
    kind = m.w(record(m, i) + 0x16) if t >= 12 else w641e   # (a ship : its file's number)
    so2 = f.CAMPAIGN == 2 and kind in (0x30, 0x31)          # (SO2's files SHIP.V48 : its own views, V49 : no turn)
    if t == 11 or (t < 12 and w641e == 12):
        n += 0x3E
    elif t == 14:
        n += 0x7C
        if so2 and kind == 0x30:
            n += 0x3E
    img = m.b(VIEW_IMAGE + n) if n < 0xBA else so2_views()[n - 0xBA]
    if img == 0 and not so2:
        g += 90
    if so2:
        if kind == 0x30 and img == 0x3D:
            g += 90
    elif img == 0x24 and t != 11:
        g -= 90
    m.sw(MIRROR + 2 * i, (m.b(VIEW_MIRROR + n) if n < 0xBA else 0) << 4)
    m.sw(ANGLE + 2 * i, g % 360)
    if w641e == 0x33 or t >= 13 or (m.w(0x440C) and t == 12):
        if m.w(LOADED + 2 * i) != img:
            m.sw(IMAGE + 2 * i, 0)
            m.sw(LOADED + 2 * i, img)
            asked.append(("image", i, img))
            if m.w(0xBD34) and m.w(POINTER + 4 * i + 2) & 0xC000 != 0xC000:     # (0x1721a : not in the expanded memory -> 0x5a47 :
                import radio                                                   #  a talk ends)
                if radio.talking(m):
                    radio.talk_end(m)
    else:
        m.sw(IMAGE + 2 * i, img)


def order(m):
    """0x101e1 : objects to draw, from the farthest ; equal depths : the lowest number first."""
    out = []
    left = [i for i in range(f.NOBJ) if m.w(DEPTH + 2 * i)]
    for i in sorted(left, key=lambda i: -(m.w(DEPTH + 2 * i) & 0xFFFF)):
        t = m.w(TYPE + 2 * i)
        if t and (t <= 4 or m.w(SCALE + 2 * i) > 4):
            out.append(i)
    return out


# --- engine flames ------------------------------------------------------------------------------------
def free_slot(m):
    """0xf1f9 : first free object, -1 if none."""
    for i in range(10, NVIEW):
        if m.w(TYPE + 2 * i) == 0:
            m.sw(SCREEN_X + 2 * i, HIDDEN)
            return i
    return -1


def flames(m):
    """0x2fa32, each image : the flames of the ships seen, engines on : a table per image of the ship, 6 words per flame :
    length (0-3), size, depth, angle, place ; -1 : end."""
    for i in range(10):
        k = 2 * i
        t = m.w(TYPE + k)
        if (t < 11 or m.l(SETPOINT + 4 * i) == 0 or m.w(W641E + k) == 0x14 or m.w(STATE + k) in (5, 9)
                or m.w(0x70A8 + k) == 1 or (i == 0 and m.w(0x7D52)) or m.w(SCREEN_X + k) == m16(HIDDEN)):
            continue
        table = flame_table(m, m.b(CLASS + i))
        if not table:
            continue
        big = t >= 13 or m.w(W641E + k) == 0x33 or (m.w(0x440C) and t == 12)
        p = table[m.w((LOADED if big else IMAGE) + k)] >> 1
        if p < 0:
            continue
        while table[p] != -1:
            s = free_slot(m)
            if s < 0:
                return
            weapons.create(m, s, FLAME, i)
            long, size, depth, angle, x, y = table[p:p + 6]
            p += 6
            size += random3(m, 0x10, 0x30) if t >= 13 else random3(m, 0, 0x20)
            if m.b(DRAW + i) == 0:
                size -= 0x20
            if m.w(MIRROR + k) & 0x10:                      # (0x2f9e0)
                angle = m16(180 - angle)
            if m.w(MIRROR + k) & 0x20:
                angle = m16(-angle)
            q = 2 * s
            m.sw(SIZE + q, size)
            m.sw(DEPTH + q, depth)
            m.sw(ANGLE + q, m16(angle + m.w(ANGLE + k)) % 360)
            m.sw(MIRROR + q, 0)
            m.sw(SCREEN_X + q, x)
            m.sw(SCREEN_Y + q, y)
            m.sw(IMAGE + q, 3 * long + random3(m, 0, 2) if m.w(STATE + k) == 1 else 2 * long + 12 + random3(m, 0, 1))


def place_attached(m):
    """0x2fc65, each image, after the flames : place, depth, scale of the objects attached to another."""
    for s in range(10, NVIEW):
        q = 2 * s
        if m.w(TYPE + q) != 7:
            continue
        i, what = 2 * m.b(OWNER + s), m.w(W641E + q)
        if what in (0x3E, 0x3F):                            # (in front of, behind its owner)
            m.sw(DEPTH + q, m.w(DEPTH + i) + (100 if what == 0x3F else -100))
            m.sw(SCREEN_X + q, m.w(SCREEN_X + i))
            m.sw(SCREEN_Y + q, m.w(SCREEN_Y + i))
        elif what in (0xC, FLAME):
            a, scale = m.w(ANGLE + i), m.w(SCALE + i) & 0xFFFF
            m.sw(DEPTH + q, m.w(DEPTH + q) + m.w(DEPTH + i))
            x, y = s32(m.w(SCREEN_X + q) * scale), s32(m.w(SCREEN_Y + q) * scale)
            x = s32(-x) if m.w(MIRROR + i) & 0x10 else x
            y = s32(-y) if m.w(MIRROR + i) & 0x20 else y
            c, d = m.t.cos(a), m.t.sin(a)
            m.sw(SCREEN_X + q, (s32(fmul(x, c) - fmul(y, d)) >> 8) + m.w(SCREEN_X + i))
            m.sw(SCREEN_Y + q, (s32(fmul(y, c) + fmul(x, d)) >> 8) + m.w(SCREEN_Y + i))
        m.sw(SCALE + q, s32((m.w(SIZE + q) & 0xFFFF) * (m.w(SCALE + i) & 0xFFFF)) >> 8)


def image(m):
    """What 0x7031 computes before drawing (a step = an image)."""
    weapons.flash(m)
    m.sw(0xB2, m.w(0xB4))
    m.sw(0x43C5, m.w(0x43C5) + 1)
    projection(m)
    scenery(m)
    flames(m)
    place_attached(m)


import sounds                                               # noqa : E402 (they use the functions above)
import weapons                                              # noqa : E402 (it uses the functions above)
