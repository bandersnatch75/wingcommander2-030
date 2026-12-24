#!/usr/bin/env python3
# Model of the AI of the ships of the original (docs/analysis.md, "AI of the ships") : decision
# functions written from the code, on a copy of the data segment (DGROUP) ; checked one
# by one against the original on real steps (tools-py/wc/check_ia.py : whole DGROUP and value
# returned identical). The names F_xxxxx refer to the offset of the function in WC.EXE.
import struct
import flight
from flight import fmul, fdiv, s32, m16, div16

# arrays per object (DGROUP)
POS, SPEED, RIGHT, TOP, FRONT = 0xA9C2, 0xCAE2, 0xAEB6, 0xB1B6, 0xB4B6
TYPE, STATE, CLASS, RADIUS, SCREEN_X = 0xBD1A, 0xCA56, 0xBFF8, 0xC3B0, 0xACC4
SETPOINT, TIMER, FLAG_BITS = 0xB9F6, 0xC68A, 0xC38C
AIMED_PITCH, AIMED_YAW, AIMED_ROLL = 0xC6BE, 0xC378, 0xB8E2
VEC_TMP, DIR_TMP = 0xBAF6, 0x913E        # vector towards the target, normalised direction
DIST, COS_I, COS_J = 0xCE96, 0xB854, 0xACC2
THREAT, DELAY_THREAT = 0x9E2E, 0x9E18    # per object : closest threat, delay (steps)


ARGS_COMPARED = (0x7EEB, 0x8494, 0xC9CF)        # displays whose arguments check_ia compares with the original's


class Handle(int):
    """A handle of the original's sound driver (0xb343) with its arguments (record, flags, volume, pan,
    id, priority ; check_ia)."""

    def __new__(cls, v, args=None):
        o = int.__new__(cls, v)
        o.args = args
        return o


class Mem:
    """Copy of the data segment ; signed words / longs / bytes, vectors."""

    def __init__(self, d, tables):
        self.d = bytearray(d)
        self.t = tables                  # flight.Tables (WC.EXE)
        self.sounds = None                 # handles returned by the sound driver (iterator)
        self.displays = None           # writes of the display functions (iterator)
        self.inputs = None              # returns of the input module (iterator)
        self.keyboard = (0, 0, 0)         # Ctrl, Alt, Shift (table of the keys of int 9)

    def read_input(self, kind):
        """Input module of the original (0xcfc : event queue, states of the commands, cursor ;
        outside the model) : next record, of the expected kind ; its writes into memory (its
        state) are replayed ; returns (value, event). Kinds : keyboard, peek (0xcfc:0x7d0),
        poll (0xd8e:0xa), state (0xcfc:0x795), d8d (0xd8d:0), cursor (0xb87:6)."""
        e = next(self.inputs, None) if self.inputs is not None else None
        if e is None or e[0] != kind:
            raise NotModelled("input %s" % kind)
        for a, v in e[1]:
            self.d[a] = v
        return e[2], e[3]

    def display(self, off, *args):
        """Display function of the cockpit (text, lights, voices : outside the model) : its writes
        into memory, recorded on the original, are replayed ; returns its value."""
        e = next(self.displays, None) if self.displays is not None else None
        if e is None or e[0] != off:
            raise NotModelled("display 0x%x" % off + (" (recorded : 0x%x)" % e[0] if e else " (records exhausted)"))
        if off in ARGS_COMPARED and args and len(e) > 4:   # (the sound's calls : their arguments too)
            if tuple(x & 0xFFFF for x in args) != e[4][:len(args)]:
                raise NotModelled("display 0x%x %s, the original : %s" % (off, [hex(x & 0xFFFF) for x in args],
                                                                         [hex(x) for x in e[4][:len(args)]]))
        for a, v in e[1]:
            self.d[a] = v
        self.dx_display = e[3] if len(e) > 3 else 0
        return e[2]

    def display_l(self, off, *args):
        """Like display, for a function returning a long (dx:ax)."""
        ax = self.display(off, *args)
        return ((self.dx_display & 0xFFFF) << 16) | (ax & 0xFFFF)

    def music_over(self):
        """7A01 : the piece over (written by the sound's interrupt ; check_ia : the original's at each
        0x814d)."""
        v = next(self.overs, None) if getattr(self, "overs", None) is not None else None
        return self.w(0x7A01) if v is None else v

    def map_request(self):
        """Key N, the right screen already in navigation : the map in flight (0x32e7f, modal)."""
        raise NotModelled("navigation map in flight (0x32e7f)")

    def sound(self, *args):
        """Handle returned by the sound driver (0xb343, outside the model : it only writes into its
        state, DGROUP:7700-79FF) ; args (record, flags, volume, pan, id, priority) : compared with the
        original's (check_ia : Handle.args)."""
        v = next(self.sounds, None) if self.sounds is not None else None
        if v is None:
            raise NotModelled("sound driver")
        a = getattr(v, "args", None)
        if args and a is not None and tuple(x & 0xFFFF for x in args) != a:
            raise NotModelled("sound %s, the original : %s" % ([hex(x & 0xFFFF) for x in args],
                                                               [hex(x) for x in a]))
        return int(v)

    def w(self, a):
        return struct.unpack_from("<h", self.d, a & 0xFFFF)[0]

    def sw(self, a, v):
        struct.pack_into("<H", self.d, a & 0xFFFF, v & 0xFFFF)

    def l(self, a):
        return struct.unpack_from("<i", self.d, a & 0xFFFF)[0]

    def sl(self, a, v):
        struct.pack_into("<I", self.d, a & 0xFFFF, v & 0xFFFFFFFF)

    def b(self, a):
        return struct.unpack_from("<b", self.d, a & 0xFFFF)[0]

    def sb(self, a, v):
        self.d[a & 0xFFFF] = v & 0xFF

    def vec(self, a):
        return list(struct.unpack_from("<3i", self.d, a & 0xFFFF))

    def svec(self, a, v):
        struct.pack_into("<3I", self.d, a & 0xFFFF, *[c & 0xFFFFFFFF for c in v])

    def image(self):
        """Image of a cinematic (autopilot : after each 0x6ca0) ; on the Falcon,
        shown at its rate (hook_image)."""

    # arrays per object
    def o(self, base, i):
        return self.w(base + 2 * i)

    def so(self, base, i, v):
        self.sw(base + 2 * i, v)


def pv(i):
    return POS + 12 * i


# --- primitives on the memory -------------------------------------------------------------------------
def v_minus(m, a, b, out):               # 0x27038 : out = b - a
    va, vb = m.vec(a), m.vec(b)
    m.svec(out, [s32(vb[k] - va[k]) for k in range(3)])


def v_plus(m, a, b, out):                # 0x26faa : out = a + b
    va, vb = m.vec(a), m.vec(b)
    m.svec(out, [s32(va[k] + vb[k]) for k in range(3)])


def v_times(m, a, s, out):                # 0x2707f : out = a x s (fmul)
    m.svec(out, [fmul(c, s) for c in m.vec(a)])


def v_scal(m, a, b):                     # 0x273f4
    return flight.dot(m.vec(a), m.vec(b))


def v_long(m, a):                        # 0x8e41
    return m.t.length(m.vec(a))


def v_norm(m, a):                        # 0x2754f : 1 if normalised, 0 if zero
    v = m.vec(a)
    n = s32(m.t.length(v))
    if n == 0:
        return 0
    m.svec(a, [fdiv(c, n) for c in v])
    return 1


def v_neg(m, a):                         # 0x26f69
    m.svec(a, [s32(-c) for c in m.vec(a)])


def en_word(x):                           # 0x26d7c : 24.8 -> saturated 16-bit integer
    x = s32(x)
    if x < -0x7FFF00:
        return -0x7FFF
    if x > 0x7FFF00:
        return 0x7FFF
    return m16(x >> 8)


def sign(x):                            # 0x26e6d : -256, 0, 256 (24.8)
    return -256 if x < 0 else (256 if x > 0 else 0)


def angle180(a):                         # 0x26ea1 (remainder of C : sign of the dividend)
    r = a - int(a / 360) * 360
    if r < -180:
        r += 360
    if r > 180:
        r -= 360
    return r


def mini(a, b):                          # 0x70a0
    return a if a < b else b


def maxi(a, b):                          # 0x70b2
    return a if a > b else b


def random(m, n):                        # 0x86b6 (state DGROUP:3BD0 / 3BD2)
    e = ((m.w(0x3BD0) & 0xFFFF) << 16) | (m.w(0x3BD2) & 0xFFFF)
    v, e = flight.random(e, n & 0xFFFF)
    m.sw(0x3BD0, e >> 16)
    m.sw(0x3BD2, e)
    return v


# --- perception (110B) -----------------------------------------------------------------------
def F_27de1(m, i, p):
    """Vector from object i to point p (address of a vector) -> VEC_TMP ; returns the distance
    (integer) minus the radius of i."""
    pt = m.vec(p) if isinstance(p, int) else p      # (address, or vector)
    m.svec(VEC_TMP, [s32(b - a) for a, b in zip(m.vec(pv(i)), pt)])
    return m16(en_word(v_long(m, VEC_TMP)) - m.o(RADIUS, i))


def F_27e1d(m, i, j):
    """Distance between i and j, radii subtracted."""
    return m16(F_27de1(m, i, pv(j)) - m.o(RADIUS, j))


def F_27e41(m, i, p):
    """Towards point p : DIST = distance - 2 radii of i (sic), DIR_TMP = normalised direction,
    COS_I = cos(front of i, direction) x 100 (16 bits, >> 8 arithmetic)."""
    m.sw(DIST, m16(F_27de1(m, i, p) - m.o(RADIUS, i)))
    m.svec(DIR_TMP, m.vec(VEC_TMP))
    v_norm(m, DIR_TMP)
    m.sw(COS_I, m16(m16(v_scal(m, DIR_TMP, FRONT + 12 * i)) * 100) >> 8)


def F_27ead(m, i, j):
    """Perception of target j by i : like 0x27e41 towards j, DIST - radius of j, then COS_J =
    cos(front of j, direction from j to i) x 100."""
    F_27e41(m, i, pv(j))
    m.sw(DIST, m16(m.w(DIST) - m.o(RADIUS, j)))
    v_neg(m, DIR_TMP)
    m.sw(COS_J, m16(m16(v_scal(m, DIR_TMP, FRONT + 12 * j)) * 100) >> 8)


# --- flags, states (11E9) -----------------------------------------------------------------------------
def F_44df8(m, i, mask):
    return 1 if m.o(FLAG_BITS, i) & mask else 0


def F_44e25(m, i, mask):
    m.so(FLAG_BITS, i, m.o(FLAG_BITS, i) | mask)


def F_44e3f(m, i):
    m.so(FLAG_BITS, i, 0)
    m.sb(0xC854 + i, -1)
    m.so(0xBE26, i, 0)


def F_4588f(m, i, s):
    e = m.o(STATE, i)
    if e < 7 or e < s:
        m.so(STATE, i, s)
    if m.o(STATE, i) == 8 and F_44df8(m, i, 1):
        m.so(STATE, i, -1)


def F_2d1c9(m, i):
    for a in (AIMED_YAW, AIMED_PITCH, AIMED_ROLL):
        m.so(a, i, 0)


def F_44e62(m, i, j):
    """Reaction to threat j : new threat -> aimed angles reset to 0 ; mode BE26 = 3,
    flag 1, timer 0, state -1 (0x4588f)."""
    if m.b(0xC854 + i) != j:
        m.sb(0xC854 + i, j)
        F_2d1c9(m, i)
    m.so(0xBE26, i, 3)
    F_44e25(m, i, 1)
    m.so(TIMER, i, 0)
    F_4588f(m, i, -1)


# --- threats (11E9) -----------------------------------------------------------------------------------
def F_44f12(m, i, s):
    """Delay (steps) before s comes within R = radii + 30 of i ; 0x7FFF too far
    (> R + 1500), 0x7FBC without relative speed, 25 / 0x7D00 if the closest point at the estimated
    delay stays outside R ; else search by bisection."""
    R = m16(m.o(RADIUS, i) + m.o(RADIUS, s) + 30)
    d = [s32(b - a) for a, b in zip(m.vec(pv(i)), m.vec(pv(s)))]
    L = s32(m.t.length(d))
    if s32((R << 8) + 0x5DC00) < L:
        return 0x7FFF
    v = [s32(b - a) for a, b in zip(m.vec(SPEED + 12 * i), m.vec(SPEED + 12 * s))]
    W = s32(m.t.length(v))
    if W == 0:
        return 0x7FBC
    T = en_word(fdiv(L, W))
    if T >= 30:
        return T

    def near(k):
        p = [s32(d[c] + fmul(v[c], s32(k << 8))) for c in range(3)]
        return en_word(s32(m.t.length(p)))
    dist = near(T)
    if dist > R:
        return 25 if m16(R + R) >> 4 > dist else 0x7D00
    k, found = 0, False
    while not found and k < T:
        k = m16(k + maxi(m16(T - k) >> 1, 1))
        if near(k) <= R:
            found = True
    return k


def F_450f5(m, i, s):
    if m.o(THREAT, i) == s:
        return m.o(DELAY_THREAT, i)
    if s < 10 and m.o(THREAT, s) == i:
        return m.o(DELAY_THREAT, s)
    if m.o(TYPE, s) == 9 and (m.o(SCREEN_X, s) == -0x7FFF or m.o(SCREEN_X, i) == -0x7FFF):
        return 0x7FFF
    return F_44f12(m, i, s)


def F_45162(m, i):
    """Closest threat (delay < 30) among the objects of type >= 9 except 11 : stored at
    THREAT / DELAY_THREAT ; returns its number or -1."""
    best, delay = -1, 30
    for s in range(61):
        if s == i or m.o(TYPE, s) < 9 or m.o(TYPE, s) == 11:
            continue
        t = F_450f5(m, i, s)
        if t < delay:
            delay, best = t, s
    if best != -1:
        m.so(THREAT, i, best)
        m.so(DELAY_THREAT, i, delay)
    return best


def F_45353(m, j):
    """First ship (0-9) in flight (type >= 12 and state != 9, or type 1) whose target
    (DGROUP:C974 + 2 i) is j ; returns its number or -1 (also at DGROUP:9E14)."""
    m.sw(0x9E14, -1)
    if j == -1:
        return -1
    for s in range(10):
        t = m.o(TYPE, s)
        if (t >= 12 and m.o(STATE, s) != 9) or t == 1:
            if m.o(0xC974, s) == j:
                m.sw(0x9E14, s)
                return s
    return m.w(0x9E14)


# --- set point (1135) ---------------------------------------------------------------------------------
def F_2d09b(m, i, delta):
    m.sl(SETPOINT + 4 * i, flight.change_setpoint(m.l(SETPOINT + 4 * i), delta, m.o(0xAE60, i)))


def F_2d124(m, i, wanted):
    """Set point towards the wanted speed (24.8), by at most the acceleration of the ship_class (x 2 if
    flag 1 is set)."""
    a = flight.acceleration(m.t, i, m.o(CLASS, i), m.b(0xD1A2 + i))
    d = s32(wanted - m.l(SETPOINT + 4 * i))
    if F_44df8(m, i, 1):
        a = s32(a * 2)
    if m16(abs(m16(d))) > a:                # (absolute value of the low word)
        d = fmul(sign(d), a)
    F_2d09b(m, i, d)


def F_2d1ed(m, i):
    return en_word(m.t.length(m.vec(SPEED + 12 * i)))


# --- wanted speed (11E9), turns -----------------------------------------------------------------------
def F_4596c(m, i):                       # setpoint towards the maximum speed
    F_2d124(m, i, s32(m.o(0xAE60, i) << 8))


def F_458e1(m, i):                       # setpoint towards 0
    F_2d124(m, i, 0)


def F_44eb2(m, i):
    m.so(0xBE26, i, m.o(0xBE26, i) - 1)
    if m.o(0xBE26, i) <= 0:
        F_44e3f(m, i)
    else:
        F_44e25(m, i, 2)


def F_44ee4(m, i):
    """True if the state is not 1 and |speed| <= maximum speed."""
    if m.o(STATE, i) == 1:
        return 0
    return 1 if F_2d1ed(m, i) <= m.o(0xAE60, i) else 0


def F_45440(m, i):                       # true if the three aimed angles are zero
    return 1 if (m.o(AIMED_ROLL, i) | m.o(AIMED_YAW, i) | m.o(AIMED_PITCH, i)) == 0 else 0


def F_43ed8(m, i, a):
    """Random turn : yaw a, yaw -a, pitch a, pitch -a."""
    r = random(m, 3)
    if r == 0:
        m.so(AIMED_YAW, i, a)
    elif r == 1:
        m.so(AIMED_YAW, i, -a)
    elif r == 2:
        m.so(AIMED_PITCH, i, a)
    elif r == 3:
        m.so(AIMED_PITCH, i, -a)


def F_27cc0(m, rel, out, i):             # frame of object i (camera)
    v = m.vec(rel)
    m.svec(out, [flight.dot(v, m.vec(a + 12 * i)) for a in (RIGHT, TOP, FRONT)])


def _frame(m, i, p):
    rel = [s32(a - b) for a, b in zip(p, m.vec(pv(i)))]
    return [flight.dot(rel, m.vec(a + 12 * i)) for a in (RIGHT, TOP, FRONT)]


def F_43bc7(m, i, j, k, a):
    """Turn relative to the position of j predicted k steps ahead, seen from i : gap mostly
    vertical (|y| > |x|) -> yaw = a (-a if x < 0) ; else pitch = a (-a if y > 0)."""
    m.so(AIMED_ROLL, i, 0)
    p = [s32(c + fmul(v, s32(k << 8))) for c, v in zip(m.vec(pv(j)), m.vec(SPEED + 12 * j))]
    x, y, z = _frame(m, i, p)
    if abs(y) > abs(x):
        m.so(AIMED_YAW, i, -a if x < 0 else a)
    else:
        m.so(AIMED_PITCH, i, -a if y > 0 else a)


def F_43af5(m, i, j, a):
    """Like 0x43bc7 one step ahead, axes swapped : |x| < |y| -> yaw = a (-a if x > 0) ; else
    pitch = a (-a if y > 0)."""
    m.so(AIMED_ROLL, i, 0)
    p = [s32(c + v) for c, v in zip(m.vec(pv(j)), m.vec(SPEED + 12 * j))]
    x, y, z = _frame(m, i, p)
    if abs(x) < abs(y):
        m.so(AIMED_YAW, i, -a if x > 0 else a)
    else:
        m.so(AIMED_PITCH, i, -a if y > 0 else a)


def F_2f80d(m, i, n):                    # afterburner (flight.afterburner)
    o = {"i": i, "state": m.o(STATE, i), "timer": m.o(TIMER, i), "speed": m.vec(SPEED + 12 * i),
         "ship_class": m.o(CLASS, i), "d1a2": m.b(0xD1A2 + i), "flags_c38c": m.o(FLAG_BITS, i)}
    o = flight.afterburner(m.t, o, n)
    m.so(STATE, i, o["state"])
    m.so(TIMER, i, o["timer"])


# --- reaction, dodge, sequencer (11DF) ----------------------------------------------------------------
def F_43cb3(m, i):
    """Dodge of the threat (byte C854 + i) : no more threat -> flags cleared ; delay >= 30
    -> maximum speed and countdown BE26 ; else according to the cosines : flee braking, accelerate
    or afterburner, then turn (0x43ed8 if the threat comes head-on, else 0x43bc7)."""
    j = m.b(0xC854 + i)
    if j == -1:
        F_44e3f(m, i)
        return
    delay = F_450f5(m, i, j)
    if delay >= 30:
        F_4596c(m, i)
        F_44eb2(m, i)
        return
    F_27e41(m, i, pv(j))
    ci, cj = m.w(COS_I), m.w(COS_J)
    if ci > 75:
        if cj < -70:
            F_458e1(m, i)
        else:
            F_4596c(m, i)
    elif ci < -70 and F_44ee4(m, i):
        F_2f80d(m, i, 8)
    else:
        F_4596c(m, i)
    if F_45440(m, i):
        if m.w(COS_I) < -60 and m.w(COS_J) > 60:
            F_43ed8(m, i, 14)
        else:
            F_43bc7(m, i, j, delay >> 1, maxi(mini(m.w(COS_I), 25), 0))


def F_43db7(m, i):
    j = F_45162(m, i)
    if j != -1:
        F_44e62(m, i, j)
    if F_44df8(m, i, 1):
        F_43cb3(m, i)
    return F_44df8(m, i, 1)


def F_43e01(m, i):
    """Sequencer : 1 if busy (state 9, reaction in progress, manoeuvre not finished : byte C9B0 + i
    counts down) ; 0 when a new decision is due (C236 + i + 1, C9B0 reloaded from CA4C)."""
    if m.o(STATE, i) == 9:
        return 1
    if m.o(TYPE, i) != 13 and F_43db7(m, i):
        return 1
    m.sb(0xC9B0 + i, m.b(0xC9B0 + i) - 1)
    if m.b(0xC9B0 + i) > 0:
        return 1
    m.sb(0xC236 + i, m.b(0xC236 + i) + 1)
    m.sb(0xC9B0 + i, m.b(0xCA4C + i))
    return 0


class NotModelled(Exception):
    """Branch of the original not modelled yet (met : counted apart by check_ia)."""


# --- random of the C runtime, health, interpolation ---------------------------------------------------
TARGET, TEAM, MANOEUVRE, PILOT = 0xC284, 0xBE94, 0xC69E, 0xC94C
AGGRESSION, SITUATION = 0xBE4E, 0x31C4


def c_rand(m):
    """rand() of Turbo C (0x2276) : 32-bit seed DGROUP:87F2 (low) / 87F4 (high) x 0x015A4E35
    + 1 ; returns the high word & 0x7FFF."""
    g = ((m.w(0x87F4) & 0xFFFF) << 16) | (m.w(0x87F2) & 0xFFFF)
    g = (g * 0x015A4E35 + 1) & 0xFFFFFFFF
    m.sw(0x87F2, g)
    m.sw(0x87F4, g >> 16)
    return (g >> 16) & 0x7FFF


def percent(m):                         # (rand() x 100) / 0x8000
    return c_rand(m) * 100 // 0x8000


def F_4646e(m, i):
    """Health (percentage) : shields and armour (DGROUP:C85E + 8 i, 4 words) weighted by the
    ship_class (+0x5F, +0x61, +0x63, +0x65), plus 26 - damage (byte D22C + i) x 26 / (+0x10)."""
    if m.o(TYPE, i) < 12:
        return 100
    rec = 0x49DC + 0x6F * m.o(CLASS, i)
    c = lambda k: struct.unpack_from("<h", m.t.d, rec + k)[0]
    s = 0
    for k, (f, field) in enumerate(((23, 0x5F), (27, 0x61), (12, 0x63), (12, 0x65))):
        s = m16(s + div16(m16(m.w(0xC85E + 8 * i + 2 * k) * f), c(field)))
    return m16(s + 26 - div16(m16(m.b(0xD22C + i) * 26), c(0x10)))


def F_46435(m, x0, x1, x, y0, y1):       # bounded linear interpolation
    if x < x0:
        return y0
    if x > x1:
        return y1
    return m16(div16(m16(m16(y1 - y0) * m16(x - x0)), m16(x1 - x0)) + y0)


# --- states of the manoeuvres (11E9) ------------------------------------------------------------------
def F_45841(m, i, man):                  # starts manoeuvre man
    m.so(MANOEUVRE, i, man)
    m.sb(0xBEA8 + i, 0)
    m.so(0xC34E, i, 0)


def F_457fa(m, i, v):
    F_45841(m, i, -1)
    m.so(0xC364, i, v)
    m.sb(TARGET + i, -1)


def F_457a6(m, i, mode):                 # changes the tactical mode
    F_2d1c9(m, i)
    F_457fa(m, i, -1)
    m.so(0xCDE2, i, mode)


def F_45589(m, j):                       # does a ship of type 11 aim at j ?
    for s in range(10):
        if m.o(TYPE, s) == 11 and m.b(TARGET + s) == j:
            return 1
    return 0


def F_451dd(m, j):                       # target absent, not a fighter, or in manoeuvre 9
    if j == -1 or m.o(TYPE, j) < 12 or m.o(MANOEUVRE, j) == 9:
        return 1
    return 0


def F_45f97(m, k):
    if k == -1 or m.b(0x6EA6 + 0x2A * k) in (3, 2):
        return 1
    return 0


def F_2f637(m, i, v):
    n = m.b(0xC472 + 0x33 * i)
    for s in range(max(n, 0)):
        if m.w(0xC473 + 0x33 * i + 5 * s) == v:
            return s
    return -1


def F_46513(m, i):
    return F_2f637(m, i, 0x21)


def _enemy_alive(m, s, i):
    return m.o(TYPE, s) >= 12 and m.o(STATE, s) != 9 and m.o(TEAM, s) != m.o(TEAM, i)


def F_45afa(m, i, dmax):                 # an enemy closer than dmax ?
    m.sw(0xCA4A, -1)
    for s in range(10):
        if _enemy_alive(m, s, i):
            d = F_27e1d(m, i, s)
            m.sw(DIST, d)
            if d < dmax:
                m.sw(0xCA4A, s)
                return 1
    return 0


def F_45cb9(m, j, dmax):                 # an enemy of j aiming at it closer than dmax (unsigned) ?
    for s in range(10):
        if _enemy_alive(m, s, j) and m.b(TARGET + s) == j:
            d = F_27e1d(m, s, j)
            m.sw(DIST, d)
            if (d & 0xFFFF) < (dmax & 0xFFFF):
                m.sw(0xCA4A, s)
                return 1
    m.sw(0xCA4A, -1)
    return 0


def F_45a56(m, i, dmax):                 # closest enemy (unsigned distance < dmax)
    m.sw(DIST, 0)
    m.sw(0xCA4A, -1)
    for s in range(10):
        if _enemy_alive(m, s, i):
            d = F_27de1(m, s, pv(i))
            if (d & 0xFFFF) < (dmax & 0xFFFF):
                if m.w(0xCA4A) == -1 or d < m.w(DIST):
                    m.sw(0xCA4A, s)
                    m.sw(DIST, d)
    c = m.w(0xCA4A)
    if c != -1:
        F_27ead(m, i, c)
        m.sw(DIST, F_27e1d(m, i, c))
    return m.w(0xCA4A)


def F_4546b(m, a, b):                    # b is behind a, the nose on him, closer than 7 000
    F_27ead(m, a, b)
    return 1 if m.w(COS_I) < -60 and m.w(COS_J) > 85 and m.w(DIST) < 7000 else 0


def F_45500(m, j):                       # an enemy of j chasing it ?
    for s in range(10):
        if _enemy_alive(m, s, j) and m.b(TARGET + s) == j and F_4546b(m, j, s):
            return s
    return -1


def F_46388(m, i):                       # does the target stay valid ?
    c = m.b(TARGET + i)
    if F_451dd(m, c) == 0 and m.o(TEAM, c) != m.o(TEAM, i):
        return 1
    return 0


def F_43e60(m, i):
    """New target : team 1, one time in two, the player if he is closer than 5 000 and
    nobody is already on him ; else the closest enemy within 16 000."""
    if m.o(TEAM, i) == 1 and percent(m) < 50 and not F_45cb9(m, 0, 16000) \
            and F_27e1d(m, i, 0) < 5000:
        m.sb(TARGET + i, 0)
        return
    m.sb(TARGET + i, F_45a56(m, i, 16000))


def F_42069(m, i):
    s = F_45500(m, i)
    if s != -1 and m.b(TARGET + i) != s:
        m.sb(TARGET + i, s)
    elif not F_46388(m, i):
        F_43e60(m, i)
    return m.b(TARGET + i)


def F_420b3(m, i):
    """Choice of the target (order 2) : that of the leader (DGROUP:D3E6 + 2 i, by 0x45353) if the health
    allows it, else 0x42069."""
    p = F_45353(m, m.o(0xD3E6, i))
    if p == -1:
        m.sb(TARGET + i, F_42069(m, i))
        return m.b(TARGET + i)
    if m.o(TYPE, p) == 1 or F_45f97(m, m.o(0xD3E6, i)):
        F_42069(m, i)
        return m.b(TARGET + i)
    h = F_4646e(m, i)
    threshold = m16(70 - 15 * maxi(mini(m.o(PILOT, i), 4), 0))
    if h > threshold:
        m.sb(TARGET + i, p)
        if m.o(TEAM, p) == m.o(TEAM, i):
            m.sb(TARGET + i, -1)
        return m.b(TARGET + i)
    if F_46388(m, i) and percent(m) > 3:
        F_42069(m, i)
        return m.b(TARGET + i)
    m.sb(TARGET + i, p)
    return m.b(TARGET + i)


# --- choice of the manoeuvre (11DF) -------------------------------------------------------------------
def F_44541(m, i):                       # aggressiveness (byte BE4E + i) in 3 levels
    a = m.b(AGGRESSION + i)
    return 0 if a < 15 else (1 if a < 30 else 2)


def F_44565(m, i):                       # random manoeuvre from the list of the pilot
    p = m.w(0x3200 + 2 * m.o(PILOT, i)) & 0xFFFF
    n = 0
    while m.d[(p + n) & 0xFFFF] != 0xFF:
        n += 1
    return m.b(p + random(m, n))


def F_44740(m, tab, i):
    """Table row (3 bytes : threshold, manoeuvre A, B) : the current manoeuvre is kept if
    it is A or B (else 10 % to change if A and B < 45 ; 5 % anyway) ; a change
    draws A if random(100) < threshold, else B."""
    cur = m.o(MANOEUVRE, i)
    change = cur == -1
    p0, p1, p2 = m.b(tab), m.b(tab + 1), m.b(tab + 2)
    if p1 != cur and p2 != cur:
        if percent(m) < 10 and p1 < 45 and p2 < 45:
            change = True
    if not change and random(m, 100) < 5:
        change = True
    if change:
        cur = p1 if random(m, 100) < p0 else p2
    return cur


def F_447f2(m, i, sit):
    tab = m16(0x3627 + m.o(PILOT, i) * 0x51 + sit * 9 + F_44541(m, i) * 3)
    r = F_44740(m, tab, i)
    if r == 0x2D:
        return 0x1D
    if r == 0x2E:
        return F_44565(m, i)
    return r


def F_44596(m, i, sit):
    """Manoeuvre of a pilot without a table (pilot -1, team != 1) according to the situation."""
    new = 1 if random(m, 100) < 3 or m.o(MANOEUVRE, i) == -1 else 0
    if F_44541(m, i) == 2:
        return 0x15
    if m.w(SITUATION + 2 * i) == sit or random(m, 100) < 20:
        if sit in (0, 3, 4, 7) and not new:
            return m.o(MANOEUVRE, i)
    level = m.o(PILOT, i)
    if sit == 0:
        if m.o(TYPE, m.b(TARGET + i)) == 13:
            return 0x1D
        if percent(m) < m16(level * 5 + 60):
            return 0x28
        return F_44565(m, i)
    if sit == 1:
        return 0xE
    if sit == 2:
        return 0x27
    if sit == 3:
        if F_46513(m, i) != -1 and percent(m) < 10:
            return 0x16
        return F_44565(m, i)
    if sit == 4:
        if random(m, 100) < m16(level * 20 + 30):
            return 0x1D
        return F_44565(m, i)
    if sit == 5:
        return 0x1A
    if sit == 6:
        return 0xF if level >= 2 else 0xD
    if sit == 7:
        return F_44565(m, i)
    if sit == 8:
        return 0x2A
    return 0xE


def F_44859(m, i, sit):
    cur = m.o(MANOEUVRE, i)
    k = m.b(0xD1A2 + i)
    if k == -1:
        if m.o(TEAM, i) == 1:
            r = F_447f2(m, i, sit)
        else:
            r = F_44596(m, i, sit)
    else:
        tab = m16(0x320A + k * 0x51 + sit * 9 + F_44541(m, i) * 3)
        r = F_44740(m, tab, i)
    if cur != r:
        F_45841(m, i, r)


def _byte8(v):
    return ((v + 0x80) & 0xFF) - 0x80


def F_448ed(m, i, sit):
    """Aggressiveness (byte BE4E + i) according to the situation and the health."""
    level = m.o(PILOT, i)
    base = m.b(0x37BC + level)
    a = m.b(AGGRESSION + i)
    if sit in (-1, 2):
        a = _byte8(a - m.b(0x37CE + level))
    elif sit in (3, 4, 7):
        a = _byte8(a + base)
    elif sit == 5:
        a = _byte8(a - base)
    elif sit == 6:
        a = _byte8(a + _byte8(base * 2))
    elif sit == 8:
        a = _byte8(div16(a, 2))
    m.sb(AGGRESSION + i, a)
    h = F_4646e(m, i)
    a = m.b(AGGRESSION + i)
    if h < 40:
        a = _byte8(a + _byte8(base * 2))
    elif h < 75:
        a = _byte8(mini(m16(a + base), 28))
    else:
        a = _byte8(mini(a, 7))
    m.sb(AGGRESSION + i, a)
    if sit == 6 and m.b(AGGRESSION + i) >= 30:
        m.sb(AGGRESSION + i, 29)
    if m.b(AGGRESSION + i) < 0:
        m.sb(AGGRESSION + i, 0)


def F_444c9(m, i):
    if i < 12:
        return
    if m.b(0x37BC + m.o(PILOT, i)) == 0:
        h = 100
    else:
        h = F_4646e(m, i)
    if h < 30:
        v = 30
    elif h < 75:
        v = F_46435(m, 30, 74, h, 29, 15)
    else:
        v = F_46435(m, 75, 100, h, 14, 0)
    m.sb(AGGRESSION + i, v)


def F_449d4(m, i):
    """Tactical situation towards the target (DGROUP:31C4 + 2 i), then aggressiveness and
    manoeuvre : -1 no more target, 1 slow target, 2 far (> 8 000), 3 it sticks to me (cos < -60,
    its nose on me, < 7 000), 4 head to head, 5 I stick to it, 6 aimed at by a type 11, 7 counter
    C942, 8 target in state 9, 0 else."""
    c = m.b(TARGET + i)
    agr0 = m.b(AGGRESSION + i)
    sit, without = -1, 0
    if F_45589(m, i):
        sit = 6
    elif F_451dd(m, c):
        without = 1
    elif m.o(STATE, c) == 9:
        sit = 8
    else:
        sit = 0
        F_27ead(m, i, c)
        if m.w(DIST) > 8000:
            sit = 2
        elif m.b(0xC942 + i) > 0:
            sit = 7
        elif m.w(COS_I) > 55 and m.w(COS_J) < -55:
            sit = 5
        elif m.w(COS_I) > 75 and m.w(COS_J) > 75:
            sit = 4
        elif m.w(COS_I) < -60 and m.w(COS_J) > 85 and m.w(DIST) < 7000:
            sit = 3
        elif m.l(SETPOINT + 4 * c) < 0x14:
            sit = 1
    F_448ed(m, i, sit)
    if sit != -1:
        F_44859(m, i, sit)
    if sit == -1 and without:
        if not F_45afa(m, i, 16000):
            F_457a6(m, i, -1)
        else:
            F_43e60(m, i)
        F_444c9(m, i)
    if i == m.w(0x662C) and m.o(TYPE, 0) == 12 and m.b(0xD236 + m.w(0x662C)) == -1:
        # (the designated wingman : radio message when he becomes aggressive, or rarely when the
        # player weakens)
        if agr0 < 15 and m.b(AGGRESSION + i) >= 15:
            F_24410(m, i, 4)
        else:
            h0 = F_4646e(m, 0)
            if c_rand(m) * 1000 // 0x8000 < 4 and h0 < 35:
                F_24410(m, i, 8 if F_4646e(m, i) > h0 else 4)
    m.sw(SITUATION + 2 * i, sit)


