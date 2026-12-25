#!/usr/bin/env python3
# Model of the motion of the flight of WC2.EXE (docs/analysis.md, "Flight model") : 24.8 fixed point to the bit (fmul,
# fdiv, length), rotations, re-orthonormalisation of the axes, speed and position of an object, commands of the player,
# actuator of the AI. Reference for the 68030 ; checked against the original code (tools-py/wc/test_flight.py).
# Addresses in comments : offsets in WC2.EXE ; data : the data segment (DGROUP), copied in a Mem. Started from WC1's
# model : the primitives and their tables are the same to the byte, the functions of the objects are not.
import struct

M = 0xFFFFFFFF


def s32(x):
    x &= M
    return x - (1 << 32) if x & 0x80000000 else x


def fmul(a, b):
    """(a x b) >> 8 on the absolute values (64-bit product, 32 bits kept), sign put back :
    truncation towards 0 (0x10442)."""
    r = ((abs(a) & M) * (abs(b) & M) >> 8) & M
    return s32(-r if (a < 0) != (b < 0) else r)


def fdiv(a, b):
    """(a x 256) / b on the absolute values, long division of the original (0x103b4) : 32 turns
    (leading zeros skipped), then 8 turns where the bit leaving the quotient does not enter the remainder ;
    sign put back."""
    q, d, r = abs(a) & M, abs(b) & M, 0
    n = 32
    while True:                         # leading zeros
        c = q >> 31
        q = (q << 1) & M
        if c:
            break
        n -= 1
        if n == 0:
            q = 0
            break
    if n:
        while True:
            r = ((r << 1) | c) & M
            if r >= d:
                r -= d
                q |= 1
            n -= 1
            if n == 0:
                break
            c = q >> 31
            q = (q << 1) & M
        for _ in range(8):
            q = (q << 1) & M
            r = (r << 1) & M
            if r >= d:
                r -= d
                q |= 1
    return s32(-q if (a < 0) != (b < 0) else q)