# --- arithmetic of the runtime, angles (resident) -----------------------------------------------------
def lmul(a, b):                          # 0:358d (32 bits kept)
    return s32(a * b)


def ldiv(a, b):                          # 0:35c8 (truncation towards 0)
    q = abs(a) // abs(b)
    return s32(q if (a < 0) == (b < 0) else -q)


def cdiv(a, b):                          # 16-bit idiv
    q = abs(a) // abs(b)
    return m16(q if (a < 0) == (b < 0) else -q)


def F_8cd1(m, a, b):
    """Integer root of a^2 + b^2 (64-bit total) by pairs of bits, the remainder kept on 32 bits
    like the original (big values : 1 or 2 more or less than the exact root) ; leaves
    0 at DGROUP:3F4A-3F51 (shifted total) and counts the calls at 3F52."""
    for k in range(4):
        m.sw(0x3F4A + 2 * k, 0)
    m.sw(0x3F52, m.w(0x3F52) + 1)
    n = (a * a + b * b) & 0xFFFFFFFFFFFFFFFF
    root, rest = 0, 0
    for _ in range(32):
        rest = ((rest << 2) | (n >> 62)) & 0xFFFFFFFF
        n = (n << 2) & 0xFFFFFFFFFFFFFFFF
        root = (root << 1) & 0xFFFFFFFF
        trial = ((root << 1) | 1) & 0xFFFFFFFF
        if trial <= rest:
            rest -= trial
            root = (root + 1) & 0xFFFFFFFF
    return s32(root)


def _angle_table(m, x):
    """Low word of x, absolute value ; (index, negative) or None outside the table (|x| > 0x100)."""
    a = m16(x)
    neg = a < 0
    if neg:
        a = m16(-a)
    if (a & 0xFFFF) > 0x100:
        return a, neg, None
    return a, neg, m.w(0x3D48 + 2 * a)


def F_8ba1(m, x):                        # arc sine (degrees) ; |x| > 1 : |x| returned as is
    a, neg, t = _angle_table(m, x)
    if t is None:
        return a
    r = m16(90 - t)
    return m16(360 - r) if neg else r


def F_8bcb(m, x):                        # arc cosine (degrees)
    a, neg, t = _angle_table(m, x)
    if t is None:
        return a
    return m16(180 - t) if neg else t


# --- aim (110B) ---------------------------------------------------------------------------------------
def _spherical(m, v):                    # 0x27262 : length, azimuth, elevation
    L = s32(m.t.length(v))
    if L == 0:
        return L, None, None
    az = F_8bcb(m, fdiv(v[2], F_8cd1(m, v[0], v[2])))
    if v[0] < 0:
        az = m16(-az)
    return L, az, m16(F_8bcb(m, fdiv(v[1], L)) - 90)


def F_27262(m, v, out):
    L, az, el = _spherical(m, m.vec(v))
    m.sl(out, L)
    if L:
        m.sw(out + 4, az)
        m.sw(out + 6, el)


def _aim(m, i, k, v, mode, p_yaw, p_pitch):
    """0x28026 : yaw and pitch angles to bring the nose of i on the vector v (world),
    within k degrees ; mode 1 (byte B84A + i) : by azimuth / elevation ; 1 if v is zero."""
    c = [flight.dot(v, m.vec(a + 12 * i)) for a in (RIGHT, TOP, FRONT)]
    if mode == 1:
        L, a, b = _spherical(m, c)
        if L == 0:
            return 1
        a = m16(a - k) if a > 0 else m16(a + k)
    else:
        L = s32(m.t.length(c))
        if L == 0:
            return 1
        a = F_8ba1(m, fdiv(c[0], F_8cd1(m, c[0], c[2])))
        b = m16(-F_8ba1(m, fdiv(c[1], L)))
        if c[2] < 0:                     # target behind
            a = m16(-a)
            b = m16(b + 180) if b > 0 else m16(b - 180)
        b = m16(b - k) if b > 0 else m16(b + k)
    m.sw(p_yaw, angle180(m16(-a)))
    m.sw(p_pitch, angle180(m16(-b)))
    return 0


def F_28026(m, i, k, v, mode, p_yaw, p_pitch):
    return _aim(m, i, k, m.vec(v), mode, p_yaw, p_pitch)


def _aim_vec(m, i, k, v):              # 0x28149
    return _aim(m, i, k, v, m.b(0xB84A + i), AIMED_YAW + 2 * i, AIMED_PITCH + 2 * i)


def F_28149(m, i, k, v):
    _aim_vec(m, i, k, m.vec(v))


def _aim_point(m, i, p):               # 0x28177
    _aim_vec(m, i, 0, [s32(a - b) for a, b in zip(p, m.vec(pv(i)))])


def F_28177(m, i, p):
    _aim_point(m, i, m.vec(p))


def F_281ac(m, i, j):                    # aim at object j
    _aim_point(m, i, m.vec(pv(j)))


def _shift(m, p, v, k):                # 0x26cb5 : p + v normalised x k (k integer)
    if k == 0:
        return p
    v = flight.normalise(m.t, v)
    return [s32(a + fmul(c, s32(m16(k) << 8))) for a, c in zip(p, v)]


def F_28205(m, i, j):                    # aim behind j (radius + 500)
    _aim_point(m, i, _shift(m, m.vec(pv(j)), m.vec(FRONT + 12 * j),
                                m16(-m16(m.o(RADIUS, j) + 500))))


def F_28268(m, i, j):                    # aim above j
    _aim_point(m, i, _shift(m, m.vec(pv(j)), m.vec(TOP + 12 * j), m16(m.o(RADIUS, j) + 500)))


# --- execution of the manoeuvres (1205, 11E9) ---------------------------------------------------------
def F_465f0(m, d):                       # safety distance (DGROUP:9E46)
    m.sw(0x9E46, d)


def F_465fb(m, i):                       # end of the manoeuvre
    F_4588f(m, i, -1)
    F_45841(m, i, -1)


def F_45865(m, i, man):
    if m.o(MANOEUVRE, i) != man:
        F_45841(m, i, man)
        F_2d1c9(m, i)


def F_46709(m, i):                       # next stage (byte BEA8 + i)
    if m.o(MANOEUVRE, i) != -1:
        m.sb(0xBEA8 + i, m.b(0xBEA8 + i) + 1)


def F_4593e(m, i):                       # setpoint towards the cruise speed of the ship_class
    F_2d124(m, i, s32(m.w(0x49DC + 0x6F * m.o(CLASS, i) + 0x16) << 8))


def F_45a3b(m, dmin):                    # the target is near and turns its back to me
    return 1 if m.w(DIST) < dmin and m.w(COS_J) < -50 else 0


def F_44b9c(m, i, d):                    # keep the distance d (else the speed of the target)
    if m.w(DIST) > d:
        F_4596c(m, i)
    elif m.w(DIST) < d:
        F_458e1(m, i)
    else:
        F_2d124(m, i, m.l(SETPOINT + 4 * m.b(TARGET + i)))


def F_476b7(m, i, j):
    """Manoeuvre 2 (break away) : first step, turn (0x43af5) ; then, beyond 3 radii
    of j -> random turn and end ; turn done -> new turn ; afterburner near the target (or 1 time
    in 10), else maximum speed."""
    if m.b(0xBEA8 + i) == 0:
        F_43af5(m, i, j, 40 if m.w(COS_I) > 80 else 10)
        F_46709(m, i)
        return
    if m16(m.o(RADIUS, j) * 3) < m.w(DIST):     # far enough : random turn and end
        F_43ed8(m, i, 8)
        F_465fb(m, i)
        return
    if F_45440(m, i):
        if m.w(COS_I) > 80:
            F_43af5(m, i, j, 40)
        elif m.w(COS_I) < -65 or random(m, 100) < 4:
            F_43ed8(m, i, 16)
    if (m.w(DIST) <= m.w(0x9E46) or random(m, 100) < 10) and F_44ee4(m, i):
        F_2f80d(m, i, 10)
    else:
        F_4596c(m, i)


def F_4754c(m, i, j, a):
    """Yaw of -35 / +35 alternately (pitch a / -a), cycle of 6 stages ; end at stage 12."""
    di = 1
    F_4596c(m, i)
    n = m.b(0xBEA8 + i)
    r = n - int(n / 6) * 6
    if r == 0:
        m.so(AIMED_YAW, i, -35)
        m.so(AIMED_PITCH, i, a)
    elif r == 3:
        m.so(AIMED_YAW, i, 35)
        m.so(AIMED_PITCH, i, -a)
    elif r in (1, 4):
        di = F_45440(m, i)
        m.so(0xC34E, i, 0)
    elif r in (2, 5):
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        di = 1 if m.o(0xC34E, i) >= 4 else 0
    if m.b(0xBEA8 + i) >= 12:
        F_465fb(m, i)
    if di:
        F_46709(m, i)


def F_47602(m, i, j):                    # manoeuvre 24
    F_4754c(m, i, j, 0)


def F_47304(m, i, j):
    """Manoeuvre 29 (chase) : cruise speed ; turn done -> aim at j ; shot."""
    F_4593e(m, i)
    di = 1 if m.o(AIMED_PITCH, i) == 0 and m.o(AIMED_YAW, i) == 0 else 0
    if di:
        F_27ead(m, i, j)
        F_281ac(m, i, j)
    F_45c3f(m, i, 0 if di else 1)


def F_46f4d(m, i, j):                    # manoeuvre 39 : aim at j at maximum speed
    if F_451dd(m, j):
        F_465fb(m, i)
        return
    F_4596c(m, i)
    if F_45440(m, i):
        F_281ac(m, i, j)
    if random(m, 100) < 4:
        F_43ed8(m, i, 5)


def F_470dc(m, i, j):                    # close in on j (distance radii) and shoot
    if F_45440(m, i):
        F_281ac(m, i, j)
    F_44b9c(m, i, m16(m16(m.o(RADIUS, i) * 6) + m.o(RADIUS, j)) >> 1)
    F_45c3f(m, i, 1)


def F_4712d(m, i, j):
    """Manoeuvre 40 : behind j and near -> 0x470dc ; else get above (j faces
    me) or behind him, at maximum speed."""
    if F_451dd(m, j):
        F_465fb(m, i)
    elif F_45a3b(m, m16(m.o(RADIUS, j) + 2000)):
        F_470dc(m, i, j)
    else:
        F_4596c(m, i)
        if F_45440(m, i):
            if m.w(COS_J) > 80:
                F_28268(m, i, j)
            else:
                F_28205(m, i, j)


def F_46ca9(m, i, j):                    # manoeuvre 12 : afterburner then half turn
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_2f80d(m, i, 10)
        F_46709(m, i)
    elif n == 1:
        if m.o(STATE, i) == -1:
            m.so(AIMED_YAW, i, 180)
            F_46709(m, i)
    elif F_45440(m, i):
        F_465fb(m, i)


def F_46fab(m, i, j):                    # manoeuvre 17 : quarter turn
    if m.b(0xBEA8 + i) == 0:
        m.so(AIMED_YAW, i, 90)
        F_46709(m, i)
    elif F_45440(m, i):
        F_465fb(m, i)


def F_46902(m, i, j):                    # manoeuvre 8 : two half turns in pitch
    F_4593e(m, i)
    n = m.b(0xBEA8 + i)
    if n in (0, 2):
        m.so(AIMED_PITCH, i, 180)
        F_46709(m, i)
    elif n == 1:
        if F_45440(m, i):
            F_46709(m, i)
        F_4593e(m, i)
    elif n == 3:
        if F_45440(m, i):
            F_465fb(m, i)
    else:
        F_465fb(m, i)


def F_46d0a(m, i, j):                    # manoeuvre 19 : afterburner until its end
    if m.b(0xBEA8 + i) == 0:
        F_2f80d(m, i, 10)
        F_46709(m, i)
    elif m.o(STATE, i) == -1:
        F_465fb(m, i)


def F_47372(m, i, j):                    # manoeuvres 27, 30, 36, 45
    if m.w(COS_J) < 80:
        F_47304(m, i, j)
    else:
        F_4712d(m, i, j)


def F_47397(m, i, j):
    """Manoeuvre 18 : against a type 13, 0x47372 ; else aim at j, cruise beyond 3 000
    (else setpoint towards 0), and shoot."""
    if m.o(TYPE, j) == 13:
        F_47372(m, i, j)
        return
    if F_45440(m, i):
        F_281ac(m, i, j)
    if m.w(DIST) > 3000:
        F_4593e(m, i)
    else:
        F_458e1(m, i)
    F_45c3f(m, i, 1)


def F_474d6(m, i, j):
    """Manoeuvre 37 : end beyond 2 000 ; below 700, afterburner (if possible), else
    maximum speed ; j ahead -> turn towards him (0x43af5, at most 20)."""
    if m.w(DIST) > 2000:
        F_465fb(m, i)
        return
    if m.w(DIST) < 700 and F_44ee4(m, i):
        F_2f80d(m, i, 10)
    else:
        F_4596c(m, i)
    if m.w(COS_I) > 0 and F_45440(m, i):
        F_43af5(m, i, j, mini(20, m.w(COS_I)))


def F_46e03(m, i, j):                    # manoeuvre 15 : half turn in yaw, on a random side
    F_4596c(m, i)
    if m.b(0xBEA8 + i) == 0:
        m.so(AIMED_YAW, i, m16((random(m, 2) * 2 - 1) * 180))
        F_46709(m, i)
    elif F_45440(m, i):
        F_465fb(m, i)


def F_473f4(m, i, j):                    # manoeuvre 31 : barrel roll (roll 45) while waiting for the shot
    if m.o(0xBB8E, i) > 0:
        m.so(AIMED_ROLL, i, 45)
    else:
        F_47304(m, i, j)


def F_47280(m, i, j):
    """Manoeuvre 41 : random turn, then afterburner ; turn started again while j is
    in the axis (cos > 95)."""
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_43ed8(m, i, 10)
        F_46709(m, i)
    elif n == 1:
        if F_45440(m, i):
            F_2f80d(m, i, 10)
            F_46709(m, i)
        else:
            F_4596c(m, i)
    elif m.o(STATE, i) == -1:
        F_465fb(m, i)
    elif m.w(COS_I) > 95:
        F_43ed8(m, i, 10)


def F_46fe6(m, i, j):                    # manoeuvre 23 : quarter turn on the other side
    if m.b(0xBEA8 + i) == 0:
        m.so(AIMED_YAW, i, -90)
        F_46709(m, i)
    elif F_45440(m, i):
        F_465fb(m, i)


def F_2f67e(m, i):                       # shot of the first weapon of category 11
    k = 0
    while k < m.b(_weapon(i, 0)):
        if m.w(_class(m.w(_weapon(i, k) + 1)) + 2) == 11:
            return F_2f228(m, i, k)
        k += 1
    return -1


def F_2f87d(m, i):                       # state 3 for 10 steps
    m.so(TIMER, i, 10)
    F_4588f(m, i, 3)


def F_44de3(m, n):                       # random(2 n) - n
    return m16(random(m, m16(n * 2)) - n)


def F_26bda(m, i):                       # long +0x1C of the ship_class (+1/3 if byte D1A2 > 8)
    v = m.l(_class(m.o(CLASS, i)) + 0x1C)
    if i < 10 and m.b(0xD1A2 + i) > 8:
        v = s32(v + ldiv(v, 3))
    return v


def F_4522e(m, i, lim):                  # yaw and pitch angles bounded to +-lim
    for a in (AIMED_YAW, AIMED_PITCH):
        if m.o(a, i) > lim:
            m.so(a, i, lim)
        elif m.o(a, i) < m16(-lim):
            m.so(a, i, -lim)


def F_27f90(m, i, j):                    # roll to align the top of i with that of j
    v = flight.normalise(m.t, [flight.dot(m.vec(TOP + 12 * i), m.vec(RIGHT + 12 * j)),
                             flight.dot(m.vec(TOP + 12 * i), m.vec(TOP + 12 * j)), 0])
    a = F_8bcb(m, v[1])
    if v[0] >= 0:
        a = m16(360 - a)
    return angle180(a)


def F_44018(m, i, d, c):
    """Set point towards c (long) : directly if the gap is covered in d / speed steps at
    the acceleration +0x1C ; else steps of 0x100 or of this acceleration."""
    q = (d & 0xFFFF) // (maxi(en_word(m.l(SETPOINT + 4 * i)), 1) & 0xFFFF)
    e = lmul(F_26bda(m, i), q)
    h = s32(e - abs(s32(c - m.l(SETPOINT + 4 * i))))
    if h <= 0:
        F_2d124(m, i, c)
    elif h < 0x3200:
        F_2d09b(m, i, 0x100)
    else:
        F_2d09b(m, i, F_26bda(m, i))


def _formation(m, i, p, j):              # 0x440ed : p is a vector
    flag = 0
    c = maxi(s32(m.l(SETPOINT + 4 * j) - 0x200), 0)
    t1 = [fmul(x, lmul(15, m.l(SETPOINT + 4 * j))) for x in m.vec(FRONT + 12 * j)]
    t2 = [s32(a + b) for a, b in zip(p, t1)]
    F_27e41(m, i, t2)
    cos1 = m.w(COS_I)
    F_27e41(m, i, p)
    if m.w(COS_I) < 0:
        F_2d124(m, i, 0)
        if cdiv(m.w(DIST), maxi(en_word(m.l(SETPOINT + 4 * j)), 1)) > 0x31:
            flag = 1
    elif m.w(DIST) > 175 and F_45440(m, i):
        flag = 1
    F_44018(m, i, m.w(DIST), c)
    if m.w(COS_I) > 85 and m.w(DIST) > 175:
        m.so(AIMED_ROLL, i, F_27f90(m, i, j))
    if flag:
        _aim_vec(m, i, 0, m.vec(VEC_TMP))
    if m.w(DIST) < 175:
        if cos1 > 90:                    # in place : axes and speed of j
            F_27bc4(m, j, i)
            F_2d1c9(m, i)
            F_2d124(m, i, m.l(SETPOINT + 4 * j))
            return
        _aim_vec(m, i, 0, t1)
    if m.w(DIST) < 600:
        F_4522e(m, i, 10)


def F_440ed(m, i, p, j):
    _formation(m, i, m.vec(p), j)


def F_459ae(m, j, k, out):               # point k ahead of j
    m.svec(out, [s32(a + fmul(c, s32((k & 0xFFFF) << 8)))
                 for a, c in zip(m.vec(pv(j)), m.vec(FRONT + 12 * j))])


def F_45299(m, case):
    """A friend (team 1) in flight : 0 any friend ; 1 friend not in order 5 within 16 000 of the player ;
    2 friend in mode 4 or 6."""
    for s in range(10):
        if m.o(TYPE, s) < 12 or m.o(STATE, s) == 9 or m.o(TEAM, s) != 1:
            continue
        if case == 0:
            return 1
        if case == 1 and m.o(0xAE4C, s) != 5 and F_27e1d(m, 0, s) < 16000:
            return 1
        if case == 2 and m.o(0xCDE2, s) in (4, 6):
            return 1
    if case == 1:
        F_2e008(m)
    return 0


def F_4573c(m, i, o):                    # new order
    if o == 5 and m.o(TEAM, i) == 1:
        F_45299(m, 1)
    F_457a6(m, i, -1)
    m.so(0xAE4C, i, o)


def F_453a9(m, i):
    """Flight (order 5) unless option 3077 is set or a type 13 of the team is there
    (aggressiveness 0, end of the manoeuvre) ; returns 1 if it is ordered."""
    found = m.w(0x3077) != 0 or any(
        m.o(TYPE, s) == 13 and m.o(STATE, s) != 9 and m.o(TEAM, s) == m.o(TEAM, i)
        for s in range(10))
    if found:
        m.sb(AGGRESSION + i, 0)
        F_465fb(m, i)
        return 0
    F_4573c(m, i, 5)
    if i == m.w(0x662C):
        F_24410(m, i, 9)
    return 1


def F_4680a(m, i, j):                    # manoeuvre 4 : maximum speed, C34E steps
    F_4596c(m, i)
    n = m.o(0xC34E, i)
    m.so(0xC34E, i, n - 1)
    if n < 1:
        F_465fb(m, i)


def F_468c3(m, i, j):                    # manoeuvre 5 : cruise speed for one step
    F_4593e(m, i)
    if m.o(0xC34E, i) == 0:
        m.so(0xC34E, i, 2)
    m.so(0xC34E, i, m.o(0xC34E, i) - 1)
    if m.o(0xC34E, i) <= 1:
        F_465fb(m, i)


def F_47238(m, i, j):                    # manoeuvre 6 : aim, decoy if j is ahead and near
    F_4596c(m, i)
    if F_45440(m, i):
        F_281ac(m, i, j)
    if m.w(COS_I) > 75 and m.w(DIST) < 6000:
        F_2f67e(m, i)
        F_465fb(m, i)


def F_46d45(m, i, j):                    # manoeuvres 7, 20 : wide turn then afterburner
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_43ed8(m, i, 90)
        F_46709(m, i)
    elif n == 1:
        if F_45440(m, i):
            F_2f80d(m, i, 10)
            F_46709(m, i)
        else:
            F_4596c(m, i)
    elif n == 2 and m.o(STATE, i) == -1:
        F_465fb(m, i)


def F_46988(m, i, j):                    # manoeuvre 9 : states 5 then 3
    di = 1
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_4588f(m, i, 5)
    elif n in (1, 3):
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        di = 1 if m.o(0xC34E, i) > 3 else 0
        if di and n == 1:
            m.so(0xC34E, i, 0)
        elif di:
            F_465fb(m, i)
    elif n == 2:
        F_2f87d(m, i)
    if di:
        F_46709(m, i)


def F_46a25(m, i, j):
    """Manoeuvre 10 (11 stages) : get ahead of j (point at 2 x distance on his axis), at his
    speed ; manoeuvre 43 if far ; shots ; ends in manoeuvre 14."""
    di = 1
    n = m.b(0xBEA8 + i)
    if n == 0:
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        if m.o(0xC34E, i) < 4:
            F_2d124(m, i, m.l(SETPOINT + 4 * j))
            k = s32(m16(m.w(DIST) << 1))
            _aim_point(m, i, [s32(a + fmul(c, k))
                                for a, c in zip(m.vec(pv(j)), m.vec(FRONT + 12 * j))])
            di = 0
        else:
            m.so(0xC34E, i, 0)
    elif n == 1:
        F_2d1c9(m, i)
        if not F_45a3b(m, 1000):
            F_45841(m, i, 0x2B)
            m.sb(0xBEA8 + i, 10)
            di = 0
    elif n == 3:
        d = s32(m.l(SETPOINT + 4 * i) - m.l(SETPOINT + 4 * j))
        if s32(abs(d)) < 0x200:
            F_2d124(m, i, m.l(SETPOINT + 4 * j))
            di = 0
    elif n == 4:
        F_4588f(m, i, 5)
    elif n == 5:
        F_2d1c9(m, i)
        F_281ac(m, i, j)
    elif n in (6, 9):
        di = F_45440(m, i)
    elif n == 7:
        if m.w(COS_I) > 85:
            F_2ea1d(m, i, j)
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        if m.o(0xC34E, i) <= 5:
            di = 0
    elif n == 8:
        F_43ed8(m, i, 35)
    elif n == 10:
        F_4588f(m, i, -1)
        F_45841(m, i, 0xE)
    if di:
        F_46709(m, i)


def F_46bfe(m, i, j):                    # manoeuvre 11 : turn, wait, aim if j turns his
    di = 1                               #  back to me (state 5)
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_43ed8(m, i, 90)
    elif n == 1:
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        di = 1 if m.o(0xC34E, i) > 2 else 0
    elif n == 2:
        di = 1 if m.w(COS_J) <= 80 else 0
        if not di:
            F_465fb(m, i)
        else:
            F_4588f(m, i, 5)
            F_281ac(m, i, j)
    elif n == 3:
        if F_45440(m, i):
            F_465fb(m, i)
    if di:
        F_46709(m, i)


def F_4666f(m, i, j):                    # manoeuvre 13 : 20 steps of random swerves
    m.so(0xC34E, i, m.o(0xC34E, i) + 1)
    if m.o(0xC34E, i) > 20:
        F_465fb(m, i)
        return
    F_4596c(m, i)
    if F_45440(m, i):
        r = random(m, 2)
        if r == 0:
            m.so(AIMED_YAW, i, m16(F_44de3(m, 6) * 5))
        elif r == 1:
            m.so(AIMED_PITCH, i, m16(F_44de3(m, 6) * 5))
        else:
            m.so(AIMED_ROLL, i, m16(F_44de3(m, 10) * 5))


def F_46db4(m, i, j):                    # manoeuvre 14 : half barrel roll
    if m.b(0xBEA8 + i) == 0:
        F_46709(m, i)
        m.so(AIMED_ROLL, i, m16((random(m, 2) * 2 - 1) * 180))
    elif m.o(AIMED_ROLL, i) == 0:
        F_465fb(m, i)
    else:
        F_4596c(m, i)


def F_46e55(m, i, j):                    # manoeuvre 16 : turns and afterburners (6 stages)
    di = 1
    n = m.b(0xBEA8 + i)
    if n == 0:
        m.so(AIMED_YAW, i, m16((random(m, 2) * 2 - 1) * 120))
        F_2f80d(m, i, 5)
    elif n == 1:
        di = F_45440(m, i)
        F_4596c(m, i)
    elif n == 2:
        F_2f87d(m, i)
        m.so(AIMED_YAW, i, m16((random(m, 2) * 2 - 1) * 45))
    elif n == 3:
        di = 1 if F_2d1ed(m, i) <= m.w(_class(m.o(CLASS, i)) + 0x16) else 0
    elif n == 4:
        di = F_45440(m, i)
    elif n == 5:
        F_2f80d(m, i, 10)
    elif F_44ee4(m, i):
        F_465fb(m, i)
    if di:
        F_46709(m, i)


def F_477c6(m, i, j):                    # manoeuvre 21
    F_453a9(m, i)


def F_46884(m, i, j):                    # manoeuvre 22 : missile beyond 1 500
    k = F_46513(m, i) if m.w(DIST) > 1500 else -1
    if k != -1:
        F_2f228(m, i, k)
    F_4596c(m, i)
    F_465fb(m, i)


def F_47021(m, i, j):                    # manoeuvre 25 : state 5, pitch 15 then -30
    n = m.b(0xBEA8 + i)
    if n == 0:
        F_4588f(m, i, 5)
        F_46709(m, i)
    elif n == 1:
        m.so(AIMED_PITCH, i, 15)
        if percent(m) < 50:
            F_46709(m, i)
    else:
        m.so(AIMED_PITCH, i, -30)
        if percent(m) < 50:
            m.so(0xC34E, i, m.o(0xC34E, i) + 1)
            if m.o(0xC34E, i) < 10:
                m.sb(0xBEA8 + i, 1)
            else:
                F_465fb(m, i)


def F_471a4(m, i, j):                    # manoeuvre 28 : chase, random decoy
    if F_45440(m, i):
        F_281ac(m, i, j)
    F_4593e(m, i)
    for s in range(10):
        if m.b(0xC30E + s) == i and m.o(TYPE, s) == 11:
            F_45841(m, i, 0x1D)
            return
    cj = m.w(COS_J)
    if m.w(COS_I) > 85 and m.w(DIST) < 6000 and (cj > 80 or cj < -80) and random(m, 5) == 0:
        F_2f67e(m, i)
        F_465fb(m, i)


def F_47420(m, i, j):                    # manoeuvre 32 : retaliation against a type 11 aiming at me
    if not F_45589(m, i):
        F_465fb(m, i)
        return
    c = m.w(0xCA4A)
    F_27ead(m, i, c)
    if m.w(COS_I) < 0:
        F_45841(m, i, 16)
        F_46e55(m, i, j)
    elif m.w(COS_I) < 80:
        F_45841(m, i, 12)
        F_46ca9(m, i, j)
    else:
        F_281ac(m, i, c)
        if m.w(DIST) < 8000:
            F_2ea1d(m, i, m.b(TARGET + i))


def F_474ac(m, i, j):                    # manoeuvre 33 : aim at j at maximum speed
    F_4596c(m, i)
    if F_45440(m, i):
        F_281ac(m, i, j)


def F_47617(m, i, j):                    # manoeuvre 34
    F_4754c(m, i, j, 35)


def F_46722(m, i, j):                    # manoeuvre 35 (4 stages)
    n = m.b(0xBEA8 + i)
    if n == 0:
        if m.w(DIST) >= 750:
            m.so(0xC34E, i, m.o(0xC34E, i) + 1)
            if m.o(0xC34E, i) <= 10:
                return
        F_46709(m, i)
        m.so(0xC34E, i, 0)
    elif n == 1:
        F_43ed8(m, i, 45)
        F_46709(m, i)
    elif n == 2:
        m.so(0xC34E, i, m.o(0xC34E, i) + 1)
        if m.o(0xC34E, i) > 5:
            m.sb(0xBEA8 + i, 0)
            m.so(0xC34E, i, 0)
        if m.w(COS_J) < 75:
            F_46709(m, i)
    elif n == 3:
        _aim_vec(m, i, 0, m.vec(VEC_TMP))
        F_2d124(m, i, 0x500)
        if m.w(COS_I) > 10:
            F_45841(m, i, 0x1A)
        if m.w(DIST) > 1500 or m.w(COS_J) > 80:
            F_465fb(m, i)


def F_4762d(m, i, j):                    # manoeuvre 38 : zigzags of 20 degrees, 8 stages
    F_4596c(m, i)
    if F_45440(m, i):
        m.so(0xC34E, i, m.o(0xC34E, i) - 1)
        if m.o(0xC34E, i) <= 0:
            n = m.b(0xBEA8 + i)
            r = n - int(n / 4) * 4
            if r == 0:
                m.so(AIMED_YAW, i, -20)
            elif r == 2:
                m.so(AIMED_YAW, i, 20)
            elif r in (1, 3):
                m.so(AIMED_ROLL, i, 20)
            m.so(0xC34E, i, 4)
            F_46709(m, i)
    if m.b(0xBEA8 + i) > 8:
        F_465fb(m, i)


def F_4661e(m, i, j):
    """Manoeuvre 42 : aim at j and full barrel roll ; the end (state of j == 9) never comes :
    the code compares (state == 0) with 9."""
    if F_45440(m, i):
        _aim_point(m, i, m.vec(pv(j)))
        m.so(AIMED_ROLL, i, 360)


def F_46834(m, i, j):                    # manoeuvre 43 : in formation 900 ahead of j
    p = [s32(a + fmul(c, 900 << 8)) for a, c in zip(m.vec(pv(j)), m.vec(FRONT + 12 * j))]
    _formation(m, i, p, j)
    if F_45a3b(m, 1000):
        F_45841(m, i, m.b(0xBEA8 + i))   # (sic : the number of the stage)


def _nothing(m, i, j):                      # manoeuvres 0, 1
    pass


def _finish(m, i, j):                     # manoeuvres 3, 46
    F_465fb(m, i)


def F_4779e(m, i, j):                    # manoeuvre 44
    m.sb(AGGRESSION + i, 0)
    F_465fb(m, i)


# manoeuvre -> function (table of pointers DGROUP:38BB, 47 entries)
MANOEUVRES = {0: _nothing, 1: _nothing, 2: F_476b7, 3: _finish, 4: F_4680a, 5: F_468c3, 6: F_47238,
              7: F_46d45, 8: F_46902, 9: F_46988, 10: F_46a25, 11: F_46bfe, 12: F_46ca9,
              13: F_4666f, 14: F_46db4, 15: F_46e03, 16: F_46e55, 17: F_46fab, 18: F_47397,
              19: F_46d0a, 20: F_46d45, 21: F_477c6, 22: F_46884, 23: F_46fe6, 24: F_47602,
              25: F_47021, 26: F_470dc, 27: F_47372, 28: F_471a4, 29: F_47304, 30: F_47372,
              31: F_473f4, 32: F_47420, 33: F_474ac, 34: F_47617, 35: F_46722, 36: F_47372,
              37: F_474d6, 38: F_4762d, 39: F_46f4d, 40: F_4712d, 41: F_47280, 42: F_4661e,
              43: F_46834, 44: F_4779e, 45: F_47372, 46: _finish}


def F_477e8(m, i):
    """Execution of the current manoeuvre towards the target ; too near (safety distance
    9E46, radii) -> manoeuvre 2 ; else random end (byte 388C + manoeuvre, in %)."""
    c = m.b(TARGET + i)
    old = m.o(MANOEUVRE, i)
    m.sb(0x9E44, m.b(0x388C + old))
    F_27ead(m, i, c)
    d = m.w(DIST)
    r = m16(m.o(RADIUS, i) << 2) if m.w(COS_J) < 0 else m16(m.o(RADIUS, i) * 6)
    F_465f0(m, m16(r + m.o(RADIUS, c)) >> 1)
    man = m.o(MANOEUVRE, i)
    if F_451dd(m, c):
        if man == 2:
            F_476b7(m, i, c)
        elif man in (0x19, 0x2A):
            MANOEUVRES[man](m, i, c)
        else:
            F_465fb(m, i)
    elif 0 <= man < 0x2F:
        MANOEUVRES[man](m, i, c)
    else:
        F_465fb(m, i)
    if d < m.w(0x9E46):
        F_45865(m, i, 2)
    elif m.o(MANOEUVRE, i) == old and random(m, 100) < (m.b(0x9E44) & 0xFF):
        F_465fb(m, i)


# --- shots (1135, 110B) -------------------------------------------------------------------------------
def _weapon(i, k):                         # slot k of i : +1 type, +3 starting point, +5 ready
    return 0xC472 + 0x33 * i + 5 * k


def _class(typ):                        # record of the ship_class (DGROUP:49DC, 0x6F bytes)
    return 0x49DC + 0x6F * typ


def F_2e92d(m, a, t):                    # first object (< 0x40) fired by a, of type t
    for s in range(0x40):
        if m.b(0xC30E + s) == a and m.o(TYPE, s) == t:
            return s
    return -1


def F_2e960(m, a, t, c):                 # the same among 0-9, with target c (-1 : any)
    for s in range(10):
        if m.b(0xC30E + s) == a and m.o(TYPE, s) == t and (c == -1 or m.b(TARGET + s) == c):
            return s
    return -1


def _project(m, a, b):                  # 0x27613 : b x (|a| . cos(a, b))
    r = fmul(s32(m.t.length(a)), flight.dot(b, flight.normalise(m.t, a)))
    return [fmul(c, r) for c in b]


def F_27613(m, a, b, out):
    m.svec(out, _project(m, m.vec(a), m.vec(b)))


def F_27c33(m, i):
    d, h, a = flight.reorthonormalise(m.t, *[m.vec(x + 12 * i) for x in (RIGHT, TOP, FRONT)])
    for x, v in zip((RIGHT, TOP, FRONT), (d, h, a)):
        m.svec(x + 12 * i, v)


def _orient(m, s, p):                  # 0x26c3a : nose of s towards point p
    v = [s32(a - b) for a, b in zip(p, m.vec(pv(s)))]
    while True:                          # 0x8fd6 : halves until |c| <= 0xF00
        v = [c >> 1 for c in v]
        if all(-0xF00 <= c <= 0xF00 for c in v):
            break
    m.svec(FRONT + 12 * s, v)
    F_27c33(m, s)


def F_27ae2(m, i):                       # axes of the world, rotations zero
    m.svec(RIGHT + 12 * i, [256, 0, 0])
    m.svec(TOP + 12 * i, [0, 256, 0])
    m.svec(FRONT + 12 * i, [0, 0, 256])
    for a in (0xD1AC, 0xBD9A, 0xBF42):
        m.so(a, i, 0)


def F_27bc4(m, i, s):                    # axes of s = axes of i
    for a in (RIGHT, TOP, FRONT):
        m.svec(a + 12 * s, m.vec(a + 12 * i))


def F_284c7(m, i, n, p):
    """Starting point n (DGROUP:6302, 3 words) in the frame of i -> p (integer products)."""
    o = [m.w(0x6302 + 6 * n + 2 * k) for k in range(3)]
    ax = [m.vec(a + 12 * i) for a in (RIGHT, TOP, FRONT)]
    m.svec(p, [s32(c + sum(lmul(o[k], ax[k][x]) for k in range(3)))
               for x, c in enumerate(m.vec(pv(i)))])


def F_28668(m, n, s, i):
    F_284c7(m, i, n, pv(s))
    m.sb(0xC30E + s, i)                  # shooter


def F_26ad0(m, s):                       # speed of the ship_class (+1/3 if byte D1A2 > 8)
    v = m.w(_class(m.o(CLASS, s)) + 0x14)
    if s < 10 and m.b(0xD1A2 + s) > 8:
        v = m16(v + cdiv(v, 3))
    return v


REPLACEMENTS = {0x23: 0x22, 0x25: 0x24, 0x27: 0x26, 0x2B: 0x29, 0x2C: 0x2F, 0x31: 0x30,
                0x32: 0x30}


def F_2cacc(m, s, typ, shooter):
    """Record of object s from the ship_class typ (projectiles : types 8 and 11)."""
    if typ == 0x3B:
        m.so(CLASS, s, 0x3B)
        m.so(TYPE, s, 4)
        return
    if m.l(_class(typ) + 0x67) == 0:   # (long +0x67 zero : neighbouring ship_class)
        typ = REPLACEMENTS.get(typ, typ)
    rec = _class(typ)
    m.so(CLASS, s, typ)
    m.so(TYPE, s, m.w(rec + 2))
    m.sl(0xC754 + 4 * s, m.l(0x5901) if typ == 0x28 else m.l(rec + 0x67))
    F_27ae2(m, s)
    m.so(RADIUS, s, m.w(rec + 4))
    m.so(0xC0BA, s, m.w(rec + 6))
    m.so(0xC6D2, s, m.w(rec + 8))
    m.so(0xC9BA, s, m.w(rec + 0x26))
    for a in (0xC17A, 0xB7CA, 0xBEB2):
        m.so(a, s, 0)
    m.sb(0xC30E + s, shooter)
    m.sb(0xC078 + s, -1)
    if m.o(TYPE, s) >= 11:
        m.so(0xBB02, s, 0)
        m.sb(TARGET + s, -1)
        if m.o(TYPE, s) >= 12:
            _record_ship(m, s, rec)
        return
    if m.w(rec + 0x18) == 0:
        m.so(0xBB02, s, m.w(rec + 0x22))
    else:
        m.so(0xC28E, s, 1)
        m.so(0xB976, s, 0)
        F_2b534(m, s)


def F_286e6(m, s):
    """End of object s : removed from the screen and from the lists (DGROUP:7A6, wingman 662C, table 6610
    of 20 bytes) ; a ship (0-9) is also reset (team 2, pilot, manoeuvre,
    flags) ; type 0."""
    if s == -1:
        return
    m.so(SCREEN_X, s, -0x7FFF)
    m.so(0xB862, s, 0)
    for a in (0x7A6, 0x662C):
        if m.w(a) == s:
            m.sw(a, -1)
    for k in range(20):
        if m.b(0x6610 + k) == s:
            m.sb(0x6610 + k, -1)
            break
    if s < 10:
        if m.o(TYPE, s) == 13:           # (images of type 13 freed, pointer null or not)
            m.display(0x70C4, 0xC754 + 4 * s)
        m.so(TEAM, s, 2)
        m.sb(0xD1A2 + s, -1)
        m.sb(0xD236 + s, -1)
        m.so(MANOEUVRE, s, -1)
        F_44e3f(m, s)
        m.so(0xBFE0, s, -1)
    m.so(TYPE, s, 0)
    m.sl(0xC754 + 4 * s, 0)


def F_2b534(m, s):
    """Step of the animation script of s (word +0x18 of the ship_class ; one step every +0x22, counter
    C28E, index B976) : 0x9xxx jump (sound effect 0xD for the classes 0x2B / 0x2C on the screen),
    0xAxxx end of the object (0x286e6) ; else bits 10-11 : size C6D2 +- size / 64 x (bits 0-5), else
    image BB02 = bits 0-5 ; flags B7CA = bits 6-7 / 4."""
    cl = m.o(CLASS, s)
    script = m.w(_class(cl) + 0x18) & 0xFFFF
    if script == 0:
        return
    m.so(0xC28E, s, m.o(0xC28E, s) - 1)
    if m.o(0xC28E, s) > 0:
        return
    m.so(0xC28E, s, m.w(_class(cl) + 0x22))
    word = m.w(script + 2 * m.o(0xB976, s)) & 0xFFFF
    if word & 0xF000 == 0x9000:
        m.so(0xB976, s, word & 0xFFF)
        word = m.w(script + 2 * m.o(0xB976, s)) & 0xFFFF
        if m.o(SCREEN_X, s) != -0x7FFF and m.o(CLASS, s) in (0x2C, 0x2B):
            F_84b2(m, 0xD, s, -1)
    elif word & 0xF000 == 0xA000:
        F_286e6(m, s)
        return
    if word & 0xC00 == 0x400:
        m.so(0xC6D2, s, m.o(0xC6D2, s) + m16(((m.o(0xC6D2, s) & 0xFFFF) >> 6) * (word & 0x3F)))
    elif word & 0xC00 == 0x800:
        m.so(0xC6D2, s, m.o(0xC6D2, s) - m16(((m.o(0xC6D2, s) & 0xFFFF) >> 6) * (word & 0x3F)))
    else:
        word &= 0x3F
        m.so(0xBB02, s, word)
    m.so(0xB7CA, s, (word & 0xC0) >> 2)
    m.so(0xB976, s, m.o(0xB976, s) + 1)


def F_2c8b0(m, s, typ, shooter):
    if s != -1:
        F_2cacc(m, s, typ, shooter)
        m.svec(pv(s), [0, 0, 0])
        m.svec(SPEED + 12 * s, [0, 0, 0])
    return s


def F_2c945(m, typ, shooter):             # object of type 11 : free place among 1-9, team 2
    s = next((s for s in range(1, 10) if m.o(TYPE, s) == 0), -1)
    m.sw(0x6607, s)
    if s != -1:
        F_2c8b0(m, s, typ, shooter)
        m.so(TEAM, s, 2)
    return s


def F_2c918(m, typ, shooter):             # projectile : free place among 10-60
    s = -1
    for k in range(10, 61):
        if m.o(TYPE, k) == 0:
            m.so(SCREEN_X, k, -0x7FFF)
            s = k
            break
    if s == -1 and shooter == 0:
        s = next((k for k in range(0x22, 0x2A) if m.o(TYPE, k) == 4), -1)
    return F_2c8b0(m, s, typ, shooter)


def F_2c972(m, b, cat):                  # a ready weapon of category cat ?
    for k in range(max(m.b(b), 0)):
        if m.w(_class(m.w(b + 1 + 5 * k)) + 2) == cat and m.b(b + 5 + 5 * k) == 0:
            return 1
    return 0


def F_2c9c0(m, i, k):
    """Removes weapon k from the list of i ; player : if no weapon of this category is ready
    any more, new selection (0x24f77 guns : outside the model ; 0x24fad missiles, decoys)."""
    b = _weapon(i, 0)
    typ = m.w(b + 1 + 5 * k)
    cat = m.w(_class(typ) + 2)
    n = m.b(b)
    if n - 1 > k:
        for d in range(k, n - 1):
            m.sw(b + 1 + 5 * d, m.w(b + 6 + 5 * d))
            m.sw(b + 3 + 5 * d, m.w(b + 8 + 5 * d))
            m.sb(b + 5 + 5 * d, m.b(b + 10 + 5 * d))
        m.sb(b + 5 * n + 5, 1)
    m.sb(b, n - 1)
    if i == 0:
        if not F_2c972(m, b, cat):
            if cat == 8:
                m.display(0x24F77)
            else:
                m.sw(0x6632, -1)
                F_24fad(m, typ)
        if F_22029(m, 0) == 1:
            m.display(0x221A9)


def F_24e80(m, s, cur):
    """The gun type after cur among the guns (ship_class +2 = 8) of the slots of s : the first gun type if
    cur is not one (or 0x80) ; after the last type 0x80 (all the guns), unless there is only one type."""
    first, found = -1, 0
    for k in range(_s8(m.b(0xC472 + 0x33 * s))):
        typ = m.w(_weapon(s, k) + 1)
        if m.w(_class(typ) + 2) != 8:
            continue
        if first == -1:
            first = typ
        if not found:
            if typ == cur:
                found = 1
        elif typ != cur:
            return typ
    if found and first != cur:
        return 0x80
    return first


def F_24f0c(m, s, t):
    """The guns of s of type t (0x80 : all) ready (+5 = 0), the others not (1) -> t, or -1 if none."""
    found = 0
    for k in range(_s8(m.b(0xC472 + 0x33 * s))):
        e = _weapon(s, k)
        typ = m.w(e + 1)
        if m.w(_class(typ) + 2) != 8:
            continue
        if typ == t or t == 0x80:
            m.sb(e + 5, 0)
            found = 1
        else:
            m.sb(e + 5, 1)
    return t if found else -1


def F_24f77(m):
    """G again (the left screen in the weapons) : the next gun type (6630) ; the screen redrawn (0x221a9(0))."""
    m.sw(0x6630, F_24f0c(m, 0, F_24e80(m, 0, m.w(0x6630))))
    if F_22029(m, 0) == 1:
        import radio
        radio.F_221a9(m, 0)


def F_24fad(m, t):
    """Chosen weapon of the player (6632) : without a choice, the first of type t (t = -1 : none), else
    the first that is not a gun ; with a choice, the next one (looping) that is neither a
    gun nor of the same type (byte +5 : 1 the old one, 0 the new one) ; display (0x221a9) if
    the screen is in mode 1."""
    n = m.b(_weapon(0, 0))
    j = _byte8(m.b(0x6632) + 1)
    if j >= n:
        j = 0
    if m.w(0x6632) == -1:
        if t != -1:
            j = 0
            while j < n:
                if m.w(_weapon(0, j) + 1) == t:
                    m.sb(_weapon(0, j) + 5, 0)
                    m.sw(0x6632, j)
                    break
                j += 1
        if m.w(0x6632) == -1:
            j = 0
            while j < n:
                if m.w(_class(m.w(_weapon(0, j) + 1)) + 2) != 8:
                    m.sb(_weapon(0, j) + 5, 0)
                    m.sw(0x6632, j)
                    break
                j += 1
    else:
        begin = j
        while j != m.w(0x6632):
            typ = m.w(_weapon(0, j) + 1)
            if m.w(_class(typ) + 2) != 8 and m.w(_weapon(0, m.w(0x6632)) + 1) != typ:
                m.sb(_weapon(0, m.w(0x6632)) + 5, 1)
                m.sb(_weapon(0, j) + 5, 0)
                m.sw(0x6632, j)
                break
            j = _byte8(j + 1)
            if j >= n:
                j = 0
            if j == begin:
                break
    if F_22029(m, 0) == 1:
        m.display(0x221A9)


def F_2244c(m, k):
    """Weapon k of the player launched : departure of the weapon in the cockpit (8D9E type, 76D image (-1 without
    cockpit : 769 | 76B = 0), 8CC2 / 8CC4 position : attachment point 6452 + 4 x attachment, + 8DE6
    / 8DE8 ; 76E = 3, 76F = 0), weapon removed (0x2c9c0), no more chosen weapon (6632 = -1)."""
    a = _weapon(0, k)
    typ = m.w(a + 1)
    m.sw(0x8D9E, typ)
    m.sb(0x76D, ((typ & 0xFF) + 0xE8) * 2 + 1)
    h = m.w(a + 3)
    m.sw(0x8CC2, m.w(0x8DE6) + m.w(0x6452 + 4 * h))
    m.sw(0x8CC4, m.w(0x8DE8) + m.w(0x6454 + 4 * h))
    m.sb(0x76E, 3)
    m.sb(0x76F, 0)
    if m.w(0x769) | m.w(0x76B) == 0:
        m.sb(0x76D, 0xFF)
    F_2c9c0(m, 0, k)
    m.sw(0x6632, -1)
    F_24fad(m, typ)


def snd(m, rec, flags, vol, pan, ident, prio):
    """0x8465 : a sound effect if [654] (driver 0xb343 : its handle)."""
    if m.w(0x654) == 0:
        return 0
    return m.sound(rec, flags, vol, pan, ident, prio)


def F_84b2(m, sound, s, prio):
    """Sound effect sound for object s : volume according to the distance to the camera (DGROUP:AC9E ; nothing
    below 10), pan by the axis B192 (0x40 - rel.B192 / 4, rel normalised), id s (guns : 0x40 + a counter's
    bit) ; record 0x516 + 8 sound ; the driver (0xb343, outside the model) returns a handle, stored at
    8A8C + 4 s (m.sound)."""
    if m.w(0x772C) == 0 or m.w(0x654) == 0:
        return
    sound = _byte8(sound)                  # (a signed byte : the high byte of the argument ignored)
    rel = [s32(a - b) for a, b in zip(m.vec(pv(s)), m.vec(0xAC9E))]
    v = maxi(0, m16(0x7F - (ldiv(s32(m.t.length(rel)), 500) >> 8)))
    if v < 10:
        return
    ident = s
    if sound == 8:                         # guns : two channels (0x40 + counter & 1)
        ident = 0x40 + (m.w(0x8A82) & 1)
        m.sw(0x8A82, m.w(0x8A82) + 1)
    u = flight.normalise(m.t, rel)          # pan : 0x40 - (rel.B192) / 4
    pan = m16(0x40 - (s32(flight.dot(u, m.vec(0xB192)) << 6) >> 8))
    m.sl(0x8A8C + 4 * s, m.sound(0x516 + 8 * sound, 0, v, pan, ident, prio))


def F_2f782(m, i, k, typ, delay):
    """Launch of missile k of i : free object (10-60) of ship_class typ, axes of the shooter, at the
    starting point of the weapon, speed zero ; delay (BB8E, byte AE75 ; -1 : 20 steps) ; the weapon is
    removed from the list. Returns the number of the missile or -1."""
    k = _byte8(k)
    s = F_2c918(m, typ, i)
    if s == -1:
        return -1
    F_27bc4(m, i, s)
    F_28668(m, m.w(_weapon(i, k) + 3), s, i)
    if delay == -1:
        delay = 0x14
    m.sb(0xAE75 + s, delay)
    m.so(0xBB8E, s, _byte8(delay))
    if i == 0:
        F_2244c(m, k)                    # (the player : the cockpit's display, the weapon removed)
    else:
        F_2c9c0(m, i, k)
    return s


def F_303cf(m, i):
    """Missile of i (the player : Return, a missile chosen) : the first weapon of category 0xA (its ship_class
    +2) ready (+5 = 0), launched with a delay of 20 steps (0x2f782). Returns the missile, or -1."""
    for k in range(_byte8(m.b(0xC472 + 0x33 * i))):
        a = _weapon(i, k)
        typ = m.w(a + 1)
        if m.w(_class(typ) + 2) == 0xA and m.b(a + 5) & 0xFF == 0:
            return F_2f782(m, i, k, typ, 0x14)
    return -1


def F_2f228(m, i, k):
    """Shot of weapon k of i : projectile created (type 8 : gun, 11 : decoys, mines...) at the
    starting point of the weapon, speed of the shooter projected on its axis + own speed ; returns its number."""
    a = _weapon(i, k)
    typ = m.w(a + 1)
    cat = m.w(_class(typ) + 2)
    speed = 10
    if typ == 0x1B:
        typ, cat = 0x18, 8
    if cat == 10:
        return F_2f782(m, i, k, typ, -1)
    s = F_2c945(m, typ, i) if cat == 11 else F_2c918(m, typ, i)
    if s == -1:
        return -1
    rec = _class(typ)
    F_27bc4(m, i, s)
    if cat == 8:
        m.so(0xC17A, s, m.w(rec + 0x10))
        speed = m.w(_class(m.o(CLASS, s)) + 0x14)
        m.so(0xBE3A, i, m.o(0xBE3A, i) - m.w(rec + 0xA))      # energy
    F_28668(m, m.w(a + 3), s, i)
    m.so(0xBB8E, s, m.w(rec + 0xC))
    m.svec(SPEED + 12 * s, _project(m, m.vec(SPEED + 12 * i), m.vec(FRONT + 12 * s)))
    if cat == 8:                         # nose towards the point within range ahead of the shooter
        d = m16(lmul(s32(m.l(rec + 0xC) + 5), m.w(rec + 0x14)))
        _orient(m, s, [s32(p + fmul(c, s32(d << 8)))
                         for p, c in zip(m.vec(pv(i)), m.vec(FRONT + 12 * i))])
    v = [fmul(c, s32(speed << 8)) for c in m.vec(FRONT + 12 * s)]
    m.svec(SPEED + 12 * s, [s32(x + y) for x, y in zip(v, m.vec(SPEED + 12 * s))])
    if cat == 11:
        v = [fmul(c, 0xA00) for c in m.vec(TOP + 12 * i)]
        m.svec(SPEED + 12 * s, [s32(x + y) for x, y in zip(v, m.vec(SPEED + 12 * s))])
        if i == 0:
            F_2244c(m, k)
        else:
            F_2c9c0(m, i, k)
        m.so(STATE, s, -1)
        m.so(MANOEUVRE, s, -1)
        m.so(0xC364, s, 1)
        m.so(0xBB8E, s, 5)
        m.sb(0xAE75 + s, 0x14)
        if typ == 0x1C:                  # guided : aims at the predicted position of the target
            F_2d1c9(m, s)
            m.sb(TARGET + s, m.b(TARGET + i))
            m.so(0xBB8E, s, 1)
            m.sl(SETPOINT + 4 * s, s32(F_26ad0(m, s) << 8))
            c = m.b(TARGET + s)
            if c != -1:
                rel = [s32(b - a) for a, b in zip(m.vec(pv(i)), m.vec(pv(c)))]
                q = ldiv(s32(m.t.length(rel)), F_26ad0(m, s))
                _orient(m, s, [s32(p + fmul(w, q))
                                 for p, w in zip(m.vec(pv(c)), m.vec(SPEED + 12 * c))])
        elif typ in (0x1D, 0x1F):
            m.sb(TARGET + s, m.b(TARGET + i))
        elif typ == 0x1E:
            m.so(0xBB8E, s, 0xF)
            m.sb(TARGET + s, -1)
    if i != 0:
        m.so(0xBB8E, i, 0xC)             # delay before the next shot
    elif cat == 8:
        m.so(0xBB8E, 0, m.b(0xD42 + typ))
    if 0x18 <= typ <= 0x1F:
        F_84b2(m, 8 if typ < 0x1A else (5 if typ < 0x1C else 1), s, 9)
    return s


def _push(m, i, s, v, k):             # 0x2e9a6 : speed of s along v (+ k)
    v = flight.normalise(m.t, v)
    w = _project(m, m.vec(SPEED + 12 * i), v)
    m.svec(SPEED + 12 * s, [s32(fmul(c, s32(m16(k) << 8)) + x) for c, x in zip(v, w)])


THRESHOLDS_CANNON = {0x18: 70, 0x19: 80, 0x1A: 85, 0x1B: 10}    # minimum cosine (x 100)


def F_2ea1d(m, i, t):
    """Shots of i at t : each weapon within range (range of the ship_class, reduced if t moves away) ;
    guns if the delay BB8E has elapsed and the nose is on t ; type 11 (decoys...) one time in 19 and
    at random according to the distance. Missiles : contradictory conditions (cos_i >= -50 then
    < -50), never launched here."""
    ready = m.o(0xBB8E, i) <= 0
    F_27ead(m, i, t)
    dist = m.w(DIST)
    rel = m16(ldiv(lmul(m.w(COS_J), m.l(SETPOINT + 4 * t)), 100) >> 8)
    other = 1 if random(m, 19) == 0 and random(m, 7000) > dist else 0
    if other and F_2e960(m, i, 11, t) != -1:
        other = 0
    k = 0
    while k < m.b(_weapon(i, 0)):
        a = _weapon(i, k)
        typ = m.w(a + 1)
        rec = _class(typ)
        port = m.w(rec + 0x14)
        if rel < 0:
            port = m16(port + cdiv(rel, 100))
        a_range = dist < m16(lmul(port, m.l(rec + 0xC)))
        cat = m.w(rec + 2)
        ci, cj = m.w(COS_I), m.w(COS_J)
        if cat == 8:
            fire = 0
            if ready and a_range and typ in THRESHOLDS_CANNON:
                fire = 1 if ci > THRESHOLDS_CANNON[typ] else 0
            m.sb(a + 5, 0 if fire else 1)
            if fire:
                s = F_2f228(m, i, k)
                if typ == 0x1B:
                    v = [s32(q - p) for p, q in zip(m.vec(pv(s)), m.vec(pv(t)))]
                    _push(m, i, s, v, F_2d1ed(m, s))
        elif cat == 11:
            fire = 0
            if other and a_range and 0x1C <= typ <= 0x1F:
                fire = {0x1C: ci > 97, 0x1D: ci > 40 and cj < -60, 0x1E: True,
                       0x1F: ci > 40}[typ]
            if fire:
                F_2f228(m, i, k)
                other = 0
        k += 1


def F_45c3f(m, i, f):
    """Shot at the target ; the designated wingman (DGROUP:662C, pilot != 11) does not fire when the
    player is in his axis (cos > 80)."""
    if i == m.w(0x662C) and m.o(PILOT, i) != 11:
        F_27ead(m, i, 0)
        if m.w(COS_I) > 80:
            return
    F_2ea1d(m, i, m.b(TARGET + i))


# --- roots (11CA) -------------------------------------------------------------------------------------
def F_421ac(m, i, c):                    # new target, situation, manoeuvre
    m.sb(TARGET + i, c)
    F_449d4(m, i)
    F_477e8(m, i)


def F_42c7c(m, i):
    """Leader lost : order 5 (flight) if his group (D3E6 + 2 i) has fled or been destroyed, else
    order 0."""
    F_4573c(m, i, 5 if F_45f97(m, m.o(0xD3E6, i)) else 0)


def F_41f68(m, i):
    """Order 5, flight : its leader (C960) fleeing too : its place in the formation (0x44473) ; team 0 : the
    navigation (0x41ea8) ; else nose towards the top of the world (the bottom for odd i), afterburner one time
    in two or if an enemy is left within 16 000, else maximum speed ; disappears
    (0x286e6) beyond 16 000 from the player."""
    c = m.o(0xC960, i)
    if not F_451dd(m, c) and m.o(0xAE4C, c) == 5:   # (its leader fleeing too : its place in the formation)
        F_44473(m, i)
        return
    if m.o(TEAM, i) == 0:                # (team 0 : the navigation, 0x41ea8)
        F_41ea8(m, i)
        return
    _aim_vec(m, i, 0, [0, -256 if i & 1 else 256, 0])
    if F_44ee4(m, i) and (percent(m) < 50 or F_45afa(m, i, 16000)):
        F_2f80d(m, i, 40)
    else:
        F_4596c(m, i)
    if F_27e1d(m, i, 0) > 16000:
        F_286e6(m, i)


def F_42df7(m, i):
    """Order 2 (combat) : leader lost -> 0x42c7c ; then according to the tactical mode (CDE2 + 2 i) : -1
    -> mode 1 ; 4 and 6 -> target (0x420b3) then 0x421ac ; 1 and 8 : 0x42d29 ; 9 : 0x421cd ; the others :
    mode -1 (0x41e94)."""
    di = F_45353(m, m.o(0xD3E6, i))
    if di == -1 and m.o(TYPE, -1) != 1:
        F_42c7c(m, i)
    mode = m.o(0xCDE2, i)
    if mode == -1:
        F_457a6(m, i, 1)
    elif mode in (4, 6):
        F_421ac(m, i, F_420b3(m, i))
    elif mode in (1, 8):
        F_42d29(m, i, di)
    elif mode == 9:
        F_421cd(m, i)
    else:
        F_457a6(m, i, -1)


def F_4260f(m, i, dmax, e):
    """Closest enemy within dmax (0x45a56) -> target ; if there is one : stage e (C364)."""
    m.sb(TARGET + i, F_45a56(m, i, dmax))
    if m.b(TARGET + i) != -1:
        m.so(0xC364, i, e)
    return 1 if m.b(TARGET + i) != -1 else 0


def F_425f3(m, i):                       # distance to the point of the order (ADC4 + 0xC i)
    return F_27de1(m, i, 0xADC4 + 0xC * i)


def F_45821(m, i, e):                    # manoeuvre done, stage e
    F_45841(m, i, -1)
    m.so(0xC364, i, e)


GROUP = 0xAE3C                          # list of the leader and of his wingmen (bytes, end -1)


def F_455ef(m, i):                       # group of i : i, then the ships of which he is the leader
    k = 0
    m.sb(GROUP, i)
    k += 1
    m.sb(GROUP + k, -1)
    for s in range(10):
        if m.o(0xC960, s) == i:
            m.sb(GROUP + k, s)
            k += 1
            m.sb(GROUP + k, -1)


def F_4567e(m, i):
    """The group of i scatters (order 0, target within 10 000) : for each one, escape point
    CA6A + 0xC s = position + 10 x (position - centre of the group), tactical mode 9."""
    F_455ef(m, i)
    n = 0
    while m.b(GROUP + n) != -1:
        n += 1
    total = [0, 0, 0]                    # (0x45629 : centre, on the stack)
    for k in range(n):
        total = [s32(a + b) for a, b in zip(total, m.vec(pv(m.b(GROUP + k))))]
    c = [fdiv(x, s32(n << 8)) for x in total] if n else total
    for k in range(n):
        s_ = m.b(GROUP + k)
        p = pv(s_)
        d = [s32(b - a) for a, b in zip(c, m.vec(p))]
        d = [fmul(x, 0xA00) for x in d]
        m.svec(0xCA6A + 0xC * s_, [s32(a + b) for a, b in zip(d, m.vec(p))])
        F_2d1c9(m, s_)
        F_457a6(m, s_, 9)


def F_4264a(m, i):
    """Order 0, modes 5 and 8 (patrol, then attack), according to the stage (C364 + 2 i) : 10 cruise
    towards the point of the order (ADC4 + 0xC i), enemy within 14 000 -> stage 11, further than 8 000 from the
    point -> 8 ; 8 back to the point (within 3 000 -> 10) ; 11 attack of the target (lost :
    a new one, else 10 ; within 10 000 : 0x4567e) ; -1 -> 11 ; others : mode -1 (0x41e94)."""
    di = m.b(TARGET + i)
    e = m.o(0xC364, i)
    p = 0xADC4 + 0xC * i
    if e == 10:
        F_4593e(m, i)
        if F_4260f(m, i, 0x36B0, 0xB):
            return
        if F_425f3(m, i) > 0x1F40:
            F_457fa(m, i, 8)
    elif e == 8:
        F_4593e(m, i)
        if F_4260f(m, i, 0x36B0, 0xB):
            return
        F_27e41(m, i, p)
        if m.w(DIST) < 0xBB8:
            F_457fa(m, i, 0xA)
        else:
            F_28177(m, i, p)
            F_4522e(m, i, 7)
    elif e == 11:
        F_4596c(m, i)
        if F_451dd(m, di):
            if not F_4260f(m, i, 0x36B0, 0xB):
                F_45821(m, i, 0xA)
        else:
            F_27ead(m, i, di)
            if m.w(DIST) < 0x2710:
                F_4567e(m, i)
            elif F_45440(m, i) & 0xFF:
                F_281ac(m, i, di)
    elif e == -1:
        F_457fa(m, i, 0xB)
    else:
        F_457a6(m, i, -1)                # (0x41e94)


def F_421cd(m, i):
    """Mode 9 (the group scatters) : maximum speed, heading for the escape point (CA6A + 0xC i)
    when the aimed angles are reached ; after 10 steps (C34E), back to combat (mode 4 if
    order 2, else 6)."""
    F_4596c(m, i)
    if F_45440(m, i) & 0xFF:
        F_28149(m, i, 0, 0xCA6A + 0xC * i)
    m.so(0xC34E, i, m.o(0xC34E, i) + 1)
    if m.o(0xC34E, i) > 9:
        F_46337(m, i, m.b(TARGET + i), 4 if m.o(0xAE4C, i) == 2 else 6)


def F_427bb(m, i):
    """Order 0 (attack), according to the tactical mode (CDE2 + 2 i) : -1 -> mode 5, C364 = 0xB ; 6 ->
    target (0x42069) then 0x421ac ; 5, 8 (0x4264a) ; 9 (0x421cd) ; others : mode -1 (0x41e94)."""
    mode = m.o(0xCDE2, i)
    if mode == -1:
        m.so(0xCDE2, i, 5)
        m.so(0xC364, i, 0xB)
    elif mode == 6:
        F_421ac(m, i, F_42069(m, i))
    elif mode in (5, 8):
        F_4264a(m, i)
    elif mode == 9:
        F_421cd(m, i)
    else:
        F_457a6(m, i, -1)                # (0x41e94)


def F_4310f(m, i):
    """Decision of a ship at each step : sequencer (0x43e01), then the order (AE4C + 2 i : table at cs:0x1473 of
    0x4310f, order + 1 ; order 0 : 0x427bb, its test of team 0 is on the address BE94, never zero) ; countdown of
    byte C942 + i."""
    if F_43e01(m, i):
        return
    o = m.o(0xAE4C, i)
    if o == 0:
        F_427bb(m, i)
    elif o == 2:
        F_42df7(m, i)
    elif o == 3:
        F_42ee7(m, i)
    elif o == 4:
        F_425d0(m, i)
    elif o == 5:
        F_41f68(m, i)
    elif o == 6:
        F_42a64(m, i)
    elif o == 10:
        F_41ea8(m, i)
    elif o == -1:
        F_45eaa(m, i)
    elif o == 9:
        F_43033(m, i)
    elif o == 1:
        F_42b7e(m, i)
    elif o == 7:
        F_42ad1(m, i)
    else:                                # (8, beyond 10 : tactical mode -1, 0x41e94)
        F_457a6(m, i, -1)
    if m.b(0xC942 + i) > 0:
        m.sb(0xC942 + i, m.b(0xC942 + i) - 1)


# --- collisions and damage (110B, 112A, 1135) ---------------------------------------------------------
COLLISION = 0xC6B2                       # vector from the object to the one it hits
CAMERA = 0xCE9A                          # 3 longs per object, in the frame of the camera


def F_8ee0(m, v, r):
    """Is the vector v (address) shorter than r (integer) ? Radius x 256 stored at 4170 ;
    fast tests on |x| and |y| (z is not tested : the original compares y twice), then
    approximate length (0x8e41) <= r x 256."""
    R = (r & 0xFFFF) << 8
    m.sw(0x4170, R)
    m.sw(0x4172, R >> 16)
    x, y, z = m.vec(v) if isinstance(v, int) else v        # (address, or vector)
    if abs(x) & 0xFFFFFFFF > R or abs(y) & 0xFFFFFFFF > R:
        return 0
    return 1 if m.t.length([x, y, z]) <= R else 0


def F_2840a(m, a, b, r):                 # point b closer than r (integer) to point a ?
    return F_8ee0(m, [s32(y - x) for x, y in zip(m.vec(a), m.vec(b))], r)


def F_28434(m, i):
    """First object (0-60, type >= 8, other than i) closer than the total of the radii (half between
    two types 12) ; vector at C6B2 ; -1 else."""
    for s in range(61):
        if s == i or m.o(TYPE, s) < 8:
            continue
        m.svec(COLLISION, [s32(b - a) for a, b in zip(m.vec(pv(i)), m.vec(pv(s)))])
        r = m16(m.o(RADIUS, s) + m.o(RADIUS, i))
        if m.o(TYPE, s) == 12 and m.o(TYPE, i) == 12:
            r = r >> 1
        if F_8ee0(m, COLLISION, r):
            return s
    return -1


# --- lifetime, explosions (112A, 1135) ----------------------------------------------------------------
def F_ae06(m):
    """Third generator (DGROUP:7728 low, 772A high) : e = 3 e + (low << 16) ; returns the high part."""
    e = ((m.w(0x772A) & 0xFFFF) << 16) | (m.w(0x7728) & 0xFFFF)
    e = (3 * e + ((e & 0xFFFF) << 16)) & 0xFFFFFFFF
    m.sw(0x7728, e)
    m.sw(0x772A, e >> 16)
    return e >> 16


def F_ae23(m, a, b):                     # random integer between a and b (bounds included)
    h = F_ae06(m)
    a, b = a & 0xFFFF, b & 0xFFFF
    hi, lo = max(a, b), min(a, b)
    n = (hi - lo + 1) & 0xFFFF
    return m16((h % n if n else 0) + lo)


def _random_sign(m, a, b):              # 0x27135 (random sign)
    r = F_ae23(m, a, b)
    if F_ae23(m, 1, 0):
        r = m16(-r)
    return r


def F_27167(m, a, b):                    # random components (a to b, random sign) << 8
    return [s32(_random_sign(m, a, b) << 8) for _ in range(3)]


def F_2d666(m, s):
    """Secondary explosion of the big ship s : new object (0x286b8) of type 0x32 (0x2cacc, shooter s),
    C6D2 x 4, speed of s, BB8E = 6, at the place of s + a random vector (radius / 4 to radius / 2) ->
    1, or 0 without a free object."""
    d = F_286b8(m)
    if d == -1:
        return 0
    F_2cacc(m, d, 0x32, s)
    m.so(0xC6D2, d, m.o(0xC6D2, d) << 2)
    m.svec(SPEED + 12 * d, m.vec(SPEED + 12 * s))
    m.so(0xBB8E, d, 6)
    r = m.o(RADIUS, s)
    v = F_27167(m, r >> 2, r >> 1)
    m.svec(POS + 12 * d, [s32(a + b) for a, b in zip(m.vec(POS + 12 * s), v)])
    return 1


def _vector_random(m, n):               # 0x271cc : random components within +-n (integers)
    return [s32(_random_sign(m, 0, n) << 8) for _ in range(3)]


def F_2acd2(m, s):                       # timer BB8E : counts down to -1
    if m.o(0xBB8E, s) != -1:
        m.so(0xBB8E, s, m.o(0xBB8E, s) - 1)
    return m.o(0xBB8E, s)


def F_286b8(m):                          # first free object among 10-60 (off screen)
    for k in range(10, 61):
        if m.o(TYPE, k) == 0:
            m.so(SCREEN_X, k, -0x7FFF)
            return k
    return -1


def F_2e647(m, s):                       # original shooter (going up C30E)
    while True:
        if s == -1:
            return -1
        c = m.b(0xC30E + s)
        if c == s or c == -1:
            return s
        s = c