class Tables:
    """Tables of the data segment (bytes of the DGROUP)."""

    def __init__(self, dgroup):
        self.d = bytes(dgroup)

    @classmethod
    def from_exe(cls, exe):
        """Initial data of the data segment in WC2.EXE (file 0x1A00 + 0x19760) : the
        tables of the motion are there (identical during the game ; classes : acceleration)."""
        d = exe[0x1B160:0x1B160 + 0x10000]
        return cls(d + bytes(0x10000 - len(d)))

    def word(self, a):
        return struct.unpack_from("<H", self.d, a)[0]

    def byte(self, a):
        return self.d[a]

    def cos(self, angle):
        """0x1050d / 0x104b1 : table of 91 cosines (DGROUP:0BD4, 256 = 1), angle in degrees."""
        a = angle % 360 if angle < 0 else angle
        t = lambda k: struct.unpack_from("<h", self.d, 0x0BD4 + 2 * k)[0]
        if a < 90:
            return t(a)
        if a < 180:
            return -t(180 - a)
        if a < 270:
            return -t(a - 180)
        return t(360 - a)

    def sin(self, angle):
        a = angle + 360 if angle < 0 else angle
        t = lambda k: struct.unpack_from("<h", self.d, 0x0BD4 + 2 * k)[0]
        if a < 90:
            return t(90 - a)
        if a < 180:
            return t(a - 90)
        if a < 270:
            return -t(270 - a)
        return -t(a - 270)

    def factor(self, A, B):
        """Hypotenuse : factor f (8.8) such that hyp(A, B) ~ A x f >> 8 (0x106ee) : ratio B/A
        in 8.8 by a 16-bit division, then the closest of the keys of a binary tree
        (keys DGROUP:0F4A, links 0E96 / 0E97, factors 0FFE)."""
        cl = 8
        if A >> 16:
            while A >> 16:
                A >>= 1
                B >>= 1
            while B >> 16:
                A >>= 1
                B >>= 1
            A >>= cl
        elif A == 0:
            return self.word(0x10B0)
        elif B >> 16:
            while B >> 16:
                A >>= 1
                B >>= 1
            A >>= cl
        else:
            while not (B & 0x8000) and cl:
                B = (B << 1) & 0xFFFF
                cl -= 1
            A >>= cl
        if A == 0:
            return self.word(0x10B0)
        q = (B // A) & 0xFFFF
        best_node = 0x2A
        d = (q - self.word(0x0FA2)) & 0xFFFF
        if q < self.word(0x0FA2):
            c = self.byte(0x0E96 + 0x54)
            d = (-d) & 0xFFFF
        else:
            c = self.byte(0x0E97 + 0x54)
        best = d
        while c != 0xFF:
            k = self.word(0x0F4A + 2 * c)
            e = (q - k) & 0xFFFF
            if q < k:
                next = self.byte(0x0E96 + 2 * c)
                e = (-e) & 0xFFFF
            else:
                next = self.byte(0x0E97 + 2 * c)
            if e < best:
                best = e
                best_node = c
            c = next
        return self.word(0x0FFE + 2 * best_node)

    def length(self, v):
        """0x107bd : approximate length, successive hypotenuses from the largest component
        (x max : z then y ; y max : x then z ; z max : x then y)."""
        x, y, z = (abs(c) & M for c in v)
        if x > y:
            order = (z, x, y) if z > x else (x, z, y)
        else:
            order = (z, x, y) if z > y else (y, x, z)
        m, b1, b2 = order
        h = (self.factor(m, b1) * m >> 8) & M
        return (self.factor(h, b2) * h >> 8) & M


# --- vectors (resident) -----------------------------------------------------------------------------------
def dot(a, b):                     # 0xdff2
    return s32(fmul(a[0], b[0]) + fmul(a[1], b[1]) + fmul(a[2], b[2]))


def cross(a, b):                    # 0xe08d
    return [s32(fmul(a[1], b[2]) - fmul(a[2], b[1])), s32(fmul(a[2], b[0]) - fmul(a[0], b[2])),
            s32(fmul(a[0], b[1]) - fmul(a[1], b[0]))]


def normalise(t, v):                   # 0xe14e
    n = s32(t.length(v))
    if n == 0:
        return list(v)
    return [fdiv(c, n) for c in v]


def rotate(t, angle, a, b, yaw=False):
    """0xe240 (pitch : top, front), 0xe552 (roll : right, top) ; 0xe3c9 (yaw :
    right, front, signs reversed)."""
    c, s = t.cos(angle), t.sin(angle)
    a2, b2 = [], []
    for k in range(3):
        if yaw:
            a2.append(s32(fmul(a[k], c) + fmul(b[k], s)))
            b2.append(s32(fmul(b[k], c) - fmul(a[k], s)))
        else:
            a2.append(s32(fmul(a[k], c) - fmul(b[k], s)))
            b2.append(s32(fmul(a[k], s) + fmul(b[k], c)))
    return a2, b2


def reorthonormalise(t, right, top, front):      # 0xe836
    right = cross(top, front)
    top = cross(front, right)
    return normalise(t, right), normalise(t, top), normalise(t, front)


# --- state : the data segment -------------------------------------------------------------------------
NOBJ = 70                   # arrays per object (vectors 0x348 bytes apart)
# words (2 x i)
TYPE, STATE, TIMER, SIDE, FLAGS, VMAX = 0x64AA, 0x6752, 0x670C, 0x672A, 0x7044, 0x7030
PITCH, YAW, ROLL = 0x60D6, 0x6162, 0x61EE
AIM_PITCH, AIM_YAW, AIM_ROLL = 0x661C, 0x6630, 0x6644
SPIN, HELD, SKILL, W641E = 0x5D8E, 0x6FFE, 0x6E6E, 0x641E
CLASS, DRAW = 0x4B3C, 0x67A2                           # bytes (i)
FUEL, SETPOINT = 0x677A, 0x5FBE                         # longs (4 x i)
POS, SPEED, RIGHT, TOP, FRONT = 0x56FE, 0x5A46, 0x4D26, 0x506E, 0x53B6      # vectors (12 x i)
ACC = 0x469A                                            # speed step of the player (vector)
STICK_P, STICK_Y, STICK_R = 0x440E, 0x4410, 0x4412
KEY, PREVIOUS, SHIFTS = 0x43C0, 0x43C1, 0xD148
CURSOR_USED = 0xDC
DAMAGE = 0x468D                                         # bytes : damage of the player's systems
RANDOM, RANDOM3 = 0x0B12, 0xA904
CAMPAIGN = 0                                            # the executable modelled : 0 WC2.EXE, 1 SO1.EXE, 2 SO2.EXE (SO1's changes in SO2 too ; docs/analysis.md)
CLASSES, RECORD = 0x14BC, 0xF3                          # records of the classes
C_SPEED, C_ACC, C_YAW, C_PITCH, C_ROLL = 0x2A, 0x32, 0x36, 0x38, 0x3A


def m16(x):
    return ((x + 0x8000) & 0xFFFF) - 0x8000


def div16(a, b):
    """idiv : division towards 0."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


class Mem:
    """Copy of the data segment (little-endian) ; signed bytes, words, longs, vectors."""

    def __init__(self, d, tables=None):
        self.d = bytearray(d)
        self.t = tables or Tables(d)
        self.music = []                                     # pieces asked for (sounds.music)
        self.speech = []                                    # (pilot, message) said by speech (radio.say)
        self.line_text = None                               # the message line's text (radio.line), the face's
        self.face_frames = []                               #  frames drawn at this image (radio.face)
        self.weapons_again = False                          # the weapons screen to draw again (radio.blank)
        self.sounds = []                                    # calls of the sound driver : play, stop

    def b(self, a):
        return struct.unpack_from("<b", self.d, a)[0]

    def w(self, a):
        return struct.unpack_from("<h", self.d, a)[0]

    def l(self, a):
        return struct.unpack_from("<i", self.d, a)[0]

    def vec(self, a):
        return list(struct.unpack_from("<3i", self.d, a))

    def sb(self, a, v):
        self.d[a] = v & 0xFF

    def sw(self, a, v):
        struct.pack_into("<H", self.d, a, v & 0xFFFF)

    def sl(self, a, v):
        struct.pack_into("<I", self.d, a, v & M)

    def svec(self, a, v):
        struct.pack_into("<3I", self.d, a, *[c & M for c in v])

    def random(self, n):
        """0x1014c : number from 0 to n ; state 0B12 (high word), 0B14 (low word)."""
        v, e = random((self.w(RANDOM) & 0xFFFF) << 16 | self.w(RANDOM + 2) & 0xFFFF, n & 0xFFFF)
        self.sw(RANDOM, e >> 16)
        self.sw(RANDOM + 2, e)
        return v


# --- an object ----------------------------------------------------------------------------------------
def record(m, i):
    """Record of the class of object i (the class is a signed byte)."""
    return (CLASSES + RECORD * m.b(CLASS + i)) & 0xFFFF


def rotations(m, i):
    """0x49606 : pitch, yaw, roll ; each non-zero rotation is applied (0xe91f, 0xe950, 0xe981 : then
    re-orthonormalisation 0xe836), then its speed brought from 1 towards 0 (0xf81b)."""
    for speed, a, b, yaw in ((PITCH, TOP, FRONT, False), (YAW, RIGHT, FRONT, True), (ROLL, RIGHT, TOP, False)):
        v = m.w(speed + 2 * i)
        if v == 0:
            continue
        turn(m, i, v, a, b, yaw)
        m.sw(speed + 2 * i, v + 1 if v < 0 else v - 1)


def turn(m, i, angle, a, b, yaw):
    k = 12 * i
    u, v = rotate(m.t, angle, m.vec(a + k), m.vec(b + k), yaw)
    m.svec(a + k, u)
    m.svec(b + k, v)
    for at, v in zip((RIGHT, TOP, FRONT), reorthonormalise(m.t, m.vec(RIGHT + k), m.vec(TOP + k), m.vec(FRONT + k))):
        m.svec(at + k, v)


def difficulty(m):
    """0x2bb5b : strength of the enemies, in percent (1 to 200) : table 4338 (8 bytes per series AE00, a word per
    mission ADA0) x word C52C / 5."""
    v = m.w((0x4338 + 8 * m.w(0xAE00) + 2 * m.w(0xADA0)) & 0xFFFF)
    v = div16(m16(v * m.w(0xC52C)), 5) or 1
    return min(v, 200)


def scaled(m, i):
    """The difficulty applies to the fighters (type 12) of another side than the player's."""
    return m.w(SIDE + 2 * i) != m.w(SIDE) and m.w(TYPE + 2 * i) == 12


def ace(m, i):
    """Third more speed and acceleration : skill 5, side 1."""
    return m.w(SKILL + 2 * i) == 5 and m.w(SIDE + 2 * i) == 1


def percent(m, hi):
    return min(max(difficulty(m), 80), hi)


def speed_max(m, i):
    """0xd778 : speed of the class (+0x2A), x difficulty (80 to 150 %) for an enemy fighter, + a third for an ace."""
    v = m.w(record(m, i) + C_SPEED)
    if scaled(m, i):
        v = m16(div16(m16(v * percent(m, 150)), 100))
    return m16(v + div16(v, 3)) if ace(m, i) else v


def acceleration(m, i):
    """0xd8cd : the same on the acceleration (+0x32, long)."""
    a = m.l(record(m, i) + C_ACC)
    if scaled(m, i):
        a = fdiv(fmul(a, percent(m, 150) << 8), 0x6400)
    return s32(a + div16(a, 3)) if ace(m, i) else a


def flag(m, i, f):
    return m.w(FLAGS + 2 * i) & f                       # 0x40397


def set_state(m, i, s):
    """0x40d6e : a state >= 7 only gives way to a higher one ; 8 (spin) with the flag 1 : -1."""
    a = STATE + 2 * i
    if m.w(a) < 7 or m.w(a) < s:
        m.sw(a, s)
    if m.w(a) == 8 and flag(m, i, 1):
        m.sw(a, -1)


def change_setpoint(m, i, delta):
    """0x2c7f5 : setpoint += delta, bounded by the maximum speed (7030, << 8) then by 0."""
    v = s32(m.l(SETPOINT + 4 * i) + delta)
    m.sl(SETPOINT + 4 * i, max(min(v, m.w(VMAX + 2 * i) << 8), 0))


def setpoint_towards(m, i, v):
    """0x2c87a : setpoint towards v by at most the acceleration (doubled with the flag 1) ; only the low word of the gap
    is compared (a trait of the original, kept)."""
    a = acceleration(m, i)
    if flag(m, i, 1):
        a = s32(a * 2)
    d = s32(v - m.l(SETPOINT + 4 * i))
    if m16(abs(m16(d))) > a:
        d = fmul((d > 0) * 256 - (d < 0) * 256, a)
    change_setpoint(m, i, d)


def burn(m, i, n):
    """0xd870 : fuel - n. (The test of the empty tank that follows looks at an address, never zero : no effect.)"""
    m.sl(FUEL + 4 * i, m.l(FUEL + 4 * i) - n)


def motion(m, i):
    """0x49691. Ship (type >= 11) : state 5 (drift, 1 chance in 10 of ending), 6 (braking) ; state < 5 and word 6FFE
    != 1 : aimed speed (state 1, afterburner : front x (2 x speed + 40) ; 3 : zero ; else front x setpoint), speed step
    bounded by the acceleration and the angle. Then position += speed for every object."""
    k, st = 12 * i, STATE + 2 * i
    if m.w(TYPE + 2 * i) >= 11:
        if m.w(st) == 5:
            m.sb(DRAW + i, 0)
            if m.random(100) < 10:
                set_state(m, i, -1)
        elif m.w(st) == 6:
            setpoint_towards(m, i, 0)
            v = normalise(m.t, m.vec(SPEED + k))
            c = m.l(SETPOINT + 4 * i)
            m.svec(SPEED + k, [fmul(x, c) for x in v])
            if c == 0:
                set_state(m, i, -1)
        if m.w(st) < 5 and m.w(HELD + 2 * i) != 1:
            drive(m, i)
    m.svec(POS + k, [p + v for p, v in zip(m.vec(POS + k), m.vec(SPEED + k))])


def drive(m, i):
    k, st = 12 * i, STATE + 2 * i
    front, aim, acc = m.vec(FRONT + k), None, [0, 0, 0]
    if m.w(st) in (1, 3):
        m.sw(TIMER + 2 * i, m.w(TIMER + 2 * i) - 1)
        if m.w(TIMER + 2 * i) == 0:
            if m.w(st) == 1 and i == 0:
                stop(m, m.l(AFTERBURNER_SOUND), 0)
                m.sl(AFTERBURNER_SOUND, 0)
            m.sw(st, -1)
        elif m.w(st) == 1:
            v = m16(m16(m.w(record(m, i) + C_SPEED) * 2) + 0x28) << 8
            aim = [fmul(c, v) for c in front]
            burn(m, i, 200)
            m.sb(DRAW + i, 3)
        else:
            aim = [0, 0, 0]
            burn(m, i, 140)
    if aim is None:
        aim = [fmul(c, m.l(SETPOINT + 4 * i)) for c in front]
    d = [s32(a - v) for a, v in zip(aim, m.vec(SPEED + k))]
    n = s32(m.t.length(d))
    if n > 0:
        a = acceleration(m, i)
        if flag(m, i, 1) and a < 0x500:
            a = 0x500
        if m.w(st) in (1, 3):
            a = s32(a << 1)
        a = fmul(a, s32(fdiv(dot(d, front), n) + 0x200)) >> 1
        r = min(fdiv(a, n), 0x100)
        acc = [fmul(c, r) for c in d]
        if m.w(st) != 1:
            m.sb(DRAW + i, 2)
    m.svec(SPEED + k, [a + v for a, v in zip(acc, m.vec(SPEED + k))])
    if i == 0:
        m.svec(ACC, acc)


def afterburner(m, i, n):
    """0x2f945 : word 641E != 0x33 and |speed| < 5 x maximum speed : state 1, timer n (0 if the state did not take)."""
    if m.w(W641E + 2 * i) == 0x33:
        return
    if s32(m.t.length(m.vec(SPEED + 12 * i))) < s32(5 * (speed_max(m, i) << 8)):
        set_state(m, i, 1)
        m.sw(TIMER + 2 * i, n if m.w(STATE + 2 * i) == 1 else 0)


# --- commands of the player ---------------------------------------------------------------------------
def rotations_player(m):
    """0x6169 : rotation speeds from the stick (-9..9) and the maxima of the class (degrees per step) : pitch = maximum x
    stick / 8 ; yaw, roll : the opposite. State 8 (spin), word 5D8E = -1 : end when the three maxima exceed the speeds,
    else the stick brakes."""
    rec = record(m, 0)
    if m.w(STATE) == 8:
        if m.w(SPIN) != -1:
            return
        if m.w(rec + C_YAW) > m.w(YAW) and m.w(rec + C_PITCH) > m.w(PITCH) and m.w(rec + C_ROLL) > m.w(ROLL):
            m.sw(STATE, -1)
            return
        m.sw(YAW, m.w(YAW) - m.w(STICK_Y))
        m.sw(PITCH, m.w(PITCH) - m.w(STICK_P))
        return
    m.sw(PITCH, div16(m16(m.w(rec + C_PITCH) * m.w(STICK_P)), 8))
    m.sw(YAW, div16(m16(-m16(m.w(rec + C_YAW) * m.w(STICK_Y))), 8))
    m.sw(ROLL, div16(m16(-m16(m.w(rec + C_ROLL) * m.w(STICK_R))), 8))


# key (PC code) -> axes of the stick : (axis, +1 / -1) ; keypad 7 9 1 3 : two keys
_DIAG = {0x47: (0x48, 0x4B), 0x49: (0x48, 0x4D), 0x4F: (0x50, 0x4B), 0x51: (0x50, 0x4D)}
_AXES = {0x48: (STICK_P, 1), 0x50: (STICK_P, -1), 0x4D: (STICK_Y, 1), 0x4B: (STICK_Y, -1),
         0x34: (STICK_R, 1), 0x53: (STICK_R, 1), 0x33: (STICK_R, -1), 0x52: (STICK_R, -1)}


def centre_cursor(m):
    """0x12e0b on the centre of the view (BD38) : cursor CFDE and the copy pointed to by A328."""
    for k in (0, 2):
        v = div16(m16(m.w(0xBD38 + k) + m.w(0xBD3C + k)), 2)
        m.sw(0xCFDE + k, v)
        m.sw((m.w(0xA328) & 0xFFFF) + k, v)


def stick_keyboard(m):
    """0x5e67 : an axis : opposite direction -> 0 ; Shift (D148 & 0xC0) -> 9 ; below 9 : +1 ; at 9 : +1 if the previous
    key is released (bit 7), else -1 (the same in negative). Keypad 5 : centre (the cursor too, 0x12e0b)."""
    k = m.b(KEY)
    for c in _DIAG.get(k, (k,)):
        if c == 0x4C:
            centre_cursor(m)
            for a in (STICK_R, STICK_P, STICK_Y):
                m.sw(a, 0)
            continue
        if c not in _AXES:
            continue
        axis, way = _AXES[c]
        m.sw(CURSOR_USED, 0)
        v = m16(m.w(axis) * way)
        if v < 0:
            v = 0
        else:
            if m.w(SHIFTS) & 0xC0:
                v = 9
            v += 1 if v < 9 or m.b(PREVIOUS) < 0 else -1
        m.sw(axis, v * way)


def stick_mouse(m, x, y):
    """Mouse branch of 0x6246 : cursor (x, y) -> notches : gap from the centre of the view (rectangle BD38), thresholds
    00EE (x), 00FA (y), +-8 at 4 pixels from the edges, bounded to +-8."""
    x0, y0, x1, y1 = (m.w(0xBD38 + 2 * k) for k in range(4))

    def notch(gap, table):
        n = 0
        while m.w(table + 2 * n) <= abs(gap):
            n += 1
        return -n if gap < 0 else n
    sx = notch(m16(x - div16(m16(x1 - x0), 2) + 1), 0xEE)
    sy = notch(m16(y - div16(m16(y1 - y0), 2)), 0xFA)
    sx = 8 if x + 4 >= x1 else -8 if x - 4 <= x0 else sx
    sy = 8 if y + 4 >= y1 else -8 if y - 4 <= y0 else sy
    return max(-8, min(8, sx)), max(-8, min(8, sy))


def damaged(m, k):
    """0x9b97 : does the damaged system k fail at this step ? (damage squared > random from 0 to 15)"""
    return random3(m, 0, 15) < m.b(DAMAGE + k) ** 2


def random3(m, lo, hi):
    """0x16ac7 : from lo to hi, other generator (0x16aaa, state A904) : e = 3 e + (low word << 16) ; its high word.
    Bounds without sign, either way round."""
    lo, hi = sorted((lo & 0xFFFF, hi & 0xFFFF))
    e = m.l(RANDOM3) & M
    e = (3 * e + ((e & 0xFFFF) << 16)) & M
    m.sl(RANDOM3, e)
    return m16(((e >> 16) % (hi - lo + 1) if hi - lo < 0xFFFF else 0) + lo)


# --- sounds : what is asked of the sound driver (music.py) ----------------------------------------------
SOUND_ON, AFTERBURNER_SOUND, ALARM, LAUNCHES = 0x70E, 0xC41A, 0xB17C, 0xAE4E
EFFECTS = 0x540                                             # records of the effects, 8 bytes each
HANDLE = 0xA54C                                             # (what play returns : the driver's slot ; here always the first)


def play(m, record, pan=0x40, ident=1, prio=1, volume=0x7F, flags=0):
    """0x8548 -> 0x13f4d : a sound effect ; its handle (0 : none)."""
    if m.w(SOUND_ON) == 0:
        return 0
    m.sounds.append((record, flags, volume, pan, ident, prio & 0xFFFF))
    return HANDLE


def stop(m, handle, ident):
    """0x8577 -> 0x14324."""
    if handle:
        m.sounds.append(("stop", ident))


def play_at(m, n, i, prio):
    """0x8595 : effect n where object i is : volume with the distance, pan with the side. (The original keeps the handle, AE58 : never read.)"""
    if m.w(SOUND_ON) == 0:
        return
    v = [s32(a - b) for a, b in zip(m.vec(POS + 12 * i), m.vec(POS + 12 * 67))]
    volume = max(0, m16(0x7F - (idiv32(m.t.length(v), 500) >> 8)))
    if volume < 10:
        return
    if n == 8:                                              # (guns : two voices in turn)
        ident = 0x40 + (m.w(LAUNCHES) & 1)
        m.sw(LAUNCHES, m.w(LAUNCHES) + 1)
    else:
        ident = i
    pan = m16(0x40 - (s32(dot(normalise(m.t, v), m.vec(RIGHT + 12 * 67)) << 6) >> 8))
    play(m, EFFECTS + 8 * n, pan, ident, prio, volume)


def idiv32(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def throttle(m, n):
    """0x300c7 : setpoint of the player + n (x 256) ; n - 2 if the engine fails."""
    if damaged(m, 0):
        n -= 2
        if m.w(0x43C3) % 3 == 0:
            play(m, 0x558)
    change_setpoint(m, 0, m16(n) << 8)


def mouse(m, buttons, x, y):
    """Mouse branch of 0x6246, whole : without button, yaw and pitch ; right button (not during the afterburner) : roll,
    and the setpoint by - notch y / 2."""
    if m.w(CURSOR_USED) == 0:
        centre_cursor(m)
        m.sw(CURSOR_USED, 1)
        m.sw(0xD0FF, 2)
    m.sw(0xD0F0, x)
    m.sw(0xD0F2, y)
    sx, sy = stick_mouse(m, x, y)
    if buttons & 2 and m.w(STATE) != 1:
        m.sw(0xEC, 1)
        m.sw(0x10C, sx)
        m.sw(STICK_R, sx)
        m.sw(0x10E, -sy)
        throttle(m, div16(-sy, 2))
        return
    m.sw(STICK_R, 0)
    if m.w(0xEC) == 1:
        m.sw(0xEC, 0)
        centre_cursor(m)
        sx = sy = 0
    for a, v in ((0x10C, sx), (STICK_Y, sx), (0x10E, sy), (STICK_P, sy)):
        m.sw(a, v)


def afterburner_key(m):
    """0x30117 (Tab) : fuel left, engine not failing : afterburner for 8 steps, extended by 2 when 2 or less are left.
    Its sound at its start, and at the steps 0 (the original meant : every 8 steps)."""
    if m.l(FUEL) <= 0:
        return
    if damaged(m, 0):
        play(m, 0x558)
        return
    t = m.w(TIMER)
    if m.w(STATE) != 1 or t == 0:
        afterburner(m, 0, 8)
    elif t <= 2:
        afterburner(m, 0, 2)
    else:
        return
    if m.l(AFTERBURNER_SOUND) == 0 or m.w(0x43C3) == 0:
        m.sl(AFTERBURNER_SOUND, play(m, 0x5A0, ident=0))


# --- AI of the ships : actuator -----------------------------------------------------------------------
def servo(speed, aimed, effort, vmax):
    """0x2c439 : brings the rotation speed closer to the remaining angle (degrees, brought into -180..180) by at most
    step = max(1, |speed - aimed| x vmax / effort) (product truncated to 16 bits), then the remaining angle decreases
    by the speed without changing sign. Zero effort : only the remaining angle changes."""
    if effort != 0:
        if aimed > 180:
            aimed = m16(aimed - 360)
        if aimed < -180:
            aimed = m16(aimed + 360)
        step = max(div16(m16(m16(abs(m16(speed - aimed))) * vmax), effort), 1)
        if not (aimed == speed and abs(speed) <= step):
            if aimed > 0:
                d = max(min(m16(min(aimed, step) - speed), step), -step)
            else:
                d = min(max(m16(max(aimed, -step) - speed), -step), step)
            speed = m16(speed + d)
    if aimed != 0:
        aimed = max(m16(aimed - speed), 0) if aimed > 0 else min(m16(aimed - speed), 0)
    return speed, aimed


def actuator(m, i):
    """0x2c51d : state 8 (spin) : over with the flag 1, or when the word 5D8E is -1 and the pilot recovers (0x413ce :
    skill >= 5, else random(skill + 4) not zero) ; else effort = total of the |speed - remaining angle|, then each axis.
    (The original computes the maxima x difficulty, 100 to 180 %, and does not use them : kept.)"""
    if m.w(STATE + 2 * i) == 8:
        if not flag(m, i, 1):
            s = m.w(SKILL + 2 * i)
            if m.w(SPIN + 2 * i) == -1 and (s >= 5 or m.random(s + 4) != 0):
                m.sw(STATE + 2 * i, -1)
            return
        set_state(m, i, -1)
    rec = record(m, i)
    axes = ((PITCH, AIM_PITCH, C_PITCH), (YAW, AIM_YAW, C_YAW), (ROLL, AIM_ROLL, C_ROLL))
    effort = m16(sum(m16(abs(m16(m.w(a + 2 * i) - m.w(b + 2 * i)))) for a, b, _ in axes))
    for a, b, c in axes:
        v, aimed = servo(m.w(a + 2 * i), m.w(b + 2 * i), effort, m.w(rec + c))
        m.sw(a + 2 * i, v)
        m.sw(b + 2 * i, aimed)


# --- random -------------------------------------------------------------------------------------------
def random(state, n):
    """0x1014c : number from 0 to n (n unsigned on 16 bits) ; state : 32 bits, shift register : as many shifts to the
    left as n has bits, 0xB400 on the low word at each bit shifted out ; value = high word & mask, draw redone while it
    exceeds n. n = 0 : 0, state unchanged."""
    if n == 0:
        return 0, state
    bits = n.bit_length()
    mask = (1 << bits) - 1
    while True:
        for _ in range(bits):
            c = state >> 31
            state = (state << 1) & M
            if c:
                state ^= 0xB400
        v = (state >> 16) & mask
        if v <= n:
            return v, state