def F_2e008(m):                         # no more friend in flight : next wave
    if m.w(0x660B) != -1:
        if not any(m.o(TYPE, s) == 12 and m.o(TEAM, s) == 1 for s in range(10)):
            F_312dd(m)


def F_2e67f(m, s, power):
    """Blast of explosion s on the ships 0-9 : damage = power / k^2 (k = 40 beyond
    750, 30 beyond 500, else 8 to 25 according to the distance ; none beyond 1 000) ; beyond
    1 : push (force / mass) and damage (at most 100) of the original shooter."""
    for v in range(10):
        if v == s or m.o(TYPE, v) < 12:
            continue
        d = [s32(b - a) for a, b in zip(m.vec(pv(s)), m.vec(pv(v)))]
        di = maxi(0, m16(en_word(s32(m.t.length(d))) - m.o(RADIUS, v)))
        if di > 1000:
            continue
        if di > 750:
            k = 40
        elif di > 500:
            k = 30
        else:
            k = F_46435(m, 0, 500, di, 8, 25)
        deg = cdiv(cdiv(power, k), k)
        if v == 0:
            deg = maxi(1, m16(deg * 3) >> 2)
        if deg > 1:                      # push (0x287b1 : / mass) and damage
            d = flight.normalise(m.t, d)
            f = [fmul(c, s32(deg << 8)) for c in d]
            mass = s32((m.o(0xC0BA, v) & 0xFFFF) << 8)
            m.svec(SPEED + 12 * v, [s32(fdiv(c, mass) + w)
                                  for c, w in zip(f, m.vec(SPEED + 12 * v))])
            _damage(m, F_2e647(m, s), v, mini(100, deg), d)


def F_2e449(m, s):
    """Start of the explosion of s (projectile) : ship_class 0x30 (shot 0x1B, type 9) or 0x32, blast,
    sound effect 4 on the screen ; returns s."""
    if m.o(TYPE, s) >= 12:
        return _explosion_ship(m, s)
    cl = 0x30 if m.o(CLASS, s) == 0x1B or m.o(TYPE, s) == 9 else 0x32
    F_2cacc(m, s, cl, m.b(0xC30E + s))
    if m.o(TYPE, s) == 9:
        m.so(0xC6D2, s, 0x380)
    F_2e67f(m, s, m.w(_class(m.o(CLASS, s)) + 0x12))
    if m.o(SCREEN_X, s) != -0x7FFF:
        F_84b2(m, 4, s, 10)
    return s


def F_2e7c5(m, src, s):
    """Destruction of s by src : named pilot (ejection, one time in two), player (end of the
    combat : 9E2C = 1, AE = 4), credit to the original shooter (ships), explosion ; returns 1 if
    destroyed."""
    if s < 10 and m.b(0xD1A2 + s) not in (-1, 8):
        p = m.b(0xD1A2 + s)
        if p > 8 and F_44d10(m, p - 9, 0x20):      # named pilot : he escapes (once)
            F_44d2b(m, p - 9, 0x20)
            m.sb(AGGRESSION + s, -25)
            F_45841(m, s, 0x15)
            m.sb(0xD22C + s, cdiv(m.b(0xD22C + s), 2))
            F_24410(m, s, 6)
            return 0
        if random(m, 1) == 0:
            return 0
    if m.o(STATE, s) == 9 and m.o(TYPE, s) >= 12:
        return 0
    if s == 0:
        if m.w(0xBA) == 0:
            return 0
        m.sw(0x9E2C, 1)
        m.sw(0xAE, 4)
        return 1
    if s == m.w(0x6626):
        m.sw(0x6626, -1)
    t = F_2e647(m, src)
    if t != -1 and m.o(TYPE, s) >= 12:
        F_2e30a(m, t, s)
    F_2e449(m, s)
    return 1


def F_2e03b(m, s):
    """Death of ship s : 7 animated debris (classes DGROUP:D1C, one series in 4 at random) and 8
    fragments (type 4, ship_class 0x3C), around him, random speed + his own / 2, 40 steps."""
    F_286e6(m, s)
    F_2e008(m)
    series = random(m, 3)
    for n in range(7):                   # debris
        k = F_286b8(m)
        if k == -1:
            break
        F_2cacc(m, k, m.w(0xD1C + series * 0xE + 2 * n), -1)
        m.so(0xBB8E, k, 0x28)
        _project_debris(m, s, k)
    for n in range(8):                   # fragments
        k = F_286b8(m)
        if k == -1:
            break
        _project_debris(m, s, k)
        m.so(0xBEB2, k, random(m, 3) + 16)
        m.so(TYPE, k, 4)
        m.so(CLASS, k, 0x3C)
        m.so(0xBB8E, k, 0x28)


def _project_debris(m, s, k):           # around s, random speed + that of s / 2
    m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(s)), _vector_random(m, 50))])
    m.svec(SPEED + 12 * k, _vector_random(m, 25))
    m.svec(SPEED + 12 * k, [s32(fdiv(a, 0x200) + b)
                          for a, b in zip(m.vec(SPEED + 12 * s), m.vec(SPEED + 12 * k))])


def F_2acf9(m):
    """Lifetime, at each step, of the objects 0-60 according to their type (timer BB8E)."""
    for s in range(61):
        t = m.o(TYPE, s)
        if t == 4:
            if m.o(CLASS, s) == 0x3C and F_2acd2(m, s) == -1 and m.o(SCREEN_X, s) == -0x7FFF:
                F_286e6(m, s)
        elif t == 6:
            if F_2acd2(m, s) == -1 and m.o(SCREEN_X, s) == -0x7FFF:
                F_286e6(m, s)
        elif t == 7:
            if m.o(CLASS, s) in (0x1B, 0x37):
                F_286e6(m, s)
        elif t == 8:                     # shot
            if F_2acd2(m, s) == 0:
                if m.o(CLASS, s) == 0x1B:
                    F_2e7c5(m, m.b(0xC30E + s), s)
                else:
                    F_286e6(m, s)
        elif t == 10:                    # missile
            if m.b(0xAE75 + s) > 0:
                m.sb(0xAE75 + s, m.b(0xAE75 + s) - 1)
            if F_2acd2(m, s) == 0:
                F_2e7c5(m, s, s)
        elif t == 11:                    # decoys, mines...
            m.sb(0xC458 + s, 0)
            if m.b(0xAE75 + s) > 0:
                m.sb(0xAE75 + s, m.b(0xAE75 + s) - 1)
            if m.o(0xC364, s) == 1:
                if F_2acd2(m, s) <= 0:
                    m.so(0xC364, s, 4)
                    m.so(0xBB8E, s, m.w(_class(m.o(CLASS, s)) + 0xC))
                    if m.o(CLASS, s) == 0x1C:
                        m.svec(SPEED + 12 * s, _project(m, m.vec(SPEED + 12 * s),
                                                       m.vec(FRONT + 12 * s)))
            elif F_2acd2(m, s) <= 0:
                F_2e7c5(m, s, s)
        elif t in (12, 13):              # ships
            m.sb(0xC458 + s, 0)
            if F_2acd2(m, s) > 0:
                if m.o(MANOEUVRE, s) == 1:
                    m.so(0xC6D2, s, (m.o(0xC6D2, s) & 0xFFFF) >> 1)
                if m.o(STATE, s) == 9 and m.o(TYPE, s) == 13:    # agony of a big ship
                    if m.o(0xBB8E, s) == 7:
                        F_2e36e(m, s)
                        F_2e67f(m, s, m.w(_class(m.o(CLASS, s)) + 0x12))
                    else:
                        while F_ae23(m, 100, 0) & 0xFFFF < 50:
                            F_2d666(m, s)
            elif m.o(0xBB8E, s) == 0:
                if m.o(STATE, s) == 9:
                    if m.w(0x662C) != -1 and m.b(0xCA3C + s) == 0 and m.o(TEAM, s) == 1 \
                            and random(m, 100) < 10:
                        F_24410(m, m.w(0x662C), 6)
                    F_2e03b(m, s)
                    continue
                man = m.o(MANOEUVRE, s)
                if man == 0:
                    if m.o(0xC364, s) != 7:
                        if m.b(0xC30E + s) != s:
                            F_286e6(m, s)
                        else:
                            F_2cacc(m, s, m.b(0xC8AE + s), -1)
                            F_45841(m, s, -1)
                elif man == 1 and m.o(TEAM, s) != 2:
                    m.sb(0x6EA6 + 0x2A * m.o(0xC974, s), 2)
                    F_286e6(m, s)
            if m.o(CLASS, s) == 8 and m.w(0xB8) and m.b(0xC9C) and F_44ee4(m, 0):
                F_27ead(m, 0, s)
                if m.w(DIST) < 700 and m.w(COS_I) > 75 and m.w(COS_J) > 70:
                    m.sw(0x662E, s)
                    m.sw(0xAE, 1)


# --- shot that hits : push, torque, damage up to the armour -------------------------------------------
def _in_frame(m, v, j):               # 0x27cc0 on a vector : components on the axes of j
    return [flight.dot(v, m.vec(a + 12 * j)) for a in (RIGHT, TOP, FRONT)]


def F_28cc1(m, a):                       # rotation speed bounded to +-30
    m.sw(a, maxi(mini(m.w(a), 30), -30))


def F_45fcd(m, i):                       # steadiness of the pilot against impacts
    p = m.o(PILOT, i)
    if p <= 4:
        return maxi(2, p)
    if p == 13:
        return 5
    if p < 14:
        return m16(((p - 5) >> 1) + 4)
    return m16(p - 10)


def F_46036(m, i, x):
    return 1 if F_45fcd(m, i) > random(m, mini(8, x)) else 0


def F_2cfd7(m, i):
    """Shock : rotation acquired (total of the |speeds|) / (ship_class +0x20 +0x22 +0x24) ; if the pilot
    does not hold (0x46036), state 8 (shaken) for 5 to 11 steps."""
    if i == 0 or m.o(STATE, i) == 9:
        return
    rec = _class(m.o(CLASS, i))
    d = m16(m.w(rec + 0x20) + m.w(rec + 0x22) + m.w(rec + 0x24))
    s = 0
    for a in (0xBF42, 0xBD9A, 0xD1AC):
        s = m16(s + m16(abs(m.o(a, i))))
    if not F_46036(m, i, cdiv(s, d)):
        F_4588f(m, i, 8)
        m.so(0xBB8E, i, random(m, 6) + 5)


def _rotate(m, a, b, j, k):
    """Rotation speeds of j += (b x a) / k (point b, force a in the frame of j), bounded."""
    for addr, (u, v, w, x) in ((0xD1AC, (0, 1, 1, 0)), (0xBD9A, (0, 2, 2, 0)),
                              (0xBF42, (2, 1, 1, 2))):  # roll, yaw, pitch
        t = s32(fmul(b[u], a[v]) - fmul(b[w], a[x]))
        m.so(addr, j, m.o(addr, j) + m16(fdiv(t, k) >> 8))
    for addr in (0xBF42, 0xBD9A, 0xD1AC):
        F_28cc1(m, addr + 2 * j)


def _push_rotate(m, p, f, j):
    """0x28802 : impact at point p (towards the centre of j) of force f : rotation speeds +=
    (p x f) / inertia (C9BA / radius), bounded ; speed += f x (0x16a - |p| off axis) / (mass
    C0BA x 0x16a) (components of the frame of j added as they are to the speed)."""
    a, b = _in_frame(m, f, j), _in_frame(m, p, j)
    _rotate(m, a, b, j, fdiv(s32((m.o(0xC9BA, j) & 0xFFFF) << 8), s32(m.o(RADIUS, j) << 8)))
    r1 = fmul(0x16A, s32((m.o(0xC0BA, j) & 0xFFFF) << 8))
    c = [fdiv(fmul(s32(0x16A - F_8cd1(m, b[1], b[2])), a[0]), r1),
         fdiv(fmul(s32(0x16A - F_8cd1(m, b[0], b[2])), a[1]), r1),
         fdiv(fmul(s32(0x16A - F_8cd1(m, b[0], b[1])), a[2]), r1)]
    m.svec(SPEED + 12 * j, [s32(x + y) for x, y in zip(m.vec(SPEED + 12 * j), c)])
    if m.o(TYPE, j) == 12:
        F_2cfd7(m, j)


def F_28802(m, p, f, j):
    _push_rotate(m, m.vec(p), m.vec(f), j)


def F_5537(m):                           # shaking of the player's screen
    if m.w(0x6624) <= 3:
        m.sw(0x9EFC, 0x30)


def _damage(m, src, tgt, deg, d):
    """0x2d349 : damage deg of src on tgt, direction d (unit vector, from tgt to src) :
    type 11 : counter C17A ; ships : front / rear shield (C430 + 4 tgt), then front / rear /
    left / right armour (C85E + 8 tgt) ; beyond : systems (not modelled)."""
    if m.w(0xBA) == 0 and tgt == 0:
        return 0
    if deg == 0 or m.o(STATE, tgt) == 9 or m.o(TYPE, tgt) < 11:
        return 0
    if m.o(TYPE, tgt) < 12:
        m.so(0xC17A, tgt, m.o(0xC17A, tgt) + deg)
        lim = m.w(_class(m.o(CLASS, tgt)) + 0x10)
        if lim == -1:
            return 0
        if m.o(0xC17A, tgt) >= lim:
            return F_2e7c5(m, src, tgt)
        return m.o(0xC17A, tgt)
    if tgt == 0:
        F_5537(m)
    if src != -1 and tgt == m.w(0x662C) and m.b(0xC30E + src) == 0:
        F_24410(m, tgt, 10)              # the wingman hit by the player
    shot = src != -1 and m.o(TYPE, src) == 8
    k = 1 if flight.dot(d, m.vec(FRONT + 12 * tgt)) > 0 else 0
    a = 0xC430 + 4 * tgt + 2 * k
    deg = m16(deg - m.w(a))
    if deg <= 0:
        m.sw(a, -deg)
        if shot:
            F_84b2(m, 0xA, tgt, 10 if tgt == 0 else 1)
        return 0
    m.sw(a, 0)
    if shot:
        F_84b2(m, 9, tgt, 10 if tgt == 0 else 2)
    s = flight.dot(d, m.vec(RIGHT + 12 * tgt))
    if s > 0xB5:
        k = 3
    elif s < -0xB5:
        k = 2
    a = 0xC85E + 8 * tgt + 2 * k
    deg = m16(deg - m.w(a))
    if deg <= 0:
        m.sw(a, -deg)
        return 0
    m.sw(a, 0)
    if m.o(SCREEN_X, tgt) != -0x7FFF and m.o(TYPE, tgt) != 13 and random(m, 1) == 0:
        F_2df6d(m, src, 1)
    if random(m, 0x63) == 0:             # once in 100
        if src == 0 or src == m.w(0x662C) or m.o(TYPE, src) != 12:
            return 0                     # (the original returns an uninitialised local, [bp-0xa], and calls
                                         #  0x2d2b8 if it is 1 : measured in the bench, 12, 18, -4222, never 1)
        if m.o(TEAM, src) == 1:
            F_24410(m, src, 6)
        r = F_2e7c5(m, src, tgt)
    else:
        r = F_2d78b(m, src, tgt, deg, k)
    if r == 1:
        F_2d2b8(m, src, tgt)
    return r


def F_2d349(m, src, tgt, deg, d):
    return _damage(m, src, tgt, deg, m.vec(d))


def _lights(m, i):                      # side of the player hit by i (lights A868-A886)
    L, az, el = _spherical(m, m.vec(CAMERA + 12 * i))
    if L == 0:                           # (0x27262 does not write azimuth and elevation : uninitialised
        az = el = 0                      #  variables of the original ; here 0)
    if m16(abs(el)) < 45:
        if m16(abs(az)) < 45:
            m.sw(0xA86E, 0x38)
        elif m16(abs(az)) > 135:
            m.sw(0xA868, 0x38)
        elif az < 0:
            m.sw(0xA87A, 0x38)
        else:
            m.sw(0xA886, 0x38)
    elif el < 0:
        m.sw(0xA874, 0x38)
    else:
        m.sw(0xA880, 0x38)


def F_2b89d(m, i):
    """Collisions of i (type >= 8) : first object hit (0x28434) ; shot (type 8) on a
    ship : lights of the player, last attacker (CA3C), counter C942 + 4, push and torque,
    damage (C17A - timer / 2) ; the shot becomes an impact (ship_class 0x33, size x 2, speed of
    the object hit). Missile, decoy, ships : see below ; type 9 (asteroid) : against
    another one, it breaks (asteroids.F_2b816)."""
    j = F_28434(m, i)
    if j == -1:
        m.sb(0xC078 + i, -1)
        return
    if m.w(0xBC) == 0 and (j == 0 or i == 0):
        return
    v_norm(m, COLLISION)
    rel = flight.normalise(m.t, [s32(a - b) for a, b in zip(m.vec(SPEED + 12 * i),
                                                          m.vec(SPEED + 12 * j))])
    t = m.o(TYPE, i)
    if not 8 <= t <= 13:
        return
    if t == 9:                           # (0x2bbb6) asteroid against asteroid
        if m.o(TYPE, j) == 9:
            import asteroids
            if m.o(SCREEN_X, i) == -0x7FFF:
                F_286e6(m, i)
            else:
                asteroids.F_2b816(m, i, 0)
        return
    if t == 10:
        _collision_missile(m, i, j)
        return
    if t == 11:
        _collision_decoy(m, i, j)
        return
    if t >= 12:
        _collision_ship(m, i, j, rel)
        return
    if m.b(0xC30E + i) == j:
        return
    if m.o(TYPE, j) >= 11:
        if j == 0:
            _lights(m, i)
        m.sb(0xCA3C + j, m.b(0xC30E + i))
        m.sb(0xC942 + j, m.b(0xC942 + j) + 4)
        deg = m16(m.o(0xC17A, i) - cdiv(m.o(0xBB8E, i), 2))
        f = [fmul(c, s32(deg << 8)) for c in flight.normalise(m.t, m.vec(SPEED + 12 * i))]
        v_neg(m, COLLISION)
        _push_rotate(m, m.vec(COLLISION), f, j)
        _damage(m, i, j, deg, rel)
    size = m.o(0xC6D2, i)
    F_2cacc(m, i, 0x33, m.b(0xC30E + i))
    m.so(0xC6D2, i, m16(size << 1))
    m.svec(SPEED + 12 * i, m.vec(SPEED + 12 * j))
    if m.o(TYPE, j) == 9:                # (asteroid hit)
        import asteroids
        asteroids.F_2b816(m, j, 3)


# --- damage to the systems (1135), cockpit (10C8) -----------------------------------------------------
FAILURES = 0xD24C                          # bytes : damage level of the player's systems


def F_2df6d(m, src, n):                  # n debris around src (classes DGROUP:D54)
    for _ in range(n):
        k = F_286b8(m)
        if k == -1:
            return
        F_2cacc(m, k, m.w(0xD54 + 2 * random(m, 2)), -1)
        m.so(0xBB8E, k, 0x28)
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(src)), _vector_random(m, 10))])
        m.svec(SPEED + 12 * k, _vector_random(m, 6))


def F_2d2b8(m, src, tgt):                # radio messages of a victory (wingman)
    if m.o(TYPE, src) < 12:
        return
    a = m.w(0x662C)
    if a != -1 and m.b(0xC30E + src) == a and src != a and m.o(TEAM, tgt) == 1:
        if random(m, 100) < 50 and m.o(STATE, src) != 9:
            F_24410(m, a, 5)
        return
    if m.o(TEAM, m.b(0xC30E + src)) == 1 and tgt == a:
        F_24410(m, m.b(0xC30E + src), 5)


def F_26b0d(m, i):                       # maximum speed according to the energy and the engine damage
    v0 = m.o(0xAE60, i)
    if m.l(0xBE6C + 4 * i) <= 0:
        m.so(0xAE60, i, 5)
    else:
        m.so(0xAE60, i, m16(F_26ad0(m, i) * (4 - m.b(0xC3A0 + i))) >> 2)
    if m.o(0xAE60, i) != v0:
        F_2d09b(m, i, 0)


def F_26b7d(m, i, v):                    # energy (long BE6C) - v
    m.sl(0xBE6C + 4 * i, s32(m.l(0xBE6C + 4 * i) - v))


def F_26ba5(m, i, a, b):                 # engine damage (byte C3A0) + a, bounded to [0, b]
    m.sb(0xC3A0 + i, maxi(0, mini(m.b(0xC3A0 + i) + a, b)))
    F_26b0d(m, i)


def F_2d5f5(m, i):
    """Wounded pilot (byte C8B8) : -1 ; at 0, player : end of the combat (AE = 4) ; else the pilot
    can be shaken (state 8, 30 to 50 steps)."""
    if m.b(0xC8B8 + i) > 0:
        m.sb(0xC8B8 + i, m.b(0xC8B8 + i) - 1)
        if m.b(0xC8B8 + i) == 0:
            if i == 0:
                if m.w(0xBA):
                    m.sw(0xAE, 4)
                return -1
        elif not F_46036(m, i, 9) and i != 0:
            m.so(0xBB8E, i, random(m, 20) + 30)
            F_4588f(m, i, 8)
    return m.b(0xC8B8 + i)


def F_2d723(m, s):
    """Ships in flight (type >= 12, state != 9) of another team than s : each one takes s as target one
    time in two (rand() of C)."""
    for i in range(10):
        if m.o(TYPE, i) < 12 or m.o(STATE, i) == 9 or m.o(TEAM, i) == m.o(TEAM, s):
            continue
        if percent(m) < 50:
            m.sb(TARGET + i, s)


def F_2d78b(m, src, tgt, deg, k):
    """Damage to the systems of a ship (k : side of the pierced armour). Hits = damage / 6 (named
    pilot : / 40, 3 or 4 at most) ; each one at random (out of 9) : wounded pilot, engine, destruction
    (rear), shields empty, structure (D22C, beyond the ship_class +0x10 : destruction),
    weapon lost, BD0E, energy, BFD6."""
    if tgt == 0:
        return F_2db23(m, src, deg, k)
    lim = m.w(_class(m.o(CLASS, tgt)) + 0x10)
    if m.o(TYPE, tgt) == 13:             # big ship : damage accumulated (C17A), destroyed past the limit
        if m.o(TEAM, tgt) == 1:
            m.so(0xC17A, tgt, m.o(0xC17A, tgt) + maxi(1, deg >> 3))
            if src != -1 and src < 10 and not F_45afa(m, src, 10000):
                F_2d723(m, src)
        else:
            m.so(0xC17A, tgt, m.o(0xC17A, tgt) + maxi(1, cdiv(deg, 10)))
            if random(m, 1000) < 0x23 and src != 0:
                F_24410(m, tgt, 4)
        if m.o(0xC17A, tgt) >= lim:
            return F_2e7c5(m, src, tgt)
        F_2d666(m, tgt)
        return 0
    named = m.b(0xD1A2 + tgt) != -1
    if named:
        x = maxi(1, cdiv(deg, 40))
        di = mini(F_ae23(m, 4, 3), x)
    else:
        di = maxi(1, cdiv(deg, 6))
    m.so(0xC17A, tgt, m.o(0xC17A, tgt) + di)
    while di > 0:
        r = 4 if di == 1 and named else random(m, 9)
        if r == 0:
            F_2d5f5(m, tgt)
            di -= 1
        elif r == 1:
            if k == 1:
                di -= 1
                F_26ba5(m, tgt, 1, 3)
        elif r == 2:
            if k == 1:
                return F_2e7c5(m, src, tgt)
        elif r == 3:
            for a in (0xC988, 0xC98A, 0xC430, 0xC432):
                m.sw(a + 4 * tgt, 0)
        elif r == 4:
            di -= 1
            m.sb(0xD22C + tgt, m.b(0xD22C + tgt) + 1)
            if m.b(0xD22C + tgt) > lim:
                return F_2e7c5(m, src, tgt)
        elif r == 5:
            if k == 0 and m.b(_weapon(tgt, 0)) > 0:
                F_2c9c0(m, tgt, _byte8(random(m, m.b(_weapon(tgt, 0)) - 1)))
                di -= 1
        elif r == 6:
            if k == 0 and m.b(0xBD0E + tgt) < 5:
                di -= 1
                m.sb(0xBD0E + tgt, m.b(0xBD0E + tgt) + 1)
        elif r == 7:
            if k == 1:
                di -= 1
                F_26b7d(m, tgt, m16(ldiv(m.l(_class(m.o(CLASS, tgt)) + 0xC), 4)))
                if random(m, 1) or m.l(0xBE6C + 4 * tgt) < 0:
                    return F_2e7c5(m, src, tgt)
        elif r == 8:
            if k == 0 and m.b(0xBFD6 + tgt) != -1:
                di -= 1
                m.sb(0xBFD6 + tgt, -1)
    return 0


def F_22029(m, i):                       # mode of the screen of i (BF32 + 8 i + 2 x byte D1A0)
    return m.w(0xBF32 + 8 * i + 2 * m.b(0xD1A0 + i))


def F_222c0(m, sys):                     # visible damage : random(0..15) < level^2
    sys = _byte8(sys)                    # (a signed byte : the high byte of the argument ignored)
    h = F_ae23(m, 0, 15) & 0xFFFF
    n = m.b(FAILURES + sys)
    return 1 if h < (m16(n * n) & 0xFFFF) else 0


def F_2238c(m, sys, plus, max_level):
    """Damage of system sys of the player : level (byte D24C + sys) + plus, bounded by maxi_ ;
    display (lights, message according to the mode of the screen : outside the model) ; returns the level."""
    sys, plus, max_level = _byte8(sys), _byte8(plus), _byte8(max_level)   # (bytes pushed as words)
    m.sb(FAILURES + sys, mini(m.b(FAILURES + sys) + plus, max_level))
    if F_222c0(m, sys) and sys == 3:
        m.display(0x222FA)
        m.display(0x222FA)
    if F_22029(m, 0) == 2 or F_22029(m, 0) == 1:
        m.display(0x2232D)
    return m.b(FAILURES + sys)


def F_2daa3(m, i):                       # maximum shields (C988 / C98A) reduced
    rec = _class(m.o(CLASS, i))
    m.sw(0xC988 + 4 * i, maxi(0, m16(m.w(0xC988 + 4 * i) - (m.w(rec + 0x5B) >> 2))))
    m.sw(0xC98A + 4 * i, maxi(0, m16(m.w(0xC988 + 4 * i) - (m.w(rec + 0x5D) >> 2))))


def F_2db23(m, src, deg, k):
    """Damage to the systems of the player : table of 9 systems per area (DGROUP:CB8, area according to the
    projectile and the side), hits = damage / 16, 32 or 128 ; damage of the cockpit (0x2238c),
    wounded pilot, engine, shields, structure, energy, weapons."""
    ts = m.o(TYPE, src)
    if ts == 8:
        zone, v = (2 if k == 1 else 0), deg >> 4
    elif ts == 9 or ts >= 12:
        zone, v = 4, deg >> 7
    else:
        zone, v = (3 if k == 1 else 1), deg >> 5
    si = maxi(1, v)
    cl = m.w(0xBFF8)
    pick = _byte8(random(m, 10))
    m.so(0xC17A, 0, m.o(0xC17A, 0) + si)
    if si > 1:                           # a crack of the cockpit, one of 4 at random (0x247fe)
        m.display(0x247FE, random(m, 3))
    while si > 0:
        si -= 1
        r = m.b(0xCB8 + zone * 0x14 + 2 * random(m, 9))
        if r == 0:
            if pick < 4:
                F_2d5f5(m, 0)
            elif pick < 7:
                F_2238c(m, 7, 2, 4)
            else:
                F_2238c(m, 6, 4, 4)
        elif r == 1:
            if k != 1:
                si += 1
            else:
                F_2238c(m, 0, 1, 3)
                F_26ba5(m, 0, 1, 3)
        elif r == 2:
            if k != 1:
                si += 1
            elif random(m, 3) == 0:
                return F_2e7c5(m, src, 0)
            elif F_2238c(m, 1, 1, 4) == 4:
                return F_2e7c5(m, src, 0)
        elif r == 3:
            if pick < 9:
                F_2238c(m, 2, 1, 4)
                F_2daa3(m, 0)
            else:
                F_2238c(m, 8, 2, 4)
        elif r == 4:
            m.sb(0xD22C, m.b(0xD22C) + 1)
            if m.b(0xD22C) == 1:
                F_2d5f5(m, 0)
                si -= 1
            elif m.w(_class(cl) + 0x10) < m.b(0xD22C):
                return F_2e7c5(m, src, 0)
        elif r == 5:
            if k != 0:
                si += 1
            elif m.b(0xC472) > 0:       # weapon lost
                F_2c9c0(m, 0, _byte8(random(m, m.b(0xC472) - 1)))
                m.display(0x2232D)
        elif r == 6:
            if k != 0:
                si += 1
            elif m.b(0xBD0E) < 5:
                m.sb(0xBD0E, m.b(0xBD0E) + 1)
                F_2238c(m, 3, 1, 3)
        elif r == 7:
            F_26b7d(m, 0, m16(ldiv(m.l(_class(cl) + 0xC), 4)))
            if random(m, 1) or m.l(0xBE6C) < 0:
                return F_2e7c5(m, src, 0)
            m.display(0x2232D)
        elif r == 8:
            if k != 0:
                si += 1
            elif pick < 7:
                F_2238c(m, 4, 2, 3)
                if m.b(0xD250) >= 4:
                    m.sb(0xBFD6, -1)
            else:
                F_2238c(m, 5, 4, 4)
    return 0


# --- destruction of a ship, victory, radio (1135, 10C8, 114B) -----------------------------------------
def F_24410(m, i, msg):
    """Radio message msg of i (byte D236 + i, said later by the cockpit) : ships 0-9 with a
    named pilot, of ship_class 8, of the group of the player or of team 1 ; wingman muted (ADE) : -1."""
    if m.w(0x3077) or m.o(TYPE, i) == 0 or m.w(0xAC):
        return
    a = m.w(0x662C)
    if a != -1 and i == a and m.b(0xADE) != 0:
        m.sb(0xD236 + i, -1)
        return
    if not 0 <= i < 10 or m.o(TYPE, i) < 12:
        return
    if m.b(0xD1A2 + i) != -1 or m.o(CLASS, i) == 8 or m.o(0xC974, i) == m.w(0xD3E6) \
            or m.o(TEAM, i) == 1:
        m.sb(0xD236 + i, msg)


def F_44d10(m, k, bits):                 # flags of named pilot k (byte C270 + k)
    return 1 if m.b(0xC270 + k) & _byte8(bits) == _byte8(bits) else 0


def F_44d2b(m, k, bits):
    m.sb(0xC270 + k, m.b(0xC270 + k) & ~_byte8(bits))


def F_44d44(m, k, bits):
    m.sb(0xC270 + k, m.b(0xC270 + k) | _byte8(bits))


def F_44d53(m, k):                       # named pilot k killed
    if F_44d10(m, k, 1):
        F_44d2b(m, k, 1)
        F_44d44(m, k, 2)


def F_30447(m, p):
    """Pilot p killed : teammate (p < 8 : C260 + 2 p = byte C256 x 4 + byte C255 ; C27C - 1) ;
    named pilot (flags, C27C + 1, C27E + 25)."""
    if p < 8:
        m.sw(0xC260 + 2 * p, m16(m.b(0xC256) * 4 + m.b(0xC255)))
        m.sw(0xC27C, maxi(0, m16(m.w(0xC27C) - 1)))
    else:
        F_44d53(m, p - 9)
        m.sw(0xC27C, m.w(0xC27C) + 1)
        m.sw(0xC27E, m.w(0xC27E) + 25)


POINTS = {1: 7, 2: 10, 3: 15, 4: 15, 5: 25, 6: 25, 7: 50, 8: 75, 9: 25, 10: 25, 11: 25}


def F_2e213(m, t, k, v):                 # points of the victory (C27E ; player : 9D94, 9D98)
    if k == 12:
        pts = m16(v * 2)
    else:
        pts = POINTS.get(k, v)
    m.sw(0xC27E, m.w(0xC27E) + pts)
    if t == 0:
        m.sw(0x9D94, m.w(0x9D94) + pts)
        m.sl(0x9D98, s32(m.l(0x9D98) + m16(pts * 10)))


ROW_CLASS = [1, 2, 2, 3, 3, 6, 4, 4, 6, 7, 7, 8, 8]      # classes 9 to 21


def F_2e295(m, t, s):
    if m.o(TEAM, s) != 1:
        return
    c = m.o(CLASS, s) - 9
    k = ROW_CLASS[c] if 0 <= c <= 12 else t   # (other classes : register si = t)
    F_2e213(m, t, k, -1)


def F_7fff(m, t, s):                     # music of the victory (0x7eeb : the piece by the victory)
    if m.w(0x65A) == 0 or m.w(0x3077):
        return
    if m.o(TEAM, s) == 1:
        if not F_45299(m, 1):
            m.display(0x7EEB, 0xA, 3, 0)
        elif t != 0:
            return
        elif m.b(0xD1A2 + s) != -1 or F_ae23(m, 3, 0) == 0:
            m.display(0x7EEB, 9, 3, 0)
        else:
            m.display(0x7EEB, 6, 3, 0)
    elif s == m.w(0x662C):
        m.display(0x7EEB, 8, 3, 0)
    elif m.o(TEAM, s) == 0:
        k = 0xB if m.w(0xAE4C) in (1, 3) and m.o(0xC974, s) == m.w(0xD3E6) else 7
        m.display(0x7EEB, k, 3, 0)


def F_2e30a(m, t, s):
    """Victory of t over s : music ; opponents : radio, points, counters (9E12 player,
    9E16 wingman)."""
    enemies = m.o(TEAM, t) != m.o(TEAM, s)
    F_7fff(m, t, s)
    if enemies:
        F_24410(m, t, 5)
        F_2e295(m, t, s)
        if t == 0:
            m.sw(0x9E12, m.w(0x9E12) + 1)
        elif t == m.w(0x662C):
            m.sw(0x9E16, m.w(0x9E16) + 1)


def F_2e36e(m, s):
    """Fireball (ship_class 0x31) in place of s, size of s x its own / 256 ; returns its number."""
    t = m.o(0xC6D2, s) & 0xFFFF
    k = F_286b8(m)
    if k == -1:
        if m.o(TYPE, s) == 13:           # (no free object : s itself ; type 13 : its images freed, 0x70c4)
            m.display(0x70C4, 0xC754 + 4 * s)
        m.so(0xBFE0, s, -1)
        k = s
    else:
        F_27bc4(m, s, k)
        m.svec(pv(k), m.vec(pv(s)))
        m.svec(SPEED + 12 * k, m.vec(SPEED + 12 * s))
        m.sb(0xC30E + k, s)
    F_2cacc(m, k, 0x31, m.b(0xC30E + k))
    m.so(0xC6D2, k, m16(s32((m.o(0xC6D2, k) & 0xFFFF) * t) >> 8))
    return k


def _explosion_ship(m, s):           # 0x2e449, types 12 and 13
    group = F_45353(m, s) if m.o(TYPE, s) == 13 else -1
    if s < 10:
        if m.b(0xD1A2 + s) != -1 or (group != -1 and m.o(0xD3E6, s) == group):
            F_24410(m, s, 7)
        elif percent(m) < 3:
            F_24410(m, s, 7)
    p = m.b(0xD1A2 + s)
    if p not in (-1, 8):
        F_30447(m, p)
    if s == m.w(0x662C):
        m.sw(0x9E42, 1)
        for d in range(10):
            if m.b(0xD1A2 + d) > 8:
                F_24410(m, d, 5)
                break
        m.sw(0x662C, -1)
    F_4588f(m, s, 9)
    m.so(0xBB8E, s, 8)
    m.sb(0x6EA6 + 0x2A * m.o(0xC974, s), 3)
    if m.o(TYPE, s) == 13:                # big ship : 4 secondary explosions, BB8E from its ship_class
        for _ in range(4):
            F_2d666(m, s)
        m.so(0xBB8E, s, m16((m.w(_class(m.o(CLASS, s)) + 0x10) >> 2) + 8))
        if m.o(SCREEN_X, s) != -0x7FFF:
            F_84b2(m, 4, s, 10)
        return s
    r = F_2e36e(m, s)
    F_2e67f(m, s, m.w(_class(m.o(CLASS, s)) + 0x12))
    if m.o(SCREEN_X, s) != -0x7FFF:
        F_84b2(m, 4, s, 10)
    return r



# --- collisions of the missiles, decoys and ships (112A, 110B) ----------------------------------------
def F_28ae9(m, p, f, j):
    _rotate(m, _in_frame(m, m.vec(f), j), _in_frame(m, m.vec(p), j), j,
             _inertia_impact(m, j))
    if m.o(TYPE, j) == 12:
        F_2cfd7(m, j)


def _inertia_impact(m, j):                 # 0x28ae9 : C9BA / (radius x 0x123c)
    return fdiv(s32((m.o(0xC9BA, j) & 0xFFFF) << 8), fmul(s32(m.o(RADIUS, j) << 8), 0x123C))


def _torque_impact(m, p, f, j):            # 0x28ae9 on vectors
    _rotate(m, _in_frame(m, f, j), _in_frame(m, p, j), j, _inertia_impact(m, j))
    if m.o(TYPE, j) == 12:
        F_2cfd7(m, j)


def _collision_missile(m, i, j):         # 0x2bade
    if m.b(0xC30E + i) == j or m.b(0xAE75 + i) > 0:
        return
    if not m.display(0x48610, i) and (m.w(0x6624) == 0 or j != 0):
        F_286e6(m, i)                    # (object i on the view ? world._48610 : outside the model)
    else:
        F_2e7c5(m, i, i)


def _collision_decoy(m, i, j):          # 0x2bb31 : push (speed x mass), then explosion
    if m.b(0xC30E + i) == j and m.b(0xAE75 + i) > 0:
        return
    f = [fmul(c, s32((m.o(0xC0BA, i) & 0xFFFF) << 8)) for c in m.vec(SPEED + 12 * i)]
    v_neg(m, COLLISION)
    _push_rotate(m, m.vec(COLLISION), f, j)
    F_2e7c5(m, i, i)
    m.svec(SPEED + 12 * i, [0, 0, 0])


def _bound_ratio(m, num, den):         # (num << 8) / den, bounded to [0x40, 0x400]
    return mini(maxi(0x40, ldiv(s32(num << 8), den)), 0x400)


def _collision_ship(m, i, j, rel):
    """0x2bbef : ship i against j. Type 9 or missile without shooter : end of j (test on
    the image) ; ships : once per contact (C078), j pushed out of the radii, speeds along
    the impact exchanged according to the masses (ratios bounded to [1/4, 4]), torques (0x28ae9) and
    damage (relative speed^2 / 2) on both sides ; type 13 : i moves back and takes its speed."""
    tj = m.o(TYPE, j)
    if tj == 9 or (tj == 10 and m.b(0xC30E + j) == -1):
        if not m.display(0x48610, j) and (m.w(0x6624) == 0 or i != 0):
            F_286e6(m, j)
    if m.o(TYPE, j) not in (9, 12, 13):
        return
    if m.b(0xC078 + i) == j:
        return
    F_84b2(m, 0x1C, i, 10)
    m.sb(0xC078 + j, i)
    m.sb(0xC078 + i, j)
    c = m.vec(COLLISION)
    L = s32(m.t.length(c))
    R = s32(m16(m.o(RADIUS, i) + m.o(RADIUS, j)) << 8)
    q = mini(fdiv(R, L), 0x7D000)
    m.svec(pv(j), [s32(a + fmul(x, q)) for a, x in zip(m.vec(pv(i)), c)])
    vi, vj = m.vec(SPEED + 12 * i), m.vec(SPEED + 12 * j)
    A = _project(m, vi, c)              # components along the impact
    B = [s32(x - y) for x, y in zip(vi, A)]
    Cj = _project(m, vj, c)
    D = [s32(x - y) for x, y in zip(A, Cj)]
    deg = m16(m16(s32(m.t.length(D)) >> 8) ** 2) >> 1
    mi, mj = m.o(0xC0BA, i) & 0xFFFF, m.o(0xC0BA, j) & 0xFFFF
    M = s32(mi + mj)
    q1 = _bound_ratio(m, s32(mi - mj), M)
    t = [s32(fmul(x, q1) + y) for x, y in zip(D, Cj)]
    e = s32(fmul(s32(m.t.length(t)), lmul(mi, 0x600)) + 0xA00)
    m.svec(SPEED + 12 * i, [s32(x + y) for x, y in zip(t, m.vec(SPEED + 12 * i))])
    if m.o(TYPE, i) == 12:
        f = [fmul(s32(-x), e) for x in flight.normalise(m.t, B)]
        _torque_impact(m, c, f, i)
        _damage(m, j, i, deg, [s32(-x) for x in rel])
    B2 = [s32(x - y) for x, y in zip(m.vec(SPEED + 12 * j), Cj)]
    q2 = _bound_ratio(m, s32(mi + mi), M)
    t = [s32(fmul(x, q2) + y) for x, y in zip(D, Cj)]
    m.svec(SPEED + 12 * j, [s32(x + y) for x, y in zip(t, m.vec(SPEED + 12 * j))])
    if m.o(TYPE, j) == 12:
        f = [fmul(s32(-x), e) for x in flight.normalise(m.t, B2)]
        v_neg(m, COLLISION)
        _torque_impact(m, m.vec(COLLISION), f, j)
        _damage(m, i, j, deg, rel)
    if m.o(TYPE, j) == 13:
        m.svec(pv(i), [s32(a - b) for a, b in zip(m.vec(pv(i)), m.vec(SPEED + 12 * i))])
        m.sl(SETPOINT + 4 * i, 0)
        m.svec(SPEED + 12 * i, m.vec(SPEED + 12 * j))



# --- creation of a ship, new wave (1135, 1150), order 4, modes 1 and 8 (11CA, 11DF) -------------------
def _record_ship(m, s, rec):
    """End of 0x2cacc for a ship (types >= 12) : shields (current and maximum), armour,
    energy, damage at 0, maximum speed (0x26b0d), pilot (C8B8 = 4), weapons of the ship_class ;
    player : selected weapons (6630 gun, 6632 other)."""
    for a in (0xC430, 0xC988):
        m.sw(a + 4 * s, m.w(rec + 0x5B))
        m.sw(a + 2 + 4 * s, m.w(rec + 0x5D))
    for k, c in enumerate((0x5F, 0x61, 0x63, 0x65)):
        m.sw(0xC85E + 8 * s + 2 * k, m.w(rec + c))
    m.sl(0xBE6C + 4 * s, m.l(rec + 0xC))
    m.sb(0xC3A0 + s, 0)
    m.sb(0xD22C + s, 0)
    F_26b0d(m, s)
    m.sb(0xC8B8 + s, 4)
    b = _weapon(s, 0)
    src = bytes(m.d[(rec + 0x28 + k) & 0xFFFF] for k in range(0x33))   # (16 bits, like the original)
    for k in range(0x33):
        m.d[(b + k) & 0xFFFF] = src[k]
    if s == 0:
        m.sw(0x6632, -1)
        m.sw(0x6630, -1)
        for k in range(m.b(b) - 1, -1, -1):
            if m.b(b + 5 + 5 * k) == 0:
                if m.w(_class(m.w(b + 1 + 5 * k)) + 2) == 8:
                    m.sw(0x6630, m.w(b + 1 + 5 * k))
                else:
                    m.sw(0x6632, k)
    m.so(0xBE3A, s, 100)
    m.sb(0xCA3C + s, -1)


def _rotate_object(m, k, angle, axis):    # 0x27d1f / 0x27d50 / 0x27d81 : then 0x27c33
    d, h, a = (m.vec(x + 12 * k) for x in (RIGHT, TOP, FRONT))
    if axis == "pitch":
        h, a = flight.rotate(m.t, angle, h, a)
    elif axis == "yaw":
        d, a = flight.rotate(m.t, angle, d, a, yaw=True)
    else:
        d, h = flight.rotate(m.t, angle, d, h)
    for x, v in zip((RIGHT, TOP, FRONT), (d, h, a)):
        m.svec(x + 12 * k, v)
    F_27c33(m, k)


def _point(n):                           # navigation point n of the mission (DGROUP:689B)
    return 0x689B + 0x4D * n


def F_3e769(m, k):
    """Next command of the script of ship k (address C670 + 2 k, advanced) -> B7B6 : 0 word
    BFC2 ; 1 aimed angles (yaw, pitch, roll) and setpoint (word << 8) ; 2 destruction ; 3 shot
    (0x2f726) ; 4 state 1 ; other : nothing."""
    si = m.o(0xC670, k) & 0xFFFF
    c = m.w(si)
    m.so(0xB7B6, k, c)
    si += 2
    if c == 0:
        m.so(0xBFC2, k, m.w(si))
        si += 2
    elif c == 1:
        m.so(AIMED_YAW, k, m.w(si))
        m.so(AIMED_PITCH, k, m.w(si + 2))
        m.so(AIMED_ROLL, k, m.w(si + 4))
        m.sl(SETPOINT + 4 * k, s32(m.w(si + 6) << 8))
        si += 8
    elif c == 2:
        F_2e7c5(m, -1, k)
    elif c == 3:
        F_2f726(m, k)
    elif c == 4:
        m.so(STATE, k, 1)
    m.so(0xC670, k, si)


def F_3e81e(m, k):
    """Script of ship k at each step (the attract demo, AC = 2 : instead of the decision) : command 0 :
    BFC2 counted down, at 0 the next command ; 1 : once the three aimed angles reached, the next one (the
    original's test : a boolean, the player's speed (CAE2) longer than the setpoint - 0x400, below the
    setpoint + 0x400) ; 3, 4 : the next at once ; 2, other : nothing."""
    c = m.o(0xB7B6, k)
    if c == 0:
        m.so(0xBFC2, k, m16(m.o(0xBFC2, k) - 1))
        if m.o(0xBFC2, k) == 0:
            F_3e769(m, k)
    elif c == 1:
        if m.o(AIMED_YAW, k) == 0 and m.o(AIMED_PITCH, k) == 0 and m.o(AIMED_ROLL, k) == 0:
            length = s32(m.t.length(m.vec(SPEED)))
            sp = m.l(SETPOINT + 4 * k)
            b = 1 if length > s32(sp - 0x400) else 0
            if b < s32(sp + 0x400):
                F_3e769(m, k)
    elif c in (3, 4):
        F_3e769(m, k)


def F_31763(m, k):
    """Starting order of ship k : navigation point (ADC4), according to the order (AE4C) ; named
    pilot (byte D1A2) from the level, aggressiveness 0."""
    m.sb(0xC236 + k, 0)
    F_44e3f(m, k)
    m.so(STATE, k, -1)
    di = m.o(0xD3E6, k)
    m.svec(0xADC4 + 12 * k, m.vec(_point(m.w(0xC178))))
    o = m.o(0xAE4C, k)
    if 1 <= o <= 4:
        m.so(0xD3E6, k, di)
    elif o == 6:
        m.svec(0xADC4 + 12 * k, m.vec(_point(di)))
    elif o == 7:                         # (stage 7, manoeuvre 0 ; outside team 1 : like 10)
        m.so(0xC364, k, 7)
        m.so(MANOEUVRE, k, 0)
        if m.o(TEAM, k) != 1:
            import mission
            mission.F_460dc(m, m.w(0x955E), 0xADC4 + 12 * k)
    elif o == 10:                        # point of the order : that of ship [955E] (0x460dc)
        import mission
        mission.F_460dc(m, m.w(0x955E), 0xADC4 + 12 * k)
    elif o == 8:                         # scripted ship : script at the address of the "pilot"
        m.so(0xC670, k, m.o(PILOT, k))
        m.so(PILOT, k, 2)
        F_3e769(m, k)
    p = m.o(PILOT, k)
    m.sb(0xD1A2 + k, p - 5 if p > 4 else -1)
    m.sb(AGGRESSION + k, 0)


def F_314aa(m, k, p, n):
    """Ship k from pilot record p (DGROUP:6E80 + 0x2A p) : state reset,
    position at navigation point n + offset, orientation (yaw, pitch, roll), team,
    speed, level, order, group, leader."""
    for a in (0xD236, 0xCA3C):
        m.sb(a + k, -1)
    m.so(0xBFE0, k, -1)
    m.sb(0xC458 + k, 0)
    m.so(0xBFC2, k, 0)
    for a in (0xD22C, 0xC3A0, 0xBD0E, 0xBFD6):
        m.sb(a + k, 0)
    m.so(0xC17A, k, 0)
    m.so(0xC670, k, 0)
    m.so(0xB7B6, k, 0)
    m.sb(0xB84A + k, 1)
    m.so(0xC974, k, p)
    m.sb(0xC16E + k, n)
    f = 0x6E80 + 0x2A * p
    m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(_point(m.b(f + 8))), m.vec(f + 9))])
    _rotate_object(m, k, m16(-m.w(f + 0x15)), "yaw")
    _rotate_object(m, k, m16(-m.w(f + 0x17)), "pitch")
    _rotate_object(m, k, m.w(f + 0x19), "roll")
    m.so(TEAM, k, m.w(f + 2))
    m.sl(SETPOINT + 4 * k, s32(m.w(f + 0x1C) << 8))
    m.so(PILOT, k, m.w(f + 0x20))
    F_4573c(m, k, m.w(f + 6))
    m.so(0xD3E6, k, m.b(f + 0x29))
    m.so(0xC960, k, F_45353(m, m.b(f + 0x27)))
    F_313b8(m, k, f)
    m.svec(SPEED + 12 * k, [0, 0, 0])
    F_31763(m, k)


def F_3160b(m, k):                       # duration of the decisions (CA4C) and offset (C9B0)
    m.sb(0xCA4C + k, m.b(0x10D4 + 2 * m.o(PILOT, k)))
    m.sb(0xC9B0 + k, 1)
    di = 1
    while di <= 9:
        if m.o(TYPE, di) == 12 and di != k and m.b(0xC9B0 + di) == m.b(0xC9B0 + k) \
                and m.b(0xCA4C + di) == m.b(0xCA4C + k):
            m.sb(0xC9B0 + k, m.b(0xC9B0 + k) + 1)
            di = 1
            if m.b(0xC9B0 + k) > m.b(0xCA4C + k):
                break
        di += 1


def F_30598(m, k):                       # order 7 : ship waiting (type 1)
    if m.o(0xAE4C, k) == 7:
        m.so(0xBB8E, k, m.o(TYPE, k))
        m.so(TYPE, k, 1)


def F_315db(m, p):
    return 1 if p == m.w(0x9560) or any(m.w(0x9562 + 2 * k) == p for k in range(8)) else 0


def F_30538(m, x):                       # is pilot x available ?
    if x <= 4:
        return 1
    if x == 13:
        return 1 if m.w(0xAE) != 4 else 0
    if 5 <= x <= 12:
        return 1 if m.w(0xC256 + 2 * x) == 0 else 0
    if 14 <= x <= 17:
        return F_44d10(m, x - 14, 1)
    return 0


def F_3166d(m, p, n, di=None):
    """Ship of record p (a place among 1-9) at point n ; returns its number or -1. Record of
    type 0x16 (asteroids) or 0x17 (mines) : area (0x49150) at point n + offset of the record,
    radius +0x1C + 3000, number +0x20 ; then returns di, the register of the caller (0x312dd : the
    number of the record in the wave, like the original)."""
    if p == -1:
        return -1
    f = 0x6E80 + 0x2A * p
    typ = m.w(f)
    if typ in (0x16, 0x17):
        import asteroids
        v = [s32(a + b) for a, b in zip(m.vec(0x689B + 0x4D * n), m.vec(f + 9))]
        asteroids.F_49150(m, typ, v, m16(m.w(f + 0x1C) + 0xBB8), m.w(f + 0x20))
        return di
    if F_45353(m, p) != -1 or m.b(f + 0x26) != 0:
        return -1
    if m.w(f + 6) != 8 and not F_30538(m, m.w(f + 0x20)):
        if m.w(f + 0x20) <= 8:
            return -1
        m.sw(f + 0x20, 3)
    m.sb(f + 8, n)
    if F_315db(m, p):
        n = -1
    k = F_2c945(m, typ, -1)
    if k != -1:
        F_314aa(m, k, p, n)
        F_3160b(m, k)
        F_30598(m, k)
    return k


def F_3121b(m, k, dmin):                 # free place : far enough from the player, nothing within 2 radii
    if F_27e1d(m, k, 0) < dmin:
        return 0
    for s in range(0x40):
        if s == k or m.o(TYPE, s) < 8:
            continue
        m.svec(COLLISION, [s32(b - a) for a, b in zip(m.vec(pv(k)), m.vec(pv(s)))])
        if F_8ee0(m, COLLISION, m16(m16(m.o(RADIUS, s) + m.o(RADIUS, k)) << 1)):
            return 0
    return 1


def F_312a4(m, k, dmin, dmax):           # random placement around the player
    if k == -1:
        return
    while not F_3121b(m, k, dmin):
        m.svec(pv(k), [s32(a + b) for a, b in
                       zip(m.vec(pv(0)), _vector_random(m, random(m, dmax)))])


def F_30dfc(m, f):
    """Start of a wave (wave record f) : images of the types 13 freed (0x30771), classes of the
    escorts (places 1-2 of C13A, 0xD bytes) : those the wave no longer uses unloaded
    (0x30afb), its own (f + 0x35, 2) loaded at the first free place (0x307f9). Memory and
    images : outside the model."""
    m.display(0x5363)
    for s in range(10):                  # 0x30771
        if m.o(TYPE, s) == 13:
            m.display(0x70C4, 0xC754 + 4 * s)
            m.so(0xBFE0, s, -1)
    for si in (1, 2):
        b = m.b(0xC13A + 0xD * si)
        if b != -1 and not any(m.w(f + 0x35 + 2 * k) == b for k in range(2)):
            m.display(0x30AFB, si)
            m.sb(0xC13A + 0xD * si, -1)
    for d in range(2):
        w = m.w(f + 0x35 + 2 * d)
        if w != -1 and not any(m.b(0xC13A + 0xD * k) == w for k in range(4)):
            free = [k for k in range(4) if m.b(0xC13A + 0xD * k) == -1]
            if free:
                m.display(0x307F9, w, free[0])
    m.display(0x5386)


def F_6b50(m):                           # time bonus (long 9D9C)
    a = lmul(m.w(0x307B) + 1, 1000)
    b = lmul(m.w(0x3079), 100)
    c = s32(m16((m.w(0x3079) + 1) * m.w(0x9D96)) * 2)
    m.sl(0x9D9C, s32(a + b + c))


def F_6b9b(m):                           # time of the wave (9D96)
    m.sw(0x9D96, m16(m.w(0x307B) * 400 + 0x960))


def F_312dd(m):
    """Next wave : TrainSim (3077) : music, time ; wave record (DGROUP:682F + 0x4D x
    (660B + C178)) : ships created (0x3166d) and placed between 5 000 and 10 000 from the player."""
    if m.w(0x3077):
        m.display(0x7EEB, 0x15, 2, 0)
        m.sw(0xC4, 0x3C if m.w(0x660B) == -1 else 0x1E)
        F_6b50(m)
        F_6b9b(m)
    if m.w(0x660B) != -1 and m.w(0xAC) == 0:
        f = 0x682F + 0x4D * m16(m.w(0x660B) + m.w(0xC178))
        b = m.b(f + 0x1E)
        v = m.w(0x660B)
        m.sw(0x660B, v + 1)
        if b == v:
            F_30dfc(m, f)
            m.sb(f + 0x1E, -1)
            for d in range(10):
                F_312a4(m, F_3166d(m, m.w(f + 0x39 + 2 * d), m.w(0xC178), d), 5000, 10000)
        else:
            m.sw(0x660B, -1)


def F_45779(m, i, o):
    if m.o(0xCDE2, i) == 6:
        m.so(0xAE4C, i, o)
    else:
        F_4573c(m, i, o)


def F_45eaa(m, i):                       # takes the order, the group and the point of the leader
    c = m.o(0xC960, i)
    if c != -1 and m.o(TYPE, i) >= 12:
        m.so(0xAE4C, i, m.o(0xAE4C, c))
        m.so(0xD3E6, i, m.o(0xD3E6, c))
        m.svec(0xADC4 + 12 * i, m.vec(0xADC4 + 12 * c))
        m.so(0xC960, i, -1)


def F_45f18(m, i):                       # the leader is lost : i replaces him
    c = m.o(0xC960, i)
    if c != -1 and m.o(TYPE, i) >= 12:
        F_45eaa(m, i)
        m.so(0xC960, i, m.o(0xC960, c))
        for s in range(10):
            if m.o(0xC960, s) == c:
                m.so(0xC960, s, i)


def F_44d82(m, i):
    x = m16(m.o(PILOT, i) - 14)
    F_24410(m, i, F_44d10(m, x, 4))
    F_44d44(m, x, 8)


def F_46337(m, i, c, mode):
    if m.o(0xCDE2, i) != mode:
        F_457a6(m, i, mode)
        if m.b(0xD1A2 + i) > 8 and not F_44d10(m, m16(m.o(PILOT, i) - 14), 8):
            F_44d82(m, i)
    m.sb(TARGET + i, c)


def _place_formation(m, c, off):         # 0x43fbe : place of the leader + offset + 3 x his speed
    p = m.vec(pv(c))
    for k, axis in ((2, FRONT), (1, TOP), (0, RIGHT)):
        p = _shift(m, p, m.vec(axis + 12 * c), m.w(off + 2 * k))
    v = m.vec(SPEED + 12 * c)
    return [s32(a + 3 * b) for a, b in zip(p, v)]


def F_4432e(m, i, p, c):
    _join(m, i, m.vec(p), c)


def _join(m, i, p, c):
    """0x4432e : join place p in the formation of leader c : catch up (maximum speed, beyond
    3 000 afterburner), adjust the speed (0x44018), or that of the leader ; in place (< 200) :
    axes of the leader ; turns bounded to 10 and roll aligned within 700."""
    F_27e41(m, i, [s32(a + b) for a, b in zip(m.vec(pv(i)), m.vec(FRONT + 12 * c))])
    cos1 = m.w(COS_I)
    F_27e41(m, i, p)
    if m.w(COS_I) < 40:
        F_2d124(m, i, 0x500)
    elif m.w(DIST) > 2000:
        F_4596c(m, i)
        if m.w(DIST) > 3000 and m.w(COS_I) > 70 and F_44ee4(m, i):
            F_2f80d(m, i, 5)
    elif m.w(DIST) > 200:
        F_44018(m, i, m.w(DIST), m.l(SETPOINT + 4 * c))
    else:
        F_2d124(m, i, m.l(SETPOINT + 4 * c))
    if m.w(DIST) < 200:
        F_2d1c9(m, i)
        if cos1 > 90:
            F_27bc4(m, c, i)
            return
        if c != -1:
            _aim_vec(m, i, 0, m.vec(FRONT + 12 * c))
    elif F_45440(m, i):
        _aim_vec(m, i, 0, m.vec(VEC_TMP))
    if m.w(DIST) < 700:
        F_4522e(m, i, 10)
        if cos1 > 90:
            m.so(AIMED_ROLL, i, F_27f90(m, i, c))


def F_44473(m, i):                       # mode 8 : keep its place in the formation
    c = m.o(0xC960, i)
    p = _place_formation(m, c, 0xC1FA + 6 * i)
    m.svec(0xCA6A + 12 * i, p)
    _join(m, i, p, c)


def F_424f2(m, i):
    """Order 4 (escort of leader C960) : without a leader, order 0 ; leader lost, i replaces him ; mode
    of the leader (4, 6) taken over ; then according to the mode : -1 -> 8, 4 / 6 combat, 8 formation."""
    c = m.o(0xC960, i)
    if c == -1:
        F_45779(m, i, 0)
        return
    if F_451dd(m, c):
        F_45f18(m, i)
        return
    if m.o(0xCDE2, c) in (6, 4) and m.o(0xCDE2, i) != m.o(0xCDE2, c):
        F_46337(m, i, m.b(TARGET + i), m.o(0xCDE2, c))
    mode = m.o(0xCDE2, i)
    if mode == -1:
        F_457a6(m, i, 8)
    elif mode in (4, 6):
        F_421ac(m, i, F_42069(m, i))
    elif mode == 8:
        F_44473(m, i)
    elif mode == 9:
        F_421cd(m, i)
    else:
        F_457a6(m, i, -1)                # (0x41e94)


def F_425d0(m, i):
    if m.o(TEAM, i) == 0:
        F_42466(m, i)
        return
    F_424f2(m, i)


def F_42250(m):                          # the wingman breaks the formation (6645) : no more count
    m.sw(0x6645, 1)
    m.sw(0x6647, -1)


def F_42245(m):                          # the wingman keeps the formation (6645 = 0)
    m.sw(0x6645, 0)


def F_457d0(m, i, mode):                 # tactical mode changed (manoeuvre ended: 0x45821)
    F_2d1c9(m, i)
    F_45821(m, i, -1)
    m.so(0xCDE2, i, mode)


def F_4549b(m, j):
    """An enemy fighter (not in state 9, another team) targeting j from behind (0x4546b) -> CA4A =
    it, 1 ; else CA4A = -1, 0."""
    for s in range(10):
        if m.o(TYPE, s) < 0xC or m.o(STATE, s) == 9 or m.o(TEAM, s) == m.o(TEAM, j):
            continue
        if m.b(TARGET + s) == j and F_4546b(m, j, s):
            m.sw(0xCA4A, s)
            return 1
    m.sw(0xCA4A, -1)
    return 0


def F_42261(m, k):
    """End of the count of the wingman (6647) according to his pilot k : he breaks the formation, or waits
    again (-40) ; pilot 5 : one chance in two."""
    if k <= 4 or k in (8, 0xB, 6) or (k == 5 and random(m, 100) < 50):
        F_42250(m)
    else:
        m.sw(0x6647, -40)


def F_221c4(m):                          # radio message in progress (8D96)
    return 1 if m.w(0x8D96) > 0 else 0


def F_27f36(m, i, p):
    """Cosine (x 100) between the front of i and the direction from i to point p (B854)."""
    v = [s32(b - a) for a, b in zip(m.vec(pv(i)), m.vec(p))]
    n = s32(m.t.length(v))
    if n != 0:
        v = [fdiv(c, n) for c in v]
    c = m16(m16(flight.dot(v, m.vec(FRONT + 12 * i))) * 100) >> 8
    m.sw(COS_I, c)
    return c


def F_4598f(m, i, j):                    # speed of j
    F_2d124(m, i, m.l(SETPOINT + 4 * j))


def F_422ac(m, i):
    """Wingman, mode 8 : his place in the formation (0x44473) ; if an enemy aims at the leader from
    near, count (6647) then he breaks, or says it on the radio ; else, an enemy near : message ;
    far from the leader, he joins him (afterburner if he turns his back to him and goes slowly)."""
    c = m.o(0xC960, i)
    if c == -1:
        c = i
    F_44473(m, i)
    a = m.w(0x662C)
    if F_45cb9(m, c, 0x2EE0):
        if i == a or a == -1:
            if m.w(0x6647) < -1:
                m.sw(0x6647, m.w(0x6647) + 1)
            elif m.w(0x6647) != -1:
                m.sw(0x6647, m.w(0x6647) - 1)
                if m.w(0x6647) == 0:
                    F_42261(m, m.o(PILOT, i))
        if m.w(0x6645):
            F_46337(m, i, m.w(0xCA4A), 6)
        elif i == a and m.w(0x6647) == -1:
            F_24410(m, i, 3)
            m.sw(0x6647, 0x28)
    elif i == a and m.w(0x31C2) != m.w(0x660B) and F_45afa(m, i, 0x3E80) \
            and not F_221c4(m) and m.w(0x6624) == 0:
        F_24410(m, i, 2)
        m.sw(0x31C2, m.w(0x660B))
    if m.o(STATE, i) == -1 and F_27e1d(m, i, c) > 0x2328:
        if F_27f36(m, i, pv(c)) > 0x55 and F_2d1ed(m, i) < 0x6E:
            F_2f80d(m, i, 0xA)
        else:
            F_281ac(m, i, c)
            F_4598f(m, i, c)


def F_423f4(m, i):
    """Wingman, mode 9 (stage BEA8) : 0 -> imposed turn (aimed angles), 1 -> done, combat of his
    target ; then reset to 0."""
    e = m.b(0xBEA8 + i)
    if e == 0:
        F_2d1c9(m, i)
        m.so(AIMED_YAW, i, -30)
        m.so(AIMED_ROLL, i, -45)
        m.so(AIMED_PITCH, i, -20)
        m.sb(0xBEA8 + i, e + 1)
    elif e == 1:
        if F_45440(m, i):
            F_46337(m, i, m.b(TARGET + i), 6)
    else:
        m.sb(0xBEA8 + i, 0)


def F_45d23(m, j):
    """The ship (types 12-13, not in state 9, of a team other than j's) closest of those
    aiming at j (CA4A, distance CE96 ; unsigned) ; true if there is one."""
    m.sw(0xCA4A, -1)
    for s in range(10):
        if m.o(TYPE, s) < 12 or m.o(STATE, s) == 9 or m.o(TEAM, s) == m.o(TEAM, j) \
                or m.b(TARGET + s) != j:
            continue
        d = F_27e1d(m, s, j)
        if m.w(0xCA4A) == -1 or (d & 0xFFFF) < (m.w(DIST) & 0xFFFF):
            m.sw(0xCA4A, s)
            m.sw(DIST, d)
    return 1 if m.w(0xCA4A) != -1 else 0


def F_4590e(m, i):                       # half speed of its ship_class
    F_2d124(m, i, s32((m.w(0x49F2 + 0x6F * m.o(CLASS, i)) >> 1) << 8))


def F_282c9(m, i, p):                    # aim at point p, then aimed yaw reversed (+-90)
    F_28177(m, i, p)
    v = m.o(AIMED_YAW, i)
    m.so(AIMED_YAW, i, v + 0x5A if v < 0 else v - 0x5A)


def F_282fd(m, i, j):
    F_282c9(m, i, pv(j))


def F_42ea2(m, i, j):                    # join j ; within 5000 : mode 5, turn away
    d = F_27e1d(m, i, j)
    F_42caa(m, i, j, d)
    if d < 0x1388:
        F_457a6(m, i, 5)
        F_282fd(m, i, j)


def F_42ee7(m, i):
    """Order 3 (attack of the designated ship D3E6) : without it, order 0 ; every 10 steps, a
    ship aiming at it within 6000 -> combat ; sometimes far from it -> mode 1 ; then according to the
    mode : -1 -> 5, 1 join (0x42ea2), 5 enemy near or half speed and detour, 6 combat."""
    j = F_45353(m, m.o(0xD3E6, i))
    if j == -1:
        F_45779(m, i, 0)
        return
    n = m.b(0xC236 + i)
    if int(n / 10) * 10 == n and F_45d23(m, j) and m.w(DIST) < 0x1770 and m.o(0xCDE2, i) != 6:
        F_46337(m, i, m.w(0xCA4A), 6)
    if m.o(0xCDE2, i) != 1 and m.b(0xC236 + i) & 7 == 4 and F_27e1d(m, i, j) > 0x2710:
        F_457a6(m, i, 1)
    mode = m.o(0xCDE2, i)
    if mode == -1:
        F_457a6(m, i, 5)
    elif mode == 1:
        F_42ea2(m, i, j)
    elif mode == 5:
        c = F_45a56(m, i, 0x1B58)
        m.sb(TARGET + i, c)
        if m.b(TARGET + i) != -1:
            F_46337(m, i, m.b(TARGET + i), 6)
        else:
            F_4590e(m, i)
            if F_45440(m, i):
                F_282fd(m, i, j)
    elif mode == 6:
        F_421ac(m, i, F_42069(m, i))
    else:
        F_457a6(m, i, -1)


def F_43033(m, i):
    """Order 9 (escort of the designated ship D3E6) : without it (0x451dd), order 0 ; mode 3 : an enemy aiming at
    i within 3 500 -> combat ; within 2 500 of it : mode 3 again (0x4573c) ; else the maximum speed if an enemy
    aims at it within 9 000, cruise speed otherwise, and towards it once the angles are reached ; mode 6 :
    combat ; the others : mode 3."""
    j = F_45353(m, m.o(0xD3E6, i))
    if F_451dd(m, j):
        F_45779(m, i, 0)
        return
    mode = m.o(0xCDE2, i)
    if mode == 3:
        if F_45cb9(m, i, 0xDAC):
            F_46337(m, i, m.w(0xCA4A), 6)
        if F_27e1d(m, i, j) < 0x9C4:
            F_4573c(m, i, 3)
            return
        if F_45cb9(m, j, 0x2328):
            F_4596c(m, i)
        else:
            F_4593e(m, i)
        if F_45440(m, i):
            F_281ac(m, i, j)
    elif mode == 6:
        F_421ac(m, i, F_42069(m, i))
    else:
        F_457a6(m, i, 3)


def F_42466(m, i):
    """Order 4 of a ship of team 0 (wingman of the player) according to his tactical mode : -1 -> 8,
    4 / 6 combat, 8 formation (0x422ac), 9 turn (0x423f4), the others -> -1."""
    mode = m.o(0xCDE2, i)
    if mode == -1:
        F_457a6(m, i, 8)
    elif mode == 4:
        F_421ac(m, i, F_420b3(m, i))
    elif mode == 6:
        F_421ac(m, i, F_42069(m, i))
    elif mode == 8:
        F_422ac(m, i)
    elif mode == 9:
        F_423f4(m, i)
    else:
        F_457a6(m, i, -1)


def F_42caa(m, i, j, d):                 # join j (aim, rarely turn ; afterburner)
    if F_45440(m, i):
        if percent(m) < 95:
            F_281ac(m, i, j)
        else:
            F_43ed8(m, i, 20)
    if d > 2000 and F_44ee4(m, i):
        F_2f80d(m, i, 10)
    else:
        F_4596c(m, i)


def F_42d29(m, i, j):
    """Modes 1 and 8 of order 2 : join the leader j ; enemy within 10 000, three times nearer than j (or j dormant,
    type 1) : the group scatters (0x4567e), the enemy as target ; within 5 000 : mode 4 (combat)."""
    d = F_27e1d(m, i, j) & 0xFFFF
    if m.o(TYPE, j) != 1:
        threshold = m16(70 - 15 * maxi(0, mini(4, m.o(PILOT, i))))
        if F_4646e(m, i) > threshold and d > 5000:
            F_42caa(m, i, j, d)
            return
    e = F_45a56(m, i, 10000)
    if e != -1 and ((m16(m.w(DIST) * 3) & 0xFFFF) < d or m.o(TYPE, j) == 1):
        F_4567e(m, i)                    # (the group scatters, the enemy as target)
        m.sb(TARGET + i, e)
        return
    if d < 5000:
        F_46337(m, i, j, 4)
    else:
        F_42caa(m, i, j, d)



def F_313b8(m, k, f):
    """Predefined formation (byte +0x28 of record f) : place of k relative to the head leader
    (table DGROUP:FE4, 0x30 bytes per formation, 6 per place) at C1FA + 6 k ; except player leader
    (without D92) : axes of the leader, position at the navigation point + offset, speed of the leader."""
    if m.b(f + 0x28) == -1:
        return
    si, leader = f, k
    while m.b(si + 0x27) != -1:
        leader = F_45353(m, m.b(si + 0x27))
        si = 0x6E80 + 0x2A * m.b(si + 0x27)
    a = 0xFE4 + m16(m.b(f + 0x28) * 0x30) + m.b(f + 0x1B) * 6
    b = 0xFE4 + m16(m.b(si + 0x28) * 0x30) + m.b(si + 0x1B) * 6
    for n in range(3):
        m.sw(0xC1FA + 6 * k + 2 * n, m.w(a + 2 * n) - m.w(b + 2 * n))
    if leader == 0 and m.w(0xD92) == 0:
        return
    F_27bc4(m, leader, k)
    m.svec(pv(k), [s32(x + y) for x, y in zip(m.vec(_point(m.b(si + 8))), m.vec(si + 9))])
    p = m.vec(pv(k))
    for n, axis in ((2, FRONT), (1, TOP), (0, RIGHT)):
        p = _shift(m, p, m.vec(axis + 12 * k), m.w(0xC1FA + 6 * k + 2 * n))
    m.svec(pv(k), p)
    m.sl(SETPOINT + 4 * k, s32(m.w(si + 0x1C) << 8))


# --- a full flight step (0x5515) ----------------------------------------------------------------------
def _read_object(m, i):                   # (fields read by the models of flight.py)
    w = lambda a: m.o(a, i)
    return {"i": i, "type": w(TYPE), "state": w(STATE), "c364": w(0xC364), "ship_class": w(CLASS),
            "timer": w(TIMER), "aim_pitch": w(AIMED_PITCH), "aim_yaw": w(AIMED_YAW),
            "aim_roll": w(AIMED_ROLL), "fuel": m.l(0xBE6C + 4 * i),
            "pitch": w(0xBF42), "yaw": w(0xBD9A), "roll": w(0xD1AC),
            "d1a2": m.b(0xD1A2 + i), "flags_c38c": w(FLAG_BITS),
            "setpoint": m.l(SETPOINT + 4 * i), "position": m.vec(pv(i)),
            "speed": m.vec(SPEED + 12 * i), "right": m.vec(RIGHT + 12 * i),
            "top": m.vec(TOP + 12 * i), "front": m.vec(FRONT + 12 * i)}


def _rotations(m, i):                    # 0x2b155 (flight.rotations)
    o = flight.rotations(m.t, _read_object(m, i))
    for a, n in ((RIGHT, "right"), (TOP, "top"), (FRONT, "front")):
        m.svec(a + 12 * i, o[n])
    for a, n in ((0xBF42, "pitch"), (0xBD9A, "yaw"), (0xD1AC, "roll")):
        m.so(a, i, o[n])


def _motion(m, i):                    # 0x2b1e0 (flight.motion)
    if m.o(TYPE, i) >= 11:
        e = m.o(STATE, i)
        if e == 5:                       # drift : end once in 10
            m.sb(0xC458 + i, 0)
            if random(m, 100) < 10:
                F_4588f(m, i, -1)
        elif e == 6:                     # braking : speed brought back to the setpoint
            F_458e1(m, i)
            v = flight.normalise(m.t, m.vec(SPEED + 12 * i))
            m.svec(SPEED + 12 * i, [fmul(c, m.l(SETPOINT + 4 * i)) for c in v])
            if m.l(SETPOINT + 4 * i) == 0:
                F_4588f(m, i, -1)
    o = _read_object(m, i)
    r = flight.motion(m.t, o)
    if o["type"] >= 11 and o["state"] == 1 and o["c364"] != 1 and r["state"] == -1 \
            and m.l(0x9152) != 0:            # end of the afterburner : its sound stopped (0x8494)
        m.display(0x8494, m.l(0x9152) & 0xFFFF, (m.l(0x9152) >> 16) & 0xFFFF, 0)
        m.sl(0x9152, 0)
    m.svec(SPEED + 12 * i, r["speed"])
    m.svec(pv(i), r["position"])
    m.so(STATE, i, r["state"])
    m.so(TIMER, i, r["timer"])
    m.sl(0xBE6C + 4 * i, r["fuel"])
    if r["c458"] is not None:
        m.sb(0xC458 + i, r["c458"])
    if i == 0 and o["type"] >= 11 and o["state"] < 5 and o["c364"] != 1:
        m.svec(0xBB82, r["acc"])


def _actuator(m, i):                   # 0x2ceb6 (flight.actuator)
    if m.o(STATE, i) == 8:                # shaken : recovers if flag 1, or at random
        if F_44df8(m, i, 1):             # (timer elapsed and steadiness of the pilot, 0x46036)
            F_4588f(m, i, -1)
        else:
            if m.o(0xBB8E, i) == -1 and F_46036(m, i, 7):
                m.so(STATE, i, -1)
            return
    o = _read_object(m, i)
    r = flight.actuator(m.t, o)
    for a, n in ((0xBF42, "pitch"), (0xBD9A, "yaw"), (0xD1AC, "roll"),
                 (AIMED_PITCH, "aim_pitch"), (AIMED_YAW, "aim_yaw"),
                 (AIMED_ROLL, "aim_roll")):
        m.so(a, i, r[n])


def F_6d95(m, i, f):
    """Distance from object i to the point of wave f (+0x1f), saturated integer (0x26d7c)."""
    v = [s32(b - a) for a, b in zip(m.vec(pv(i)), m.vec(f + 0x1F))]
    return en_word(m.t.length(v))


def F_6dd3(m, i):
    """First of the 16 waves (687C, 0x4D each) waiting (+0x1e = 1) whose point is
    closer than +0x2b to object i ; else the current wave C178."""
    for v in range(16):
        f = 0x687C + 0x4D * v
        if m.b(f + 0x1E) == 1 and F_6d95(m, i, f) < m.w(f + 0x2B):
            return v
    return m.w(0xC178)


def F_6e09(m):
    """Upkeep outside the TrainSim (every 32 steps) : the player arrives at a wave -> start of the
    wave (0x30e9f)."""
    v = F_6dd3(m, 0)
    if v != m.w(0xC178):
        import mission
        mission.F_30e9f(m, v)


def F_5549(m, p):                        # light of the cockpit (A868 + 6 k) going out
    if m.w(p) != 0:
        m.sw(p, m.w(p) - 4)
        m.sw(p + 2, 0)
        m.sw(p + 4, 0)
    else:
        m.sw(p + 2, 0)


def F_55be(m):
    """Upkeep : outside the TrainSim, every 32 / 16 steps (not modelled) ; cockpit view : lights
    going out, colours sent to the graphics driver (outside the model)."""
    if m.w(0xAC) == 0 and m.w(0x3077) == 0:
        if m.w(0xC0B8) & 0x1F == 0:
            F_6e09(m)
        if m.w(0xBFF6) and m.w(0xC0B8) & 0xF == 0:
            import asteroids
            asteroids.F_49196(m)
    if m.w(0x6624) == 0:
        for k in range(6):
            F_5549(m, 0xA868 + 6 * k)
            m.display(0x7A46, 0xA868 + 6 * k, 185 + k)   # (components, colour : the lights)
    elif m.l(0x8D98) != 0:               # (another view : the shields' alarm stopped)
        m.display(0x8494, m.l(0x8D98) & 0xFFFF, (m.l(0x8D98) >> 16) & 0xFFFF, 1)
        m.sl(0x8D98, 0)
        m.sb(0x8D91, 0)


def F_450da(m):
    for k in range(10):
        m.so(THREAT, k, -1)


def _smoke(m, s):                        # 0x2b67b, type 12 : smoke of a damaged ship
    if m.o(SCREEN_X, s) == -0x7FFF or m.w(0xC752) & 3:
        return
    if m.o(0xC17A, s) < m16((m.w(_class(m.o(CLASS, s)) + 0x10) >> 1) - 1):
        return
    k = F_286b8(m)
    if k == -1:
        return
    t = [fmul(c, s32(-(m.o(RADIUS, s) << 8))) for c in m.vec(FRONT + 12 * s)]
    m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(s)), t)])
    t = _vector_random(m, 20)
    m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), t)])
    m.svec(SPEED + 12 * k, [0, 0, 0])
    F_2cacc(m, k, F_ae23(m, 2, 0) + 0x34, s)
    m.so(0xC6D2, k, m.o(0xC6D2, s))
    if F_ae23(m, 3, 0) == 0:
        F_84b2(m, 7, s, -2)


def F_2b67b(m, s):
    t = m.o(TYPE, s)
    if t in (5, 6, 7, 9, 10):
        F_2b534(m, s)
    elif t == 12:
        _smoke(m, s)


def F_43536(m, i):                       # missile : explosion near a ship
    if m.o(0xBB8E, i) != -1:
        return
    for s in range(10):
        if s == i or m.o(TYPE, s) < 12:
            continue
        d = F_27e1d(m, i, s)
        if m.w(_class(m.o(CLASS, i)) + 4) > d or (d < 0x32 and random(m, 7) == 0):
            F_2e7c5(m, i, i)
            return


def F_2d245(m):                          # sort of the candidates (D240) by distance (BE58)
    n = m.b(0x6649)
    for di in range(n - 1):
        for si in range(di + 1, n):
            if m.w(0xBE58 + 2 * si) < m.w(0xBE58 + 2 * di):
                c, dd = m.b(0xD240 + di), m.w(0xBE58 + 2 * di)
                m.sw(0xBE58 + 2 * di, m.w(0xBE58 + 2 * si))
                m.sb(0xD240 + di, m.b(0xD240 + si))
                m.sw(0xBE58 + 2 * si, dd)
                m.sb(0xD240 + si, c)


def _candidate(m, s):
    n = m.b(0x6649)
    m.sb(0xD240 + n, s)
    m.sw(0xBE58 + 2 * n, m.w(DIST))
    m.sb(0x6649, n + 1)


def _aim_and_rush(m, i):              # aim at VEC_TMP, speed of the ship_class + 10
    _aim_vec(m, i, 0, m.vec(VEC_TMP))
    _rush(m, i)


def _rush(m, i):
    m.sl(SETPOINT + 4 * i, s32(s32(F_26ad0(m, i) + 10) << 8))


def F_435b0(m, i):
    """Decoy 0x1D : follows its target while it is ahead ; else looks for the nearest ship
    (< 9 000) ahead turning its back to it, preferably of drawing state 3, 2, 1 ;
    without a target, explodes."""
    if m.w(COS_I) >= 0 and m.b(TARGET + i) != -1:
        _aim_and_rush(m, i)
        return
    m.sb(TARGET + i, -1)
    m.sb(0x6649, 0)
    for s in range(10):
        if s == i or m.o(TYPE, s) < 12:
            continue
        F_27ead(m, i, s)
        if m.w(DIST) < 9000 and m.w(COS_I) > 0 and m.w(COS_J) < 0:
            _candidate(m, s)
    F_2d245(m)
    n = m.b(0x6649)
    if n > 0:
        pref = 3
        while pref > 0:
            for k in range(n):
                c = m.b(0xD240 + k)
                if m.o(TYPE, c) == 13 or m.b(0xC458 + c) == pref:
                    m.sb(TARGET + i, c)
                    pref = 0
                    break
            pref -= 1
    if m.b(TARGET + i) == -1:
        F_2e7c5(m, i, i)


def F_436e0(m, i):
    """Decoy 0x1E : active (C364 = 4), chooses the nearest enemy ship (or without byte BFD6)
    (< 9 000), then aims at it at full speed."""
    if m.o(0xC364, i) != 4:
        return
    if m.b(TARGET + i) == -1:
        m.sb(0x6649, 0)
        for s in range(10):
            if s == i or m.o(TYPE, s) < 12:
                continue
            if m.o(TEAM, s) == m.o(TEAM, m.b(0xC30E + i)) and m.b(0xBFD6 + s) != -1:
                continue
            d = F_27e1d(m, i, s)
            m.sw(DIST, d)
            if d < 9000:
                _candidate(m, s)
        F_2d245(m)
        if m.b(0x6649) > 0:
            m.sb(TARGET + i, m.b(0xD240))
    else:
        _aim_and_rush(m, i)


def F_434cf(m, s):
    """Dormant ship (type 1, an ambush) : perception of s by the player (0x27f24 = 0x27ead(0, s)), counter BFC2 + 1 ;
    beyond 1 000 of him with the counter above 1 000, or the counter above 200 within 1 000 to 4 000 in front of
    him (cos > 80) : it takes its type (BB8E)."""
    F_27ead(m, 0, s)
    m.so(0xBFC2, s, m.o(0xBFC2, s) + 1)
    d, c = m.w(DIST), m.o(0xBFC2, s)
    if d > 1000 and c > 1000 or c > 200 and 1000 < d < 4000 and m.w(COS_I) > 0x50:
        m.so(TYPE, s, m.o(0xBB8E, s))


def F_4334e(m, i):
    """Decision of a big ship (type 13) : sequencer, then the order ; without order (-1) : 0x43323 ; 5 : 0x41f68 ; 6 : 0x42a64 ; 7 : 0x42ad1 ; 10 : 0x41ea8 ; the
    others by ship_class : 0xF, 0x10 0x43259 ; 0xE, 0x11 to 0x15 0x432f1 ; else the guns at the target (0x43409)."""
    if F_43e01(m, i):
        return
    o = m.o(0xAE4C, i)
    if o == -1:
        F_43323(m, i)
    elif o == 5:
        F_41f68(m, i)
    elif o == 6:
        F_42a64(m, i)
    elif o == 10:
        F_41ea8(m, i)
    elif o == 7:
        F_42ad1(m, i)
    elif m.o(CLASS, i) in (0xF, 0x10):
        F_43259(m, i)
    elif m.o(CLASS, i) in (0xE, 0x11, 0x12, 0x13, 0x14, 0x15):
        F_432f1(m, i)
    else:
        _big_guns(m, i)


def F_43323(m, i):
    """Big ship without order : ship_class 0x15 only : yaw 4 (it turns on itself) and its guns."""
    if m.o(CLASS, i) == 0x15:
        m.so(0xBD9A, i, 4)
        F_2f0ff(m, i)


def _big_guns(m, i):
    """0x43409 (the other big ships, other orders) : target C284 (CA4A), absent : the closest enemy within 15 000
    (0x45a56 -> CA4A) ; stage 0x10 : maximum speed ; target still absent : a new one (0x43e60), else none :
    stage -1 ; present : the guns (0x2f0ff). Other stage : with CA4A, maximum speed, stage 0x10, CA4A as
    target, the guns ; else cruise speed."""
    m.sw(0xCA4A, _s8(m.b(TARGET + i)))
    if F_451dd(m, m.w(0xCA4A)):
        F_45a56(m, i, 0x3A98)
    if m.o(0xC364, i) == 0x10:
        F_4596c(m, i)
        if F_451dd(m, _s8(m.b(TARGET + i))):
            F_43e60(m, i)
            if F_451dd(m, _s8(m.b(TARGET + i))):
                F_457fa(m, i, -1)
        else:
            F_2f0ff(m, i)
    elif m.w(0xCA4A) != -1:
        F_4596c(m, i)
        m.so(0xC364, i, 0x10)
        m.sb(TARGET + i, m.w(0xCA4A))
        F_2f0ff(m, i)
    else:
        F_4593e(m, i)


def _s8(v):
    v &= 0xFF
    return v - 0x100 if v & 0x80 else v


def F_431cb(m, i):
    """Big ship around the point of the current wave (689B + 0x4D C178, radius 68A7 / 2) : its angles reached and
    beyond radius - 750 : towards the point (beyond the radius) or across it (0x282c9) ; turns bounded to 10."""
    w = 0x4D * m.w(0xC178)
    r = m.w(0x68A7 + w) >> 1
    p = 0x689B + w
    d = F_27de1(m, i, p)
    if F_45440(m, i) and m16(r - 750) < d:
        if d > r:
            F_28177(m, i, p)
        else:
            F_282c9(m, i, p)
    F_4522e(m, i, 10)


def F_281c7(m, i, j):                    # aim away from j (the vector j -> i)
    _aim_vec(m, i, 0, [s32(a - b) for a, b in zip(m.vec(pv(i)), m.vec(pv(j)))])


def F_43259(m, i):
    """Big ship of ship_class 0xF / 0x10 (carriers) : an enemy aiming at it within 3 000 (0x45cb9 -> CA4A) :
    maximum speed, CA4A as target, its shots at it (0x2ea1d) ; its angles reached : one time in five a random turn
    (yaw and roll +-90), else away from it ; no such enemy : cruise speed, the wave's point (0x431cb)."""
    if F_45cb9(m, i, 0xBB8):
        F_4596c(m, i)
        m.sb(TARGET + i, m.w(0xCA4A))
        F_2ea1d(m, i, m.w(0xCA4A))
        if F_45440(m, i):
            if random(m, 4) == 0:
                m.so(AIMED_YAW, i, F_44de3(m, 0x5A))
                m.so(AIMED_ROLL, i, F_44de3(m, 0x5A))
            else:
                F_281c7(m, i, m.w(0xCA4A))
    else:
        F_4593e(m, i)
        F_431cb(m, i)


def F_432f1(m, i):
    """Big ship of ship_class 0xE, 0x11 to 0x15 (cruisers, destroyers) : its guns (0x2f0ff) : something fired at :
    no target, half speed ; else cruise speed ; then the wave's point (0x431cb)."""
    if F_2f0ff(m, i):
        m.sb(TARGET + i, -1)
        F_4590e(m, i)
    else:
        F_4593e(m, i)
    F_431cb(m, i)


# --- guns of the big ships (0x2f0ff) -----------------------------------------------------------------
def F_45dcf(m, i, dmax):
    """Enemies of i (ships of type >= 12, not destroyed, of another team) within dmax : their numbers at AE3C
    (bytes, -1 at the end), their distances at A9A2 (words) -> their count."""
    n = 0
    for s in range(10):
        if m.o(TYPE, s) < 0xC or m.o(STATE, s) == 9 or m.o(TEAM, s) == m.o(TEAM, i):
            continue
        d = F_27e1d(m, i, s)
        if d < dmax:
            m.sb(0xAE3C + n, s)
            m.sw(0xA9A2 + 2 * n, d)
            n += 1
    m.sb(0xAE3C + n, -1)
    return n


def _start_point(m, i, n):              # (0x284c7 into a vector of the stack)
    o = [m.w(0x6302 + 6 * n + 2 * k) for k in range(3)]
    ax = [m.vec(a + 12 * i) for a in (RIGHT, TOP, FRONT)]
    return [s32(c + sum(lmul(o[k], ax[k][x]) for k in range(3))) for x, c in enumerate(m.vec(pv(i)))]


def _unit(m, v):                         # (0x2754f on a copy)
    n = s32(m.t.length(v))
    return [fdiv(c, n) for c in v] if n else v


def F_27455(m, a, b):                    # cos(a, b) x 100 (vectors given by value)
    d = flight.dot(_unit(m, a), _unit(m, b))
    return cdiv(m16(m16(d) * 100), 0x100)


def F_2ee9e(m, pj, pi, t):
    """Angle test of a gun at t of i (centre pi) at j (centre pj) : cos(pi - pj, pi - t) x 100."""
    return F_27455(m, [s32(a - b) for a, b in zip(pi, pj)], [s32(a - b) for a, b in zip(pi, t)])


def F_2ef57(m, v):                       # v or -v at random
    return v if random(m, 1) else m16(-v)


def F_2ef75(m, a, b, c):                 # +- min(c, random(a) + b), x 256
    return s32(F_2ef57(m, mini(c, m16(random(m, a) + b))) << 8)


def F_2e8ec(m, s, p, n):                 # speed of s towards p, of length n
    m.svec(SPEED + 12 * s, [s32(a - b) for a, b in zip(p, m.vec(pv(s)))])
    import asteroids
    asteroids.F_283ee(m, SPEED + 12 * s, n)


def F_2eeee(m, i, s, d, p):
    """Laser bolt s of i (ship_class 0x1B) towards p : its life 5 to 0x1B steps (d / [55A5] - 5 - random(8)),
    speed [55A5]."""
    v = m.w(0x55A5)
    F_2cacc(m, s, 0x1B, i)
    r = random(m, 8)
    m.so(0xBB8E, s, mini(0x1B, maxi(5, m16(cdiv(d, v) - 5 - r))))
    F_2e8ec(m, s, p, v)


def F_2efa6(m, i, d, t):
    """Shot of a gun of i at its target (C284) at distance d, from t : object s (ship_class 0x30) ; the point aimed :
    the target + on each axis +-min(1 500, random(max(400, d / 4)) + |speed| x 16) ; random(100) < 40 with
    the delay BB8E at -1, or < 8 : a laser bolt from t (0x2eeee), the delay 7 + rand() x 10 / 0x8000 ; else a
    flak burst at the point (0x2e67f, power [55A3]) -> s (-1 : no free place)."""
    j = _s8(m.b(TARGET + i))
    s = F_2c918(m, 0x30, i)
    if s == -1:
        return -1
    a = maxi(0x190, m16(d) >> 2)
    b = m16(F_2d1ed(m, j) << 4)
    off = [F_2ef75(m, a, b, 0x5DC) for _ in range(3)]
    p = [s32(x + y) for x, y in zip(m.vec(pv(j)), off)]
    r = random(m, 100)
    if m.o(0xBB8E, i) == -1 and r < 0x28 or r < 8:
        m.svec(pv(s), t)
        F_2eeee(m, i, s, d, p)
        m.so(0xBB8E, i, c_rand(m) * 10 // 0x8000 + 7)
    else:
        m.svec(pv(s), p)
        F_2e67f(m, s, m.w(0x55A3))
    return s


def F_2f0ff(m, i):
    """Guns of a big ship : enemies within 5 000 (0x45dcf) ; none -> 0. Each weapon, one time in three : from
    its starting point t (0x284c7), an enemy drawn among them : not a laser (0x1B) : fired (0x2f228) one time in
    15 if the cos of the angle (t, j) x 100 (0x2ee9e) is above 50 ; laser : the first enemy from it with the cos
    at least 25 (0x2efa6, its distance) ; that enemy as target. -> 1."""
    n = F_45dcf(m, i, 0x1388) - 1
    if n == -1:
        return 0
    k = -1
    while True:                          # (the count read again at each weapon : a missile fired can remove its own)
        k += 1
        if k >= _s8(m.b(_weapon(i, 0))):
            break
        a = _weapon(i, k) + 1
        if random(m, 2):
            continue
        t = _start_point(m, i, m.w(a + 2))
        r = di = random(m, n)
        while True:
            j = _s8(m.b(0xAE3C + di))
            c = F_2ee9e(m, m.vec(pv(j)), m.vec(pv(i)), t)
            if m.w(a) != 0x1B:
                if c > 0x32 and random(m, 0xE) == 0:
                    m.sb(TARGET + i, j)
                    F_2f228(m, i, k)
                break
            if c >= 0x19:
                m.sb(TARGET + i, j)
                F_2efa6(m, i, m.w(0xA9A2 + 2 * di), t)
                break
            di += 1
            if di > n:
                di = 0
            if di == r:
                break
    return 1


# --- order 7 : arrival by a jump (0x42ad1) ----------------------------------------------------------------
def F_30279(m, i):
    """Jump in : the flash (like 0x30325) ; a new object of type 0x39 (shooter i) at the place and speed of i,
    then i : manoeuvre -1, BB8E = 6 ; without a free object : C8AE + i = its ship_class, i becomes the type 0x39."""
    m.display(0x7A5E, 0xA812, m.b(0x2E17) & 0xFF)
    m.sw(0xB4, 1)
    d = F_286b8(m)
    if d != -1:
        F_2cacc(m, d, 0x39, i)
        _copy_vec(m, POS + 0xC * d, POS + 0xC * i)
        _copy_vec(m, SPEED + 0xC * d, SPEED + 0xC * i)
        m.so(MANOEUVRE, i, -1)
        m.so(0xBB8E, i, 6)
    else:
        m.sb(0xC8AE + i, m.o(CLASS, i))
        F_2cacc(m, i, 0x39, i)


def F_301d6(m, i):
    """Arrival of i by a jump : the navigation point of kind 0 of the current wave (0x30190(0, C178)) visited
    (bit 1, unless the point of the list at its index is of kind 1 : 0x227cf), the next objective if it is the chosen
    one (0x22ab4) ; i placed at random 2 000 to 5 000 from the player (0x312a4) ; the jump (0x30279) ; maximum
    speed ; order 10 (team 0) or 0 (0x4573c)."""
    import instruments
    di = F_30190(m, 0, m.w(0xC178))
    if di != -1:
        if m.w(0xD25B + 0x19 * _s8(m.b(0xC462 + di))) != 1:
            instruments.F_227cf(m, di, 1)
        if _s8(m.b(0x660D)) == di:
            instruments.F_22ab4(m)
    F_312a4(m, i, 0x7D0, 0x1388)
    F_30279(m, i)
    m.sl(SETPOINT + 4 * i, s32(m.o(0xAE60, i) << 8))
    F_2d20f(m, i)
    F_4573c(m, i, 10 if m.o(TEAM, i) == 0 else 0)


def F_42afd(m, i, j):
    """Order 1, mode 1 : towards j at the cruise speed (0x4593e), aiming at it once the angles are reached ;
    closer than 1 000 : mode 5, aiming along it."""
    F_4593e(m, i)
    if F_45440(m, i):
        F_281ac(m, i, j)
    if F_27e1d(m, i, j) < 0x3E8:
        F_457a6(m, i, 5)
        F_28318(m, i, j)


def F_42b50(m, i, j):
    """Order 1, mode 5 : at the speed of j (0x4598f), aiming along it once the angles are reached."""
    F_4598f(m, i, j)
    if F_45440(m, i):
        F_28318(m, i, j)


def F_42b7e(m, i):
    """Order 1 (escort of the ship of record D3E6 + 2 i : 0x45353) : without it (0x451dd), order 0 (0x45779) ;
    one step in 4 (C236 + i) an enemy aiming at it (0x45d23) closer than 3 000 : attacked (0x46337, mode 6) ; not
    in mode 1 and 4 steps out of 8 (C236 + i & 7), farther than 5 000 : mode 1 ; then by the mode (CDE2) : -1 :
    5 ; 1 : 0x42afd ; 5 : 0x42b50 ; 6 : a target (0x42069, 0x421ac) ; others : mode -1 (0x41e94)."""
    j = F_45353(m, m.o(0xD3E6, i))
    if F_451dd(m, j):
        F_45779(m, i, 0)
        return
    if _s8(m.b(0xC236 + i)) & 3 == 0 and F_45d23(m, j) and m.w(0xCE96) < 0xBB8:
        F_46337(m, i, m.w(0xCA4A), 6)
    if m.o(0xCDE2, i) != 1 and _s8(m.b(0xC236 + i)) & 7 == 4 and F_27e1d(m, i, j) > 0x1388:
        F_457a6(m, i, 1)
    mode = m.o(0xCDE2, i)
    if mode == -1:
        F_457a6(m, i, 5)
    elif mode == 1:
        F_42afd(m, i, j)
    elif mode == 5:
        F_42b50(m, i, j)
    elif mode == 6:
        F_421ac(m, i, F_42069(m, i))
    else:
        F_457a6(m, i, -1)


def F_42ad1(m, i):                       # order 7 : stage 7, then the jump in (0x301d6)
    if m.o(0xC364, i) == 7:
        F_301d6(m, i)
    else:
        F_457fa(m, i, 7)


# --- order 10 : navigation along the points (0x41ea8) ----------------------------------------------------
def F_30190(m, kind, x):                 # first navigation point of the kind (and of byte D25D x, -1 : any)
    for si in range(_s8(m.b(0xBD18))):
        if m.w(0xD25B + 0x19 * si) == kind and (x == -1 or _s8(m.b(0xD25D + 0x19 * si)) == x):
            return si
    return -1


def F_28318(m, i, j):                    # aim along the front of j
    if j != -1:
        _aim_vec(m, i, 0, m.vec(FRONT + 12 * j))


def F_41d40(m, i):
    """Order 10, stage 0 (0x462c6 ; own orders 5 only) : the leader (662C) beyond 16 000 of the player disappears
    (0x286e6) ; big ship : cruise speed, else afterburner when below the maximum speed (0x2f80d) ; towards its
    point (CA6A + 0xC i) ; the order's point (ADC4) : within 5 000, stage 8, state 5, stopped ; another :
    within 1 500, that navigation point visited (bit 1, unless of kind 1 : 0x227cf), the next point (0x46164)."""
    if F_462c6(m, i, 0):
        return
    if m.b(0xC236 + i) & 7 != 5:
        return
    if i == m.w(0x662C) and F_27e1d(m, i, 0) > 0x3E80:
        F_286e6(m, i)
    if m.o(TYPE, i) == 13:
        F_4593e(m, i)
    elif F_44ee4(m, i):
        F_2f80d(m, i, 10)
    p = 0xCA6A + 0xC * i
    if F_45440(m, i):
        F_28177(m, i, p)
    d = F_27de1(m, i, p)
    if F_26ec9(m, p, 0xADC4 + 0xC * i):
        if d < 0x1388:
            F_457fa(m, i, 8)
            F_4588f(m, i, 5)
            m.svec(SPEED + 12 * i, [0, 0, 0])
    elif d < 0x5DC:
        n = _s8(m.b(0xC462 + _s8(m.b(0xC8AE + i))))
        if m.w(0xD25B + 0x19 * n) != 1:
            import instruments
            instruments.F_227cf(m, n, 1)
        F_46164(m, i, p)


def F_41ea8(m, i):
    """Order 10 (and 5 of team 0 : 0x41f68) by the stage C364 : -1 : stage 0 ; team 0 with order 5 : its point =
    the first navigation point of kind 1 (0x30190) ; else the first of the list (0x4624e) ; 0 : 0x41d40 ; 8 : its
    angles reached, aims along the leader of the wave's ship (955E : 0x45353, 0x28318) ; others : tactical mode -1
    (0x41e94)."""
    st = m.o(0xC364, i)
    if st == -1:
        F_457fa(m, i, 0)
        if m.o(TEAM, i) == 0 and m.o(0xAE4C, i) == 5:
            _copy_vec(m, 0xCA6A + 0xC * i, 0xD263 + 0x19 * F_30190(m, 1, -1))
        else:
            F_4624e(m, i, 0xCA6A + 0xC * i)
    elif st == 0:
        F_41d40(m, i)
    elif st == 8:
        if F_45440(m, i):
            F_28318(m, i, F_45353(m, m.w(0x955E)))
    else:
        F_457a6(m, i, -1)


# --- order 6 : travel along the navigation points, then jump out (transport of Enyo 2) ---------------
def F_26ec9(m, p, q):                    # the two points (3 longs) are equal
    return 1 if all(m.l(p + 4 * k) == m.l(q + 4 * k) for k in range(3)) else 0


def F_46277(m, i, w):
    """Wave w (687C + 0x4D w) has a ship (+0x39 + 2 k : records, -1 none) of another team than i."""
    for k in range(10):
        r = m.w(0x68B5 + 0x4D * w + 2 * k)
        if r != -1 and m.o(TEAM, i) != m.w(0x6E82 + 0x2A * r):
            return 1
    return 0


def F_462c6(m, i, j):
    """A ship without its own orders (C236 & 7 = 0, team other than 1), one time in 8 (0x86b6(8) = 0) : if a
    wave other than the current one (0x6dd3) is waiting near it with an enemy, and it is beyond 10 000 of
    j : it disappears (0x2e7c5(-1, i)) -> 1 ; else 0."""
    if m.b(0xC236 + i) & 7 or m.o(TEAM, i) == 1 or random(m, 8):
        return 0
    w = F_6dd3(m, i)
    if w == m.w(0xC178) or not F_46277(m, i, w):
        return 0
    if F_27e1d(m, i, j) <= 10000:
        return 0
    F_2e7c5(m, -1, i)
    return 1


def _copy_vec(m, dst, src):              # 0:37c7 (12 bytes)
    m.d[dst:dst + 12] = m.d[src:src + 12]


def F_46164(m, i, p):
    """Next point of i -> p : team 1 : the point of its wave (689B + 0x4D [D3E6 + 2 i]) ; else the next
    navigation point of the list (C462 + k, from C8AE + i + 1, 16 at most) : kind 0 (D25B + 0x19 n) its
    position (D263), kind 1 the ship of the wave D25D (0x45353), or the point of that wave ; C8AE + i = k."""
    if m.o(TEAM, i) == 1:
        _copy_vec(m, p, 0x689B + 0x4D * m.o(0xD3E6, i))
        return
    k = m.b(0xC8AE + i)
    while True:
        k += 1
        if k >= 16:
            return
        n = m.b(0xC462 + k)
        kind = m.w(0xD25B + 0x19 * n)
        if kind == 0:
            _copy_vec(m, p, 0xD263 + 0x19 * n)
        elif kind == 1:
            g = m.b(0xD25D + 0x19 * n)
            s = F_45353(m, g)
            _copy_vec(m, p, 0x689B + 0x4D * g if s == -1 else POS + 0xC * s)
        else:
            continue
        m.sb(0xC8AE + i, k)
        return


def F_4624e(m, i, p):
    """Team 0 : the list starts again from the chosen point (C684 - 1) ; next point (0x46164)."""
    if m.o(TEAM, i) == 0:
        m.sb(0xC8AE + i, m.b(0xC684) - 1)
    F_46164(m, i, p)


def F_30325(m, i):
    """Jump out : screen of the view filled with 2E17 (flash), B4 = 1 ; new object (0x286b8) of type 0x39
    (0x2cacc, shooter C30E + i) at the place and speed of i, then i : manoeuvre 1, BB8E = 6 ; without a free
    object, i itself becomes the type 0x39."""
    m.display(0x7A5E, 0xA812, m.b(0x2E17) & 0xFF)
    m.sw(0xB4, 1)
    d = F_286b8(m)
    if d != -1:
        F_2cacc(m, d, 0x39, m.b(0xC30E + i))
        _copy_vec(m, POS + 0xC * d, POS + 0xC * i)
        _copy_vec(m, SPEED + 0xC * d, SPEED + 0xC * i)
        m.so(MANOEUVRE, i, 1)
        m.so(0xBB8E, i, 6)
    else:
        F_2cacc(m, i, 0x39, m.b(0xC30E + i))


def F_4283b(m, i):
    """Order 6, stage 0 : (0x462c6) ; own orders 6 : closest enemy within 15 000 as target ; no target : cruise
    speed, else perception, half speed if it faces it (cos > 65), maximum speed otherwise ; own orders 2 :
    towards its point (CA6A + 0xC i), within 1 500 : team 0 : arrival at the point of the list (0x22bb7) ;
    point = that of the order (ADC4) : stage 1, state 5 ; else the next point (0x46164)."""
    if F_462c6(m, i, 0):
        return
    if m.b(0xC236 + i) & 7 == 6:
        m.sb(TARGET + i, F_45a56(m, i, 0x3A98))
    if m.b(TARGET + i) == -1:
        F_4593e(m, i)
    else:
        F_27ead(m, i, m.b(TARGET + i))
        if m.w(COS_I) > 0x41:
            F_4590e(m, i)
        else:
            F_4596c(m, i)
    if m.b(0xC236 + i) & 7 != 2:
        return
    p = 0xCA6A + 0xC * i
    if F_45440(m, i):
        F_28177(m, i, p)
    if F_27de1(m, i, p) >= 0x5DC:
        return
    if m.o(TEAM, i) == 0:
        import instruments
        instruments.F_22bb7(m, m.b(0xC462 + m.b(0xC8AE + i)), 1)
    if F_26ec9(m, p, 0xADC4 + 0xC * i):
        F_457fa(m, i, 1)
        F_4588f(m, i, 5)
    else:
        F_46164(m, i, p)


def F_4296b(m, i):
    """Order 6, stage 1 (waiting at the point) : setpoint not zero -> state 6 ; counter C34E + 1, up to
    0xFA (team 1) or 0x19 ; then perception of the player : facing him (cos > 90) with its angles reached :
    new yaw 0x44de3(30) ; past 20 more steps, or the player facing it (cos > 80) within 6 000 : stage 6,
    afterburner (0x2f80d(i, 10))."""
    if m.l(SETPOINT + 4 * i):
        F_4588f(m, i, 6)
        return
    m.so(0xC34E, i, m.o(0xC34E, i) + 1)
    lim = 0xFA if m.o(TEAM, i) == 1 else 0x19
    if m.o(0xC34E, i) <= lim:
        return
    F_27ead(m, i, 0)
    if m.w(COS_I) > 0x5A and F_45440(m, i):
        m.so(AIMED_YAW, i, F_44de3(m, 0x1E))
        return
    if m.o(0xC34E, i) > lim + 0x14 or (m.w(COS_J) > 0x50 and m.w(DIST) < 0x1770):
        F_457fa(m, i, 6)
        F_2f80d(m, i, 10)


def F_42a39(m, i):
    """Order 6, stage 6 : maximum speed ; at the 5th step, the jump (0x30325)."""
    F_4596c(m, i)
    c = m.o(0xC34E, i)
    m.so(0xC34E, i, c + 1)
    if c == 4:
        F_30325(m, i)


def F_42a64(m, i):
    """Order 6 according to the stage (C364) : -1 stage 0 and first point (0x4624e) ; 0 (0x4283b) ; 1 (0x4296b) ;
    6 (0x42a39) ; others : tactical mode -1 (0x41e94)."""
    st = m.o(0xC364, i)
    if st == -1:
        F_457fa(m, i, 0)
        F_4624e(m, i, 0xCA6A + 0xC * i)
    elif st == 0:
        F_4283b(m, i)
    elif st == 1:
        F_4296b(m, i)
    elif st == 6:
        F_42a39(m, i)
    else:
        F_457a6(m, i, -1)


def F_2c0d0(m, i):
    """Decision of object i according to its type : 12 fighter (0x4310f), 13 big ship (0x4334e), 1 dormant
    (0x434cf), 10 missile, 11 decoy (every 4 steps)."""
    if m.w(0xAC) == 4:
        return
    if m.w(0xAC) == 2 and m.o(TYPE, i) >= 12:
        F_3e81e(m, i)
        return
    t = m.o(TYPE, i)
    if t == 12:
        F_4310f(m, i)
    elif t == 13:
        F_4334e(m, i)
    elif t == 1:                         # (a dormant ship : 0x2b06b already calls it itself)
        F_434cf(m, i)
    elif t == 10:
        F_43536(m, i)
    elif t == 11:
        r = m.w(0xC0B8) - int(m.w(0xC0B8) / 4) * 4
        if r != 0 and i != m.w(0x6626):
            return
        c = m.b(TARGET + i)
        if c != -1:
            F_27ead(m, i, c)
        cl = m.o(CLASS, i)
        if cl == 0x1C:
            _rush(m, i)
        elif cl == 0x1D:
            F_435b0(m, i)
        elif cl == 0x1E:
            F_436e0(m, i)
        elif cl == 0x1F:
            _aim_and_rush(m, i)


def F_2fd92(m, i):                       # energy (BE3A) going back up towards 100
    if i == 0 and m.b(0xD24D) != 0 and (F_ae23(m, 4, 0) & 0xFFFF) < (m.b(0xD24D) & 0xFFFF):
        return
    if m.o(0xBE3A, i) < 100:
        a = m16(m.w(0xC432 + 4 * i) + m.w(0xC430 + 4 * i))
        b = m16(m.w(0xC98A + 4 * i) + m.w(0xC988 + 4 * i))
        m.so(0xBE3A, i, mini(m.o(0xBE3A, i) + (1 if a < b else 2), 100))


def F_2fcbe(m, i):                       # shields recharging (ship_class +0xA steps)
    if i == 0 and m.b(0xD24D) > 0:
        n = m.b(0xD24D) + 1
        if m.w(0xC0B8) - int(m.w(0xC0B8) / n) * n != 0:
            return
    for c in range(2):
        a, mx = 0xC430 + 4 * i + 2 * c, 0xC988 + 4 * i + 2 * c
        if m.w(a) > m.w(mx):
            m.sw(a, m.w(mx))
        if m.w(a) < m.w(mx):
            p = m.w(_class(m.o(CLASS, i)) + 0xA)
            if m.w(0xC0B8) - int(m.w(0xC0B8) / p) * p == 0:
                m.sw(a, m.w(a) + 1)


def F_2fc93(m, i):                       # energy -5 per step, if the setpoint is positive
    if m.l(SETPOINT + 4 * i) > 0:
        F_26b7d(m, i, 5)


def F_2b06b(m):
    """The objects : first pass (animation, collisions, rotations, decision, actuator,
    energy), second pass (speed and position, shields)."""
    F_450da(m)
    for i in range(61):
        t = m.o(TYPE, i)
        if t == 1:
            F_434cf(m, i)
            continue
        if t <= 3:
            continue
        F_2b67b(m, i)
        if m.o(TYPE, i) == 0 or m.o(TYPE, i) < 8:
            continue
        F_2b89d(m, i)
        _rotations(m, i)
        if i < 10 and m.o(STATE, i) == 9:
            continue
        if i != 0:
            F_2c0d0(m, i)
        if i >= 10 or m.o(TYPE, i) < 11:
            continue
        if i != 0:
            _actuator(m, i)
        if m.o(TYPE, i) == 12:
            F_2fd92(m, i)
    for i in range(61):
        if m.o(TYPE, i) > 3:
            _motion(m, i)
            if m.o(TYPE, i) >= 12:
                F_2fcbe(m, i)
                F_2fc93(m, i)


CAMERA_OBJECT = 0x3D


# --- scripted camera (overlay 0x4a3b0 ; ejection : script DGROUP:2544) --------------------------------
def F_4a6e5(m, script):
    """Start of a camera script (3BCE = 1, 9E9E : words of the script) : camera still, axes of the
    world, first commands ; cut-off distance C42A = 100."""
    m.sw(0x3BCE, 1)
    m.svec(SPEED + 12 * CAMERA_OBJECT, [0, 0, 0])   # (0x26f4a)
    F_27ae2(m, CAMERA_OBJECT)
    m.sw(0x9E9E, script)
    F_4a3b0(m)
    m.sw(0xC42A, 0x64)


def F_4a3b0(m):
    """Commands of the script until a wait : -1 end (3BCC = -1, 3BCE = 0), 0xE n : wait n
    steps (BC08), 3 v : view v on object 3BCC ; 0xD : end of the batch (wait for the rotations)."""
    import mission
    while True:
        p = m.w(0x9E9E) & 0xFFFF
        op = m.w(p)
        if op == -1:
            m.sw(0x3BCC, -1)
            m.sw(0x3BCE, 0)
            return
        if op == 0xE:
            m.sw(0xBC08, m.w(p + 2))
            return
        m.sw(0x9E9E, p + 2)
        k, t = CAMERA_OBJECT, m.w(0x3BCC)

        def arg():
            q = m.w(0x9E9E) & 0xFFFF
            m.sw(0x9E9E, q + 2)
            return m.w(q)

        def rotate(o):                  # yaw, pitch, roll (0x27d50, 0x27d1f, 0x27d81)
            for axis in ("yaw", "pitch", "roll"):
                _rotate_object(m, o, arg(), axis)
        if op == 0:                      # position of the camera (integers)
            m.svec(pv(k), [s32(arg() << 8) for _ in range(3)])
        elif op == 1:
            rotate(k)
        elif op == 2:                    # speed = front x n
            v_times(m, FRONT + 12 * k, s32(arg() << 8), SPEED + 12 * k)
        elif op == 3:
            mission.F_2a1a4(m, arg(), t)
        elif op == 9:                    # object 63 at the axes of the camera, turned ; speed of the
            F_27bc4(m, k, 0x3F)          #  camera + its front x n
            rotate(0x3F)
            n = s32(arg() << 8)
            u = [fmul(c, n) for c in m.vec(FRONT + 12 * 0x3F)]
            m.svec(SPEED + 12 * k, [s32(a + b) for a, b in zip(m.vec(SPEED + 12 * k), u)])
        elif op == 0xA:                  # speed of 3BCC
            m.svec(SPEED + 12 * k, m.vec(SPEED + 12 * t))
        elif op == 0xB:                  # axes of 3BCC
            F_27bc4(m, t, k)
        elif op == 0xC:                  # position of 3BCC
            m.svec(pv(k), m.vec(pv(t)))
        elif 4 <= op <= 8:               # rotation speed of the camera (4, 7 : negated) and its bound
            a, bound = {4: (0xD24A, 0x6601), 5: (0xD24A, 0x6601), 6: (0xCA3A, 0x6603),
                        7: (0xCA3A, 0x6603), 8: (0xCE98, 0x6605)}[op]
            v = arg()
            m.sw(a, m16(-v) if op in (4, 7) else v)
            m.sw(bound, arg())
        elif op == 0xF:                  # the camera's front towards 3BCC (not normalised), axes again
            m.svec(FRONT + 12 * k, [s32(b - a) for a, b in zip(m.vec(pv(k)), m.vec(pv(t)))])
            F_27c33(m, k)
        elif op == 0x10:                 # 3BCC : the ship of the pilot record n (C974)
            n = arg()
            for si in range(10):
                if m.o(0xC974, si) == n:
                    m.sw(0x3BCC, si)
                    break
        # (the other commands : not used by the game's scripts ; nothing)
        if m.w(m.w(0x9E9E) & 0xFFFF) == 0xD:
            return


def F_4a68d(m):                          # at each step (0x2988d, 3BCE = 1) : wait of the script
    p = m.w(0x9E9E) & 0xFFFF
    op = m.w(p)
    if op == 0xD:                        # (rotations of the camera finished)
        done = 1 if (1 if m.w(0xD24A) == m.w(0xCA3A) else 0) == m.w(0xCE98) else 0
        if not done:
            m.sw(0x9E9E, p + 2)
            F_4a3b0(m)
    elif op == 0xE:
        n = m.w(0xBC08)
        m.sw(0xBC08, n - 1)
        if n < 1:
            m.sw(0x9E9E, p + 4)
            F_4a3b0(m)


def F_2988d(m):                          # camera (object 61) according to the view mode (6624)
    if m.w(0x3BCE) == 1:
        F_4a68d(m)
    view = m.w(0x6624)
    if view == 0:                         # cockpit : the camera is the player
        F_27bc4(m, 0, CAMERA_OBJECT)
        m.svec(SPEED + 12 * CAMERA_OBJECT, m.vec(SPEED))
        m.svec(pv(CAMERA_OBJECT), m.vec(pv(0)))
    elif view == 4:
        _view_chase(m)
    elif view in (1, 2):                  # right (1) and left (2) views : the camera's front is the
        k = CAMERA_OBJECT                 #  player's right (1) or its opposite (2), its right the
        m.svec(RIGHT + 12 * k, m.vec(FRONT))   #  player's front (1 : opposite)
        if view == 1:
            v_neg(m, RIGHT + 12 * k)
        m.svec(TOP + 12 * k, m.vec(TOP))
        m.svec(FRONT + 12 * k, m.vec(RIGHT))
        if view == 2:
            v_neg(m, FRONT + 12 * k)
        m.svec(SPEED + 12 * k, m.vec(SPEED))
        m.svec(pv(k), m.vec(POS))
    elif view in (3, 9):                  # rear view (3) ; death of the player (9) : camera at his
        k = CAMERA_OBJECT                 #  place, towards the rear
        F_27bc4(m, 0, k)
        v_neg(m, RIGHT + 12 * k)
        v_neg(m, FRONT + 12 * k)
        m.svec(SPEED + 12 * k, m.vec(SPEED))
        m.svec(pv(k), m.vec(POS))
    elif view == 10:                      # (ejection) inside the pod : camera = object 6600
        t = m.b(0x6600)
        F_27bc4(m, t, CAMERA_OBJECT)
        m.svec(SPEED + 12 * CAMERA_OBJECT, m.vec(SPEED + 12 * t))
        m.svec(pv(CAMERA_OBJECT), m.vec(pv(t)))
    elif view == 11:                      # (ejection) towards object 6600, at 600 at least
        k, t = CAMERA_OBJECT, m.b(0x6600)
        d = [s32(b - a) for a, b in zip(m.vec(pv(k)), m.vec(pv(t)))]
        if s32(m.t.length(d)) < 0x25800:
            n = s32(m.t.length(d))     # (0x2754f : normalised, unless it is zero)
            u = [fdiv(c, n) for c in d] if n else list(d)
            u = [s32(a + fmul(c, -0x25800)) for a, c in zip(d, u)]
            m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), u)])
        m.svec(FRONT + 12 * k, d)
        F_27c33(m, k)
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])
    elif view == 15:                      # (landing) the camera advances by its speed, turns
        k = CAMERA_OBJECT                 #  (rotations, 0x2b155), towards its set points (0x29800)
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])
        _rotations(m, k)
        _actuator_camera(m)
    elif view == 13:                      # (pilot lost) the camera moves back, nose on the player
        k = CAMERA_OBJECT
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])
        _orient(m, k, m.vec(POS))      # (0x26c90(0))
    elif view == 12:                      # autopilot : the camera slides to its left
        k = CAMERA_OBJECT                 #  (10 per step) and follows the player
        t = [fmul(c, -0xA00) for c in m.vec(RIGHT + 12 * k)]
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), t)])
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])
        _orient(m, k, m.vec(POS))      # (0x26c90)
    elif view == 14:                      # tactical (F6)
        F_2c530(m, 0)
    elif view == 6:                       # camera on the decoy (0x29cd5) : towards it ; far (> 250) : it goes
        k, d = CAMERA_OBJECT, m.w(0x6626)  #  there in 9EA0 / 2 steps (9EA0 : 0x20, - 1 per step, 8 at least),
        if d == -1:                       #  near : it stays 250 from it ; the decoy gone : still, the
            m.svec(SPEED + 12 * k, [0, 0, 0])   #  cockpit 20 steps later
            n = m.w(0x9150)
            m.sw(0x9150, n + 1)
            if n > 0x14:
                import mission
                mission.F_2a1bd(m, 0, 0)
        else:
            t = [s32(b - a) for a, b in zip(m.vec(pv(k)), m.vec(pv(d)))]
            if m.o(0xC364, d) != 0:
                if s32(m.t.length(t)) > 0xFA00:
                    s = ((m.w(0x9EA0) & 0xFFFF) >> 1) << 8
                    m.svec(SPEED + 12 * k, [fdiv(c, s) for c in t])
                    m.sw(0x9EA0, maxi(m.w(0x9EA0) - 1, 8))
                else:
                    n = s32(m.t.length(t))   # (0x2754f : normalised, unless it is zero)
                    u = [fdiv(c, n) for c in t] if n else list(t)
                    m.svec(SPEED + 12 * k, [s32(a + fmul(c, -0xFA00)) for a, c in zip(t, u)])
            m.svec(FRONT + 12 * k, t)
            F_27c33(m, k)
        m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])
    elif view == 8:                       # chase view on a capital ship (0x29a1d) : behind object 6600
        k, t = CAMERA_OBJECT, _s8(m.b(0x6600))   #  along the camera's front, at the distance C98 ; plus the
        d = [fmul(c, m.l(0xC98)) for c in m.vec(FRONT + 12 * k)]   #  camera's speed if not zero
        m.svec(pv(k), [s32(a - b) for a, b in zip(m.vec(pv(t)), d)])
        if s32(m.t.length(m.vec(SPEED + 12 * k))):
            v_plus(m, pv(k), SPEED + 12 * k, pv(k))
    elif view == 7:                       # target (F7, 0x29dfb) : camera 300 to the right of the
        t = m.b(0xC284) & 0xFF            #  player, its front towards the target, moved back by 600
        if t == 0xFF:                     #  along it ; no target : back to the cockpit
            import mission
            mission.F_2a1bd(m, 0, 0)
            return
        k = CAMERA_OBJECT
        p = [s32(a + fmul(c, 0x12C00)) for a, c in zip(m.vec(POS), m.vec(RIGHT))]
        d = flight.normalise(m.t, [s32(b - a) for a, b in zip(p, m.vec(pv(t)))])
        m.svec(FRONT + 12 * k, d)
        m.svec(pv(k), [s32(a + fmul(c, -0x25800)) for a, c in zip(p, d)])
        F_27c33(m, k)
    # (view 5, 0x29a7b : only the attract demo's camera script could set it, it does not : nothing)


def F_2c530(m, init):
    """Tactical view (F6, view 14 ; each step from 0x2988d) : object 0x3F at the centre of the ships
    (types >= 12 among 0-9 ; alone : 400 right, up and ahead of the player), axes from CAC, nose on
    the player, then moved by r / 4 to its right, 150 up and r ahead (r = (radius >> 3) x 9 + 0x2BC00 ;
    radius : greatest distance to the centre, or the player's beyond 0x1F4000) ; the camera there, nose
    on the centre (on the player when the ships are farther than 0x271000). init : full screen (6
    with enough free memory, else 4), speed of the camera zero."""
    k = CAMERA_OBJECT
    w = m.vec(0xCAC)
    if init:
        m.display(0x5363)
        mem = m.display_l(0x106BD, 0)
        m.display(0x3EA73, 6 if s32(mem) >= 0x101D0 else 4)
        m.svec(SPEED + 12 * k, [0, 0, 0])
    ships = [s for s in range(10) if m.w(TYPE + 2 * s) >= 0xC]
    n = len(ships)
    if n <= 1:
        mx = d0 = r = 0x4B000
        c = F_26cfa(m, 0, 0x190, 0x190, 0x190)
    else:
        c = [0, 0, 0]
        for s in ships:
            c = [s32(a + ldiv(b, n)) for a, b in zip(c, m.vec(pv(s)))]
        mx, d0 = 0x4B000, None
        for s in reversed(ships):
            ln = s32(m.t.length([s32(b - a) for a, b in zip(c, m.vec(pv(s)))]))
            if ln > mx:
                mx = ln
            if s == 0:
                d0 = ln
        r = d0 if mx > 0x1F4000 else mx
    r = s32(lmul(r >> 3, 9) + 0x2BC00)
    o = 0x3F
    m.svec(pv(o), c)
    m.svec(RIGHT + 12 * o, w)
    m.svec(TOP + 12 * o, w)
    _orient(m, o, m.vec(POS))
    for axis, f in ((RIGHT, r >> 2), (TOP, 0x9600), (FRONT, r)):
        m.svec(pv(o), [s32(a + fmul(b, f)) for a, b in zip(m.vec(pv(o)), m.vec(axis + 12 * o))])
    m.svec(pv(k), m.vec(pv(o)))
    m.svec(RIGHT + 12 * k, w)
    m.svec(TOP + 12 * k, w)
    _orient(m, k, c if mx < 0x271000 else m.vec(POS))


def _actuator_camera(m):               # 0x29800 (flight.servo on the rotations of the camera)
    axes = ((0xBFBC, 0xD24A, 0x6601), (0xBE14, 0xCA3A, 0x6603), (0xD226, 0xCE98, 0x6605))
    effort = 0
    for v, c, _ in axes:
        effort = m16(effort + m16(abs(m16(m.w(v) - m.w(c)))))
    for v, c, mx in axes:
        a, b = flight.servo(m.w(v), m.w(c), effort, m.w(mx))
        m.sw(v, a)
        m.sw(c, b)


def _view_chase(m):
    """View 4 (after the death of the player) : the camera aims at object 6600 and slides towards a point
    behind him (500 or 700 along the front of the player), roll aligned with his."""
    k = CAMERA_OBJECT
    t = m.b(0x6600)
    if m.o(TYPE, t) != 0:
        cam = m.vec(pv(k))
        to = [s32(b - a) for a, b in zip(cam, m.vec(pv(t)))]
        back = -500 if m.w(0xC9D) else -700
        p = [fmul(c, s32(back << 8)) for c in flight.normalise(m.t, m.vec(FRONT))]
        p = [s32(a + b) for a, b in zip(p, m.vec(pv(t)))]
        d = [s32(b - a) for a, b in zip(cam, p)]
        slow = s32((7 if m.w(0xC9D) else 25) << 8)
        m.svec(SPEED + 12 * k, [fdiv(c, slow) for c in d])
        while True:                      # 0x8fd6 : halves until |c| <= 0xF00
            to = [c >> 1 for c in to]
            if all(-0xF00 <= c <= 0xF00 for c in to):
                break
        m.svec(FRONT + 12 * k, to)
        F_27c33(m, k)
        r = F_27f90(m, k, t)
        m.sw(0xCE98, r)
        if r != 0:
            if m16(abs(r)) > 4:
                m.sw(0x6605, 4)
                _actuator_camera(m)
                _rotations(m, k)
            else:
                m.sw(0xCE98, 0)
                m.svec(TOP + 12 * k, m.vec(TOP))
    m.svec(pv(k), [s32(a + b) for a, b in zip(m.vec(pv(k)), m.vec(SPEED + 12 * k))])


def F_5515(m):
    """A flight step : upkeep, lifetime, objects, camera, the sound's director, counter."""
    F_55be(m)
    F_2acf9(m)
    F_2b06b(m)
    F_2988d(m)
    F_8247(m)
    m.sw(0xC0B8, m.w(0xC0B8) + 1)


# --- the sound's director of the flight (0x8247 ; music : 0x814d, 0x80db) ------------------------------
MISSION_MUSIC = {1: 0x12, 2: 0x11, 3: 0x10, 9: 0x10}    # (0x80db : by the mission's kind AE4C ; else 0xF)


def F_463c0(m, k):
    """Objective of navigation point k done ? (by its kind AE4C + 2 k : 0 always ; 1, 3, 4 : its pilot
    record D3E6 + 2 k present ; 2 : missing or destroyed (0x45f74))."""
    import mission
    t = m.w(0xAE4C + 2 * k)
    if t == 0:
        return 1
    if t in (1, 3, 4):
        return 0 if mission.F_45f74(m, m.w(0xD3E6 + 2 * k)) else 1
    if t == 2:
        return mission.F_45f74(m, m.w(0xD3E6 + 2 * k))
    return 0


def F_80db(m):
    """The piece of the flight without enemies : by the mission's kind ; the point reached (D25B + 0x19
    [660D] = 1) : 0xC, or 0xD / 0xE if its objective is done."""
    si = MISSION_MUSIC.get(m.w(0xAE4C), 0xF)
    if m.w(0xD25B + 0x19 * m.b(0x660D)) == 1:
        if F_463c0(m, 0):
            si = 0xE if m.w(0xAE4C) else 0xD
        else:
            si = 0xC
    return si


def F_4555b(m, j):
    """The player's target (C284) behind j, its nose on him ?"""
    si = m.b(0xC284)
    if F_451dd(m, si):
        return 0
    return 1 if F_4546b(m, si, j) else 0


def F_814d(m):
    """The music of the flight (0x7eeb, after the current piece) : TrainSim 0x14 ; in combat (658) every 16
    steps or at the piece's end : 3 aimed at by a big ship, 1 / 2 by the situation (0x4549b, 0x4555b), else by
    the enemies (0x6f38 : 2 or more 4, 1 : 5, 0 : 0) ; the end of the combat (0x45299(1) false : 658 = 0) ;
    without combat : 0x80db, the combat starts (0x45299(2))."""
    import mission
    over = m.music_over()                # (7A01 : read at the entry)
    if m.w(0x65A) == 0:
        return
    if m.w(0x3077):
        m.display(0x7EEB, 0x14, 1, 0)
        return
    si = -1
    if m.w(0x658):
        if not (m.w(0xC0B8) & 0xF and over == 0):
            if m.w(0x656):
                m.sw(0x656, 0)
            if F_45589(m, 0):
                si = 3
            elif F_4549b(m, 0):
                si = 1
            elif F_4555b(m, 0):
                si = 2
            else:
                di = mission.F_6f38(m)
                si = 4 if di >= 2 else 5 if di == 1 else 0
            if not F_45299(m, 1):
                m.sw(0x658, 0)
    elif not (m.w(0xC0B8) & 0xF and over == 0):
        si = F_80db(m)
        if F_45299(m, 2):
            m.sw(0x658, 1)
    m.display(0x7EEB, si, 1, 0)


def F_8247(m):
    """The sound's director of the flight (each step) : the music (0x814d) ; ships of type 9 at rest
    (B862 = 0) and more than 100 away (C8C2) : sound 6 if theirs is over ; one fighter (types 0xC, 0xD) on
    screen, closer than 0x4F6, passing by (its position in 20 ticks against the camera : dot < 0xDD) : the
    sound of the fly-by (2 : record 0x526 changed : note 0, time 1, target 0x7F ; 65E, 660)."""
    if m.w(0x772C) == 0:
        return
    F_814d(m)
    if m.w(0x654) == 0:
        return
    for si in range(0x40):
        if m.w(0x65E) == si:
            m.sw(0x65E, -1)
        t = m.o(TYPE, si)
        if t == 9:
            if m.o(0xB862, si) == 0 and m.o(0xC8C2, si) & 0xFFFF > 0x64:
                h = m.l(0x8A8C + 4 * si)
                if h == 0 or m.d[(h + 1) & 0xFFFF] == 0:
                    F_84b2(m, 6, si, 1)
        elif t in (0xC, 0xD):
            if m.o(SCREEN_X, si) == -0x7FFF or m.o(0xB862, si) & 0xFFFF >= 0x4F6:
                continue
            if m.w(0x65E) == -1:
                ahead = [s32(p + fmul(v, 0x1400)) for p, v in zip(m.vec(pv(si)), m.vec(SPEED + 12 * si))]
                cam = m.vec(0xAC9E)
                e = [s32(a - c) for a, c in zip(ahead, cam)]
                f = [s32(a - c) for a, c in zip(m.vec(pv(si)), cam)]
                if flight.dot(e, f) < 0xDD:
                    m.sw(0x65E, si)
                    m.sw(0x660, 0xA)
                    m.sb(0x528, 0)
                    m.sw(0x52A, 1)
                    m.sb(0x52C, 0x7F)
                    F_84b2(m, 2, si, 8)
            elif m.w(0x65E) == si:
                m.sw(0x660, m.w(0x660) - 1)
                if m.w(0x660) == 0:
                    m.sw(0x65E, -1)


# --- commands of the player (03BE, 1135) --------------------------------------------------------------
# Event of the input module (8 words) : class (2 button, 3 key, 5, 6 joystick, 13 mouse),
# code (button, key ; mouse : x gap), y gap, time (long), buttons, x, y.
CLASS_PLAYER = 0xC242
STICK_T, STICK_L, STICK_R = 0xC3AA, 0xC3AC, 0xC3AE


def F_5725(m):
    """Stick on the keyboard (flight.stick_keyboard) ; keypad 5 : cursor centred again (0xb87:6)."""
    o = {"key": m.b(0x6609), "previous": m.b(0x660A), "shift": m.keyboard[2],
         "stick_pitch": m.w(STICK_T), "stick_yaw": m.w(STICK_L),
         "stick_roll": m.w(STICK_R), "c6": m.w(0xC6)}
    if o["key"] == 0x4C:
        m.read_input("cursor")
    o = flight.stick_keyboard(o)
    m.sw(STICK_T, o["stick_pitch"])
    m.sw(STICK_L, o["stick_yaw"])
    m.sw(STICK_R, o["stick_roll"])
    m.sw(0xC6, o["c6"])
    return o["result"]


def F_5a2e(m):
    """Rotation speeds of the player from the stick (flight.rotations_player)."""
    o = {"ship_class": m.w(CLASS_PLAYER), "stick_pitch": m.w(STICK_T),
         "stick_yaw": m.w(STICK_L), "stick_roll": m.w(STICK_R), "state": m.o(STATE, 0),
         "bb8e": m.o(0xBB8E, 0), "pitch": m.w(0xBF42), "yaw": m.w(0xBD9A),
         "roll": m.w(0xD1AC)}
    o = flight.rotations_player(m.t, o)
    m.so(STATE, 0, o["state"])
    m.sw(0xBF42, o["pitch"])
    m.sw(0xBD9A, o["yaw"])
    m.sw(0xD1AC, o["roll"])


def F_2f726(m, i):
    """Firing of all the ready weapons of category 8 (guns) of i ; -1 if a shot fails."""
    k = 0
    while k < m.b(_weapon(i, 0)):
        if m.w(_class(m.w(_weapon(i, k) + 1)) + 2) == 8 and m.b(_weapon(i, k) + 5) == 0:
            if F_2f228(m, i, k) == -1:
                return -1
        k += 1
    return None


def F_59ea(m):
    """Firing of the player : delay elapsed (BB8E = -1) and energy of the guns ; display of the target."""
    if m.o(0xBB8E, 0) != -1 or m.o(0xBE3A, 0) <= 0:
        return
    F_2f726(m, 0)
    if m.b(TARGET) != -1 and F_22029(m, 1) == 5:
        m.display(0x24C6D, 1, 3)         # (the right screen on the target)


def F_2fe2e(m, d):
    """Set point of the player + d x 256 (command damaged : d - 2, and a sound one step in three)."""
    if F_222c0(m, 0):
        d = m16(d - 2)
        if m.w(0xC0B8) - int(m.w(0xC0B8) / 3) * 3 == 0:
            snd(m, 0x52E, 0, 0x7F, 0x40, 1, 1)
    F_2d09b(m, 0, s32(d << 8))


def F_2fe88(m):
    """Tab : afterburner of the player if there is energy left (extended by 2 if the timer is
    at 2 or less) ; command damaged : a sound ; sound of the afterburner (9152)."""
    if m.l(0xBE6C) <= 0:
        return
    if F_222c0(m, 0):
        snd(m, 0x52E, 0, 0x7F, 0x40, 1, 1)
        return
    if m.o(STATE, 0) != 1:
        n = 8
    elif m.o(TIMER, 0) == 0:
        n = 8
    elif m.o(TIMER, 0) <= 2:
        n = 2
    else:
        return
    F_2f80d(m, 0, n)
    if m.l(0x9152) != 0 and m.w(0xC0B8) != 0:
        return
    m.sl(0x9152, snd(m, 0x576, 0, 0x7F, 0x40, 0, 1))


def _mouse(m, ev, buttons0):            # 0x5aed, class 13 : cursor -> stick
    rl = 1 if buttons0 & 4 else 0
    if rl and m.o(STATE, 0) == 1:
        rl = 0
    if m.w(0xC6) == 0:
        m.read_input("cursor")
        m.sw(0xC6, 1)
        m.sw(0x84FB, 2)
    x, y = ev[6], ev[7]
    rect = [m.w(0xA816 + 2 * k) for k in range(4)]
    m.sw(0x84EE, x)
    m.sw(0x84F0, y)
    sx, sy = flight.stick_mouse(m.t, x, y, rect)
    if rl:
        m.sw(0xCF, 1)
        m.sw(0xEF, sx)
        m.sw(STICK_R, sx)
        m.sw(0xF1, -sy)
        F_2fe2e(m, div16(m16(-sy), 2))
    elif m.w(0xCF) == 1:
        m.sw(0xCF, 0)
        m.sw(STICK_R, 0)
        m.sw(0xEF, 0)
        m.sw(STICK_L, 0)
        m.sw(0xF1, 0)
        m.sw(STICK_T, 0)
        m.read_input("cursor")
    else:
        m.sw(STICK_R, 0)
        m.sw(0xEF, sx)
        m.sw(STICK_L, sx)
        m.sw(0xF1, sy)
        m.sw(STICK_T, sy)


def _joystick(m):                         # 0x5aed, class 6 : joystick (C9, CB axes ; CD buttons)
    m.sw(0xCF, 0)
    m.sw(0xC6, 0)
    cd = m.w(0xCD)
    if cd & 3 == 3:
        if m.o(STATE, 0) == 1:
            F_59ea(m)
        else:
            m.sb(0x6609, 0x1C)
    elif cd & 1:
        F_59ea(m)
    rl = 1 if m.w(0xCD) & 2 else 0
    if rl and m.o(STATE, 0) == 1:
        rl = 0
    if rl:
        m.sw(STICK_R, m.w(0xC9))
        F_2fe2e(m, div16(m16(-m.w(0xCB)), 2))
    else:
        if m.w(STICK_R) != 0 and m.b(0xED) == 0:
            m.sw(STICK_R, 0)
            m.sw(0x89B6, -1)
        if m.w(0xC9) != m.w(0x89B6) or m.w(0xCB) != m.w(0x89B8):
            m.sw(STICK_L, m.w(0xC9))
            m.sw(STICK_T, m16(-m.w(0xCB)))
    if m.w(0x80BC + 2 * m.w(0x76D6)) != 0:
        m.sb(0x6609, 0xF)
    if m.b(0x660A) == 0xF and m.w(0xCD) & 2:
        m.sb(0x6609, 0xF)


def _buttons(m, ev):                     # 0x5aed, class 2 : buttons (1 shot, 3 Return, 2 Tab on
    code = ev[1]                         #  double click)
    time = s32((ev[3] & 0xFFFF) | (ev[4] << 16))
    if code == 1:
        m.sb(0x6609, 0x39)
        if ev[5] & 4:
            if m.o(STATE, 0) == 1:
                F_59ea(m)
            else:
                m.sb(0x6609, 0x1C)
    if code == 3:
        m.sb(0x6609, 0x1C)
    if code == 2 and m.b(0xEE) == 0:
        if (s32(time - m.l(0xE9)) & 0xFFFFFFFF) <= (m.l(0x84C0) & 0xFFFFFFFF):
            m.sb(0x6609, 0xF)
        m.sb(0xEE, 1)
    if m.b(0x660A) == 0xF and code == 2:
        m.sb(0x6609, 0xF)
    m.sl(0xE9, time)


def F_5aed(m):
    """Event queue -> stick (C3AA pitch, C3AC yaw, C3AE roll), key of the step (6609 ;
    660A : that of the previous step) : mouse (cursor relative to the centre of the view ; right button
    at the start of the step : roll and setpoint), buttons, keys (0x5725), joystick."""
    m.sb(0x660A, m.b(0x6609))
    m.sw(0xD19C, m.w(STICK_L))
    m.sw(0xD19A, m.w(STICK_T))
    m.sw(0xD19E, m.w(STICK_R))
    _, ev = m.read_input("peek")
    m.sw(0x84DA, ev[5])
    buttons0 = ev[5]
    m.read_input("d8d")
    e6 = m.read_input("state")[0]
    ed = m.read_input("state")[0]
    e35 = m16(m.read_input("state")[0] | m.read_input("state")[0])
    e2 = m.read_input("state")[0]
    m.sw(0x89C4, e6)
    m.sw(0x89BC, ed)
    m.sw(0x89BE, e35)
    m.sw(0x89C0, e2)
    if ed == 0:
        m.sb(0x6609, m.b(0x6609) | 0x80)
    if e35 == 0:
        m.sb(0x6609, m.b(0x6609) | 0x80)
        if e6 == 0 and m.w(0xC6) == 0:
            m.sb(0xED, 0)
            for a in (STICK_R, STICK_T, STICK_L):
                m.sw(a, 0)
    if e2 == 0:
        m.sb(0xEE, 0)
    while True:
        ship_class, ev = m.read_input("poll")
        if ship_class == 0:
            break
        if ship_class == 13:
            _mouse(m, ev, buttons0)
        elif ship_class == 6:
            _joystick(m)
        elif ship_class == 2:
            _buttons(m, ev)
        elif ship_class in (3, 5):
            m.sw(0xCF, 0)
            m.sb(0x6609, ev[1])
            F_5725(m)
    m.d[0x89B6:0x89BC] = m.d[0xC9:0xCF]


# keys specific to the campaign (0x6392, 3077 = 0 ; jump table cs 0x3be) : 1-9 (0x6607 : answers
# of the radio), E (ejection), A (autopilot), S, H, C (radio), V, B, N (map), M, F1-F9
# (views 0x112a:0x61), F12 ; all then join the common part (0x67a6)
KEYS_CAMPAIGN = set(range(2, 0xB)) | {0x12, 0x1E, 0x1F, 0x23, 0x2E, 0x2F, 0x30, 0x31, 0x32,
                                         0x58} | set(range(0x3B, 0x44))


def F_5f6c(m):
    """6600 = the next ship (type >= 12) among the objects 0-9 after it (circular)."""
    dx = m.b(0x6600)
    while True:
        dx += 1
        if dx > 9:
            dx = 0
        if m.w(TYPE + 2 * dx) >= 0xC:
            m.sb(0x6600, dx)
            return


CAM_RIGHT, CAM_TOP, CAM_FRONT = (a + 12 * 0x3D for a in (RIGHT, TOP, FRONT))   # (B192, B492, B792)


def F_5fce(m):
    """View 8 (the chase view on a capital ship, F9) : its keys (the key of the step taken, 6609 = 0) :
    Return : 6609 = 0x29, 6600 - 1 ; Insert : the camera's axes reset (right x, front y, top -z) ; Home /
    End : the distance C98 -/+ 0x3200 ; up / down : pitch -7 / 7 (0x27641, top and front), left / right :
    yaw 7 / -7 (0x277cc, right and front) ; another key : left."""
    k = m.b(0x6609)
    if m.w(0x6624) != 8:
        return
    m.sb(0x6609, 0)
    if k == 0x1C:
        m.sb(0x6609, 0x29)
        m.sb(0x6600, m.b(0x6600) - 1)
    elif k == 0x52:
        m.svec(CAM_RIGHT, [0x100, 0, 0])
        m.svec(CAM_TOP, [0, 0, -0x100])
        m.svec(CAM_FRONT, [0, 0x100, 0])
    elif k in (0x47, 0x4F):
        m.sl(0xC98, s32(m.l(0xC98) + (-0x3200 if k == 0x47 else 0x3200)))
    elif k in (0x48, 0x50):
        a, b = flight.rotate(m.t, -7 if k == 0x48 else 7, m.vec(CAM_TOP), m.vec(CAM_FRONT))
        m.svec(CAM_TOP, a)
        m.svec(CAM_FRONT, b)
    elif k in (0x4B, 0x4D):
        a, b = flight.rotate(m.t, 7 if k == 0x4B else -7, m.vec(CAM_RIGHT), m.vec(CAM_FRONT), yaw=True)
        m.svec(CAM_RIGHT, a)
        m.svec(CAM_FRONT, b)
    else:
        m.sb(0x6609, k)


def F_6347(m):
    """Commands of the step (TrainSim) : event queue, stick, rotation speeds, then the key
    of the step : Space shot, Tab / keypad * afterburner, + / - setpoint, Backspace setpoint 0,
    Return missile or decoy, Esc end of the TrainSim (-1) ; W, G, T, D : displays of the cockpit."""
    m.keyboard = m.read_input("keyboard")[0]
    F_5aed(m)
    F_5a2e(m)
    si = 1 if m.b(0x660A) != m.b(0x6609) else 0
    ctrl = m.keyboard[0]
    F_5fce(m)
    if m.w(0x3077) == 0 and m.b(0x6609) in KEYS_CAMPAIGN:
        k = m.b(0x6609)                      # (without a new press : nothing, like the original)
        if k == 0x12:                        # Ctrl E : ejection (0x64c0), if the seat (system 7,
            if si and ctrl and m.b(0xD253) != 4:   #  D253) is not destroyed : draw, 0 -> AE = 2
                if F_ae23(m, m.b(0xD253), 0) == 0:
                    m.sw(0xAE, 2)
                else:
                    import instruments
                    instruments.F_2229e(m)   # (sound of the failure)
        elif 2 <= k <= 0xA:                  # 1-9 : the radio's option (0x6607)
            import radio
            if si and F_22029(m, 1) == 4 and m.w(0x6624) == 0 and k <= m.w(0xAD8) + 2:
                radio.F_25ed8(m, k - 2)
        elif k == 0x2E:                      # C : the radio (0x647d)
            import cockpit
            import radio
            if si:
                if F_221c4(m):
                    cockpit.F_26004(m)
                elif F_22029(m, 1) != 4:
                    m.display(0x24C6D, 1, 4)
                else:
                    radio.close(m)
        elif k in (0x23, 0x30):              # H : "Form on my wing." (wingman not in formation, 0x65c8) ;
            import radio                     #  B : "Break and attack." (in formation, an enemy
            a = m.w(0x662C)                  #  closer than 14 000, 0x657b)
            if si and a != -1:
                if k == 0x23 and m.w(0xCDE2 + 2 * a) != 8:
                    radio.F_267f7(m, 0, a, 9)
                elif k == 0x30 and m.w(0xCDE2 + 2 * a) == 8 and F_45afa(m, 0, 0x36B0):
                    radio.F_267f7(m, 0, a, 7)
        elif k in (0x2F, 0x32, 0x42):        # V (without Ctrl) : video images (faces) ADF (0x6529) ;
            if si and (k == 0x42 or not ctrl):    #  M (without Ctrl) : speed of the messages ADC
                if k == 0x32:                     #  (0x62e7) ; F8 : camera on the missiles 6643 (0x673e)
                    m.sb(0xADC, (m.b(0xADC) + 1) % 5)
                    m.display(0x61DB, 0, 0x244, m.b(0xADC) + 1)    # ("MESSAGES SPEED IS NOW %d.")
                else:
                    if k == 0x2F:
                        a, on, off = 0xADF, 0x271, 0x288
                        m.sb(a, 0 if m.b(a) else 1)
                        v = m.b(a)
                    else:
                        m.sw(0xC6, 0)
                        a, on, off = 0x6643, 0x29D, 0x2AF
                        m.sw(a, m.w(a) ^ 1)
                        v = m.w(a)
                    m.display(0x23EE1, on if v else off, 0, m.b(0x2E1A if v else 0x2E1C) & 0xFF, 0x14)
        elif 0x3B <= k <= 0x41:              # F1-F7 : front, left, right, rear views, chase (again :
            import mission                   #  C9D toggled), tactical, target (if any) ; no new press
            if k != 0x41 or m.b(0xC284) != -1:    #  needed (0x6690...)
                m.sw(0xC6, 0)
                mission.F_2a1bd(m, (0, 2, 1, 3, 4, 0xE, 7)[k - 0x3B], 0)
        elif k == 0x31:                      # N : right screen in navigation ; already : the map
            if si:                           #  (0x64fa : 0x24c6d(1, 5) -> 0x32e7f)
                m.display(0x24C6D, 1, 5)
        elif k == 0x1F:                      # Ctrl S : the sound effects off / on (0x8418 / 0x8427 :
            if si and ctrl:                  #  those playing stopped, 0x83f6 ; 654)
                m.display(0x83F6)
                m.sw(0x654, 0 if m.w(0x654) == 1 else 1)
        elif k == 0x43:                      # F9 : chase view on the next ship (0x6787)
            if si:
                import mission
                m.sw(0xC6, 0)
                F_5f6c(m)
                mission.F_2a1a4(m, 4, m.b(0x6600))
        elif k == 0x58:                      # F12 (no new press needed) : the game frozen until F9 (0x4843d :
            m.display(0x4843D)               #  the keyboard's driver ; nothing in the DGROUP)

    k = m.b(0x6609)
    if k in (0x11, 0x14, 0x20, 0x22):        # cockpit (0x24c6d(i, mode) : W 0 1, T 1 3, D 0 2, G 0 1)
        if si:
            m.display(0x24C6D, *{0x11: (0, 1), 0x14: (1, 3), 0x20: (0, 2), 0x22: (0, 1)}[k])
    elif k == 1:                             # Esc (0x68d1) : end of the TrainSim ; the campaign : the radio's menu closed
        if m.w(0x3077):
            return -1
        if F_22029(m, 1) == 4:
            import radio
            radio.close(m)
    elif k in (0x0C, 0x4A, 0x0D, 0x4E):
        if ctrl:                             # Ctrl + / - (0x630f) : one frame in B2 (1 to 5), "%d FRAMES
            b2 = min(max(m.w(0xB2) + (-1 if k in (0x0C, 0x4A) else 1), 1), 5)    #  SKIPPED." (B2 - 1)
            m.sw(0xB2, b2)
            m.display(0x61DB, 0, 0x25E, b2 - 1)
        else:
            F_2fe2e(m, -1 if k in (0x0C, 0x4A) else 1)
    elif k == 0x0E:
        m.sl(SETPOINT, 0)
    elif k in (0x0F, 0x37):
        F_2fe88(m)
    elif k == 0x19:                          # P : pause (0x62af ; Ctrl P : without the box), then 0xee5e(1)
        m.display(0x62AF, 0 if ctrl else 1)
        m.sw(0x84C4, 1)
        m.sl(0x84B8, 0)
    elif k == 0x1C:
        if si and m.w(0x6632) != -1:
            if m.w(_weapon(0, m.w(0x6632)) + 1) == 0x21:
                F_303cf(m, 0)                # missile of the player
            elif m.w(0x6626) == -1:
                s = F_2f67e(m, 0)            # decoy of the player
                m.sw(0x6626, s)
                if m.w(0x6643) == 1 and s != -1:
                    import mission
                    mission.F_2a1bd(m, 6, s)  # camera on the decoy
    elif k == 0x26:                          # L : the manual locking 6641 toggled, sound 0x5de ; the right
        if si:                               #  screen in targetting (3) : 0x221a9(1)
            import cockpit
            m.sw(0x6641, 0 if m.w(0x6641) else 1)
            cockpit.sound(m, 0x5DE, 0, 0, 0x7F, 0x40, 1, 1)
            if F_22029(m, 1) == 3:
                m.display(0x221A9, 1)
    elif k == 0x32:
        if si and ctrl:                      # Ctrl M : the music off (0x8436 : stopped, 652 = 0, 0xc9cf(0))
            if m.w(0x652) == 1:              #  / on (0x844f : 652 = 1, 0xc9cf(1))
                m.display(0x7F11)
                m.sw(0x652, 0)
                m.display(0xC9CF, 0)
            else:
                m.sw(0x652, 1)
                m.display(0xC9CF, 1)
    elif k == 0x2F:
        if si and ctrl:                      # Ctrl V (0x62cf) : 0x61db(9999, "WING COMMANDER VER. %s", [A8]) :
            m.display(0x62CF)                #  the box of the pause with the version, a key
    elif k == 0x39:
        F_59ea(m)
    elif k == 0x1E and m.w(0x3077) == 0:     # A : autopilot (right screen : navigation)
        if si:
            m.sw(0xC6, 0)
            if F_22029(m, 1) != 5:
                m.display(0x24C6D, 1, 5)
            F_210be(m)
    return 0                              # (B6 : the original's debugging keys, with its command line's
                                          #  option : never on the Falcon)


# --- autopilot (key A ; overlay 10C4 : 0x210be) -------------------------------------------------------
def F_2d20f(m, s):                       # speed = front x setpoint
    m.svec(SPEED + 12 * s, [fmul(c, m.l(SETPOINT + 4 * s)) for c in m.vec(FRONT + 12 * s)])


def _players_wingman(m, s):             # 0x20f99
    return 1 if s != -1 and m.o(0xC960, s) == 0 else 0


def F_20fb7(m, s, v):                    # setpoint v (integer) and speed accordingly
    m.sl(SETPOINT + 4 * s, s32(v << 8))
    F_2d20f(m, s)


def F_26cfa(m, s_ref, x, y, z):
    """Point : position of s_ref + x right + y up + z front (0x26cb5 : normalised axes)."""
    p = m.vec(pv(s_ref))
    for axis, k in ((RIGHT, x), (TOP, y), (FRONT, z)):
        p = _shift(m, p, m.vec(axis + 12 * s_ref), k)
    return p


def F_20fe0(m, s, rank):
    """Place of s around the player during the jump : a wingman of the player at his place in the
    formation (C1FA + 6 s) ; the others in a line behind, alternated at +-650, shifted upwards
    if they are in the way of the wingman (662C) -> row (counter of the places)."""
    if _players_wingman(m, s):
        x, y, z = m.w(0xC1FA + 6 * s), m.w(0xC1FC + 6 * s), m.w(0xC1FE + 6 * s)
    else:
        rank += 1
        x = 0x28A if rank & 1 else -0x28A
        if rank == m.w(0x704):
            x = 0
        y = 0
        z = m16(maxi(1, rank >> 1) * -0x708)
        a = m.w(0x662C)
        if a != -1 and abs(m16(m.w(0xC1FE + 6 * a) - z)) < m16(m.o(RADIUS, s) + m.o(RADIUS, a)):
            y = 0x1F4
    m.svec(pv(s), F_26cfa(m, 0, x, y, z))
    return rank


def F_20f70(m, view, obj, n):             # view imposed, then n steps shown (0x5515, 0x6ca0)
    import mission
    if hasattr(m, "skip"):             # (images of the cinematic all drawn)
        m.skip = False
    mission.F_2a1a4(m, view, obj)
    for _ in range(n):
        F_5515(m)
        F_6ca0(m)
        m.image()


def F_210be(m):
    """Autopilot : refused (message) near the navigation point, an enemy or in an
    asteroid field ; else the ships of team 0 follow the player (those near
    him, placed in formation or in a line), the others wait ; outside view 0xC (120 steps),
    then jump by leaps of 400 towards the chosen point (D263 + 0x19 C462[C684]) until 1 000 from the
    point, a field, an enemy within 4 000 or a new wave (0x45299) ; common cruise
    speed, cockpit view."""
    import instruments
    import mission
    ac = m.w(0xAC)
    target = m.vec(0xD263 + 0x19 * m.b(0xC462 + m.b(0xC684)))
    if not instruments.F_21c4e(m, 1):
        return
    restore = 1
    d = en_word(m.t.length([s32(b - a) for a, b in zip(m.vec(0xD263 + 0x19 * m.b(0x660D)),
                                                         m.vec(0x689B + 0x4D * m.w(0xC178)))]))
    if d < m16(m.w(0x68A7 + 0x4D * m.w(0xC178)) + 0x19):
        restore = 0
    mission.F_304a9(m)
    m.display(0x83F6)
    m.sw(0x704, 0)
    follow = [0] * 10
    for si in range(10):
        m.sl(SETPOINT + 4 * si, 0)
        m.svec(SPEED + 12 * si, [0, 0, 0])
        if m.o(TYPE, si) < 12 or m.o(STATE, si) == 9 or m.o(TEAM, si) != 0:
            continue
        if F_315db(m, m.o(0xC974, si)):
            if instruments.F_21bfa(m, si, 0x2710):
                continue
            follow[si] = -1
            for a in (AIMED_ROLL, 0xD1AC, AIMED_PITCH, 0xBF42, AIMED_YAW, 0xBD9A):
                m.so(a, si, 0)
            m.so(STATE, si, -1)
            if si != 0 and si != m.w(0x662C):
                m.sw(0x704, m.w(0x704) + 1)
        elif restore:
            F_286e6(m, si)
    d0 = F_27de1(m, 0, target)
    _orient(m, 0, target)
    F_20fb7(m, 0, 0x3C)
    follow[0] = 1
    rank = 0
    for si in range(1, 10):
        if follow[si] != -1:
            continue
        if F_27e1d(m, si, 0) > 0x4E20:
            if _players_wingman(m, si):
                follow[si] = 1
            else:
                follow[si] = 2 if m.vec(0xCA6A + 12 * si) == target else 3
        else:
            if _players_wingman(m, si) or m.vec(0xCA6A + 12 * si) == target:
                follow[si] = 1
            else:
                follow[si] = 3
        if follow[si] == 1:
            rank = F_20fe0(m, si, rank)
            m.svec(SPEED + 12 * si, [fmul(c, 0x3C00) for c in m.vec(FRONT)])
            F_27bc4(m, 0, si)
            m.sl(SETPOINT + 4 * si, m.l(SETPOINT))
            m.svec(SPEED + 12 * si, m.vec(SPEED))
    m.sw(0xAC, 4)
    F_20f70(m, 0xC, 0, 0x78)
    step = [0, 0, 0]
    while m.w(0xAC) == 4:
        step = flight.normalise(m.t, [s32(b - a) for a, b in zip(m.vec(POS), target)])
        step = [fmul(c, 0x19000) for c in step]
        m.svec(POS, [s32(a + b) for a, b in zip(m.vec(POS), step)])
        F_6e09(m)
        import asteroids
        asteroids.F_49196(m)
        dj = F_27de1(m, 0, target)
        di = 0x7FFF
        for si in range(10):
            if m.o(TYPE, si) >= 12 and follow[si] == 0:
                di = mini(di, F_27e1d(m, si, 0))
        if (dj & 0xFFFF) < 0x3E8 or m.w(0xC362) or di < 0xFA0 or F_45299(m, 1):
            m.sw(0xAC, ac)
    m.svec(POS, [s32(a - b) for a, b in zip(m.vec(POS), step)])
    v = m.o(0xAE60, 0)
    for si in range(10):
        if follow[si]:
            v = mini(v, m.w(0x49DC + 0x6F * m.o(CLASS, si) + 0x16))
    rank = 0
    for si in range(10):
        if not follow[si]:
            continue
        F_20fb7(m, si, v)
        if si == 0:
            continue
        if follow[si] in (1, 2):
            rank = F_20fe0(m, si, rank)
        elif follow[si] == 3 and F_27de1(m, si, 0xCA6A + 12 * si) < d0:
            m.svec(pv(si), m.vec(0xCA6A + 12 * si))
    F_5515(m)
    mission.F_2a1a4(m, 0, 0)


# --- minimal rendering : projection (110B), time of the TrainSim (03BE) -------------------------------
CAMERA_TOP = TOP + 12 * CAMERA_OBJECT    # B492
OBJ63 = 0x3F                               # (work object of the views)


def _view_object(m, i, v):                 # 0x29178 (type 3) : angle of the object seen from the camera
    v = [s32(-c) for c in v]
    L, az, el = _spherical(m, v)
    if L == 0:                           # (zero vector : the original's angles uninitialised ; here 0)
        az = el = 0
    F_27ae2(m, OBJ63)
    _rotate_object(m, OBJ63, m16(-az), "yaw")
    _rotate_object(m, OBJ63, m16(-el), "pitch")
    x = flight.normalise(m.t, [flight.dot(m.vec(CAMERA_TOP), m.vec(RIGHT + 12 * OBJ63)),
                             flight.dot(m.vec(CAMERA_TOP), m.vec(TOP + 12 * OBJ63)), 0])
    a = F_8bcb(m, x[1])
    r = a - int(a / 360) * 360
    if x[0] >= 0:
        r = m16(360 - r)
    m.so(0xBEB2, i, r)
    m.so(0xB8F6, i, 0xFF)


def _images_type13(m, i, img):
    """Big ship (0x294c0) : when its image changes (BFE0), pointer of the new one (C754 +
    4 i) taken from the cache of its ship_class (D94 + 0x94 k, k : slot C13A + 0xD k of the ship_class,
    1 or 2) or read from the file (0x72db, file 0x16 + ship_class) ; memory, screen : outside the model."""
    cl = m.o(CLASS, i)
    if m.o(0xBFE0, i) == img:
        return
    k = 1
    while k < 3 and m.b(0xC13A + 0xD * k) != cl:
        k += 1
    m.so(0xBB02, i, 0)
    m.so(0xBFE0, i, img)
    p = 0xC754 + 4 * i
    if m.w(0xA812) and (m.w(p + 2) >> 8) & 0xC0 != 0xC0:      # (0x9a66)
        m.display(0x5363)
    m.display(0x70C4, p)
    e = (0xD94 + m16(k * 0x94) + 4 * img) & 0xFFFF
    if m.l(e) != 0:
        m.sl(p, m.l(e))
    else:
        if m.w(0xA812):
            m.display(0x5363)
        m.sb(0x914A, cl + 0x16)
        m.sl(p, m.display_l(0x72DB, cl + 0x16, img, 0))
    m.display(0x5386)


def F_29246(m, i, v):
    """View of a ship (types 11 to 13) : elevation band (30 degrees) and direction (12) views
    of the camera -> logical view (62) ; image BB02 = byte 4174 + view, flags B7CA = byte 422E +
    view << 4 (sets +0x3E : type 11 or ship_class 0x1B ; +0x7C : ship_class 0x15), angle BEB2 (roll seen
    from the camera, tables of the views 9F5A / A242). Type 13 (images loaded) : not modelled."""
    A, B, C = m.vec(0xC74), m.vec(0xC80), m.vec(0xC8C)
    v = [s32(-c) for c in v]
    L, az, el = _spherical(m, v)
    if L == 0:                           # (zero vector : the original's angles uninitialised ; here 0)
        az = el = 0
    A, C = flight.rotate(m.t, m16(-az), A, C, yaw=True)
    B, C = flight.rotate(m.t, m16(-el), B, C)
    B = flight.normalise(m.t, B)
    C = flight.normalise(m.t, C)
    w1 = _in_frame(m, C, i)
    w2 = _in_frame(m, m.vec(CAMERA_TOP), i)
    L, a2, e2 = _spherical(m, w1)
    if L == 0:                           # (zero vector : the original's angles uninitialised ; here 0)
        a2 = e2 = 0
    az, el = a2, e2
    strip = int(el / 30) + 3
    r = el - int(el / 30) * 30
    if r > 15:
        strip = mini(strip + 1, 6)
    elif r < -15:
        strip = maxi(strip - 1, 0)
    q = 12 - int(az / 30)
    direction = q - int(q / 12) * 12
    r = az - int(az / 30) * 30
    if r > 15:
        q = direction + 11
        direction = q - int(q / 12) * 12
    elif r < -15:
        q = direction + 1
        direction = q - int(q / 12) * 12
    if strip == 0:
        view = 0
    elif strip == 6:
        view = 0x3D
    else:
        view = m16((strip - 1) * 12 + direction + 1)
    x = flight.normalise(m.t, [flight.dot(w2, m.vec(0x9F5A + 12 * view)),
                             flight.dot(w2, m.vec(0xA242 + 12 * view)), 0])
    ang = F_8bcb(m, x[1])
    if x[0] >= 0:
        ang = m16(360 - ang)
    t = m.o(TYPE, i)
    if t == 11 or m.o(CLASS, i) == 0x1B:
        view += 0x3E
    elif m.o(CLASS, i) == 0x15:
        view += 0x7C
    img = m.b(0x4174 + view)
    if img == 0:
        ang = m16(ang + 0x5A)
    if img == 0x24 and t != 11:
        ang = m16(ang - 0x5A)
    m.so(0xB7CA, i, m16(m.b(0x422E + view) << 4))
    ang = ang - int(ang / 360) * 360
    if ang < 0:
        ang += 360
    m.so(0xBEB2, i, ang)
    if t == 13:
        _images_type13(m, i, img)
        return
    m.so(0xBB02, i, img)


def F_28d7b(m):
    """Projection of the objects 0-60 (rendering) : vector in the frame of the camera (CE9A + 12 i),
    position on the screen (ACC4 x, AD44 y ; 0x8001 : not drawn), depth (B862 ; previous
    C8C2), scale (B8F6) ; types 3, 4, 11-13 : angle, image, flags. Start : locking of
    the target of the cockpit (0x23aa2, outside the model)."""
    m.sw(0x662A, -1)
    m.display(0x23AA2)
    l2 = m.w(0x3BE0) >> 1
    for i in range(0x3D):
        t = m.o(TYPE, i)
        if t == 0 or t == 7 or i == m.w(0x7A6):
            continue
        m.so(0xC8C2, i, m.o(0xB862, i))
        m.so(0xB862, i, 0)
        if t == 1:
            m.so(SCREEN_X, i, -0x7FFF)
            continue
        p = m.vec(pv(i))
        v = p if t in (2, 3) else [s32(a - b) for a, b in zip(p, m.vec(0xAC9E))]
        d = s32(m.t.length(v))
        lim = s32(m.w(0xC42A) << 8)
        cache = lim > d or (t == 4 and d > 0x57800)
        if not cache:
            c = _in_frame(m, v, CAMERA_OBJECT)
            m.svec(CAMERA + 12 * i, c)
            cache = lim > c[2] or fdiv(c[2], d) < 0x94
        if not cache:
            r = s32(m.o(RADIUS, i) << 8)
            if r >= d:
                d = s32(r + 1)
            if t >= 5:
                e = m16(fmul(fdiv(s32(l2 << 16), s32(d - r)), m.o(0xC6D2, i) & 0xFFFF) >> 8)
                e = maxi(mini(e, 0x2000), 0)
                m.so(0xB8F6, i, e)
                cache = e <= 4
        if cache:
            m.so(SCREEN_X, i, -0x7FFF)
            continue
        m.so(0xB862, i, m16(d >> 8))
        m.so(SCREEN_X, i, m16(fdiv(fmul(s32(l2 << 8), c[0]), c[2]) >> 8))
        m.so(0xAD44, i, m16(fdiv(fmul(s32(l2 << 8), c[1]), c[2]) >> 8))
        if t == 3:
            if m.o(0xB8F6, i) == 0xFF:
                _view_object(m, i, v)
        elif t == 4:
            e = m16(fmul(fdiv(s32(m.w(0xC42A) << 8), d), 0x900) >> 8)
            if e > 3:
                e = 3
            e = m16((m.o(0xBEB2, i) & 0x10) + (3 - e) * 4)
            m.so(0xBB02, i, m16(e + ((m.o(0xBB8E, i) + m.w(0xC0B8)) & 3)))
        elif 11 <= t <= 13:
            F_29246(m, i, v)


def F_556c(m):                           # shaking of the screen (cockpit view)
    if m.w(0x9EFC) == 0:
        return
    a = m.w(0x80F8)
    if a in (9, 0xD):
        m.display(0x7A5E)
        m.sw(0xB4, 1)
        m.sw(0x9EFC, 0)
    elif a == 0x13:
        m.sw(0x9EFC, m.w(0x9EFC) - 4)
        m.display(0x7A46, 0x9EFC, 191)   # (the view's background : red after an impact)


def F_2a9a6(m):
    """Scenery following the camera (objects 0x22-0x30) : the first gone off the screen (SCREEN_X 0x8001)
    is put back, only one per call. Type 2 (far away) : random direction on the side the player
    turns to (pitch BF42, yaw BD9A), random image. Type 4 (dust) : ahead of the camera, at
    a random distance (further if it advances towards the camera), random offset ; two
    chances in eight only. Before, an object of type 0, 9 or 0x21 becomes scenery again (0x3B) ; in
    an asteroid area (C362), the dust fades out (0x48f22), then the field follows (0x490b7)."""
    _scenery(m)
    if m.w(0xC362):
        import asteroids
        asteroids.F_490b7(m)


def _scenery(m):
    import asteroids
    zone = m.w(0xC362) != 0
    cam = CAMERA_OBJECT
    m.svec(0xB856, m.vec(0xBE1A))        # (reference point of the previous image)
    base = [s32(a + b) for a, b in zip([fmul(c, 0xC800) for c in m.vec(FRONT + 12 * cam)],
                                       [fmul(c, 0x1400) for c in m.vec(SPEED + 12 * cam)])]
    m.svec(0xBE1A, base)
    rel = [s32(a - b) for a, b in zip(base, m.vec(0xB856))]
    for s in range(0x22, 0x31):
        if m.o(SCREEN_X, s) != -0x7FFF:
            continue
        di = F_ae23(m, 7, 0)
        if zone:
            if s < 0x2A:
                asteroids.F_48f22(m, s)
        elif m.o(TYPE, s) in (9, 0x21, 0):
            F_2cacc(m, s, 0x3B, -1)
            di = 0
        t = m.o(TYPE, s)
        if t == 2:
            if di != 0:
                continue
            if m.w(0xBF42) | m.w(0xBD9A) == 0:
                continue
            F_27bc4(m, 0x3D, 0x3F)
            if m.w(0xBF42):
                m.sw(0x914E, -45 if m.w(0xBF42) < 0 else 45)
                m.sw(0x914C, F_44de3(m, 45))
            if m.w(0xBD9A) and (m.w(0xBF42) == 0 or F_ae23(m, 1, 0)):
                m.sw(0x914C, -45 if m.w(0xBD9A) < 0 else 45)
                m.sw(0x914E, F_44de3(m, 45))
            h, a = flight.rotate(m.t, m.w(0x914E), m.vec(0xB4AA), m.vec(0xB7AA))
            m.svec(0xB4AA, h)
            m.svec(0xB7AA, a)
            d, a = flight.rotate(m.t, m.w(0x914C), m.vec(0xB1AA), m.vec(0xB7AA), yaw=True)
            m.svec(0xB1AA, d)
            m.svec(0xB7AA, a)
            m.svec(pv(s), [fmul(c, 0x3A9800) for c in m.vec(0xB7AA)])
            m.so(0xBB02, s, m16(F_ae23(m, 5, 0) + 0x20))
            return
        if t != 4 or di >= 2:
            continue
        v = [fmul(c, 0xA00) for c in _in_frame(m, m.vec(SPEED + 12 * cam), 0x3D)]
        z = v[2]
        if z >= 0:
            r = F_ae23(m, m16(z >> 8), 0)
            d = m16(2 * r + 2 * m.w(0xC42A))
            d = m16(d + F_ae23(m, 0x15E, 0))
        else:
            d = m16(m.w(0xC42A) + F_ae23(m, 0x28, 0))
        d &= 0xFFFF
        a = F_44de3(m, m16(d >> 1))
        b = F_44de3(m, m16(d >> 1))
        k = 8 if z > 0 else 9
        F_2a78b(m, s, rel, m16(d), s32((a << k) + v[0]), s32((b << k) + v[1]))
        return


def F_2a78b(m, s, p, d, r2, r1):
    """Scenery object s (ship_class 0x3B) : p + d x front + r2 x right + r1 x top of the camera
    (B792, B192, B492), + AC9E ; random speed (+-2) ; random angle."""
    F_2cacc(m, s, 0x3B, -1)
    for axis, k in ((0xB792, s32(d << 8)), (0xB192, r2), (0xB492, r1)):
        t = [fmul(c, k) for c in m.vec(axis)]
        p = [s32(a + b) for a, b in zip(p, t)] if axis == 0xB792 else [s32(b + a) for a, b in zip(p, t)]
    m.svec(pv(s), [s32(a + b) for a, b in zip(p, m.vec(0xAC9E))])
    m.svec(SPEED + 12 * s, _vector_random(m, 2))
    a = F_ae23(m, 3, 0)
    b = F_ae23(m, 3, 0)
    m.so(0xBEB2, s, m16(a + (maxi(m16(1 - b), 0) << 4)))



def F_6b06(m):
    """Rendering, one frame in [B2] : shaking, projection ; dust (0x2a9a6), flames of the
    engines (0x2f8ea, 0x2fab7), sort and drawing, cockpit : outside the model (boundaries). Returns 1 if
    the frame is rendered."""
    F_556c(m)
    m.sw(0xB0, m.w(0xB0) - 1)
    if m.w(0xB0) > 0:
        return 0
    m.sw(0xB0, m.w(0xB2))
    m.sw(0xC752, m.w(0xC752) + 1)
    F_28d7b(m)
    F_2a9a6(m)
    for off in (0x2F8EA, 0x2FAB7, 0x8818, 0x8939):
        m.display(off)
    if m.w(0x6624) == 0:
        m.display(0x23C9E)
    return 1


def F_6bfa(m):
    """TrainSim, once per rendered frame : time (9D96) - 1 and one point (9D98), end at 0 (AE =
    4) ; during the pause between the waves (C4 > 0) : display only (0xd820, 0x6bae, 0x2746,
    0xd83e, 0x109b2 : outside the model)."""
    if m.w(0x3077) == 0:
        return
    m.display(0xD820)
    m.display(0x6BAE)
    if m.w(0xC4) > 0:
        for off in (0x2746, 0xD83E, 0x109B2):
            m.display(off)
        return
    m.sl(0x9D98, s32(m.l(0x9D98) + 1))
    m.sw(0x9D96, m.w(0x9D96) - 1)
    if m.w(0x9D96) <= 0:
        m.sw(0xAE, 4)


def F_6ca0(m):
    """End of a loop turn : rendering (0x6b06) ; TrainSim : time (0x6bfa), pause between the waves
    (C4) : at its end, player brought back to the centre if he is too far, time bonus, next
    wave (307B) or end (AE = 1). Drawing and cockpit : boundaries. -> 1 if a frame was rendered."""
    if not F_6b06(m):
        return 0
    m.display(0x221E2)
    F_6bfa(m)
    m.display(0x23DCC)
    m.display(0x53BB)
    if m.w(0x6624) == 0:
        m.display(0x23DE7)
    if m.w(0x3077):
        m.display(0x7A76)
        if m.w(0xC4) != 0:
            m.sw(0xC4, m.w(0xC4) - 1)
            if m.w(0xC4) == 0:
                if s32(m.t.length(m.vec(pv(0)))) > 0x271000:
                    m.svec(pv(0), [0, 0, 0])
                m.sl(0x9D98, s32(m.l(0x9D98) + m.l(0x9D9C)))
                if m.w(0x660B) == -1:
                    m.sw(0xAE, 1)
                else:
                    m.sw(0x307B, m.w(0x307B) + 1)
                m.display(0x7A5E)
    if m.w(0xB4):
        m.sw(0xB4, 0)
        m.display(0x7A5E)
    else:
        m.display(0x8897)
    return 1


def loop_turn(m):
    """A turn of the flight loop (0x6ec3) : commands, step, rendering ; cockpit (0x24bba, outside
    model). Returns 0, or the new value of AE (end of the flight). The navigation map asked by the
    commands (key N : m.map_pending, the Falcon's world) : 0 at once, the caller plays the map then
    loop_turn_rest."""
    if F_6347(m) == -1:
        m.sw(0xAE, 5)
        return 5
    if getattr(m, "map_pending", 0):
        return 0
    return loop_turn_rest(m)


def loop_turn_rest(m):
    """The turn after the commands : step, rendering, cockpit."""
    if m.w(0xAE) == 0:
        F_5515(m)
        F_6ca0(m)
        m.display(0x24BBA)
    return m.w(0xAE)
